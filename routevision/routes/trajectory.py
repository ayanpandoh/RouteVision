"""One coordinate convention for NFL chips and calibrated video.

X is upfield yards relative to the first observed post-snap position.
Y is inward yards toward midfield from that same starting sideline.
No scale normalization: depth, time and speed retain their physical meaning.
Resampling interpolates only bounded gaps, never before/after observations.
"""
from dataclasses import dataclass
import numpy as np
import pandas as pd
FIELD_WIDTH=160/3
CHANNELS=['upfield_yd','inward_yd','vx_yps','vy_yps','speed_yps','accel_yps2','observed']

@dataclass
class Trajectory:
    time: np.ndarray
    xy: np.ndarray
    mask: np.ndarray
    observed: np.ndarray
    direction: int
    inward_sign: int
    source_start: tuple
    def sequence(self):
        v=np.zeros_like(self.xy);a=np.zeros(len(self.time))
        valid=self.mask
        # Derivatives must not bridge an occlusion.
        for idx in contiguous(valid):
            if len(idx)>1:
                v[idx]=np.gradient(self.xy[idx],self.time[idx],axis=0)
                if len(idx)>2:a[idx]=np.gradient(np.linalg.norm(v[idx],axis=1),self.time[idx])
        return np.c_[np.nan_to_num(self.xy),v,np.linalg.norm(v,axis=1),a,self.observed.astype(float)]

def contiguous(mask):
    idx=np.flatnonzero(mask)
    return np.split(idx,np.flatnonzero(np.diff(idx)>1)+1) if len(idx) else []

def normalize(frame,direction,hz=10.,max_gap_s=.3):
    if direction not in (-1,1):raise ValueError('Reviewed play direction must be -1 or 1')
    if not 1<=hz<=120 or not 0<max_gap_s<=1:raise ValueError('Invalid sampling parameters')
    d=frame[['time_s','x','y']].copy().sort_values('time_s')
    if not np.isfinite(d.to_numpy(float)).all():raise ValueError('Nonfinite trajectory coordinates')
    if d.time_s.duplicated().any():raise ValueError('Duplicate trajectory timestamps')
    if len(d)<2:raise ValueError('Need at least two positions')
    tt=d.time_s.to_numpy(float).copy();tt-=tt[0]
    if tt[-1]<=0:raise ValueError('Duration must be positive')
    xy=d[['x','y']].to_numpy(float)
    inward=1 if xy[0,1]<=FIELD_WIDTH/2 else -1
    rel=(xy-xy[0])*np.array([direction,inward])
    t=np.arange(int(np.floor((tt[-1]+1e-7)*hz))+1)/hz
    out=np.c_[np.interp(t,tt,rel[:,0]),np.interp(t,tt,rel[:,1])]
    right=np.searchsorted(tt,t,side='left').clip(0,len(tt)-1);left=(right-1).clip(0)
    exact=np.isclose(tt[right],t,atol=1e-6)|np.isclose(tt[left],t,atol=1e-6)
    mask=exact|((tt[right]-tt[left])<=max_gap_s+1e-7)
    out[~mask]=np.nan
    support_distance=np.minimum(np.abs(tt[right]-t),np.abs(tt[left]-t))
    supported=mask & (support_distance<=min(.05,float(np.median(np.diff(tt)))/2+.001)+1e-7)
    return Trajectory(t,out,mask,supported,direction,inward,tuple(xy[0]))

def feature_dict(tr):
    if tr.mask.sum()<3:raise ValueError('Need at least three valid resampled positions')
    seq=tr.sequence();inds=np.flatnonzero(tr.mask);xy=tr.xy
    steps=[];head=[];cuts=[];curves=[]
    for ix in contiguous(tr.mask):
        if len(ix)<2:continue
        vec=np.diff(xy[ix],axis=0);length=np.linalg.norm(vec,axis=1);steps.extend(length.tolist())
        angle=np.unwrap(np.arctan2(vec[:,1],vec[:,0]));head.extend(angle.tolist())
        if len(angle)>1:
            turn=np.diff(angle);curves.extend((np.abs(turn)/np.maximum((length[1:]+length[:-1])/2,.1)).tolist())
        # Half-second heading windows reduce frame jitter; preserve exact cut timing separately.
        for k in range(3,len(ix)-3):
            before=xy[ix[k]]-xy[ix[k-3]];after=xy[ix[k+3]]-xy[ix[k]]
            if min(np.linalg.norm(before),np.linalg.norm(after))<.4:continue
            angle=np.degrees(np.arccos(np.clip(np.dot(before,after)/(np.linalg.norm(before)*np.linalg.norm(after)),-1,1)))
            if angle>=30 and (not cuts or tr.time[ix[k]]-cuts[-1][0]>=.5):cuts.append((tr.time[ix[k]],float(angle),int(ix[k])))
    longest=max(cuts,key=lambda c:c[1]) if cuts else None
    end=xy[inds[-1]];path=float(sum(steps));speed=seq[inds,4];acc=seq[inds,5]
    n=longest[2] if longest else int(inds[-1])
    f={
      'depth_yd':float(end[0]),'max_depth_yd':float(np.nanmax(xy[:,0])),
      'inward_yd':float(end[1]),'width_yd':float(np.nanmax(xy[:,1])-np.nanmin(xy[:,1])),
      'path_length_yd':path,'duration_s':float(tr.time[-1]),'valid_fraction':float(tr.mask.mean()),
      'peak_speed_yps':float(speed.max()),'mean_speed_yps':float(speed.mean()),
      'peak_accel_yps2':float(acc.max()),'peak_decel_yps2':float(acc.min()),
      'cut_count':len(cuts),'break_angle_deg':longest[1] if longest else 0.,
      'break_depth_yd':float(xy[n,0]),'time_to_break_s':float(tr.time[n]),
      'break_speed_yps':float(seq[n,4]),'curvature_mean':float(np.mean(curves)) if curves else 0.,
      'heading_change_deg':float(np.degrees(np.ptp(head))) if head else 0.,
      'direction_reversals':sum(int(np.sum(np.diff(np.sign(np.diff(xy[ix,0])))!=0)) for ix in contiguous(tr.mask) if len(ix)>2),
      'path_efficiency':float(sum(np.linalg.norm(xy[ix[-1]]-xy[ix[0]]) for ix in contiguous(tr.mask) if len(ix)>1)/path) if path else 0.,
      'decel_before_break_yps2':float(seq[max(0,n-3):n+1,5].min()),
      'accel_after_break_yps2':float(seq[n:min(len(seq),n+4),5].max()),
    }
    return f,[{'time_s':t,'angle_deg':a,'depth_yd':float(xy[i,0]),'speed_yps':float(seq[i,4])} for t,a,i in cuts]

def dtw(a,b,band=.25):
    """Mean squared yard-distance along optimal time-warp path; time/depth kept unscaled."""
    a=np.asarray(a,float);b=np.asarray(b,float)
    a=a[np.isfinite(a).all(1)];b=b[np.isfinite(b).all(1)]
    if not len(a) or not len(b):return float('inf')
    radius=max(abs(len(a)-len(b)),int(max(len(a),len(b))*band))
    prev=np.full(len(b)+1,np.inf);prev[0]=0;counts=np.zeros(len(b)+1,int)
    for i in range(1,len(a)+1):
        row=np.full(len(b)+1,np.inf);new_counts=np.zeros(len(b)+1,int)
        for j in range(max(1,i-radius),min(len(b),i+radius)+1):
            vals=[prev[j],row[j-1],prev[j-1]];k=int(np.argmin(vals))
            row[j]=float(np.sum((a[i-1]-b[j-1])**2))+vals[k]
            new_counts[j]=[counts[j],new_counts[j-1],counts[j-1]][k]+1
        prev,counts=row,new_counts
    return float(np.sqrt(prev[-1]/max(1,counts[-1])))
