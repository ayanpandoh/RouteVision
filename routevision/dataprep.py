"""Prepare the Roboflow 'American Football Player Detection' export for a fair comparison.

Two problems found by inspecting the raw export (not assumed):
 1. Classes '1'..'5' are painted yard-line NUMBERS, 'referee'/'whitehat' are officials, 'ball' is
    the ball. Only 'american-football-players' is a player -> collapse to ONE class `player`.
 2. The provided train/valid/test splits are NOT independent: every valid/test image has a
    near-duplicate (same scene) in train, which would inflate mAP. We rebuild the split by SCENE
    GROUPS: images are linked if their 32x32 grayscale thumbnails (or horizontal flips) differ by
    < `thresh` mean-abs-pixel, connected components = groups, and whole groups go to one split.
    This is a heuristic: it is conservative (single linkage over-merges) but cannot guarantee that
    no scene leaks (e.g. heavily augmented copies of one photo may not link). Documented limitation.
"""
import json
import random
import shutil
from pathlib import Path

import cv2
import numpy as np

PLAYER_SRC_NAME = "american-football-players"


def remap_label_lines(lines, src_idx: int) -> list[str]:
    """Keep only boxes of class src_idx, rewritten as class 0."""
    out = []
    for ln in lines:
        p = ln.split()
        if len(p) == 5 and int(p[0]) == src_idx:
            out.append("0 " + " ".join(p[1:]))
    return out


def thumb(path: str) -> np.ndarray:
    return cv2.resize(cv2.cvtColor(cv2.imread(path), cv2.COLOR_BGR2GRAY), (32, 32)).astype(np.float32)


def group_images(thumbs: np.ndarray, thresh: float = 25.0) -> list[int]:
    """Connected components over thumbnail distance (flip-invariant). Returns group id per image."""
    n = len(thumbs)
    par = list(range(n))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a

    for i in range(n):
        d = np.minimum(np.abs(thumbs - thumbs[i]).mean((1, 2)), np.abs(thumbs[:, :, ::-1] - thumbs[i]).mean((1, 2)))
        for j in np.nonzero(d < thresh)[0]:
            par[find(int(j))] = find(i)
    roots = {r: k for k, r in enumerate(sorted({find(i) for i in range(n)}))}
    return [roots[find(i)] for i in range(n)]


def assign_groups(group_sizes: dict, val_frac=0.15, test_frac=0.15, seed=0) -> dict:
    """group id -> split. Groups bigger than a held-out quota always go to train."""
    total = sum(group_sizes.values())
    quota = {"val": val_frac * total, "test": test_frac * total}
    fill = {"val": 0, "test": 0}
    ids = sorted(group_sizes)
    random.Random(seed).shuffle(ids)
    out = {}
    for g in ids:
        s = group_sizes[g]
        pick = next((k for k in ("test", "val") if fill[k] + s <= quota[k] * 1.1), None)
        if pick and s <= max(quota.values()):
            out[g] = pick
            fill[pick] += s
        else:
            out[g] = "train"
    return out


def prepare(raw: str, dst: str, thresh: float = 25.0, seed: int = 0) -> dict:
    raw, dst = Path(raw), Path(dst)
    names = [ln.strip() for ln in (raw / "data.yaml").read_text().splitlines() if ln.startswith("names:")][0]
    names = eval(names.split(":", 1)[1])
    src_idx = names.index(PLAYER_SRC_NAME)
    imgs = [p for s in ("train", "valid", "test") for p in sorted((raw / s / "images").glob("*"))]
    groups = group_images(np.stack([thumb(str(p)) for p in imgs]), thresh)
    sizes = {g: groups.count(g) for g in set(groups)}
    split_of = assign_groups(sizes, seed=seed)
    if dst.exists():
        shutil.rmtree(dst)
    manifest, counts = [], {"train": 0, "val": 0, "test": 0}
    boxes = {"train": 0, "val": 0, "test": 0}
    for p, g in zip(imgs, groups):
        sp = split_of[g]
        (dst / sp / "images").mkdir(parents=True, exist_ok=True)
        (dst / sp / "labels").mkdir(parents=True, exist_ok=True)
        shutil.copy(p, dst / sp / "images" / p.name)
        lab = p.parent.parent / "labels" / (p.stem + ".txt")
        lines = remap_label_lines(lab.read_text().splitlines() if lab.exists() else [], src_idx)
        (dst / sp / "labels" / (p.stem + ".txt")).write_text("\n".join(lines) + ("\n" if lines else ""))
        counts[sp] += 1
        boxes[sp] += len(lines)
        manifest.append({"image": p.name, "orig_split": p.parent.parent.name, "group": g, "split": sp})
    (dst / "data.yaml").write_text(f"path: {dst.resolve()}\ntrain: train/images\nval: val/images\ntest: test/images\n"
                                   "names:\n  0: player\n")
    info = {"images": counts, "player_boxes": boxes, "n_groups": len(sizes), "thresh": thresh, "seed": seed,
            "source": "Roboflow Universe fh-technikum-wien-m15r2/american-football-player-detection v3, CC BY 4.0"}
    (dst / "manifest.json").write_text(json.dumps({"info": info, "items": manifest}, indent=1))
    return info
