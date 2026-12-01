"""Benchmark T4 vs L4 end to end on the same clip. Run: modal run scripts/benchmark_modal.py --clip path/to/clip.mp4
Needs the weights volume populated (docs/DEPLOYMENT.md). Without SUPABASE_URL set in the Modal secret, status reports are skipped. `clip` must be a presigned GET URL and a matching presigned PUT URL must replace the `.out` placeholder below. NOT YET RUN: no Modal account was available."""
import sys, time
sys.path.insert(0, "deploy")
import modal
import modal_app as m

@m.app.local_entrypoint()
def main(clip: str, repeats: int = 3):
    import json, pathlib
    from routevision.cloud.costs import estimate
    rows = []
    for name, fn in (("T4", m.analyze_t4), ("L4", m.analyze_l4)):
        for i in range(repeats):
            t = time.time()
            # a real run needs presigned URLs; pass file:// style URLs through a tiny local server or R2 presigned URLs here
            res = fn.remote({"id": f"bench-{name}-{i}", "video_url": clip, "result_url": clip + ".out", "imgsz": 1280})
            wall = time.time() - t
            c = estimate(f"bench-{name}-{i}", name, res["total_s"], wall)
            rows.append({"gpu": name, "run": i, "wall_s": round(wall, 1), **res, "estimated_usd": c.estimated_usd})
    pathlib.Path("results/research").mkdir(parents=True, exist_ok=True)
    pathlib.Path("results/research/gpu_benchmark.json").write_text(json.dumps(rows, indent=2))
    print(json.dumps(rows, indent=2))
