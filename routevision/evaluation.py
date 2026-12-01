"""Detector evaluation: precision, recall, mAP50, mAP50-95.

Concepts:
 * A prediction is a TP if IoU with an unmatched ground-truth box >= threshold, else FP.
   Precision = TP/(TP+FP); Recall = TP/(TP+FN).
 * Sweeping the confidence threshold traces a precision-recall curve; Average
   Precision (AP) is the area under it. mAP is AP averaged over classes.
 * mAP50 uses IoU threshold 0.50 (loose localisation); mAP50-95 averages AP over IoU
   0.50, 0.55, ... 0.95 (COCO metric; rewards tight boxes, so it is always lower).
 * P and R reported by Ultralytics are at the confidence that maximises F1.
Fair comparison: both models are scored on the SAME held-out split with the same
imgsz/conf/iou. The COCO baseline is restricted to class 0 (person) because the
football dataset has one class ("player"); the fine-tuned model has that class at 0.
"""
import json
from pathlib import Path

from ultralytics import YOLO

from .device import pick_device


def evaluate(weights: str, data_yaml: str, split: str = "test", imgsz: int = 1280,
             conf: float = 0.001, iou: float = 0.6, person_only: bool = False) -> dict:
    model = YOLO(weights)
    kw = dict(data=data_yaml, split=split, imgsz=imgsz, conf=conf, iou=iou,
              device=pick_device(), verbose=False, plots=False)
    if person_only:
        kw["classes"] = [0]
    m = model.val(**kw).box
    return {"weights": str(weights), "split": split, "imgsz": imgsz,
            "precision": float(m.mp), "recall": float(m.mr),
            "mAP50": float(m.map50), "mAP50_95": float(m.map)}


def compare(baseline: dict, finetuned: dict, out_json: str = "results/eval.json",
            out_md: str = "results/eval.md") -> str:
    Path(out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(out_json).write_text(json.dumps({"baseline": baseline, "finetuned": finetuned}, indent=2))
    rows = ["| Metric | Pretrained baseline | Fine-tuned | Delta |", "|---|---|---|---|"]
    for k, name in [("precision", "Precision"), ("recall", "Recall"),
                    ("mAP50", "mAP50"), ("mAP50_95", "mAP50-95")]:
        b, f = baseline[k], finetuned[k]
        rows.append(f"| {name} | {b:.3f} | {f:.3f} | {f - b:+.3f} |")
    md = "\n".join(rows)
    Path(out_md).write_text(md + "\n")
    return md
