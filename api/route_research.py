"""Research and production trajectory endpoints; absent artifacts yield explicit unavailable states."""
import hashlib,json
from pathlib import Path
import numpy as np
from typing import Literal
import pandas as pd
from fastapi import HTTPException,Query
from pydantic import BaseModel,Field,ConfigDict
from routevision.routes.library import RouteLibrary
from routevision.routes.inference import classify
from routevision.routes.trajectory import normalize,feature_dict
from routevision.calibration_quality import Landmark,ReviewedInterval,fit_calibration_quality,project_footpoint,propose_white_lines
from routevision.io import load_json,save_json

class HoldoutBody(BaseModel):
 model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
 name:str=Field(default='',max_length=100)
 pixel:tuple[float,float]
 field:tuple[float,float]
 provenance:Literal['manual','surveyed','model_projected','propagated','synthetic']='manual'

class ValidationBody(BaseModel):
 model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
 calibration_frame:int=Field(ge=0)
 start_frame:int=Field(ge=0)
 end_frame:int=Field(ge=0)
 reviewer:str=Field(min_length=1,max_length=100)
 notes:str=Field(min_length=1,max_length=1000)
 independent:bool=False
 holdouts:list[HoldoutBody]=Field(min_length=3,max_length=40)

def cal_signature(saved):return hashlib.sha256(json.dumps(saved,sort_keys=True).encode()).hexdigest()
def quality_record(W,aid):
 path=W.p.cache/f'quality_{aid}.json';proof=load_json(path)
 if not proof:return None
 saved=W.calibration(aid)['saved']
 if proof['calibration_signature']!=cal_signature(saved):return None
 b=ValidationBody.model_validate(proof['inputs']);return compute_quality(W,aid,b,saved)
def compute_quality(W,aid,b,saved=None):
 saved=saved or W.calibration(aid)['saved']
 info=W.info(Path(W.analysis(aid)['video']).name)
 if b.end_frame>=info['n_frames'] or b.start_frame>b.end_frame:raise ValueError('Review interval outside video')
 points=saved['points'] if saved['mode']=='fixed' else [p for p in saved['points'] if p['frame']==b.calibration_frame]
 if saved['mode']=='keyframes' and b.start_frame!=b.end_frame:
  raise ValueError('Moving-camera keyframes need per-frame validation; this review validates one homography only')
 fit=[Landmark(f'fit-{i}',tuple(p['pixel']),tuple(p['field'])) for i,p in enumerate(points)]
 if any(p.provenance=='synthetic' for p in b.holdouts):raise ValueError('Synthetic holdouts cannot establish real-video calibration quality')
 held=[Landmark(p.name or f'holdout-{i}',tuple(p.pixel),tuple(p.field),p.provenance) for i,p in enumerate(b.holdouts)]
 review=ReviewedInterval(aid,b.start_frame,b.end_frame,b.reviewer,b.notes)
 return fit_calibration_quality(fit,held,image_size=(info['width'],info['height']),camera_id=aid,calibration_frame=b.calibration_frame,review=review,holdout_independent=b.independent)

class InferBody(BaseModel):
 model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
 analysis:str
 track:int=Field(ge=0)
 snap_frame:int=Field(ge=0)
 endpoint_frame:int=Field(ge=1)
 direction:int
 partial:bool=True
 endpoint_event:Literal['pass_release','time_cap','route_end','unknown']='unknown'
 route_label:str|None=None
 position:str|None=None
 alignment:str|None=None
 approximate:bool=True

class LinksBody(BaseModel):
 model_config=ConfigDict(extra='forbid')
 groups:list[list[int]]

def mount_routes(app,W):
 library=RouteLibrary(Path('data/processed/nfl'));artifacts=W.p.models/'routes'
 @app.get('/api/analyses/{aid}/links')
 def links_get(aid:str):
  W.analysis(aid);return {'groups':W.links(aid)}
 @app.put('/api/analyses/{aid}/links')
 def links_put(aid:str,b:LinksBody):
  return {'groups':W.save_links(aid,b.groups)}
 @app.get('/api/routes/status')
 def status():
  qs=[]
  for p in Path('data/processed/nfl').glob('*/quality.json'):
   q=json.loads(p.read_text());qs.append({k:q.get(k) for k in ['dataset','raw_rows','canonical_rows','trajectories','labeled_trajectories','games','class_distribution','label_prerequisite']})
  report=load_json(artifacts/'evaluation.json')
  return {'datasets':qs,'model':report,'trained':bool(report),'additional_week':load_json(W.p.results/'research/routes/week2_evaluation.json'),'source_labels_required':not bool(report),'conventions':{'x':'upfield yards from start','y':'inward yards toward midfield from starting sideline','hz':10,'max_gap_s':.3},'limitations':['Intended route and tracker player identities are unverified.','Video recognition requires independently checked camera calibration.','Chip-trained confidence is not validated on camera trajectories.']}
 @app.get('/api/analyses/{aid}/route-candidates')
 def candidates(aid:str):
  from routevision.routes.events import snap_candidate
  tracks=W.tracks(aid);info=W.info(Path(W.analysis(aid)['video']).name)
  _,_,_,teams=W.team_state(aid);offense=W.settings(aid)['offense_team']
  rows=[]
  for tid,g in tracks.groupby('track_id'):
   if teams.get(int(tid))==offense and len(g)>=10:
    rows.append({'track':int(tid),'frames':len(g),'first':int(g.frame.min()),'last':int(g.frame.max()),'basis':'manual offense team + track length, eligible position not verified'})
  return {'candidates':sorted(rows,key=lambda r:-r['frames']),'snap':snap_candidate(tracks,info['fps'])}
 @app.get('/api/routes/library')
 def listing(label:str|None=None,position:str|None=None,alignment:str|None=None,offset:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=300)):
  rs=library.select(label,position,alignment)
  return {'total':len(rs),'rows':[library.metadata(r) for r in rs[offset:offset+limit]],'labels':sorted({r['label'] or 'UNLABELED' for r in library.load()}),'positions':sorted({str(r['position']) for r in library.load()})}
 @app.get('/api/routes/demo')
 def demo(label:str='POST'):
  split=load_json(artifacts/'split.json',{});held=set(split.get('test',[]))
  rs=[r for r in library.select(label=label) if r['id'] in held]
  if not rs:return {'available':False,'reason':'No matching held-out source-labeled trajectory.'}
  r=sorted(rs,key=lambda x:x['id'])[0]
  return {'available':True,'reference':library.detail(r),'classification':classify(r['trajectory'],artifacts),'provenance':'Actual held-out 2018 NFL chip tracking. Separate historical play, not reconstruction of featured video.','partial_warning':'Early prefixes perform poorly; this classifies the full observed window.'}
 @app.get('/api/routes/reference')
 def reference(id:str):
  r=next((r for r in library.load() if r['id']==id),None)
  if r is None:raise HTTPException(404,'Historical trajectory not found')
  return library.detail(r)
 @app.get('/api/routes/cohort')
 def cohort(label:str,position:str|None=None,alignment:str|None=None,min_depth:float|None=None,max_depth:float|None=None):
  return library.cohort(label,position=position,alignment=alignment,min_depth=min_depth,max_depth=max_depth)
 @app.get('/api/analyses/{aid}/calibration-quality')
 def quality(aid:str):
  W.analysis(aid);q=quality_record(W,aid)
  return {'available':q is not None,'quality':None if q is None else q.to_dict()}
 @app.put('/api/analyses/{aid}/calibration-quality')
 def quality_put(aid:str,b:ValidationBody):
  q=compute_quality(W,aid,b)
  save_json({'inputs':b.model_dump(),'calibration_signature':cal_signature(W.calibration(aid)['saved'])},W.p.cache/f'quality_{aid}.json')
  return {'available':True,'quality':q.to_dict()}
 @app.get('/api/analyses/{aid}/field-lines/{frame}')
 def line_proposals(aid:str,frame:int):
  import cv2
  image=cv2.imdecode(np.frombuffer(W.frame_jpeg(Path(W.analysis(aid)['video']).name,frame,100000),np.uint8),cv2.IMREAD_COLOR)
  return propose_white_lines(image).to_dict()
 @app.post('/api/routes/infer')
 def infer(b:InferBody):
  W.analysis(b.analysis)
  if b.direction not in (-1,1):raise ValueError('Reviewed direction must be -1 or 1')
  if b.endpoint_frame<=b.snap_frame:raise ValueError('Endpoint must follow snap')
  proof=quality_record(W,b.analysis)
  approx=proof is None or not proof.gate.passed
  warnings=[];cobj=None
  if approx:
   if not b.approximate:
    return {'available':False,'reason':'Independent holdout landmarks and a reviewed camera interval are required before validated physical route analysis.','calibration_required':True,'classification':{'label':'UNKNOWN','available':False},'metrics':None,'historical':[]}
   cobj=W.calibration(b.analysis)['obj']
   if cobj is None:
    return {'available':False,'reason':'No field calibration is saved for this clip. Place yard-line landmarks in the Film Room first.','calibration_required':True,'classification':{'label':'UNKNOWN','available':False},'metrics':None,'historical':[]}
   warnings.append('Approximate calibration: not independently validated, so yard distances, speeds and separations may be off by an unknown amount and are not measurements.')
  elif proof.review is None or proof.review.start_frame>b.snap_frame or proof.review.end_frame<b.endpoint_frame:
   return {'available':False,'reason':'The reviewed camera interval does not cover the full requested route window.','metrics':None,'historical':[]}
  info=W.info(Path(W.analysis(b.analysis)['video']).name)
  if b.endpoint_frame>=info['n_frames']:raise ValueError('Endpoint outside footage')
  tracks=W.tracks(b.analysis);g=tracks[(tracks.track_id==b.track)&tracks.frame.between(b.snap_frame,b.endpoint_frame)].sort_values('frame')
  rows=[];rejected=0;sigmas=[]
  for r in g.itertuples():
   if approx:
    import cv2
    q=cv2.perspectiveTransform(np.array([[[r.foot_x,r.foot_y]]],dtype=np.float64),np.asarray(cobj.H_at(int(r.frame)),dtype=np.float64))[0,0]
    if not np.all(np.isfinite(q)):rejected+=1;continue
    rows.append({'time_s':(r.frame-b.snap_frame)/info['fps'],'x':float(q[0]),'y':float(q[1])});continue
   p=project_footpoint(proof,(r.foot_x,r.foot_y),camera_id=b.analysis,frame=int(r.frame))
   if not p.usable:rejected+=1;continue
   rows.append({'time_s':(r.frame-b.snap_frame)/info['fps'],'x':p.field_xy_yd[0],'y':p.field_xy_yd[1]});sigmas.append(p.sigma_major_yd)
  if len(rows)<5:return {'available':False,'reason':'Too few reliable projected positions in selected interval.','rejected':rejected,'metrics':None,'historical':[]}
  expected=b.endpoint_frame-b.snap_frame+1
  observed_fraction=len(rows)/expected
  start_delay=rows[0]['time_s'];end_gap=(b.endpoint_frame-b.snap_frame)/info['fps']-rows[-1]['time_s']
  if approx and (observed_fraction<.8 or start_delay>.11 or end_gap>.11):warnings.append('Track covers %.0f%% of the selected window; gaps are not bridged.'%(100*observed_fraction))
  elif observed_fraction<.8 or start_delay>.11 or end_gap>.11:
   return {'available':False,'reason':'Reliable observations do not cover the requested snap and endpoint.','metrics':None,'historical':[],'observed_fraction':observed_fraction,'rejected':rejected}
  tr=normalize(pd.DataFrame(rows),b.direction);feat,cuts=feature_dict(tr)
  if approx and (tr.mask.mean()<.8 or feat['peak_speed_yps']>12):warnings.append('Peak speed %.1f yd/s or coverage looks implausible: check the calibration and that the track is one player.'%feat['peak_speed_yps'])
  elif tr.mask.mean()<.8 or feat['peak_speed_yps']>12:
   return {'available':False,'reason':'Trajectory has insufficient coverage or implausible motion; review calibration and identity.','metrics':None,'historical':[],'rejected':rejected}
  recognition=classify(tr,artifacts)
  supported_window=(b.endpoint_event=='pass_release' and tr.time[-1]<=4.6+.051) or (b.endpoint_event=='time_cap' and abs(tr.time[-1]-4.6)<=1/info['fps']+.001)
  if (approx or b.partial or not supported_window) and recognition.get('available'):
   recognition['label']='UNCERTAIN';recognition['partial_confidence_validated']=False;recognition['warning']='Rankings only: window is partial or outside the snap-to-release/4.6s training contract. Chip-calibrated confidence is not validated for this window.'
  # Historical comparisons require a source/model label or explicit reviewed analyst label.
  label=b.route_label or (recognition.get('label') if recognition.get('label') not in ('UNKNOWN','UNCERTAIN') else None)
  return {'available':True,'calibration_status':'approximate_unvalidated' if approx else 'validated','warnings':warnings,'metrics':feat,'breaks':cuts,'trajectory':[[float(t),float(x),float(y),bool(m)] for t,(x,y),m in zip(tr.time,np.nan_to_num(tr.xy),tr.mask)],'classification':recognition,'partial':b.partial,'rejected':rejected,'max_local_sigma_yd':max(sigmas) if sigmas else None,'historical':library.nearest(tr,label,position=b.position,alignment=b.alignment) if label else [],'cohort':library.cohort(label,position=b.position,alignment=b.alignment) if label else {'available':False,'reason':'A reliable route label is required.'},'warning':'Experimental video estimates. Partial routes describe observed movement; intended play call is unknown.'}
