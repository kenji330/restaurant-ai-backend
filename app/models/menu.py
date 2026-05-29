"""
菜单分析相关的数据库表模型（对应设计文档 5.6 菜单分析智能体）。

两张表：
1. standard_menu_item   —— 标准化菜单中间表（每一行 = 一道菜）
2. menu_analysis_result —— 分析结果表（每一行 = 一次分析的完整结果）
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

# 可移植的 JSON 类型：在 PostgreSQL 上用高效的 JSONB，
# 在 SQLite（测试用）上自动降级为通用 JSON。
# 这样同一套模型既能跑生产 PostgreSQL，也能跑测试 SQLite。
JSONType = JSONB().with_variant(JSON(), "sqlite")


class PriceType(str, enum.Enum):
    """价格类型。

    - FIXED：固定价（最常见，比如 38 元）
    - PER_UNIT：按份/按量计价（比如按斤、按位）
    - RANGE：价格区间（比如 时价 / 38~88）
    - MARKET：时价（海鲜等，没有固定价格）
    """

    FIXED = "fixed"
    PER_UNIT = "per_unit"
    RANGE = "range"
    MARKET = "market"


class StandardMenuItem(Base):
    """标准化菜单中间表。

    文档解析智能体（OCR / RAGFlow）把 PDF / 图片菜单解析后，
    标准化成一行一行的菜品，存到这张表，供菜单分析智能体使用。
    """

    __tablename__ = "standard_menu_item"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # 关联到某一次菜单分析任务（一次分析包含多道菜）。
    analysis_id: Mapped[int | None] = mapped_column(
        ForeignKey("menu_analysis_result.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    # ---- 设计文档要求的字段 ----
    category: Mapped[str | None] = mapped_column(String(128), comment="分类，如 凉菜/热菜/主食")
    name: Mapped[str] = mapped_column(String(256), nullable=False, comment="菜名")
    spec: Mapped[str | None] = mapped_column(String(128), comment="规格，如 大份/小份/例")
    price: Mapped[float | None] = mapped_column(Float, comment="价格（人民币元）。时价等可为空")
    price_type: Mapped[PriceType] = mapped_column(
        Enum(PriceType, name="price_type_enum"),
        default=PriceType.FIXED,
        nullable=False,
        comment="价格类型",
    )
    page_no: Mapped[int | None] = mapped_column(Integer, comment="来源菜单的页码")
    confidence: Mapped[float] = mapped_column(
        Float, default=1.0, nullable=False, comment="该条识别的置信度 0~1"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # 反向关联到分析结果。
    analysis: Mapped["MenuAnalysisResult | None"] = relationship(
        "MenuAnalysisResult", back_populates="items"
    )


class MenuAnalysisResult(Base):
    """菜单分析结果表。

    一次 POST /api/v1/menu/analyze 调用产生一条记录。
    既保存规则计算结果，也保存（可选的）LLM 分析结果，以及质检状态。
    """

    __tablename__ = "menu_analysis_result"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # ---- 输入上下文（来自请求，便于复盘）----
    store_name: Mapped[str | None] = mapped_column(String(256), comment="门店名称")
    store_positioning: Mapped[str | None] = mapped_column(String(256), comment="门店定位")
    city: Mapped[str | None] = mapped_column(String(128), comment="城市")
    target_avg_price: Mapped[float | None] = mapped_column(
        Float, comment="目标人均（元）"
    )

    # ---- 质检 ----
    recognition_rate: Mapped[float] = mapped_column(
        Float, default=0.0, nullable=False, comment="菜品识别率 0~1（识别成功条数的平均置信度）"
    )
    passed_quality_gate: Mapped[bool] = mapped_column(
        default=False, nullable=False, comment="是否通过质检门槛（>=80% 才生成完整建议）"
    )

    # ---- 规则计算层结果（不调用大模型）----
    # 用 JSONB 存放结构化结果：菜品数量、价格带分布、人均价格、复杂度评分等。
    rule_metrics: Mapped[dict | None] = mapped_column(
        JSONType, comment="规则计算结果（确定性指标）"
    )

    # ---- LLM 分析层结果（调用 DeepSeek，可能为空）----
    llm_analysis: Mapped[dict | None] = mapped_column(
        JSONType, comment="LLM 分析结果：调价/删菜/爆品建议、结构总结"
    )

    # ---- 状态与说明 ----
    status: Mapped[str] = mapped_column(
        String(32), default="completed", nullable=False, comment="完成状态"
    )
    summary: Mapped[str | None] = mapped_column(Text, comment="初步摘要（质检不通过时也会有）")
    missing_info: Mapped[dict | None] = mapped_column(
        JSONType, comment="缺失数据说明（绝不硬生成结论）"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # 关联的标准化菜品行。
    items: Mapped[list[StandardMenuItem]] = relationship(
        "StandardMenuItem",
        back_populates="analysis",
        cascade="all, delete-orphan",
    )
