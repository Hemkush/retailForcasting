"""Add model_registry and model_forecasts tables.

Revision ID: 002
Revises: (set to your 001 revision ID if one exists)
Create Date: 2026-05-03

Uses IF NOT EXISTS so the migration is safe to run even when the tables were
created manually during early development.
"""

from alembic import op

revision = "002"
down_revision = "acf3f17fdcc7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS model_registry (
            id                UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            model_name        VARCHAR(100) NOT NULL,
            version           VARCHAR(50)  NOT NULL,
            is_champion       BOOLEAN      DEFAULT FALSE,
            mape              FLOAT,
            rmse              FLOAT,
            interval_coverage FLOAT,
            training_mode     VARCHAR(50),
            promoted_at       TIMESTAMPTZ,
            run_id            VARCHAR(100),
            created_at        TIMESTAMPTZ  DEFAULT NOW()
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS model_forecasts (
            id            UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            store_id      VARCHAR(20)  NOT NULL,
            item_id       VARCHAR(50)  NOT NULL,
            forecast_date DATE         NOT NULL,
            forecast      FLOAT        NOT NULL,
            lower_80      FLOAT        NOT NULL,
            upper_80      FLOAT        NOT NULL,
            model_name    VARCHAR(100) NOT NULL,
            created_at    TIMESTAMPTZ  DEFAULT NOW(),
            UNIQUE (store_id, item_id, forecast_date, model_name)
        )
    """)

    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_model_forecasts_lookup
        ON model_forecasts (store_id, item_id, forecast_date)
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS model_forecasts")
    op.execute("DROP TABLE IF EXISTS model_registry")
