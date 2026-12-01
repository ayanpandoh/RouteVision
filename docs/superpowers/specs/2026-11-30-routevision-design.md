# RouteVision AI — Design Spec

## Goal
Pipeline + Streamlit dashboard turning fixed-camera football video into tracked players,
team labels, field (yard) coordinates, and receiver route / separation metrics.
Portfolio project, ~8h. Real footage only for any reported result; synthetic data only in unit tests of math.

## Architecture (file-based stages, cached)
video -> detect+track (YOLO + ByteTrack) -> tracks.csv
      -> teams (HSV/Lab jersey KMeans + manual overrides JSON) -> teams.json
      -> calibration (manual landmarks -> homography H) -> calibration.json -> field_coords.csv
      -> metrics (route depth, speed, nearest-defender separation) -> metrics.csv
      -> dashboard (timeline slider, field plot, route + separation charts)
Cache key = hash(video bytes sample, weights, conf, imgsz, tracker); re-run only if absent.

## Modules
routevision/{device,io,detection,tracking,teams,calibration,metrics,viz,evaluation}.py, app.py,
train.py (fine-tune + eval CLI), tests/ per module.

## Scope decisions
- Fixed camera only; one homography per clip. Camera motion = future work.
- Detector class: COCO `person` for baseline; fine-tuned model has class `player`.
- Field frame: x = yards along field (0-120 incl. end zones), y = 0-53.33 across.
- Receiver IDs chosen manually in dashboard; defenders = other team's tracks.
- Device: CUDA > MPS > CPU.
- Eval: precision, recall, mAP50, mAP50-95 for baseline vs fine-tuned on same held-out split; numbers written to results/eval.json by code, never typed by hand.

## Known limitations (documented in README)
Occlusion; ID switches; camera motion invalidates H; calibration accuracy depends on clicked landmarks;
players above ground plane (feet) assumption; sideline/endzone views cannot see all 22; similar jersey colours.
