"""Reproducible grouped evaluation; no training success is inferred from test fixtures."""
import hashlib,json,time
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score,f1_score,classification_report,confusion_matrix,log_loss
from sklearn.model_selection import GroupShuffleSplit
from .trajectory import normalize,feature_dict,CHANNELS
from .models import FeatureTemplate,DTWNeighbors,forest,train_gru,gru_proba,temperature_fit,calibrated,confidence_threshold

def grouped_split(records,seed=42):
    groups=np.array([str(r['season'])+':'+str(r['gameId']) for r in records])
    if len(np.unique(groups))<6:raise ValueError('Need at least six independent labeled games for train/validation/test; one-game sample cannot establish generalization')
    idx=np.arange(len(records));tr,other=next(GroupShuffleSplit(n_splits=1,test_size=.3,random_state=seed).split(idx,groups=groups))
    va0,te0=next(GroupShuffleSplit(n_splits=1,test_size=.5,random_state=seed+1).split(other,groups=groups[other]))
    return tr,other[va0],other[te0]

def records_from_frame(df,labeled=True):
    rows=[]
    for rid,g in df.groupby('route_id',sort=True):
        g=g.sort_values('time_s');r=g.iloc[0]
        if labeled and pd.isna(r.route_label):continue
        tr=normalize(g,int(r.direction));f,cuts=feature_dict(tr)
        if tr.mask.mean()<.8:continue
        rows.append({'id':rid,'season':int(r.season),'gameId':int(r.gameId),'playId':int(r.playId),'nflId':int(r.nflId),'label':None if pd.isna(r.route_label) else str(r.route_label),'position':r.position,'alignment':None if pd.isna(r.alignment) else r.alignment,'features':f,'cuts':cuts,'trajectory':tr,'frame':g})
    return rows

def metrics(y,prob,classes,threshold):
    pred=prob.argmax(1);conf=prob.max(1);correct=pred==y;ece=0;bins=[]
    for lo in np.linspace(0,.9,10):
        ok=(conf>=lo)&(conf<lo+.1+1e-8)
        if ok.any():
            acc=float(correct[ok].mean());avg=float(conf[ok].mean());ece+=float(ok.mean())*abs(acc-avg);bins.append({'lower':float(lo),'n':int(ok.sum()),'accuracy':acc,'confidence':avg})
    accept=conf>=threshold
    return {'accuracy':float(accuracy_score(y,pred)),'macro_f1':float(f1_score(y,pred,labels=np.arange(len(classes)),average='macro',zero_division=0)),'weighted_f1':float(f1_score(y,pred,labels=np.arange(len(classes)),average='weighted',zero_division=0)),'per_class':classification_report(y,pred,labels=np.arange(len(classes)),target_names=classes,output_dict=True,zero_division=0),'confusion_matrix':confusion_matrix(y,pred,labels=np.arange(len(classes))).tolist(),'ece':ece,'calibration_bins':bins,'log_loss':float(log_loss(y,prob,labels=np.arange(len(classes)))),'acceptance_rate':float(accept.mean()),'accepted_accuracy':float(correct[accept].mean()) if accept.any() else None,'n':len(y)}

def train_experiment(parquet,out,epochs=12,seed=42,external=None):
    df=pd.read_parquet(parquet);records=records_from_frame(df);out=Path(out)
    if not records:raise ValueError('No source-labeled trajectories. Obtain authorized BDB route labels; labels are never inferred from shapes')
    tr,va,te=grouped_split(records,seed)
    classes=sorted({records[i]['label'] for i in tr})
    if len(classes)<2:raise ValueError('Training partition has fewer than two classes')
    unknown={records[i]['label'] for i in np.r_[va,te]}-set(classes)
    if unknown:raise ValueError('Validation/test contain classes absent in training: '+str(sorted(unknown))+'. Acquire more games; do not tune the split seed on test performance')
    features=sorted(records[0]['features'])
    X=np.array([[r['features'][c] for c in features] for r in records]);y=np.array([classes.index(r['label']) for r in records])
    seq=[r['trajectory'].sequence().astype(np.float32) for r in records]
    xy=[r['trajectory'].xy[r['trajectory'].mask] for r in records]
    candidates={};validation={}
    for name,model in [('feature_template',FeatureTemplate()),('random_forest_depth8',forest(seed,8)),('random_forest',forest(seed))]:
        model.fit(X[tr],y[tr]);p=model.predict_proba(X[va]);candidates[name]=model;validation[name]=metrics(y[va],p,classes,0)
    model=DTWNeighbors(per_class=12,seed=seed).fit([xy[i] for i in tr],y[tr]);candidates['dtw']=model
    validation['dtw']=metrics(y[va],model.predict_proba([xy[i] for i in va]),classes,0)
    from routevision.device import pick_device
    device=pick_device()
    gm,mean,std,history=train_gru([seq[i] for i in tr],y[tr],[seq[i] for i in va],y[va],len(classes),epochs,seed,device)
    validation['gru']=metrics(y[va],gru_proba(gm,[seq[i] for i in va],mean,std,device),classes,0)
    selected=max(validation,key=lambda k:validation[k]['macro_f1'])
    # Validation scores alone select architecture, temperature and rejection threshold.
    report={'seed':seed,'classes':classes,'feature_names':features,'selected':selected,'device':device,'counts':{'train':len(tr),'validation':len(va),'test':len(te)},'games':{k:sorted({int(records[i]['gameId']) for i in idx}) for k,idx in [('train',tr),('validation',va),('test',te)]},'validation':validation,'test':{},'robustness':{},'partial':{},'gru_history':history,'limitations':['Only observed routes are classified; play-call intent is unknown.','Temperature and rejection tuned on same validation games as model selection; calibration estimates may be optimistic.','Chip-to-camera domain transfer requires separately annotated video trajectories.']}
    temps={};thresholds={}
    def predict(name,idx,override_records=None):
        rec=records if override_records is None else override_records
        if name=='gru':return gru_proba(gm,[r['trajectory'].sequence().astype(np.float32) for r in (rec[i] for i in idx)],mean,std,device)
        if name=='dtw':return candidates[name].predict_proba([rec[i]['trajectory'].xy[rec[i]['trajectory'].mask] for i in idx])
        return candidates[name].predict_proba(np.array([[rec[i]['features'][c] for c in features] for i in idx]))
    for name in validation:
        vp=predict(name,va);temp=temperature_fit(vp,y[va]);threshold=confidence_threshold(calibrated(vp,temp),y[va]);temps[name]=temp;thresholds[name]=threshold
        t0=time.perf_counter();p=calibrated(predict(name,te),temp);latency=(time.perf_counter()-t0)*1000/len(te)
        report['test'][name]={**metrics(y[te],p,classes,threshold),'latency_ms_per_route':latency,'temperature':temp,'threshold':threshold}
    # Model chosen before test reporting. Test corruptions are diagnostics, never tuning.
    from .robustness import transform_records
    for mode in ['jitter','missing','low_fps','occlusion','partial_25','partial_50','partial_75']:
        changed=transform_records(records,mode,seed)
        p=calibrated(predict(selected,te,changed),temps[selected])
        dest='partial' if mode.startswith('partial') else 'robustness'
        report[dest][mode]=metrics(y[te],p,classes,thresholds[selected])
    if external:
        ext=records_from_frame(pd.read_parquet(external))
        train_seasons={records[i]['season'] for i in np.r_[tr,va,te]}
        if any(r['season'] in train_seasons for r in ext):raise ValueError('External season overlaps development data')
        usable=[r for r in ext if r['label'] in classes]
        if usable:
            ep=calibrated(predict(selected,range(len(usable)),usable),temps[selected]);ey=np.array([classes.index(r['label']) for r in usable])
            report['external_season']={**metrics(ey,ep,classes,thresholds[selected]),'excluded_unseen_labels':len(ext)-len(usable)}
    out.mkdir(parents=True,exist_ok=True)
    joblib.dump({'models':candidates,'classes':classes,'features':features,'selected':selected,'temperature':temps[selected],'threshold':thresholds[selected],'gru_mean':mean,'gru_std':std},out/'models.joblib')
    import torch
    torch.save(gm.cpu().state_dict(),out/'gru.pt')
    report['source_sha256']=hashlib.sha256(Path(parquet).read_bytes()).hexdigest()
    import importlib.metadata as md
    configuration={'schema_version':1,'normalization':'first post-snap origin; X upfield, Y inward toward midfield','sampling_hz':10,'max_interpolation_gap_s':.3,'endpoint':'min(pass_release,snap+4.6seconds)','channels':CHANNELS,'gru_hidden':48,'epochs':epochs,'seed':seed,'source_sha256':report['source_sha256'],'versions':{n:md.version(n) for n in ['torch','scikit-learn','numpy','pandas']}}
    (out/'preprocessing.json').write_text(json.dumps(configuration,indent=2))
    report['preprocessing']=configuration
    (out/'evaluation.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    (out/'split.json').write_text(json.dumps({k:[records[i]['id'] for i in idx] for k,idx in [('train',tr),('validation',va),('test',te)]},indent=2))
    return report
