"""Editable multi-camera route projects. Explicit time maps; bounded calibration; no hidden gap filling."""
from typing import Literal
import numpy as np
from pydantic import BaseModel, Field, ConfigDict, model_validator
from routevision.calibration import estimate_homography, apply_homography, reprojection_error

class Model(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra='forbid')

class Anchor(Model):
    frame: int = Field(ge=0)
    time: float = Field(ge=0, le=600)

class Landmark(Model):
    pixel: tuple[float,float]
    field: tuple[float,float]

class Calibration(Model):
    frame: int = Field(ge=0)
    points: list[Landmark] = Field(min_length=4,max_length=32)

class Observation(Model):
    frame: int = Field(ge=0)
    role: Literal['receiver','defender']
    pixel: tuple[float,float] | None = None
    field: tuple[float,float] | None = None
    @model_validator(mode='after')
    def one_position(self):
        if (self.pixel is None)==(self.field is None): raise ValueError('Supply pixel OR manually estimated field position')
        if self.field and not (0<=self.field[0]<=120 and 0<=self.field[1]<=53.3334): raise ValueError('Field position outside football field')
        return self

class Link(Model):
    analysis: str
    track: int = Field(ge=0)
    role: Literal['receiver','defender']
    start: int = Field(ge=0)
    end: int = Field(ge=0)
    @model_validator(mode='after')
    def ordered(self):
        if self.end<self.start: raise ValueError('Track range reversed')
        return self

class View(Model):
    id: str = Field(pattern=r'^[a-zA-Z0-9_-]{1,60}$')
    name: str = Field(min_length=1,max_length=100)
    clip: str
    start: int = Field(ge=0)
    end: int = Field(ge=0)
    anchors: list[Anchor] = Field(min_length=2,max_length=20)
    alignment_confirmed: bool = False
    calibrations: list[Calibration] = Field(default_factory=list,max_length=2000)
    observations: list[Observation] = Field(default_factory=list,max_length=20000)
    links: list[Link] = Field(default_factory=list,max_length=100)
    interpolate_calibration: bool = False
    max_calibration_gap: int = Field(default=15,ge=1,le=120)
    notes: str = Field(default='',max_length=2000)
    @model_validator(mode='after')
    def valid(self):
        if self.end<=self.start: raise ValueError('View end must be after start')
        aa=sorted(self.anchors,key=lambda a:a.frame)
        if any(a.frame<b.frame and a.time<b.time for a,b in zip(aa,aa[1:])) is False: raise ValueError('Time anchors must increase')
        if any(b.frame<=a.frame or b.time<=a.time for a,b in zip(aa,aa[1:])): raise ValueError('Time anchors must strictly increase')
        if aa[0].frame<self.start or aa[-1].frame>self.end: raise ValueError('Anchors must lie inside view')
        if len({c.frame for c in self.calibrations})!=len(self.calibrations): raise ValueError('Duplicate calibration frame')
        if len({(o.frame,o.role) for o in self.observations})!=len(self.observations): raise ValueError('Duplicate player observation')
        return self

class Project(Model):
    name: str = Field(min_length=1,max_length=100)
    views: list[View] = Field(default_factory=list,max_length=12)
    @model_validator(mode='after')
    def unique(self):
        if len({v.id for v in self.views})!=len(self.views): raise ValueError('Duplicate view id')
        return self

def play_time(view, frame):
    a=sorted(view.anchors,key=lambda a:a.frame)
    if frame<a[0].frame or frame>a[-1].frame: return None
    return float(np.interp(frame,[p.frame for p in a],[p.time for p in a]))

def homography_at(view,frame):
    cs=sorted(view.calibrations,key=lambda c:c.frame)
    for c in cs:
        if c.frame==frame: return estimate_homography([p.pixel for p in c.points],[p.field for p in c.points],robust=False)
    if not view.interpolate_calibration: return None
    for a,b in zip(cs,cs[1:]):
        if a.frame<frame<b.frame and b.frame-a.frame<=view.max_calibration_gap:
            if [p.field for p in a.points]!=[p.field for p in b.points]: return None
            t=(frame-a.frame)/(b.frame-a.frame)
            pixels=np.array([p.pixel for p in a.points])*(1-t)+np.array([p.pixel for p in b.points])*t
            return estimate_homography(pixels,[p.field for p in a.points],robust=False)
    return None

def build_project(project, load_tracks):
    samples=[]; warnings=[]; fits=[]
    for view in project.views:
        if not view.alignment_confirmed:
            warnings.append(f'{view.name}: confirm time alignment before combining this view.'); continue
        for c in view.calibrations:
            H=homography_at(view,c.frame)
            fits.append({'view':view.id,'frame':c.frame,**reprojection_error(H,[p.pixel for p in c.points],[p.field for p in c.points])})
        obs={(o.frame,o.role):o for o in view.observations}
        for link in view.links:
            df=load_tracks(link.analysis,view.clip)
            for r in df[(df.track_id==link.track)&df.frame.between(max(view.start,link.start),min(view.end,link.end))].itertuples():
                key=(int(r.frame),link.role)
                if key not in obs: obs[key]=Observation(frame=int(r.frame),role=link.role,pixel=(float(r.foot_x),float(r.foot_y)))
        missing=0
        for (frame,role),o in sorted(obs.items()):
            if not view.start<=frame<=view.end: continue
            t=play_time(view,frame)
            if t is None: continue
            if o.field is not None: x,y=o.field;method='manual field estimate'
            else:
                H=homography_at(view,frame)
                if H is None: missing+=1;continue
                x,y=apply_homography(H,[o.pixel])[0];method='calibrated foot point'
            if not np.isfinite([x,y]).all() or not (0<=x<=120 and 0<=y<=53.3334):
                missing+=1;continue
            samples.append({'time':round(t,4),'view':view.id,'frame':frame,'role':role,'x':round(float(x),3),'y':round(float(y),3),'method':method})
        if missing:warnings.append(f'{view.name}: {missing} observations withheld (missing calibration or invalid field position).')
    # Retain every view. Conflicts are visible, never silently averaged.
    conflicts=[]
    ordered=sorted(samples,key=lambda p:p['time'])
    for i,a in enumerate(ordered):
        for b in ordered[i+1:]:
            if b['time']-a['time']>.05: break
            if a['view']!=b['view'] and a['role']==b['role'] and np.hypot(a['x']-b['x'],a['y']-b['y'])>3:
                conflicts.append({'time':a['time'],'role':a['role'],'views':[a['view'],b['view']]})
    paired={}
    for s in samples:paired.setdefault((s['view'],s['frame']),{})[s['role']]=s
    separation=[]
    for (view,frame),pair in paired.items():
        if len(pair)!=2:continue
        a,b=pair['receiver'],pair['defender']
        # Never combine a receiver from one camera with a defender from another.
        separation.append({'time':a['time'],'view':view,'frame':frame,'yards':round(float(np.hypot(a['x']-b['x'],a['y']-b['y'])),3),'method':'manual estimate' if 'manual' in a['method'] or 'manual' in b['method'] else 'calibrated estimate'})
    return {'name':project.name,'views':[{'id':v.id,'name':v.name,'clip':v.clip,'anchors':[a.model_dump() for a in v.anchors],'alignment_confirmed':v.alignment_confirmed} for v in project.views],'samples':ordered,'separation':sorted(separation,key=lambda s:s['time']),'conflicts':conflicts,'warnings':warnings,'fits':fits,'experimental':True}

def propagate_calibration(video, view, reference_frame, end_frame):
    """Register a user's landmarks to nearby frames; reject weak or localized fits.
    Absolute reference matching avoids accumulated drift. Does not cross a rejected frame.
    """
    import cv2
    c=next((c for c in view.calibrations if c.frame==reference_frame),None)
    if c is None:raise ValueError('Save at least four landmarks on this frame first')
    if end_frame<=reference_frame or end_frame-reference_frame>120:raise ValueError('Propagation supports the next 1–120 frames')
    if end_frame>view.end:raise ValueError('Propagation exceeds angle range')
    cap=cv2.VideoCapture(str(video));cap.set(cv2.CAP_PROP_POS_FRAMES,reference_frame)
    ok,base=cap.read()
    if not ok:cap.release();raise ValueError('Unable to decode reference frame')
    orb=cv2.ORB_create(nfeatures=4000,edgeThreshold=10,fastThreshold=8)
    def features(im):
        hsv=cv2.cvtColor(im,cv2.COLOR_BGR2HSV)
        mask=cv2.inRange(hsv,np.array([15,25,35]),np.array([95,255,255]))
        mask[int(im.shape[0]*.9):]=0
        return orb.detectAndCompute(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),mask)
    ka,da=features(base)
    if da is None:cap.release();raise ValueError('No usable field texture in reference frame')
    results=[];checks=[];reason=None
    try:
        for f in range(reference_frame+1,end_frame+1):
            ok,im=cap.read()
            if not ok:reason=f'Frame {f}: decode failed';break
            kb,db=features(im)
            matches=cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(da,db,k=2) if db is not None and len(db)>=2 else []
            good=[pair[0] for pair in matches if len(pair)==2 and pair[0].distance<.7*pair[1].distance]
            if len(good)<16:reason=f'Frame {f}: insufficient field matches';break
            a=np.float32([ka[m.queryIdx].pt for m in good]);b=np.float32([kb[m.trainIdx].pt for m in good])
            H,mask=cv2.findHomography(a,b,cv2.RANSAC,2)
            if H is None:reason=f'Frame {f}: camera registration failed';break
            keep=mask.ravel()>0;area=cv2.contourArea(cv2.convexHull(a[keep]))/(base.shape[0]*base.shape[1])
            error=float(np.median(np.linalg.norm(apply_homography(H,a[keep])-b[keep],axis=1)))
            if keep.sum()<16 or keep.mean()<.5 or area<.08 or error>1.5:reason=f'Frame {f}: unreliable registration; stopped before gap or cut';break
            projected=apply_homography(H,[p.pixel for p in c.points])
            if not np.isfinite(projected).all() or any(not(0<=x<im.shape[1] and 0<=y<im.shape[0]) for x,y in projected):reason=f'Frame {f}: landmarks left the image';break
            results.append(Calibration(frame=f,points=[Landmark(pixel=tuple(px),field=p.field) for px,p in zip(projected,c.points)]))
            checks.append({'frame':f,'inliers':int(keep.sum()),'median_error_px':error})
    finally:cap.release()
    return {'calibrations':[c.model_dump() for c in results],'checks':checks,'stopped_reason':reason}
