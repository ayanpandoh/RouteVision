"""Render annotated frame montages so a human can follow identifiable players and judge ID continuity.
Usage: PYTHONPATH=. python scripts/render_continuity.py <video> <roi.json|-> [f0 f1 step]
Writes docs/validation/continuity_{legacy,botsort_gmc}.jpg. Manual validation, NOT a metric."""
import glob, sys
import cv2, numpy as np, pandas as pd
from routevision.roi import load_roi
from routevision.tracking import TrackerConfig as C, track_detections

video = sys.argv[1]; roi = load_roi(sys.argv[2]) if sys.argv[2] != "-" else None
f0, f1, step = (int(x) for x in sys.argv[3:6]) if len(sys.argv) >= 6 else (400, 520, 15)
dets = pd.read_csv(sorted(glob.glob("data/cache/dets_*.csv"))[-1])
D = dict(det_conf=0.10, track_high_thresh=0.25, track_low_thresh=0.10, new_track_thresh=0.25)
runs = {"legacy": (C(det_conf=0.25, track_high_thresh=0.25, track_low_thresh=0.25, new_track_thresh=0.25), None),
        "botsort_gmc": (C(tracker_type="botsort", gmc_method="sparseOptFlow", track_buffer=90, **D), roi)}
frames = list(range(f0, f1 + 1, step)); cap = cv2.VideoCapture(video)
for name, (cfg, r) in runs.items():
    df, _ = track_detections(video, dets, cfg, r)
    tiles = []
    for f in frames:
        cap.set(1, f); ok, im = cap.read()
        for b in df[df.frame == f].itertuples():
            cv2.rectangle(im, (int(b.x1), int(b.y1)), (int(b.x2), int(b.y2)), (0, 255, 255), 3)
            cv2.putText(im, str(int(b.track_id)), (int(b.x1), int(b.y1) - 6), 0, 1.6, (0, 255, 255), 4)
        crop = im[420:800, 0:1300]; cv2.putText(crop, f"f{f}", (10, 40), 0, 1.4, (255, 255, 255), 4)
        tiles.append(cv2.resize(crop, (640, 187)))
    while len(tiles) % 3: tiles.append(np.zeros_like(tiles[0]))
    cv2.imwrite(f"docs/validation/continuity_{name}.jpg", np.vstack([np.hstack(tiles[i:i + 3]) for i in range(0, len(tiles), 3)]))
    print(name, "tracks in window:", df[df.frame.between(f0, f1)].track_id.nunique())
