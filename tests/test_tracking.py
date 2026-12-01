import numpy as np, pandas as pd
from routevision.detection import keep_box
from routevision.io import cache_key
from routevision.roi import load_roi, roi_mask, save_roi, validate_roi
from routevision.tracking import Dets, TrackerConfig, build_tracker, fragmentation_stats, track_summary


def test_keep_box_filters_tiny():
    assert keep_box(0, 0, 20, 60) and not keep_box(0, 0, 3, 60) and not keep_box(0, 0, 20, 10)


def test_track_summary_counts_gaps():
    s = track_summary(pd.DataFrame({"track_id": [1, 1, 1, 2], "frame": [0, 1, 4, 0]}))
    assert s.loc[1, "n_frames"] == 3 and s.loc[1, "gaps"] == 2 and s.loc[2, "gaps"] == 0


def test_cache_key_changes_with_params(tmp_path):
    v = tmp_path / "a.bin"; v.write_bytes(b"x" * 100)
    assert cache_key(str(v), conf=0.2) == cache_key(str(v), conf=0.2) != cache_key(str(v), conf=0.3)


def moving_boxes(n, speed=4.0, scores=(0.9,)):
    """Two well-separated boxes moving right at constant speed: ground truth is 2 identities."""
    out = []
    for f in range(n):
        for k, y in enumerate((100, 400)):
            out.append((f, 100 + speed * f, y, 140 + speed * f, y + 100, scores[k % len(scores)]))
    return pd.DataFrame(out, columns=["frame", "x1", "y1", "x2", "y2", "conf"])


def run(cfg, dets, n):
    tr = build_tracker(cfg, 30); rows = []
    for f in range(n):
        g = dets[dets.frame == f]
        for x1, y1, x2, y2, tid, c, *_ in tr.update(Dets(g[["x1", "y1", "x2", "y2"]].to_numpy(), g.conf.to_numpy()), None):
            rows.append((f, int(tid)))
    return pd.DataFrame(rows, columns=["frame", "track_id"])


def test_bytetrack_keeps_identity_for_constant_motion():
    r = run(TrackerConfig(), moving_boxes(40), 40)
    assert r.track_id.nunique() == 2


def test_low_score_pass_bridges_weak_detections():
    """ByteTrack pass 2: a track whose boxes drop to low score (0.15) for 10 frames keeps its ID only if the low boxes reach the tracker."""
    d = moving_boxes(40)
    d.loc[(d.frame.between(15, 24)) & (d.y1 == 100), "conf"] = 0.15
    kept = run(TrackerConfig(det_conf=0.10), d, 40)       # low boxes admitted -> pass 2 recovers
    legacy = run(TrackerConfig(det_conf=0.25), d, 40)      # low boxes dropped -> gap, may re-ID
    assert kept.track_id.nunique() == 2
    assert legacy.groupby("track_id").frame.count().max() <= kept.groupby("track_id").frame.count().max()


def test_botsort_runs_without_image_when_gmc_none():
    r = run(TrackerConfig(tracker_type="botsort", gmc_method="none"), moving_boxes(30), 30)
    assert r.track_id.nunique() == 2


def test_fragmentation_stats():
    df = pd.DataFrame({"frame": [0, 1, 2, 50, 51], "track_id": [1, 1, 1, 2, 2], "x1": 0})
    s = fragmentation_stats(df, 60)
    assert s["tracks"] == 2 and s["late_births"] == 1 and s["tracks_ge_30f"] == 0 and s["fragmentation_ratio"] == 2.0
    assert fragmentation_stats(df.iloc[0:0], 10)["tracks"] == 0


def test_roi_keeps_foot_inside_polygon_and_respects_exclusions():
    d = pd.DataFrame({"x1": [100, 100, 100], "x2": [140, 140, 140], "y1": [100, 300, 100], "y2": [200, 400, 200]})
    roi = {"include": [[0, 0.3], [1, 0.3], [1, 1], [0, 1]]}           # image 1000x1000: keep foot y >= 300
    assert roi_mask(d, roi, 1000, 1000).tolist() == [False, True, False]
    roi2 = {"include": [[0, 0], [1, 0], [1, 1], [0, 1]], "exclude": [[[0, 0.35], [0.3, 0.35], [0.3, 0.5], [0, 0.5]]]}
    assert roi_mask(d, roi2, 1000, 1000).tolist() == [True, False, True]
    assert roi_mask(d, None, 1000, 1000).all()


def test_roi_validation_and_roundtrip(tmp_path):
    import pytest
    with pytest.raises(ValueError):
        validate_roi({"include": [[0, 0], [2, 0], [1, 1]]})
    with pytest.raises(ValueError):
        validate_roi({"include": [[0, 0], [1, 0]]})
    save_roi(tmp_path / "r.json", {"include": [[0, 0], [1, 0], [1, 1]]})
    assert load_roi(tmp_path / "r.json")["include"][1] == [1, 0] and load_roi(tmp_path / "none.json") is None


def test_harness_reproduces_model_track_result_on_real_clip():
    """Regression guard: replaying cached detections through the legacy config (score>=0.25, no low pass) must reproduce what
    Ultralytics model.track produced on the real clip (438 tracks / median length 7 / 80 tracks >=30 frames, measured earlier)."""
    from routevision.io import cache_key
    from pathlib import Path
    import pytest
    from routevision.tracking import track_detections
    root = Path(__file__).resolve().parents[1]
    clip = root / "data/videos/Kickoff_Baker_v_Benedictine_2014.webm"
    key = cache_key(str(clip), weights="models/player_best.pt", imgsz=1280, conf_floor=0.05, classes=[0], max_frames=None, kind="dets") if clip.exists() else "missing"
    dets = root / f"data/cache/dets_{key}.csv"
    if not clip.exists() or not dets.exists():
        pytest.skip("needs the downloaded clip and cached detections")
    df, _ = track_detections(str(clip), pd.read_csv(dets), TrackerConfig(det_conf=0.25, track_high_thresh=0.25, track_low_thresh=0.25, new_track_thresh=0.25))
    s = track_summary(df)
    assert (len(s), float(s.n_frames.median()), int((s.n_frames >= 30).sum())) == (438, 7.0, 80)
