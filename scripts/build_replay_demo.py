"""Detect, follow a chosen receiver (blue jersey, seeded by hand), estimate camera motion, and write the
precomputed welcome-page replay overlay. Detector: fine-tuned YOLO11s at low confidence; the target link is manual-assisted."""
import json,cv2,numpy as np
from ultralytics import YOLO
from scipy.signal import savgol_filter
VID='data/videos/OBJ_Route_Following_Replay.mp4';SEED=(50,(313,205))   # frame, approximate foot-area centre of the target at that frame (640x360)
m=YOLO('models/player_best.pt');c=cv2.VideoCapture(VID);fps=c.get(5);W=int(c.get(3));H=int(c.get(4))
frames=[];dets=[];A=[np.eye(3)]
prev=None
while True:
    ok,f=c.read()
    if not ok:break
    r=m.predict(f,imgsz=1280,conf=0.05,verbose=False)[0];hsv=cv2.cvtColor(f,cv2.COLOR_BGR2HSV);row=[]
    mask=np.full(f.shape[:2],255,np.uint8)
    for b in r.boxes:
        x1,y1,x2,y2=[int(round(v)) for v in b.xyxy[0].tolist()];x1=max(0,x1);y1=max(0,y1)
        cv2.rectangle(mask,(x1-6,y1-6),(x2+6,y2+6),0,-1)
        roi=hsv[y1:y1+max(1,int((y2-y1)*.6)),x1:x2]
        blue=float(((roi[...,0]>100)&(roi[...,0]<130)&(roi[...,1]>90)&(roi[...,2]>60)).mean()) if roi.size else 0
        row.append([x1,y1,x2,y2,float(b.conf),blue])
    dets.append(row)
    g=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY)
    if prev is not None:
        p0=cv2.goodFeaturesToTrack(prev[0],400,0.01,8,mask=prev[1])
        T=np.eye(3)
        if p0 is not None and len(p0)>8:
            p1,st,_=cv2.calcOpticalFlowPyrLK(prev[0],g,p0,None)
            ok_=st.ravel()==1
            M,_=cv2.estimateAffinePartial2D(p1[ok_],p0[ok_],method=cv2.RANSAC,ransacReprojThreshold=2.5)   # current frame -> previous frame
            if M is not None:T=np.vstack([M,[0,0,1]])
        A.append(A[-1]@T)
    prev=(g,mask)
n=len(dets)
def foot(b):return ((b[0]+b[2])/2,b[3])
# Hand-placed keyframes (frame, foot x, foot y, body height) read off the contact sheet at 640x360; each is snapped to a
# detector box with a blue jersey when one lies within 25 px, then positions are interpolated between keyframes.
KEY=[(0,460,127,73),(13,431,133,73),(26,373,224,87),(39,340,247,127),(52,360,220,113),(65,340,240,149),(78,367,233,120),(91,393,240,120),(104,380,247,120),(117,373,253,120),(130,280,247,120),(143,267,247,120),(150,275,250,125)]
def snap(i,fx_,fy_,h):
    best=None
    for b in dets[i]:
        bx,by=foot(b);d=np.hypot(bx-fx_,by-fy_)
        if d<25 and b[5]>0.1 and 0.6*h<=(b[3]-b[1])<=1.5*h and (best is None or d<best[0]):best=(d,b)
    if best:b=best[1];return [(b[0]+b[2])/2,b[3],b[3]-b[1],'det']
    return [fx_,fy_,h,'hand']
tgt=[None]*n
kp=[(i,)+tuple(snap(i,x,y,h)) for i,x,y,h in KEY]
print('keyframes snapped to detections:',sum(1 for k in kp if k[4]=='det'),'of',len(kp))
from scipy.interpolate import PchipInterpolator
ks=[k[0] for k in kp]
fxs=PchipInterpolator(ks,[k[1] for k in kp])(np.arange(ks[0],ks[-1]+1));fys=PchipInterpolator(ks,[k[2] for k in kp])(np.arange(ks[0],ks[-1]+1));hs=PchipInterpolator(ks,[k[3] for k in kp])(np.arange(ks[0],ks[-1]+1))
for j,i in enumerate(range(ks[0],ks[-1]+1)):
    w=0.42*hs[j];tgt[i]=[fxs[j]-w/2,fys[j]-hs[j],fxs[j]+w/2,fys[j],1.0,0]
have=[i for i in range(n) if tgt[i]]
print('target followed in',len(have),'of',n,'frames',have[0],'-',have[-1])
# fill gaps up to 8 frames by interpolation, smooth
fx=np.full((n,5),np.nan)
for i in have:fx[i]=[tgt[i][0],tgt[i][1],tgt[i][2],tgt[i][3],tgt[i][4]]
idx=np.arange(n)
for k in range(5):
    ok_=~np.isnan(fx[:,k]);fx[:,k]=np.interp(idx,idx[ok_],fx[ok_,k])
lo,hi=have[0],have[-1]
sm=fx.copy()
for k in range(4):sm[lo:hi+1,k]=savgol_filter(fx[lo:hi+1,k],9,2)
out={'fps':fps,'n':n,'width':W,'height':H,'first':lo,'last':hi,
 'dets':[[[round(v,1) for v in b[:5]] for b in row if b[4]>=0.25] for row in dets],
 'target':[[round(float(v),1) for v in sm[i,:4]] if lo<=i<=hi else None for i in range(n)],
 'cam':[[round(float(v),5) for v in a[:2].ravel()] for a in A],
 'meta':{'source':'NFL official every-angle upload (https://www.youtube.com/watch?v=818_M8gOnqQ), route-following replay excerpt. Not Creative Commons.','assist':['Receiver chosen by hand and followed with 13 hand-placed keyframes, snapped to a detector box when one was within 25 px, interpolated between','Other players: fine-tuned YOLO11s detections at confidence 0.25 or higher (the blurry replay defeats automatic following)','Camera motion estimated with optical flow so the trail stays attached to the field']}}
json.dump(out,open('frontend/public/demo/replay/replay.json','w'),separators=(',',':'))
import shutil;shutil.copy(VID,'frontend/public/demo/replay/clip.mp4')
