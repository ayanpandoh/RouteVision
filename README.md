# RouteVision AI

Football route and separation analytics from video: detect and track players, split teams by jersey colour, map pixels to estimated field yards with a manually calibrated homography, and compute receiver route, speed and separation metrics, in a desktop analytics workspace (React frontend, FastAPI backend).

**Current handoff:** [CLAUDE_HANDOFF.md](CLAUDE_HANDOFF.md) records the verified state, real results, launch commands and next priorities as of 30 November 2026. Read it before resuming development.

**Route research expansion:** Route Lab (`/#/workspace/research`) now includes a real NFL trajectory library, historical comparisons, independently gated video inference and saved model evaluations. Models were trained on 4,226 source-labeled BDB 2021 Week 1 routes; the selected GRU scored 61.59% accuracy / 0.5677 macro F1 on held-out games and 63.14% / 0.5882 on a frozen Week 2 evaluation. These are tracking-chip results, not video-domain accuracy. BDB 2025 was withdrawn by its host. Current OBJ footage lacks independent calibration validation, so physical measurements are withheld. See the [research report](docs/research/ROUTE_RESEARCH_REPORT.md), [reproduction guide](docs/research/REPRODUCING.md) and [verification record](results/research/verification.json).

## What is validated and what is experimental
| Stage | Status | Basis |
|---|---|---|
| Player detection | **Validated** (small set) | Fine-tuned YOLO scored on a held-out test split: mAP50 0.943 vs 0.465 pretrained. 28 test images, possible leakage. |
| Player tracking | **Measured, not validated** | Fragmentation and speed benchmarked on one handheld clip. No ground-truth identities, so no accuracy claim. |
| Team assignment | **Heuristic** | Colour clustering, spot-checked by eye on one clip. Manual correction is part of the workflow. |
| Field calibration | **Experimental** | Math unit-tested on known geometry. Accuracy on real footage unmeasured. |
| Routes, speed, separation | **Experimental** | Inherit every upstream error. Not validated on real footage. |

The OBJ demo includes experimental field projections for a bounded opening segment of real broadcast footage. Physical-position accuracy has not been validated. The later replay remains withheld until its timing and calibration are reviewed.

Open **Route Builder** to align camera views, calibrate landmarks, link tracked players, generate a field graphic and publish it to the welcome page. See [Route Builder instructions](docs/ROUTE_BUILDER.md).

## Quickstart
**1. Install** (Python 3.11; 3.14 lacked PyTorch/Ultralytics wheels when checked; Node 20+):
```bash
cd RouteVisionAI                          # the project folder
uv venv --python 3.11 .venv
uv pip install -p .venv/bin/python -r requirements.txt
npm --prefix frontend install
```
(A plain `python3.11 -m venv` plus `pip install -r requirements.txt` should also work; only the `uv` route was tested.) The compute device is chosen automatically: CUDA, then Apple MPS, then CPU.

**2. Launch** (one port; builds the frontend on first run):
```bash
scripts/serve.sh            # http://127.0.0.1:8000
```
For development with hot reload, run the API and the dev server separately:
```bash
.venv/bin/uvicorn api.main:app --port 8000
npm --prefix frontend run dev       # http://127.0.0.1:5173 (proxies /api to :8000)
```

**3. Add footage.** Use **Upload** in the toolbar (MP4, MOV or WebM) or copy files into `data/videos/`. Footage must be yours to use; `scripts/fetch_commons.py "File:<name>.webm"` downloads Wikimedia Commons clips and records their licence in `data/videos/ATTRIBUTION.md`.

**4. Detect and track.** Pick a **Detector** and **Tracker** in the toolbar (`models/player_best.pt` is the football fine-tuned model; it is not shipped, see *Fine-tune and evaluate*, so choose `yolo11s.pt`, which downloads automatically) and press **Run**. Detection results are cached, so changing the tracker or region does not run the detector again. Status shows in the toolbar; finished runs appear in the **Analysis** menu and under **Settings**.

**5. Review in the Film Room.** Space plays and pauses, arrow keys step one frame (Shift for one second), and the timeline scrubs; drag its end handles to set the **play window** that playback loops in and that metrics are computed over. Click a player in the video, on the field or in the **In frame** list to select (Shift-click to add). Overlays, field positions and charts follow the same clock.

**6. Calibrate the field** (**Settings** panel in the Film Room, or the **Calibrate** mode). The field uses NFL tracking coordinates: **X runs 10 to 110** (goal lines at X=10 and X=110, so midfield is X=60 and a team's 40-yard line is X=50 or X=70 depending on side) and **Y runs 0 to 53.3**. Treat the sideline nearest the camera as `near sideline` (Y=0) and let X increase from camera-left to camera-right.
1. Choose **Fixed** (one homography for the clip) or **Keyframes** if the panel warns the camera moves.
2. Switch to **Calibrate**, scrub to a frame with clear markings, and **click** a landmark (a yard line meeting a hash mark or sideline).
3. Choose its **Yard line** and **Lateral** line, then **Add landmark**. The mini field shows what you chose.
4. Add **at least four well-spread, non-collinear points** (for Keyframes: four on each of several frames, close together while the camera moves).
5. Read the reprojection error: it is measured **at your clicked points only**, not elsewhere on the field.

**7. Region of interest (optional).** Switch to **Region**, click around the playing area, **Save region**, then tick **Region** in the toolbar before the next Run. A static region only suits a fixed camera.

**8. Analyse players.** **Player Analysis** lists every track with jersey colour, team, role and (once calibrated) route depth, top speed and nearest-opponent separation. Change a track's team in its row, set which team is the offense and its direction, ignore short fragments in bulk, and select a track to see its route, separation and speed over the play window. **Export** (toolbar) downloads field coordinates, selected-player metrics (CSV) or the annotated clip.

**Troubleshooting.** "Camera moves" means a single homography is invalid. A speed marked above 12 yd/s means tracking jumps or calibration error. Hundreds of tracks for 22 players is expected on difficult footage (see results below).

## Interface
The welcome page leads to a desktop workspace: **Film Room** (video, synchronized field, timeline and settings), **Route Builder** (reviewed camera alignment and graphic generation), **Route Lab** (historical trajectories and route-recognition research), **Player Analysis**, **Model Evaluation** and **Settings**. React, TypeScript and Tailwind in `frontend/` are served by a FastAPI layer in `api/` that reuses the `routevision` modules. Why this stack and the design decisions are in [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md).

## Architecture
```
clip -> detect once (YOLO, cached dets_*.csv) -> ROI filter -> tracker (ByteTrack / BoT-SORT) -> tracks_*.csv (+ meta sidecar)
     -> teams (Lab-colour KMeans + manual overrides) -> calibration (landmarks -> homography, fixed or keyframes)
     -> field coords (yards) -> metrics (route, speed, nearest-opponent separation)
     -> api/ (FastAPI: clips, jobs, frames, tracks, receiver, calibration, exports, evaluation) -> frontend/ (React)
```
| Module | Concept |
|---|---|
| `routevision/detection.py`, `tracking.py` | detector run once and cached; tracker configs replayed on cached detections; ByteTrack's low-score second pass; BoT-SORT camera-motion compensation and optional ReID |
| `routevision/roi.py` | polygon include / exclude filter on foot points, before tracking |
| `routevision/camera_motion.py` | sparse optical-flow drift estimate to flag clips that are not fixed |
| `routevision/teams.py` | torso crop, grass mask, median Lab colour, KMeans, manual overrides |
| `routevision/calibration.py` | planar homography via normalised DLT + RANSAC; fixed and keyframe providers |
| `routevision/metrics.py` | Savitzky-Golay smoothing, speed, route depth, separation |
| `routevision/evaluation.py`, `train.py`, `dataprep.py` | transfer learning, scene-grouped split, precision/recall/mAP50/mAP50-95 |
| `api/workspace.py`, `api/jobs.py`, `api/main.py` | files on disk to JSON, background tracking jobs, HTTP routes (OpenAPI at `/api/docs`) |
| `frontend/src` | state (`state/`), custom SVG charts (`components/charts.tsx`), synced video stage (`components/VideoStage.tsx`), pages (`pages/`) |

## Results
Everything below is produced by code in this repo and shown on the **Model Evaluation** screen.

### Detector: pretrained vs fine-tuned (held-out test, 28 images, ~510 boxes, imgsz 640)
Pretrained = `yolo11s.pt` (COCO, `person` only). Fine-tuned = same architecture, backbone frozen 60 epochs then unfrozen 20 at lr 1e-4.

| Metric | Pretrained baseline | Fine-tuned | Delta |
|---|---|---|---|
| Precision | 0.446 | 0.907 | +0.461 |
| Recall | 0.637 | 0.912 | +0.275 |
| mAP50 | 0.465 | 0.943 | +0.478 |
| mAP50-95 | 0.245 | 0.540 | +0.296 |

Read this with the dataset limitations below: the baseline is penalised for detecting spectators the dataset does not label, the test set is tiny, and some leakage may remain.

### Tracker benchmark (one handheld clip; behavioural proxies, **not accuracy**)
Clip: *Kickoff Baker v Benedictine 2014* (Wikimedia Commons, CC BY-SA 4.0, by Paulmcdonald; `data/videos/ATTRIBUTION.md`), 943 frames, 1080p. Same cached detections for every row. Full table and the manual continuity check: [docs/TRACKING_VALIDATION.md](docs/TRACKING_VALIDATION.md).

| Config | Tracks | Median length (frames) | Tracks >=100 frames | Tracker ms/frame |
|---|---|---|---|---|
| byte_legacy_conf0.25 | 438 | 7 | 22 | 0.7 |
| byte_default | 424 | 10 | 27 | 0.8 |
| byte_buf90 | 387 | 11 | 34 | 1.0 |
| bot_gmc_none | 408 | 11 | 30 | 0.8 |
| bot_gmc_sparse | 305 | 15 | 41 | 7.1 |
| bot_gmc_sparse_reid | 352 | 12 | 44 | 59.0 |
| bot_gmc_sparse_buf90 | 272 | 17 | 44 | 7.0 |
| bot_gmc_sparse_buf90+ROI | 178 | 18 | 33 | 6.8 |

- A 22-player scene yields hundreds of tracks: **IDs fragment heavily** here (small players, occlusion, handheld camera, bench and crowd detections).
- Camera-motion compensation reduced track count by about a quarter on this handheld clip; an ImageNet-backbone ReID did not help and was about 8x slower.
- **Fewer tracks is not proof of fewer ID switches.** A manual check of identifiable players found a duplicate-ID artefact in the best configuration and an ID change for a distant player in both configurations (5 players, 9 sampled frames; a small judgement-based sample).
- ByteTrack's low-confidence second pass was off in my first runs (the tracker only received boxes with score >= 0.25). The benchmark corrects this.

## Dataset limitations
- **Tiny dataset.** 171 images in total (115 train / 28 val / 28 test after regrouping), one public Roboflow export (CC BY 4.0). The 28-image test set (~510 boxes) gives high-variance estimates; a different split would move the numbers.
- **Label-definition mismatch.** The dataset labels only on-field players (classes for yard-line numbers, referees, 'whitehat' and ball were dropped). The COCO baseline detects every 'person', including spectators and sideline staff; those count as false positives, so part of the baseline's low precision reflects the label convention, not only detector quality.
- **Possible train/test leakage.** The provided splits were NOT independent: every valid/test image had a near-duplicate scene in train. We regrouped by scene using thumbnail similarity (connected components), which is a heuristic: heavily augmented copies of the same photo may not be linked, so some leakage can remain and results may be optimistic.
- **Augmented duplicates.** The export contains several Roboflow-augmented copies of each source photo; they inflate the effective train size and may appear in the evaluation splits.
- **Narrow domain.** Images come from a small number of games/camera angles, 640x640 crops; generalisation to other leagues, All-22 footage, night games or different resolutions is unmeasured.
- **Model selection.** Best checkpoint chosen on the val split; test was used once for the final comparison. Metrics are Ultralytics val() at conf=0.001, IoU=0.6, imgsz=640; P/R are at the confidence maximising F1.

Footage sources checked: Kaggle NFL competition data (not used: usage restrictions not cleared for portfolio use), the MUVY dataset (not used: per-video licences are not verifiable, its "annotations" appear to be detector output, and most clips are crowd or handheld), and Wikimedia Commons (one usable clip, above).

## Camera motion, calibration and region of interest
- **Fixed camera (MVP):** one homography for the clip.
- **Moving camera (optional):** calibrate several keyframes; other frames use a linear blend of neighbouring keyframe matrices (clamped outside the range). This is an approximation: reprojection error is measured only at keyframes. Rigorous support (frame-to-frame feature homographies chained to keyframes) is future work.
- The app measures camera drift with sparse optical flow and flags clips that are not fixed (Tracking section of the Film Room settings panel).
- **ROI:** my first polygon dropped real on-field players when the handheld camera tilted; it was corrected and the mistake recorded in the benchmark. A static ROI cannot exclude a bench line that sits at the same depth as the field edge.

## Fine-tune and evaluate
Data: Roboflow Universe *American Football Player Detection* v3 (CC BY 4.0, needs a free API key to download). `routevision/dataprep.py` collapses it to one `player` class and rebuilds a scene-grouped split.
```bash
.venv/bin/python train.py --data data/datasets/aflb_player/data.yaml --base yolo11s.pt --epochs 60 --imgsz 640 --unfreeze-epochs 20
```
Writes `results/eval.json` and `models/player_best.pt`.

## Tests
```bash
.venv/bin/python -m pytest                 # backend and API (synthetic geometry with exact expected values)
.venv/bin/python -m pytest -m slow         # train/eval plumbing smoke test (synthetic data, numbers meaningless)
npm --prefix frontend test                 # frontend unit and component tests (Vitest)
npm --prefix frontend run typecheck
```
Synthetic data appears only in tests of the math and plumbing; no reported number comes from it.

## Other limitations
- **Occlusion:** crowded frames cause missed boxes; separation is to the nearest *tracked* defender, so misses overstate separation.
- **ID switches:** association is IoU/motion with weak appearance; IDs swap or fragment after occlusion or crossings. Receiver IDs are chosen manually.
- **Calibration:** accuracy depends on clicked landmarks; error grows far from the camera; lens distortion is ignored.
- **Ground plane:** only feet lie on the field plane; a clipped box bottom shifts the point.
- **Teams:** similar jerseys, officials and shadows confuse clustering.
- Sideline or endzone video cannot show all 22 players.

## Future work
Per-frame camera tracking chained to keyframes, football-specific ReID, automatic field-line detection for calibration, track merging, ground-truth tracking annotations to measure MOTA/IDF1, validation against Big Data Bowl tracking data on a licensed fixed-camera clip.
