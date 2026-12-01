"""Hand-calculated fixtures; these are unit tests, not tracking benchmarks."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from routevision.tracking_evaluation import MOTRow, evaluate_mot, iou_matrix, load_mot


def row(frame, identity=1, x=0, *, confidence=1, class_id=1, visibility=1):
    return MOTRow(frame, identity, x, 0, 10, 10, confidence, class_id, visibility)


def evaluate(gt, predictions, **kwargs):
    return evaluate_mot(gt, predictions, backend="builtin", hota="off", **kwargs)


def test_iou_uses_continuous_xywh_without_pixel_padding():
    assert iou_matrix([row(1)], [row(1), row(1, x=5), row(1, x=10)]).tolist()[0] == pytest.approx([1, 1 / 3, 0])
    assert iou_matrix([], [row(1)]).shape == (0, 1)
    assert iou_matrix([row(1)], []).shape == (1, 0)


def test_perfect_identity_allows_arbitrary_label_numbers():
    result = evaluate([row(f) for f in range(1, 5)], [row(f, 99) for f in range(1, 5)])
    m = result["metrics"]
    assert (m["idf1"], m["mota"], m["idtp"], m["idfp"], m["idfn"]) == (1, 1, 4, 0, 0)
    assert (m["identity_switches"], m["fragmentations"], m["mostly_tracked"]) == (0, 0, 1)
    assert result["per_identity"][0]["completeness"] == 1


def test_id_split_penalizes_global_identity_despite_perfect_detection():
    gt = [row(f) for f in range(1, 5)]
    m = evaluate(gt, [row(f, 10 if f < 3 else 20) for f in range(1, 5)])["metrics"]
    assert (m["idf1"], m["idtp"], m["idfp"], m["idfn"]) == (.5, 2, 2, 2)
    assert (m["mota"], m["identity_switches"], m["fragmentations"], m["recall"]) == (.75, 1, 0, 1)


def test_global_assignment_cannot_reuse_one_prediction_identity():
    gt = [row(1, 1), row(2, 1), row(3, 2), row(4, 2)]
    m = evaluate(gt, [row(f, 10) for f in range(1, 5)])["metrics"]
    assert (m["idtp"], m["idfp"], m["idfn"], m["idf1"]) == (2, 2, 2, .5)
    assert m["identity_switches"] == 0


def test_global_assignment_optimizes_across_identities_instead_of_greedily():
    # Co-occurrence matrix [[8, 7], [7, 0]]: choosing A-X greedily gives
    # 8; the optimal A-Y, B-X pairing gives 14 correct ID observations.
    gt = [row(f, 1 if f <= 15 else 2) for f in range(1, 23)]
    pred = [row(f, 10 if f <= 8 or f >= 16 else 20) for f in range(1, 23)]
    m = evaluate(gt, pred)["metrics"]
    assert (m["idtp"], m["idfp"], m["idfn"]) == (14, 8, 8)
    assert m["idf1"] == pytest.approx(14 / 22)


def test_global_identity_counts_all_eligible_pairs_not_only_clear_matches():
    # Ambiguous boxes: CLEAR keeps its original pairing while the globally best
    # identity assignment uses a different eligible pair on the final frame.
    gt = [row(1, 1, 0), row(1, 2, 5), row(2, 1, 0), row(2, 2, 5)]
    pred = [row(1, 10, 0), row(1, 20, 5), row(2, 10, 3), row(2, 20, 0)]
    m = evaluate(gt, pred, iou_threshold=.3)["metrics"]
    assert m["idtp"] == 4
    assert m["idf1"] == 1


def test_clear_preserves_valid_prior_assignment_at_crossing():
    gt = [row(1, 1, 0), row(1, 2, 5), row(2, 1, 0), row(2, 2, 5)]
    pred = [row(1, 10, 0), row(1, 20, 5), row(2, 10, 5), row(2, 20, 0)]
    assert evaluate(gt, pred, iou_threshold=.3)["metrics"]["identity_switches"] == 0


def test_gap_fragmentation_switch_and_completeness_have_distinct_meanings():
    gt = [row(f) for f in range(1, 6)]
    pred = [row(1, 10), row(3, 20), row(4, 20)]
    result = evaluate(gt, pred)
    m = result["metrics"]
    assert (m["false_negatives"], m["identity_switches"], m["fragmentations"]) == (2, 1, 1)
    assert m["mota"] == pytest.approx(.4)
    assert m["idf1"] == pytest.approx(.5)  # IDTP=2, denominator=5+3
    assert result["per_identity"][0]["completeness"] == pytest.approx(.6)
    assert m["partially_tracked"] == 1


def test_unannotated_absence_and_visibility_exclusion_are_not_missed_observations():
    result = evaluate([row(1), row(3), row(4, visibility=.1)], [row(1, 10), row(3, 10)], min_visibility=.5)
    assert result["metrics"]["fragmentations"] == 0
    assert result["metrics"]["recall"] == 1
    assert result["counts"]["ignored_gt_detections"] == 1


def test_fp_on_frame_without_gt_is_counted_and_mota_can_be_negative():
    m = evaluate([row(2)], [row(1, 10), row(2, 10, x=30), row(4, 10)])["metrics"]
    assert (m["false_positives"], m["false_negatives"], m["mota"], m["idf1"]) == (3, 1, -3, 0)


def test_matching_maximizes_valid_cardinality_before_iou():
    # At .1 IoU: A can match X or Y, B can only match X. A-X is
    # geometrically better but assigning it would unnecessarily miss B.
    gt = [row(1, 1, 0), row(1, 2, 8)]
    pred = [row(1, 10, 0), row(1, 20, -8)]
    m = evaluate(gt, pred, iou_threshold=.1)["metrics"]
    assert (m["true_positives"], m["false_positives"], m["false_negatives"]) == (2, 0, 0)


def test_ignore_suppression_and_valid_gt_protection():
    gt = [row(1), row(1, 2, x=30, confidence=0), row(1, 3, x=60, class_id=7), row(1, 4, x=90, visibility=.1)]
    pred = [row(1, i + 10, x=x) for i, x in enumerate([0, 30, 60, 90, 120])]
    r = evaluate(gt, pred, classes={1}, min_visibility=.5)
    assert (r["counts"]["ignored_gt_detections"], r["counts"]["suppressed_tracker_detections"]) == (3, 3)
    assert (r["metrics"]["true_positives"], r["metrics"]["false_positives"]) == (1, 1)
    assert evaluate(gt, pred, classes={1}, min_visibility=.5, ignore_policy="count")["metrics"]["false_positives"] == 4
    # Even duplicate predictions eligible for valid GT must remain countable.
    r = evaluate([row(1), row(1, 2, confidence=0)], [row(1, 10), row(1, 20)])
    assert r["counts"]["suppressed_tracker_detections"] == 0
    assert r["metrics"]["false_positives"] == 1


def test_iou_boundary_is_inclusive_and_threshold_is_not_a_distance():
    # Intersection=50, union=150: exact overlap threshold 1/3.
    assert evaluate([row(1)], [row(1, 10, 5)], iou_threshold=1 / 3)["metrics"]["true_positives"] == 1
    assert evaluate([row(1)], [row(1, 10, 5)], iou_threshold=.34)["metrics"]["true_positives"] == 0


def test_empty_sequences_use_null_for_undefined_rates():
    m = evaluate([], [row(1)])["metrics"]
    assert m["mota"] is None and m["recall"] is None and m["idf1"] == 0
    assert evaluate([], [])["metrics"]["idf1"] is None
    m = evaluate([row(1)], [])["metrics"]
    assert m["idf1"] == 0 and m["mostly_lost"] == 1


def test_completeness_thresholds_and_identity_macro_average():
    gt = [row(f, i, i * 30) for i in (1, 2, 3) for f in range(1, 6)]
    pred = [row(f, 10 + i, i * 30) for i, frames in [(1, range(1, 5)), (2, [1])] for f in frames]
    m = evaluate(gt, pred)["metrics"]
    assert (m["mostly_tracked"], m["partially_tracked"], m["mostly_lost"]) == (1, 1, 1)
    assert m["mean_completeness"] == pytest.approx(1 / 3)


def test_mot_parser_offsets_and_ignores_tracker_world_coordinates(tmp_path):
    gt = tmp_path / "gt.txt"
    gt.write_text("1,1,10,20,10,30,1,1,0.75\n")
    tracker = tmp_path / "tracker.txt"
    tracker.write_text("0 42 10 20 10 30 -1 -1 -1 -1\n")
    g = load_mot(gt, ground_truth=True)
    p = load_mot(tracker, frame_offset=1)
    assert p[0].frame == 1 and p[0].class_id is None
    assert g[0].visibility == .75
    assert evaluate(g, p)["metrics"]["idf1"] == 1


@pytest.mark.parametrize("text", [
    "1,1,0,0,0,10,1", "1.5,1,0,0,10,10,1", "1,1,NaN,0,10,10,1",
    "1,-1,0,0,10,10,1", "0,1,0,0,10,10,1", "frame,id,x,y,w,h,score",
    "1,1,0,0,10,10,1\n1,1,1,1,10,10,1",
    "1,1,0,,10,10,1,-1,-1,-1",
])
def test_parser_rejects_silent_corruption(tmp_path, text):
    p = tmp_path / "bad.txt"
    p.write_text(text)
    with pytest.raises(ValueError):
        load_mot(p)


def test_missing_metadata_cannot_silently_satisfy_filters():
    gt = [MOTRow(1, 1, 0, 0, 10, 10)]
    with pytest.raises(ValueError, match="class"):
        evaluate(gt, [row(1)], classes={1})
    with pytest.raises(ValueError, match="visibility"):
        evaluate(gt, [row(1)], min_visibility=.5)


def test_negative_gt_ignore_id_is_allowed_but_never_evaluated(tmp_path):
    p = tmp_path / "gt.txt"
    p.write_text("1,-1,0,0,10,10,0,1,1\n1,-1,20,0,10,10,0,1,1\n")
    gt = load_mot(p, ground_truth=True)
    result = evaluate(gt, [row(1)])
    assert result["counts"]["gt_detections"] == 0
    assert result["counts"]["suppressed_tracker_detections"] == 1


def test_missing_optional_libraries_are_reported_without_fake_hota(monkeypatch):
    monkeypatch.setitem(sys.modules, "motmetrics", None)
    monkeypatch.setitem(sys.modules, "trackeval.metrics", None)
    result = evaluate_mot([row(1)], [row(1, 10)])
    assert result["backend"] == "builtin"
    assert result["metrics"]["idf1"] == 1
    assert result["hota"]["status"] == "unavailable" and result["hota"]["value"] is None
    assert any("motmetrics" in w and "builtin" in w for w in result["warnings"])
    with pytest.raises(RuntimeError, match="motmetrics"):
        evaluate_mot([row(1)], [row(1)], backend="motmetrics", hota="off")
    with pytest.raises(RuntimeError, match="TrackEval"):
        evaluate_mot([row(1)], [row(1)], backend="builtin", hota="required")


def test_explicit_frame_window_and_confidence_filter_are_reported():
    r = evaluate([row(1), row(2)], [row(1), row(2, confidence=.1), row(3)], frame_start=2, frame_end=2, min_confidence=.5)
    assert r["counts"]["gt_detections"] == 1
    assert r["counts"]["tracker_detections"] == 0
    assert r["protocol"]["frame_start"] == 2 and r["protocol"]["frame_end"] == 2
    assert r["metrics"]["false_negatives"] == 1


def test_integral_numeric_frame_values_are_normalized_after_validation():
    gt = [MOTRow(1.0, 1, 0, 0, 10, 10)]
    result = evaluate(gt, [row(1)], frame_start=1.0, frame_end=1.0)
    assert result["metrics"]["idf1"] == 1
    assert result["protocol"]["frames"] == 1


@pytest.mark.parametrize("kwargs", [
    {"iou_threshold": 0}, {"iou_threshold": 1.1}, {"iou_threshold": float("nan")},
    {"ignore_iou": 0}, {"min_visibility": -1}, {"frame_start": 3, "frame_end": 2},
    {"backend": "invented"}, {"ignore_policy": "invented"}, {"hota": "invented"},
])
def test_invalid_protocol_is_rejected(kwargs):
    with pytest.raises(ValueError):
        evaluate_mot([row(1)], [row(1)], **kwargs)


def test_cli_outputs_strict_json_and_refuses_routevision_csv(tmp_path):
    gt, pred = tmp_path / "gt.txt", tmp_path / "pred.txt"
    gt.write_text("1,1,0,0,10,10,1,1,1\n2,1,0,0,10,10,1,1,1\n")
    pred.write_text("1,10,0,0,10,10,1,-1,-1,-1\n2,20,0,0,10,10,1,-1,-1,-1\n")
    script = Path(__file__).resolve().parents[1] / "scripts/evaluate_identity_tracking.py"
    args = [sys.executable, str(script), "--gt", str(gt), "--tracker", str(pred), "--backend", "builtin", "--hota", "off"]
    result = subprocess.run(args, cwd=tmp_path, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["metrics"]["idf1"] == .5
    assert report["hota"]["value"] is None
    assert "NaN" not in result.stdout and "Infinity" not in result.stdout
    pred.write_text("frame,track_id,x1,y1,x2,y2,conf\n0,1,0,0,10,10,1\n")
    bad = subprocess.run(args, cwd=tmp_path, text=True, capture_output=True)
    assert bad.returncode != 0 and bad.stdout == ""


def test_optional_motmetrics_backend_matches_unambiguous_fixture():
    pytest.importorskip("motmetrics")
    gt = [row(f) for f in range(1, 6)]
    pred = [row(1, 10), row(3, 20), row(4, 20), row(6, 20)]
    mm = evaluate_mot(gt, pred, backend="motmetrics", hota="off")
    builtin = evaluate(gt, pred)
    for key in ["idf1", "idtp", "idfp", "idfn", "mota", "false_positives", "false_negatives", "identity_switches", "fragmentations"]:
        assert mm["metrics"][key] == pytest.approx(builtin["metrics"][key])


def test_optional_hota_is_trackeval_or_explicitly_unavailable():
    result = evaluate_mot([row(1)], [row(1, 10)], backend="builtin")
    h = result["hota"]
    if h["status"] == "available":
        assert h["backend"] == "trackeval" and h["value"] == pytest.approx(1)
        assert len(h["thresholds"]) == 19
    else:
        assert h["status"] == "unavailable" and h["value"] is None and h["reason"]
