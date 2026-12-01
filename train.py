"""Fine-tune YOLO on a football player dataset and compare to the pretrained baseline.

Transfer learning: start from COCO-pretrained weights. Early layers (the backbone)
learn generic edges/textures/shapes that transfer; the head must adapt to the new class
and domain (small, motion-blurred players at broadcast scale). Stage 1 freezes the first
`--freeze` layers so only the head trains (few labelled images -> less overfitting,
faster); optional Stage 2 unfreezes everything at a lower learning rate. Loss = box
regression (CIoU) + DFL + classification (BCE). Augmentation (mosaic, HSV jitter,
flips) is on by default and matters a lot on small datasets.

Usage:
  python train.py --data path/to/data.yaml --epochs 50 --imgsz 960
Writes results/eval.json + results/eval.md from the real validation run.
"""
import argparse
from pathlib import Path

from ultralytics import YOLO

from routevision.device import pick_device
from routevision.evaluation import compare, evaluate


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="YOLO data.yaml (train/val/test splits)")
    ap.add_argument("--base", default="yolo11n.pt")
    ap.add_argument("--epochs", type=int, default=50)
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--freeze", type=int, default=10, help="backbone layers frozen in stage 1")
    ap.add_argument("--unfreeze-epochs", type=int, default=0, help="optional stage 2 epochs")
    ap.add_argument("--split", default="test", help="held-out split used for the comparison")
    ap.add_argument("--project", default="runs")
    a = ap.parse_args()

    dev = pick_device()
    print(f"device: {dev}")
    model = YOLO(a.base)
    r = model.train(data=a.data, epochs=a.epochs, imgsz=a.imgsz, batch=a.batch, freeze=a.freeze,
                    device=dev, project=a.project, name="stage1", exist_ok=True, patience=20)
    best = Path(r.save_dir) / "weights" / "best.pt"
    if a.unfreeze_epochs:
        m2 = YOLO(str(best))
        r = m2.train(data=a.data, epochs=a.unfreeze_epochs, imgsz=a.imgsz, batch=a.batch, freeze=0,
                     lr0=1e-4, device=dev, project=a.project, name="stage2", exist_ok=True)
        best = Path(r.save_dir) / "weights" / "best.pt"

    base = evaluate(a.base, a.data, a.split, a.imgsz, person_only=True)
    fine = evaluate(str(best), a.data, a.split, a.imgsz)
    print(compare(base, fine))
    Path("models").mkdir(exist_ok=True)
    Path("models/player_best.pt").write_bytes(best.read_bytes())


if __name__ == "__main__":
    main()
