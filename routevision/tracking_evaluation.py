"""Ground-truth identity evaluation for one MOT sequence (no detector imports).

See docs/TRACKING_METRICS.md for the protocol, formulas and restrictions.
The builtin ID metrics use a sequence-wide assignment of *all* eligible pairs,
not a relabelling of frame-local CLEAR matches. HOTA is delegated to TrackEval.
"""
from __future__ import annotations

import importlib
import math
from collections import Counter
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np
from scipy.optimize import linear_sum_assignment


@dataclass(frozen=True)
class MOTRow:
    frame: int
    identity: int
    x: float
    y: float
    width: float
    height: float
    confidence: float = 1.0
    class_id: int | None = None
    visibility: float | None = None


def _integer(value: float, name: str, minimum: int | None = None) -> int:
    if not math.isfinite(value) or value != int(value) or abs(value) > 2**53 - 1:
        raise ValueError(f"{name} must be an exactly representable integer")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    return int(value)


def _validate_rows(rows: Sequence[MOTRow], ground_truth: bool) -> None:
    seen = set()
    for r in rows:
        _integer(r.frame, "frame", 1)
        _integer(r.identity, "identity")
        if r.identity < 0 and not (ground_truth and r.confidence <= 0):
            raise ValueError("negative identity is allowed only for marked-out GT boxes")
        if not all(math.isfinite(v) for v in (r.x, r.y, r.width, r.height, r.confidence)):
            raise ValueError("box coordinates and confidence must be finite")
        if r.width <= 0 or r.height <= 0:
            raise ValueError("box width and height must be positive")
        if not all(math.isfinite(v) for v in (r.x + r.width, r.y + r.height, r.width * r.height)):
            raise ValueError("box extent and area must be finite")
        if r.class_id is not None:
            _integer(r.class_id, "class")
        if r.visibility is not None and not (math.isfinite(r.visibility) and 0 <= r.visibility <= 1):
            raise ValueError("visibility must be finite and in [0, 1]")
        key = (r.frame, r.identity)
        if r.identity >= 0 and key in seen:
            raise ValueError(f"duplicate frame/identity: {key}")
        seen.add(key)


def load_mot(path: str | Path, *, ground_truth: bool = False, frame_offset: int = 0) -> list[MOTRow]:
    """Read headerless comma/whitespace MOT xywh rows. Offset is explicit, never guessed.

    GT: frame,id,left,top,width,height,mark[,class[,visibility]].
    Tracker: frame,id,left,top,width,height,score[,world_x,world_y,world_z].
    Extra tracker fields are never interpreted as class or visibility.
    """
    frame_offset = _integer(frame_offset, "frame_offset")
    rows = []
    with Path(path).open(encoding="utf-8-sig") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            # Preserve empty comma-delimited fields: collapsing separators would
            # silently turn missing coordinates into shifted, plausible boxes.
            fields = [part.strip() for part in line.strip().split(",")] if "," in line else line.split()
            try:
                if len(fields) < 7:
                    raise ValueError("expected at least 7 MOT columns; headerless xywh required")
                values = [float(v) for v in fields[:9 if ground_truth else 7]]
                frame = _integer(values[0], "frame") + frame_offset
                identity = _integer(values[1], "identity")
                cls = _integer(values[7], "class") if ground_truth and len(values) >= 8 else None
                vis = values[8] if ground_truth and len(values) >= 9 else None
                rows.append(MOTRow(frame, identity, *values[2:7], cls, vis))
                _validate_rows(rows[-1:], ground_truth)
            except ValueError as exc:
                raise ValueError(f"{path}:{line_number}: {exc}") from exc
    _validate_rows(rows, ground_truth)
    return sorted(rows, key=lambda r: (r.frame, r.identity))


def iou_matrix(gt: Sequence[MOTRow], tracker: Sequence[MOTRow]) -> np.ndarray:
    """Continuous-coordinate intersection/union of top-left xywh rectangles."""
    if not gt or not tracker:
        return np.zeros((len(gt), len(tracker)), dtype=float)
    a = np.array([(r.x, r.y, r.width, r.height) for r in gt], dtype=float)
    b = np.array([(r.x, r.y, r.width, r.height) for r in tracker], dtype=float)
    low = np.maximum(a[:, None, :2], b[None, :, :2])
    high = np.minimum(a[:, None, :2] + a[:, None, 2:], b[None, :, :2] + b[None, :, 2:])
    intersection = np.maximum(0, high - low).prod(axis=2)
    union = a[:, 2:].prod(axis=1)[:, None] + b[:, 2:].prod(axis=1)[None, :] - intersection
    return intersection / union


def _ratio(numerator: float, denominator: float) -> float | None:
    return float(numerator / denominator) if denominator else None


def _package_version(name: str) -> str:
    try:
        return version(name)
    except PackageNotFoundError:
        return "unknown"


def _completeness(events: list[tuple[int, int | None]], gt: Sequence[MOTRow]) -> tuple[dict, list[dict]]:
    observations = Counter(r.identity for r in gt)
    histories: dict[int, list[int | None]] = {identity: [] for identity in observations}
    for identity, prediction in events:
        histories[identity].append(prediction)
    per_identity = []
    for identity in sorted(histories):
        history = histories[identity]
        matched = sum(p is not None for p in history)
        segments = 0
        previous = False
        for prediction in history:
            current = prediction is not None
            segments += int(current and not previous)
            previous = current
        per_identity.append({"identity": int(identity), "gt_detections": observations[identity],
                             "matched_detections": matched, "completeness": matched / observations[identity],
                             "fragmentations": max(0, segments - 1)})
    ratios = [r["completeness"] for r in per_identity]
    return {"fragmentations": sum(r["fragmentations"] for r in per_identity),
            "mostly_tracked": sum(r >= .8 for r in ratios),
            "partially_tracked": sum(.2 <= r < .8 for r in ratios),
            "mostly_lost": sum(r < .2 for r in ratios),
            "mean_completeness": _ratio(sum(ratios), len(ratios))}, per_identity


def _builtin(frames: list[tuple[int, list[MOTRow], list[MOTRow], np.ndarray]],
             gt: list[MOTRow], tracker: list[MOTRow], threshold: float) -> tuple[dict, list[dict]]:
    gt_ids = {v: i for i, v in enumerate(sorted({r.identity for r in gt}))}
    pred_ids = {v: i for i, v in enumerate(sorted({r.identity for r in tracker}))}
    eligible_counts = np.zeros((len(gt_ids), len(pred_ids)), dtype=np.int64)
    last_match: dict[int, int] = {}
    events = []
    tp = switches = 0
    for _, gs, ps, similarities in frames:
        valid = similarities >= threshold
        for i, j in zip(*np.nonzero(valid)):
            eligible_counts[gt_ids[gs[i].identity], pred_ids[ps[j].identity]] += 1
        # CLEAR-style continuity: retain the most recent feasible mapping for
        # each GT ID, even across gaps. Sorted IDs make tie handling repeatable.
        matches = {}
        used = set()
        lookup = {r.identity: j for j, r in enumerate(ps)}
        for i, g in enumerate(gs):
            j = lookup.get(last_match.get(g.identity))
            if j is not None and j not in used and valid[i, j]:
                matches[i] = j
                used.add(j)
        remaining_g = [i for i in range(len(gs)) if i not in matches]
        remaining_p = [j for j in range(len(ps)) if j not in used]
        if remaining_g and remaining_p:
            overlap = similarities[np.ix_(remaining_g, remaining_p)]
            eligible = valid[np.ix_(remaining_g, remaining_p)]
            # One invalid edge costs more than every possible valid distance:
            # cardinality first, then minimum sum(1-IoU). Filter dummy edges.
            penalty = min(len(remaining_g), len(remaining_p)) + 1
            costs = np.where(eligible, 1 - overlap, penalty)
            a, b = linear_sum_assignment(costs)
            for i, j in zip(a, b):
                if eligible[i, j]:
                    matches[remaining_g[i]] = remaining_p[j]
        for i, g in enumerate(gs):
            prediction = ps[matches[i]].identity if i in matches else None
            events.append((g.identity, prediction))
            if prediction is not None:
                switches += int(g.identity in last_match and last_match[g.identity] != prediction)
                last_match[g.identity] = prediction
                tp += 1
    # Maximizing the count of eligible co-occurrences is equivalent to minimizing
    # IDFP+IDFN, since total GT and prediction observations are fixed. Zero-weight
    # pairs simply stand for unmatched identities in a rectangular assignment.
    idtp = 0
    if eligible_counts.size:
        i, j = linear_sum_assignment(-eligible_counts)
        idtp = int(eligible_counts[i, j].sum())
    ng, npred = len(gt), len(tracker)
    metrics = {"idtp": idtp, "idfp": npred - idtp, "idfn": ng - idtp,
               "idf1": _ratio(2 * idtp, ng + npred), "id_precision": _ratio(idtp, npred),
               "id_recall": _ratio(idtp, ng), "true_positives": tp,
               "false_positives": npred - tp, "false_negatives": ng - tp,
               "identity_switches": switches,
               "mota": 1 - (ng - tp + npred - tp + switches) / ng if ng else None,
               "precision": _ratio(tp, npred), "recall": _ratio(tp, ng)}
    completeness, identities = _completeness(events, gt)
    metrics.update(completeness)
    return metrics, identities


def _motmetrics(frames, gt, tracker, threshold):
    mm = importlib.import_module("motmetrics")
    accumulator = mm.MOTAccumulator(auto_id=False)
    # Use this module's already validated geometry, avoiding old NumPy aliases
    # in some motmetrics distance helpers. Never monkeypatch NumPy/the library.
    for frame, gs, ps, similarities in frames:
        distances = np.where(similarities >= threshold, 1 - similarities, np.nan)
        accumulator.update([r.identity for r in gs], [r.identity for r in ps], distances, frameid=frame)
    names = {"idf1": "idf1", "idtp": "idtp", "idfp": "idfp", "idfn": "idfn",
             "id_precision": "idp", "id_recall": "idr", "mota": "mota",
             "true_positives": "num_detections", "false_positives": "num_false_positives",
             "false_negatives": "num_misses", "identity_switches": "num_switches",
             "precision": "precision", "recall": "recall"}
    summary = mm.metrics.create().compute(accumulator, metrics=list(names.values()), name="sequence").iloc[0]
    integer_keys = {"idtp", "idfp", "idfn", "true_positives", "false_positives", "false_negatives", "identity_switches"}
    metrics = {}
    for key, name in names.items():
        v = float(summary[name])
        metrics[key] = (int(v) if key in integer_keys else v) if math.isfinite(v) else None
    # Keep undefined denominators consistent across backends.
    for key, denominator in [("mota", len(gt)), ("recall", len(gt)), ("id_recall", len(gt)),
                             ("precision", len(tracker)), ("id_precision", len(tracker)),
                             ("idf1", len(gt) + len(tracker))]:
        if not denominator:
            metrics[key] = None
    events = accumulator.events
    events = events[events["Type"].isin(["MATCH", "SWITCH", "MISS"])]
    history = [(int(event.OId), None if event.Type == "MISS" else int(event.HId))
               for event in events.itertuples()]
    completeness, identities = _completeness(history, gt)
    metrics.update(completeness)
    return metrics, identities


def _hota(frames, gt, tracker, mode):
    if mode == "off":
        return {"status": "disabled", "backend": None, "value": None, "reason": "HOTA disabled by caller"}
    try:
        hota_class = importlib.import_module("trackeval.metrics").HOTA
        metric = hota_class()
        if not gt:
            return {"status": "undefined", "backend": "trackeval", "value": None, "reason": "no evaluated GT observations"}
        gids = {v: i for i, v in enumerate(sorted({r.identity for r in gt}))}
        pids = {v: i for i, v in enumerate(sorted({r.identity for r in tracker}))}
        data = {"num_timesteps": len(frames), "num_gt_ids": len(gids), "num_tracker_ids": len(pids),
                "num_gt_dets": len(gt), "num_tracker_dets": len(tracker),
                "gt_ids": [np.array([gids[r.identity] for r in gs], dtype=int) for _, gs, _, _ in frames],
                "tracker_ids": [np.array([pids[r.identity] for r in ps], dtype=int) for _, _, ps, _ in frames],
                "similarity_scores": [similarities for _, _, _, similarities in frames]}
        values = np.asarray(metric.eval_sequence(data)["HOTA"], dtype=float)
        if not np.isfinite(values).all():
            raise ValueError("TrackEval returned non-finite HOTA values")
        return {"status": "available", "backend": "trackeval", "version": _package_version("trackeval"),
                "value": float(values.mean()), "thresholds": metric.array_labels.tolist(),
                "values": values.tolist()}
    except Exception as exc:
        if mode == "required":
            raise RuntimeError(f"HOTA requires a working TrackEval installation: {type(exc).__name__}: {exc}") from exc
        return {"status": "unavailable", "backend": None, "value": None,
                "reason": f"TrackEval unavailable: {type(exc).__name__}: {exc}; no approximation computed"}


def evaluate_mot(ground_truth: Iterable[MOTRow], predictions: Iterable[MOTRow], *,
                 iou_threshold: float = .5, backend: str = "auto", classes: set[int] | None = None,
                 min_visibility: float = 0, min_confidence: float | None = None,
                 ignore_policy: str = "suppress", ignore_iou: float = .5,
                 frame_start: int | None = None, frame_end: int | None = None,
                 hota: str = "auto") -> dict:
    """Evaluate one sequence; all rates are fractions, undefined rates are None.

    Auto prefers working motmetrics and explicitly reports any builtin fallback.
    GT mark<=0, excluded classes, and low visibility become ignored boxes.
    Suppression only removes predictions not eligible for *any* evaluated GT box.
    This is a custom box-ignore protocol, not MOTChallenge dataset preprocessing.
    """
    if backend not in {"auto", "motmetrics", "builtin"}:
        raise ValueError("backend must be auto, motmetrics or builtin")
    if hota not in {"auto", "off", "required"}:
        raise ValueError("hota must be auto, off or required")
    if ignore_policy not in {"suppress", "count"}:
        raise ValueError("ignore_policy must be suppress or count")
    for name, value in [("iou_threshold", iou_threshold), ("ignore_iou", ignore_iou)]:
        if not math.isfinite(value) or not 0 < value <= 1:
            raise ValueError(f"{name} must be in (0, 1]")
    if not math.isfinite(min_visibility) or not 0 <= min_visibility <= 1:
        raise ValueError("min_visibility must be in [0, 1]")
    if min_confidence is not None and not math.isfinite(min_confidence):
        raise ValueError("min_confidence must be finite")
    if classes is not None:
        classes = {_integer(c, "class") for c in classes}
        if not classes:
            raise ValueError("classes must not be empty")
    for name, value in [("frame_start", frame_start), ("frame_end", frame_end)]:
        if value is not None:
            _integer(value, name, 1)
    if frame_start is not None and frame_end is not None and frame_start > frame_end:
        raise ValueError("frame_start must not exceed frame_end")
    original_gt, original_pred = list(ground_truth), list(predictions)
    _validate_rows(original_gt, True)
    _validate_rows(original_pred, False)
    all_frames = [r.frame for r in original_gt + original_pred]
    start = frame_start if frame_start is not None else min(all_frames, default=1)
    end = frame_end if frame_end is not None else max(all_frames, default=start - 1)
    if frame_end is None and frame_start is not None:
        end = max(start, end)
    if frame_start is None and frame_end is not None:
        start = min(start, end)
    start, end = int(start), int(end)
    gt = sorted([r for r in original_gt if start <= r.frame <= end], key=lambda r: (r.frame, r.identity))
    pred = sorted([r for r in original_pred if start <= r.frame <= end], key=lambda r: (r.frame, r.identity))
    if classes is not None and any(r.class_id is None for r in gt):
        raise ValueError("class filtering requires GT class metadata on every row in the evaluation window")
    if min_visibility > 0 and any(r.visibility is None for r in gt):
        raise ValueError("visibility filtering requires GT visibility metadata on every row in the evaluation window")
    scored, ignored = [], []
    for r in gt:
        keep = r.confidence > 0 and (classes is None or r.class_id in classes)
        keep = keep and (min_visibility == 0 or r.visibility >= min_visibility)
        (scored if keep else ignored).append(r)
    pred = [r for r in pred if min_confidence is None or r.confidence >= min_confidence]
    gt_by, pred_by, ignore_by = {}, {}, {}
    for records, grouped in [(scored, gt_by), (pred, pred_by), (ignored, ignore_by)]:
        for r in records:
            grouped.setdefault(r.frame, []).append(r)
    frames, retained = [], []
    suppressed = 0
    for frame in range(start, end + 1):
        gs, ps = gt_by.get(frame, []), pred_by.get(frame, [])
        overlap = iou_matrix(gs, ps)
        if ignore_policy == "suppress" and ps and ignore_by.get(frame):
            protected = (overlap >= iou_threshold).any(axis=0)
            covered = (iou_matrix(ignore_by[frame], ps) >= ignore_iou).any(axis=0)
            keep = protected | ~covered
            suppressed += int((~keep).sum())
            ps = [p for p, k in zip(ps, keep) if k]
            overlap = overlap[:, keep]
        frames.append((frame, gs, ps, overlap))
        retained.extend(ps)
    warnings = ["Custom single-sequence MOT box protocol; not an official MOTChallenge benchmark result."]
    used_backend = backend
    if backend in {"auto", "motmetrics"}:
        try:
            metrics, identities = _motmetrics(frames, scored, retained, iou_threshold)
            used_backend = "motmetrics"
        except Exception as exc:
            if backend == "motmetrics":
                raise RuntimeError(f"motmetrics backend failed: {type(exc).__name__}: {exc}") from exc
            warnings.append(f"motmetrics unavailable or incompatible: {type(exc).__name__}: {exc}; using documented builtin backend")
            used_backend = "builtin"
    if used_backend == "builtin":
        metrics, identities = _builtin(frames, scored, retained, iou_threshold)
        warnings.append("Builtin CLEAR-style matching retains the most recent feasible mapping across gaps; ambiguous cases may differ from motmetrics versions.")
    if not scored:
        warnings.append("No evaluated GT observations; GT-normalized rates are undefined.")
    return {"schema_version": 1, "backend": used_backend,
            "backend_version": _package_version("motmetrics") if used_backend == "motmetrics" else "1",
            "protocol": {"box_format": "top-left xywh, continuous coordinates", "iou_threshold": iou_threshold,
                         "classes": sorted(classes) if classes is not None else None,
                         "min_visibility": min_visibility, "min_confidence": min_confidence,
                         "ignore_policy": ignore_policy, "ignore_iou": ignore_iou,
                         "frame_start": start, "frame_end": end, "frames": len(frames),
                         "identity_assignment": "global maximum eligible co-occurrences",
                         "rate_scale": "fraction", "switch_memory": "unlimited"},
            "counts": {"input_gt_detections": len(original_gt), "input_tracker_detections": len(original_pred),
                       "gt_detections": len(scored), "tracker_detections": len(retained),
                       "gt_identities": len({r.identity for r in scored}),
                       "tracker_identities": len({r.identity for r in retained}),
                       "ignored_gt_detections": len(ignored), "suppressed_tracker_detections": suppressed},
            "metrics": metrics, "per_identity": identities,
            "hota": _hota(frames, scored, retained, hota), "warnings": warnings}
