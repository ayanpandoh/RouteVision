"""Exact synthetic geometry checks, not evidence of real footage accuracy."""
from dataclasses import replace
import hashlib
import json

import cv2
import numpy as np
import pytest

from routevision.calibration_quality import (
    Landmark,
    LineDetectorConfig,
    QualityThresholds,
    ReviewedInterval,
    fit_calibration_quality,
    fit_quality,
    project_checked,
    project_footpoint,
    projection_jacobian,
    propose_white_lines,
    validate_quality_record,
)


H = np.array([[0.1, 0.01, 10], [0.002, 0.08, 2], [0.0002, 0.0001, 1.]])
FIT_PIXELS = [(100, 100), (500, 100), (500, 350), (100, 350), (300, 150), (200, 280)]
HOLDOUT_PIXELS = [(230, 180), (350, 240), (420, 300)]
REVIEW = ReviewedInterval("synthetic-camera", 10, 30, "test reviewer", "Exact synthetic fixture only")


def mapped(matrix, pixels):
    homogeneous = np.c_[np.asarray(pixels, float), np.ones(len(pixels))] @ np.asarray(matrix).T
    return homogeneous[:, :2] / homogeneous[:, 2:]


def landmarks(pixels, prefix, matrix=H):
    return [Landmark(f"{prefix}-{i}", tuple(p), tuple(q), provenance="synthetic")
            for i, (p, q) in enumerate(zip(pixels, mapped(matrix, pixels)))]


def fitted(**overrides):
    args = dict(fit_landmarks=landmarks(FIT_PIXELS, "fit"),
                holdout_landmarks=landmarks(HOLDOUT_PIXELS, "holdout"),
                image_size=(640, 360), camera_id="synthetic-camera", calibration_frame=10,
                review=REVIEW, holdout_independent=True)
    args.update(overrides)
    return fit_calibration_quality(**args)


def project(quality, pixel=(300, 220), **overrides):
    args = dict(camera_id="synthetic-camera", frame=20)
    args.update(overrides)
    return project_footpoint(quality, pixel, **args)


def test_exact_projective_fit_and_independent_holdout_errors_are_separate():
    q = fitted()
    assert q.gate.passed
    assert q.fit_residual_yd.count == 6
    assert q.holdout_error_yd.count == 3
    assert q.fit_residual_yd.max < 1e-10
    assert q.holdout_error_yd.max < 1e-10
    assert np.allclose(mapped(q.homography, HOLDOUT_PIXELS), mapped(H, HOLDOUT_PIXELS), atol=1e-10)
    assert project(q).usable
    json.dumps(q.to_dict(), allow_nan=False)


def test_holdout_does_not_influence_fit_and_reports_known_yard_errors():
    points = landmarks(HOLDOUT_PIXELS, "holdout")
    shifted = [replace(p, field=(p.field[0] + 3, p.field[1] + 4)) for p in points]
    q = fitted(holdout_landmarks=shifted)
    assert np.allclose(mapped(q.homography, FIT_PIXELS), mapped(H, FIT_PIXELS), atol=1e-10)
    assert q.fit_residual_yd.max < 1e-10
    assert q.holdout_error_yd.per_landmark == pytest.approx((5, 5, 5))
    assert q.holdout_error_yd.mean == pytest.approx(5)
    assert q.holdout_error_yd.rmse == pytest.approx(5)
    assert q.holdout_error_yd.max == pytest.approx(5)
    assert {"holdout_rmse_exceeded", "holdout_max_error_exceeded"} <= set(q.gate.reasons)


@pytest.mark.parametrize("overrides,reason", [
    ({"holdout_landmarks": []}, "insufficient_holdout"),
    ({"holdout_independent": False}, "holdout_not_independent"),
    ({"review": None}, "review_required"),
    ({"camera_id": "different-camera"}, "review_camera_mismatch"),
    ({"calibration_frame": 9}, "calibration_frame_not_reviewed"),
    ({"review": replace(REVIEW, end_frame=1000)}, "review_interval_too_long"),
])
def test_gate_fails_closed(overrides, reason):
    q = fitted(**overrides)
    assert not q.gate.passed
    assert reason in q.gate.reasons
    assert not project(q).usable
    if not overrides.get("holdout_landmarks", [1]):
        assert q.holdout_error_yd.mean is None
        assert q.holdout_error_yd.rmse is None
    json.dumps(q.to_dict(), allow_nan=False)


def test_independence_must_be_explicit_by_default():
    q = fit_calibration_quality(landmarks(FIT_PIXELS, "fit"), landmarks(HOLDOUT_PIXELS, "held"),
                                image_size=(640, 360), camera_id="synthetic-camera",
                                calibration_frame=10, review=REVIEW)
    assert "holdout_not_independent" in q.gate.reasons


@pytest.mark.parametrize("kind", ["id", "pixel", "field"])
def test_holdout_leakage_rejected_even_with_new_labels(kind):
    a = landmarks(FIT_PIXELS, "fit")[0]
    b = landmarks(HOLDOUT_PIXELS, "held")[0]
    reused = {"id": replace(b, name=a.name), "pixel": replace(b, pixel=a.pixel),
              "field": replace(b, field=a.field)}[kind]
    with pytest.raises(ValueError, match="independent|overlap"):
        fitted(holdout_landmarks=[reused])


@pytest.mark.parametrize("provenance", ["propagated", "model_projected"])
def test_derived_holdouts_cannot_pass_gate(provenance):
    points = [replace(p, provenance=provenance) for p in landmarks(HOLDOUT_PIXELS, "held")]
    q = fitted(holdout_landmarks=points)
    assert "holdout_not_independent" in q.gate.reasons


def test_geometry_reports_actual_convex_hull_coverage_and_spread():
    q = fitted()
    g = q.geometry
    assert g.pixel_hull_area_px2 == pytest.approx(400 * 250)
    assert g.image_hull_fraction == pytest.approx(100000 / (640 * 360))
    assert g.pixel_span == pytest.approx((400, 250))
    assert len(g.pixel_hull) == 4
    assert 0 < g.pixel_axis_ratio <= 1
    assert g.field_hull_area_yd2 > 0
    assert len(g.field_hull) == 4
    assert g.field_axis_ratio > 0


def test_concentrated_landmarks_fail_geometry_gate_despite_zero_residual():
    pix = [(300, 200), (302, 200), (302, 202), (300, 202)]
    held = [(300.5, 200.5), (301.5, 200.5), (301, 201.5)]
    q = fitted(fit_landmarks=landmarks(pix, "tiny"), holdout_landmarks=landmarks(held, "held"))
    assert q.fit_residual_yd.max < 1e-10
    assert "insufficient_image_spread" in q.gate.reasons
    assert "insufficient_field_spread" in q.gate.reasons


@pytest.mark.parametrize("pixels", [
    [(0, 0), (100, 0), (200, 0), (300, 0)],
    [(100, 100), (200, 100), (300, 100), (100, 200)],  # 3 collinear: DLT rank < 8
    [(100, 100), (500, 100), (500, 100), (100, 350)],
])
def test_underdetermined_or_duplicate_fits_are_rejected(pixels):
    with pytest.raises(ValueError, match="degenerate|duplicate|rank"):
        fitted(fit_landmarks=landmarks(pixels, "bad"), holdout_landmarks=[])


def test_minimum_four_landmarks_fit_exactly():
    q = fitted(fit_landmarks=landmarks(FIT_PIXELS[:4], "fit"))
    assert q.gate.passed
    assert q.holdout_error_yd.max < 1e-10


def test_analytic_jacobian_matches_independent_finite_difference():
    p = np.array([310., 210.])
    step = 1e-3
    numerical = np.column_stack([(mapped(H, [p + d])[0] - mapped(H, [p - d])[0]) / (2 * step)
                                 for d in np.eye(2) * step])
    assert np.allclose(projection_jacobian(H, p), numerical, atol=1e-10)
    assert np.allclose(projection_jacobian(-H * 1e-50, p), numerical, atol=1e-10)


def test_affine_uncertainty_has_exact_covariance_and_pixel_sigma_scaling():
    matrix = np.array([[.1, 0, 10], [0, .05, 1], [0, 0, 1]])
    q = fitted(fit_landmarks=landmarks(FIT_PIXELS, "fit", matrix),
               holdout_landmarks=landmarks(HOLDOUT_PIXELS, "held", matrix))
    a, b = project(q), project(q, pixel_sigma_px=2)
    assert np.allclose(a.covariance_yd2, [[.01, 0], [0, .0025]])
    assert a.sigma_major_yd == pytest.approx(.1)
    assert b.sigma_major_yd == pytest.approx(.2)
    assert np.allclose(b.covariance_yd2, np.array(a.covariance_yd2) * 4)


@pytest.mark.parametrize("frame", [9, 31])
def test_temporal_extrapolation_withholds_field_positions(frame):
    p = project(fitted(), frame=frame)
    assert "outside_reviewed_interval" in p.flags
    assert p.field_xy_yd is None
    assert not p.usable


@pytest.mark.parametrize("frame", [10, 30])
def test_reviewed_interval_endpoints_are_inclusive(frame):
    assert project(fitted(), frame=frame).usable


def test_camera_mismatch_is_rejected_for_otherwise_identical_frame():
    p = project(fitted(), camera_id="other")
    assert "camera_mismatch" in p.flags
    assert p.field_xy_yd is None


def test_spatial_extrapolation_is_flagged_even_inside_field_and_image():
    p = project(fitted(), pixel=(550, 200))
    assert "extrapolation" in p.flags
    assert "out_of_field" not in p.flags
    assert p.field_xy_yd is None


def test_out_of_field_and_out_of_image_flags_are_independent():
    p = project(fitted(), pixel=(2000, 1000))
    assert {"out_of_image", "out_of_field", "extrapolation"} <= set(p.flags)
    assert p.field_xy_yd is None


def horizon_quality():
    # Ground plane lies below y=50; known synthetic horizon at exactly y=50.
    matrix = np.array([[.1, 0, 1], [0, .01, 1], [0, .01, -.5]])
    pixels = [(100, 100), (500, 100), (500, 300), (100, 300)]
    held = [(200, 150), (300, 200), (400, 250)]
    return fitted(fit_landmarks=landmarks(pixels, "fit", matrix),
                  holdout_landmarks=landmarks(held, "held", matrix))


@pytest.mark.parametrize("y,flag", [(50, "near_horizon"), (51, "near_horizon"), (20, "behind_horizon")])
def test_horizon_and_wrong_side_projections_are_invalid(y, flag):
    p = project(horizon_quality(), pixel=(250, y))
    assert flag in p.flags
    assert p.field_xy_yd is None
    json.dumps(p.to_dict(), allow_nan=False)


def test_uncertainty_amplifies_near_horizon_and_can_reject_projection():
    q = horizon_quality()
    near = project(q, pixel=(250, 60))
    far = project(q, pixel=(250, 250))
    assert near.sigma_major_yd > far.sigma_major_yd * 10
    assert "uncertainty_exceeded" in near.flags


def test_holdout_outside_hull_has_errors_but_fails_support_gate():
    q = fitted(holdout_landmarks=landmarks([(550, 200), (560, 210), (570, 220)], "held"))
    assert q.holdout_error_yd.max < 1e-10
    assert "holdout_extrapolation" in q.gate.reasons


def test_horizon_holdout_reports_null_errors_instead_of_nonfinite_numbers():
    q = horizon_quality()
    held = [Landmark(f"bad-{i}", (200 + 10 * i, 50), (20 + i, 20), "synthetic") for i in range(3)]
    q = fitted(fit_landmarks=landmarks([(100, 100), (500, 100), (500, 300), (100, 300)],
                                      "fit", np.asarray(q.homography)), holdout_landmarks=held)
    assert q.holdout_error_yd.mean is None
    assert q.holdout_error_yd.invalid_names == ("bad-0", "bad-1", "bad-2")
    assert "invalid_holdout_projection" in q.gate.reasons
    json.dumps(q.to_dict(), allow_nan=False)


@pytest.mark.parametrize("kwargs", [
    {"max_holdout_rmse_yd": float("inf")}, {"max_holdout_error_yd": float("nan")},
    {"min_holdout": 0}, {"min_holdout": 2.5}, {"min_image_hull_fraction": 0},
    {"min_axis_ratio": -1}, {"horizon_margin_px": 0}, {"max_local_sigma_yd": 1000},
    {"max_reviewed_interval_frames": 0}, {"pixel_sigma_px": 0},
])
def test_thresholds_are_bounded_and_cannot_disable_checks(kwargs):
    with pytest.raises(ValueError):
        QualityThresholds(**kwargs)


def test_configurable_error_gate_and_uncertainty_gate():
    held = [replace(p, field=(p.field[0] + .5, p.field[1])) for p in landmarks(HOLDOUT_PIXELS, "held")]
    assert fitted(holdout_landmarks=held).gate.passed
    assert not fitted(holdout_landmarks=held,
                      thresholds=QualityThresholds(max_holdout_rmse_yd=.25)).gate.passed
    q = fitted(thresholds=QualityThresholds(max_local_sigma_yd=.001))
    assert "landmark_uncertainty_exceeded" in q.gate.reasons
    assert "uncertainty_exceeded" in project(q).flags


@pytest.mark.parametrize("kwargs", [
    {"image_size": (0, 360)}, {"image_size": (640.5, 360)}, {"calibration_frame": -1},
    {"calibration_frame": 10.5}, {"camera_id": ""}, {"holdout_independent": "yes"},
])
def test_fit_metadata_is_strict(kwargs):
    with pytest.raises(ValueError):
        fitted(**kwargs)


@pytest.mark.parametrize("kwargs", [
    {"reviewer": ""}, {"notes": ""}, {"start_frame": 31}, {"end_frame": 10.5},
])
def test_review_requires_named_review_and_valid_explicit_frame_interval(kwargs):
    with pytest.raises(ValueError):
        replace(REVIEW, **kwargs)


@pytest.mark.parametrize("pixel", [(float("nan"), 100), (100, float("inf"))])
def test_nonfinite_footpoint_is_flagged(pixel):
    p = project(fitted(), pixel=pixel)
    assert "nonfinite_pixel" in p.flags
    assert p.field_xy_yd is None
    json.dumps(p.to_dict(), allow_nan=False)


def test_nonfinite_landmark_rejected():
    with pytest.raises(ValueError):
        Landmark("bad", (float("nan"), 100), (30, 20))


def test_line_detector_proposes_only_image_segments_on_exact_synthetic_turf():
    image = np.zeros((240, 400, 3), np.uint8)
    image[:] = (25, 130, 25)
    cv2.line(image, (50, 30), (50, 220), (255, 255, 255), 5)
    cv2.line(image, (70, 120), (360, 120), (255, 255, 255), 5)
    result = propose_white_lines(image)
    assert result.proposals
    assert result.manual_landmarks_required
    for line in result.proposals:
        assert line.length_px > 0
        assert len(line.start_px) == len(line.end_px) == 2
        assert set(line.to_dict()) == {"start_px", "end_px", "length_px"}
    assert any(abs(p.start_px[0] - 50) < 6 and abs(p.end_px[0] - 50) < 6 for p in result.proposals)
    assert any(abs(p.start_px[1] - 120) < 6 and abs(p.end_px[1] - 120) < 6 for p in result.proposals)
    json.dumps(result.to_dict(), allow_nan=False)


@pytest.mark.parametrize("color", [(0, 0, 0), (255, 255, 255), (25, 130, 25)])
def test_no_turf_or_no_white_lines_returns_manual_fallback(color):
    image = np.zeros((120, 200, 3), np.uint8)
    image[:] = color
    result = propose_white_lines(image)
    assert result.proposals == ()
    assert result.manual_landmarks_required
    assert result.manual_fallback_required
    assert result.reason


def test_white_background_outside_green_context_is_excluded():
    image = np.zeros((240, 400, 3), np.uint8)
    image[140:] = (25, 130, 25)
    cv2.line(image, (20, 30), (380, 30), (255, 255, 255), 5)
    assert not propose_white_lines(image).proposals


@pytest.mark.parametrize("image", [np.zeros((10, 10)), np.zeros((10, 10, 3), float),
                                    np.zeros((0, 0, 3), np.uint8)])
def test_detector_rejects_invalid_image_inputs(image):
    with pytest.raises(ValueError):
        propose_white_lines(image)


@pytest.mark.parametrize("kwargs", [{"max_proposals": 0}, {"hough_votes": -1},
                                    {"min_length_fraction": 0}, {"green_context_radius_px": 10000}])
def test_detector_configuration_is_bounded(kwargs):
    with pytest.raises(ValueError):
        LineDetectorConfig(**kwargs)


def array_arguments():
    return dict(pixel=FIT_PIXELS, field=mapped(H, FIT_PIXELS).tolist(),
                camera_id="synthetic-camera", calibration_frame=10, image_size=(640, 360))


def record():
    return fit_quality(**array_arguments(), holdout_pixel=HOLDOUT_PIXELS,
                       holdout_field=mapped(H, HOLDOUT_PIXELS).tolist(),
                       holdout_independent=True, reviewed_interval=REVIEW.to_dict())


def test_json_record_roundtrip_recomputes_gate_and_binds_existing_calibration():
    q = json.loads(json.dumps(record(), allow_nan=False))
    assert q["gate"]["passed"]
    assert q["schema_version"] == 1
    assert len(q["calibration_id"]) == 64
    assert validate_quality_record(q, **array_arguments(), H=H)["passed"]
    result = project_checked(H, [(300, 220), (550, 200)], q, 20, **array_arguments())
    assert result["validation"]["passed"]
    assert result["points"][0]["usable"]
    assert np.allclose(result["points"][0]["field_xy_yd"], mapped(H, [(300, 220)])[0])
    assert result["points"][1]["field_xy_yd"] is None
    assert "extrapolation" in result["points"][1]["flags"]
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("kwargs", [
    {"camera_id": "random-camera"}, {"calibration_frame": 11}, {"image_size": (1280, 720)},
    {"pixel": np.array(FIT_PIXELS) + 1}, {"field": mapped(H, FIT_PIXELS) + .1},
])
def test_record_cannot_validate_another_calibration(kwargs):
    args = array_arguments()
    args.update(kwargs)
    result = validate_quality_record(record(), **args, H=H)
    assert not result["passed"]
    assert "calibration_identity_mismatch" in result["reasons"]


def test_record_cannot_validate_random_homography_or_mark_random_calibration_validated():
    q = record()
    changed = H.copy()
    changed[0, 2] += 5
    result = project_checked(changed, [(300, 220)], q, 20, **array_arguments())
    assert not result["validation"]["passed"]
    assert "homography_mismatch" in result["validation"]["reasons"]
    assert result["points"][0]["field_xy_yd"] is None
    assert not validate_quality_record({"gate": {"passed": True}}, **array_arguments())["passed"]


@pytest.mark.parametrize("section", ["gate", "holdout_error_yd", "review", "thresholds", "homography"])
def test_edited_json_evidence_is_rejected(section):
    q = json.loads(json.dumps(record()))
    if section == "gate":
        q[section]["reasons"] = ["made-up"]
    elif section == "holdout_error_yd":
        q[section]["mean"] = 100
    elif section == "review":
        q[section]["end_frame"] = 100
    elif section == "thresholds":
        q[section]["max_holdout_error_yd"] = 10
    else:
        q[section][0][2] += 5
    assert not validate_quality_record(q, **array_arguments())["passed"]


def test_reordered_existing_landmarks_and_scaled_H_have_same_identity():
    args = array_arguments()
    args["pixel"] = list(reversed(args["pixel"]))
    args["field"] = list(reversed(args["field"]))
    assert validate_quality_record(record(), **args, H=-H*1e-20)["passed"]


def test_record_without_holdouts_or_review_is_diagnostics_only():
    q = fit_quality(**array_arguments())
    assert not q["gate"]["passed"]
    assert q["holdout_error_yd"]["mean"] is None
    assert not validate_quality_record(q, **array_arguments())["passed"]


def test_array_wrapper_rejects_mismatched_pair_counts_instead_of_silent_zip():
    with pytest.raises(ValueError):
        fit_quality(**array_arguments(), holdout_pixel=HOLDOUT_PIXELS, holdout_field=[])


def test_forged_passed_flag_is_recomputed_even_if_digest_is_updated():
    q = fit_quality(**array_arguments())
    q["gate"] = {"passed": True, "reasons": []}
    unsigned = {k: v for k, v in q.items() if k != "record_id"}
    q["record_id"] = hashlib.sha256(json.dumps(unsigned, sort_keys=True, separators=(",", ":"),
                                               allow_nan=False).encode()).hexdigest()
    assert not validate_quality_record(q, **array_arguments())["passed"]


def test_zero_bottom_right_entry_is_a_valid_projective_map():
    matrix = np.array([[.1, 0, 1], [0, .05, 1], [0, .01, 0]])
    q = fitted(fit_landmarks=landmarks(FIT_PIXELS, "fit", matrix),
               holdout_landmarks=landmarks(HOLDOUT_PIXELS, "held", matrix))
    assert q.holdout_error_yd.max < 1e-10


def test_numpy_scalar_configuration_serializes_as_plain_json():
    q = fitted(thresholds=QualityThresholds(min_holdout=np.int64(3)),
               review=replace(REVIEW, start_frame=np.int64(10)))
    json.dumps(q.to_dict(), allow_nan=False)


def test_extreme_finite_invalid_pixel_still_returns_json_safe_failure():
    p = project(fitted(), pixel=(1e308, 1e308))
    assert not p.usable
    assert p.field_xy_yd is None
    json.dumps(p.to_dict(), allow_nan=False)


@pytest.mark.parametrize("matrix", [None, np.zeros((3, 3)), np.full((3, 3), float("nan"))])
def test_checked_projection_requires_an_actual_matching_homography(matrix):
    result = project_checked(matrix, [(300, 220)], record(), 20, **array_arguments())
    assert not result["validation"]["passed"]
    assert "homography_mismatch" in result["validation"]["reasons"]
    assert result["points"][0]["field_xy_yd"] is None
