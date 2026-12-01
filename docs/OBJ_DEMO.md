# OBJ welcome demo and starter footage

The featured clip is Odell Beckham Jr.’s touchdown against Dallas, November 23, 2014 (Week 12). Downloaded at the user's explicit request from the official NFL upload: https://www.youtube.com/watch?v=zxbz3DDQzHU . This is NFL/NBC broadcast footage, not Creative Commons. The download does not confer redistribution rights.

`data/videos/NFL_OBJ_Cowboys_2014.mp4` contains the first 330 frames (approximately 11 seconds, 29.97 fps, 640×360) of the live sequence. Replay cuts are excluded; audio is removed. Source metadata is retained beside the original under `data/videos/candidates/`.

The real fine-tuned model and BoT-SORT produced `data/cache/tracks_df557d5ff3f0.csv`: 4,175 rows and 129 distinct tracker IDs. These are fragmented tracklets, not 129 distinct players. Raw detections are in `data/cache/dets_ac197a05ea1c.csv`. Camera panning/zoom, occlusion, small players, and sideline detections reduce continuity. No ground-truth identity accuracy is claimed. Team clustering remains heuristic. No calibrated field positions, yard speed, or receiver separation are generated for this clip.

The welcome page plays the local excerpt and draws stored detections/tracks synchronized to video time. Its route diagrams are clearly labeled simulations. The original held-out detector evaluation and Baker–Benedictine tracking benchmark are unchanged and do not measure this NFL clip.

## Use

Run `bash scripts/serve.sh` from the project root and open http://127.0.0.1:8000/ . For frontend development use the existing API on port 8000 and `npm --prefix frontend run dev -- --host 127.0.0.1` on port 5173.

On the welcome page choose **Open in Film Room**, then **Analyze OBJ play**. The existing inference output is available immediately. Select detection/tracking settings and Run to create another analysis. Upload accepts a local video through the toolbar. For appropriate field footage, use Film Room → Calibration, choose a frame, add at least four non-collinear landmarks with known field-yard positions, and save. Use keyframes when camera movement requires separate calibrations; do not assume a single calibration is reliable on this broadcast.

## Reproduce

After downloading the official source to `data/videos/candidates/OBJ_Cowboys_2014_source.mp4`:

```
PYTHONPATH=. .venv/bin/python scripts/prepare_obj_starter.py
PYTHONPATH=. .venv/bin/python scripts/build_obj_demo.py
npm --prefix frontend run build
```

The second command uses the exact detection cache for this clip/model rather than selecting an arbitrary newest CSV. Generated welcome assets live in `frontend/public/demo/`.

## Verification (2026-11-30)

63 backend tests passed (1 deselected by the existing configuration), and 25 frontend tests passed. Production frontend build succeeded. Browser inspection covered the local video, live overlays, workspace handoff, and welcome layouts at 1440×900, 1920×1080 and 390×844. Fixed mobile sticky-header overlap. Fixed the original regression fixture and college-demo builder to select the cache by exact video/model fingerprint instead of lexicographic file order.

### Same-clip spatial inspection

The welcome page no longer renders the unrelated simulated play. Hero, processing stages and movement inspection all use the OBJ excerpt. The spatial stage extracts bottom-center box positions in image pixels and displays the same observations without the video background. Track inspection lets users select an actual tracker ID and scrub the video; missing frames split the path. This is not a homography or field-yard transformation. No player identity, calibrated route, speed or separation is inferred from the image-plane display. Frontend verification now includes a gap-preservation test (26 tests passing).

### Green-field estimate (supersedes the image-plane-only view)

`PYTHONPATH=. .venv/bin/python scripts/calibrate_obj_demo.py` produces `frontend/public/demo/spatial.json`. Six manually selected intersections of the 40/50 yard lines with the far sideline and NFL hash rows define a homography in frame zero. Coordinates include the ten-yard end zone. Per-frame ORB feature matches on field turf, excluding tracked players and the score overlay, estimate planar camera registration with RANSAC. Only frames 0–95 are supported; later frames contain explicit nulls.

The projected grid was visually checked against frames 0, 80 and 95. Track #1 (far-side receiver) and #13 (covering defender) were visually compared at frames 0, 60, 80 and 95. Their roles are visually inferred; jersey identity is not independently verified. The receiver disappears from the usable broadcast view after this interval. No unseen route or catch-phase separation is reconstructed. The displayed distance is this selected pair's separation, not nearest-defender separation.

The manual landmark fit residual is approximately 0.09 yd mean; this is an in-sample fit diagnostic, NOT measurement accuracy. Manual clicks, bounding-box feet, jumping, low resolution, camera model error and ID switches introduce unquantified error. No ground-truth yard positions were available. The green field, trails, pair-distance line and frame slider are synchronized to the local video. Estimates are withheld outside the supported interval. A frontend boundary test ensures no extrapolation past the calibrated range. 27 frontend tests passed; production build succeeded.
