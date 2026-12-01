# RouteVision AI: project summary

## What was implemented
- **Pipeline modules** (`routevision/`): detection, tracking, ROI filter, camera-drift check, team clustering with manual overrides, homography calibration (fixed and keyframe), route / speed / separation metrics, visualisation, evaluation and training, dataset preparation.
- **Detector fine-tuning** (`train.py`): transfer learning from COCO-pretrained YOLO11s on a football player dataset, then a comparison against the pretrained baseline on the same held-out split.
- **Tracker benchmark** (`scripts/benchmark_trackers.py`): the detector runs once; ByteTrack and BoT-SORT configurations (confidence thresholds, track buffers, camera-motion compensation, appearance ReID, ROI) replay the same cached detections.
- **Frontend** (`frontend/`, `api/`): a React + TypeScript + Tailwind desktop workspace over a FastAPI layer that reuses the `routevision` modules. Film Room (video with synchronized overlays, top-down field, timeline, collapsible detection / tracking / calibration panel, region editor), Player Analysis (sortable table, in-row team correction, route / separation / speed), Model Evaluation, Settings; CSV and annotated-clip export. It replaced the earlier Streamlit dashboard; see `docs/DESIGN_SYSTEM.md`.
- **Tests:** backend and API tests on synthetic geometry with exact expected values, design-token tests (palette, contrast, annotation colours), a slow smoke test of the train/eval plumbing, and Vitest unit and component tests for the frontend.

## What was validated, and how
| Claim | Evidence | Strength |
|---|---|---|
| Fine-tuned detector beats the pretrained baseline | mAP50 0.943 vs 0.465; mAP50-95 0.540 vs 0.245; precision 0.907 vs 0.446; recall 0.912 vs 0.637 on a held-out split (`results/eval.json`) | **Small**: 28 test images; baseline penalised by label mismatch (spectators); possible residual leakage |
| The benchmark harness is equivalent to Ultralytics `model.track` | legacy config reproduces 438 tracks / median 7 / 80 long tracks exactly; automated as a test | Good |
| The app reproduces the benchmark | verified on the earlier Streamlit UI (178 tracks / median 18, identical to the benchmark row); the backend run path is unchanged | Good, not re-run on the new UI |
| Homography, keyframe blending, metrics, ROI filter, camera-drift estimate, team clustering | unit tests against known geometry and synthetic motion | Good for the math; says nothing about real-footage accuracy |
| Camera-motion compensation reduces fragmentation on a handheld clip | benchmark: 408 to 305 tracks (about 25% fewer), one clip | Suggestive only |
| UI works | headless launch (HTTP 200), AppTest, and manual browser inspection of every tab (calibration click-through actually performed) | Good |

## What is measured but not validated
- **Tracking.** Fragmentation, track length and speed on one handheld clip. There are no ground-truth identities, so identity accuracy (MOTA/IDF1) is unknown. A manual check of 5 identifiable players over 4 seconds found stable IDs for the lineup players, an ID change for a distant player in both configurations, and duplicate concurrent IDs in the best configuration. See `docs/TRACKING_VALIDATION.md`.
- **Teams.** Colour clustering (silhouette 0.51 on one clip), spot-checked by eye. Bench and staff are also labelled and need manual correction.

## What remains experimental
- **Field calibration, routes, speed and separation have never been run on real footage.** No fixed-camera clip with a usable licence was available. Their math is unit-tested; their accuracy is unmeasured. The keyframe blend for moving cameras is an approximation whose between-keyframe error is not measured.
- The Model Evaluation screen states this, experimental measurements carry an "Experimental" label wherever they appear (Film Room, Player Analysis, calibration panel), and the README states it.

## Mistakes found and corrected during this work
- ByteTrack's low-confidence second pass was disabled in my first runs (it only received boxes with score >= 0.25). Fixed and demonstrated by a unit test.
- My first static ROI polygon dropped real on-field players when the camera tilted. Found by rendering kept/dropped boxes; corrected; the bad rows remain in the benchmark labelled `ROI_v1_TOO_TIGHT`.
- The provided dataset splits leaked (near-duplicate scenes across train/test). Rebuilt by scene grouping, which is itself a heuristic.
- Interface issues found by inspecting it in a browser (earlier Streamlit UI and the current React UI): truncated names, clipped timeline labels, dead space around the video, an overcrowded toolbar and table header, an invalid SVG path on empty data, and an empty right column (now an In frame list).
- Footage: Kaggle NFL data not used (restrictions); MUVY not used (per-video licences unverifiable, "annotations" look like detector output, mostly crowd footage).

## Known limitations
Occlusion, ID switches and fragmentation, camera motion, calibration error and landmark clicking, ground-plane assumption, similar jerseys, and a tiny detection dataset. Details in the README.

## What would make the experimental parts validated
1. A fixed-camera clip you are licensed to use, ideally with known landmark positions.
2. A few hundred frames of ground-truth player identities to compute IDF1/MOTA.
3. Big Data Bowl tracking data for a matching play, to compare estimated field coordinates and routes with real ones.
