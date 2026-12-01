"""Compute cost estimates. Rates are ASSUMED list prices (USD per second) that must be checked against the provider's pricing page;
estimates are never actual billed usage. Record real timings from a benchmark run, then compare with the provider's usage page."""
from __future__ import annotations
import json, time
from dataclasses import asdict, dataclass
from pathlib import Path

ASSUMED_RATES_USD_PER_S = {"T4": 0.000164, "L4": 0.000222, "cpu_core": 0.0000131, "gib_mem": 0.00000222}   # verify at modal.com/pricing before relying on them

@dataclass
class JobCost:
    job_id: str; gpu: str; gpu_seconds: float; cpu_cores: float; mem_gib: float; wall_seconds: float; cold_start_s: float
    estimated_usd: float = 0.0
    basis: str = "estimated from assumed list prices; not a billed amount"

def estimate(job_id: str, gpu: str, gpu_seconds: float, wall_seconds: float, cold_start_s: float = 0.0, cpu_cores: float = 1.0, mem_gib: float = 8.0, rates: dict | None = None) -> JobCost:
    r = rates or ASSUMED_RATES_USD_PER_S
    usd = gpu_seconds * r.get(gpu, 0.0) + wall_seconds * (cpu_cores * r["cpu_core"] + mem_gib * r["gib_mem"])
    return JobCost(job_id, gpu, gpu_seconds, cpu_cores, mem_gib, wall_seconds, cold_start_s, round(usd, 5))

def append(path: str | Path, cost: JobCost) -> None:
    p = Path(path); p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a") as f:
        f.write(json.dumps({**asdict(cost), "t": time.time()}) + "\n")

def month_estimate(path: str | Path, month: str) -> float:
    """Sum of estimated spend for a YYYY-MM month from the local ledger (estimates, not billing data)."""
    p = Path(path)
    if not p.exists():
        return 0.0
    tot = 0.0
    for line in p.read_text().splitlines():
        r = json.loads(line)
        if time.strftime("%Y-%m", time.gmtime(r["t"])) == month:
            tot += r["estimated_usd"]
    return round(tot, 5)
