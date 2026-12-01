"""Run detect+track on a clip with given weights; print measured (not accuracy) statistics."""
import json, sys, time
import pandas as pd
from routevision.tracking import run_tracking, track_summary, video_info

video, weights, imgsz = sys.argv[1], sys.argv[2], int(sys.argv[3])
cls = (0,)
t = time.time()
p = run_tracking(video, weights, "data/cache", conf=0.25, imgsz=imgsz, classes=cls, force=True)
dt = time.time() - t
df = pd.read_csv(p); s = track_summary(df); info = video_info(video)
per_frame = df.groupby("frame").size()
out = dict(weights=weights, imgsz=imgsz, csv=str(p), frames=info["n_frames"], seconds=round(dt, 1),
           fps_processing=round(info["n_frames"] / dt, 2), detections=len(df), tracks=int(df.track_id.nunique()),
           median_track_len=float(s.n_frames.median()), tracks_ge_30f=int((s.n_frames >= 30).sum()),
           median_players_per_frame=float(per_frame.median()), max_players_per_frame=int(per_frame.max()),
           mean_gaps_per_track=float(s.gaps.mean()))
print(json.dumps(out)); open("results/track_stats.jsonl", "a").write(json.dumps(out) + "\n")
