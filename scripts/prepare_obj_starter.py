"""Prepare the user-selected OBJ regular-season excerpt, then run real inference.
Source download: official NFL YouTube zxbz3DDQzHU; not Creative Commons.
Keep source metadata under data/videos/candidates. No ground-truth identities.
"""
from pathlib import Path
import cv2
from routevision.tracking import run_tracking
from routevision.presets import PRESETS, MOVING

SOURCE = Path('data/videos/candidates/OBJ_Cowboys_2014_source.mp4')
CLIP = Path('data/videos/NFL_OBJ_Cowboys_2014.mp4')
c = cv2.VideoCapture(str(SOURCE))
fps = c.get(cv2.CAP_PROP_FPS)
w = cv2.VideoWriter(str(CLIP), cv2.VideoWriter_fourcc(*'avc1'), fps, (640,360))
assert w.isOpened(), 'H264 encoder unavailable'
for i in range(330):
    ok, frame = c.read()
    assert ok, f'Source ended at {i}'
    w.write(frame)
w.release(); c.release()
print(run_tracking(str(CLIP), 'models/player_best.pt', 'data/cache', imgsz=1280, cfg=PRESETS[MOVING]), flush=True)
