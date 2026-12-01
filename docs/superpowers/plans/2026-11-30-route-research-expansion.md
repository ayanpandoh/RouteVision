# Route recognition and research expansion implementation plan

Goal: learn observed route categories from authorized NFL trajectories and expose reliable video-domain analysis and historical comparisons.

Architecture: preserve detector/tracker services; a shared routes package normalizes both chip data and checked video ground positions. Separate acquisition, schema inspection, preparation, model evaluation, inference, reference library and UI. Quality evidence gates all new physical route analysis.

Tech stack: existing Python/PyTorch/sklearn/FastAPI/React; Parquet and compiled DTW.

Spec: user expansion brief, with execution status in docs/research/EXPANSION_CHECKLIST.md.

## Constraints
- Source labels only, physical yards retained, games disjoint.
- Select hyperparameters, architecture, temperature and rejection on validation only.
- No automatic legal agreement acceptance without user approval.
- No ground-truth identity scores without identity annotations.
- No public distribution of competition data or copyrighted footage.

## Review focus
- Whole plays/game IDs must stay in one split.
- Missing spans must not create speeds or fabricated route segments.
- Changing calibration must invalidate its quality evidence.
- Partial trajectory probabilities and camera confidence need explicit domain limitations.
- Missing artifacts must produce unavailable states, never plausible demo values.

## Tasks and interfaces
- [x] Audit and baseline: unchanged results/eval.json hash plus hardware and dataset inventory in results/research/baseline.json.
- [x] Acquire: scripts/acquire_nfl_data.py emits provenance and exact credential/rule/availability blockers.
- [x] Prepare: routes.data.prepare(raw,out,dataset,hz) inspects actual schemas and writes canonical Parquet + quality JSON.
- [x] Normalize/features: routes.trajectory.normalize returns time, relative physical XY, validity/observation masks; feature_dict computes cuts and movement features.
- [x] Model experiment: train_routes.py runs feature templates, DTW exemplars, forests and GRU on grouped splits; saves artifacts, split IDs and evaluation JSON.
- [x] Library: routes.library.RouteLibrary returns real exemplars, contextual cohorts, quantile bands and DTW neighbors.
- [x] Quality: calibration_quality fits on fitting landmarks only, checks independent holdouts, frame interval, geometry and projection sensitivity.
- [x] Identity metrics: tracking_evaluation consumes explicit MOT ground truth and predictions; no fake HOTA fallback.
- [x] Video curation: manifest + curation CLI preserve rights, hash, split group and annotation provenance.
- [ ] Integrate API and Route Lab UI: actual references, results, calibration validation and selected receiver analysis.
- [ ] Run real-data/model/inference tests, visual QA, research figures and reproducibility report.
