-- RouteVision live-analysis jobs. Run with `supabase db push`. Users can read only their own jobs; every write goes through the
-- service role (the Modal worker) or the SECURITY DEFINER claim_job function, so quotas cannot be bypassed from the browser.
create type job_status as enum ('queued', 'processing', 'done', 'failed', 'cancelled');

create table public.jobs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  idempotency_key text not null,
  status job_status not null default 'queued',
  progress int not null default 0 check (progress between 0 and 100),
  video_key text not null,
  result_key text,
  error text,
  attempts int not null default 0 check (attempts <= 2),
  est_usd numeric(8,5) not null default 0,
  timings jsonb,
  created_at timestamptz not null default now(),
  expires_at timestamptz not null default now() + interval '24 hours',
  unique (user_id, idempotency_key)
);
create index jobs_user_created on public.jobs (user_id, created_at desc);
alter table public.jobs enable row level security;
create policy "own jobs are readable" on public.jobs for select using (auth.uid() = user_id);
-- no insert/update/delete policies: clients cannot write.

create table public.admins (user_id uuid primary key references auth.users(id) on delete cascade);
alter table public.admins enable row level security;   -- no policies: service role only

create or replace function public.claim_job(p_user uuid, p_idempotency_key text, p_video_key text, p_est_usd numeric)
returns jsonb language plpgsql security definer set search_path = public as $$
declare
  daily_limit int := coalesce(current_setting('app.daily_per_user', true)::int, 3);
  gpu_limit int := coalesce(current_setting('app.max_concurrent_gpu', true)::int, 1);
  budget numeric := coalesce(current_setting('app.monthly_budget_usd', true)::numeric, 5);
  existing public.jobs; today_count int; running int; spend numeric; is_admin boolean; new_id uuid;
begin
  perform pg_advisory_xact_lock(hashtext('claim_job'));            -- serialise so concurrent requests cannot overshoot a quota
  select * into existing from public.jobs where user_id = p_user and idempotency_key = p_idempotency_key;
  if found then return jsonb_build_object('allowed', true, 'created', false, 'job_id', existing.id, 'status', existing.status); end if;
  select exists(select 1 from public.admins where user_id = p_user) into is_admin;
  select coalesce(sum(est_usd), 0) into spend from public.jobs where created_at >= date_trunc('month', now()) and status <> 'cancelled';
  if spend + p_est_usd > budget * 0.9 then return jsonb_build_object('allowed', false, 'reason', 'The monthly compute budget for live analysis is used up.'); end if;
  select count(*) into running from public.jobs where status in ('queued', 'processing');
  if running >= gpu_limit then return jsonb_build_object('allowed', false, 'reason', 'The GPU worker is busy. Try again in a few minutes.'); end if;
  select count(*) into today_count from public.jobs where user_id = p_user and created_at >= now() - interval '24 hours';
  if not is_admin and today_count >= daily_limit then return jsonb_build_object('allowed', false, 'reason', 'Daily limit reached.'); end if;
  insert into public.jobs (user_id, idempotency_key, video_key, est_usd) values (p_user, p_idempotency_key, p_video_key, p_est_usd) returning id into new_id;
  return jsonb_build_object('allowed', true, 'created', true, 'job_id', new_id, 'status', 'queued');
end $$;
revoke all on function public.claim_job from public, anon, authenticated;   -- callable only with the service key

-- Deletes expired jobs and returns their object keys so the worker can delete the files; schedule with pg_cron or a daily call.
create or replace function public.purge_expired() returns setof text language sql security definer set search_path = public as $$
  with d as (delete from public.jobs where expires_at < now() returning video_key, result_key)
  select video_key from d union all select result_key from d where result_key is not null;
$$;
revoke all on function public.purge_expired from public, anon, authenticated;

-- User data deletion: removes the caller's job rows; the API then deletes their R2 objects under uploads/<uid>/ and results/<uid>/.
create or replace function public.delete_user_jobs(p_user uuid) returns int language sql security definer set search_path = public as $$
  with d as (delete from public.jobs where user_id = p_user returning 1) select count(*)::int from d;
$$;
revoke all on function public.delete_user_jobs from public, anon, authenticated;
