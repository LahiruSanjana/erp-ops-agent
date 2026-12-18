CREATE TABLE IF NOT EXISTS work_orders(
    wo_id TEXT PRIMARY KEY,
    site_code TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('OPEN', 'IN_PROGRESS', 'WAITING_PARTS', 'CLOSED')),
    priority TEXT NOT NULL CHECK (priority IN ('P1_CRITICAL', 'P2_HIGH', 'P3_ROUTINE')),
    sla_deadline TIMESTAMP NOT NULL,
    assigned_tech_id TEXT
);

CREATE INDEX IF NOT EXISTS idx_work_orders_site_status ON work_orders(site_code, status);
CREATE INDEX IF NOT EXISTS idx_work_orders_sla ON work_orders(sla_deadline);  

CREATE TABLE IF NOT EXISTS inventory_items(
    sku TEXT PRIMARY KEY,
    part_name TEXT NOT NULL,
    qnt_on_hand INTEGER NOT NULL CHECK (qnt_on_hand >= 0),
    reorder_point INTEGER NOT NULL CHECK (reorder_point >= 0),
    unit_cost_usd NUMERIC(10, 2) NOT NULL CHECK (unit_cost_usd >= 0)
);

CREATE TABLE IF NOT EXISTS purchase_requisitions(
    pr_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    wo_id TEXT NOT NULL REFERENCES work_orders(wo_id) ON DELETE RESTRICT,
    sku TEXT NOT NULL REFERENCES inventory_items(sku) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0 AND quantity <= 500),
    total_cost_usd NUMERIC(12, 2) NOT NULL CHECK (total_cost_usd >= 0),
    status TEXT NOT NULL CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED')),
    idempotency_key TEXT NOT NULL UNIQUE,
    requested_by TEXT NOT NULL,
    approved_by TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit_logs(
    audit_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    thread_id TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    action_type TEXT NOT NULL CHECK (action_type IN ('READ', 'WRITE_PROPOSED', 'WRITE_APPROVED', 'WRITE_REJECTED', 'DENIED_RBAC')),
    args_json JSONB NOT NULL,
    before_state JSONB,
    after_state JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_thread_id ON audit_logs(thread_id);  
CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at ON audit_logs(created_at DESC);

CREATE OR REPLACE FUNCTION prevent_audit_log_mutation() RETURNS TRIGGER AS $$ BEGIN RAISE EXCEPTION 'audit_logs is append-only'; END; $$ LANGUAGE plpgsql;
CREATE TRIGGER trg_prevent_audit_log_mutation BEFORE UPDATE OR DELETE ON audit_logs FOR EACH ROW EXECUTE FUNCTION prevent_audit_log_mutation();