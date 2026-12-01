import cv2, numpy as np, pandas as pd, pytest
from routevision.calibration import (add_field_coords, apply_homography, dlt_homography,
                                     estimate_homography, field_point, reprojection_error)

H_TRUE = np.array([[0.05, 0.01, 10.0], [0.002, 0.06, 5.0], [1e-4, 2e-4, 1.0]])
PIX = np.array([[100, 200], [900, 210], [850, 600], [150, 620], [500, 400], [300, 300]], float)


def test_dlt_recovers_known_homography():
    field = apply_homography(H_TRUE, PIX)
    H = dlt_homography(PIX, field)
    assert np.allclose(apply_homography(H, PIX), field, atol=1e-6)
    probe = np.array([[420., 333.]])
    assert np.allclose(apply_homography(H, probe), apply_homography(H_TRUE, probe), atol=1e-6)


def test_matches_opencv():
    field = apply_homography(H_TRUE, PIX)
    Hc, _ = cv2.findHomography(PIX, field, 0)
    assert np.allclose(apply_homography(dlt_homography(PIX, field), PIX),
                       apply_homography(Hc, PIX), atol=1e-5)


def test_noise_gives_bounded_error():
    rng = np.random.RandomState(0)
    field = apply_homography(H_TRUE, PIX)
    H = estimate_homography(PIX + rng.randn(*PIX.shape) * 1.0, field)
    assert reprojection_error(H, PIX, field)["mean"] < 1.0  # sub-yard for ~1px noise


def test_collinear_rejected():
    line = np.array([[0, 0], [1, 1], [2, 2], [3, 3]], float)
    with pytest.raises(ValueError):
        dlt_homography(line, line)


def test_field_point_and_add_coords():
    assert field_point(50, "near_hash")[0] == 50
    df = pd.DataFrame({"foot_x": [500.], "foot_y": [400.]})
    out = add_field_coords(df, H_TRUE)
    assert np.allclose(out[["fx", "fy"]].to_numpy(), apply_homography(H_TRUE, [[500, 400]]))


# ---- keyframe / moving camera ----
from routevision.calibration import Calibration, fit_calibration


def _pts(H, frame, pix=PIX):
    f = apply_homography(H, pix)
    return [{"frame": frame, "pixel": p.tolist(), "field": q.tolist()} for p, q in zip(pix, f)]


def test_fixed_mode_uses_all_points_any_frame():
    cal, err = fit_calibration(_pts(H_TRUE, 0) + _pts(H_TRUE, 50, PIX + 5 - 5), "fixed")
    assert cal.mode == "fixed" and np.allclose(cal.H_at(0), cal.H_at(999))
    assert err[0]["mean"] < 1e-6


def test_keyframes_exact_at_keyframes_and_blend_between():
    H2 = H_TRUE.copy(); H2[0, 2] += 8.0          # camera "pans": field x offset changes
    cal, _ = fit_calibration(_pts(H_TRUE, 0) + _pts(H2, 100), "keyframes")
    p = np.array([[400., 300.]])
    assert np.allclose(apply_homography(cal.H_at(0), p), apply_homography(H_TRUE, p), atol=1e-6)
    assert np.allclose(apply_homography(cal.H_at(100), p), apply_homography(H2, p), atol=1e-6)
    mid = apply_homography(cal.H_at(50), p)[0, 0]
    lo, hi = sorted([apply_homography(H_TRUE, p)[0, 0], apply_homography(H2, p)[0, 0]])
    assert lo < mid < hi                                           # between the two keyframes
    assert np.allclose(cal.H_at(-10), cal.H_at(0)) and np.allclose(cal.H_at(500), cal.H_at(100))


def test_keyframe_field_coords_follow_moving_camera():
    H2 = H_TRUE.copy(); H2[0, 2] += 8.0
    cal, _ = fit_calibration(_pts(H_TRUE, 0) + _pts(H2, 10), "keyframes")
    df = pd.DataFrame({"frame": [0, 10, 0], "track_id": [1, 1, 2], "foot_x": [400., 400., 100.], "foot_y": [300., 300., 200.]})
    out = cal.add_field_coords(df)
    w = H_TRUE[2, 0] * 400 + H_TRUE[2, 1] * 300 + 1.0     # offset is added before the perspective divide
    assert abs((out.fx[1] - out.fx[0]) - 8.0 / w) < 1e-6   # same pixel, camera moved => field x shifts
    assert np.allclose(out.loc[2, ["fx", "fy"]].to_numpy(), apply_homography(H_TRUE, [[100, 200]])[0])


def test_underdetermined_keyframe_rejected():
    with pytest.raises(ValueError):
        fit_calibration(_pts(H_TRUE, 0)[:3], "keyframes")
