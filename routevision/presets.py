"""Tracker presets offered in the dashboard. Chosen from results/tracker_benchmark.jsonl (one handheld clip), see README."""
from .tracking import TrackerConfig

_D = dict(det_conf=0.10, track_high_thresh=0.25, track_low_thresh=0.10, new_track_thresh=0.25)
FIXED = "ByteTrack"
MOVING = "BoT-SORT + GMC"
PRESETS = {
    FIXED: TrackerConfig(name="byte_default", tracker_type="bytetrack", track_buffer=30, **_D),
    MOVING: TrackerConfig(name="bot_gmc_sparse_buf90", tracker_type="botsort", gmc_method="sparseOptFlow", track_buffer=90, **_D),
}


def suggest_preset(camera_is_fixed: bool) -> str:
    return FIXED if camera_is_fixed else MOVING
