"""Standalone planar calibration diagnostics; no real-world accuracy guarantee.

Fit and holdout observations must be selected separately *before* fitting. A
reviewed interval attests that this one homography is applicable throughout that
camera interval; this module neither tracks a camera nor interpolates matrices.
All field distances are yards. Pixel uncertainty is conditional on a fixed H.
"""
from dataclasses import asdict, dataclass
import hashlib
import json
from numbers import Integral, Real
from typing import Sequence

import cv2
import numpy as np


Point = tuple[float, float]
Matrix = tuple[tuple[float, ...], ...]
FIELD_BOUNDS = (0.0, 120.0, 0.0, 160.0 / 3.0)  # xmin, xmax, ymin, ymax; yards
_INDEPENDENT_SOURCES = {"manual", "surveyed", "synthetic"}
_SOURCES = _INDEPENDENT_SOURCES | {"propagated", "model_projected"}


class _Serializable:
    def to_dict(self) -> dict:
        """Plain values suitable for json.dumps(..., allow_nan=False)."""
        def plain(value):
            if isinstance(value, np.generic):
                return value.item()
            if isinstance(value, dict):
                return {k: plain(v) for k, v in value.items()}
            if isinstance(value, (tuple, list)):
                return [plain(v) for v in value]
            return value
        return plain(asdict(self))


def _bounded(name, value, low, high, *, integer=False):
    kind = Integral if integer else Real
    if (isinstance(value, (bool, np.bool_)) or not isinstance(value, kind)
            or not np.isfinite(value) or not low <= value <= high):
        raise ValueError(f"{name} must be {'an integer' if integer else 'finite'} in [{low}, {high}]")


def _text(name, value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be nonempty text")


def _point(value, name, *, finite=True):
    p = np.asarray(value, dtype=float)
    if p.shape != (2,) or (finite and not np.isfinite(p).all()):
        raise ValueError(f"{name} must be a {'finite ' if finite else ''}2D point")
    return tuple(float(x) for x in p)


def _matrix_tuple(matrix) -> Matrix:
    return tuple(tuple(float(x) for x in row) for row in matrix)


@dataclass(frozen=True)
class Landmark(_Serializable):
    name: str
    pixel: Point
    field: Point
    provenance: str = "manual"

    def __post_init__(self):
        _text("landmark name", self.name)
        object.__setattr__(self, "pixel", _point(self.pixel, "pixel"))
        object.__setattr__(self, "field", _point(self.field, "field"))
        if self.provenance not in _SOURCES:
            raise ValueError(f"provenance must be one of {sorted(_SOURCES)}")


@dataclass(frozen=True)
class ReviewedInterval(_Serializable):
    """An explicit human review record, inclusive at both frame endpoints."""
    camera_id: str
    start_frame: int
    end_frame: int
    reviewer: str
    notes: str

    def __post_init__(self):
        for name in ("camera_id", "reviewer", "notes"):
            _text(name, getattr(self, name))
        _bounded("start_frame", self.start_frame, 0, 10**9, integer=True)
        _bounded("end_frame", self.end_frame, self.start_frame, 10**9, integer=True)


@dataclass(frozen=True)
class QualityThresholds(_Serializable):
    """Engineering policy defaults, not experimentally established tolerances.

    Bounds forbid NaN/Inf, zero minima, and arbitrarily large bypass values.
    Even a relaxed policy still requires holdouts and an explicit interval review.
    """
    min_holdout: int = 3
    max_holdout_rmse_yd: float = 0.75
    max_holdout_error_yd: float = 1.5
    min_image_hull_fraction: float = 0.01
    min_field_hull_area_yd2: float = 10.0
    min_axis_ratio: float = 0.01
    max_local_sigma_yd: float = 1.0
    pixel_sigma_px: float = 1.0
    horizon_margin_px: float = 2.0
    max_reviewed_interval_frames: int = 300

    def __post_init__(self):
        bounds = {
            "max_holdout_rmse_yd": (1e-6, 10), "max_holdout_error_yd": (1e-6, 20),
            "min_image_hull_fraction": (1e-6, 1), "min_field_hull_area_yd2": (1e-6, 6400),
            "min_axis_ratio": (1e-6, 1), "max_local_sigma_yd": (1e-6, 10),
            "pixel_sigma_px": (0.01, 20), "horizon_margin_px": (0.01, 100),
        }
        for name, (low, high) in bounds.items():
            _bounded(name, getattr(self, name), low, high)
        _bounded("min_holdout", self.min_holdout, 1, 1000, integer=True)
        _bounded("max_reviewed_interval_frames", self.max_reviewed_interval_frames, 1, 10000, integer=True)


@dataclass(frozen=True)
class ErrorSummary(_Serializable):
    count: int
    names: tuple[str, ...]
    per_landmark: tuple[float | None, ...]
    mean: float | None
    rmse: float | None
    max: float | None
    invalid_names: tuple[str, ...]


@dataclass(frozen=True)
class GeometryReport(_Serializable):
    pixel_hull: tuple[Point, ...]
    pixel_hull_area_px2: float
    image_hull_fraction: float
    pixel_span: Point
    pixel_axis_ratio: float
    field_hull: tuple[Point, ...]
    field_hull_area_yd2: float
    field_span_yd: Point
    field_axis_ratio: float


@dataclass(frozen=True)
class QualityGate(_Serializable):
    passed: bool
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class CalibrationQuality(_Serializable):
    homography: Matrix
    camera_id: str
    calibration_frame: int
    image_size: tuple[int, int]
    field_bounds: tuple[float, float, float, float]
    fit_landmarks: tuple[Landmark, ...]
    holdout_landmarks: tuple[Landmark, ...]
    holdout_independent: bool
    review: ReviewedInterval | None
    thresholds: QualityThresholds
    fit_residual_yd: ErrorSummary
    holdout_error_yd: ErrorSummary
    geometry: GeometryReport
    holdout_projection_flags: tuple[tuple[str, ...], ...]
    max_landmark_sigma_yd: float | None
    gate: QualityGate


@dataclass(frozen=True)
class FootpointProjection(_Serializable):
    usable: bool
    field_xy_yd: Point | None
    jacobian_yd_per_px: Matrix | None
    covariance_yd2: Matrix | None
    sigma_major_yd: float | None
    horizon_distance_px: float | None  # None for an affine map (no finite horizon)
    flags: tuple[str, ...]


def _hull(points):
    """Float64 monotone-chain convex hull, counterclockwise."""
    points = sorted(set(map(tuple, points)))

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def half(sequence):
        out = []
        for p in sequence:
            while len(out) >= 2 and cross(out[-2], out[-1], p) <= 0:
                out.pop()
            out.append(p)
        return out

    return tuple(half(points)[:-1] + half(reversed(points))[:-1])


def _area(hull):
    if len(hull) < 3:
        return 0.0
    p = np.asarray(hull) - hull[0]
    return float(abs(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - p[:, 1] * np.roll(p[:, 0], -1))) / 2)


def _axis_ratio(points):
    singular = np.linalg.svd(points - points.mean(axis=0), compute_uv=False)
    return float(singular[-1] / singular[0]) if singular[0] > 0 else 0.0


def _inside_hull(hull, point):
    vertices = np.asarray(hull)
    if np.any(point < vertices.min(axis=0) - 1e-9) or np.any(point > vertices.max(axis=0) + 1e-9):
        return False
    edges = np.roll(vertices, -1, axis=0) - vertices
    delta = np.asarray(point) - vertices
    cross = edges[:, 0] * delta[:, 1] - edges[:, 1] * delta[:, 0]
    tolerance = 1e-9 * max(1.0, float(np.max(np.abs(edges))) ** 2)
    return bool(np.all(cross >= -tolerance))


def _inside_field(point, bounds):
    x0, x1, y0, y1 = bounds
    # Roundoff tolerance only; never clip positions back into the field.
    return x0 - 1e-8 <= point[0] <= x1 + 1e-8 and y0 - 1e-8 <= point[1] <= y1 + 1e-8


def _homography(matrix):
    h = np.asarray(matrix, float)
    if h.shape != (3, 3) or not np.isfinite(h).all() or not np.any(h):
        raise ValueError("homography must be a finite nonzero 3x3 matrix")
    h = h / np.max(np.abs(h))  # stable under homogeneous scale and sign
    if np.linalg.matrix_rank(h) < 3:
        raise ValueError("homography is singular / degenerate")
    return h


def _fit_dlt(pixel, field):
    """Normalized DLT, with full rank checks even for exactly four pairs."""
    def normalize(points):
        center = points.mean(axis=0)
        scale = np.sqrt(2) / np.mean(np.linalg.norm(points - center, axis=1))
        t = np.array([[scale, 0, -scale * center[0]], [0, scale, -scale * center[1]], [0, 0, 1]])
        return (points - center) * scale, t

    if _axis_ratio(pixel) < 1e-10 or _axis_ratio(field) < 1e-10:
        raise ValueError("degenerate collinear landmarks")
    p, tp = normalize(pixel)
    f, tf = normalize(field)
    rows = []
    for (x, y), (u, v) in zip(p, f):
        rows.extend([[-x, -y, -1, 0, 0, 0, u*x, u*y, u],
                     [0, 0, 0, -x, -y, -1, v*x, v*y, v]])
    _, singular, vt = np.linalg.svd(rows, full_matrices=True)
    if singular[7] <= singular[0] * 1e-10:
        raise ValueError("degenerate landmark configuration: DLT rank below 8")
    h = _homography(np.linalg.solve(tf, vt[-1].reshape(3, 3)) @ tp)
    w = np.c_[pixel, np.ones(len(pixel))] @ h[2]
    if w.mean() < 0:
        h = -h
        w = -w
    if np.any(w <= 1e-12):
        raise ValueError("degenerate fitted landmarks span or touch the horizon")
    return h


def projection_jacobian(homography, pixel) -> np.ndarray:
    """Exact local d(field yards)/d(image pixels); raises at the horizon.

    J_ij = (H_ij - field_i * H_2j) / w, w = H_2 @ [u,v,1].
    This is a local first-order derivative, not total position uncertainty.
    """
    h = _homography(homography)
    p = np.r_[_point(pixel, "pixel"), 1.0]
    scale = float(np.max(np.abs(p)))
    scaled = p / scale
    q = h @ scaled
    if abs(q[2]) <= 1e-12 * np.linalg.norm(h[2]) * np.linalg.norm(scaled):
        raise ValueError("pixel lies on the homography horizon")
    field = q[:2] / q[2]
    return ((h[:2, :2] - field[:, None] * h[2, :2]) / q[2]) / scale


def _diagnose(h, pixel, geometry, image_size, bounds, thresholds, sigma):
    """Return raw finite geometry internally; public projection withholds on flags."""
    flags = []
    if not np.isfinite(pixel).all():
        return None, None, None, None, None, ("nonfinite_pixel",)
    width, height = image_size
    if not (0 <= pixel[0] < width and 0 <= pixel[1] < height):
        flags.append("out_of_image")
    if not _inside_hull(geometry.pixel_hull, pixel):
        flags.append("extrapolation")
    with np.errstate(over="ignore", invalid="ignore"):
        q = h @ np.r_[pixel, 1.0]
    if not np.isfinite(q).all():
        return None, None, None, None, None, tuple(flags + ["nonfinite_projection"])
    normal = np.linalg.norm(h[2, :2])
    with np.errstate(over="ignore"):
        distance = float(abs(q[2]) / normal) if normal > 1e-15 else None
    if distance is not None and not np.isfinite(distance):
        distance = None
    if q[2] <= 0:
        flags.append("behind_horizon")
    if (distance is not None and distance <= thresholds.horizon_margin_px) or abs(q[2]) <= 1e-12:
        flags.append("near_horizon")
    if "behind_horizon" in flags or "near_horizon" in flags:
        return None, None, None, None, distance, tuple(flags)
    field = q[:2] / q[2]
    jacobian = projection_jacobian(h, pixel)
    covariance = sigma**2 * (jacobian @ jacobian.T)
    if not (np.isfinite(field).all() and np.isfinite(covariance).all()):
        flags.append("nonfinite_projection")
        return None, None, None, None, distance, tuple(flags)
    major = float(np.sqrt(max(0, np.linalg.eigvalsh(covariance)[-1])))
    if not _inside_field(field, bounds):
        flags.append("out_of_field")
    if major > thresholds.max_local_sigma_yd:
        flags.append("uncertainty_exceeded")
    return tuple(float(x) for x in field), _matrix_tuple(jacobian), _matrix_tuple(covariance), major, distance, tuple(flags)


def _errors(landmarks, projections):
    errors = tuple(float(np.linalg.norm(np.asarray(p) - lm.field)) if p is not None else None
                   for lm, p in zip(landmarks, projections))
    invalid = tuple(lm.name for lm, error in zip(landmarks, errors) if error is None)
    mean = rmse = maximum = None
    if errors and not invalid:
        mean = float(np.mean(errors))
        rmse = float(np.sqrt(np.mean(np.square(errors))))
        maximum = float(max(errors))
    return ErrorSummary(len(landmarks), tuple(p.name for p in landmarks), errors, mean, rmse, maximum, invalid)


def _check_landmarks(points, image_size, bounds, label):
    for p in points:
        if not isinstance(p, Landmark):
            raise ValueError(f"{label} must contain Landmark instances")
        if not (0 <= p.pixel[0] < image_size[0] and 0 <= p.pixel[1] < image_size[1]):
            raise ValueError(f"{label} pixel lies outside image")
        if not _inside_field(p.field, bounds):
            raise ValueError(f"{label} known field position lies outside field_bounds")
    for key in ("name", "pixel", "field"):
        values = [getattr(p, key) for p in points]
        if len(set(values)) != len(values):
            raise ValueError(f"duplicate {label} landmark {key}")


def fit_calibration_quality(
    fit_landmarks: Sequence[Landmark], holdout_landmarks: Sequence[Landmark] = (), *,
    image_size: tuple[int, int], camera_id: str, calibration_frame: int,
    review: ReviewedInterval | None = None, holdout_independent: bool = False,
    thresholds: QualityThresholds | None = None, field_bounds=FIELD_BOUNDS,
) -> CalibrationQuality:
    """Fit H using ONLY fit_landmarks and evaluate every supplied holdout.

    No RANSAC, holdout filtering, or selection of the best split is performed.
    Disjoint IDs, pixels and known field points are enforced. The caller must
    also attest independent measurement provenance; code cannot prove that.
    A failed gate still returns diagnostics, but projections are withheld.
    """
    thresholds = thresholds if thresholds is not None else QualityThresholds()
    if not isinstance(thresholds, QualityThresholds):
        raise ValueError("thresholds must be QualityThresholds")
    _text("camera_id", camera_id)
    _bounded("calibration_frame", calibration_frame, 0, 10**9, integer=True)
    if not isinstance(holdout_independent, bool):
        raise ValueError("holdout_independent must be an explicit boolean")
    if review is not None and not isinstance(review, ReviewedInterval):
        raise ValueError("review must be ReviewedInterval or None")
    if len(image_size) != 2:
        raise ValueError("image_size must be (width, height)")
    for value in image_size:
        _bounded("image dimension", value, 1, 100000, integer=True)
    image_size = tuple(int(x) for x in image_size)
    bounds = np.asarray(field_bounds, float)
    if bounds.shape != (4,) or not np.isfinite(bounds).all() or bounds[0] >= bounds[1] or bounds[2] >= bounds[3]:
        raise ValueError("field_bounds must be finite (xmin, xmax, ymin, ymax)")
    bounds = tuple(float(x) for x in bounds)
    fit, held = tuple(fit_landmarks), tuple(holdout_landmarks)
    if len(fit) < 4:
        raise ValueError("need at least four fitting landmarks")
    _check_landmarks(fit, image_size, bounds, "fit")
    _check_landmarks(held, image_size, bounds, "holdout")
    for key in ("name", "pixel", "field"):
        if {getattr(p, key) for p in fit} & {getattr(p, key) for p in held}:
            raise ValueError(f"fit/holdout overlap in {key}; holdouts must be independent")
    # Guard near-identical renamed copies as well as exact equality.
    for key, tolerance in (("pixel", 1e-6), ("field", 1e-6)):
        if held:
            distances = np.linalg.norm(np.asarray([getattr(p, key) for p in fit])[:, None, :]
                                       - np.asarray([getattr(p, key) for p in held])[None, :, :], axis=2)
            if np.any(distances <= tolerance):
                raise ValueError(f"fit/holdout overlap in {key}; holdouts must be independent")
    pixel, field = np.asarray([p.pixel for p in fit]), np.asarray([p.field for p in fit])
    h = _fit_dlt(pixel, field)
    ph, fh = _hull(pixel), _hull(field)
    geometry = GeometryReport(ph, _area(ph), _area(ph) / (image_size[0] * image_size[1]),
                              tuple(float(x) for x in np.ptp(pixel, axis=0)), _axis_ratio(pixel),
                              fh, _area(fh), tuple(float(x) for x in np.ptp(field, axis=0)), _axis_ratio(field))
    diagnoses = [_diagnose(h, p.pixel, geometry, image_size, bounds, thresholds, thresholds.pixel_sigma_px)
                 for p in fit + held]
    fit_diag, held_diag = diagnoses[:len(fit)], diagnoses[len(fit):]
    residual = _errors(fit, [d[0] for d in fit_diag])
    holdout_error = _errors(held, [d[0] for d in held_diag])
    sigmas = [d[3] for d in diagnoses if d[3] is not None]
    max_sigma = max(sigmas) if sigmas else None
    independent = holdout_independent and all(p.provenance in _INDEPENDENT_SOURCES for p in held)
    reasons = []
    if len(held) < thresholds.min_holdout:
        reasons.append("insufficient_holdout")
    if not independent:
        reasons.append("holdout_not_independent")
    if review is None:
        reasons.append("review_required")
    else:
        if review.camera_id != camera_id:
            reasons.append("review_camera_mismatch")
        if not review.start_frame <= calibration_frame <= review.end_frame:
            reasons.append("calibration_frame_not_reviewed")
        if review.end_frame - review.start_frame + 1 > thresholds.max_reviewed_interval_frames:
            reasons.append("review_interval_too_long")
    if geometry.image_hull_fraction < thresholds.min_image_hull_fraction:
        reasons.append("insufficient_image_spread")
    if geometry.field_hull_area_yd2 < thresholds.min_field_hull_area_yd2:
        reasons.append("insufficient_field_spread")
    if min(geometry.pixel_axis_ratio, geometry.field_axis_ratio) < thresholds.min_axis_ratio:
        reasons.append("insufficient_axis_spread")
    if any(d[0] is None or "out_of_field" in d[5] for d in fit_diag):
        reasons.append("invalid_fit_projection")
    if any(d[0] is None or "out_of_field" in d[5] for d in held_diag):
        reasons.append("invalid_holdout_projection")
    if any("extrapolation" in d[5] for d in held_diag):
        reasons.append("holdout_extrapolation")
    if max_sigma is not None and max_sigma > thresholds.max_local_sigma_yd:
        reasons.append("landmark_uncertainty_exceeded")
    if holdout_error.rmse is not None and holdout_error.rmse > thresholds.max_holdout_rmse_yd:
        reasons.append("holdout_rmse_exceeded")
    if holdout_error.max is not None and holdout_error.max > thresholds.max_holdout_error_yd:
        reasons.append("holdout_max_error_exceeded")
    return CalibrationQuality(_matrix_tuple(h), camera_id, int(calibration_frame), image_size, bounds, fit, held,
                              independent, review, thresholds, residual, holdout_error, geometry,
                              tuple(d[5] for d in held_diag), max_sigma, QualityGate(not reasons, tuple(reasons)))


def project_footpoint(quality: CalibrationQuality, pixel, *, camera_id: str, frame: int,
                      pixel_sigma_px: float | None = None) -> FootpointProjection:
    """Project only within passed quality, camera, interval, image and fit hull.

    Isotropic input covariance sigma_px**2 I propagates as J C J.T. The largest
    principal standard deviation is reported, not a confidence bound on the true
    player location. On any invalidity, field_xy_yd is None; diagnostics remain.
    """
    _text("camera_id", camera_id)
    _bounded("frame", frame, 0, 10**9, integer=True)
    sigma = quality.thresholds.pixel_sigma_px if pixel_sigma_px is None else pixel_sigma_px
    _bounded("pixel_sigma_px", sigma, 0.01, 20)
    p = _point(pixel, "pixel", finite=False)
    xy, j, cov, major, distance, spatial_flags = _diagnose(
        np.asarray(quality.homography), p, quality.geometry, quality.image_size,
        quality.field_bounds, quality.thresholds, sigma)
    flags = list(spatial_flags)
    if not quality.gate.passed:
        flags.append("quality_gate_failed")
    if camera_id != quality.camera_id:
        flags.append("camera_mismatch")
    if (quality.review is None or not quality.review.start_frame <= frame <= quality.review.end_frame):
        flags.append("outside_reviewed_interval")
    return FootpointProjection(not flags, xy if not flags else None, j, cov, major, distance, tuple(flags))


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _digest(value):
    return hashlib.sha256(_json(value).encode("utf-8")).hexdigest()


def _paired_arrays(pixel, field, prefix):
    p, f = np.asarray(pixel, float), np.asarray(field, float)
    if p.size == 0 and f.size == 0:
        return ()
    if p.ndim != 2 or p.shape[1] != 2 or f.shape != p.shape:
        raise ValueError(f"{prefix} pixel/field must have matching (N,2) shapes")
    return tuple(Landmark(f"{prefix}-{i}", a, b) for i, (a, b) in enumerate(zip(p, f)))


def _calibration_id(pixel, field, camera_id, calibration_frame, image_size):
    """Order independent identity of the exact saved calibration observations."""
    _text("camera_id", camera_id)
    _bounded("calibration_frame", calibration_frame, 0, 10**9, integer=True)
    if len(image_size) != 2:
        raise ValueError("image_size must be (width, height)")
    for v in image_size:
        _bounded("image dimension", v, 1, 100000, integer=True)
    pairs = _paired_arrays(pixel, field, "binding")
    return _digest({"camera_id": camera_id, "calibration_frame": int(calibration_frame),
                    "image_size": [int(x) for x in image_size],
                    "landmarks": sorted((p.pixel, p.field) for p in pairs)})


def _quality_record(quality):
    record = quality.to_dict()
    record["schema_version"] = 1
    record["calibration_id"] = _calibration_id(
        [p.pixel for p in quality.fit_landmarks], [p.field for p in quality.fit_landmarks],
        quality.camera_id, quality.calibration_frame, quality.image_size)
    record["record_id"] = _digest(record)
    # A true JSON roundtrip normalizes tuples and NumPy-compatible scalar inputs.
    return json.loads(_json(record))


def fit_quality(pixel, field, holdout_pixel=(), holdout_field=(), *, camera_id,
                calibration_frame, image_size, reviewed_interval=None,
                holdout_independent=False, thresholds=None) -> dict:
    """Array-based API returning a bound, JSON-safe quality record (schema 1).

    Arrays denote manually identified landmarks. Do NOT pass model projections
    or propagated landmarks as independent measurements. Use the typed API to
    retain those provenance labels; they cannot qualify as independent holdouts.
    reviewed_interval and thresholds accept their dataclasses or plain dicts.
    """
    if isinstance(reviewed_interval, dict):
        reviewed_interval = ReviewedInterval(**reviewed_interval)
    if isinstance(thresholds, dict):
        thresholds = QualityThresholds(**thresholds)
    q = fit_calibration_quality(_paired_arrays(pixel, field, "fit"),
                                _paired_arrays(holdout_pixel, holdout_field, "holdout"),
                                camera_id=camera_id, calibration_frame=calibration_frame,
                                image_size=image_size, review=reviewed_interval,
                                holdout_independent=holdout_independent, thresholds=thresholds)
    return _quality_record(q)


def _restore_record(record):
    if not isinstance(record, dict) or type(record.get("schema_version")) is not int or record["schema_version"] != 1:
        raise ValueError("unsupported quality record schema")
    unsigned = {k: v for k, v in record.items() if k != "record_id"}
    if record.get("record_id") != _digest(unsigned):
        raise ValueError("quality record digest mismatch")
    # Refit and recompute the diagnostics/gate, rather than trusting stored flags.
    q = fit_calibration_quality(
        [Landmark(**p) for p in record["fit_landmarks"]],
        [Landmark(**p) for p in record["holdout_landmarks"]],
        image_size=record["image_size"], camera_id=record["camera_id"],
        calibration_frame=record["calibration_frame"],
        review=ReviewedInterval(**record["review"]) if record["review"] is not None else None,
        holdout_independent=record["holdout_independent"], thresholds=QualityThresholds(**record["thresholds"]),
        field_bounds=record["field_bounds"])
    recomputed = _quality_record(q)
    # Numeric diagnostics may differ in their last bits across BLAS versions.
    # Accept tiny numeric roundoff, while always using the recomputed gate.
    def same(a, b):
        if isinstance(a, dict) and isinstance(b, dict):
            return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a if k != "record_id")
        if isinstance(a, list) and isinstance(b, list):
            return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
        if isinstance(a, bool) or isinstance(b, bool):
            return type(a) is type(b) and a == b
        if isinstance(a, Real) and isinstance(b, Real):
            return bool(np.isfinite(a) and np.isfinite(b) and np.isclose(a, b, rtol=1e-9, atol=1e-10))
        return a == b
    if not same(record, recomputed):
        raise ValueError("stored quality evidence does not match recomputed diagnostics")
    return q


def _validate_record(quality, *, pixel, field, camera_id, calibration_frame, image_size, H=None):
    try:
        expected = _calibration_id(pixel, field, camera_id, calibration_frame, image_size)
        q = _restore_record(quality)
    except (ValueError, TypeError, KeyError, OverflowError, np.linalg.LinAlgError):
        return {"passed": False, "reasons": ["quality_record_invalid"], "calibration_id": None}, None
    reasons = []
    if quality["calibration_id"] != expected:
        reasons.append("calibration_identity_mismatch")
    if H is not None:
        try:
            given, fitted = _homography(H), _homography(q.homography)
            # Resolve the arbitrary homogeneous sign with the largest entry.
            given *= np.sign(given.flat[np.abs(given).argmax()])
            fitted *= np.sign(fitted.flat[np.abs(fitted).argmax()])
            if not np.allclose(given, fitted, rtol=1e-8, atol=1e-10):
                reasons.append("homography_mismatch")
        except (ValueError, TypeError, np.linalg.LinAlgError):
            reasons.append("homography_mismatch")
    reasons.extend(q.gate.reasons)
    return {"passed": not reasons, "reasons": reasons, "calibration_id": expected}, q


def validate_quality_record(quality, *, pixel, field, camera_id, calibration_frame,
                            image_size, H=None) -> dict:
    """Recompute evidence and compare to the current saved calibration.

    The identity hash binds observations, camera, calibration frame and image
    size. The record digest detects edits; it is NOT a signature or proof that
    a reviewer or independent measurements are truthful. Keep trusted review
    permissions/provenance in the integrating application's storage.
    """
    validation, _ = _validate_record(quality, pixel=pixel, field=field, camera_id=camera_id,
                                     calibration_frame=calibration_frame, image_size=image_size, H=H)
    return validation


def project_checked(H, points, quality, frame, *, camera_id, calibration_frame,
                    image_size, pixel, field, pixel_sigma_px=None) -> dict:
    """Check one saved calibration and project a batch from one camera/frame.

    Pass current saved pixel/field landmarks, never copies extracted from an
    unrelated quality record. Return {validation, points}; each point has
    usable, field_xy_yd (null on failure), uncertainty and flags. H must match
    the bound fit up to projective scale. Recomputed H is used for projection.
    """
    points = np.asarray(points, float)
    if points.size == 0:
        points = np.empty((0, 2))
    if points.ndim != 2 or points.shape[1] != 2:
        raise ValueError("points must have shape (N,2)")
    _bounded("frame", frame, 0, 10**9, integer=True)
    if pixel_sigma_px is not None:
        _bounded("pixel_sigma_px", pixel_sigma_px, 0.01, 20)
    validation, q = _validate_record(quality, pixel=pixel, field=field, camera_id=camera_id,
                                     calibration_frame=calibration_frame, image_size=image_size, H=H)
    if H is None:
        validation["passed"] = False
        validation["reasons"].append("homography_mismatch")
    if not validation["passed"]:
        failed = FootpointProjection(False, None, None, None, None, None,
                                     tuple(validation["reasons"]) + ("quality_gate_failed",))
        projections = [failed.to_dict() for _ in points]
    else:
        projections = [project_footpoint(q, p, camera_id=camera_id, frame=frame,
                                         pixel_sigma_px=pixel_sigma_px).to_dict() for p in points]
    return {"validation": validation, "points": projections}


@dataclass(frozen=True)
class LineDetectorConfig(_Serializable):
    hough_votes: int = 20
    min_length_fraction: float = 0.1
    max_gap_px: int = 10
    green_context_radius_px: int = 12
    max_proposals: int = 128

    def __post_init__(self):
        _bounded("hough_votes", self.hough_votes, 1, 10000, integer=True)
        _bounded("min_length_fraction", self.min_length_fraction, 0.001, 1)
        _bounded("max_gap_px", self.max_gap_px, 0, 100, integer=True)
        _bounded("green_context_radius_px", self.green_context_radius_px, 1, 100, integer=True)
        _bounded("max_proposals", self.max_proposals, 1, 1000, integer=True)


@dataclass(frozen=True)
class ImageLineProposal(_Serializable):
    start_px: Point
    end_px: Point
    length_px: float


@dataclass(frozen=True)
class LineProposals(_Serializable):
    proposals: tuple[ImageLineProposal, ...]
    manual_landmarks_required: bool
    manual_fallback_required: bool
    reason: str


def propose_white_lines(image_bgr: np.ndarray, *, config: LineDetectorConfig | None = None) -> LineProposals:
    """Candidate white paint segments near green turf, in image pixels ONLY.

    HSV green context + low-saturation bright pixels + Canny/HoughLinesP. This
    does not identify yard lines, hash rows, sidelines, or known yard positions.
    Logos, uniforms and overlays can produce false positives. Manual known-yard
    landmark assignment (or full manual fallback) is always required.
    """
    if (not isinstance(image_bgr, np.ndarray) or image_bgr.dtype != np.uint8
            or image_bgr.ndim != 3 or image_bgr.shape[2] != 3 or min(image_bgr.shape[:2]) < 2):
        raise ValueError("image_bgr must be a nonempty uint8 HxWx3 BGR image")
    config = config if config is not None else LineDetectorConfig()
    if not isinstance(config, LineDetectorConfig):
        raise ValueError("config must be LineDetectorConfig")
    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    green = cv2.inRange(hsv, np.array([25, 45, 30], np.uint8), np.array([95, 255, 255], np.uint8))
    if not green.any():
        return LineProposals((), True, True, "No green turf context; click known landmarks manually.")
    radius = config.green_context_radius_px
    context = cv2.dilate(green, np.ones((2 * radius + 1, 2 * radius + 1), np.uint8))
    white = cv2.inRange(hsv, np.array([0, 0, 175], np.uint8), np.array([179, 70, 255], np.uint8))
    edges = cv2.Canny(cv2.bitwise_and(white, context), 50, 150)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 180, config.hough_votes,
                            minLineLength=max(2, min(image_bgr.shape[:2]) * config.min_length_fraction),
                            maxLineGap=config.max_gap_px)
    proposals = []
    if lines is not None:
        for x1, y1, x2, y2 in lines.reshape(-1, 4):
            start, end = sorted(((float(x1), float(y1)), (float(x2), float(y2))))
            proposals.append(ImageLineProposal(start, end, float(np.linalg.norm(np.subtract(end, start)))))
    proposals.sort(key=lambda p: (-p.length_px, p.start_px, p.end_px))
    proposals = tuple(proposals[:config.max_proposals])
    reason = ("Image proposals only; manually assign known-yard landmarks and independent holdouts."
              if proposals else "No usable white-line proposals; click known landmarks manually.")
    return LineProposals(proposals, True, not bool(proposals), reason)
