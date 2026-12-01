"""Extract the user-supplied route-following replay; preserve source frame provenance."""
import cv2,json
from pathlib import Path
from routevision.tracking import run_tracking
from routevision.presets import PRESETS,MOVING
src='data/videos/OBJ_Every_Angle.mp4';dst='data/videos/OBJ_Route_Following_Replay.mp4'
c=cv2.VideoCapture(src);fps=c.get(5);start=round(79.5*fps);end=round(86.8*fps);c.set(1,start)
w=cv2.VideoWriter(dst,cv2.VideoWriter_fourcc(*'avc1'),fps,(640,360));assert w.isOpened()
for f in range(start,end):
 ok,im=c.read();assert ok;w.write(im)
w.release();c.release()
Path('data/videos/OBJ_Route_Following_Replay.source.json').write_text(json.dumps({'url':'https://www.youtube.com/watch?v=818_M8gOnqQ','source':src,'first_frame':start,'end_exclusive':end,'fps':fps,'note':'NFL footage, not Creative Commons. Replay speed/time alignment must be reviewed.'},indent=2))
print(run_tracking(dst,'models/player_best.pt','data/cache',imgsz=1280,cfg=PRESETS[MOVING]),flush=True)
