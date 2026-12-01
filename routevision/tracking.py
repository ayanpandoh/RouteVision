"""Detection caching + multi-object tracking (ByteTrack / BoT-SORT) on cached detections.

Pipeline split (so many tracker configs can be compared fairly on identical detections):
  detect_video()      -> run the detector ONCE, keep every box above a low floor (default 0.05) -> detections CSV (cached)
  track_detections()  -> optional ROI filter -> score filter -> tracker.update() per frame -> tracks DataFrame

Tracking-by-detection, as implemented by Ultralytics:
 * Each track has a Kalman filter (constant-velocity state over box centre/aspect/height). Per frame the filter PREDICTS where
   each track should be, and detections are ASSOCIATED to tracks by IoU cost, solved optimally with the Hungarian algorithm.
 * ByteTrack: detections are split by score. Pass 1 matches HIGH-score boxes (>= track_high_thresh). Pass 2 matches the
   remaining tracks against LOW-score boxes (track_low_thresh < s < high): occluded players give weak detections, and
   recovering them keeps the ID. IMPORTANT: pass 2 only works if the detector emits those low-score boxes, so the detector
   confidence floor must be <= track_low_thresh. (Our first runs used conf=0.25, which silently disabled pass 2.)
 * BoT-SORT = ByteTrack-style association + (a) global motion compensation (GMC): estimate frame-to-frame camera motion
   (sparse optical flow / ORB / ECC) and warp the Kalman predictions by it, so a panning camera does not break IoU matching;
   (b) optional appearance ReID: embed each crop with a CNN and add cosine appearance distance to the cost.
 * track_buffer: frames a lost track is kept alive for re-association. Longer survives occlusion but risks wrong re-links.
Limitation: association is IoU/motion (+ weak appearance), so crossings and long occlusions still switch IDs.
"""
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from ultralytics.trackers.bot_sort import BOTSORT
from ultralytics.trackers.byte_tracker import BYTETracker
from ultralytics.utils import IterableSimpleNamespace

from .detection import PERSON_CLASS_COCO, keep_box, load_model
from .device import pick_device
from .io import TRACK_COLS, cache_key
from .roi import roi_mask
from .workspace import meta_path, write_analysis_meta

DET_COLS = ["frame", "x1", "y1", "x2", "y2", "conf"]


@dataclass(frozen=True)
class TrackerConfig:
    name: str = "bytetrack"
    tracker_type: str = "bytetrack"          # "bytetrack" | "botsort"
    det_conf: float = 0.10                   # min detection score fed to the tracker (<= track_low_thresh enables pass 2)
    track_high_thresh: float = 0.25
    track_low_thresh: float = 0.10
    new_track_thresh: float = 0.25
    track_buffer: int = 30
    match_thresh: float = 0.8
    fuse_score: bool = True
    gmc_method: str = "none"                 # botsort: sparseOptFlow | orb | ecc | none
    with_reid: bool = False                  # botsort: appearance ReID
    reid_model: str = "yolo11n-cls.pt"       # embedding backbone (ImageNet classifier; NOT football-specific)
    proximity_thresh: float = 0.5
    appearance_thresh: float = 0.8

    def namespace(self) -> IterableSimpleNamespace:
        d = asdict(self)
        d["model"] = d.pop("reid_model")
        return IterableSimpleNamespace(**d)


class Dets:
    """Minimal numpy detections container with the interface Ultralytics trackers expect."""

    def __init__(self, xyxy: np.ndarray, conf: np.ndarray, cls: np.ndarray | None = None):
        self.xyxy = xyxy.astype(np.float32).reshape(-1, 4)
        self.conf = conf.astype(np.float32)
        self.cls = np.zeros(len(conf), np.float32) if cls is None else cls.astype(np.float32)
        x1, y1, x2, y2 = self.xyxy.T
        self.xywh = np.stack([(x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1], 1) if len(conf) else np.zeros((0, 4), np.float32)

    def __len__(self):
        return len(self.conf)

    def __getitem__(self, i):
        return Dets(self.xyxy[i], self.conf[i], self.cls[i])


def build_tracker(cfg: TrackerConfig, fps: float = 30.0):
    """`fps` is unused: in this Ultralytics version track_buffer is already measured in FRAMES (no fps scaling)."""
    args = cfg.namespace()
    return BOTSORT(args) if cfg.tracker_type == "botsort" else BYTETracker(args)


def video_info(video: str) -> dict:
    cap = cv2.VideoCapture(video)
    info = dict(fps=cap.get(cv2.CAP_PROP_FPS) or 30.0, n_frames=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
                width=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), height=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    cap.release()
    return info


def detect_video(video: str, weights: str = "yolo11n.pt", out_dir: str = "data/cache", imgsz: int = 1280,
                 conf_floor: float = 0.05, classes=(PERSON_CLASS_COCO,), max_frames: int | None = None,
                 force: bool = False) -> tuple[Path, dict]:
    """Run the detector once per frame; cache every box with score >= conf_floor. Returns (csv_path, timing)."""
    key = cache_key(video, weights=weights, imgsz=imgsz, conf_floor=conf_floor, classes=list(classes), max_frames=max_frames, kind="dets")
    out = Path(out_dir) / f"dets_{key}.csv"
    meta = out.with_suffix(".time")
    if out.exists() and not force:
        return out, {"detect_seconds": float(meta.read_text()) if meta.exists() else None}
    out.parent.mkdir(parents=True, exist_ok=True)
    model = load_model(weights)
    rows, t0, n = [], time.time(), 0
    for fi, res in enumerate(model.predict(source=video, stream=True, conf=conf_floor, imgsz=imgsz, classes=list(classes),
                                           device=pick_device(), verbose=False)):
        if max_frames is not None and fi >= max_frames:
            break
        n += 1
        for (x1, y1, x2, y2), c in zip(res.boxes.xyxy.tolist(), res.boxes.conf.tolist()):
            if keep_box(x1, y1, x2, y2):
                rows.append((fi, x1, y1, x2, y2, c))
    dt = time.time() - t0
    pd.DataFrame(rows, columns=DET_COLS).to_csv(out, index=False)
    meta.write_text(str(dt))
    return out, {"detect_seconds": dt, "detect_frames": n}


def track_detections(video: str, dets: pd.DataFrame, cfg: TrackerConfig, roi: dict | None = None,
                     max_frames: int | None = None) -> tuple[pd.DataFrame, dict]:
    """Run one tracker config over cached detections. Frames are decoded only if GMC or ReID needs them."""
    info = video_info(video)
    fps, W, H = info["fps"], info["width"], info["height"]
    d = dets[dets.conf >= cfg.det_conf].reset_index(drop=True)
    n_before_roi = len(d)
    d = d[roi_mask(d, roi, W, H)].reset_index(drop=True)
    needs_img = cfg.tracker_type == "botsort" and (cfg.gmc_method != "none" or cfg.with_reid)
    tracker = build_tracker(cfg, fps)
    by = {f: g for f, g in d.groupby("frame")}
    n_frames = info["n_frames"] if max_frames is None else min(info["n_frames"], max_frames)
    cap = cv2.VideoCapture(video) if needs_img else None
    rows, t_track = [], 0.0
    for fi in range(n_frames):
        img = None
        if cap is not None:
            ok, img = cap.read()
            if not ok:
                break
        g = by.get(fi)
        det = Dets(g[["x1", "y1", "x2", "y2"]].to_numpy(), g.conf.to_numpy()) if g is not None else Dets(np.zeros((0, 4)), np.zeros(0))
        t0 = time.perf_counter()
        out = tracker.update(det, img)
        t_track += time.perf_counter() - t0
        for x1, y1, x2, y2, tid, c, *_ in out:
            rows.append((fi, int(tid), x1, y1, x2, y2, c, (x1 + x2) / 2, y2))
    if cap is not None:
        cap.release()
    df = pd.DataFrame(rows, columns=TRACK_COLS)
    return df, {"tracker_seconds": t_track, "tracker_ms_per_frame": 1000 * t_track / max(n_frames, 1),
                "dets_in": n_before_roi, "dets_after_roi": len(d), "frames": n_frames}


def run_tracking(video: str, weights: str = "yolo11n.pt", out_dir: str = "data/cache", conf: float = 0.25,
                 imgsz: int = 1280, classes=(PERSON_CLASS_COCO,), max_frames: int | None = None, force: bool = False,
                 cfg: TrackerConfig | None = None, roi: dict | None = None) -> Path:
    """Detect (cached) + track (cached) -> tracks.csv. `conf` is the tracker's det_conf when cfg is None."""
    cfg = cfg or TrackerConfig(name="bytetrack", det_conf=conf, track_high_thresh=max(conf, 0.25), new_track_thresh=max(conf, 0.25),
                               track_low_thresh=min(0.1, conf))
    key = cache_key(video, weights=weights, imgsz=imgsz, classes=list(classes), max_frames=max_frames,
                    cfg=asdict(cfg), roi=roi, kind="tracks2")
    out = Path(out_dir) / f"tracks_{key}.csv"
    if not out.exists() or force:
        det_csv, _ = detect_video(video, weights, out_dir, imgsz, min(0.05, cfg.det_conf), classes, max_frames, force)
        df, _ = track_detections(video, pd.read_csv(det_csv), cfg, roi, max_frames)
        df.to_csv(out, index=False)
    # The key hashes video + weights + tracker + ROI, so these arguments are exactly what produced `out`.
    if not meta_path(out).exists() or force:
        write_analysis_meta(out, video, weights, imgsz, cfg.name, roi is not None, max_frames)
    return out


def track_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Per-track length stats. Many short tracks = fragmentation / ID switching."""
    g = df.groupby("track_id")["frame"]
    return pd.DataFrame({"n_frames": g.count(), "first": g.min(), "last": g.max()}).assign(
        span=lambda d: d["last"] - d["first"] + 1, gaps=lambda d: d["span"] - d["n_frames"])


def fragmentation_stats(df: pd.DataFrame, n_frames: int, late_after: int = 30) -> dict:
    """Behavioural proxies for ID fragmentation. These are NOT identity accuracy (no ground truth).
    - fragmentation_ratio: tracks created / median simultaneous tracks. ~1 would mean one track per player; >> 1 = fragmentation
      (or false-positive tracks).
    - late_births: tracks that START after `late_after` frames: IDs created mid-clip, i.e. re-acquisitions or new people."""
    if df.empty:
        return dict(tracks=0, median_track_len=0, mean_track_len=0, tracks_ge_30f=0, tracks_ge_100f=0, median_concurrent=0,
                    fragmentation_ratio=None, late_births=0, mean_gaps_per_track=0, detections=0)
    s = track_summary(df)
    conc = df.groupby("frame").size()
    med = float(conc.median())
    return dict(tracks=int(len(s)), median_track_len=float(s.n_frames.median()), mean_track_len=float(s.n_frames.mean()),
                tracks_ge_30f=int((s.n_frames >= 30).sum()), tracks_ge_100f=int((s.n_frames >= 100).sum()),
                median_concurrent=med, fragmentation_ratio=float(len(s) / med) if med else None,
                late_births=int((s["first"] > late_after).sum()), mean_gaps_per_track=float(s.gaps.mean()), detections=int(len(df)))
