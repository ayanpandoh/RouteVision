# Deployment, cost and security

**Status (30 Nov 2026): built and tested locally, not deployed.** The development environment has no Modal, Vercel, Supabase or Cloudflare accounts or CLIs, no git (the Xcode licence is unsigned) and no GPU. No cloud service was contacted, there is no GPU benchmark and there is no public URL.

Built and tested here (`tests/test_cloud.py`, `frontend/src/__tests__/live.test.tsx`; 242 backend and 33 frontend tests pass): limits and quotas, upload validation, idempotency keys, rate limiter, R2 key ownership and presigned-URL generation (offline signing), cost ledger, the live-upload page (sign-in, advisory checks, hashing, direct upload, job recovery, overlay viewer, data deletion), the demo-only fallbacks ("live analysis not connected", "analysis API not connected").
Written but never run against the real services: the Modal worker and HTTP API (`deploy/modal_app.py`), the Supabase schema and quota function (`deploy/supabase/migrations/0001_jobs.sql`), the benchmark script, `frontend/vercel.json`. Expect small fixes (Modal and Supabase APIs change; Supabase projects may sign JWTs asymmetrically, which needs `jwt` verification via the project's JWKS instead of `SUPABASE_JWT_SECRET`).

## 1. Audit
- Frontend: React 19, TypeScript, Vite, Tailwind v4, hash routing. It builds to a static `frontend/dist` and fits Vercel Hobby unchanged. Backend: FastAPI (`api/`) over `routevision/`.
- Local-filesystem coupling: `data/videos`, `data/cache` (tracks, calibrations, links), `models/`, `data/processed/nfl`. The FastAPI workspace is a single-user local tool and cannot be hosted as-is on serverless hosting; live mode uses the Modal worker instead.
- Localhost: only dev defaults (Vite proxy to `127.0.0.1:8000`, `scripts/serve.sh`); production URLs come from `VITE_*` variables.
- GPU: `routevision/device.py` already prefers CUDA, then MPS, then CPU. No CUDA-only code.
- Auth, storage, database: none existed. The only persistence is local files.
- Models: `models/player_best.pt` (18 MB), route models `models/routes` (36 MB; joblib, loaded only from trusted local files). Both are git-ignored.

## 2. Architecture
| Piece | Role | Cost |
|---|---|---|
| Vercel Hobby | static frontend incl. the **demo** | $0 (Hobby is non-commercial; fine for a portfolio) |
| Modal | `submit` endpoint (CPU) + GPU worker (T4 or L4), zero minimum containers | Starter includes monthly credit; **GPU unbenchmarked** |
| Supabase Free | auth, `jobs` table, quota function, RLS | $0 (project pauses after inactivity) |
| Cloudflare R2 | private uploads and result JSON, presigned URLs, lifecycle expiry | $0 under the free tier |

**Demo mode is independent of all of the above:** the welcome page and its demos read static files under `frontend/public/demo` and need no API, database or GPU. The Film Room and Route Lab (`#/workspace/*`) need the FastAPI backend and do **not** work on a static host yet (to do: a friendly "live analysis not connected" state, and a static-data version of the Route Lab demo tab, which already reads static JSON).

## 3. Footage and data
Decision (project owner): the demo clips (NFL/NBC broadcast footage and third-party YouTube cutups of NFL film) are deployed with a visible link to each source, as a non-commercial personal portfolio project. They are not Creative Commons and no redistribution licence is asserted; a rights holder could still ask for removal, and removal should be quick (delete the files under `frontend/public/demo/**` and redeploy). Source links are in `data/videos/ATTRIBUTION.md` and on the pages. The Big Data Bowl trajectories are private competition data: the deployed bundle contains only aggregates (percentile bands, counts), never raw trajectories or player IDs, and `models/routes/models.joblib` (training exemplars) must not be published.

## 4. Licences to review before going public
- **Ultralytics YOLO11 is AGPL-3.0.** Serving it over a network requires offering the complete corresponding source of the deployed service under AGPL-3.0, or buying an Ultralytics Enterprise licence. A public GitHub repo with an AGPL-compatible licence covers a portfolio; confirm this yourself.
- Detector training data: Roboflow Universe export, CC BY 4.0 (attribute). Wikimedia clip: CC BY-SA 4.0. Players are not identified by name from tracks.

## 5. Limits and cost control
All limits are environment variables (`.env.example`): 20 s, 100 MB, 1080p, 3 analyses per user per day, 1 concurrent GPU job, 24 h raw retention, $5 monthly budget with a 10% reserve. They are enforced twice: `routevision/cloud/limits.py` (tested) and the SQL function `claim_job` (serialised with an advisory lock; budget, concurrency, daily limit, idempotency). When refused, the response points to the demo. Budget alerts are notifications, not hard caps; set provider spend limits in the Modal and Cloudflare dashboards as well, and treat `est_usd` as an estimate, never as billing.

## 6. Cost model (assumptions, not measurements)
`routevision/cloud/costs.py` uses assumed list prices (T4 $0.000164/s, L4 $0.000222/s, CPU and memory rates) that **must be checked at modal.com/pricing**. Illustrative only: a 10 s, 30 fps clip tracked at 1280 px took roughly 15 s on Apple MPS locally; on a T4 expect tens of seconds plus a model-load cold start. Run `modal run scripts/benchmark_modal.py --clip <url>` to get real cold-start, model-load, tracking and GPU-memory numbers on T4 and L4 and choose the cheaper end to end. Do not change image size, frame skipping or FP16 without re-measuring small-player detection, identity persistence and route reconstruction against the current benchmark.

## 7. Setup commands
```bash
# Accounts (free): GitHub, Vercel, Modal, Supabase, Cloudflare. Then:
pip install modal && modal setup
modal volume put routevision-models models/player_best.pt /player_best.pt
modal secret create routevision-prod SUPABASE_URL=... SUPABASE_SERVICE_KEY=... SUPABASE_JWT_SECRET=... RV_MONTHLY_BUDGET_USD=5
supabase link --project-ref YOUR_REF && supabase db push        # applies deploy/supabase/migrations
npx wrangler r2 bucket create routevision-private
npx wrangler r2 bucket cors set routevision-private --file deploy/r2-cors.json
npx wrangler r2 bucket lifecycle add routevision-private raw-uploads uploads/ --expire-days 1
npx wrangler r2 bucket lifecycle add routevision-private results results/ --expire-days 7
modal run scripts/benchmark_modal.py --clip <presigned-url>      # pick T4 or L4, set GPU_FN in deploy/modal_app.py
modal deploy deploy/modal_app.py
cd frontend && npx vercel --prod                                 # set VITE_* variables from .env.example first
```
Local development is unchanged: `.venv/bin/uvicorn api.main:app --port 8000` and `npm --prefix frontend run dev`.

## 8. Security checklist
Implemented and tested locally: server-side validation (file signature, decode, size, duration, resolution, frame rate, codec), idempotency keys, quota logic, best-effort rate limiting, per-user storage keys with ownership checks, signed content-length on uploads, RLS (users read only their own jobs, no client write policies), `claim_job` and `delete_user_jobs` not callable by clients, generic user-facing error text.
Implemented in `deploy/modal_app.py` but not run: JWT verification, CORS restricted to `RV_ALLOWED_ORIGINS`, presign/submit/result/delete endpoints, GPU worker revalidation of the downloaded file, 5-minute timeout, no retries.
Still manual: provider-side spending limits (Modal, Cloudflare), WAF/IP rate rules, R2 lifecycle rules and CORS (commands in section 7), pg_cron schedule for `purge_expired()` (it returns keys; delete those objects from R2), Supabase email/redirect settings. Secrets live only in Modal, Vercel and Supabase settings, never in the repository.
