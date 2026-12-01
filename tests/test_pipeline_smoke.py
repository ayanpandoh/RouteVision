"""PLUMBING smoke test only: trains 1 epoch on a tiny SYNTHETIC dataset to prove train/eval code
runs end to end. Its metrics are meaningless and are never reported anywhere."""
import numpy as np, cv2, pytest
from pathlib import Path

pytestmark = pytest.mark.slow


def make_ds(root: Path, n=8):
    rng = np.random.RandomState(0)
    for split in ("train", "val"):
        (root / "images" / split).mkdir(parents=True); (root / "labels" / split).mkdir(parents=True)
        for i in range(n):
            img = np.full((320, 320, 3), (40, 140, 50), np.uint8)
            x, y = rng.randint(20, 260, 2); img[y:y + 40, x:x + 20] = (200, 30, 30)
            cv2.imwrite(str(root / "images" / split / f"{i}.jpg"), img)
            (root / "labels" / split / f"{i}.txt").write_text(
                f"0 {(x + 10) / 320:.4f} {(y + 20) / 320:.4f} {20 / 320:.4f} {40 / 320:.4f}\n")
    (root / "data.yaml").write_text(f"path: {root}\ntrain: images/train\nval: images/val\ntest: images/val\nnames:\n  0: player\n")


def test_train_and_eval_run(tmp_path):
    from ultralytics import YOLO
    from routevision.evaluation import compare, evaluate
    make_ds(tmp_path)
    m = YOLO("yolo11n.pt")
    r = m.train(data=str(tmp_path / "data.yaml"), epochs=1, imgsz=320, batch=4, freeze=10,
                device="cpu", project=str(tmp_path / "runs"), name="s", plots=False, workers=0)
    best = Path(r.save_dir) / "weights" / "best.pt"
    assert best.exists()
    b = evaluate("yolo11n.pt", str(tmp_path / "data.yaml"), "test", 320, person_only=True)
    f = evaluate(str(best), str(tmp_path / "data.yaml"), "test", 320)
    for d in (b, f):
        assert set(d) >= {"precision", "recall", "mAP50", "mAP50_95"}
        assert all(0 <= d[k] <= 1 for k in ("precision", "recall", "mAP50", "mAP50_95"))
    assert "mAP50-95" in compare(b, f, str(tmp_path / "e.json"), str(tmp_path / "e.md"))
