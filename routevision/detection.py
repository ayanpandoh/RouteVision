"""Player detection with YOLO.

Concept: YOLO is a single-stage detector. One forward pass predicts, for each cell of
a multi-scale grid, box offsets + class scores. Raw predictions are pruned by a
confidence threshold and Non-Maximum Suppression (NMS: drop a box if its IoU with a
higher-scoring box exceeds a threshold). We keep only the person/player class and
drop implausibly small boxes (crowd/sideline noise).
"""
from ultralytics import YOLO

from .device import pick_device

PERSON_CLASS_COCO = 0


def load_model(weights: str = "yolo11n.pt") -> YOLO:
    return YOLO(weights)


def keep_box(x1, y1, x2, y2, min_h: float = 20.0, min_w: float = 6.0) -> bool:
    """Reject degenerate / tiny boxes. Players are taller than wide (aspect check is loose)."""
    w, h = x2 - x1, y2 - y1
    return h >= min_h and w >= min_w


def detect_frame(model: YOLO, frame, conf: float = 0.25, imgsz: int = 1280, classes=(PERSON_CLASS_COCO,)):
    """Return list of (x1,y1,x2,y2,conf) for one BGR frame."""
    res = model.predict(frame, conf=conf, imgsz=imgsz, classes=list(classes),
                        device=pick_device(), verbose=False)[0]
    out = []
    for (x1, y1, x2, y2), c in zip(res.boxes.xyxy.tolist(), res.boxes.conf.tolist()):
        if keep_box(x1, y1, x2, y2):
            out.append((x1, y1, x2, y2, c))
    return out
