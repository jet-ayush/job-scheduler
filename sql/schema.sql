CREATE EXTENSION IF NOT EXISTS pgcrypto;

DO $$ BEGIN
  CREATE TYPE job_status AS ENUM ('scheduled', 'queued', 'running', 'completed', 'failed', 'dead', 'cancelled');
EXCEPTION
  WHEN duplicate_object THEN null;
END $$;

CREATE TABLE IF NOT EXISTS jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  kind TEXT NOT NULL,
  queue TEXT NOT NULL DEFAULT 'default',
  payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  priority INTEGER NOT NULL DEFAULT 5 CHECK (priority BETWEEN 0 AND 9),
  status job_status NOT NULL DEFAULT 'scheduled',
  run_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  max_attempts INTEGER NOT NULL DEFAULT 3 CHECK (max_attempts > 0),
  attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
  locked_by TEXT,
  locked_at TIMESTAMPTZ,
  last_error TEXT,
  result JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS job_attempts (
  id BIGSERIAL PRIMARY KEY,
  job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  worker_id TEXT NOT NULL,
  attempt_number INTEGER NOT NULL,
  started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at TIMESTAMPTZ,
  success BOOLEAN,
  error TEXT
);

CREATE INDEX IF NOT EXISTS idx_jobs_due ON jobs (run_at, priority) WHERE status = 'scheduled';
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs (status, updated_at);
CREATE INDEX IF NOT EXISTS idx_job_attempts_job_id ON job_attempts (job_id);
