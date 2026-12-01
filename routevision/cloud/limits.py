"""Configurable limits, per-user and global quotas, and idempotency keys for live analysis jobs.
Everything is a pure function so it can be tested without a database; the Supabase migration enforces the same rules server-side."""
from __future__ import annotations
import hashlib, json, os
from dataclasses import dataclass

def _f(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        raise ValueError(f"{name} must be a number")

@dataclass(frozen=True)
class Limits:
    max_duration_s: float = 20.0
    max_bytes: int = 100 * 1024 * 1024
    max_height: int = 1080
    max_width: int = 1920
    max_fps: float = 61.0
    daily_per_user: int = 3
    max_concurrent_gpu: int = 1
    retention_hours: int = 24
    monthly_budget_usd: float = 5.0
    budget_reserve_fraction: float = 0.10   # keep 10% of the budget unspent as a safety margin

    @classmethod
    def from_env(cls) -> "Limits":
        return cls(max_duration_s=_f("RV_MAX_DURATION_S", 20), max_bytes=int(_f("RV_MAX_BYTES", 100 * 1024 * 1024)), max_height=int(_f("RV_MAX_HEIGHT", 1080)),
                   max_width=int(_f("RV_MAX_WIDTH", 1920)), max_fps=_f("RV_MAX_FPS", 61), daily_per_user=int(_f("RV_DAILY_PER_USER", 3)),
                   max_concurrent_gpu=int(_f("RV_MAX_CONCURRENT_GPU", 1)), retention_hours=int(_f("RV_RETENTION_HOURS", 24)),
                   monthly_budget_usd=_f("RV_MONTHLY_BUDGET_USD", 5), budget_reserve_fraction=_f("RV_BUDGET_RESERVE", 0.10))

@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str = ""
    fallback: str = ""   # where to send the user when live analysis is refused

DEMO = "Live analysis is unavailable right now. The interactive demo shows a complete analysis."

def decide(limits: Limits, *, jobs_today: int, running_gpu_jobs: int, month_spend_usd: float, est_job_usd: float, is_admin: bool = False, budget_admin_override: bool = False) -> Decision:
    """Order matters: budget first (global), then concurrency (global), then the per-user daily limit."""
    cap = limits.monthly_budget_usd * (1 - limits.budget_reserve_fraction)
    if not (is_admin and budget_admin_override) and month_spend_usd + est_job_usd > cap:
        return Decision(False, "The monthly compute budget for live analysis is used up.", DEMO)
    if running_gpu_jobs >= limits.max_concurrent_gpu:
        return Decision(False, "The GPU worker is busy. Try again in a few minutes.", DEMO)
    if not is_admin and jobs_today >= limits.daily_per_user:
        return Decision(False, f"Daily limit of {limits.daily_per_user} analyses reached.", DEMO)
    return Decision(True)

def idempotency_key(user_id: str, video_sha256: str, params: dict) -> str:
    """Same user, same bytes, same settings -> same key, so a retry or double click never starts a second GPU job."""
    blob = json.dumps({"u": user_id, "v": video_sha256, "p": params}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()
