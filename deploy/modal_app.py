"""Modal deployment of the RouteVision inference worker. UNTESTED: Modal is not installed or authenticated in the development environment.
Run `modal deploy deploy/modal_app.py` after the setup steps in docs/DEPLOYMENT.md, and check names against your installed modal version
(`scaledown_window` and `fastapi_endpoint` are the current names; older releases used `container_idle_timeout` and `web_endpoint`).

Design: zero minimum containers, one container at a time, 5-minute hard timeout, 60 s scale-down. Weights live in a Modal Volume (never
baked into the image or retrained at start-up). The browser uploads straight to R2; this worker downloads by presigned URL, writes a compact
gzipped JSON back by presigned URL and reports status to Supabase with the service key held in a Modal Secret."""
import gzip, json, os, time
import modal

app = modal.App("routevision")
weights = modal.Volume.from_name("routevision-models", create_if_missing=True)   # upload once: modal volume put routevision-models models/player_best.pt /player_best.pt
image = (modal.Image.debian_slim(python_version="3.11")
         .apt_install("ffmpeg", "libgl1", "libglib2.0-0")
         .pip_install("torch==2.4.1", "torchvision==0.19.1", "ultralytics>=8.3", "lap>=0.5", "opencv-python-headless>=4.9", "numpy", "pandas", "scipy",
                      "scikit-learn", "joblib", "pyarrow", "imageio-ffmpeg", "httpx", "fastapi[standard]", "pyjwt")
         .add_local_python_source("routevision"))
secrets = [modal.Secret.from_name("routevision-prod")]   # SUPABASE_URL, SUPABASE_SERVICE_KEY, SUPABASE_JWT_SECRET, RV_* limits

def _report(job_id: str, **fields):
    import httpx
    if not os.environ.get("SUPABASE_URL"):
        return                                                       # benchmark runs have no database
    url, key = os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"]
    httpx.patch(f"{url}/rest/v1/jobs?id=eq.{job_id}", json=fields, headers={"apikey": key, "Authorization": f"Bearer {key}", "Prefer": "return=minimal"}, timeout=15)

def _analyze(job: dict, gpu_name: str) -> dict:
    """job: {id, video_url (presigned GET), result_url (presigned PUT), imgsz}. Returns timings. Detection settings are unchanged from local runs."""
    import httpx, tempfile, torch
    from routevision.cloud.limits import Limits
    from routevision.cloud.validate import validate
    from routevision.presets import PRESETS
    from routevision.tracking import run_tracking
    import pandas as pd
    t0 = time.time(); timings = {"gpu": gpu_name}
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "in.mp4")
        with httpx.stream("GET", job["video_url"], timeout=60) as r, open(src, "wb") as f:
            r.raise_for_status()
            for chunk in r.iter_bytes(1 << 20):
                f.write(chunk)
        pr = validate(src, Limits.from_env())                      # re-validate server-side; never trust the browser
        _report(job["id"], status="processing", progress=10)
        t1 = time.time()
        csv = run_tracking(src, "/models/player_best.pt", imgsz=job.get("imgsz", 1280), cfg={c.name: c for c in PRESETS.values()}["bot_gmc_sparse_buf90"])
        timings["tracking_s"] = time.time() - t1
        df = pd.read_csv(csv)
        out = {"fps": pr.fps, "n": pr.frames, "width": pr.width, "height": pr.height,
               "columns": ["frame", "id", "x1", "y1", "x2", "y2", "conf"], "tracks": df[["frame", "track_id", "x1", "y1", "x2", "y2", "conf"]].round(1).values.tolist()}
        body = gzip.compress(json.dumps(out, separators=(",", ":")).encode())
        httpx.put(job["result_url"], content=body, headers={"Content-Type": "application/json", "Content-Encoding": "gzip"}, timeout=60).raise_for_status()
    timings["total_s"] = time.time() - t0
    timings["gpu_mem_mib"] = round(torch.cuda.max_memory_allocated() / 2**20) if torch.cuda.is_available() else 0
    _report(job["id"], status="done", progress=100, timings=timings)
    return timings

def _guarded(job: dict, gpu_name: str) -> dict:
    try:
        return _analyze(job, gpu_name)
    except Exception as e:                                          # message is generic for the user; details stay in Modal logs
        _report(job["id"], status="failed", error="Analysis failed. Please try a different clip.")
        print("job failed", job.get("id"), repr(e))
        raise

common = dict(image=image, secrets=secrets, volumes={"/models": weights}, timeout=300, scaledown_window=60, max_containers=1, retries=0)

@app.function(gpu="T4", **common)
def analyze_t4(job: dict) -> dict:
    return _guarded(job, "T4")

@app.function(gpu="L4", **common)
def analyze_l4(job: dict) -> dict:
    return _guarded(job, "L4")

GPU_FN = analyze_t4     # switch to analyze_l4 only if scripts/benchmark_modal.py shows lower cost per analysis

@app.function(image=image, secrets=secrets, timeout=60, max_containers=2)
@modal.asgi_app()
def web():
    """Authenticated HTTP API: /presign, /submit, /result/{job_id}, /me (DELETE). CORS is restricted to RV_ALLOWED_ORIGINS."""
    import httpx, jwt
    from fastapi import Depends, FastAPI, Header, HTTPException
    from fastapi.middleware.cors import CORSMiddleware
    from pydantic import BaseModel, Field
    from routevision.cloud import storage
    from routevision.cloud.limits import Limits
    from routevision.cloud.ratelimit import RateLimiter

    limits = Limits.from_env(); bucket = os.environ.get("R2_BUCKET", "routevision-private")
    origins = [o.strip() for o in os.environ.get("RV_ALLOWED_ORIGINS", "").split(",") if o.strip()]
    api = FastAPI(title="RouteVision live API", docs_url=None, redoc_url=None, openapi_url=None)
    api.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST", "DELETE"], allow_headers=["authorization", "content-type"], max_age=600)
    burst = RateLimiter(20, 60)
    sb = lambda: (os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    hdr = lambda key: {"apikey": key, "Authorization": f"Bearer {key}"}

    def user(authorization: str = Header(default="")) -> str:
        try:
            claims = jwt.decode(authorization.removeprefix("Bearer "), os.environ["SUPABASE_JWT_SECRET"], algorithms=["HS256"], audience="authenticated")
        except Exception:
            raise HTTPException(401, "Sign in to run a live analysis.")
        if not burst.allow(claims["sub"]):
            raise HTTPException(429, "Too many requests. Wait a minute.")
        return claims["sub"]

    class PresignBody(BaseModel):
        sha256: str = Field(pattern=r"^[0-9a-f]{64}$"); size: int = Field(gt=0)

    @api.post("/presign")
    def presign(b: PresignBody, uid: str = Depends(user)):
        try:
            key = storage.upload_key(uid, b.sha256); s3 = storage.client()
            return {"video_key": key, "upload_url": storage.presign_put(s3, bucket, key, b.size, limits)}
        except ValueError as e:
            raise HTTPException(400, str(e))

    class SubmitBody(BaseModel):
        sha256: str = Field(pattern=r"^[0-9a-f]{64}$"); imgsz: int = Field(default=1280, ge=640, le=1280)

    @api.post("/submit")
    def submit(b: SubmitBody, uid: str = Depends(user)):
        from routevision.cloud.limits import idempotency_key
        url, key = sb(); vkey = storage.upload_key(uid, b.sha256)
        r = httpx.post(f"{url}/rest/v1/rpc/claim_job", json={"p_user": uid, "p_idempotency_key": idempotency_key(uid, b.sha256, {"imgsz": b.imgsz}), "p_video_key": vkey, "p_est_usd": 0.01}, headers=hdr(key), timeout=15)
        claim = r.json()
        if not claim.get("allowed"):
            return {"error": claim.get("reason", "Live analysis is unavailable."), "fallback": "demo"}
        if claim.get("created"):
            s3 = storage.client(); rk = storage.result_key(uid, claim["job_id"])
            httpx.patch(f"{url}/rest/v1/jobs?id=eq.{claim['job_id']}", json={"result_key": rk}, headers=hdr(key), timeout=15)
            GPU_FN.spawn({"id": claim["job_id"], "video_url": storage.presign_get(s3, bucket, vkey), "result_url": storage.presign_result_put(s3, bucket, rk), "imgsz": b.imgsz})
        return {"job_id": claim["job_id"], "status": claim.get("status", "queued")}

    @api.get("/result/{job_id}")
    def result(job_id: str, uid: str = Depends(user)):
        try:
            rk = storage.result_key(uid, job_id)
        except ValueError:
            raise HTTPException(400, "invalid job")
        url, key = sb()
        rows = httpx.get(f"{url}/rest/v1/jobs?id=eq.{job_id}&user_id=eq.{uid}&status=eq.done&select=id", headers=hdr(key), timeout=15).json()
        if not rows:
            raise HTTPException(404, "Result not ready.")
        return {"url": storage.presign_get(storage.client(), bucket, rk)}

    @api.delete("/me")
    def delete_me(uid: str = Depends(user)):
        url, key = sb()
        httpx.post(f"{url}/rest/v1/rpc/delete_user_jobs", json={"p_user": uid}, headers=hdr(key), timeout=15)
        return {"deleted_objects": storage.delete_user_objects(storage.client(), bucket, uid)}

    return api
