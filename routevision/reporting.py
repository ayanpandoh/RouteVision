"""Load measured results for the evaluation page. Nothing here invents numbers: missing files -> None."""
import json
from pathlib import Path

METRICS = [("precision", "Precision"), ("recall", "Recall"), ("mAP50", "mAP50"), ("mAP50_95", "mAP50-95")]

DATASET_LIMITATIONS = [
    "**Tiny dataset.** 171 images in total (115 train / 28 val / 28 test after regrouping), one public Roboflow export (CC BY 4.0). "
    "The 28-image test set (~510 boxes) gives high-variance estimates; a different split would move the numbers.",
    "**Label-definition mismatch.** The dataset labels only on-field players (classes for yard-line numbers, referees, 'whitehat' and ball "
    "were dropped). The COCO baseline detects every 'person', including spectators and sideline staff; those count as false positives, so part of "
    "the baseline's low precision reflects the label convention, not only detector quality.",
    "**Possible train/test leakage.** The provided splits were NOT independent: every valid/test image had a near-duplicate scene in train. "
    "We regrouped by scene using thumbnail similarity (connected components), which is a heuristic: heavily augmented copies of the same photo may not be linked, "
    "so some leakage can remain and results may be optimistic.",
    "**Augmented duplicates.** The export contains several Roboflow-augmented copies of each source photo; they inflate the effective train size and may appear in the evaluation splits.",
    "**Narrow domain.** Images come from a small number of games/camera angles, 640x640 crops; generalisation to other leagues, All-22 footage, "
    "night games or different resolutions is unmeasured.",
    "**Model selection.** Best checkpoint chosen on the val split; test was used once for the final comparison. Metrics are Ultralytics val() at conf=0.001, "
    "IoU=0.6, imgsz=640; P/R are at the confidence maximising F1.",
]


def load_eval(path="results/eval.json"):
    p = Path(path)
    return json.loads(p.read_text()) if p.exists() else None


def load_manifest(path="data/datasets/aflb_player/manifest.json"):
    p = Path(path)
    return json.loads(p.read_text())["info"] if p.exists() else None


def load_track_stats(path="results/track_stats.jsonl"):
    """Deduplicate repeated runs of the same (weights, imgsz, frames) - keeps the last."""
    p = Path(path)
    if not p.exists():
        return []
    rows = {}
    for ln in p.read_text().splitlines():
        if ln.strip():
            d = json.loads(ln)
            rows[(d["weights"], d["imgsz"], d["frames"])] = d
    return list(rows.values())


def load_tracker_benchmark(path="results/tracker_benchmark.jsonl"):
    p = Path(path)
    if not p.exists():
        return []
    rows = {}
    for ln in p.read_text().splitlines():
        if ln.strip():
            d = json.loads(ln)
            rows[d["config"]] = d          # last run of a config wins
    return list(rows.values())
