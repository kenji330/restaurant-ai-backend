"""
菜单分析接口的请求 / 响应数据结构（Pydantic schema）。

这些 schema 负责：
- 校验进来的请求是否合法
- 规定返回给前端 / FastGPT 的 JSON 结构
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.menu import PriceType


# ============ 输入 ============


class MenuItemInput(BaseModel):
    """单条菜品输入。对应一行标准化菜单。"""

    category: str | None = Field(None, description="分类，如 凉菜/热菜")
    name: str = Field(..., description="菜名", min_length=1)
    spec: str | None = Field(None, description="规格，如 大份/小份")
    price: float | None = Field(None, description="价格（元）", ge=0)
    price_type: PriceType = Field(PriceType.FIXED, description="价格类型")
    page_no: int | None = Field(None, description="来源页码", ge=0)
    confidence: float = Field(1.0, description="识别置信度 0~1", ge=0, le=1)


class MenuAnalyzeRequest(BaseModel):
    """POST /api/v1/menu/analyze 的请求体。"""

    store_name: str | None = Field(None, description="门店名称")
    store_positioning: str | None = Field(
        None, description="门店定位，如 中端商务正餐"
    )
    city: str | None = Field(None, description="城市")
    target_avg_price: float | None = Field(
        None, description="目标人均（元）", ge=0
    )
    items: list[MenuItemInput] = Field(
        default_factory=list, description="标准化后的菜品列表"
    )


# ============ 输出 ============


class PriceBandDistribution(BaseModel):
    """价格带分布（每个价格区间有多少道菜、占比）。"""

    band: str = Field(..., description="价格区间标签，如 0-30 元")
    count: int = Field(..., description="该区间菜品数量")
    ratio: float = Field(..., description="占比 0~1")


class RuleMetrics(BaseModel):
    """规则计算层结果（确定性指标，不依赖大模型）。"""

    total_items: int = Field(..., description="菜品总数")
    priced_items: int = Field(..., description="有明确价格的菜品数")
    category_count: int = Field(..., description="分类数量")
    avg_price: float | None = Field(None, description="人均/均价（元），缺价时为 None")
    median_price: float | None = Field(None, description="价格中位数（元）")
    min_price: float | None = Field(None, description="最低价（元）")
    max_price: float | None = Field(None, description="最高价（元）")
    price_band_distribution: list[PriceBandDistribution] = Field(
        default_factory=list, description="价格带分布"
    )
    complexity_score: float = Field(
        ..., description="菜单复杂度评分 0~100，越高越复杂"
    )
    complexity_level: str = Field(..., description="复杂度等级：低/中/高")


class LLMRepriceSuggestion(BaseModel):
    """单条调价建议。"""

    item_name: str
    current_price: float | None = None
    suggested_price: float | None = None
    reason: str


class LLMRemoveSuggestion(BaseModel):
    """单条删菜建议。"""

    item_name: str
    reason: str


class LLMHeroSuggestion(BaseModel):
    """单条爆品建议。"""

    item_name: str
    reason: str


class LLMAnalysis(BaseModel):
    """LLM 分析层结果（调用 DeepSeek，经过 JSON Schema 校验）。"""

    structure_summary: str = Field(..., description="菜单结构总结")
    reprice_suggestions: list[LLMRepriceSuggestion] = Field(default_factory=list)
    remove_suggestions: list[LLMRemoveSuggestion] = Field(default_factory=list)
    hero_suggestions: list[LLMHeroSuggestion] = Field(default_factory=list)


class MenuAnalyzeResponse(BaseModel):
    """POST /api/v1/menu/analyze 的响应体。"""

    analysis_id: int = Field(..., description="本次分析的数据库 ID")
    status: str = Field(..., description="completed / partial 等")
    recognition_rate: float = Field(..., description="菜品识别率 0~1")
    passed_quality_gate: bool = Field(
        ..., description="是否通过 80% 质检门槛"
    )
    summary: str = Field(..., description="初步摘要（任何情况下都会有）")
    rule_metrics: RuleMetrics | None = Field(
        None, description="规则计算结果"
    )
    llm_analysis: LLMAnalysis | None = Field(
        None, description="LLM 分析结果。未过质检或无数据时为 None"
    )
    missing_info: list[str] = Field(
        default_factory=list, description="缺失数据 / 未生成内容的说明"
    )
