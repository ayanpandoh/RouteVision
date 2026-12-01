"""Backend annotation and export (OpenCV). Chart tests live in test_charts.py."""
import cv2, numpy as np, pandas as pd
from routevision.viz import TEAM_BGR, annotate_frame, export_annotated_video


def df():
    return pd.DataFrame({"frame": [0, 0, 1], "track_id": [1, 2, 1], "x1": [10, 60, 12], "y1": [10, 10, 10], "x2": [30, 80, 32], "y2": [60, 60, 60]})


def test_annotate_changes_pixels_not_input():
    f = np.zeros((100, 100, 3), np.uint8)
    o = annotate_frame(f, df()[df().frame == 0], {1: 0, 2: 1}, receivers=[1])
    assert o.sum() > 0 and f.sum() == 0


def test_team_colour_used_for_box():
    f = np.zeros((100, 100, 3), np.uint8)
    o = annotate_frame(f, df()[df().frame == 0].iloc[1:2], {2: 1}, show_ids=False)
    assert tuple(int(v) for v in o[10, 70]) == TEAM_BGR[1]          # top edge of the box, away from labels


def test_export_annotated_video_is_readable_and_honours_range(tmp_path):
    src = str(tmp_path / "in.mp4")
    vw = cv2.VideoWriter(src, cv2.VideoWriter_fourcc(*"mp4v"), 30, (160, 120))
    for _ in range(10): vw.write(np.zeros((120, 160, 3), np.uint8))
    vw.release()
    tr = pd.DataFrame({"frame": [0, 1], "track_id": [1, 1], "x1": [10, 12], "y1": [10, 10], "x2": [30, 32], "y2": [60, 60]})
    full = export_annotated_video(src, tr, {1: 0}, str(tmp_path / "o.mp4"))
    c = cv2.VideoCapture(full); assert int(c.get(7)) == 10 and c.read()[0]
    part = export_annotated_video(src, tr, {1: 0}, str(tmp_path / "p.mp4"), start_frame=2, end_frame=5)
    assert int(cv2.VideoCapture(part).get(7)) == 4                    # frames 2..5 inclusive
