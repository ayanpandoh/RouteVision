"""Server-side upload validation. Client-supplied metadata is never trusted: the file is probed after upload."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import cv2
from .limits import Limits

MAGIC_OK = ((4, b"ftyp"), (0, b"\x1a\x45\xdf\xa3"))   # MP4/MOV family, Matroska/WebM
CODECS_OK = {"avc1", "h264", "hevc", "hvc1", "vp09", "vp80", "mp4v", "fmp4", "av01"}

@dataclass(frozen=True)
class Probe:
    width: int; height: int; fps: float; frames: int; duration_s: float; codec: str; size_bytes: int

class ValidationError(ValueError):
    pass

def probe(path: str | Path) -> Probe:
    p = Path(path)
    if not p.is_file():
        raise ValidationError("file not found")
    with open(p, "rb") as f:
        head = f.read(16)
    if not any(head[o:o + len(m)] == m for o, m in MAGIC_OK):
        raise ValidationError("not a supported video container (MP4, MOV or WebM)")
    cap = cv2.VideoCapture(str(p))
    try:
        if not cap.isOpened():
            raise ValidationError("the video could not be decoded")
        w, h, fps, n = int(cap.get(3)), int(cap.get(4)), float(cap.get(5)), int(cap.get(7))
        fourcc = int(cap.get(cv2.CAP_PROP_FOURCC)); codec = "".join(chr((fourcc >> 8 * i) & 255) for i in range(4)).strip().lower()
        ok, _ = cap.read()
        if not ok:
            raise ValidationError("no decodable frames")
    finally:
        cap.release()
    if w <= 0 or h <= 0 or fps <= 0 or n <= 0:
        raise ValidationError("the video reports invalid dimensions or frame rate")
    return Probe(w, h, fps, n, n / fps, codec, p.stat().st_size)

def validate(path: str | Path, limits: Limits) -> Probe:
    pr = probe(path)
    if pr.size_bytes > limits.max_bytes:
        raise ValidationError(f"file is larger than {limits.max_bytes // (1024 * 1024)} MB")
    if pr.duration_s > limits.max_duration_s + 0.05:
        raise ValidationError(f"video is longer than {limits.max_duration_s:g} seconds")
    if pr.height > limits.max_height or pr.width > limits.max_width:
        raise ValidationError(f"resolution is above {limits.max_width}x{limits.max_height}")
    if pr.fps > limits.max_fps:
        raise ValidationError(f"frame rate is above {limits.max_fps:g} fps")
    if pr.codec and pr.codec not in CODECS_OK:
        raise ValidationError(f"unsupported video codec '{pr.codec}'")
    return pr
