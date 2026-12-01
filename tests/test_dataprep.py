import numpy as np
from routevision.dataprep import assign_groups, group_images, remap_label_lines


def test_remap_keeps_only_player_class():
    out = remap_label_lines(["5 0.5 0.5 0.1 0.2", "7 0.1 0.1 0.1 0.1", "bad"], 5)
    assert out == ["0 0.5 0.5 0.1 0.2"]


def test_grouping_links_similar_and_flipped_not_different():
    a = np.random.RandomState(0).rand(32, 32).astype(np.float32) * 255
    b = a[:, ::-1] + 1                     # flipped near-copy
    c = np.random.RandomState(1).rand(32, 32).astype(np.float32) * 255
    g = group_images(np.stack([a, b, c]), 25)
    assert g[0] == g[1] and g[0] != g[2]


def test_assign_groups_never_splits_group_and_big_goes_train():
    sizes = {0: 50, 1: 5, 2: 5, 3: 5, 4: 5, 5: 5, 6: 5}
    s = assign_groups(sizes, seed=1)
    assert s[0] == "train" and set(s) == set(sizes) and set(s.values()) <= {"train", "val", "test"}
