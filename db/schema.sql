-- ============================================================================
-- Banco Copilot — Schema do banco de dados (PostgreSQL)
-- ============================================================================
-- Executado automaticamente pelo container do Postgres via /docker-entrypoint-initdb.d.
-- Idempotente: pode ser reaplicado em ambiente limpo.
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS customers (
    id                   SERIAL PRIMARY KEY,
    document             VARCHAR(20)  NOT NULL,
    name                 VARCHAR(160) NOT NULL,
    segment              VARCHAR(20)  NOT NULL CHECK (segment IN ('agro','corporate','pme','varejo')),
    relationship_manager VARCHAR(120) NOT NULL,
    city                 VARCHAR(120) NOT NULL,
    state                CHAR(2)      NOT NULL,
    annual_revenue       NUMERIC(16,2) NOT NULL DEFAULT 0,
    created_at           TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS credit_operations (
    id                 SERIAL PRIMARY KEY,
    customer_id        INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    product            VARCHAR(120) NOT NULL,
    contracted_amount  NUMERIC(16,2) NOT NULL,
    outstanding_balance NUMERIC(16,2) NOT NULL,
    interest_rate      NUMERIC(6,2)  NOT NULL,
    status             VARCHAR(20)   NOT NULL CHECK (status IN ('ativa','liquidada','inadimplente','renegociada')),
    disbursement_date  DATE NOT NULL,
    maturity_date      DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS risk_analysis (
    id                     SERIAL PRIMARY KEY,
    customer_id            INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    rating                 VARCHAR(2) NOT NULL CHECK (rating IN ('AA','A','B','C','D','E')),
    probability_of_default NUMERIC(6,4) NOT NULL,
    exposure_at_default    NUMERIC(16,2) NOT NULL,
    loss_given_default     NUMERIC(6,4) NOT NULL,
    analysis_date          DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS overdue_installments (
    id           SERIAL PRIMARY KEY,
    operation_id INTEGER NOT NULL REFERENCES credit_operations(id) ON DELETE CASCADE,
    customer_id  INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    due_date     DATE NOT NULL,
    amount       NUMERIC(16,2) NOT NULL,
    days_overdue INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS contracts (
    id           SERIAL PRIMARY KEY,
    operation_id INTEGER NOT NULL REFERENCES credit_operations(id) ON DELETE CASCADE,
    customer_id  INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    contract_code VARCHAR(40) NOT NULL,
    signed_at    DATE NOT NULL,
    document_url VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS interaction_history (
    id          SERIAL PRIMARY KEY,
    thread_id   VARCHAR(120),
    customer_id INTEGER REFERENCES customers(id) ON DELETE SET NULL,
    channel     VARCHAR(40) NOT NULL,
    question    TEXT NOT NULL,
    answer      TEXT,
    intent      VARCHAR(40),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS report_approvals (
    id             VARCHAR(36) PRIMARY KEY,
    thread_id      VARCHAR(120),
    question       TEXT NOT NULL,
    report         TEXT NOT NULL,
    intent         VARCHAR(40),
    status         VARCHAR(20) NOT NULL DEFAULT 'pending'
                       CHECK (status IN ('pending', 'approved', 'rejected')),
    reviewer       VARCHAR(120),
    reviewer_notes TEXT,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    reviewed_at    TIMESTAMPTZ
);

-- Índices para as consultas mais frequentes do copilot.
CREATE INDEX IF NOT EXISTS idx_credit_ops_customer    ON credit_operations(customer_id);
CREATE INDEX IF NOT EXISTS idx_credit_ops_status      ON credit_operations(status);
CREATE INDEX IF NOT EXISTS idx_overdue_customer       ON overdue_installments(customer_id);
CREATE INDEX IF NOT EXISTS idx_overdue_days           ON overdue_installments(days_overdue);
CREATE INDEX IF NOT EXISTS idx_risk_customer          ON risk_analysis(customer_id);
CREATE INDEX IF NOT EXISTS idx_customers_segment      ON customers(segment);
CREATE INDEX IF NOT EXISTS idx_interaction_thread     ON interaction_history(thread_id);
CREATE INDEX IF NOT EXISTS idx_approvals_status       ON report_approvals(status);
CREATE INDEX IF NOT EXISTS idx_approvals_thread       ON report_approvals(thread_id);
