"""Experimental, bounded OBJ field projection. No extrapolation beyond frame 95.
Manual field landmarks at frame zero + planar ORB/RANSAC registration per frame.
This is a visual estimate, not externally validated field tracking.
"""
import json
from pathlib import Path
import cv2
import numpy as np
from routevision.calibration import estimate_homography, apply_homography, reprojection_error

OUT=Path('frontend/public/demo')
d=json.loads((OUT/'demo.json').read_text())
# 40/50 yard lines at the far sideline and both NFL hash rows.
# X includes the ten-yard end zone; Y runs from the far sideline.
pixel=np.array([[306,8],[489,9],[264,126],[487,130],[248,169],[485,173]],float)
field=np.array([[50,0],[60,0],[50,23.5833],[60,23.5833],[50,29.75],[60,29.75]],float)
H0=estimate_homography(pixel,field,robust=False)
cap=cv2.VideoCapture('data/videos/NFL_OBJ_Cowboys_2014.mp4');ok,base=cap.read();assert ok
orb=cv2.ORB_create(nfeatures=3500,edgeThreshold=10,fastThreshold=8)
def features(im,rows):
 hsv=cv2.cvtColor(im,cv2.COLOR_BGR2HSV)
 # Only field interior. Exclude tracked people and broadcast score overlay.
 mask=cv2.inRange(hsv,np.array([15,25,35]),np.array([95,255,255]))
 mask[:12]=0;mask[310:]=0
 for r in rows:
  x1,y1,x2,y2=map(int,r[1:5]);cv2.rectangle(mask,(max(0,x1-5),max(0,y1-5)),(min(639,x2+5),min(359,y2+5)),0,-1)
 return orb.detectAndCompute(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),mask)
k0,de0=features(base,d['frames'][0]);matcher=cv2.BFMatcher(cv2.NORM_HAMMING)
frames=[]; quality=[]
for f in range(d['n']):
 if f==0:im=base
 else:
  ok,im=cap.read()
  if not ok:break
 result=None
 if f<=95:
  if f==0:warp=np.eye(3);inliers=None;err=None
  else:
   k,de=features(im,d['frames'][f]);matches=matcher.knnMatch(de0,de,k=2) if de is not None else []
   good=[a for a,b in matches if a.distance<.7*b.distance]
   warp=None;inliers=0;err=None
   if len(good)>=12:
    a=np.float32([k0[m.queryIdx].pt for m in good]);b=np.float32([k[m.trainIdx].pt for m in good])
    warp,mask=cv2.findHomography(a,b,cv2.RANSAC,2.)
    if warp is not None:
     inliers=int(mask.sum());pred=apply_homography(warp,a);err=float(np.median(np.linalg.norm(pred[mask.ravel()>0]-b[mask.ravel()>0],axis=1)))
  if warp is not None and (f==0 or (inliers>=12 and err<=1.5)):
   H=H0@np.linalg.inv(warp)
   players=[]
   for r in d['frames'][f]:
    x,y=apply_homography(H,[[(r[1]+r[3])/2,r[4]]])[0]
    if 10<=x<=110 and 0<=y<=53.3333:players.append([r[0],round(float(x),3),round(float(y),3),r[5]])
   pair={r[0]:r for r in players};sep=None
   if 1 in pair and 13 in pair:sep=round(float(np.linalg.norm(np.array(pair[1][1:3])-np.array(pair[13][1:3]))),2)
   result={'players':players,'separation':sep,'H':H.tolist()}
   quality.append({'frame':f,'inliers':inliers,'median_registration_error_px':err})
   if f in (0,80,95):
    inv=np.linalg.inv(H)
    for x in range(40,66,5):
     pts=apply_homography(inv,[[x,0],[x,53.3333]]).round().astype(int)
     cv2.line(im,tuple(pts[0]),tuple(pts[1]),(0,255,255),1)
    for y in [0,23.5833,29.75]:
     pts=apply_homography(inv,[[40,y],[65,y]]).round().astype(int);cv2.line(im,tuple(pts[0]),tuple(pts[1]),(0,255,0),1)
    cv2.imwrite(f'/tmp/obj-calibration-{f}.jpg',im)
 frames.append(result)
cap.release()
output={'status':'experimental','valid_range':[0,95],'receiver_track':1,'defender_track':13,'pair_description':'Far-side receiver and covering defender, visually checked at frames 0, 60, 80 and 95; jersey identity not independently verified.', 'landmarks':{'pixel':pixel.tolist(),'field':field.tolist(),'fit_residual_yd':reprojection_error(H0,pixel,field)},'method':'Manual frame-zero field landmarks; per-frame ORB/RANSAC planar camera registration. Bounding-box foot points. No interpolation across missing observations; no extrapolation past frame 95.','frames':frames,'registration':quality}
(OUT/'spatial.json').write_text(json.dumps(output,allow_nan=False,separators=(',',':')))
print('calibrated frames',len(quality),'landmark fit',output['landmarks']['fit_residual_yd'])
print('pair samples',sum(f is not None and f['separation'] is not None for f in frames))
