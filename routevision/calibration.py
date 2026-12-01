"""Pixel -> field (yard) coordinates via a planar homography.

Concept: the field is a plane. Two images of a plane (camera image and top-down
map) are related by a homography H, a 3x3 matrix (8 DOF, defined up to scale):
    [x', y', w']^T = H [x, y, 1]^T ,   (X, Y) = (x'/w', y'/w')
Each point pair gives 2 equations, so >= 4 pairs (no 3 collinear) determine H.
Direct Linear Transform (DLT): rewrite x' ~ Hx as A h = 0 where h = vec(H); the
solution is the right singular vector of A for the smallest singular value (SVD).
Hartley normalisation (translate to zero mean, scale mean distance to sqrt2) first,
otherwise A is badly conditioned. With >4 points the solution is least-squares in
algebraic error; cv2.findHomography(+RANSAC) adds robustness to bad clicks.
We apply H to the player's FEET (bottom of box) because only ground points lie on
the plane; the box centre is above the ground and would be projected wrongly.

Field frame (NFL tracking convention): X along the field 0-120 yd (10 yd end zones, so
goal lines at 10 and 110), Y across 0-53.33 yd. Hash marks at Y=23.58 and 29.75.
Limitations: assumes a fixed camera (one H per clip), pixel-click error is amplified
far from the camera where one pixel spans many yards, lens distortion is ignored.
"""
import cv2
import numpy as np

FIELD_W = 53.33
HASH_NEAR, HASH_FAR = 23.58, 29.75
LATERAL = {"near_sideline": 0.0, "near_hash": HASH_NEAR, "far_hash": HASH_FAR,
           "far_sideline": FIELD_W}


def field_point(yard_x: float, lateral: str) -> tuple[float, float]:
    """Field coords of (yard-line x) x (named lateral line). yard_x in 10..110."""
    return float(yard_x), LATERAL[lateral]


def _normalise(pts: np.ndarray):
    c = pts.mean(0)
    s = np.sqrt(2) / np.mean(np.linalg.norm(pts - c, axis=1))
    T = np.array([[s, 0, -s * c[0]], [0, s, -s * c[1]], [0, 0, 1]])
    return (pts - c) * s, T


def dlt_homography(src, dst) -> np.ndarray:
    """Normalised DLT. src, dst: (N,2) arrays, N>=4. Returns H with H[2,2]=1."""
    src, dst = np.asarray(src, float), np.asarray(dst, float)
    if len(src) < 4 or len(src) != len(dst):
        raise ValueError("need >= 4 matching point pairs")
    if np.linalg.matrix_rank(np.c_[src - src.mean(0)], tol=1e-6 * max(1, np.abs(src).max())) < 2 \
            or np.linalg.matrix_rank(dst - dst.mean(0), tol=1e-9) < 2:
        raise ValueError("points are collinear / degenerate")
    s, Ts = _normalise(src)
    d, Td = _normalise(dst)
    A = []
    for (x, y), (u, v) in zip(s, d):
        A.append([-x, -y, -1, 0, 0, 0, u * x, u * y, u])
        A.append([0, 0, 0, -x, -y, -1, v * x, v * y, v])
    _, _, Vt = np.linalg.svd(np.asarray(A))
    Hn = Vt[-1].reshape(3, 3)
    H = np.linalg.inv(Td) @ Hn @ Ts
    return H / H[2, 2]


def estimate_homography(pixel_pts, field_pts, robust: bool = True) -> np.ndarray:
    """Use cv2 RANSAC when >4 points (robust to a bad click), DLT for exactly 4."""
    p, f = np.asarray(pixel_pts, np.float64), np.asarray(field_pts, np.float64)
    if len(p) > 4 and robust:
        H, _ = cv2.findHomography(p, f, cv2.RANSAC, 1.5)  # threshold in yards
        if H is not None:
            return H / H[2, 2]
    return dlt_homography(p, f)


def apply_homography(H: np.ndarray, pts) -> np.ndarray:
    pts = np.asarray(pts, float).reshape(-1, 2)
    ph = np.c_[pts, np.ones(len(pts))] @ H.T
    return ph[:, :2] / ph[:, 2:3]


def reprojection_error(H, pixel_pts, field_pts) -> dict:
    """Error in YARDS between mapped clicked pixels and their true field coordinates."""
    e = np.linalg.norm(apply_homography(H, pixel_pts) - np.asarray(field_pts, float), axis=1)
    return {"mean": float(e.mean()), "max": float(e.max()), "per_point": e.tolist()}


def add_field_coords(tracks, H):
    out = tracks.copy()
    xy = apply_homography(H, out[["foot_x", "foot_y"]].to_numpy())
    out["fx"], out["fy"] = xy[:, 0], xy[:, 1]
    return out


# ---------------------------------------------------------------------------
# Fixed-camera and keyframe (moving-camera) calibration
# ---------------------------------------------------------------------------
class Calibration:
    """Per-frame homography provider.

    mode="fixed":     one H for the whole clip (valid ONLY if the camera does not move).
    mode="keyframes": the user calibrates several frames; H for other frames is a linear blend of
                      the two neighbouring keyframe matrices (each scaled so H[2,2]=1), clamped to
                      the nearest keyframe outside the calibrated range.
    CAVEAT (important): blending matrix entries is a pragmatic approximation, not exact geometry.
    It is reasonable when the camera pans/zooms smoothly and keyframes are close together; error
    between keyframes is NOT measured here (we only know reprojection error AT keyframes). A rigorous
    version would track the camera frame-to-frame (feature homographies) and chain them.
    """

    def __init__(self, Hs: dict, mode: str):
        if not Hs:
            raise ValueError("no homographies")
        self.mode, self.Hs = mode, {int(k): v for k, v in sorted(Hs.items())}
        self.frames = np.array(list(self.Hs))

    def H_at(self, frame: int) -> np.ndarray:
        if self.mode == "fixed" or len(self.frames) == 1:
            return next(iter(self.Hs.values()))
        if frame <= self.frames[0]:
            return self.Hs[int(self.frames[0])]
        if frame >= self.frames[-1]:
            return self.Hs[int(self.frames[-1])]
        hi = int(np.searchsorted(self.frames, frame))
        f0, f1 = int(self.frames[hi - 1]), int(self.frames[hi])
        w = (frame - f0) / (f1 - f0)
        H = (1 - w) * self.Hs[f0] + w * self.Hs[f1]
        return H / H[2, 2]

    def add_field_coords(self, tracks):
        out = tracks.copy()
        fx, fy = np.zeros(len(out)), np.zeros(len(out))
        pos = np.arange(len(out))
        for f, idx in out.groupby("frame").indices.items():
            xy = apply_homography(self.H_at(int(f)), out.iloc[idx][["foot_x", "foot_y"]].to_numpy())
            fx[idx], fy[idx] = xy[:, 0], xy[:, 1]
        out["fx"], out["fy"] = fx, fy
        return out


def fit_calibration(points: list, mode: str = "fixed", min_points: int = 4):
    """points: [{'frame': int, 'pixel': [x, y], 'field': [X, Y]}, ...].
    Returns (Calibration, {frame: reprojection_error_dict}). Raises ValueError if under-determined."""
    if mode == "fixed":
        groups = {0: points}
    else:
        groups = {}
        for p in points:
            groups.setdefault(int(p["frame"]), []).append(p)
    Hs, errs = {}, {}
    for f, ps in groups.items():
        if len(ps) < min_points:
            raise ValueError(f"frame {f}: need >= {min_points} landmarks, have {len(ps)}")
        px = [p["pixel"] for p in ps]
        fl = [p["field"] for p in ps]
        Hs[f] = estimate_homography(px, fl)
        errs[f] = reprojection_error(Hs[f], px, fl)
    return Calibration(Hs, mode), errs
