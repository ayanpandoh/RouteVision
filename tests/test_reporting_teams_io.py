import json
from routevision.reporting import DATASET_LIMITATIONS, load_eval, load_manifest, load_track_stats
from routevision.teams import apply_overrides, load_overrides, save_overrides


def test_override_roundtrip_and_apply(tmp_path):
    p = tmp_path / "o.json"
    save_overrides(p, {3: 1, 7: -1})
    ov = load_overrides(p)
    assert ov == {3: 1, 7: -1}
    assert apply_overrides({3: 0, 5: 0}, ov) == {3: 1, 5: 0, 7: -1}
    assert load_overrides(tmp_path / "missing.json") == {}


def test_missing_results_return_none_not_fake_numbers(tmp_path):
    assert load_eval(tmp_path / "x.json") is None and load_manifest(tmp_path / "y.json") is None
    assert load_track_stats(tmp_path / "z.jsonl") == []


def test_track_stats_deduplicates(tmp_path):
    p = tmp_path / "t.jsonl"
    a = {"weights": "w", "imgsz": 1, "frames": 10, "tracks": 1}
    p.write_text(json.dumps(a) + "\n" + json.dumps({**a, "tracks": 2}) + "\n")
    assert load_track_stats(p) == [{**a, "tracks": 2}]


def test_limitations_cover_required_topics():
    t = " ".join(DATASET_LIMITATIONS).lower()
    for k in ("leakage", "label", "augmented", "tiny"):
        assert k in t


def test_tracker_benchmark_loader_dedupes_by_config(tmp_path):
    from routevision.reporting import load_tracker_benchmark
    p = tmp_path / "b.jsonl"
    p.write_text(json.dumps({"config": "a", "tracks": 1}) + "\n" + json.dumps({"config": "a", "tracks": 2}) + "\n" + json.dumps({"config": "b", "tracks": 3}) + "\n")
    assert [r["tracks"] for r in load_tracker_benchmark(p)] == [2, 3] and load_tracker_benchmark(tmp_path / "x") == []
