CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS reconciliation_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  period TEXT NOT NULL,
  snapshot_cutoff TIMESTAMPTZ NOT NULL,
  summary JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS exception_items (
  id BIGSERIAL PRIMARY KEY,
  run_id UUID NOT NULL REFERENCES reconciliation_runs(id) ON DELETE CASCADE,
  issue_type TEXT NOT NULL,
  order_id TEXT NOT NULL DEFAULT '',
  payment_id TEXT NOT NULL DEFAULT '',
  amount NUMERIC(14,2) NOT NULL CHECK (amount >= 0),
  explanation TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS exception_items_run_type_idx ON exception_items(run_id, issue_type);

CREATE TABLE IF NOT EXISTS webhook_events (
  event_id TEXT PRIMARY KEY,
  gateway TEXT NOT NULL,
  event_type TEXT NOT NULL,
  payment_id TEXT,
  order_id TEXT,
  amount NUMERIC(14,2),
  event_created_at TIMESTAMPTZ,
  payload JSONB NOT NULL,
  signature_valid BOOLEAN NOT NULL,
  received_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS payment_ledger (
  payment_id TEXT PRIMARY KEY,
  gateway TEXT NOT NULL,
  order_id TEXT,
  amount NUMERIC(14,2),
  status TEXT NOT NULL,
  last_event_at TIMESTAMPTZ,
  source_event_id TEXT,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS gateway_payment_ledger (
  gateway TEXT NOT NULL,
  payment_id TEXT NOT NULL,
  order_id TEXT,
  amount NUMERIC(14,2),
  status TEXT NOT NULL CHECK (status IN ('captured','failed')),
  event_created_at TIMESTAMPTZ NOT NULL,
  source_event_id TEXT NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (gateway,payment_id)
);

CREATE TABLE IF NOT EXISTS gateway_refund_ledger (
  gateway TEXT NOT NULL,
  refund_id TEXT NOT NULL,
  payment_id TEXT NOT NULL,
  order_id TEXT,
  amount NUMERIC(14,2) NOT NULL CHECK (amount >= 0),
  status TEXT NOT NULL CHECK (status IN ('processed','failed')),
  event_created_at TIMESTAMPTZ NOT NULL,
  source_event_id TEXT NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (gateway,refund_id)
);
CREATE INDEX IF NOT EXISTS gateway_payment_ledger_order_idx ON gateway_payment_ledger(order_id);
CREATE INDEX IF NOT EXISTS gateway_refund_ledger_payment_idx ON gateway_refund_ledger(gateway,payment_id);
