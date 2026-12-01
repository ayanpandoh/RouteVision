"""Receiver route and separation metrics, in field yards.

Concepts:
 * Smoothing: per-frame foot positions are noisy (box jitter ~ a few px -> fraction of
   a yard). A Savitzky-Golay filter fits a low-order polynomial in a sliding window,
   preserving peaks (route breaks) better than a moving average.
 * Velocity = finite difference of position * fps  (yards/second).
 * Route depth = displacement along the offence's downfield direction (+1 if offence
   attacks toward increasing X, else -1). Lateral = displacement across the field.
 * Separation = Euclidean distance (yards) from the receiver to the NEAREST defender in
   the same frame: min_j || p_r - p_j ||_2. Note: nearest *tracked* defender; missed
   detections mean the true nearest defender may be absent (a limitation).
Speeds above ~12 yd/s (~24 mph, above NFL top speed) indicate tracking/calibration error
and are flagged rather than silently trusted.
"""
import numpy as np
import pandas as pd
from scipy.signal import savgol_filter

MAX_PLAUSIBLE_YPS = 12.0


def receiver_path(field_df: pd.DataFrame, track_id: int, f0: int | None = None, f1: int | None = None,
                  max_gap: int = 5, smooth_window: int = 9) -> pd.DataFrame:
    """Continuous, smoothed (fx, fy) per frame for one track. Gaps <= max_gap are
    linearly interpolated; the `interpolated` column keeps that visible."""
    g = field_df[field_df.track_id == track_id].sort_values("frame")
    if f0 is not None:
        g = g[g.frame >= f0]
    if f1 is not None:
        g = g[g.frame <= f1]
    if len(g) < 2:
        raise ValueError(f"track {track_id} has < 2 observations in range")
    full = pd.DataFrame({"frame": np.arange(g.frame.min(), g.frame.max() + 1)})
    full = full.merge(g[["frame", "fx", "fy"]], on="frame", how="left")
    full["interpolated"] = full.fx.isna()
    missing = full.fx.isna()
    run = missing.ne(missing.shift()).cumsum()
    lengths = missing.groupby(run).transform('sum')
    interpolated = full[["fx", "fy"]].interpolate(limit_area="inside")
    allowed = missing & (lengths <= max_gap)
    full.loc[allowed, ["fx", "fy"]] = interpolated.loc[allowed, ["fx", "fy"]]
    full = full.dropna(subset=["fx", "fy"]).reset_index(drop=True)
    # Smooth each contiguous segment independently, never across a missing interval.
    segment = full.frame.diff().gt(1).cumsum()
    for _, idx in full.groupby(segment).groups.items():
        w = min(smooth_window, len(idx) if len(idx)%2 else len(idx)-1)
        if w >= 5:
            for c in ("fx", "fy"):
                full.loc[idx, c] = savgol_filter(full.loc[idx, c], w, 2)
    return full


def route_metrics(path: pd.DataFrame, fps: float, direction: int = 1) -> dict:
    dx, dy = np.diff(path.fx.to_numpy()), np.diff(path.fy.to_numpy())
    dt_frames = np.diff(path.frame.to_numpy())
    contiguous = dt_frames == 1
    step = np.hypot(dx, dy)[contiguous]
    speed = step * fps
    return {
        "n_frames": int(len(path)),
        "duration_s": float((path.frame.iloc[-1] - path.frame.iloc[0]) / fps),
        "unobserved_gap_frames": int(np.maximum(dt_frames - 1, 0).sum()),
        "route_depth_yd": float(direction * (path.fx.iloc[-1] - path.fx.iloc[0])),
        "lateral_yd": float(path.fy.iloc[-1] - path.fy.iloc[0]),
        "path_length_yd": float(step.sum()),
        "avg_speed_yps": float(speed.mean()) if len(speed) else 0.0,
        "max_speed_yps": float(speed.max()) if len(speed) else 0.0,
        "implausible_speed_frames": int((speed > MAX_PLAUSIBLE_YPS).sum()),
        "interpolated_frames": int(path.interpolated.sum()),
    }


def separation_series(field_df: pd.DataFrame, receiver_id: int, defender_ids, f0=None, f1=None) -> pd.DataFrame:
    """Per frame: distance to nearest defender and that defender's track id."""
    rec = field_df[field_df.track_id == receiver_id]
    dfn = field_df[field_df.track_id.isin(list(defender_ids))]
    if f0 is not None:
        rec, dfn = rec[rec.frame >= f0], dfn[dfn.frame >= f0]
    if f1 is not None:
        rec, dfn = rec[rec.frame <= f1], dfn[dfn.frame <= f1]
    by_frame = {f: g for f, g in dfn.groupby("frame")}
    rows = []
    for _, r in rec.sort_values("frame").iterrows():
        g = by_frame.get(r.frame)
        if g is None or g.empty:
            continue
        d = np.hypot(g.fx.to_numpy() - r.fx, g.fy.to_numpy() - r.fy)
        i = int(d.argmin())
        rows.append((int(r.frame), float(d[i]), int(g.track_id.iloc[i])))
    return pd.DataFrame(rows, columns=["frame", "separation_yd", "nearest_defender"])


def separation_summary(sep: pd.DataFrame) -> dict:
    if sep.empty:
        return {"min_sep_yd": None, "mean_sep_yd": None, "end_sep_yd": None}
    return {"min_sep_yd": float(sep.separation_yd.min()), "mean_sep_yd": float(sep.separation_yd.mean()),
            "end_sep_yd": float(sep.separation_yd.iloc[-1])}
