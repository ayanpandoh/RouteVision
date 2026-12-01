"""Benchmark tracker configurations on ONE clip with ONE detector's cached detections.
Reports behavioural fragmentation proxies + speed. It does NOT measure identity accuracy (no ground-truth IDs).
Usage: PYTHONPATH=. python scripts/benchmark_trackers.py <video> <weights> <name1,name2,...|all> [roi.json]
Appends one JSON line per config to results/tracker_benchmark.jsonl."""
import json, sys, time
from pathlib import Path

import pandas as pd

from routevision.roi import load_roi
from routevision.tracking import TrackerConfig as C
from routevision.tracking import detect_video, fragmentation_stats, track_detections, video_info

D = dict(det_conf=0.10, track_high_thresh=0.25, track_low_thresh=0.10, new_track_thresh=0.25)
CONFIGS = {
    # ByteTrack: confidence thresholds
    "byte_legacy_conf0.25": C(name="byte_legacy_conf0.25", det_conf=0.25, track_high_thresh=0.25, track_low_thresh=0.25, new_track_thresh=0.25),
    "byte_default": C(name="byte_default", **D),
    "byte_low_conf": C(name="byte_low_conf", det_conf=0.05, track_high_thresh=0.15, track_low_thresh=0.05, new_track_thresh=0.15),
    "byte_high_conf": C(name="byte_high_conf", det_conf=0.10, track_high_thresh=0.40, track_low_thresh=0.10, new_track_thresh=0.40),
    # ByteTrack: track buffer
    "byte_buf15": C(name="byte_buf15", track_buffer=15, **D),
    "byte_buf60": C(name="byte_buf60", track_buffer=60, **D),
    "byte_buf90": C(name="byte_buf90", track_buffer=90, **D),
    # BoT-SORT: camera motion compensation
    "bot_gmc_none": C(name="bot_gmc_none", tracker_type="botsort", gmc_method="none", **D),
    "bot_gmc_sparse": C(name="bot_gmc_sparse", tracker_type="botsort", gmc_method="sparseOptFlow", **D),
    "bot_gmc_orb": C(name="bot_gmc_orb", tracker_type="botsort", gmc_method="orb", **D),
    "bot_gmc_sparse_buf60": C(name="bot_gmc_sparse_buf60", tracker_type="botsort", gmc_method="sparseOptFlow", track_buffer=60, **D),
    "bot_gmc_sparse_buf90": C(name="bot_gmc_sparse_buf90", tracker_type="botsort", gmc_method="sparseOptFlow", track_buffer=90, **D),
    # BoT-SORT: appearance ReID (ImageNet classifier embeddings, not football-specific)
    "bot_gmc_sparse_reid": C(name="bot_gmc_sparse_reid", tracker_type="botsort", gmc_method="sparseOptFlow", with_reid=True, **D),
    "bot_gmc_sparse_reid_buf60": C(name="bot_gmc_sparse_reid_buf60", tracker_type="botsort", gmc_method="sparseOptFlow", with_reid=True, track_buffer=60, **D),
}

video, weights, names = sys.argv[1], sys.argv[2], sys.argv[3]
roi = load_roi(sys.argv[4]) if len(sys.argv) > 4 else None
det_csv, dt = detect_video(video, weights, "data/cache", imgsz=1280, conf_floor=0.05)
dets = pd.read_csv(det_csv); info = video_info(video)
det_fps = info["n_frames"] / dt["detect_seconds"] if dt.get("detect_seconds") else None
for name in (CONFIGS if names == "all" else names.split(",")):
    cfg = CONFIGS[name]
    t0 = time.time()
    df, tm = track_detections(video, dets, cfg, roi)
    total = time.time() - t0
    row = dict(config=name + ("+ROI" if roi else ""), tracker=cfg.tracker_type, gmc=cfg.gmc_method, reid=cfg.with_reid,
               buffer=cfg.track_buffer, det_conf=cfg.det_conf, high=cfg.track_high_thresh, low=cfg.track_low_thresh,
               **fragmentation_stats(df, info["n_frames"]), tracker_ms_per_frame=round(tm["tracker_ms_per_frame"], 2),
               total_seconds=round(total, 1), dets_in=tm["dets_in"], dets_after_roi=tm["dets_after_roi"],
               detector_fps=round(det_fps, 1) if det_fps else None, weights=weights, frames=info["n_frames"])
    print(json.dumps({k: row[k] for k in ("config", "tracks", "median_track_len", "tracks_ge_30f", "tracks_ge_100f", "median_concurrent",
                                           "fragmentation_ratio", "late_births", "tracker_ms_per_frame", "total_seconds")}))
    with open("results/tracker_benchmark.jsonl", "a") as f:
        f.write(json.dumps(row) + "\n")
