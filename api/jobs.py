"""Background tracking jobs. One worker: detection and tracking share the GPU, and results are cached on disk."""
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from routevision.presets import PRESETS
from routevision.tracking import run_tracking


class Jobs:
    def __init__(self, ws):
        self.ws, self._jobs, self._pool, self._lock = ws, {}, ThreadPoolExecutor(max_workers=1), threading.Lock()

    def submit(self, clip: str, weights: str, preset: str, imgsz: int = 1280, use_roi: bool = False, max_frames: int | None = None) -> dict:
        if preset not in PRESETS:
            raise ValueError(f"unknown tracker preset {preset!r}")
        video = self.ws.clip_path(clip)
        roi = self.ws.roi(clip) if use_roi else None
        if use_roi and roi is None:
            raise ValueError("no region of interest saved for this clip")
        jid = uuid.uuid4().hex[:10]
        job = {"id": jid, "state": "queued", "clip": clip, "message": "Queued", "analysis_id": None, "started": time.time(), "finished": None}
        with self._lock:
            self._jobs[jid] = job

        def work():
            job.update(state="running", message="Detecting (cached) and tracking")
            try:
                out = run_tracking(str(video), weights, str(self.ws.p.cache), imgsz=imgsz, max_frames=max_frames or None, cfg=PRESETS[preset], roi=roi)
                job.update(state="done", message="Done", analysis_id=Path(out).stem)
            except Exception as e:  # surfaced to the UI, not swallowed
                job.update(state="error", message=f"{type(e).__name__}: {e}")
            job["finished"] = time.time()

        self._pool.submit(work)
        return job

    def get(self, jid: str) -> dict | None:
        return self._jobs.get(jid)

    def latest(self) -> dict | None:
        return max(self._jobs.values(), key=lambda j: j["started"], default=None)
