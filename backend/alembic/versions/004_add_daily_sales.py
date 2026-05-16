"""Add daily_sales table for historical actual sales.

Revision ID: 004
Revises: 003
Create Date: 2026-05-10

daily_sales stores the per-day, per-store-item unit sales used by:
  - GET /api/v1/forecasts/actuals  (override panel context)
  - Accuracy comparison (override_mape vs model_mape)
  - Agent monitoring (drift detection on actuals)
"""

from alembic import op

revision = "004"
down_revision = "003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS daily_sales (
            id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            sale_date   DATE        NOT NULL,
            store_id    VARCHAR(20) NOT NULL,
            item_id     VARCHAR(50) NOT NULL,
            units_sold  FLOAT       NOT NULL,
            created_at  TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_daily_sales_lookup
        ON daily_sales (store_id, item_id, sale_date)
    """)
    op.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_daily_sales_unique
        ON daily_sales (store_id, item_id, sale_date)
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS daily_sales")
