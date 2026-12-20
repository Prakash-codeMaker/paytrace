CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS reconciliation_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  period TEXT NOT NULL,
  snapshot_cutoff TIMESTAMPTZ NOT NULL,
  summary JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS reconciliation_runs_period_created_idx
  ON reconciliation_runs (period, created_at DESC);

CREATE TABLE IF NOT EXISTS exception_items (
  id BIGSERIAL PRIMARY KEY,
  run_id UUID NOT NULL REFERENCES reconciliation_runs(id) ON DELETE CASCADE,
  issue_type TEXT NOT NULL,
  order_id TEXT NOT NULL DEFAULT '',
  payment_id TEXT NOT NULL DEFAULT '',
  amount NUMERIC(18,2) NOT NULL,
  explanation TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS exception_items_run_type_idx
  ON exception_items (run_id, issue_type);

CREATE TABLE IF NOT EXISTS webhook_events (
  event_id TEXT PRIMARY KEY,
  gateway TEXT NOT NULL,
  event_type TEXT NOT NULL,
  payment_id TEXT,
  refund_id TEXT,
  payload JSONB NOT NULL,
  signature_verified BOOLEAN NOT NULL DEFAULT FALSE,
  event_created_at TIMESTAMPTZ NOT NULL,
  received_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS webhook_events_received_idx
  ON webhook_events (received_at DESC);

CREATE TABLE IF NOT EXISTS gateway_payment_ledger (
  gateway TEXT NOT NULL,
  payment_id TEXT NOT NULL,
  order_id TEXT,
  status TEXT NOT NULL,
  amount_minor BIGINT,
  currency TEXT,
  event_created_at TIMESTAMPTZ NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (gateway, payment_id)
);

CREATE TABLE IF NOT EXISTS gateway_refund_ledger (
  gateway TEXT NOT NULL,
  refund_id TEXT NOT NULL,
  payment_id TEXT,
  status TEXT NOT NULL,
  amount_minor BIGINT,
  currency TEXT,
  event_created_at TIMESTAMPTZ NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (gateway, refund_id)
);
