"""Initial schema — core tables.

Revision ID: acf3f17fdcc7
Revises: None
Create Date: 2026-05-03

All statements use IF NOT EXISTS so this is safe to run against a database
that was set up manually before migrations were introduced.
"""

from alembic import op

revision = "acf3f17fdcc7"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id               UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            email            VARCHAR(255) UNIQUE NOT NULL,
            hashed_password  VARCHAR(255) NOT NULL,
            role             VARCHAR(20)  NOT NULL CHECK (role IN ('PLANNER','ANALYST')),
            is_active        BOOLEAN      DEFAULT TRUE,
            created_at       TIMESTAMPTZ  DEFAULT NOW()
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS agent_decisions (
            id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            timestamp           TIMESTAMPTZ DEFAULT NOW(),
            node                VARCHAR(50) NOT NULL,
            input_context       JSONB       NOT NULL,
            decision            VARCHAR(100) NOT NULL,
            rationale           TEXT,
            root_cause          VARCHAR(50),
            outcome             VARCHAR(50),
            mape_before         FLOAT,
            mape_after          FLOAT,
            openai_tokens_used  INTEGER,
            run_id              VARCHAR(100)
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS human_review_queue (
            id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            created_at          TIMESTAMPTZ DEFAULT NOW(),
            alert_type          VARCHAR(50) NOT NULL,
            agent_recommendation TEXT       NOT NULL,
            context             JSONB       NOT NULL,
            status              VARCHAR(20) DEFAULT 'PENDING'
                                    CHECK (status IN ('PENDING','APPROVED','REJECTED')),
            reviewed_by         UUID        REFERENCES users(id),
            reviewed_at         TIMESTAMPTZ,
            reviewer_notes      TEXT,
            decision_id         UUID        REFERENCES agent_decisions(id)
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS forecast_overrides (
            id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            created_at      TIMESTAMPTZ DEFAULT NOW(),
            item_id         VARCHAR(50) NOT NULL,
            store_id        VARCHAR(20) NOT NULL,
            override_date   DATE        NOT NULL,
            model_forecast  FLOAT       NOT NULL,
            override_value  FLOAT       NOT NULL,
            reason          VARCHAR(50) NOT NULL,
            notes           TEXT,
            created_by      UUID        REFERENCES users(id),
            actual_value    FLOAT,
            override_mape   FLOAT,
            model_mape      FLOAT
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS circuit_breaker_state (
            id                   UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            updated_at           TIMESTAMPTZ DEFAULT NOW(),
            consecutive_failures INTEGER     DEFAULT 0,
            is_open              BOOLEAN     DEFAULT FALSE,
            last_failure_reason  TEXT
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS drift_alerts (
            id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            created_at          TIMESTAMPTZ DEFAULT NOW(),
            store_id            VARCHAR(20),
            item_id             VARCHAR(50),
            drift_type          VARCHAR(30) NOT NULL,
            psi_score           FLOAT,
            severity            VARCHAR(10) CHECK (severity IN ('LOW','MEDIUM','HIGH')),
            resolved            BOOLEAN     DEFAULT FALSE,
            resolved_at         TIMESTAMPTZ,
            agent_decision_id   UUID        REFERENCES agent_decisions(id)
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS drift_alerts")
    op.execute("DROP TABLE IF EXISTS forecast_overrides")
    op.execute("DROP TABLE IF EXISTS human_review_queue")
    op.execute("DROP TABLE IF EXISTS circuit_breaker_state")
    op.execute("DROP TABLE IF EXISTS agent_decisions")
    op.execute("DROP TABLE IF EXISTS users")
