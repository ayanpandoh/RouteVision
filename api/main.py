"""RouteVision HTTP API.  Run: uvicorn api.main:app  (serves the built frontend from frontend/dist when present)."""
import hashlib
import io
import json
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from routevision import metrics as mt
from routevision import viz
from routevision.device import pick_device

from .jobs import Jobs
from .workspace import NotFound, Paths, Workspace


class RunRequest(BaseModel):
    clip: str
    weights: str
    preset: str
    imgsz: int = 1280
    use_roi: bool = False
    max_frames: int | None = None


class TrimBody(BaseModel):
    start_s: float
    end_s: float
    name: str | None = None


class TeamsBody(BaseModel):
    overrides: dict[int, int]


class SettingsBody(BaseModel):
    offense_team: int | None = None
    direction: int | None = None


class CalibrationBody(BaseModel):
    mode: str
    points: list[dict]


class RoiBody(BaseModel):
    include: list[list[float]] | None = None
    exclude: list[list[list[float]]] = []


def ints(csv: str | None) -> list[int] | None:
    return [int(x) for x in csv.split(",") if x.strip()] if csv else None


def create_app(paths: Paths | None = None, dist: Path | None = Path("frontend/dist")) -> FastAPI:
    app = FastAPI(title="RouteVision API", docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_methods=["*"], allow_headers=["*"])
    W = Workspace(paths)
    jobs = Jobs(W)
    app.state.ws, app.state.jobs = W, jobs

    @app.exception_handler(NotFound)
    async def _nf(_, e):
        return Response(json.dumps({"detail": f"not found: {e}"}), status_code=404, media_type="application/json")

    @app.exception_handler(ValueError)
    async def _ve(_, e):
        return Response(json.dumps({"detail": str(e)}), status_code=422, media_type="application/json")

    from .multiview import mount_routes
    mount_routes(app, W)
    from .route_research import mount_routes as mount_research
    mount_research(app, W)

    # ---- system
    @app.get("/api/health")
    def health():
        return {"ok": True, "device": pick_device(), "paths": {"videos": str(W.p.videos), "cache": str(W.p.cache), "rois": str(W.p.rois), "results": str(W.p.results)}}

    @app.get("/api/models")
    def models():
        return W.models()

    @app.get("/api/evaluation")
    def evaluation():
        return W.evaluation()

    # ---- clips
    @app.get("/api/clips")
    def clips():
        return W.clips()

    @app.post("/api/clips")
    def upload(file: UploadFile = File(...)):
        return W.save_upload(file.filename or "", file.file)

    @app.post("/api/clips/{name}/trim")
    def trim(name: str, b: TrimBody):
        return W.trim(name, b.start_s, b.end_s, b.name)

    @app.get("/api/clips/{name}/video")
    def video(name: str):
        return FileResponse(W.clip_path(name), headers={"Cache-Control": "public, max-age=3600"})

    @app.get("/api/clips/{name}/frame/{idx}")
    def frame(name: str, idx: int, width: int = 1280):
        return Response(W.frame_jpeg(name, idx, width), media_type="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})

    @app.get("/api/clips/{name}/drift")
    def drift(name: str):
        return W.drift(name)

    @app.get("/api/clips/{name}/roi")
    def roi_get(name: str):
        return W.roi(name)

    @app.put("/api/clips/{name}/roi")
    def roi_put(name: str, body: RoiBody):
        W.save_roi(name, body.model_dump() if body.include else None)
        return W.roi(name)

    # ---- jobs
    @app.post("/api/jobs")
    def run(req: RunRequest):
        return jobs.submit(req.clip, req.weights, req.preset, req.imgsz, req.use_roi, req.max_frames)

    @app.get("/api/jobs/latest")
    def job_latest():
        return jobs.latest()

    @app.get("/api/jobs/{jid}")
    def job(jid: str):
        j = jobs.get(jid)
        if not j:
            raise NotFound(jid)
        return j

    # ---- analyses
    @app.get("/api/analyses")
    def analyses(clip: str | None = None):
        return W.analyses(clip)

    @app.get("/api/analyses/{aid}")
    def analysis(aid: str):
        m = W.analysis(aid)
        info = W.info(Path(m["video"]).name)
        return {**m, "settings": W.settings(aid), "video_info": info}

    @app.get("/api/analyses/{aid}/frames")
    def frames(aid: str):
        return W.frames_payload(aid)

    @app.get("/api/analyses/{aid}/tracks")
    def tracks(aid: str, f0: int | None = None, f1: int | None = None):
        return W.track_table(aid, f0, f1)

    @app.put("/api/analyses/{aid}/teams")
    def teams_put(aid: str, body: TeamsBody):
        W.save_overrides(aid, body.overrides)
        return {"ok": True, "overrides": len(body.overrides)}

    @app.put("/api/analyses/{aid}/settings")
    def settings_put(aid: str, body: SettingsBody):
        return W.save_settings(aid, {k: v for k, v in body.model_dump().items() if v is not None})

    @app.get("/api/analyses/{aid}/calibration")
    def calibration_get(aid: str):
        c = W.calibration(aid)
        return {"saved": c["saved"], "status": c["status"]}

    @app.put("/api/analyses/{aid}/calibration")
    def calibration_put(aid: str, body: CalibrationBody):
        return W.save_calibration(aid, body.mode, body.points)

    @app.get("/api/analyses/{aid}/receiver/{track}")
    def receiver(aid: str, track: int, f0: int | None = None, f1: int | None = None, defenders: str | None = None):
        return W.receiver(aid, track, f0, f1, ints(defenders))

    # ---- exports
    @app.get("/api/analyses/{aid}/export/metrics.csv")
    def export_metrics(aid: str, receivers: str, f0: int | None = None, f1: int | None = None):
        rows = [{"receiver": t, **W.receiver(aid, t, f0, f1, None)["metrics"]} for t in ints(receivers) or []]
        return Response(pd.DataFrame(rows).round(3).to_csv(index=False), media_type="text/csv",
                        headers={"Content-Disposition": "attachment; filename=route_metrics.csv"})

    @app.get("/api/analyses/{aid}/export/field.csv")
    def export_field(aid: str):
        df = W.field_df(aid)
        if df is None:
            raise ValueError("calibrate the field first")
        return Response(df.to_csv(index=False), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=field_coords.csv"})

    @app.get("/api/analyses/{aid}/export/video")
    def export_video(aid: str, f0: int = 0, f1: int | None = None, receivers: str | None = None):
        m = W.analysis(aid)
        _, _, _, teams = W.team_state(aid)
        rx = ints(receivers) or []
        sig = hashlib.sha1(json.dumps(["overlay-v2", aid, f0, f1, sorted(rx), sorted(teams.items())]).encode()).hexdigest()[:10]
        out = W.p.cache / f"export_{sig}.mp4"
        if not out.exists() or out.stat().st_size < 100:
            viz.export_annotated_video(m["video"], W.tracks(aid), teams, str(out), rx, start_frame=f0, end_frame=f1)
        return FileResponse(out, media_type="video/mp4", filename=f"{Path(m['video']).stem}_annotated.mp4")

    if dist and Path(dist).exists():
        app.mount("/", StaticFiles(directory=str(dist), html=True), name="frontend")
    return app


app = create_app()
