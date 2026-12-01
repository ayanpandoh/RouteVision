# Ground-truth tracking metrics

`scripts/evaluate_identity_tracking.py` evaluates **one annotated sequence** from
headerless MOT ground-truth and tracker files. It measures identity agreement
against the supplied annotations. It does not infer truth from track lengths,
run a detector, download weights, or modify cached detections or benchmark logs.
No real identity benchmark score is reported here: the audited football clip has
cached detections/tracks, but no corresponding ground-truth identity annotations.
The existing player detection dataset has per-image boxes, not temporal IDs.

## Run

From the project root:

```sh
.venv/bin/python scripts/evaluate_identity_tracking.py \
  --gt /path/to/sequence/gt/gt.txt \
  --tracker /path/to/sequence/tracker.txt \
  --classes 1 --min-visibility 0.25 --iou-threshold 0.5
```

The command writes a single JSON report to stdout. Redirect stdout to a file if
desired. Errors go to stderr with nonzero exit status. Rates are fractions,
not percentages; undefined rates are JSON `null`, never NaN/Infinity. The report
includes input paths, frame offsets, selected backend/version, protocol options,
input/evaluated counts, per-GT identity completeness, and explicit limitations.

- `--backend auto` prefers a working **motmetrics** installation. If its import
  or evaluation fails, the report names the exception and selects the documented
  `builtin` backend. `--backend motmetrics` fails instead of falling back;
  `--backend builtin` makes the local protocol explicit and repeatable.
- `--hota auto` uses **TrackEval** if usable. Otherwise `hota.value` is `null`,
  `status` is `unavailable`, and the report explains why. `--hota required` makes
  unavailability an error. `--hota off` disables it explicitly. **There is no
  local approximation of HOTA**, including no geometric mean substituted for it.
- Optional packages can be installed separately into the execution environment:
  `uv pip install --python .venv/bin/python motmetrics trackeval`.
  They are deliberately not added to shared project requirements by this change.
- The audit environment contained NumPy 2.4.6, SciPy 1.17.1, pandas 3.1.2 and
  Ultralytics 8.4.223, but neither optional evaluator. An isolated installation
  attempt failed because package-index DNS/network access was unavailable.
  Therefore the builtin backend and explicit HOTA-unavailable path were exercised
  locally; actual third-party backend parity remains unverified in this environment.
  A real motmetrics comparison test runs automatically when that package is usable.

## File contract and alignment

Ground truth uses top-left **xywh**, not corner xyxy:

```text
frame,id,left,top,width,height,mark[,class[,visibility]]
```

These are MOT16/17-style annotation fields: positive `mark` means evaluable;
zero/negative means ignored. `visibility` is a fraction in [0, 1]. Class IDs
come from the annotation's own taxonomy: MOT pedestrian class 1 is distinct from
COCO person class 0. With no `--classes`, every positively marked class is
eligible. Supply `--classes` explicitly for a single-class evaluation.
Seven-column GT has no class/visibility metadata. Filtering by class or a
positive visibility cutoff requires the corresponding metadata on every GT row
in the evaluation window; missing metadata is an error, never an assumed match.
GT columns after visibility are ignored. Older formats that put world coordinates
in GT columns 8–10 are not supported as such; explicitly convert them to the
seven-column GT form rather than mislabelling world coordinates as class/visibility.

Tracker files use:

```text
frame,id,left,top,width,height,score[,world_x,world_y,world_z]
```

Tracker columns after score are ignored, **never interpreted as class labels**.
Prepare predictions for the desired class before evaluation. This is a single
class or class-agnostic box comparison, not a class-aware multiclass evaluator.
Scores are included by default, including the common `-1` placeholder. Use
`--min-confidence` to apply an explicit score cutoff before matching.

Files may be comma- or whitespace-separated, may have blank lines, and must
have no header. The evaluator rejects missing numeric fields, nonfinite used
values, nonpositive box dimensions, fractional frames/IDs, and duplicate
`(frame,id)` observations. IDs are arbitrary nonnegative integers, not required
to match numerically between GT and tracker. Negative GT IDs are allowed only
on marked-out ignore boxes; repeated negative ignore IDs are allowed. Integer
values must be exactly representable within ±(2^53−1), also protecting optional
libraries which store IDs as floats.

Frames must be positive integers **after explicit offsets**. No frame shift or
coordinate-origin shift is guessed. Both files must use the same pixel origin,
image scale, timing, crop, and sequence. IoU uses continuous coordinates without
inclusive-pixel `+1` padding. There is no resizing, interpolation, spatial
registration, or cross-camera association.

By default, evaluate every integer frame from the minimum through maximum frame
in the **union of both input files**, before class/visibility/confidence filters.
Tracker observations on frames with no GT count as false positives. Completely
empty intervening frames do not create a missed GT observation. Explicit
`--frame-start`/`--frame-end` restrict both files and are recorded in the report;
use them only for a genuinely annotated interval. Fully annotate all evaluated
objects on every relevant frame, or exclude unannotated intervals explicitly.
Do not concatenate sequences: coincident identity numbers would be treated as
the same identity. There is no multi-sequence aggregation in this command.

RouteVision caches instead have a header, zero-based `frame`, and
`frame,track_id,x1,y1,x2,y2,conf,cx,cy`. They are deliberately rejected by this
MOT loader. For a cache whose boxes and timing match the GT, explicitly convert:

```python
import pandas as pd

df = pd.read_csv("/path/to/tracks.csv")
mot = pd.DataFrame({
    "frame": df.frame + 1, "id": df.track_id,
    "left": df.x1, "top": df.y1,
    "width": df.x2 - df.x1, "height": df.y2 - df.y1,
    "score": df.conf, "world_x": -1, "world_y": -1, "world_z": -1,
})
mot.to_csv("/path/to/tracker.txt", index=False, header=False)
```

Alternatively preserve zero-based frames during conversion and pass
`--tracker-frame-offset 1`; do not apply both shifts. There is also an explicit
`--gt-frame-offset`. Converting a tracker cache does not create GT annotations.

## Class, visibility, and ignore-box protocol

GT is evaluated when `mark > 0`, its class is selected (if specified), and its
visibility meets the cutoff (if positive). All other GT boxes in the selected
window form the ignore set. These rows contribute neither GT observations nor
misses, switches, fragmentation, or completeness denominators.

Default `--ignore-policy suppress` removes a tracker observation if:

1. It has IoU at least `--ignore-iou` (default 0.5) with any ignored box, and
2. It has **no eligible overlap with any evaluated GT box** at the ID/CLEAR IoU
   threshold (default 0.5).

The second condition conservatively protects real candidates and duplicate
predictions around evaluated objects: they remain available for matching or FP
counting. Suppression is class-agnostic and many-to-one: multiple predictions
may be suppressed by one ignored box. The report counts both ignored GT boxes
and suppressed tracker observations. `--ignore-policy count` drops ignored GT
but keeps all predictions for scoring; unmatched predictions are FPs.

This is a **custom rectangular ignore protocol**, not official MOTChallenge
preprocessing. It does not implement dataset-specific distractor assignments,
crowd masks, segmentation/polygon ignore regions, intersection-over-prediction
area rules, or per-benchmark class remapping. Large crowd regions therefore
cannot be treated as containment masks with this IoU rule. Use the official
TrackEval dataset loader/evaluation pipeline for leaderboard-comparable numbers.
The same filtered observations are used by all reported metrics, including HOTA.
Ignore suppression is performed once at the configured ID/CLEAR threshold;
it is not repeated at each HOTA alpha. Changing that threshold can thus change
HOTA's input when suppression is enabled. State this custom protocol with results.

## Exact metric definitions

Let G and P be the numbers of evaluated GT and retained tracker observations.
A pair is eligible only if it occurs in the same frame and `IoU >= threshold`.
Matching is one-to-one within each frame. Ties are deterministic for the builtin
backend given sorted numeric IDs; do not interpret an arbitrary tie as evidence
of visual identity quality.

### IDF1: global identity assignment

For every GT identity g and tracker identity p, let C[g,p] count **all frames**
where their observations are geometrically eligible, independent of which pairs
were chosen by the local CLEAR matcher. Solve one global one-to-one bipartite
assignment that maximizes the sum of C. Unpaired identities contribute zero.
This is equivalent to minimizing IDFP+IDFN because G and P are fixed. The
builtin implementation uses SciPy's Hungarian assignment on this count matrix.
It is not greedy per-identity matching and cannot assign one tracker identity
to multiple GT identities, even when their lifetimes do not overlap.

- IDTP = summed eligible co-occurrences under that global assignment.
- IDFN = G − IDTP; IDFP = P − IDTP.
- IDF1 = 2 × IDTP / (G + P).
- ID precision = IDTP / P; ID recall = IDTP / G.

An identity split or merger can reduce IDF1 despite perfect box recall. Numeric
label equality between GT and tracker is irrelevant. This follows the global
identity-count formulation used by
[py-motmetrics](https://github.com/cheind/py-motmetrics/blob/develop/motmetrics/metrics.py)
and its [identity-metric reference](https://arxiv.org/abs/1609.01775).

### MOTA, local matching, and identity switches

With `motmetrics`, the installed library's `MOTAccumulator` produces local
MATCH/SWITCH/MISS/FP events, using IoU distance `1 − IoU`, invalid pairs masked
as NaN, and unlimited switch memory. Package version is recorded.

With `builtin`, process frames chronologically, GT IDs in numeric order:
first preserve each GT identity's most recent tracker mapping when that
prediction is present, still eligible, and not already used. Mapping memory
persists across gaps. Then assign the remaining boxes by maximum eligible
match cardinality, breaking that objective by minimum summed `1 − IoU`.
Unmatched GT observations are FNs; unmatched predictions are FPs. Matches,
including switch events, are TPs. An ID switch is counted when a matched GT
identity gets a tracker ID different from its previous matched tracker ID,
including across missed or absent frames, with no timeout. A first match is not
a switch. Reusing one tracker ID for a different GT identity is penalized by
global IDF1 but is not itself a GT-side switch if that new GT has no prior match.

MOTA = 1 − (FN + FP + identity switches) / G. It may be negative; it is never
clamped. Detection precision = TP/P; recall = TP/G. These rates do not enforce
one consistent identity over time. A missing GT denominator yields `null`.

The builtin path is explicitly **CLEAR-style**, with the above matching rule;
it does not claim bit-for-bit equivalence to every motmetrics version. Some
versions differ in preservation of previous correspondences across gaps and in
assignment/tie handling. Select and record `--backend motmetrics` for that
library's precise event semantics. The global IDF1 construction is separate
from these local association choices.

### Fragmentation and completeness

For each evaluated GT identity, consider only its chronological annotated,
eligible observations. Its local match status is tracked or missed.

- **Fragmentations:** number of tracked runs after the first tracked run,
  separated by one or more missed **GT observations**. Leading/trailing misses
  do not add a fragmentation. An ID change without an intervening miss adds a
  switch but no fragmentation. A period with no evaluable GT observation
  (unannotated absence or visibility/class exclusion) does not itself fragment.
- **Completeness:** locally matched GT observations / eligible GT observations
  for that identity. This is detection coverage under the chosen local matcher,
  not IDF1 or proof that one identity was retained. The per-identity report gives
  numerator, denominator, completeness, and fragmentations.
- **Mean completeness:** unweighted mean of per-identity completeness.
  Recall instead weights identities by their number of GT observations.
- **Mostly tracked:** completeness ≥ 0.8; **partially tracked:**
  0.2 ≤ completeness < 0.8; **mostly lost:** completeness < 0.2.

Zero denominators yield `null`. IDF1 with only predictions or only GT is zero;
IDF1 with neither is undefined. Counts remain available for empty sequences.

### HOTA

When usable, TrackEval receives dense, separately remapped GT/tracker identity
indices, full unthresholded per-frame IoU matrices, and evaluated observation
counts. TrackEval computes its own global alignment, association matching, and
standard overlap-alpha sweep; its returned HOTA array and threshold array are
preserved in JSON, alongside their unweighted mean. The ID/CLEAR IoU gate is
not applied to these similarity matrices. All values are fractions. Empty GT
is reported as undefined. See the
[official HOTA implementation](https://github.com/JonathonLuiten/TrackEval/blob/master/trackeval/metrics/hota.py)
and [HOTA paper](https://arxiv.org/abs/2009.07736).

## Read-only baseline audit (2026-11-30)

These are existing real-clip artifacts, **not new identity benchmark results**.
The audit read the stored files and called the existing summary functions;
it did not rerun detection/tracking or append benchmark rows.

- Clip: `data/videos/Kickoff_Baker_v_Benedictine_2014.webm`, 943 video frames.
- Legacy tracks: `data/cache/tracks_21b398981cd3.csv`.
- The fresh read-only summary reproduced **11,813 observations, 438 tracker IDs,
  median track length 7 frames, 80 tracks ≥30 frames, 22 tracks ≥100 frames,
  median observed-frame concurrency 14, 416 late births**, and mean
  **7.465753424657534 gaps per track**. Observed frame indices span 0–940.
- Its existing fragmentation proxy is 438/14 = **31.285714285714285**. The
  existing `fragmentation_stats` concurrency median omits frames with no tracks;
  this is not the GT-based fragmentation defined above.
- The values agree with `results/track_stats.jsonl` and the legacy row of
  `results/tracker_benchmark.jsonl`. Existing speed measurements are historical;
  no new timing claim is made from a CSV summary.

Reproduce the read-only summary:

```sh
.venv/bin/python -B - <<'PY'
import json
import pandas as pd
from routevision.tracking import fragmentation_stats

df = pd.read_csv("data/cache/tracks_21b398981cd3.csv")
print(json.dumps(fragmentation_stats(df, 943), indent=2))
PY
```

### Cached detector floor and the installed secondary pass

`routevision/tracking.py` caches detection boxes at a default confidence floor
of **0.05**, after `keep_box` rejects height <20 or width <6 pixels. The
cache key includes source/weights, image size, class selection, floor and
maximum frames. `track_detections` applies `score >= det_conf` and then the
optional ROI before calling the tracker on every video frame. Frames/images
are decoded for BoT-SORT only when GMC or appearance ReID needs them.

For the audited clip, `models/player_best.pt`, image size 1280 and class [0],
the current cache key resolves to `data/cache/dets_0e4eacc518a6.csv`:

- 27,479 cached boxes; minimum stored confidence 0.050009243190288544.
- 13,987 boxes have score ≥0.25; 21,146 have score ≥0.10.
- **7,159** boxes have strictly 0.10 < score < 0.25. Their presence makes the
  normal secondary-pass score band available; this count is not a count of
  successful secondary associations.

Verified by inspecting **installed Ultralytics 8.4.223**, rather than assuming
upstream documentation matches this environment:

- `ultralytics/trackers/byte_tracker.py`, `BYTETracker._split_detections`:
  high scores satisfy `score >= track_high_thresh`; low scores satisfy
  **`score > track_low_thresh` and `score < track_high_thresh`**. Equality at
  the low threshold is excluded; equality at the high threshold is high.
- `BYTETracker.update` calls `_second_association` after the first association.
  It takes remaining tracks whose state is **Tracked**, compares them against
  low-score boxes by **IoU only**, and calls assignment with distance threshold
  **0.5**. It does not resurrect every lost track through this pass.
- `BOTSORT` inherits from `BYTETracker`. In this installed version
  `max_frames_lost = args.track_buffer`, with no frame-rate scaling.
- `byte_legacy_conf0.25` uses det/high/low/new = 0.25, making the low-score band
  empty. `byte_default` feeds scores ≥0.10 with high 0.25 and low 0.10, so boxes
  strictly between those boundaries can reach pass two. A sufficient cache
  condition is floor ≤ low; more generally, the effective floor must be below
  high to admit any part of that open interval. A floor above low truncates it.
- `run_tracking` without an explicit config still defaults to `conf=0.25`,
  which feeds no low-score boxes even though `TrackerConfig()` itself defaults
  to `det_conf=0.10`. Callers must select the intended configuration explicitly.

The archived benchmark contains 20 rows, including ROI variants and rows
labelled `ROI_v1_TOO_TIGHT`. Its legacy/default rows record 438/424 tracks and
median lengths 7/10. The no-ReID BoT-SORT GMC comparisons record 408 tracks
without GMC and 305 with sparse optical flow; the corrected ROI+90-frame-buffer
row records 178 tracks. These are stored behavioral measurements on one clip,
not fresh evaluations, causal proof, or evidence of improved true identity
accuracy. Neither class filtering nor identity metrics can repair missing GT.

## Validation

```sh
.venv/bin/python -B -m pytest tests/test_tracking_evaluation.py tests/test_tracking.py -q -p no:cacheprovider
```

The new tests use explicitly hand-calculated fixtures for geometry, inclusive
IoU gating, maximum-cardinality frame assignment, global assignment versus
greedy matching, splits/mergers, ambiguous crossings, misses/switches/fragmentation,
completeness thresholds, conservative ignore suppression, invalid input, empty
sequences, frame offsets, strict CLI JSON, and missing optional dependencies.
These fixtures are unit tests and are never presented as measured benchmark
results. Optional motmetrics parity is tested on an unambiguous sequence when
available; optional TrackEval output is checked against perfect identity when
available, otherwise its unavailable state must be explicit.

Observed verification in this shared workspace on 2026-11-30:

- The command above: **50 passed, 1 skipped** in 3.84 seconds. The skip is the
  actual motmetrics comparison because the optional package is absent. The
  existing real-clip cached-detection replay regression also passed.
- A complete `pytest` run could not collect the concurrently developed
  `tests/test_calibration_quality.py`: first its module was absent, then its
  `fit_quality` import was unavailable as that module was being written.
- A separate broader run with only that calibration test file excluded recorded
  **124 passed, 2 failed, 1 skipped, 1 deselected**. It preceded the last added
  integral-frame normalization regression. Failures were
  `tests/test_api.py::test_exports` and
  `tests/test_viz.py::test_export_annotated_video_is_readable_and_honours_range`.
  Both reported an unavailable `h264_videotoolbox` compression session and
  produced unusable exported video. These are outside the evaluator's four-file
  scope; no export or calibration changes were made by this task.
