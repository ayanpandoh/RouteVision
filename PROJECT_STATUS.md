# RouteVision: project status

Verified 30 Nov 2026 by re-running the suites on the current tree (no `.git` directory exists, so there are no commit IDs; nothing was committed).
Detailed narrative and reproduction commands: `CLAUDE_HANDOFF.md`, `docs/research/ROUTE_RESEARCH_REPORT.md`, `docs/research/REPRODUCING.md`.

## Baseline re-verified in this session
| Check | Result |
|---|---|
| `.venv/bin/python -m pytest -q` | 235 passed, 1 skipped (optional motmetrics), 1 deselected (slow model-download smoke test) |
| `npx vitest run` (frontend) | 30 passed, 8 files |
| `npx tsc --noEmit` | clean |
| The "46 tests" in the historical report | superseded; 235 backend + 30 frontend is the current verified count |

## Completed (real data / trained models)
- Fine-tuned YOLO11s detector (`models/player_best.pt`). Held-out mAP50 0.465 -> 0.943, mAP50-95 0.245 -> 0.540 on a 28-image test split. Caveats: tiny set, scene-regrouped split (heuristic, residual leakage possible), baseline penalised by label convention.
- Tracking: ByteTrack and BoT-SORT (optional sparse-optical-flow GMC, ReID) on cached detections. Behavioural proxies only.
- NFL trajectory data: BDB 2021 weeks 1 and 2 (2018 season) plus an unlabelled 2017 official sample, 11,152 eligible trajectories, 9,535 source-labelled, 12 real route classes. Parquet in `data/processed/nfl/`.
- Route models trained on Week 1 (games split 9/2/2): template, Random Forest, DTW, GRU. Best GRU: 61.6% accuracy, macro F1 0.568 on Week 1 test; frozen Week 2 (16 games): 63.1% accuracy, macro F1 0.588. Confidence-gated UNCERTAIN output: accepts ~36-39% of routes at ~82-83% accuracy.
- Historical comparison library: representative routes, percentiles, DTW nearest neighbours, speed/acceleration series.
- Production path: video -> detection -> tracking -> calibration quality gate -> trajectory -> classifier -> historical neighbours (`api/route_research.py`), Route Lab UI, welcome page, Film Room.
- Calibration quality gates: physical metrics are withheld unless independent holdout landmarks validate the camera.

## Partial
- Real-video route accuracy: infrastructure only; no reviewed video ground truth, so domain-transfer is unmeasured.
- OBJ (Beckham 2014) clip: tracked, but physical analytics correctly withheld (`metrics: null`, `UNKNOWN`) for lack of independent calibration proof.
- Identity metrics (IDF1, MOTA, switches): implemented and tested on synthetic cases; no real GT scores. HOTA unavailable (no real implementation, not approximated).
- Video manifest: 32 identified sources, 0 qualified/annotated clips.

## Missing / blocked
- BDB 2025: withdrawn by the host (README in `data/raw/nfl/bdb2025`); no authorised mirror used. No separate-season evaluation exists.
- Jefferson 4th-and-18 flagship: researched only; rights, continuous visibility and calibration unresolved. Not downloaded or processed.
- Early-prefix recognition is poor (GRU macro F1 0.03 at 25%, 0.16 at 50%, 0.41 at 75% of the route). Robustness: jitter 0.29, 15% missing 0.56, low FPS 0.56, occlusion 0.57. No augmentation experiment run.
- Moving-camera validation covers a single reviewed frame only.

## Heuristic vs trained vs synthetic
- Trained ML: YOLO11s detector; Random Forest, DTW/template, GRU route models.
- Heuristic: team clustering (Lab k-means), receiver candidate selection, direction fallback for the 2017 sample, calibration quality thresholds (policy, not error guarantees), hand-placed demo homography on the Wikimedia kickoff clip.
- Synthetic/illustrative (labelled as such): hero play simulation, synthetic geometry fixtures in tests, some older landing-page demos.

## Constraints
- Week 1 and Week 2 tests are already inspected: any new tuning needs a fresh untouched held-out set or its results must be labelled optimistic.
- Competition data and models containing exemplars stay private; no raw data or broadcast footage is committed or redistributable.

## Next priorities
1. Reviewed video ground truth: a genuine 20-30 clip pilot with rights, landmarks, identities, snap and endpoint annotations.
2. Domain-transfer measurement (NFL chips vs manual vs automatic video trajectories).
3. Prefix- and noise-robust training (augmentation, prefix-specific calibration) evaluated on untouched games.
4. Real IDF1/MOTA on annotated clips; compare ByteTrack vs BoT-SORT on identical cached detections.
5. Per-keyframe moving-camera validation.
6. Flagship play only if rights and calibration support it.

## Jefferson 4th-and-18 clip audit (30 Nov 2026)
`data/videos/Jefferson_replays_3m18_5m29.mp4` was cut and audited (`results/research/jefferson_segment_audit.json`). The wide elevated segments are frozen frames with telestrator lines; live segments are short, tight and panning. No continuous live replay supports route extraction or calibration, so the flagship stays unprocessed. A tracking run over the whole cut (`jefferson_replays_tracking.json`) was started; its tracks are not meaningful across cuts.

## Minneapolis Miracle fan clip audit (30 Nov 2026)
`data/videos/Minneapolis_Miracle.mp4` is a handheld phone video from field level: players about 10 px tall, a camera operator blocks the view, constant shake and panning, then a whip to the end zone. No usable tracking or calibration; not processed. Contact sheet: `results/research/miracle_contact.jpg`.

## Kupp Super Bowl LVI All-22 audit (30 Nov 2026)
`data/videos/Kupp_SB56_All22.mp4` (Rams official, found via search; the ChatGPT answer gave no URL). It is a breakdown with a pause/step video-player overlay. The Kupp touchdown has about 3 s of pre-snap, then roughly 37-41 s of live action from an end-zone skycam-style view that pans and tilts; the route is about 1 yard and few yard lines are visible. Frames 95-150 s are a live elevated wide view with yard numbers, but of the Donald pressure play, not a receiver route. Not processed. Contact sheets: `results/research/kupp_contact.jpg`, `kupp_td.jpg`, `kupp_td2.jpg`.

## Tua/Hill vs Chargers compilation audit (30 Nov 2026)
`data/videos/Tua_Hill_Chargers_W1_2023_throws.mp4`: CBS broadcast compilation (not the NFL Network All-22 upload ChatGPT claimed; none was found). 1080p60, elevated tracking-camera view with yard numbers, plays ~7-10 s each; `results/research/tua_audit.json` lists 49 live runs of at least 3 s with limited camera shift, but the broadcast camera still pans and zooms, and intercut close-ups and replays are mixed in. The Hill 35-yard touchdown has not been located (first Miami touchdown is not in the 60-90 s range; checked 91-104 s is pre-snap at 7-7). Not tracked or calibrated yet. Contact sheets: `results/research/tua_contact.jpg`, `tua_hill_td*.jpg`.

## Approximate-calibration mode (30 Nov 2026, user request)
`POST /api/routes/infer` now has `approximate` (default true). Without a passing independent-validation proof it projects tracks through the saved Film Room calibration and returns metrics, breaks and classification rankings with `calibration_status: "approximate_unvalidated"`, `warnings`, and classification forced to UNCERTAIN (confidence not validated). Coverage and peak-speed problems become warnings rather than refusals. `approximate: false` keeps the old strict refusal; with no saved calibration it still returns unavailable. Not yet wired into the frontend (Route Lab and Film Room still gate on the old proof): the UI needs an "approximate" badge and warning banner. Backend tests updated (235 pass). Hill 35-yd touchdown not located in `Tua_Hill_Chargers_W1_2023_throws.mp4` (checked 60-104, 326-382, 484-505 s); the compilation skips the first Miami score.

## Demo-clip search results (30 Nov 2026)
Second compilation downloaded: `data/videos/Tua_Chargers_W1_All22_Houtz.mp4` (third-party, 720p60, "All-22" in the title but it is the same CBS broadcast elevated tracking camera, not true All-22; contact sheet `results/research/houtz_contact.jpg`). Broadcast camera holds steady only about 2-3.5 s after the snap before it pans/zooms.
Best steady window found: `Tua_Hill_Chargers_W1_2023_throws.mp4` 630.4-634.6 s, cut to `data/videos/Demo_TuaHill_3rd10.mp4` (1280x720, 30 fps, 126 frames), tracked as `tracks_951be192afa8`, fixed calibration saved from 6 hand-placed yard-line/hash landmarks (fit residual 0.16 yd mean, not independent validation). End-to-end approximate-mode inference works (`/api/routes/infer`), but this play is a 3rd-and-10 sack/fumble with no receiver route, so it is not a good route demo. Candidate windows 124.0-126.4 s (1st&10) and 272-277 s (3rd&7) have only 1-2 s of steady post-snap view.
Open: find a true receiver-route play with at least 3 s of steady elevated view, or accept a short observed segment.

## True All-22-style cutups found (30 Nov 2026)
Searches for "All-22"/"coaches film" cutups found NFL-Pro-style elevated all-22 footage that holds a fixed view per play (unlike the CBS broadcast). Downloaded the files listed in `data/videos/ATTRIBUTION.md`. Screening (`results/research/*_audit.json`, `deep_cands.jpg`, `jeff_cands.jpg`): Jefferson 2024 TDs has 7 steady windows of 3.5-6 s, Deep 4th-down TDs has 3, Weaves 2022 has none at 60 fps audit settings.
Processed: `Demo_Deep_TD.mp4` (Broncos at Bills, 68.0-72.4 s, 132 frames), tracks `tracks_ebd000a74450`, fixed calibration from 8 hand-placed yard-line/hash landmarks (fit residual 0.085 yd mean, not independent validation). Camera is steady for about 2.9 s after the snap and then zooms out, so only the first ~3 s of the route is covered; tracked QB drop about 5.5 yd and short releases, no full deep route. Approximate-mode inference runs end to end.
Next: choose a Jefferson 2024 window (e.g. 36.5-42, 57.5-63.5, 79.5-84.5, 110.5-114 s) where the receiver route fits entirely inside the steady window, then track, calibrate, and wire the approximate badge into the frontend.

## Jefferson 2024 window processed (30 Nov 2026)
`data/videos/Demo_Jefferson_GB.mp4`: 60.2-63.9 s of `Jefferson_2024_TDs_All22.mp4` (Vikings at Packers, fixed elevated view, 1280x720, 111 frames), tracks `tracks_32ddfe66e481`. Fixed calibration from 8 hand-placed landmarks (yard lines 20/15/10/5 x both hashes; fit residual 0.04 yd, not independent validation). Jefferson (#18, wide left near the bottom sideline) is track 6 until frame 41, then track 117 for frames 44-63, then lost near a defender at about frame 63 (0.4 s after the estimated snap at ~46). Automatic proximity linking found no continuation. Approximate-mode result for track 117 covers only 0.5 s (depth 1.6 yd), so no usable route. Needs manual identity stitching or a detector/tracker fix for occlusion; the window itself is only about 2.3 s of steady view.

## Jefferson manual identity link (30 Nov 2026)
Derived analysis `tracks_1eff3a5c0001` (copy of `tracks_32ddfe66e481` plus a merged track 1000, calibration copied; originals untouched). Segments and method in `results/research/jefferson_manual_link.json`: tracker 6 (frames 0-41), tracker 117 (44-63), low-confidence YOLO detections (conf >= 0.03) nearest the line between the two for the gap (64-97, 34 frames, visually reviewed), tracker 585 (98-110). Frames 42, 43, 58, 62 are missing and interpolated within the 0.3 s rule. Human-assisted link, not a verified identity.
Approximate-mode inference (snap 46, end 108, direction +1): 2.0 s, depth 5.6 yd, width 2.6 yd, path 9.9 yd, peak speed 7.1 yd/s, 3 cuts (80/62/34 degrees). The detection-derived path is jittery (many low-confidence boxes), so cut counts and break angles are likely inflated; classification is UNCERTAIN and no historical neighbors matched. Window is only about 2 s of the play. The frontend does not show this yet.

## Route demo on the welcome page (30 Nov 2026)
`frontend/src/landing/RouteDemo.tsx` (section `#route-demo`, nav "Route Demo") plays `frontend/public/demo/route/clip.mp4` with a canvas overlay (all detected players, highlighted target #18, progressive trail synced to `video.currentTime`), a top-down field, and an extracted-route chart against the historical HITCH median and 10th/90th percentile lines. Data: `frontend/public/demo/route/route.json`, built by `scripts/build_route_demo.py` from analysis `tracks_1eff3a5c0001` (all precomputed; no GPU at view time). Prediction is the trained GRU ranking (HITCH 72%, IN 12%, OUT 8%), labelled ranking only; calibration, linking and smoothing are labelled manual/approximate on the page. Aggregates only from the NFL data (no raw trajectories or player IDs in the bundle). Not yet in Film Room or Route Lab.

## Route Lab workflow updates (30 Nov 2026)
- Route Lab opens on a "Demo play" tab (same `RouteDemo` component and precomputed data as the welcome page).
- Analyze footage now runs in approximate mode when calibration is unvalidated (notice shown; results badged "Approximate calibration" with warnings) instead of blocking.
- Manual track correction: `GET/PUT /api/analyses/{aid}/links` (groups of tracker IDs merged into the first; stored in `data/cache/links_<aid>.json`, applied in `Workspace.tracks`), with a "Fix a fragmented track" control in Analyze footage. Test added. Click-to-select receiver and snap/endpoint window selection already existed in Film Room.
- Not done: video trimming UI, in-app landmark clicking inside Route Lab (landmarks are placed in Film Room), Film Room demo preload.

## Film Room, trim and landing structure (30 Nov 2026)
- Film Room preloads the demo (`Demo_Jefferson_GB.mp4`, analysis `tracks_1eff3a5c0001`, receiver #1001, window 46-108) when no clip was chosen before; a toolbar "Demo play" button reloads it. Trim control in the transport row (`POST /api/clips/{name}/trim`, ffmpeg re-encode, test added).
- Landing page regrouped into five chapters (See it work, How it works, Tools, Evidence, The stack) with a repeated chapter header, a fixed "On this page" rail (>=1500 px), an animated evidence strip under the hero, and scroll reveals (`landing/Structure.tsx`). Mobbin references: Steep (side index), Hims (On this page list), Intercom (stat row). Not yet checked at mobile widths or 1920.

## Welcome page now uses the OBJ route-following replay (30 Nov 2026)
Hero and the featured-game section render `landing/ReplayPlayer.tsx` on `data/videos/OBJ_Route_Following_Replay.mp4` (175 frames, 23.976 fps) with precomputed `frontend/public/demo/replay/replay.json` from `scripts/build_replay_demo.py`: fine-tuned YOLO11s boxes (conf >= 0.25) for all players, a target-receiver box, and a trail compensated for camera motion (LK optical flow + partial affine, accumulated). Automatic following failed on this blurry replay (low-confidence, partial boxes), so the target is 13 hand-placed keyframes (6 snapped to a blue-jersey detection within 25 px) interpolated with PCHIP for frames 0-150; some in-between boxes are approximate. No field projection or yard metrics for this replay (moving camera, no validated calibration).
- The "From pixels to a play" walkthrough (`landing/CvDemo.tsx`) stages 1-3 now draw on the replay (raw, detections at conf >= 0.25, hand-assisted target with camera-compensated trail). Stages 4-5 and `ClipSpatial`/`FieldPlay` still use the broadcast opening's saved calibrations (`spatial.json`, route-builder data) because the replay's moving camera has no validated calibration; the stage text says so.

## Deployment preparation (30 Nov 2026)
See `docs/DEPLOYMENT.md`. Built and tested locally: `routevision/cloud/{limits,validate,costs,storage,ratelimit}.py`, `frontend/src/lib/live.ts`, `pages/LiveAnalysis.tsx` (route `#/workspace/live`), `components/ApiGuard.tsx`; 242 backend + 33 frontend tests. Written, never run against cloud services: `deploy/modal_app.py`, `deploy/supabase/migrations/0001_jobs.sql`, `deploy/r2-cors.json`, `frontend/vercel.json`, `.env.example`, `scripts/benchmark_modal.py`. No accounts/CLIs, no GPU benchmark, no public URL. Owner decided the demo footage ships with source links (no `.gitignore` exclusion). Open: AGPL review for Ultralytics, real deployment and first-run fixes, GPU benchmark (T4 vs L4), git (Xcode licence), Route Lab header still shows an API error on a static host.

## Vercel temporary deployment (1 Dec 2026)
`vercel deploy --temporary` from `frontend/` produced an anonymous deployment (`speedy-magnolia-8sz6ij1.tmp.now`, ready, expires after 60 minutes unless claimed). From this machine every request returned 403 with `x-vercel-mitigated: deny` (Vercel firewall), so the site's contents were not verified. A permanent deployment needs `vercel login`, then `cd frontend && vercel --prod`.
