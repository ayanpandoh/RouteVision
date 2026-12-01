# RouteVision research expansion checklist

User brief: 30 November 2026. Execute autonomously; report measured evidence and blocked prerequisites.

- [x] Inventory existing modules, weights, CSVs, evaluation and UI.
- [x] Inspect hardware: Mac16,7, 24 GiB unified RAM, 14 CPU cores. PyTorch MPS works outside sandbox; CUDA absent.
- [x] Inspect credential presence without printing secrets: no Kaggle JSON, token file or credential environment variables present.
- [x] Record unchanged detector evaluation, existing tracking/calibration baseline and failure categories.
- [x] Research official BDB sources and inspect acquired 2017 / 2021 schemas. 2025 host withdrawal documented.
- [x] Add authenticated acquisition CLI and provenance manifests; acquire Week 1 and Week 2.
- [x] Add canonical, event-aware trajectory preparation and Parquet/data-quality reports.
- [x] Add shared physical-coordinate normalization, bounded resampling and trajectory features.
- [x] Add template, DTW, forest and masked GRU training/evaluation with grouped game splits.
- [x] Add validation-only confidence calibration/rejection, partial-route and corruption evaluation.
- [x] Train real route models; save checkpoints, splits, preprocessing and measured results.
- [x] Add historical distributions, representative actual trajectories, DTW neighbors and available contextual filters.
- [x] Add quality-gated video inference and API/UI integration, including honest unavailable states.
- [x] Add calibration holdout diagnostics, sensitivity and unreliable-projection rejection.
- [x] Add ground-truth identity metrics workflow; keep unannotated fragmentation separate.
- [x] Research video sources and seed factual annotation manifest (32 entries; zero qualified spatial clips).
- [x] Inspect flagship candidates/available frames; retain bounded OBJ detection/tracking outputs without claiming a full reconstruction.
- [x] Run unit/integration tests, real-data preparation/inference, desktop screenshot QA.
- [x] Write research report, reproduction commands, actual counts and remaining blockers.

## Still incomplete / blocked

- [ ] Acquire actual BDB 2025 CSVs: unavailable from the official host, not an authentication problem.
- [ ] Evaluate on a genuinely separate season with source route labels.
- [ ] Qualify and fully annotate 20–30 spatial video clips; larger targets remain future work.
- [ ] Establish real-video identity ground truth and report IDF1/MOTA; integrate a suitable HOTA implementation.
- [ ] Independently validate OBJ camera geometry and continuous route coverage; no current physical measurement claim.
- [ ] Validate moving-camera, per-frame homographies across complete routes.
- [ ] Complete a rights-cleared, calibrated Jefferson/Buffalo flagship demonstration.
- [ ] Improve jitter and early-prefix performance using a new untouched evaluation protocol.
- [ ] Repeat comprehensive mobile and every-page visual QA after the latest expansion. This session checked Route Lab at 1440×900 and 1920×1080.

Final verification: **235 Python tests passed, 1 skipped, 1 deselected; 30 frontend tests passed; TypeScript / Vite production build passed.** See [verification.json](../../results/research/verification.json) and the root [Claude handoff](../../CLAUDE_HANDOFF.md).

Design: extend Python modules and FastAPI; reuse existing Film Room/Route Builder. A new routes package owns canonical records, normalization, features, modeling and comparisons. Raw trajectories and trained binaries stay ignored; JSON reports retain provenance. Unreviewed or unreliable video calibration yields no physical metrics or classification. Existing detector evaluation is immutable. Competition labels retain originals; mappings are reported only for encountered labels. Whole games remain disjoint; separate seasons are explicit external tests. No fabricated route labels, identities, rights or metrics.
