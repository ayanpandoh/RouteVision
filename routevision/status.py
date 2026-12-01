"""What is validated, measured, heuristic or experimental. Shown in the dashboard so users never over-trust a number.

Levels:  validated   = scored against labelled ground truth on held-out data (small sample, see limitations)
         measured    = behaviour measured on real footage, but with NO ground truth for correctness
         heuristic   = automatic, spot-checked by eye on one clip only; correct it manually
         experimental= math is unit-tested on known geometry; accuracy on real footage has NOT been measured
"""
from .reporting import load_eval

LEVEL_COLORS = {"validated": "#15803d", "measured": "#1d4ed8", "heuristic": "#b45309", "experimental": "#b91c1c"}


def validation_status(eval_path: str = "results/eval.json") -> list[dict]:
    ev = load_eval(eval_path)
    if ev:
        det = dict(level="validated", detail=f"Fine-tuned detector scored on a held-out test split: mAP50 {ev['finetuned']['mAP50']:.3f}, "
                   f"mAP50-95 {ev['finetuned']['mAP50_95']:.3f} (28 images, possible residual leakage). See Model evaluation page.")
    else:
        det = dict(level="experimental", detail="No evaluation results found (run train.py). Detector quality is unmeasured.")
    return [
        dict(stage="Player detection", **det),
        dict(stage="Player tracking", level="measured",
             detail="Fragmentation and speed measured on one handheld clip. Identity accuracy (IDF1/MOTA) is NOT validated: no ground-truth IDs."),
        dict(stage="Team assignment", level="heuristic",
             detail="Jersey-colour clustering, spot-checked by eye on one clip. Bench, staff and referees need manual correction."),
        dict(stage="Field calibration", level="experimental",
             detail="Homography math is unit-tested on known geometry. Accuracy on real footage is unmeasured; keyframe blending is an approximation."),
        dict(stage="Routes, speed and separation", level="experimental",
             detail="Derived from tracked positions and the calibration, so inherits every upstream error. Not validated on real footage."),
    ]
