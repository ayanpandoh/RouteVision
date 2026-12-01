"""Prepare a continuous NFL in-game starter excerpt; preserve source provenance.
Requires data/videos/candidates/Devin_Singletary_touchdown.webm (Ryan Dickey, CC BY 2.0).
First 285 frames (9.5 seconds) show snap through score; no cuts or synthetic frames.
"""
from pathlib import Path
import cv2
from routevision.tracking import run_tracking
from routevision.presets import PRESETS, MOVING
from api.workspace import Workspace

clip='NFL_Bills_Bears_Singletary_Touchdown_2021.mp4'
path=Path('data/videos')/clip
c=cv2.VideoCapture('data/videos/candidates/Devin_Singletary_touchdown.webm')
w=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'avc1'),30,(1920,1080))
assert w.isOpened(), 'H264 encoder unavailable'
for i in range(285):
    ok,f=c.read()
    assert ok, f'Source ended at {i}'
    w.write(f)
w.release();c.release()
ws=Workspace()
# Broad image-space band, not a field calibration. The handheld pan still admits sideline personnel.
roi={'include':[[0,.62],[1,.62],[1,.98],[0,.98]],'exclude':[]}
ws.save_roi(clip,roi)
print(run_tracking(str(path),'models/player_best.pt','data/cache',imgsz=1280,cfg=PRESETS[MOVING],roi=roi),flush=True)
