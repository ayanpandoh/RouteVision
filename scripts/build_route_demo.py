"""Precompute the website route demonstration from the saved analysis. Reads real tracker output, the saved
calibration and the trained route model; writes frontend/public/demo/route/route.json. No GPU needed at view time."""
import json,cv2,numpy as np,pandas as pd
from scipy.signal import savgol_filter
from fastapi.testclient import TestClient
from api.main import create_app
A='tracks_1eff3a5c0001';RX=1001;SNAP=46;END=108
c=TestClient(create_app(dist=None))
fr=c.get(f'/api/analyses/{A}/frames').json();n=fr['n_frames'];fps=fr['fps']
cal=c.get(f'/api/analyses/{A}/calibration').json()
t=pd.read_csv(f'data/cache/{A}.csv')
from api.main import create_app as _c
import routevision.calibration as C
saved=cal['saved'];cobj,_=C.fit_calibration(saved['points'],saved['mode']);H=np.asarray(cobj.H_at(0),dtype=np.float64)
def field(px,py):
    q=cv2.perspectiveTransform(np.array([[[px,py]]],dtype=np.float64),H)[0,0];return float(q[0]),float(q[1])
team={}
for f,rows in fr['frames'].items():
    for r in rows:team.setdefault(r[0],r[5])
rteam=team.get(6,team.get(RX))
rx=t[t.track_id==RX].set_index('frame').reindex(range(n)).interpolate(limit_direction='both')
rf=np.array([field(a,b) for a,b in zip(rx.foot_x,rx.foot_y)])
sp=np.hypot(*np.gradient(rf,axis=0).T)*fps;sp=savgol_filter(sp,9,2)
frames=[];seps=[]
for i in range(n):
    rows=[]
    for r in t[(t.frame==i)&(t.track_id<1000)].itertuples():
        fx,fy=field(r.foot_x,r.foot_y);tm=team.get(r.track_id,-1)
        rows.append([int(r.track_id),round(r.x1,1),round(r.y1,1),round(r.x2,1),round(r.y2,1),int(tm),round(fx,2),round(fy,2)])
    opp=[(np.hypot(r[6]-rf[i,0],r[7]-rf[i,1]),r[0]) for r in rows if r[5]!=rteam and r[5]!=-1]
    d=min(opp) if opp else (None,None);seps.append(None if d[0] is None else round(float(d[0]),2))
    frames.append({'p':rows,'r':[round(rx.x1[i],1),round(rx.y1[i],1),round(rx.x2[i],1),round(rx.y2[i],1)],'f':[round(rf[i,0],2),round(rf[i,1],2)],'v':round(float(sp[i]),2),'s':seps[-1]})
body={'analysis':A,'track':RX,'snap_frame':SNAP,'endpoint_frame':END,'direction':1,'partial':True}
r0=c.post('/api/routes/infer',json=body).json();label=r0['classification']['predictions'][0]['label']
r=c.post('/api/routes/infer',json={**body,'route_label':label}).json()
co=r['cohort'];keep=['depth_yd','width_yd','path_length_yd','duration_s','peak_speed_yps','break_angle_deg','time_to_break_s']
out={'meta':{'receiver_team':int(rteam),'title':'Receiver route from broadcast-style all-22 film','player':'Wide receiver #18 (identified visually; tracker IDs were manually linked)','source':'NFL Pro all-22 style cutup uploaded to YouTube (https://www.youtube.com/watch?v=j62i9Fnjkyo), 60.2 to 63.9 s. Not Creative Commons.','calibration':{'status':'approximate_unvalidated','landmarks':len(saved['points']),'mean_fit_residual_yd':cal['status']['errors']['0']['mean']},'assist':['Receiver chosen manually','Tracker IDs 6, 117 and 585 linked by hand across a detection gap; gap boxes are low-confidence detections','Field calibration from 8 hand-placed yard-line and hash-mark landmarks','Path smoothed with a Savitzky-Golay filter'],'warnings':r['warnings']},
 'fps':fps,'n':n,'width':fr['width'],'height':fr['height'],'snap':SNAP,'end':END,
 'frames':frames,'trajectory':[[round(a,2),round(b,2),round(c_,2)] for a,b,c_,m in r['trajectory']],
 'prediction':{'model':r['classification']['model'],'top':r['classification']['predictions'],'label':r['classification']['label'],'threshold':r['classification']['threshold'],'note':r['classification']['warning'],'breaks':r['breaks']},
 'metrics':{k:round(r['metrics'][k],2) for k in keep if k in r['metrics']},
 'cohort':{'label':co['label'],'n':co['n'],'games':co['games'],'stats':{k:v for k,v in co['statistics'].items() if k in keep},'bands':co['variation'],'note':co['interpretation']},
 'neighbors':[{'label':h['label'],'position':h['position'],'season':h['season'],'duration_s':round(h['duration_s'],1),'depth_yd':round(h['depth_yd'],1),'dtw_yd':round(h['dtw_distance_yd'],2)} for h in r['historical']]}
json.dump(out,open('frontend/public/demo/route/route.json','w'),separators=(',',':'))
print(label,len(json.dumps(out))//1024,'KB',out['metrics'],out['neighbors'][:2],seps[SNAP:END:15])
