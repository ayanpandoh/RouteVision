"""Shared schemas and cache helpers. Every stage reads/writes these files."""
import hashlib
import json
import os
from pathlib import Path

import pandas as pd

TRACK_COLS = ["frame", "track_id", "x1", "y1", "x2", "y2", "conf", "foot_x", "foot_y"]
FIELD_COLS = TRACK_COLS + ["fx", "fy"]


def file_fingerprint(path: str, sample_bytes: int = 1 << 20) -> str:
    """Cheap content hash: size + first/last MB. Enough to detect a changed clip."""
    p = Path(path)
    h = hashlib.sha1(str(p.stat().st_size).encode())
    with open(p, "rb") as f:
        h.update(f.read(sample_bytes))
        if p.stat().st_size > 2 * sample_bytes:
            f.seek(-sample_bytes, os.SEEK_END)
            h.update(f.read(sample_bytes))
    return h.hexdigest()[:12]


def cache_key(video: str, **params) -> str:
    blob = json.dumps(params, sort_keys=True, default=str)
    return hashlib.sha1((file_fingerprint(video) + blob).encode()).hexdigest()[:12]


def save_json(obj, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, indent=2))


def load_json(path, default=None):
    p = Path(path)
    return json.loads(p.read_text()) if p.exists() else default


def validate_tracks(df: pd.DataFrame) -> pd.DataFrame:
    missing = [c for c in TRACK_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"tracks missing columns: {missing}")
    return df
