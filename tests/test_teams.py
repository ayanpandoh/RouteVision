import numpy as np
from routevision.teams import apply_overrides, cluster_teams, grass_mask, jersey_feature
import cv2


def make_frame(color_bgr):
    f = np.zeros((200, 100, 3), np.uint8); f[:] = (40, 160, 50)  # grass (BGR)
    f[20:120, 25:75] = color_bgr
    return f


def test_feature_ignores_grass_and_separates_colours():
    red = jersey_feature(make_frame((30, 30, 200)), (20, 10, 80, 190))
    blue = jersey_feature(make_frame((200, 40, 30)), (20, 10, 80, 190))
    assert red is not None and blue is not None
    assert np.linalg.norm(red - blue) > 40


def test_grass_mask_detects_green():
    hsv = cv2.cvtColor(np.full((4, 4, 3), (40, 160, 50), np.uint8), cv2.COLOR_BGR2HSV)
    assert grass_mask(hsv).all()


def test_cluster_and_override():
    feats = {i: np.array([50., 20, 20]) + np.random.RandomState(i).randn(3) for i in range(6)}
    feats.update({i: np.array([50., -20, -20]) + np.random.RandomState(i).randn(3) for i in range(6, 12)})
    assign, _ = cluster_teams(feats)
    assert len({assign[i] for i in range(6)}) == 1 and len({assign[i] for i in range(6, 12)}) == 1
    assert assign[0] != assign[6]
    assert apply_overrides(assign, {0: 1 - assign[0]})[0] == 1 - assign[0]
