# RouteVision route recognition research report

30 November 2026. This report distinguishes completed experiments, engineering validation and work blocked by unavailable evidence.

## What ran

The expansion preserves the existing fine-tuned YOLO11s weights and detector evaluation. A separate route-recognition pipeline was actually trained on authorized NFL Big Data Bowl 2021 Week 1 CSVs. It compares feature templates, DTW, Random Forests and a GRU. Week 2 evaluates the frozen selected model. The application now has a Route Lab for historical trajectories, comparisons, measured results and independently checked video projections.

This is not a completed video-domain route-recognition benchmark. No qualified, fully annotated spatial video clips are available yet. Jefferson's Buffalo catch remains a researched candidate rather than a claimed successful flagship.

## Acquisition, schemas and data quality

| Source | Actual acquisition | Raw tracking rows | Prepared trajectories | Source-labeled routes | Games |
|---|---|---:|---:|---:|---:|
| Official NFL 2017 sample | Games, plays, players, tracking and schema | 316,025 | 339 | 0 | 1 |
| BDB 2021 Week 1, season 2018 | Official authenticated Kaggle download | 986,022 | 4,822 | 4,226 | 13 |
| BDB 2021 Week 2, season 2018 | Official authenticated Kaggle download | 1,231,793 | 5,991 | 5,309 | 16 |
| BDB 2025 | Only the 78-byte official README remains | unavailable | unavailable | unavailable | unavailable |

Total: 2,533,840 raw tracking rows, 309,827 prepared position rows, 11,152 eligible trajectories, 9,535 source-labeled routes. Only Week 1 labels train/select models; Week 2 is an additional held-out evaluation. The unlabeled 2017 sample never receives guessed labels.

The 2025 host withdrew its dataset. Its authenticated page and downloaded README both state: “The dataset for this competition has been removed at the request of the host.” No unlicensed mirror was substituted. See results/research/acquisition.json and docs/qa/kaggle-2025-withdrawn.png.

Actual 2021 tracking columns include gameId, playId, nflId, frameId, playDirection, route, x, y, s, a, dir and event. Routes come from tracking.route. The 2025 adapter supports player_play.routeRan, but it has only schema-fixture tests because those real CSVs are unavailable. The 2017 file uses frame.id and PositionAbbr metadata, has no route labels or playDirection, and needs explicitly marked, unreviewed QB/line-based direction inference.

Joins validate metadata uniqueness. Exact duplicate rows are removed and counted; conflicting duplicate player/frame keys fail preparation. Week 2 contained 868 exact duplicate rows. Missing-value counts, encountered schemas, label counts and excluded play categories are stored in each quality.json. Rush/sack plays without observed pass release are excluded. Coverage gaps are preserved. Missing labels remain missing.

Competition data is for the authorized user's local, non-commercial research and education under the accepted rules. Raw data and exemplar-containing model artifacts are ignored by Git. The API/library must remain private; no permission to publicly redistribute the competition trajectories is claimed. A token was used transiently and was not written into project files.

## Canonical trajectories and taxonomy

Each position retains dataset, season, game/play/player IDs, position, available alignment, source route label, canonical label, source file, field XY, relative timestamp, frame, source speed/acceleration/direction, defensive proximity and snap/release/arrival events. The endpoint is min(pass release, snap + 4.6 seconds). Intended-route completion is unknown. The source may label a route whose visible pre-release movement has not yet reached its defining break.

Observed labels: ANGLE, CORNER, CROSS, FLAT, GO, HITCH, IN, OUT, POST, SCREEN, SLANT, WHEEL. No absent class was fabricated. CROSSING maps to CROSS only when encountered; original labels are retained. All 12 actual 2021 labels are unchanged.

Coordinates begin at the first observed post-snap position. X increases upfield; Y increases inward toward midfield based on the starting sideline. Lengths remain yards, time remains seconds. Relative position does not establish intended football alignment, and midfield/backfield orientation can be ambiguous. Individual alignment is missing from these acquired files.

Resampling uses 10 Hz. Only gaps up to 0.3 seconds interpolate; longer gaps remain masked. Source support is based on nearby native samples, so 29.97-fps video does not lose its observation channel merely because timestamps fail exact 10-Hz coincidences. Derivatives and path lengths do not bridge missing spans. Path efficiency is sum of segment endpoint displacements / sum of within-segment traveled distances; it is descriptive, not a route-quality score.

Features include displacement, width/depth, path length, duration, heading range, curvature, significant cuts, cut depth/time/angle/speed, speed, acceleration/deceleration, reversals and efficiency. Cut detection is a geometric heuristic with half-second support, not independently annotated break accuracy.

## Model design and selection

- Feature-template baseline: standardized training-class feature centroids.
- DTW: balanced random training exemplars, at most 12/class, physical-yard distance retained. This is a deliberately bounded baseline, not exhaustive nearest neighbor.
- Random Forest: 160 trees, balanced subsampling, depth 8 versus unrestricted depth, minimum leaf size 2.
- GRU: one recurrent layer, 48 hidden units, 7 input channels, weighted cross entropy, AdamW, gradient clipping, packed variable-length batches, 18 epochs. Channel statistics are fitted only on training routes.
- Transformer: omitted because this pilot has 4,226 labels and simpler measured baselines already provide a comparison.

Whole games split with fixed seed 42: 9 train games / 2 validation games / 2 test games, containing 2,980 / 694 / 552 routes. Players and routes from one play cannot cross partitions. Architecture and checkpoint are selected on validation macro F1. Temperature and an abstention threshold are fitted on validation only. Test data is used for reporting and robustness diagnostics, not hyperparameter selection. Calibration and model selection share the small validation set, so those estimates may be optimistic.

## Actual Week 1 held-out results

Scores below precede abstention. Macro F1 uses the full 12-class taxonomy.

| Model | Accuracy | Macro F1 | Weighted F1 | Measured batch inference ms/route |
|---|---:|---:|---:|---:|
| Feature template | 36.23% | 0.3282 | 0.3734 | 0.0030 |
| Random Forest, depth 8 | 56.52% | 0.4804 | 0.5732 | 0.0485 |
| Random Forest | 59.06% | 0.4805 | 0.5844 | 0.0477 |
| DTW exemplars | 31.70% | 0.3067 | 0.3296 | 1.1953 |
| GRU, selected on validation | 61.59% | 0.5677 | 0.6294 | 0.2198 |

These are batch prediction timings on this machine, excluding model loading, video detection, calibration and most preprocessing. GRU benchmarking used MPS; production API inference uses CPU. They are not end-to-end application latency.

The selected GRU uses validation temperature 1.0133 and threshold 0.70. It accepted 35.87% of test routes; accuracy on that accepted subset was 82.32%. This does not change overall accuracy to 82%. UNKNOWN means no usable model/input; UNCERTAIN means rejection or an unsupported partial/window contract. Top-three probabilities remain estimates, not verified camera confidence.

Week 2: the frozen GRU evaluated 5,309 labeled routes from 16 additional games, with no Week 1 game overlap. Accuracy 63.14%, macro F1 0.5882. It accepted 38.86%, with 83.23% accuracy among accepted routes. This is another week of the same season. Separate-season and video-domain generalization remain unmeasured.

Per-class precision/recall, full confusion matrices, calibration bins/ECE, rejection rates, splits and hashes are in models/routes/evaluation.json, split.json and results/research/routes/. Research plots are generated from those files.

## Partial and corrupted trajectories

Selected GRU, same held-out Week 1 routes:

| Condition | Macro F1 |
|---|---:|
| Full observed windows | 0.5677 |
| First 25% | 0.0272 |
| First 50% | 0.1621 |
| First 75% | 0.4119 |
| Independent 0.25-yard coordinate jitter | 0.2925 |
| 15% random missing observations | 0.5572 |
| Reduced frame rate | 0.5634 |
| Short occlusion | 0.5710 |

This is strong evidence that early prefixes and camera noise are unresolved problems. These perturbations are controlled diagnostics, not evidence of robustness to real video errors. Production partial or unsupported endpoint windows receive uncertain rankings. No claimed improvement from augmentation or denoising is made.

## Tracking and detector evidence

The original detector evaluation file has the same SHA-256 as the pre-expansion baseline. It remains mAP50 0.4650 pretrained / 0.9429 fine-tuned and mAP50-95 0.2445 / 0.5400, on 28 held-out images. Small-set variance, possible residual scene leakage and baseline/player label mismatch remain.

Fresh OBJ benchmark: same 330-frame video, fine-tuned detector, 640-pixel request, identical cached detections at floor 0.05, three balanced repetitions:

| Tracker | Tracks created | Fragmentation proxy | Median tracker ms/frame |
|---|---:|---:|---:|
| ByteTrack | 139 | 11.58 | 0.704 |
| BoT-SORT, no GMC | 133 | 12.09 | 0.714 |
| BoT-SORT, sparse optical-flow GMC | 127 | 10.58 | 3.612 |

GMC reduced this behavioral proxy and increased time on this particular clip. Fewer tracks can also reflect missed players or erroneous merges. No identity-accuracy improvement is claimed. All archived benchmarks remain unchanged.

The installed tracker code was audited: its secondary pass requires low < score < high, and the cached confidence floor leaves eligible low-score detections available. The identity evaluator accepts explicit MOT ground truth and reports documented global-assignment IDF1, MOTA, switches, fragmentation and completeness. HOTA remains unavailable without a suitable implementation. No real GT identity scores exist yet.

## Calibration and video transfer

Independent holdouts are separate from fitting landmarks. Quality records bind fitting data, camera, image dimensions and reviewed interval. The API preserves provenance, rejects synthetic proof, invalidates changed calibrations and withholds coordinates outside support, frame review, field bounds or sensitivity limits. Thresholds are engineering policy, not measured physical accuracy guarantees.

White-field-line proposals were computed on the actual OBJ frame: 90 image line candidates. This does not identify known yard lines automatically. Manual known-landmark selection remains required.

The OBJ calibration has no independent holdouts and fails the new gate. Its fitting residual is not physical accuracy. Production yards, speed, separation and route recognition are withheld. The older Route Builder output is a calibration preview; its numeric separation display is suppressed without validation. Manual annotations and image-space tracking remain available.

The actual production command ran on the real OBJ clip, created/reused detections and tracks, and returned UNKNOWN with physical metrics null because calibration was not established. A 96-frame annotated video was rendered and decoded successfully. Labels and highlights were visually inspected; overlap and occlusion still create clutter/fragmentation. A software H.264 fallback fixes previously empty exports when macOS hardware encoding is unavailable.

No manually fabricated trajectory made a flagship demonstration appear complete. Source NFL chip data powers a separately labeled historical welcome-page demo. It is not misrepresented as the featured OBJ video's reconstruction.

## Footage benchmark status

The manifest has 32 identifiable source entries, including official Rams candidates and the specified Jefferson breakdown. The source research inspected 19 local frame samples and 12 browser samples. There are zero qualified, fully annotated spatial clips. Source entries are not 32 qualified clips.

Jefferson's fourth-and-18 Buffalo catch is verified in the Vikings breakdown, with promising elevated views around 3:36 and 4:08. Studio cuts, overlays, timing, rights and full receiver visibility still require exact clip qualification. No new unlicensed footage was downloaded. The local OBJ clip remains the actual detection/tracking example.

The curation CLI registers assets and hashes, applies schema-validated annotation patches, records route/event/player provenance and checks same-play split leakage. The pilot target of 20–30 qualified clips and later 250 remains unmet. Existing evidence cannot support IDF1/HOTA or video route-classification accuracy.

## Working product features

Route Lab:
- Stored NFL route table, route/position filters and pagination.
- Full observed paths with playback, gaps, heuristic break annotations, source IDs and labels.
- Speed, acceleration and source defensive-proximity series.
- Contextual source-labeled cohorts, actual representative trajectories, medians and variation bands.
- Model comparison, confusion matrices, partial/corruption diagnostics and additional-week results.
- Manual receiver, snap, endpoint and direction controls; proposed candidates and motion-onset helpers are explicitly heuristic.
- Independent calibration holdout/interval review and quality-gated video route inference.
- Top-three predictions, uncertainty, DTW neighbors and descriptive comparisons when inputs support them.

The existing Film Room, team correction, ROI, detection caching, Route Builder and exports are preserved. The welcome page adds a separate real historical route sample and links into Route Lab. No hardcoded classifier scores are substituted for API results.

## Remaining work

1. Obtain licensed, continuous All-22 footage with independently annotated camera landmarks, routes and identities; qualify the first 20–30 clips.
2. Measure video-domain route accuracy and identity metrics before claiming a complete video-analysis product.
3. Address coordinate jitter sensitivity and poor prefix recognition with a new validation protocol and untouched test data.
4. Expand training beyond Week 1, increase rare-class support (only 27 WHEEL routes), measure uncertainty across many held-out games and obtain an authorized separate season.
5. Validate camera tracking and field-line identities, rather than treating fitting residual or line proposals as yard accuracy.
6. Benchmark tracklet stitching/ReID on actual identity GT; current proxies cannot select a trustworthy identity system.
7. Keep private competition exemplars out of public deployments and repository assets.

See REPRODUCING.md for exact commands. Verification counts and screenshot paths are recorded after the final test run in results/research/verification.json.
