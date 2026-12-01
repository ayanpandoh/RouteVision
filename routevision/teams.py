"""Team assignment by jersey-colour clustering, with manual overrides.

Concept: each player is summarised by a colour feature taken from the torso crop.
 1. Crop the upper-body region of the box (rows 15-55% of height, central 60% of width):
    avoids helmet/skin (top), pants/legs (bottom) and the background at the box edges.
 2. Mask out grass (green hue, decent saturation) so turf does not dominate the mean.
 3. Convert to CIE Lab and take the per-channel median. Lab is roughly perceptually
    uniform, so Euclidean distance there approximates "how different do these colours
    look", which is what KMeans (minimising within-cluster squared Euclidean distance)
    needs. RGB/HSV distances are much less meaningful.
 4. Aggregate over several frames per track (median) to be robust to blur/occlusion,
    then run KMeans (k=2) over tracks.
Limitations: similar jersey colours, referees (a third cluster, labelled by hand via
overrides), lighting/shadow, low resolution. Hence manual correction is first-class.
"""
from collections import defaultdict

import cv2
import numpy as np
from sklearn.cluster import KMeans


def grass_mask(hsv: np.ndarray) -> np.ndarray:
    """True where pixel looks like turf: OpenCV hue 30-90 (green), saturation > 40."""
    h, s = hsv[..., 0], hsv[..., 1]
    return (h >= 30) & (h <= 90) & (s > 40)


def jersey_feature(frame: np.ndarray, box, min_pixels: int = 30):
    """Median Lab colour of non-grass torso pixels, or None if too few pixels."""
    x1, y1, x2, y2 = [int(round(v)) for v in box]
    h, w = y2 - y1, x2 - x1
    if h < 8 or w < 4:
        return None
    ty1, ty2 = y1 + int(0.15 * h), y1 + int(0.55 * h)
    tx1, tx2 = x1 + int(0.2 * w), x2 - int(0.2 * w)
    H, W = frame.shape[:2]
    crop = frame[max(ty1, 0):min(ty2, H), max(tx1, 0):min(tx2, W)]
    if crop.size == 0:
        return None
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    keep = ~grass_mask(hsv)
    if keep.sum() < min_pixels:
        return None
    lab = cv2.cvtColor(crop, cv2.COLOR_BGR2LAB).astype(np.float32)
    return np.median(lab[keep], axis=0)


def track_features(video: str, tracks, samples_per_track: int = 7, min_frames: int = 10) -> dict:
    """Median colour feature per track, sampling frames evenly along each track."""
    wanted = defaultdict(list)  # frame -> [(tid, box)]
    for tid, g in tracks.groupby("track_id"):
        if len(g) < min_frames:
            continue
        idx = np.linspace(0, len(g) - 1, min(samples_per_track, len(g))).astype(int)
        for _, r in g.iloc[idx].iterrows():
            wanted[int(r["frame"])].append((int(tid), (r.x1, r.y1, r.x2, r.y2)))
    feats = defaultdict(list)
    # ONE sequential pass: random seeking in compressed video decodes from the previous keyframe every time (very slow),
    # whereas grab() through the file once and retrieve() only the frames we need is far cheaper.
    cap = cv2.VideoCapture(video)
    last = max(wanted) if wanted else -1
    for f in range(last + 1):
        if not cap.grab():
            break
        if f not in wanted:
            continue
        ok, frame = cap.retrieve()
        if not ok:
            continue
        for tid, box in wanted[f]:
            v = jersey_feature(frame, box)
            if v is not None:
                feats[tid].append(v)
    cap.release()
    return {t: np.median(np.stack(v), axis=0) for t, v in feats.items() if v}


def cluster_teams(features: dict, k: int = 2, seed: int = 0):
    """KMeans over per-track colour features -> ({track_id: cluster}, centres)."""
    ids = sorted(features)
    if len(ids) < k:
        raise ValueError(f"need >= {k} tracks with features, got {len(ids)}")
    X = np.stack([features[i] for i in ids])
    km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(X)
    return {i: int(l) for i, l in zip(ids, km.labels_)}, km.cluster_centers_


def apply_overrides(assign: dict, overrides: dict) -> dict:
    """Manual corrections win. Override values: team index, or -1 = ignore (ref/coach)."""
    out = dict(assign)
    out.update({int(k): int(v) for k, v in overrides.items()})
    return out


def save_overrides(path, overrides: dict):
    from .io import save_json
    save_json({str(int(k)): int(v) for k, v in overrides.items()}, path)


def load_overrides(path) -> dict:
    from .io import load_json
    return {int(k): int(v) for k, v in load_json(path, {}).items()}


def lab_to_rgb(lab) -> tuple[int, int, int]:
    """OpenCV 8-bit Lab (as produced by jersey_feature) -> (R, G, B) for display swatches."""
    px = np.clip(np.asarray(lab, dtype=np.float32), 0, 255).astype(np.uint8).reshape(1, 1, 3)
    b, g, r = cv2.cvtColor(px, cv2.COLOR_LAB2BGR)[0, 0]
    return int(r), int(g), int(b)


def team_mean_colors(features: dict, assign: dict) -> dict:
    """Mean jersey colour per team (RGB), from the tracks that have a colour estimate."""
    out = {}
    for t in sorted({v for v in assign.values() if v >= 0}):
        labs = [features[i] for i, v in assign.items() if v == t and i in features]
        if labs:
            out[t] = lab_to_rgb(np.mean(np.stack(labs), axis=0))
    return out
