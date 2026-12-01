"""Workspace service: turns files on disk (clips, cached tracks, calibration, overrides) into the shapes the frontend needs.

Every analysis is identified by the stem of its cached tracks file (tracks_<12 hex>). Nothing is invented: when a stage has not
been run or calibrated, the corresponding fields are null."""
import json
import re
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from routevision import calibration as cal
from routevision import metrics as mt
from routevision import reporting
from routevision import teams as tm
from routevision import workspace as ws
from routevision.camera_motion import estimate_drift
from routevision.io import file_fingerprint, load_json, save_json
from routevision.presets import PRESETS
from routevision.roi import load_roi, save_roi, validate_roi
from routevision.status import validation_status
from routevision.tracking import track_summary, video_info

ID_RE = re.compile(r"^tracks_[0-9a-f]{12}$")
TEAM_LABEL = {0: "A", 1: "B", -1: "-"}


@dataclass
class Paths:
    videos: Path = Path("data/videos")
    cache: Path = Path("data/cache")
    rois: Path = Path("data/rois")
    results: Path = Path("results")
    models: Path = Path("models")
    manifest: Path = Path("data/datasets/aflb_player/manifest.json")


class NotFound(Exception):
    pass


class Workspace:
    def __init__(self, paths: Paths | None = None):
        self.p = paths or Paths()
        self._tracks: dict[str, pd.DataFrame] = {}
        self._features: dict[str, dict] = {}
        self._info: dict[str, dict] = {}

    # ------------------------------------------------------------------ clips
    def clip_path(self, name: str) -> Path:
        if Path(name).name != name or Path(name).suffix.lstrip(".").lower() not in ws.VIDEO_EXTS:
            raise NotFound(f"clip {name!r}")
        path = self.p.videos / name
        if not path.exists():
            raise NotFound(f"clip {name!r}")
        return path

    def info(self, name: str) -> dict:
        path = self.clip_path(name)
        key = f"{name}:{path.stat().st_mtime_ns}"
        if key not in self._info:
            self._info[key] = video_info(str(path))
        return self._info[key]

    def clips(self) -> list[dict]:
        analyses = ws.list_analyses(str(self.p.cache))
        out = []
        for path in ws.list_clips(str(self.p.videos)):
            i = self.info(path.name)
            mine = [a for a in analyses if Path(a["video"]).name == path.name]
            lm = max((len(load_json(self.p.cache / f"calib_{Path(a['tracks_csv']).stem}.json", {"points": []})["points"]) for a in mine), default=0)
            out.append({"name": path.name, "width": i["width"], "height": i["height"], "fps": i["fps"], "frames": i["n_frames"],
                        "duration_s": i["n_frames"] / i["fps"] if i["fps"] else 0, "size_mb": round(path.stat().st_size / 1e6, 1),
                        "analyses": len(mine), "landmarks": lm})
        return out

    def save_upload(self, filename: str, stream) -> dict:
        name = Path(filename).name
        if Path(name).suffix.lstrip(".").lower() not in ws.VIDEO_EXTS:
            raise ValueError("use an MP4, MOV or WebM file")
        self.p.videos.mkdir(parents=True, exist_ok=True)
        with open(self.p.videos / name, "wb") as f:
            while chunk := stream.read(1 << 20):
                f.write(chunk)
        return next(c for c in self.clips() if c["name"] == name)

    def trim(self, name: str, start_s: float, end_s: float, out_name: str | None = None) -> dict:
        """Cut [start_s, end_s] of a clip into a new H.264 clip (frame-accurate re-encode, audio dropped)."""
        import shutil, subprocess
        src = self.clip_path(name)
        info = self.info(name)
        dur = info["n_frames"] / info["fps"] if info["fps"] else 0
        if not (0 <= start_s < end_s <= dur + 0.05):
            raise ValueError(f"choose 0 <= start < end <= {dur:.2f} s")
        if end_s - start_s > 120:
            raise ValueError("trim to at most 120 seconds")
        stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", out_name or f"{src.stem}_trim_{start_s:.1f}-{end_s:.1f}").strip("._") or "trim"
        dst = self.p.videos / f"{stem}.mp4"
        if dst == src:
            raise ValueError("choose a different name for the trimmed clip")
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            from imageio_ffmpeg import get_ffmpeg_exe
            ffmpeg = get_ffmpeg_exe()
        r = subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{start_s:.3f}", "-to", f"{end_s:.3f}", "-i", str(src), "-an",
                            "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", str(dst)], capture_output=True, text=True)
        if r.returncode or not dst.exists() or dst.stat().st_size == 0:
            dst.unlink(missing_ok=True)
            raise ValueError("trimming failed: " + (r.stderr.strip().splitlines() or ["encoder error"])[-1])
        return next(c for c in self.clips() if c["name"] == dst.name)

    def frame_jpeg(self, name: str, idx: int, width: int = 1280) -> bytes:
        cap = cv2.VideoCapture(str(self.clip_path(name)))
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(idx, 0))
        ok, fr = cap.read()
        cap.release()
        if not ok:
            raise NotFound(f"frame {idx}")
        if width and fr.shape[1] > width:
            fr = cv2.resize(fr, (width, int(fr.shape[0] * width / fr.shape[1])))
        return cv2.imencode(".jpg", fr, [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tobytes()

    def drift(self, name: str) -> dict:
        path = self.clip_path(name)
        cache = self.p.cache / f"drift_{file_fingerprint(str(path))}.json"
        got = load_json(cache)
        if got:
            return got
        d = estimate_drift(str(path))
        out = {k: d[k] for k in ("span_x_px", "span_y_px", "span_frac_of_width", "is_fixed")}
        save_json(out, cache)
        return out

    def roi(self, name: str) -> dict | None:
        return load_roi(self.p.rois / f"{Path(self.clip_path(name)).stem}.json")

    def save_roi(self, name: str, roi: dict | None):
        f = self.p.rois / f"{Path(self.clip_path(name)).stem}.json"
        if roi is None:
            f.unlink(missing_ok=True)
        else:
            save_roi(f, validate_roi(roi))

    # ------------------------------------------------------------------ analyses
    def analyses(self, clip: str | None = None) -> list[dict]:
        out = []
        for m in ws.list_analyses(str(self.p.cache)):
            if clip and Path(m["video"]).name != clip:
                continue
            out.append({**m, "id": Path(m["tracks_csv"]).stem})
        return out

    def analysis(self, aid: str) -> dict:
        if not ID_RE.match(aid):
            raise NotFound(aid)
        m = next((a for a in self.analyses() if a["id"] == aid), None)
        if not m:
            raise NotFound(aid)
        return m

    def tracks(self, aid: str) -> pd.DataFrame:
        if aid not in self._tracks:
            df = pd.read_csv(self.analysis(aid)["tracks_csv"])
            for group in self.links(aid):
                df.loc[df.track_id.isin(group), "track_id"] = group[0]
            if self.links(aid):
                df = df.sort_values(["frame", "track_id", "conf"]).drop_duplicates(["frame", "track_id"], keep="last").reset_index(drop=True)
            self._tracks[aid] = df
        return self._tracks[aid]

    def links(self, aid: str) -> list[list[int]]:
        """Manual identity links: each group of fragmented tracker IDs is merged into its first ID."""
        return load_json(self.p.cache / f"links_{aid}.json", {"groups": []})["groups"]

    def save_links(self, aid: str, groups: list[list[int]]) -> list[list[int]]:
        self.analysis(aid)
        clean, seen = [], set()
        for g in groups:
            ids = [int(v) for v in dict.fromkeys(g)]
            if len(ids) < 2:
                continue
            if seen & set(ids):
                raise ValueError("A track ID can belong to only one link group")
            seen |= set(ids); clean.append(ids)
        save_json({"groups": clean}, self.p.cache / f"links_{aid}.json")
        for cache in (self._tracks,):
            cache.pop(aid, None)
        return clean

    def features(self, aid: str) -> dict:
        if aid not in self._features:
            f = self.p.cache / f"features_{aid}.json"
            cached = load_json(f)
            if cached is None:
                feats = tm.track_features(self.analysis(aid)["video"], self.tracks(aid))
                cached = {str(k): v.tolist() for k, v in feats.items()}
                save_json(cached, f)
            self._features[aid] = {int(k): np.array(v) for k, v in cached.items()}
        return self._features[aid]

    def team_state(self, aid: str):
        feats = self.features(aid)
        auto, _ = tm.cluster_teams(feats) if len(feats) >= 2 else ({}, None)
        ov = tm.load_overrides(self.p.cache / f"overrides_{aid}.json")
        return feats, auto, ov, tm.apply_overrides(auto, ov)

    def save_overrides(self, aid: str, overrides: dict):
        self.analysis(aid)
        tm.save_overrides(self.p.cache / f"overrides_{aid}.json", {int(k): int(v) for k, v in overrides.items()})

    def settings(self, aid: str) -> dict:
        self.analysis(aid)
        return ws.load_settings(self.p.cache, aid)

    def save_settings(self, aid: str, s: dict) -> dict:
        self.analysis(aid)
        ws.save_settings(self.p.cache, aid, {**ws.load_settings(self.p.cache, aid), **s})
        return ws.load_settings(self.p.cache, aid)

    # ------------------------------------------------------------------ calibration
    def calibration(self, aid: str) -> dict:
        self.analysis(aid)
        saved = load_json(self.p.cache / f"calib_{aid}.json", {"mode": "fixed", "points": []})
        try:
            c, errs = cal.fit_calibration(saved["points"], saved["mode"])
            status = {"fitted": True, "errors": {str(k): v for k, v in errs.items()}, "message": None}
        except ValueError as e:
            c, status = None, {"fitted": False, "errors": {}, "message": str(e) if saved["points"] else None}
        return {"saved": saved, "obj": c, "status": status}

    def save_calibration(self, aid: str, mode: str, points: list[dict]) -> dict:
        self.analysis(aid)
        if mode not in ("fixed", "keyframes"):
            raise ValueError("mode must be fixed or keyframes")
        clean = [{"frame": int(p["frame"]), "pixel": [float(p["pixel"][0]), float(p["pixel"][1])], "field": [float(p["field"][0]), float(p["field"][1])]} for p in points]
        save_json({"mode": mode, "points": clean}, self.p.cache / f"calib_{aid}.json")
        c = self.calibration(aid)
        return {"saved": c["saved"], "status": c["status"]}

    def field_df(self, aid: str, only_on_field: bool = True) -> pd.DataFrame | None:
        from .route_research import quality_record
        from routevision.calibration_quality import project_footpoint
        q = quality_record(self, aid)
        if q is None or not q.gate.passed:
            return None
        out = self.tracks(aid).copy()
        xx, yy = [], []
        for r in out.itertuples():
            p = project_footpoint(q, (r.foot_x, r.foot_y), camera_id=aid, frame=int(r.frame))
            xx.append(None if not p.usable else p.field_xy_yd[0])
            yy.append(None if not p.usable else p.field_xy_yd[1])
        out["fx"], out["fy"] = xx, yy
        return out.dropna(subset=["fx", "fy"]) if only_on_field else out

    # ------------------------------------------------------------------ payloads
    def frames_payload(self, aid: str) -> dict:
        """Everything the film room needs to draw overlays in sync with the video: boxes and yard positions per frame."""
        m = self.analysis(aid)
        _, _, _, teams = self.team_state(aid)
        df = self.tracks(aid)
        fdf = self.field_df(aid, only_on_field=False)
        if fdf is not None:
            df = fdf
        frames: dict[str, list] = {}
        for f, g in df.groupby("frame"):
            rows = []
            for r in g.itertuples():
                tid = int(r.track_id)
                fx = None if fdf is None or pd.isna(r.fx) else round(float(r.fx), 2)
                fy = None if fdf is None or pd.isna(r.fy) else round(float(r.fy), 2)
                rows.append([tid, round(r.x1, 1), round(r.y1, 1), round(r.x2, 1), round(r.y2, 1), int(teams.get(tid, -1)), fx, fy])
            frames[str(int(f))] = rows
        info = self.info(Path(m["video"]).name)
        return {"id": aid, "fps": info["fps"], "n_frames": info["n_frames"], "width": info["width"], "height": info["height"], "calibrated": fdf is not None,
                "columns": ["id", "x1", "y1", "x2", "y2", "team", "fx", "fy"], "frames": frames}

    def track_table(self, aid: str, f0: int | None = None, f1: int | None = None) -> list[dict]:
        """One row per track: identity, team, jersey colour and (when calibrated) route depth, top speed and nearest-opponent separation."""
        feats, auto, ov, teams = self.team_state(aid)
        settings = self.settings(aid)
        info = self.info(Path(self.analysis(aid)["video"]).name)
        fps, direction = info["fps"], settings["direction"]
        summ = track_summary(self.tracks(aid))
        fdf = self.field_df(aid)
        by_team = {t: set(i for i, v in teams.items() if v == t) for t in (0, 1)}
        rows = []
        for tid, s in summ.sort_values("n_frames", ascending=False).iterrows():
            tid = int(tid)
            team = int(teams.get(tid, -1))
            row = {"id": tid, "team": team, "auto_team": int(auto.get(tid, -1)), "overridden": tid in ov, "frames": int(s.n_frames), "first": int(s["first"]), "last": int(s["last"]),
                   "color": "#%02x%02x%02x" % tm.lab_to_rgb(feats[tid]) if tid in feats else None,
                   "role": None if team < 0 else ("offense" if team == settings["offense_team"] else "defense"),
                   "depth_yd": None, "max_speed_yps": None, "min_sep_yd": None}
            if fdf is not None and team >= 0:
                try:
                    path = mt.receiver_path(fdf, tid, f0, f1)
                    rm = mt.route_metrics(path, fps, direction)
                    sep = mt.separation_summary(mt.separation_series(fdf, tid, by_team[1 - team], f0, f1))
                    row.update(depth_yd=round(rm["route_depth_yd"], 2), max_speed_yps=round(rm["max_speed_yps"], 2),
                               min_sep_yd=None if sep["min_sep_yd"] is None else round(sep["min_sep_yd"], 2))
                except ValueError:
                    pass
            rows.append(row)
        return rows

    def receiver(self, aid: str, track: int, f0: int | None, f1: int | None, defenders: list[int] | None) -> dict:
        fdf = self.field_df(aid)
        if fdf is None:
            raise ValueError("calibrate the field first")
        feats, auto, ov, teams = self.team_state(aid)
        settings = self.settings(aid)
        info = self.info(Path(self.analysis(aid)["video"]).name)
        fps = info["fps"]
        team = teams.get(track, -1)
        opp = defenders or [i for i, v in teams.items() if v == (1 - team) and v >= 0]
        path = mt.receiver_path(fdf, track, f0, f1)
        sep = mt.separation_series(fdf, track, opp, f0, f1)
        metrics = {**mt.route_metrics(path, fps, settings["direction"]), **mt.separation_summary(sep)}
        speed = np.hypot(np.diff(path.fx), np.diff(path.fy)) * fps
        speed[np.diff(path.frame) != 1] = np.nan
        return {"track": track, "fps": fps, "metrics": metrics,
                "path": [[int(f), round(float(x), 2), round(float(y), 2), bool(i)] for f, x, y, i in zip(path.frame, path.fx, path.fy, path.interpolated)],
                "separation": [[int(r.frame), round(float(r.separation_yd), 2), int(r.nearest_defender)] for r in sep.itertuples()],
                "speed": [[int(f), round(float(v), 2)] for f, v in zip(path.frame.iloc[1:], speed) if np.isfinite(v)]}

    # ------------------------------------------------------------------ models and evaluation
    def models(self) -> dict:
        det = []
        if (self.p.models / "player_best.pt").exists():
            det.append({"id": str(self.p.models / "player_best.pt"), "label": "Football fine-tuned"})
        det += [{"id": "yolo11s.pt", "label": "YOLO11s pretrained"}, {"id": "yolo11n.pt", "label": "YOLO11n pretrained"}]
        return {"detectors": det, "trackers": [{"id": k, "label": k, "cfg": v.name, "type": v.tracker_type, "gmc": v.gmc_method, "buffer": v.track_buffer} for k, v in PRESETS.items()]}

    def evaluation(self) -> dict:
        return {"eval": reporting.load_eval(str(self.p.results / "eval.json")), "manifest": reporting.load_manifest(str(self.p.manifest)),
                "benchmark": reporting.load_tracker_benchmark(str(self.p.results / "tracker_benchmark.jsonl")),
                "track_stats": reporting.load_track_stats(str(self.p.results / "track_stats.jsonl")),
                "limitations": reporting.DATASET_LIMITATIONS, "metrics": reporting.METRICS,
                "status": validation_status(str(self.p.results / "eval.json"))}
