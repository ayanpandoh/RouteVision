"""Workspace persistence for the UI: clips, analysis registry, per-analysis settings. No Streamlit imports.

An "analysis" is a cached tracking run. Each run writes a small sidecar (tracks_<key>.meta.json) recording exactly what produced
it, so the UI can list recent analyses from real data instead of guessing."""
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

VIDEO_EXTS = ("mp4", "mov", "webm")
DEFAULT_SETTINGS = {"offense_team": 0, "direction": 1}


def list_clips(videos_dir: str = "data/videos") -> list[Path]:
    d = Path(videos_dir)
    return sorted((p for e in VIDEO_EXTS for p in d.glob(f"*.{e}")), key=lambda p: p.name.lower()) if d.exists() else []


def meta_path(tracks_csv) -> Path:
    p = Path(tracks_csv)
    return p.with_name(p.stem + ".meta.json")


def write_analysis_meta(tracks_csv, video: str, weights: str, imgsz: int, tracker: str, roi_used: bool,
                        max_frames: int | None = None) -> dict:
    """Record what produced a tracks CSV. Counts are read from the CSV itself."""
    df = pd.read_csv(tracks_csv)
    meta = {"tracks_csv": str(tracks_csv), "video": str(video), "weights": weights, "imgsz": imgsz, "tracker": tracker,
            "roi": bool(roi_used), "max_frames": max_frames, "rows": int(len(df)),
            "tracks": int(df.track_id.nunique()) if len(df) else 0, "frames": int(df.frame.nunique()) if len(df) else 0,
            "created": datetime.fromtimestamp(Path(tracks_csv).stat().st_mtime, timezone.utc).isoformat(timespec="seconds")}
    meta_path(tracks_csv).write_text(json.dumps(meta, indent=2))
    return meta


def list_analyses(cache_dir: str = "data/cache") -> list[dict]:
    """Recorded analyses, newest first. Runs from before the sidecar existed are not listed (their origin is unknown)."""
    out = []
    for p in Path(cache_dir).glob("tracks_*.meta.json"):
        try:
            m = json.loads(p.read_text())
        except json.JSONDecodeError:
            continue
        if Path(m.get("tracks_csv", "")).exists():
            out.append(m)
    return sorted(out, key=lambda m: m["created"], reverse=True)


def latest_analysis(video: str, cache_dir: str = "data/cache", weights: str | None = None, tracker: str | None = None,
                    roi: bool | None = None) -> dict | None:
    """Newest recorded analysis of this clip. Optional filters (detector, tracker name, region) narrow it; no filter means any."""
    for m in list_analyses(cache_dir):
        if (Path(m["video"]).name == Path(video).name and (weights is None or m["weights"] == weights)
                and (tracker is None or m["tracker"] == tracker) and (roi is None or m["roi"] == roi)):
            return m
    return None


def settings_path(cache_dir, stem) -> Path:
    return Path(cache_dir) / f"settings_{stem}.json"


def load_settings(cache_dir, stem) -> dict:
    p = settings_path(cache_dir, stem)
    return {**DEFAULT_SETTINGS, **(json.loads(p.read_text()) if p.exists() else {})}


def save_settings(cache_dir, stem, settings: dict):
    p = settings_path(cache_dir, stem)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({**DEFAULT_SETTINGS, **settings}, indent=2))
