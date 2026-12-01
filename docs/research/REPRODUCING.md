# Reproducing the research expansion

Run from the repository root with Python 3.11. Local model files and datasets are ignored by Git.

## Environment and launch

    uv pip install -p .venv/bin/python -r requirements.txt
    npm --prefix frontend install
    npm --prefix frontend run build
    scripts/serve.sh

Open http://127.0.0.1:8000/#/workspace/research for Route Lab. Development uses the existing API on port 8000 plus npm --prefix frontend run dev on 5173. The route sample and research views read local files through the API.

## Authorized data

Set KAGGLE_API_TOKEN in your own terminal; never save it in a project file. Your account must have accepted competition rules. This session's token was not persisted.

    .venv/bin/python scripts/acquire_nfl_data.py --source 2021
    .venv/bin/python scripts/acquire_nfl_data.py --source 2021 --out data/raw/nfl/bdb2021-week2 --file games.csv --file plays.csv --file players.csv --file week2.csv
    .venv/bin/python scripts/acquire_nfl_data.py --source official-sample

The first command downloads metadata plus Week 1. Source 2025 currently exposes only a withdrawal README. The script reports no tracking files, rather than downloading a third-party replacement. Do not publish raw competition data or exemplar-containing model packages.

## Prepare and train

    PYTHONPATH=. .venv/bin/python scripts/prepare_routes.py --raw data/raw/nfl/bdb2021 --out data/processed/nfl/bdb2021 --dataset bdb2021
    PYTHONPATH=. .venv/bin/python scripts/prepare_routes.py --raw data/raw/nfl/bdb2021-week2 --out data/processed/nfl/bdb2021-week2 --dataset bdb2021-week2
    PYTHONPATH=. .venv/bin/python scripts/prepare_routes.py --raw data/raw/nfl/official-2017 --out data/processed/nfl/official-2017 --dataset official-2017
    PYTHONPATH=. .venv/bin/python scripts/train_routes.py --data data/processed/nfl/bdb2021/trajectories.parquet --out models/routes --epochs 18 --seed 42
    PYTHONPATH=. .venv/bin/python scripts/evaluate_routes.py --data data/processed/nfl/bdb2021-week2/trajectories.parquet --out results/research/routes/week2_evaluation.json
    PYTHONPATH=. .venv/bin/python scripts/report_routes.py --data data/processed/nfl/bdb2021/trajectories.parquet --out results/research/routes

The trained artifacts are models/routes/models.joblib, gru.pt, evaluation.json, preprocessing.json and split.json. Joblib contains trusted local sklearn models and training exemplars; never load arbitrary uploaded pickle/joblib files. The GRU state is loaded with weights_only=True. Seeds and version records aid reproduction; floating-point/GPU results are not guaranteed bit-identical across hardware.

To test a genuinely separate season, use evaluate_routes.py with --require-separate-season on an authorized prepared dataset. It rejects overlapping seasons/games. An additional week from 2018 is not a cross-season test.

## Process real film

    PYTHONPATH=. .venv/bin/python scripts/process_route_clip.py --video data/videos/NFL_OBJ_Cowboys_2014.mp4 --track 1 --snap 0 --end 95 --out results/research/obj_clip_pipeline.json

This command actually ran. For the current OBJ file it returns tracking plus unavailable physical metrics, correctly, because no independent calibration review exists. It never treats pixels as yards.

In the app:
1. Upload a local authorized clip in Film Room and run the football model/tracker.
2. Assign/correct teams and choose the receiver.
3. Click known field landmarks in the Film Room calibration controls.
4. Open Route Lab → Analyze footage. Enter independent holdout landmarks, reviewer, frame interval and camera review. Holdouts must be separate known measurements, not values copied from the fitted projection.
5. Select the receiver, snap and endpoint, review play direction and endpoint meaning. Moving views require validated frame-specific camera support; do not attest that one H remains valid across an unreviewed pan.
6. Analyze. Poor coverage, unsupported camera intervals or implausible motion withhold results. Partial or unsupported endpoint windows return uncertain rankings.
7. Historical neighbors and cohorts are descriptive. Similarity to a typical NFL route does not establish route quality.

## Tracking GT and video curation

    PYTHONPATH=. .venv/bin/python scripts/evaluate_identity_tracking.py --help
    .venv/bin/python scripts/curate_video_benchmark.py --help
    .venv/bin/python scripts/curate_video_benchmark.py validate

See docs/TRACKING_METRICS.md and docs/VIDEO_SOURCE_RESEARCH.md for exact GT formats, ignore policy, registration/annotation/qualification commands and rights requirements. Fresh cached-comparison settings, repeats, cache hash and timings are in results/research/obj_tracker_benchmark.json. The original scripts/benchmark_trackers.py remains available; it appends to its historical archive, so use a separate output when reproducing research comparisons.

## Tests

    .venv/bin/python -m pytest -q
    npm --prefix frontend test
    npm --prefix frontend run build

The default pytest configuration excludes the synthetic slow training-plumbing test. Synthetic geometry validates implementation and is never reported as football-model accuracy. Final verified counts, exclusions and screenshots are in results/research/verification.json.
