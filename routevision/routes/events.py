"""Motion onset suggestions in image space. All events require manual review."""
import numpy as np

def snap_candidate(tracks,fps):
 if tracks.empty:return {'frame':None,'method':'unavailable','review_required':True}
 frame_motion={}
 for _,g in tracks.groupby('track_id'):
  g=g.sort_values('frame');dt=np.diff(g.frame)
  delta=np.hypot(np.diff(g.foot_x),np.diff(g.foot_y))/np.maximum(1,(g.y2-g.y1).to_numpy()[1:])
  for f,m,step in zip(g.frame.iloc[1:],delta,dt):
   if step==1:frame_motion.setdefault(int(f),[]).append(float(m))
 rows=[(f,float(np.median(v))) for f,v in sorted(frame_motion.items()) if len(v)>=4]
 if len(rows)<10:return {'frame':None,'method':'insufficient persistent tracks','review_required':True}
 f=np.array([r[0] for r in rows]);m=np.array([r[1] for r in rows]);w=max(2,int(fps*.2))
 base=np.median(m[:max(w,5)]);scale=np.median(np.abs(m-base))
 threshold=max(.025,base+3*max(scale,.002))
 onset=next((int(f[i]) for i in range(w,len(m)-w) if np.median(m[i:i+w])>threshold and np.median(m[i-w:i])<=threshold),None)
 return {'frame':onset,'method':'image-motion onset heuristic','review_required':True,'limitation':'Camera pans, presnap motion and an already-started clip can invalidate this suggestion. No measured event accuracy.'}
