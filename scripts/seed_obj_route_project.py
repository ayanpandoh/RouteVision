"""Import real opening calibration/tracks and the supplied replay as editable views.
Replay foot annotations are saved but excluded from field output until calibrated and aligned.
Never invent off-screen field positions.
"""
import json
from pathlib import Path
import numpy as np
from routevision.calibration import apply_homography
from routevision.multiview import Project,build_project
from api.workspace import Workspace
ws=Workspace();s=json.loads(Path('frontend/public/demo/spatial.json').read_text());info=ws.info('NFL_OBJ_Cowboys_2014.mp4');rinfo=ws.info('OBJ_Route_Following_Replay.mp4')
field=s['landmarks']['field'];cal=[]
for f,data in enumerate(s['frames']):
 if data:
  px=apply_homography(np.linalg.inv(np.array(data['H'])),field)
  if all(0<=x<=640 and 0<=y<=360 for x,y in px):cal.append({'frame':f,'points':[{'pixel':p.tolist(),'field':q} for p,q in zip(px,field)]})
# The original reference points leave the viewport late in the opening pan.
# Use projected in-image field intersections for each frame, retaining their calibration provenance.
for f,data in enumerate(s['frames']):
 if data and not any(c['frame']==f for c in cal):
  ff=[[x,y] for x in [50,55,60] for y in [23.5833,29.75]];px=apply_homography(np.linalg.inv(np.array(data['H'])),ff)
  cal.append({'frame':f,'points':[{'pixel':p.tolist(),'field':q} for p,q in zip(px,ff)]})
base={'id':'broadcast','name':'Broadcast opening','clip':'NFL_OBJ_Cowboys_2014.mp4','start':0,'end':329,'anchors':[{'frame':0,'time':0},{'frame':329,'time':329/info['fps']}],'alignment_confirmed':True,'calibrations':cal,'links':[{'analysis':'tracks_df557d5ff3f0','track':tid,'role':role,'start':0,'end':95} for tid,role in [(1,'receiver'),(13,'defender')]],'notes':'Experimental existing calibration, frame 0 landmarks propagated per frame. Visual checks at 0, 60, 80, 95. No extrapolation after frame 95.'}
# Visible feet in exact source frames at 80,82,84 seconds; corrections are editable.
source=json.loads(Path('data/videos/OBJ_Route_Following_Replay.source.json').read_text());observations=[]
for sec,rx,cb in [(80,(425,141),(345,152)),(82,(335,258),(190,338)),(84,(418,254),(400,273))]:
 f=round(sec*rinfo['fps'])-source['first_frame']
 for role,pixel in [('receiver',rx),('defender',cb)]:observations.append({'frame':f,'role':role,'pixel':pixel})
replay={'id':'sideline','name':'Route-following replay','clip':'OBJ_Route_Following_Replay.mp4','start':0,'end':rinfo['n_frames']-1,'anchors':[{'frame':0,'time':2.2},{'frame':rinfo['n_frames']-1,'time':9.5}],'alignment_confirmed':False,'observations':observations,'notes':'Source: https://www.youtube.com/watch?v=818_M8gOnqQ approximately 79.5–86.8s. Receiver #13 and defender #39 visible. Suggested timing is NOT confirmed; match shared events before combining. Three manually clicked foot pairs; no field coordinates asserted. Calibrate each moving-camera segment before generating yard distances.'}
p=Project.model_validate({'name':'OBJ · broadcast + route-following replay','views':[base,replay]});root=ws.p.cache/'route_projects';root.mkdir(exist_ok=True)
target=root/'obj-multiview.json'
if target.exists():raise SystemExit('Project exists; will not overwrite user edits')
target.write_text(p.model_dump_json(indent=2));g=build_project(p,lambda aid,clip:ws.tracks(aid));(root/'welcome.snapshot').write_text(json.dumps(g,allow_nan=False));print(len(g['samples']),g['warnings'])
