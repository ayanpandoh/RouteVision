"""Precompute the 'what's ahead' upload preview: a regular (non all-22) phone-style clip of a non-professional athlete
running a 5-yard speed-out, with person detections, an automatically followed athlete and a camera-compensated trail.
Detector: the PRETRAINED yolo11s.pt (COCO person class). The football-tuned model was trained on small broadcast-distance
players and misses a large, motion-blurred athlete filmed from close range, so it is not used here."""
import json,subprocess,cv2,numpy as np,imageio_ffmpeg
from ultralytics import YOLO
from scipy.signal import savgol_filter
SRC='data/videos/candidates/nonpro/k3G12bIqbus.mp4';S,E=398,565;SC=0.75
OUT='frontend/public/demo/athlete/'
m=YOLO('yolo11s.pt');c=cv2.VideoCapture(SRC);fps=c.get(5);c.set(1,S)
W=int(c.get(3)*SC);H=int(c.get(4)*SC)
dets=[];A=[np.eye(3)];prev=None;vw=cv2.VideoWriter(OUT+'raw.mp4',cv2.VideoWriter_fourcc(*'mp4v'),fps,(W,H))
for i in range(S,E):
    ok,f=c.read()
    if not ok:break
    f=cv2.resize(f,(W,H));vw.write(f)
    r=m.predict(f,imgsz=960,conf=0.2,classes=[0],verbose=False)[0];row=[];mask=np.full(f.shape[:2],255,np.uint8)
    for b in r.boxes:
        x1,y1,x2,y2=[float(v) for v in b.xyxy[0]];row.append([x1,y1,x2,y2,float(b.conf)]);cv2.rectangle(mask,(int(x1)-6,int(y1)-6),(int(x2)+6,int(y2)+6),0,-1)
    dets.append(row);g=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY)
    if prev is not None:
        p0=cv2.goodFeaturesToTrack(prev[0],400,0.01,8,mask=prev[1]);T=np.eye(3)
        if p0 is not None and len(p0)>8:
            p1,st,_=cv2.calcOpticalFlowPyrLK(prev[0],g,p0,None);k=st.ravel()==1
            M,_=cv2.estimateAffinePartial2D(p1[k],p0[k],method=cv2.RANSAC,ransacReprojThreshold=2.5)
            if M is not None:T=np.vstack([M,[0,0,1]])
        A.append(A[-1]@T)
    prev=(g,mask)
vw.release();n=len(dets)
# follow the athlete: start from the largest confident person, then take the best overlapping/nearby box each frame
def area(b):return (b[2]-b[0])*(b[3]-b[1])
def iou(a,b):
    x1,y1=max(a[0],b[0]),max(a[1],b[1]);x2,y2=min(a[2],b[2]),min(a[3],b[3]);i=max(0,x2-x1)*max(0,y2-y1);return i/(area(a)+area(b)-i+1e-9)
tgt=[None]*n;cur=None
for i in range(n):
    cand=[b for b in dets[i] if b[4]>=0.3]
    if cur is None:
        if cand:cur=max(cand,key=area);tgt[i]=cur
        continue
    best=max(cand,key=lambda b:iou(cur,b),default=None)
    if best and iou(cur,best)>0.15:cur=best;tgt[i]=cur
    else:
        cx,cy=(cur[0]+cur[2])/2,(cur[1]+cur[3])/2;near=[b for b in cand if np.hypot((b[0]+b[2])/2-cx,(b[1]+b[3])/2-cy)<0.6*(cur[3]-cur[1]) and 0.5<area(b)/area(cur)<2]
        if near:cur=near[0];tgt[i]=cur
have=[i for i in range(n) if tgt[i]];print('followed',len(have),'of',n,have[:1],have[-1:])
fx=np.full((n,4),np.nan)
for i in have:fx[i]=tgt[i][:4]
idx=np.arange(n)
for k in range(4):ok_=~np.isnan(fx[:,k]);fx[:,k]=np.interp(idx,idx[ok_],fx[ok_,k])
lo,hi=have[0],have[-1]
for k in range(4):fx[lo:hi+1,k]=savgol_filter(fx[lo:hi+1,k],9,2)
bigs=[[round(v,1) for v in b[:5]] for b in []]
out={'fps':fps,'n':n,'width':W,'height':H,'first':lo,'last':hi,
 'dets':[[[round(v,1) for v in b[:5]] for b in row if b[4]>=0.3 and not (tgt[i] and iou(tgt[i],b)>0.6)] for i,row in enumerate(dets)],
 'target':[[round(float(v),1) for v in fx[i]] if lo<=i<=hi else None for i in range(n)],
 'cam':[[round(float(v),5) for v in a[:2].ravel()] for a in A],
 'meta':{'source':'The Drill Factory, "Route Running: 5 yard speed out" (https://www.youtube.com/watch?v=k3G12bIqbus), frames 398-564, phone-style single-camera training video of a non-professional athlete. Not Creative Commons.','detector':'pretrained yolo11s.pt, COCO person class, confidence 0.3 or higher','assist':['Athlete followed automatically by box overlap from the largest confident person; no hand placement','Trail compensated for camera motion with optical flow','No field calibration, speed or route metrics are computed for this clip']}}
json.dump(out,open(OUT+'replay.json','w'),separators=(',',':'))
subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-y','-loglevel','error','-i',OUT+'raw.mp4','-an','-c:v','libx264','-pix_fmt','yuv420p','-crf','26','-movflags','+faststart',OUT+'clip.mp4'],check=True)
import os;os.remove(OUT+'raw.mp4');print(os.path.getsize(OUT+'clip.mp4')//1024,'KB')
