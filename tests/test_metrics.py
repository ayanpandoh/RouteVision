import numpy as np, pandas as pd
from routevision.metrics import receiver_path, route_metrics, separation_series, separation_summary

FPS = 10


def make_field():
    f = np.arange(0, 31)
    rows = []
    for fr in f:  # receiver runs 8 yd/s downfield (+x); defender 2 yd behind, same lateral
        rows.append((fr, 1, 30 + 0.8 * fr, 20.0))
        rows.append((fr, 2, 28 + 0.8 * fr, 20.0))
        rows.append((fr, 3, 60.0, 5.0))  # far-away defender
    return pd.DataFrame(rows, columns=["frame", "track_id", "fx", "fy"])


def test_route_metrics_straight_line():
    p = receiver_path(make_field(), 1)
    m = route_metrics(p, FPS, direction=1)
    assert abs(m["route_depth_yd"] - 24.0) < 0.1
    assert abs(m["lateral_yd"]) < 0.1
    assert abs(m["avg_speed_yps"] - 8.0) < 0.2
    assert m["implausible_speed_frames"] == 0
    assert route_metrics(p, FPS, direction=-1)["route_depth_yd"] < 0


def test_separation_picks_nearest():
    s = separation_series(make_field(), 1, [2, 3])
    assert np.allclose(s.separation_yd, 2.0) and (s.nearest_defender == 2).all()
    assert abs(separation_summary(s)["min_sep_yd"] - 2.0) < 1e-9


def test_gap_interpolated_and_flagged():
    df = make_field(); df = df[~((df.track_id == 1) & df.frame.between(10, 12))]
    p = receiver_path(df, 1)
    assert p.interpolated.sum() == 3 and len(p) == 31
