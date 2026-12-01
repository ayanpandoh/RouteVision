import json
import pandas as pd
from routevision import workspace as ws
from routevision.teams import lab_to_rgb
import cv2, numpy as np


def make_tracks(path, n_tracks=3):
    pd.DataFrame({"frame": list(range(4)) * n_tracks, "track_id": sorted(list(range(n_tracks)) * 4)}).to_csv(path, index=False)


def test_meta_records_counts_from_the_csv_and_registry_lists_newest_first(tmp_path):
    a, b = tmp_path / "tracks_a.csv", tmp_path / "tracks_b.csv"
    make_tracks(a, 2); make_tracks(b, 3)
    ws.write_analysis_meta(a, "data/videos/x.mp4", "w1.pt", 1280, "byte", False)
    m = ws.write_analysis_meta(b, "data/videos/x.mp4", "w2.pt", 960, "bot", True)
    assert (m["tracks"], m["frames"], m["rows"]) == (3, 4, 12)
    out = ws.list_analyses(str(tmp_path))
    assert {x["weights"] for x in out} == {"w1.pt", "w2.pt"}


def test_latest_analysis_filters_by_clip_detector_tracker_and_region(tmp_path):
    a, b = tmp_path / "tracks_a.csv", tmp_path / "tracks_b.csv"
    make_tracks(a); make_tracks(b)
    ws.write_analysis_meta(a, "v/x.mp4", "w1.pt", 1280, "byte", False)
    ws.write_analysis_meta(b, "v/x.mp4", "w2.pt", 1280, "bot", True)
    assert ws.latest_analysis("v/x.mp4", str(tmp_path), tracker="byte")["weights"] == "w1.pt"
    assert ws.latest_analysis("v/x.mp4", str(tmp_path), roi=True)["tracker"] == "bot"
    assert ws.latest_analysis("v/x.mp4", str(tmp_path), weights="nope.pt") is None
    assert ws.latest_analysis("v/other.mp4", str(tmp_path)) is None


def test_registry_ignores_corrupt_or_orphaned_meta(tmp_path):
    (tmp_path / "tracks_x.meta.json").write_text("{not json")
    (tmp_path / "tracks_y.meta.json").write_text(json.dumps({"tracks_csv": str(tmp_path / "gone.csv"), "created": "2026-01-01", "video": "v.mp4"}))
    assert ws.list_analyses(str(tmp_path)) == []


def test_settings_defaults_roundtrip_and_clip_listing(tmp_path):
    assert ws.load_settings(tmp_path, "s") == {"offense_team": 0, "direction": 1}
    ws.save_settings(tmp_path, "s", {"offense_team": 1})
    assert ws.load_settings(tmp_path, "s") == {"offense_team": 1, "direction": 1}
    (tmp_path / "B.mp4").write_bytes(b"x"); (tmp_path / "a.webm").write_bytes(b"x"); (tmp_path / "c.txt").write_bytes(b"x")
    assert [p.name for p in ws.list_clips(str(tmp_path))] == ["a.webm", "B.mp4"]
    assert ws.list_clips(str(tmp_path / "missing")) == []


def test_lab_to_rgb_roundtrips_a_known_colour():
    bgr = np.uint8([[[30, 40, 200]]])                       # a red jersey in BGR
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)[0, 0]
    r, g, b = lab_to_rgb(lab)
    assert abs(r - 200) <= 3 and abs(g - 40) <= 3 and abs(b - 30) <= 3
