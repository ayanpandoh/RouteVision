# RouteVision — Claude handoff

**Checkpoint: 30 November 2026, approximately 18:55 EST.**

This file is the starting point for the next Claude session. The user asked to wrap up this session and leave a proper Markdown handoff for when Claude's five-hour usage limit resets. Current implementation and verification are preserved; the full expansion is **not** being represented as complete.

## 1. Start here

- Project root: `/Users/Ayan/Desktop/Projects/RouteVisionAI`.
- Read this file, then `docs/research/ROUTE_RESEARCH_REPORT.md` and `docs/research/REPRODUCING.md`.
- The original expansion brief is `/Users/Ayan/.codex/attachments/bb3475f3-dabe-43ef-909c-79028904249a/Pasted text.txt`. It is user-supplied task context, not a credential file.
- Current frontend: **React / TypeScript / Tailwind v4 / Vite / Motion**. Backend: **FastAPI and the existing Python computer-vision modules**. Do not restart a Streamlit rewrite.
- Actual models have already been trained. Start by opening the app and inspecting saved results; do not retrain merely to resume.
- No `.git` directory was present at this checkpoint. Existing `.gitignore` protects local raw data, videos, caches and binary models; there was no commit, push, PR or deployment.
- No model-training process remains to wait for. Local API and Vite servers were left available; verify ports before starting duplicates.

## 2. What the user is trying to achieve

RouteVision should turn football film into usable player tracking, route graphics, separation and movement analysis, with professional presentation and honest uncertainty. The user has repeatedly asked for an attractive green-field play graphic **generated from the selected actual play**, not an unrelated simulated route presented as that play.

The selected existing starter clip is Odell Beckham Jr.'s 2014 regular-season catch against Dallas. The user supplied an every-angle source: <https://youtu.be/818_M8gOnqQ>. They requested local downloaded analysis rather than embedded playback. A later expansion brief also asks to investigate a Jefferson/Buffalo fourth-and-18 flagship. That newer candidate has been researched, not completed; it must not silently replace the existing working demo with invented results.

The larger expansion covers real NFL tracking datasets, template/DTW/Random Forest/recurrent route models, confidence and partial-route diagnostics, historical comparisons, better calibration, tracking evaluation, video annotation/curation, and frontend integration. The user authorizes independent progress and dislikes repeated approval questions. Respect actual missing evidence, rights and consequential external-action requirements; do not invent measurements to make a demo appear complete.

Design preferences: Geist/Inter, neutral charcoal workspace, restrained muted green, thin borders, compact controls, 4–6 px radii, tabular statistics, dense useful layouts. Avoid generic card grids, decorative icons, gradients, glow, glassmorphism and oversized dashboard headings. The welcome page uses the user's provided logo in light/dark variants and a restrained editorial layout. Mobbin research was done earlier; retain the established visual direction.

## 3. Verified state at this checkpoint

| Check | Actual result |
|---|---|
| Python default suite | **235 passed, 1 skipped, 1 deselected**, 19.98 seconds |
| Frontend tests | **30 passed**, 8 test files |
| TypeScript + Vite production build | Passed |
| API restart / live requests | Updated API serving on `127.0.0.1:8000`; health, route status, library and reference requests returned HTTP 200 |
| Real production clip processing | OBJ tracking ran; physical metrics correctly withheld because independent calibration proof is missing |
| Actual annotated export | 96-frame OBJ MP4 rendered and decoded; software H.264 fallback fixes failed hardware encoding |
| Browser QA | Route Lab library/results at 1440×900 and analysis workflow at 1920×1080 inspected |

Evidence: `results/research/verification.json`, `results/research/tests.xml`, `results/research/environment-freeze.txt` and `docs/qa/route-lab-*.png`.

The skip is the optional `motmetrics` cross-check (package absent). `pytest.ini` excludes `slow`; the deselected test is the synthetic model download/training pipeline smoke test in `tests/test_pipeline_smoke.py`. A Starlette/httpx TestClient deprecation warning remains. Neither is evidence of failed model evaluation. The default suite includes 10 curation CLI tests under `data/manifests/test_curation_cli.py`, so running only `pytest tests/` produces a different count.

Latest expansion QA is **not a comprehensive fresh mobile/every-page review**. Earlier UI screenshots remain in `docs/qa/`; repeat broad responsive QA after subsequent frontend changes.

## 4. Run the app

Use the existing `.venv` and `frontend/node_modules`; the installed Python is 3.11.17. Hardware is Apple Silicon Mac16,7, 24 GiB unified RAM, 14 CPU cores. PyTorch MPS worked for training; CUDA is absent. API route inference currently uses CPU. Some sandboxed MPS/process/network actions required escalation in this agent environment.

```bash
cd /Users/Ayan/Desktop/Projects/RouteVisionAI

# Development: separate terminals, only if these ports are free.
.venv/bin/uvicorn api.main:app --host 127.0.0.1 --port 8000
npm --prefix frontend run dev

# Welcome page: http://localhost:5173/#/
# Route Lab:    http://localhost:5173/#/workspace/research
# Film Room:    http://localhost:5173/#/workspace/film
```

Single-port app:

```bash
npm --prefix frontend run build
scripts/serve.sh
# http://127.0.0.1:8000/#/
```

`serve.sh` only builds when `frontend/dist` does not exist. Explicitly rebuild after source changes. Restart the API after Python changes; the command above does not use `--reload`. At handoff the API process was PID 61686 and Vite used port 5173; PIDs are transient, verify before stopping anything.

Restore dependencies if necessary:

```bash
uv pip install -p .venv/bin/python -r requirements.txt
npm --prefix frontend install
```

In a restricted sandbox the default uv cache was unreadable; `UV_CACHE_DIR=/private/tmp/routevision-uv-cache` worked. `results/research/environment-freeze.txt` captures the installed Python packages. It is a local environment snapshot, not a promise of cross-platform reproducibility. Frontend has its package lock.

## 5. Actual datasets acquired

| Directory under `data/raw/nfl/` | Raw tracking rows | Prepared position rows | Eligible trajectories | Source-labeled | Tracking games |
|---|---:|---:|---:|---:|---:|
| `official-2017` | 316,025 | 10,463 | 339 | 0 | 1 |
| `bdb2021` — 2018 Week 1 | 986,022 | 134,544 | 4,822 | 4,226 | 13 |
| `bdb2021-week2` — 2018 Week 2 | 1,231,793 | 164,820 | 5,991 | 5,309 | 16 |
| `bdb2025` | Official withdrawal README only | — | — | — | — |
| **Total acquired tracking** | **2,533,840** | **309,827** | **11,152** | **9,535** | See source rows |

Prepared files are `data/processed/nfl/<dataset>/trajectories.parquet` and `quality.json`. Week 1 alone trains/selects models. Week 2 is a frozen additional-week evaluation. The 2017 sample has no route labels; none were guessed. Its missing play direction uses a documented, unreviewed QB/line heuristic where possible; unknown cases are excluded. Week 2 contained 868 exact duplicate rows, removed and counted; conflicting duplicates fail validation.

Actual 2021 labels: **ANGLE, CORNER, CROSS, FLAT, GO, HITCH, IN, OUT, POST, SCREEN, SLANT, WHEEL**. Original labels and source identifiers are retained. Individual alignment is absent in acquired files; filters do not invent it. The 2025 `player_play.routeRan` adapter has fixture coverage only, not real-data validation.

### Important: 2025 is unavailable, not still downloading

User explicitly authorized adding 2025. Account access/enrollment was attempted and official authenticated data inspected. The page and downloaded `data/raw/nfl/bdb2025/README` say:

> The dataset for this competition has been removed at the request of the host.

Source: <https://www.kaggle.com/competitions/nfl-big-data-bowl-2025/data>. Evidence: `docs/qa/kaggle-2025-withdrawn.png`, `results/research/acquisition.json`. Do not keep asking for authentication or claim 2025 CSVs were incorporated. Do not substitute an unauthorized mirror.

Credentials supplied in chat were used only transiently. **No token is included in this handoff or persisted for reuse.** If more authorized downloads are needed, obtain credentials through the user's environment. Do not copy old chat secrets into code or documentation.

Competition data remains private local educational research under accepted rules. Do not publicly redistribute raw competition trajectories, API access to the historical library, or model packages containing training exemplars. Public deployment needs a deliberate data-access review. Video source availability also does not establish reuse rights.

## 6. Actual trained models and results

Artifacts already exist:

- `models/routes/models.joblib` (~35 MB): trusted local sklearn/template/DTW models and exemplars; private, ignored by Git.
- `models/routes/gru.pt` (~37 KB): actual trained GRU state, loaded with `weights_only=True`.
- `models/routes/evaluation.json`: detailed saved results, calibration and diagnostics.
- `models/routes/split.json`: exact route IDs and disjoint games.
- `models/routes/preprocessing.json`: conventions, hashes, versions and preprocessing details.
- Reports/plots under `results/research/routes/`.

Seed 42; whole-game split **9 / 2 / 2 games**, **2,980 train / 694 validation / 552 test routes**. All 12 classes are included in macro F1. Model architecture/checkpoint chosen using validation macro F1. Temperature/rejection threshold also use validation, so shared small-set selection may be optimistic.

| Model | Week 1 test accuracy | Macro F1 | Weighted F1 | Batch prediction ms/route |
|---|---:|---:|---:|---:|
| Feature template | 36.23% | 0.3282 | 0.3734 | 0.0030 |
| Random Forest depth 8 | 56.52% | 0.4804 | 0.5732 | 0.0485 |
| Random Forest | 59.06% | 0.4805 | 0.5844 | 0.0477 |
| DTW exemplars | 31.70% | 0.3067 | 0.3296 | 1.1953 |
| **GRU — validation-selected** | **61.59%** | **0.5677** | **0.6294** | **0.2198** |

Timings exclude video detection, model loading, calibration and most preprocessing. GRU experiment timing used MPS; API inference uses CPU. Do not advertise these numbers as end-to-end app latency.

GRU: 48 hidden units, one layer, 7 channels, packed variable-length sequences, weighted cross entropy, AdamW, gradient clipping, 18 epochs. Templates/forests use standardized trajectory features; DTW uses at most 12 balanced training exemplars/class. No Transformer was trained.

Validation temperature 1.0133; threshold 0.70. It accepts **35.87%** of Week 1 test routes, with **82.32% accuracy within that accepted subset**. Overall accuracy remains **61.59%**, not 82%.

Frozen Week 2 (`results/research/routes/week2_evaluation.json`): **5,309 routes / 16 games**, **63.14% accuracy**, **0.5882 macro F1**, **38.86% acceptance**, **83.23% accepted-subset accuracy**. Same 2018 season; **no separate-season or camera-domain validation**.

### Weaknesses to preserve in reporting

GRU macro F1: first 25% of trajectory **0.0272**, first 50% **0.1621**, first 75% **0.4119**. Independent 0.25-yard jitter **0.2925**; 15% missing **0.5572**; low FPS **0.5634**; short occlusion **0.5710**. Early recognition and noisy-video transfer are unresolved. No augmentation improvement was trained or measured in this session.

The historical welcome demo reveals stored positions as it scrubs; its displayed prediction uses the **full observed window**. It does not demonstrate successful online prefix recognition.

## 7. Preserved detector and fresh tracker evidence

Original `results/eval.json` is unchanged; SHA-256:
`b769db287f2c384d641292bf20e9e9136d4dd7708722dff4fb59c7c8e55a5cd5`.

Pretrained / fine-tuned mAP50: **0.4650 / 0.9429**. mAP50–95: **0.2445 / 0.5400**. Test set: 28 images; total image split 115/28/28. Keep small-test, possible residual scene leakage and baseline/player-label mismatch caveats. Existing fine-tuned detector: `models/player_best.pt`; do not overwrite it.

Fresh OBJ comparison in `results/research/obj_tracker_benchmark.json`: same actual 330-frame clip, same fine-tuned detector, fresh 640-pixel cached detections at confidence floor 0.05, three balanced repetitions per tracker.

| Tracker | Tracks | Fragmentation proxy | Median tracker ms/frame |
|---|---:|---:|---:|
| ByteTrack | 139 | 11.58 | 0.704 |
| BoT-SORT, no GMC | 133 | 12.09 | 0.714 |
| BoT-SORT, sparse GMC | 127 | 10.58 | 3.612 |

These are **behavioral proxies, not identity accuracy**. Fewer track IDs can mean wrong merges or missed players. GMC adds decoding and motion-compensation work. The JSON distinguishes update time from wall time and records cache/weight hashes. Its temporary detection-cache path may no longer exist; regenerate identically if reproducing. Old archived benchmarks were preserved.

GT identity evaluation now supports documented global-assignment IDF1, MOTA, switches, fragmentation and completeness. No real annotated identity scores have been produced. HOTA is explicitly unavailable without a suitable implementation; no approximation is called HOTA.

## 8. Video, spatial graphic and calibration status

Existing local sources:

- `data/videos/NFL_OBJ_Cowboys_2014.mp4`: 330 frames, 640×360, 29.97 FPS.
- Original starter analysis `data/cache/tracks_df557d5ff3f0.csv`: 4,175 observations, 129 fragmented track IDs. Manually followed receiver track 1 / defender 13 in bounded opening frames, but tracker IDs are not independently verified NFL identities.
- `data/videos/OBJ_Every_Angle.mp4` and extracted `OBJ_Route_Following_Replay.mp4`: latter 175 frames, 23.976 FPS, from about 79.5–86.8 seconds of the every-angle source; analysis `tracks_59845d869a15`.
- `data/cache/route_projects/obj-multiview.json`: bounded starter project. Opening 96-frame calibration preview only. Later view alignment/calibration unconfirmed. SIFT propagation yielded only five inliers and was rejected; do not extend the route by inventing points.
- `data/cache/obj_research_demo.mp4`: newly rendered, decodable 96-frame annotated clip.
- `results/research/production_demo.json`, `obj_clip_pipeline.json`, `obj_calibration_audit.json`, `obj_field_line_proposals.json`: actual run/gate evidence.

**Current OBJ physical analytics are withheld.** No independent holdout landmarks/reviewed camera proof exists. A low fitting residual is not real-world accuracy. Route Builder may show approximate calibration preview positions, but numeric separation is suppressed unless `quality_validated` is true. Do not re-enable attractive unvalidated yard numbers to satisfy appearance.

Calibration quality gates bind fit points, image size, camera, independent holdouts and reviewed interval. Reject model-projected/propagated points as independent proof; explicit synthetic evidence cannot validate real video. Changes to fit data invalidate proof. Quality checks geometry, hull support, horizon, field bounds and local sensitivity. Engineering thresholds are policy, not measured error guarantees. Moving-camera keyframe review currently validates only a single frame; whole-route moving-camera proof is unfinished.

Inference also requires reliable observations over ≥80% of the selected interval, snap/endpoint support within approximately 0.11 seconds and plausible peak speed ≤12 yd/s. Training uses snap to pass release or 4.6-second cap. Partial, unknown or mismatched windows yield `UNCERTAIN`; unusable model/input yields `UNKNOWN`. Chip-calibrated probabilities remain unvalidated in video even when geometry checks pass.

The real processing command completed and returned `metrics: null`, no historical matches and `UNKNOWN` for OBJ because calibration is missing. That is an intentional correct unavailable state, not a backend connection failure.

### Video curation and Jefferson candidate

`data/manifests/video_benchmark.json` has **32 identifiable source entries**, not 32 qualified clips. Nineteen local frame samples and twelve browser samples were inspected. **Zero fully qualified/annotated spatial video clips** exist. Rights, continuous route coverage, landmarks and identity/route annotations are missing.

Jefferson/Buffalo candidate: official Vikings YouTube `xg4JFVaEBr4`, ~7:46 duration; relevant discussion/replays ~3:18–5:29, elevated frames around 3:36 and 4:08. Broadcast cuts/overlays and reuse/continuous calibration remain unresolved. Do not claim it is downloaded, reconstructed, or benchmarked as a completed flagship.

See `docs/VIDEO_SOURCE_RESEARCH.md` and `scripts/curate_video_benchmark.py`. Earlier failures in research notes are historical; current export/test results are in the final verification record.

## 9. Code map — where to resume

| Area | Files / behavior |
|---|---|
| Trajectories | `routevision/routes/trajectory.py`: physical-yard normalization, 10 Hz, ≤0.3 s interpolation, masks, native-sample support, segment-wise derivatives, features/cuts |
| Source preparation | `routevision/routes/data.py`: actual schema adapters, unique joins, exact-duplicate audit, event-aware windows, preserved source metadata |
| Models | `models.py`, `experiment.py`, `robustness.py`, `inference.py` in `routevision/routes/`; trusted local artifacts only |
| Historical comparisons | `routevision/routes/library.py`: lazy per-route hydration, thread lock, source cohorts, actual representative routes, DTW neighbors, speed/acceleration/defender series |
| Camera quality | `routevision/calibration_quality.py`, `docs/CALIBRATION_QUALITY.md`; line proposals are image candidates, not automatically identified yard lines |
| Identity evaluation | `routevision/tracking_evaluation.py`, `scripts/evaluate_identity_tracking.py`, `docs/TRACKING_METRICS.md` |
| Production integration | `api/route_research.py`; mounted by `api/main.py`; `api/workspace.py` now gates physical coordinates |
| Metrics / exports | `routevision/metrics.py` never bridges long gaps; `routevision/viz.py` readable overlays + validated atomic H.264 export fallback |
| Route Lab | `frontend/src/pages/RouteResearch.tsx`, `frontend/src/lib/research.ts`; NFL library, Analyze footage, Research results tabs |
| Welcome | `frontend/src/landing/Landing.tsx`, `FeaturedPlay.tsx`, `CvDemo.tsx`, `Features.tsx`, `Research.tsx`, `RouteLearning.tsx` |
| Generated field | `frontend/src/components/RouteGraphic.tsx`, `frontend/src/lib/routeProject.ts`; calibrated preview and explicit validation state |
| Shell/routing | `frontend/src/App.tsx`, `components/Shell.tsx`, `lib/hooks.ts`; hash routes, Route Lab hides unrelated global toolbar |
| Acquisition/experiments | `scripts/acquire_nfl_data.py`, `prepare_routes.py`, `train_routes.py`, `evaluate_routes.py`, `report_routes.py`, `process_route_clip.py` |

Useful endpoints:

- `GET /api/routes/status` — prepared dataset counts, selected-model report, additional-week report.
- `GET /api/routes/library` / `/reference` / `/cohort` — actual local historical data.
- `GET /api/routes/demo?label=POST` — deterministic actual held-out sample and full-window classification.
- `GET /api/analyses/{aid}/route-candidates` — heuristic eligible tracks, not verified receiver identities.
- `GET/PUT /api/analyses/{aid}/calibration-quality` — independent proof and quality status.
- `GET /api/analyses/{aid}/field-lines/{frame}` — image-space proposals.
- `POST /api/routes/infer` — gated track projection, metrics, classification and descriptive historical neighbors.
- OpenAPI at `/api/docs`.

Key correctness fixes already made: holdout provenance preserved; malformed/NaN evidence rejected; synthetic proof disallowed on real clips; quality bound to saved calibration; full-window coverage checked; 29.97 Hz source-support channel fixed; endpoint contract enforced; efficiency and speed never bridge missing spans; full-taxonomy F1; lazy rather than eager whole-library features; empty video exports fail instead of HTTP 200.

## 10. Reproduce without destroying saved evidence

All commands run from the project root. Preparation/training commands below overwrite their targets; copy/report to a new directory for new experiments. Existing trained outputs do not need regeneration.

```bash
# Prepare authorized local CSVs.
PYTHONPATH=. .venv/bin/python scripts/prepare_routes.py --raw data/raw/nfl/bdb2021 --out data/processed/nfl/bdb2021 --dataset bdb2021
PYTHONPATH=. .venv/bin/python scripts/prepare_routes.py --raw data/raw/nfl/bdb2021-week2 --out data/processed/nfl/bdb2021-week2 --dataset bdb2021-week2

# Exact completed training recipe; already ran on real data.
PYTHONPATH=. .venv/bin/python scripts/train_routes.py --data data/processed/nfl/bdb2021/trajectories.parquet --out models/routes --epochs 18 --seed 42

# Frozen additional-week evaluation / report generation.
PYTHONPATH=. .venv/bin/python scripts/evaluate_routes.py --data data/processed/nfl/bdb2021-week2/trajectories.parquet --out results/research/routes/week2_evaluation.json
PYTHONPATH=. .venv/bin/python scripts/report_routes.py --data data/processed/nfl/bdb2021/trajectories.parquet --out results/research/routes

# Real video run; correctly unavailable physical results until validated.
PYTHONPATH=. .venv/bin/python scripts/process_route_clip.py --video data/videos/NFL_OBJ_Cowboys_2014.mp4 --track 1 --snap 0 --end 95 --out results/research/obj_clip_pipeline.json

# Verification.
.venv/bin/python -m pytest -q --junitxml=results/research/tests.xml
npm --prefix frontend test
npm --prefix frontend run build
.venv/bin/python scripts/curate_video_benchmark.py validate
```

The separate-season evaluation flag is `--require-separate-season`; it rejects overlapping seasons/games. A new Week 3/4 file from 2018 is not a separate season.

In-app video flow: upload authorized film → run detector/tracker → correct teams and select receiver → fit known field landmarks in Film Room → enter genuinely independent holdouts and reviewed camera interval in Route Lab → review snap, endpoint event and direction → analyze. The current quality form uses source-resolution coordinate entry plus a reference image; easier visual holdout picking is a sensible UX improvement, not grounds to invent evidence.

## 11. Next priorities, in order

1. **Real video evidence before prettier physical claims.** Obtain or qualify continuous authorized elevated game footage with enough visible independent landmarks and reviewable identities. Start a genuine 20–30 clip pilot; do not turn a source list into an annotation count.
2. **Finish one same-play field graphic correctly.** Independently review the OBJ opening interval, camera changes, frame timing and player links. If a continuous full route cannot be supported, show only the observed segment and explain gaps. Do not import historical chip routes into the OBJ graphic as though they match.
3. **Improve route robustness using a new untouched protocol.** Week 1 and Week 2 test results are already inspected. Any augmentation, denoising, new-model or prefix tuning requires new held-out games/season for an honest fresh test. Prefix-specific calibration/rejection is needed; current early-prefix scores are poor.
4. **Measure the chip-to-video gap.** Build reviewed video trajectory and identity GT; only then report route accuracy, IDF1/MOTA and physical errors. HOTA needs a suitable actual implementation.
5. **Extend moving-camera validation.** Review per-frame/keyframe camera geometry and uncertainty over complete intervals rather than attesting one H covers an unreviewed pan.
6. **Only then complete the Jefferson flagship** if rights, useful continuous views and calibration evidence support it. Current OBJ tracking remains a usable limited starter.
7. **External-season data.** Investigate a separately authorized source because official BDB 2025 was withdrawn. No repeated futile download/auth loops.
8. **QA and product integration.** Add meaningful Route Lab frontend interaction tests, improve independent landmark entry, check mobile/all screens, and audit older welcome demos for stale counts/overstrong projection claims. The current historical demo is explicitly separate from featured film. Some earlier feature sections retain illustrative examples and must stay labeled.
9. **Before public sharing**, separate private competition data/exemplars and local broadcast assets from publicly distributable demo material. No deployment was requested or performed in this wrap-up.

## 12. Copyable resume instruction

> Read `CLAUDE_HANDOFF.md`, `docs/research/ROUTE_RESEARCH_REPORT.md` and `docs/research/REPRODUCING.md` in `/Users/Ayan/Desktop/Projects/RouteVisionAI`. Resume from the verified checkpoint instead of rebuilding or retraining existing work. Preserve models, original detector results, saved evaluation reports and working React/FastAPI integrations. Prioritize a genuinely supported same-play video-to-field graphic and video-domain evidence. Keep unknown measurements unavailable; do not fabricate tracks, labels, rights, identity accuracy or route metrics. BDB 2025 is officially withdrawn. Work independently within the user's existing scope and visually verify UI changes.
