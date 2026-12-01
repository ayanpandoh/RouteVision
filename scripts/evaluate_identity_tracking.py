"""Evaluate annotated identities: python scripts/evaluate_identity_tracking.py --help."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Direct execution works from any directory without installing the project.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from routevision.tracking_evaluation import evaluate_mot, load_mot


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ground-truth MOT identity evaluation for ONE sequence. Rates are fractions; this custom protocol is not an official MOTChallenge submission.")
    parser.add_argument("--gt", type=Path, required=True, help="Headerless MOT GT: frame,id,x,y,w,h,mark[,class,visibility]")
    parser.add_argument("--tracker", type=Path, required=True, help="Headerless MOT tracker xywh; RouteVision's headered xyxy CSV requires explicit conversion")
    parser.add_argument("--backend", choices=["auto", "motmetrics", "builtin"], default="auto")
    parser.add_argument("--iou-threshold", type=float, default=.5, help="Minimum IoU for ID/CLEAR eligibility (default .5)")
    parser.add_argument("--classes", type=int, nargs="+", help="GT class IDs to evaluate; tracker MOT columns 8-10 are world coordinates, NOT class")
    parser.add_argument("--min-visibility", type=float, default=0)
    parser.add_argument("--min-confidence", type=float, help="Optional tracker score threshold; negative MOT placeholder scores are included by default")
    parser.add_argument("--ignore-policy", choices=["suppress", "count"], default="suppress")
    parser.add_argument("--ignore-iou", type=float, default=.5, help="Ignore-box IoU threshold (default .5)")
    parser.add_argument("--gt-frame-offset", type=int, default=0)
    parser.add_argument("--tracker-frame-offset", type=int, default=0, help="Use 1 to explicitly convert zero-based tracker frames to MOT")
    parser.add_argument("--frame-start", type=int)
    parser.add_argument("--frame-end", type=int)
    parser.add_argument("--hota", choices=["auto", "off", "required"], default="auto", help="Uses TrackEval only; required fails if unavailable")
    args = parser.parse_args(argv)
    try:
        gt = load_mot(args.gt, ground_truth=True, frame_offset=args.gt_frame_offset)
        tracker = load_mot(args.tracker, frame_offset=args.tracker_frame_offset)
        report = evaluate_mot(gt, tracker, backend=args.backend, iou_threshold=args.iou_threshold,
                              classes=set(args.classes) if args.classes is not None else None,
                              min_visibility=args.min_visibility, min_confidence=args.min_confidence,
                              ignore_policy=args.ignore_policy, ignore_iou=args.ignore_iou,
                              frame_start=args.frame_start, frame_end=args.frame_end, hota=args.hota)
        report["inputs"] = {"ground_truth": str(args.gt.resolve()), "tracker": str(args.tracker.resolve()),
                            "gt_frame_offset": args.gt_frame_offset, "tracker_frame_offset": args.tracker_frame_offset}
        print(json.dumps(report, indent=2, allow_nan=False))
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
