"""Region-of-interest filter applied to detections BEFORE tracking.

Why: spectators, bench players and sideline staff are real 'person' detections, but they are not the players we want.
Feeding them to the tracker wastes association capacity and creates junk tracks. The ROI is a polygon (the playing
area) plus optional exclusion polygons (e.g. a bench area), all in NORMALISED image coordinates (0..1) so the same
file works at any resolution. A detection is kept if its FOOT point (bottom-centre of the box, which touches the
ground) lies inside the include polygon and outside every exclusion polygon.
Limitation: the polygon is static, so on a moving-camera clip it is only approximately right.
"""
import json
from pathlib import Path

import cv2
import numpy as np


def _poly(pts_norm, w, h):
    return (np.asarray(pts_norm, float) * [w, h]).astype(np.float32).reshape(-1, 1, 2)


def point_in_polygon(poly_px: np.ndarray, x: float, y: float, margin_px: float = 0.0) -> bool:
    """True if (x, y) is inside the polygon, or within `margin_px` outside it."""
    return cv2.pointPolygonTest(poly_px, (float(x), float(y)), True) >= -margin_px


def roi_mask(dets, roi: dict | None, width: int, height: int, margin_px: float = 0.0) -> np.ndarray:
    """Boolean keep-mask over a detections DataFrame with x1,y1,x2,y2. roi=None keeps everything."""
    n = len(dets)
    if not roi or n == 0:
        return np.ones(n, bool)
    inc = _poly(roi["include"], width, height) if roi.get("include") else None
    exc = [_poly(p, width, height) for p in roi.get("exclude", [])]
    fx = ((dets.x1 + dets.x2) / 2).to_numpy()
    fy = dets.y2.to_numpy()
    keep = np.ones(n, bool)
    for i in range(n):
        if inc is not None and not point_in_polygon(inc, fx[i], fy[i], margin_px):
            keep[i] = False
        elif any(point_in_polygon(e, fx[i], fy[i], 0.0) for e in exc):
            keep[i] = False
    return keep


def validate_roi(roi: dict) -> dict:
    for key in ("include", *[]):
        pts = roi.get(key)
        if pts is not None and (len(pts) < 3 or any(not (0 <= x <= 1 and 0 <= y <= 1) for x, y in pts)):
            raise ValueError("ROI polygons need >= 3 vertices with coordinates in [0, 1]")
    for p in roi.get("exclude", []):
        if len(p) < 3 or any(not (0 <= x <= 1 and 0 <= y <= 1) for x, y in p):
            raise ValueError("exclusion polygons need >= 3 vertices in [0, 1]")
    return roi


def load_roi(path) -> dict | None:
    p = Path(path)
    return validate_roi(json.loads(p.read_text())) if p.exists() else None


def save_roi(path, roi: dict):
    validate_roi(roi)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(roi, indent=2))


def draw_roi(frame: np.ndarray, roi: dict | None) -> np.ndarray:
    out = frame.copy()
    if not roi:
        return out
    h, w = out.shape[:2]
    if roi.get("include"):
        cv2.polylines(out, [_poly(roi["include"], w, h).astype(np.int32)], True, (0, 255, 0), 3)
    for e in roi.get("exclude", []):
        cv2.polylines(out, [_poly(e, w, h).astype(np.int32)], True, (0, 0, 255), 3)
    return out
