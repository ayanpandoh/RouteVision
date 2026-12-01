"""Build the welcome page's demo assets from the real clip and the real cached inference outputs. Nothing is simulated here.

Outputs (frontend/public/demo/): play.mp4 (5 s excerpt), still.jpg (a crowded frame), demo.json.
Field coordinates use a HAND-PLACED, UNVALIDATED approximate homography: 8 landmarks measured by eye on one frame
(four consecutive yard lines x the two hash-mark rows). Its residual at those landmarks is recorded in demo.json.
Usage: PYTHONPATH=. .venv/bin/python scripts/build_demo_assets.py"""
import json
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from api.workspace import Workspace
from routevision import calibration as cal
from routevision import metrics as mt

CLIP = "Kickoff_Baker_v_Benedictine_2014.webm"
AID = "tracks_75d8aac1dbaa"            # BoT-SORT + GMC + region, fine-tuned detector
F0, F1 = 60, 209                       # lowest camera-drift 5 s window found by optical flow (about 4% of frame width)
W_OUT, H_OUT = 1024, 576
OUT = Path("frontend/public/demo")
LM_PIX = [(361, 692), (461, 779), (521, 688), (682, 770), (676, 684), (885, 761), (953, 676), (1144, 751)]
LM_FLD = [(65, 29.75), (65, 23.58), (70, 29.75), (70, 23.58), (75, 29.75), (75, 23.58), (80, 29.75), (80, 23.58)]
STILL_FRAME = 400

ws = Workspace()
video = str(ws.clip_path(CLIP))
info = ws.info(CLIP)
s = W_OUT / info["width"]
tracks = ws.tracks(AID)
_, auto, ov, teams = ws.team_state(AID)

# ---- video excerpt (H.264)
OUT.mkdir(parents=True, exist_ok=True)
cap = cv2.VideoCapture(video); cap.set(cv2.CAP_PROP_POS_FRAMES, F0)
vw = cv2.VideoWriter(str(OUT / "play.mp4"), cv2.VideoWriter_fourcc(*"avc1"), info["fps"], (W_OUT, H_OUT))
for _ in range(F0, F1 + 1):
    ok, fr = cap.read()
    vw.write(cv2.resize(fr, (W_OUT, H_OUT), interpolation=cv2.INTER_AREA))
vw.release()
cap.set(cv2.CAP_PROP_POS_FRAMES, STILL_FRAME); ok, fr = cap.read()
cv2.imwrite(str(OUT / "still.jpg"), cv2.resize(fr, (W_OUT, H_OUT), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 84])

# ---- approximate homography and field positions
H = cal.estimate_homography(LM_PIX, LM_FLD, robust=False)
err = cal.reprojection_error(H, LM_PIX, LM_FLD)
C = cal.Calibration({0: H}, "fixed")
fdf = C.add_field_coords(tracks)
win = fdf[fdf.frame.between(F0, F1)]
keep = win.groupby("track_id").size()
keep = set(keep[keep >= 8].index)
frames = []
for f in range(F0, F1 + 1):
    g = win[(win.frame == f) & win.track_id.isin(keep)]
    frames.append([[int(r.track_id), round(r.x1 * s, 1), round(r.y1 * s, 1), round(r.x2 * s, 1), round(r.y2 * s, 1), int(teams.get(int(r.track_id), -1)),
                    round(float(r.fx), 2), round(float(r.fy), 2), round(float(r.conf), 2)] for r in g.itertuples()])

# ---- one tracked player's metrics over the window (the page labels these experimental)
fps = info["fps"]
# pick the player who covers the most ground with physically plausible speeds (not simply the longest track)
def metrics_of(t):
    try:
        p = mt.receiver_path(fdf, t, F0, F1)
    except ValueError:
        return None
    d = -1 if p.fx.iloc[-1] < p.fx.iloc[0] else 1
    return mt.route_metrics(p, fps, d)
cand = {t: metrics_of(t) for t in keep if teams.get(t, -1) >= 0}
cand = {t: m for t, m in cand.items() if m and m["n_frames"] >= 90 and m["implausible_speed_frames"] == 0}
runner = max(cand, key=lambda t: cand[t]["route_depth_yd"])
rteam = teams[runner]
path = mt.receiver_path(fdf, runner, F0, F1)
rm = mt.route_metrics(path, fps, -1 if path.fx.iloc[-1] < path.fx.iloc[0] else 1)
opp = [t for t in keep if teams.get(t, -1) == 1 - rteam]
sep = mt.separation_series(fdf, runner, opp, F0, F1)
player = {"id": int(runner), "team": int(rteam), "metrics": {k: (None if v is None else round(float(v), 2)) for k, v in {**rm, **mt.separation_summary(sep)}.items()},
          "path": [[int(f), round(float(x), 2), round(float(y), 2)] for f, x, y in zip(path.frame, path.fx, path.fy)],
          "separation": [[int(r.frame), round(float(r.separation_yd), 2), int(r.nearest_defender)] for r in sep.itertuples()],
          "speed": [[int(f), round(float(v), 2)] for f, v in zip(path.frame.iloc[1:], np.hypot(np.diff(path.fx), np.diff(path.fy)) * fps)]}

# ---- detector comparison on one crowded frame: cached raw detections from both models (score >= 0.25)
def boxes(df, f):
    g = df[(df.frame == f) & (df.conf >= 0.25)]
    return [[round(r.x1 * s, 1), round(r.y1 * s, 1), round(r.x2 * s, 1), round(r.y2 * s, 1), round(float(r.conf), 2)] for r in g.itertuples()]
cache = ws.p.cache
from routevision.io import cache_key
key = cache_key(video, weights="models/player_best.pt", imgsz=1280, conf_floor=0.05, classes=[0], max_frames=None, kind="dets")
ft_dets = pd.read_csv(cache / f"dets_{key}.csv")
pre = pd.read_csv(cache / "tracks_21556406ac86.csv")          # yolo11s pretrained, person class, ByteTrack, conf >= 0.25
compare = {"frame": STILL_FRAME, "pretrained": boxes(pre, STILL_FRAME), "finetuned": boxes(ft_dets, STILL_FRAME)}

# ---- jersey colour features (OpenCV 8-bit Lab) and the clusters the pipeline found
feats = ws.features(AID)
scatter = [{"id": int(i), "L": round(float(v[0]), 1), "a": round(float(v[1]) - 128, 1), "b": round(float(v[2]) - 128, 1), "team": int(teams.get(i, -1)), "auto": int(auto.get(i, -1))}
           for i, v in feats.items()]

out = {"fps": fps, "width": W_OUT, "height": H_OUT, "f0": F0, "f1": F1, "n": F1 - F0 + 1, "frames": frames,
       "columns": ["id", "x1", "y1", "x2", "y2", "team", "fx", "fy", "conf"],
       "calibration": {"pixel": [[round(x * s, 1), round(y * s, 1)] for x, y in LM_PIX], "field": LM_FLD, "mean_error_yd": round(err["mean"], 2), "max_error_yd": round(err["max"], 2),
                       "H": None},
       "player": player, "compare": compare, "teams": scatter,
       "source": {"analysis": AID, "clip": CLIP, "excerpt_frames": [F0, F1], "boxes_scaled_to": [W_OUT, H_OUT],
                  "attribution": "Kickoff Baker v Benedictine 2014, by Paulmcdonald, CC BY-SA 4.0, Wikimedia Commons"}}
# homography in OUTPUT pixel space (so the page can apply it to the scaled boxes' foot points)
Hs = H @ np.diag([1 / s, 1 / s, 1.0])
out["calibration"]["H"] = [[float(v) for v in row] for row in Hs]
(OUT / "demo.json").write_text(json.dumps(out, separators=(",", ":")))
print("excerpt", F0, F1, "tracks", len(keep), "runner", runner, "team", rteam, "calibration err", round(err["mean"], 2))
print("metrics", player["metrics"])
print("compare boxes pre/ft", len(compare["pretrained"]), len(compare["finetuned"]), "team points", len(scatter))
print("json KB", round((OUT / "demo.json").stat().st_size / 1024), "mp4 MB", round((OUT / "play.mp4").stat().st_size / 1e6, 2))
