import json
from routevision.presets import FIXED, MOVING, PRESETS, suggest_preset
from routevision.status import LEVEL_COLORS, validation_status


def test_presets_match_benchmarked_configs_and_suggestion():
    assert suggest_preset(True) == FIXED and suggest_preset(False) == MOVING
    m = PRESETS[MOVING]
    assert m.tracker_type == "botsort" and m.gmc_method == "sparseOptFlow" and m.track_buffer == 90 and not m.with_reid
    assert PRESETS[FIXED].det_conf <= PRESETS[FIXED].track_low_thresh   # low-score pass must be reachable


def test_status_without_results_is_not_validated(tmp_path):
    s = {x["stage"]: x for x in validation_status(str(tmp_path / "none.json"))}
    assert s["Player detection"]["level"] == "experimental"


def test_status_with_results_reports_measured_numbers_and_keeps_routes_experimental(tmp_path):
    p = tmp_path / "e.json"
    p.write_text(json.dumps({"baseline": {}, "finetuned": {"mAP50": 0.5, "mAP50_95": 0.25}}))
    s = {x["stage"]: x for x in validation_status(str(p))}
    assert s["Player detection"]["level"] == "validated" and "0.500" in s["Player detection"]["detail"]
    assert s["Routes, speed and separation"]["level"] == "experimental" and s["Field calibration"]["level"] == "experimental"
    assert s["Player tracking"]["level"] == "measured" and "NOT validated" in s["Player tracking"]["detail"]
    assert all(x["level"] in LEVEL_COLORS for x in s.values())
