"""initial menu tables

创建两张表：menu_analysis_result 和 standard_menu_item。

Revision ID: 0001
Revises:
Create Date: 2026-05-30
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 价格类型枚举
    price_type_enum = postgresql.ENUM(
        "fixed", "per_unit", "range", "market", name="price_type_enum"
    )
    price_type_enum.create(op.get_bind(), checkfirst=True)

    # 分析结果表（先建，因为菜品表外键指向它）
    op.create_table(
        "menu_analysis_result",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("store_name", sa.String(length=256), nullable=True),
        sa.Column("store_positioning", sa.String(length=256), nullable=True),
        sa.Column("city", sa.String(length=128), nullable=True),
        sa.Column("target_avg_price", sa.Float(), nullable=True),
        sa.Column("recognition_rate", sa.Float(), nullable=False),
        sa.Column("passed_quality_gate", sa.Boolean(), nullable=False),
        sa.Column("rule_metrics", postgresql.JSONB(), nullable=True),
        sa.Column("llm_analysis", postgresql.JSONB(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("missing_info", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    # 标准化菜单中间表
    op.create_table(
        "standard_menu_item",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("analysis_id", sa.Integer(), nullable=True),
        sa.Column("category", sa.String(length=128), nullable=True),
        sa.Column("name", sa.String(length=256), nullable=False),
        sa.Column("spec", sa.String(length=128), nullable=True),
        sa.Column("price", sa.Float(), nullable=True),
        sa.Column(
            "price_type",
            postgresql.ENUM(
                "fixed", "per_unit", "range", "market",
                name="price_type_enum", create_type=False,
            ),
            nullable=False,
        ),
        sa.Column("page_no", sa.Integer(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["analysis_id"], ["menu_analysis_result.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_standard_menu_item_analysis_id",
        "standard_menu_item",
        ["analysis_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_standard_menu_item_analysis_id", table_name="standard_menu_item")
    op.drop_table("standard_menu_item")
    op.drop_table("menu_analysis_result")
    postgresql.ENUM(name="price_type_enum").drop(op.get_bind(), checkfirst=True)
