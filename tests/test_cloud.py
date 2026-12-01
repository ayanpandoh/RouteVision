import cv2, numpy as np, pytest
from routevision.cloud import costs
from routevision.cloud.limits import Limits, decide, idempotency_key
from routevision.cloud.validate import ValidationError, validate

def _video(path, w=320, h=180, fps=10, n=30):
    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    for i in range(n):
        vw.write(np.full((h, w, 3), i * 5 % 255, np.uint8))
    vw.release(); return path

def test_limits_from_env_and_decisions(monkeypatch):
    monkeypatch.setenv("RV_DAILY_PER_USER", "2"); monkeypatch.setenv("RV_MONTHLY_BUDGET_USD", "5")
    L = Limits.from_env(); assert L.daily_per_user == 2
    ok = decide(L, jobs_today=1, running_gpu_jobs=0, month_spend_usd=1.0, est_job_usd=0.05); assert ok.allowed
    assert not decide(L, jobs_today=2, running_gpu_jobs=0, month_spend_usd=0, est_job_usd=0.05).allowed
    assert not decide(L, jobs_today=0, running_gpu_jobs=1, month_spend_usd=0, est_job_usd=0.05).allowed
    d = decide(L, jobs_today=0, running_gpu_jobs=0, month_spend_usd=4.5, est_job_usd=0.05)   # 4.5 + 0.05 > 90% of 5
    assert not d.allowed and "demo" in d.fallback.lower()
    assert decide(L, jobs_today=9, running_gpu_jobs=0, month_spend_usd=0, est_job_usd=0.05, is_admin=True).allowed
    assert not decide(L, jobs_today=0, running_gpu_jobs=0, month_spend_usd=4.5, est_job_usd=0.05, is_admin=True).allowed   # admin does not bypass the budget unless explicitly overridden

def test_bad_env_value_rejected(monkeypatch):
    monkeypatch.setenv("RV_MAX_DURATION_S", "abc")
    with pytest.raises(ValueError): Limits.from_env()

def test_idempotency_key_stable_and_distinct():
    a = idempotency_key("u1", "abc", {"imgsz": 1280}); assert a == idempotency_key("u1", "abc", {"imgsz": 1280})
    assert a != idempotency_key("u2", "abc", {"imgsz": 1280}) and a != idempotency_key("u1", "abd", {"imgsz": 1280}) and a != idempotency_key("u1", "abc", {"imgsz": 640})

def test_validation_accepts_and_rejects(tmp_path):
    L = Limits(max_duration_s=5, max_height=240, max_width=400)
    good = _video(tmp_path / "ok.mp4"); assert validate(good, L).width == 320
    with pytest.raises(ValidationError, match="longer"): validate(_video(tmp_path / "long.mp4", n=100), L)
    with pytest.raises(ValidationError, match="resolution"): validate(_video(tmp_path / "big.mp4", w=640, h=480), L)
    junk = tmp_path / "x.mp4"; junk.write_bytes(b"not a video at all" * 10)
    with pytest.raises(ValidationError, match="container"): validate(junk, L)
    with pytest.raises(ValidationError, match="larger"): validate(good, Limits(max_bytes=10))

def test_cost_estimate_is_labelled_and_summed(tmp_path):
    c = costs.estimate("j1", "T4", gpu_seconds=30, wall_seconds=40, cold_start_s=8); assert 0.004 < c.estimated_usd < 0.01 and "not a billed" in c.basis
    led = tmp_path / "ledger.jsonl"; costs.append(led, c); costs.append(led, c)
    import time; assert costs.month_estimate(led, time.strftime("%Y-%m", time.gmtime())) == pytest.approx(2 * c.estimated_usd, abs=1e-4)

from routevision.cloud import storage
from routevision.cloud.ratelimit import RateLimiter
UID = "123e4567-e89b-12d3-a456-426614174000"; OTHER = "223e4567-e89b-12d3-a456-426614174000"; SHA = "a" * 64

def test_storage_keys_and_ownership():
    k = storage.upload_key(UID, SHA); assert k == f"uploads/{UID}/{SHA}.mp4" and storage.owns(UID, k) and not storage.owns(OTHER, k)
    assert not storage.owns(UID, f"uploads/{UID}/../{OTHER}/x.mp4")
    for bad in (("../x", SHA), (UID, "nothex")):
        with pytest.raises(ValueError): storage.upload_key(*bad)
    assert storage.result_key(UID, OTHER).startswith("results/")

def test_presigned_urls_offline():
    s3 = storage.client({"R2_ACCOUNT_ID": "acct", "R2_ACCESS_KEY_ID": "k", "R2_SECRET_ACCESS_KEY": "s"})
    L = Limits(); url = storage.presign_put(s3, "bkt", storage.upload_key(UID, SHA), 5_000_000, L)
    assert "X-Amz-Expires=600" in url and "content-length" in url.lower() and "acct.r2.cloudflarestorage.com" in url
    with pytest.raises(ValueError): storage.presign_put(s3, "bkt", "k", L.max_bytes + 1, L)
    with pytest.raises(ValueError): storage.presign_put(s3, "bkt", "k", 0, L)

def test_rate_limiter_window():
    t = [0.0]; r = RateLimiter(2, 10, clock=lambda: t[0])
    assert r.allow("a") and r.allow("a") and not r.allow("a") and r.allow("b")
    t[0] = 11; assert r.allow("a")
