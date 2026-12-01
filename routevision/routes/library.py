"""Historical route references; similarity is descriptive, never a quality score."""
import json
import threading
from pathlib import Path
import numpy as np
import pandas as pd
from .trajectory import normalize,feature_dict
from .distance import distance

class RouteLibrary:
 def __init__(self,path):
  self.path=Path(path);self._stamp=None;self.records=[];self._lock=threading.RLock()
 def load(self):
  files=[self.path] if self.path.is_file() else sorted(self.path.glob('*/trajectories.parquet'))
  stamp=tuple((str(p),p.stat().st_mtime_ns) for p in files)
  with self._lock:
   if stamp!=self._stamp:
    df=pd.concat([pd.read_parquet(p) for p in files],ignore_index=True) if files else pd.DataFrame()
    records=[]
    if len(df):
     for rid,g in df.groupby('route_id',sort=True):
      g=g.sort_values('time_s');r=g.iloc[0]
      records.append({'id':rid,'season':int(r.season),'gameId':int(r.gameId),'playId':int(r.playId),'nflId':int(r.nflId),'label':None if pd.isna(r.route_label) else str(r.route_label),'position':r.position,'alignment':None if pd.isna(r.alignment) else r.alignment,'frame':g})
    self.records=records;self._stamp=stamp
  return self.records
 def hydrate(self,r):
  if 'trajectory' not in r:
   tr=normalize(r['frame'],int(r['frame'].direction.iloc[0]));features,cuts=feature_dict(tr)
   r.update(trajectory=tr,features=features,cuts=cuts)
  return r
 def select(self,label=None,position=None,alignment=None,min_depth=None,max_depth=None):
  r=self.load()
  if label:r=[s for s in r if (s['label'] or 'UNLABELED')==label]
  if position:r=[s for s in r if s['position']==position]
  if alignment:r=[s for s in r if s['alignment']==alignment]
  if min_depth is not None:r=[s for s in r if self.hydrate(s)['features']['max_depth_yd']>=min_depth]
  if max_depth is not None:r=[s for s in r if self.hydrate(s)['features']['max_depth_yd']<=max_depth]
  return r
 def metadata(self,r):
  g=r['frame'];direction=int(g.direction.iloc[0])
  return {k:r[k] for k in ['id','season','gameId','playId','nflId','label','position','alignment']}|{'duration_s':float(g.duration_s.iloc[0]),'depth_yd':float(direction*(g.x.iloc[-1]-g.x.iloc[0])),'direction_source':str(g.direction_source.iloc[0])}
 def detail(self,r):
  self.hydrate(r);tr=r['trajectory']
  seq=tr.sequence();g=r['frame'];proximity=[]
  if 'nearest_defender_yd' in g:
   proximity=[[float(row.time_s),float(row.nearest_defender_yd)] for row in g.itertuples() if pd.notna(row.nearest_defender_yd)]
  context={}
  for event,col in [('snap','snap_frame'),('release','release_frame'),('arrival','arrival_frame')]:
   match=g[g.frame==g[col].iloc[0]] if col in g and pd.notna(g[col].iloc[0]) else g.iloc[0:0]
   if len(match) and pd.notna(match.nearest_defender_yd.iloc[0]):context['separation_at_'+event+'_yd']=float(match.nearest_defender_yd.iloc[0])

  return self.metadata(r)|{'series':{'speed':[[float(t),float(v)] for t,v,m in zip(tr.time,seq[:,4],tr.mask) if m],'acceleration':[[float(t),float(v)] for t,v,m in zip(tr.time,seq[:,5],tr.mask) if m],'separation':proximity},'context_metrics':context,'features':r['features'],'breaks':r['cuts'],'points':[[float(t),float(x),float(y),bool(m)] for t,(x,y),m in zip(tr.time,np.nan_to_num(tr.xy),tr.mask)],'physical_units':'yards, seconds','original_label':None if pd.isna(r['frame'].route_original.iloc[0]) else str(r['frame'].route_original.iloc[0]),'endpoint_policy':str(r['frame'].endpoint_policy.iloc[0]),'intended_route_complete':None}
 def cohort(self,label,**filters):
  if not label or label=='UNLABELED':return {'available':False,'reason':'A verified route label is required for comparable route distributions.'}
  rs=self.select(label=label,**filters)
  if len(rs)<5:return {'available':False,'reason':'At least five source-labeled comparable routes are required.','n':len(rs)}
  rs=[self.hydrate(r) for r in rs]
  names=list(rs[0]['features']);X=np.array([[r['features'][f] for f in names] for r in rs])
  center=np.median(X,axis=0);scale=np.std(X,axis=0);scale[scale<1e-7]=1
  representative=rs[int(np.argmin(np.linalg.norm((X-center)/scale,axis=1)))]
  max_t=max(r['trajectory'].time[-1] for r in rs);band=[]
  for t in np.arange(0,max_t+.001,.1):
   xy=[]
   for r in rs:
    tr=r['trajectory'];ix=np.flatnonzero(np.isclose(tr.time,t,atol=.001)&tr.mask)
    if len(ix):xy.append(tr.xy[ix[0]])
   if len(xy)>=5:
    q=np.quantile(xy,[.1,.5,.9],axis=0)
    band.append({'time_s':float(t),'n':len(xy),'p10':q[0].tolist(),'median':q[1].tolist(),'p90':q[2].tolist()})
  return {'available':True,'label':label,'n':len(rs),'games':len({r['gameId'] for r in rs}),'statistics':{name:{'p10':float(np.quantile(X[:,i],.1)),'median':float(center[i]),'p90':float(np.quantile(X[:,i],.9))} for i,name in enumerate(names)},'representative':self.detail(representative),'variation':band,'interpretation':'Coordinate-wise quantiles at shared elapsed times are statistical bands, not actual player routes. Similarity does not measure route quality.'}
 def nearest(self,tr,label=None,limit=5,**filters):
  rs=self.select(label=label,**filters)
  rs=[self.hydrate(r) for r in rs]
  scores=[(distance(tr.xy[tr.mask],r['trajectory'].xy[r['trajectory'].mask]),r) for r in rs]
  return [self.metadata(r)|{'dtw_distance_yd':float(d)} for d,r in sorted(scores,key=lambda x:x[0])[:limit]]
