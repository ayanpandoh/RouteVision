# Calibration quality utility

`routevision/calibration_quality.py` is standalone. It does not modify the
existing calibration, camera-following, API, or main application flows. The
parent application must store validation separately and apply its gates before
showing physical measurements. A saved homography alone is a fit, not validation.

## Integration API

```python
fit_quality(
    pixel, field, holdout_pixel=(), holdout_field=(), *,
    camera_id, calibration_frame, image_size,
    reviewed_interval=None, holdout_independent=False, thresholds=None,
) -> dict

validate_quality_record(
    quality, *, pixel, field, camera_id, calibration_frame, image_size, H=None,
) -> dict

project_checked(
    H, points, quality, frame, *,
    camera_id, calibration_frame, image_size, pixel, field,
    pixel_sigma_px=None,
) -> dict
```

All pixel/field inputs have shape `(N, 2)`. Pixel coordinates use the supplied
image's resolution and orientation. `image_size` is `(width, height)`. Field
coordinates are yards, X in `[0, 120]` including both end zones and Y in
`[0, 160/3]`, measured consistently from the caller's chosen sideline. No
sideline orientation or known yard identities are inferred.

`camera_id` must identify the actual clip/view/camera segment, not a generic
label reused across footage. `calibration_frame` identifies the frame whose
landmarks were clicked. `frame` is the frame to project, in the same clip's
frame numbering. A reviewed interval has this exact structure:

```python
review = {
    "camera_id": camera_id,
    "start_frame": first_reviewed_frame,  # inclusive
    "end_frame": last_reviewed_frame,    # inclusive
    "reviewer": reviewer_name,
    "notes": review_notes,
}
```

Creating that record attests that the reviewer checked that **this one H**
applies throughout the named interval. The module cannot establish that a
camera is stationary or a registration is correct. A pan, zoom, cut, lens change,
or unsupported registration requires a separately fitted and reviewed
calibration. Reviewing the endpoints alone does not establish between-frame
accuracy. This utility does not blend matrices or propagate a review to another
homography.

Example using independently collected measurements (variables are supplied by
the caller; there is no built-in real-footage validation set):

```python
import numpy as np
from routevision.calibration_quality import fit_quality, project_checked

quality = fit_quality(
    saved_pixels, saved_field_yards,
    independently_clicked_holdout_pixels, independently_known_holdout_yards,
    camera_id=clip_view_id, calibration_frame=reference_frame,
    image_size=(width, height), reviewed_interval=review,
    holdout_independent=True,
)
# Persist quality as JSON separately from the saved calibration.
# Use exactly this fit, or check the saved H against it before publishing results.
H = np.asarray(quality["homography"])
result = project_checked(
    H, observed_footpoints, quality, current_frame,
    camera_id=clip_view_id, calibration_frame=reference_frame,
    image_size=(width, height), pixel=saved_pixels, field=saved_field_yards,
)
if result["validation"]["passed"]:
    for point in result["points"]:
        if point["usable"]:
            consume_field_position(point["field_xy_yd"])
```

`project_checked` returns `{"validation": ..., "points": [...]}`. Validation
checks the bound calibration and recomputes the gate once per batch. Every point
has its own `usable`, `field_xy_yd`, `jacobian_yd_per_px`, `covariance_yd2`,
`sigma_major_yd`, `horizon_distance_px`, and `flags`. A valid calibration does
not imply every point is usable. Any point flag withholds `field_xy_yd` as JSON
`null`. On a failed record or calibration gate, all points are withheld.

`validate_quality_record` returns `passed`, `reasons`, and `calibration_id`.
It can check a saved calibration before physical route inference or export.
Supply the actual current saved landmarks, not landmark copies taken from an
unrelated quality record. `H` is optional for this validation-only API; when H
will actually be used, pass it or use `project_checked`, which requires it.

The fit uses normalized DLT on the fitting set only. It does not run RANSAC or
discard inconvenient points. A pre-existing RANSAC fit can differ from this
fit and fail `homography_mismatch`; neither silently receives the other's
validation. The module does not change the existing calibration-save behavior.

## JSON evidence and identity

`fit_quality` returns native JSON values (including lists, numbers, booleans,
and nulls), with these fields:

| Field | Meaning |
| --- | --- |
| `schema_version` | Currently integer `1`. |
| `calibration_id` | SHA-256 of exact fit pixel/field pairs, camera ID, calibration frame, and image size; independent of pair order. |
| `record_id` | SHA-256 of the complete record excluding `record_id`. |
| `homography` | The fitted pixel-to-yard matrix, normalized up to projective scale. |
| `fit_landmarks`, `holdout_landmarks` | Separate named pixel/field observations and provenance. |
| `holdout_independent` | Caller attestation combined with acceptable holdout provenance. |
| `review` | The explicit review record, or null. |
| `thresholds`, `field_bounds` | Policy and coordinate bounds used for this evaluation. |
| `fit_residual_yd` | In-sample diagnostic; never reported as physical-position accuracy. |
| `holdout_error_yd` | Count, names, per-landmark errors, mean, RMSE, maximum, and invalid names. All distances in yards. |
| `geometry` | Fitting hull vertices, hull areas, image hull fraction, coordinate spans, and axis ratios in both spaces. |
| `holdout_projection_flags` | Flags for every supplied holdout, in input order. |
| `max_landmark_sigma_yd` | Largest conditional local pixel sensitivity across fit and holdout observations. |
| `gate` | `passed` and machine-readable `reasons`. |

Missing holdouts yield null error statistics, never zero accuracy. If a holdout
cannot be projected safely, its error is null and **all aggregate error
statistics are null**, so a convenient valid subset cannot conceal a bad point.
Finite holdout errors remain reportable outside the fit hull, but such holdouts
fail the support gate.

Validation checks the record digest, rebuilds the fit from evidence, recomputes
diagnostics and gate, checks the calibration identity against the caller's
current saved calibration, and optionally compares H up to scale and sign.
Reported numeric diagnostics permit only tiny numerical roundoff across linear
algebra implementations; gate booleans and rejection reasons must match.
Changing the fit, camera, reference frame, resolution, review, thresholds, or
holdouts requires a new quality record. Merely setting a stored `passed` flag
cannot validate a calibration. An incomplete `{"gate": {"passed": true}}` is
rejected.

These hashes provide binding and edit detection, **not authentication**. A caller
that fabricates all measurements and review metadata can create another
self-consistent record. The parent must control who can submit reviews and
independence attestations and retain their provenance. This is not a signed
measurement certificate. Reordering the same pairs or rescaling H is accepted;
moving or resizing clicks is not.

## Holdouts and quality gate

Choose fitting and holdout landmarks before fitting or tuning a policy.
Holdouts must be independently observed ground-plane landmarks with known field
coordinates. Do not generate them by applying H or its inverse, propagate them
from fitting landmarks, or select a favorable split after seeing errors.
The implementation rejects overlapping IDs, identical pixel/field coordinates,
and near-identical cross-set coordinates within `1e-6` pixels/yards. These checks
cannot prove observational independence; explicit attestation is also required.

The typed API exposes `Landmark`, `ReviewedInterval`, `QualityThresholds`,
`fit_calibration_quality(...) -> CalibrationQuality`,
`project_footpoint(quality, pixel, *, camera_id, frame, pixel_sigma_px=None)`, and
`projection_jacobian(H, pixel)`. `Landmark.provenance` accepts `manual`, `surveyed`,
`synthetic`, `propagated`, or `model_projected`. The last two cannot qualify as
independent holdouts. The array wrapper assumes manually assigned landmarks;
it cannot determine their origin from the numbers. Synthetic provenance allows
mathematical checks only and supplies no real-world evidence.

At least four distinct, nondegenerate fitting correspondences are required.
Normalized DLT checks rank eight even for a four-pair configuration with three
collinear points. Fit landmarks straddling a horizon are rejected. Axis spread
is the smaller/larger singular-value ratio of centered coordinates, not a
bounding-box aspect ratio. Hulls use all fitted landmarks, not a hidden inlier
subset.

All of the following must pass: independent holdouts; explicit same-camera
review containing the calibration frame; bounded review duration; adequate
fitting spread in both image and field; valid fit/holdout projections; holdouts
inside the fitting hull; bounded landmark sensitivity; bounded holdout RMSE and
maximum error. Default thresholds and accepted configuration ranges are:

| Threshold | Default | Allowed range |
| --- | --- | --- |
| `min_holdout` | 3 | Integer 1–1000 |
| `max_holdout_rmse_yd` | 0.75 yd | 0.000001–10 yd |
| `max_holdout_error_yd` | 1.5 yd | 0.000001–20 yd |
| `min_image_hull_fraction` | 0.01 | 0.000001–1 |
| `min_field_hull_area_yd2` | 10 yd² | 0.000001–6400 yd² |
| `min_axis_ratio` | 0.01 | 0.000001–1, required in both spaces |
| `max_local_sigma_yd` | 1 yd | 0.000001–10 yd |
| `pixel_sigma_px` | 1 px | 0.01–20 px |
| `horizon_margin_px` | 2 px | 0.01–100 px |
| `max_reviewed_interval_frames` | 300 | Integer 1–10000, inclusive frame count |

These are configurable engineering policies, **not validated accuracy targets**.
NaN, infinity, booleans as numbers, non-integer counts, and out-of-range settings
are rejected. Choose thresholds appropriate to the downstream application using
separate validation data; keep a final test set separate from that tuning.

## Footpoint sensitivity and invalidity

For image point `(u,v)`, let `w = h20*u + h21*v + h22` and
`(X,Y) = (h0*p/w, h1*p/w)`. Differentiating the projective divide gives
`J[i,j] = (h[i,j] - field[i]*h[2,j]) / w`, in yards per pixel.
An isotropic input click/footpoint covariance `Cpx = sigma_px² I` propagates as
`Cyd = J Cpx Jᵀ`. `sigma_major_yd` is the square root of its largest eigenvalue.

This first-order sensitivity is conditional on an exact, fixed H and a chosen
pixel-noise scale. It omits landmark coordinate error, homography parameter
uncertainty, distortion, camera motion, non-planar feet, identity switches and
systematic footpoint bias. It is not a total error estimate, a confidence
interval, or an accuracy guarantee. A bounding-box bottom center may not be an
actual ground contact point, especially when a player jumps or is occluded.

Point rejection flags include:

- `near_horizon`: distance to `h20*u+h21*v+h22=0` is at/below the pixel margin,
  or the homogeneous denominator is numerically unsafe.
- `behind_horizon`: denominator is on the opposite side from the fitted ground
  plane. H's arbitrary sign is resolved using the fitted observations.
- `out_of_field`, `out_of_image`: projected yards or input pixels leave the
  stated bounds. Coordinates are never clipped back into range.
- `extrapolation`: pixel lies outside the convex hull of fitted landmarks,
  even when the image and field bounds contain it.
- `uncertainty_exceeded`: local principal standard deviation exceeds policy.
- `outside_reviewed_interval`, `camera_mismatch`, `quality_gate_failed`:
  calibration evidence does not support this request.
- `nonfinite_pixel`, `nonfinite_projection`: numerical inputs or mapping fail.

An affine map has no finite horizon and reports null horizon distance.
Frames at both reviewed endpoints are accepted; frames beyond either endpoint
are withheld. There is no temporal clamping or extrapolation.

## Candidate white-line detection and manual fallback

`propose_white_lines(image_bgr, *, config=None) -> LineProposals` accepts a uint8
BGR frame. It selects green HSV context, dilates that context to include nearby
paint, selects bright low-saturation pixels, and uses Canny plus probabilistic
Hough line detection. `LineDetectorConfig` bounds votes, minimum length fraction,
maximum gap, green-context radius, and maximum proposal count.

The only per-proposal fields are `start_px`, `end_px`, and `length_px`. There are
**no field coordinates, yard-line numbers, player identities, calibration, or
accuracy scores**. A person must identify which actual marks are known field
landmarks. The result always has `manual_landmarks_required=True`. If no turf or
usable segments are found, `manual_fallback_required=True` and a reason direct
the user to click known landmarks manually. Even successful proposals require
manual yard assignment and independent holdouts. Lighting, artificial turf,
logos, jerseys, occlusion, and graphics can cause misses or false proposals.

The image-segment behavior follows OpenCV's documented
[HoughLinesP transform](https://docs.opencv.org/4.x/d9/db0/tutorial_hough_lines.html).
OpenCV also documents
[planar homographies](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html).
The uncertainty formula above follows directly by differentiating the
projective divide; it is not an empirical football measurement model.

## Existing OBJ evidence audit

Inspected local artifacts on 2026-11-30:

- `scripts/calibrate_obj_demo.py` and `frontend/public/demo/spatial.json`: six
  manually clicked fitting correspondences at broadcast frame 0, using the
  40/50 yard lines crossed with a sideline and both hash rows. The end-zone
  coordinate convention makes their X values 50 and 60. All six are used in
  fitting. **There is no held-out set.** The stored mean residual is about
  0.0934 yd (maximum 0.1305 yd), which is an in-sample diagnostic only.
- That fitting hull occupies 34,280.5 px², about 14.88% of the 640×360 image.
  Its known-field hull spans only X 50–60 and Y 0–29.75, area 297.5 yd².
  Good algebraic fit inside that region does not validate the rest of the field.
- The spatial artifact has 330 frame entries, with 96 non-null projections
  covering frames 0–95. Its ORB/RANSAC registration diagnostics are in image
  pixels and do not constitute independent yard-error validation. Narrative
  visual checks at frames 0, 60, 80 and 95 are not a structured review attesting
  one fixed H across that interval, nor per-frame independent yard measurements.
- `scripts/seed_obj_route_project.py` and
  `data/cache/route_projects/obj-multiview.json`: the broadcast view has 96
  calibrations derived from the existing frame transforms. Some landmark sets
  are regenerated by inverse-projecting field intersections. They are derived
  fitting inputs, **not independent validation**. The saved point objects only
  contain `pixel` and `field`; there are no holdout or quality evidence records.
- The same project's replay view has zero calibrations and six pixel-only
  foot observations (three receiver/defender pairs). Alignment is unconfirmed.
  These supply no known-yard validation, calibrated route, or physical speed.

Running this utility diagnostically on the original six OBJ landmarks, without
inventing holdouts or review metadata, fails with `insufficient_holdout`,
`holdout_not_independent`, and `review_required`. No quality record was written
into those artifacts. Real footage accuracy, registration transfer error,
footpoint accuracy, and between-frame camera validity remain unmeasured.

## Verification scope

`tests/test_calibration_quality.py` uses exact synthetic correspondences and
synthetic green/white images only. Checks cover independent holdout errors
(including a known 3–4–5 yard displacement), no holdout influence on fitting,
rank degeneracy, hull geometry, numerical Jacobians, exact affine covariance,
horizon behavior, invalid field/image/interval projections, bounded policies,
JSON serialization, record/calibration binding, edited evidence, forged pass
flags, and image-only line proposals with manual fallback. Those are software
and geometry checks, not real-world accuracy measurements.

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  tests/test_calibration_quality.py tests/test_calibration.py \
  tests/test_camera_motion.py tests/test_multiview.py -q -p no:cacheprovider
```
