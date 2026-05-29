"""
规则计算层（不调用大模型）。

设计文档 9.1 原则：能用规则算的，不交给大模型。
本模块负责所有确定性指标：
- 菜品数量
- 价格带分布
- 人均/均价
- 菜单复杂度评分

所有计算都基于标准化菜品列表（MenuItemInput），纯函数，方便测试。
"""

from __future__ import annotations

import statistics

from app.schemas.menu import (
    MenuItemInput,
    PriceBandDistribution,
    RuleMetrics,
)

# 价格带区间定义（元）。最后一档为开区间（200 以上）。
# TODO: 后续可根据城市 / 业态做成可配置，目前用一套通用区间。
PRICE_BANDS: list[tuple[float, float | None, str]] = [
    (0, 30, "0-30 元"),
    (30, 60, "30-60 元"),
    (60, 100, "60-100 元"),
    (100, 200, "100-200 元"),
    (200, None, "200 元以上"),
]


def _priced_values(items: list[MenuItemInput]) -> list[float]:
    """取出所有有明确价格（price 不为空且 > 0）的菜品价格。"""
    return [it.price for it in items if it.price is not None and it.price > 0]


def compute_price_band_distribution(
    items: list[MenuItemInput],
) -> list[PriceBandDistribution]:
    """计算价格带分布。占比按"有价菜品总数"为分母。"""
    prices = _priced_values(items)
    total = len(prices)
    result: list[PriceBandDistribution] = []

    for low, high, label in PRICE_BANDS:
        if high is None:
            count = sum(1 for p in prices if p >= low)
        else:
            count = sum(1 for p in prices if low <= p < high)
        ratio = (count / total) if total > 0 else 0.0
        result.append(
            PriceBandDistribution(band=label, count=count, ratio=round(ratio, 4))
        )
    return result


def compute_complexity_score(items: list[MenuItemInput]) -> tuple[float, str]:
    """
    计算菜单复杂度评分（0~100）。

    复杂度的直觉：菜越多、分类越多、规格越杂、价格跨度越大 → 越复杂。
    采用加权打分（无需大模型）：
    - 菜品数量贡献（最多 40 分）：以 60 道菜为满分基准。
    - 分类数量贡献（最多 25 分）：以 12 个分类为满分基准。
    - 价格离散度贡献（最多 20 分）：价格标准差 / 均价（变异系数）。
    - 规格种类贡献（最多 15 分）：不同 spec 的数量，以 8 种为满分基准。

    返回 (评分, 等级)。等级：低(<40) / 中(40~70) / 高(>70)。
    """
    total_items = len(items)
    categories = {it.category for it in items if it.category}
    specs = {it.spec for it in items if it.spec}
    prices = _priced_values(items)

    # 1) 菜品数量分
    count_score = min(total_items / 60.0, 1.0) * 40.0

    # 2) 分类数量分
    category_score = min(len(categories) / 12.0, 1.0) * 25.0

    # 3) 价格离散度分（变异系数 = 标准差 / 均值）
    if len(prices) >= 2:
        mean_p = statistics.mean(prices)
        std_p = statistics.pstdev(prices)
        cv = (std_p / mean_p) if mean_p > 0 else 0.0
        # 变异系数 1.0 视为很离散，封顶。
        dispersion_score = min(cv, 1.0) * 20.0
    else:
        dispersion_score = 0.0

    # 4) 规格种类分
    spec_score = min(len(specs) / 8.0, 1.0) * 15.0

    score = round(count_score + category_score + dispersion_score + spec_score, 2)

    if score < 40:
        level = "低"
    elif score <= 70:
        level = "中"
    else:
        level = "高"
    return score, level


def compute_rule_metrics(items: list[MenuItemInput]) -> RuleMetrics:
    """汇总所有规则计算指标。"""
    prices = _priced_values(items)
    categories = {it.category for it in items if it.category}

    avg_price = round(statistics.mean(prices), 2) if prices else None
    median_price = round(statistics.median(prices), 2) if prices else None
    min_price = round(min(prices), 2) if prices else None
    max_price = round(max(prices), 2) if prices else None

    complexity_score, complexity_level = compute_complexity_score(items)

    return RuleMetrics(
        total_items=len(items),
        priced_items=len(prices),
        category_count=len(categories),
        avg_price=avg_price,
        median_price=median_price,
        min_price=min_price,
        max_price=max_price,
        price_band_distribution=compute_price_band_distribution(items),
        complexity_score=complexity_score,
        complexity_level=complexity_level,
    )


def compute_recognition_rate(items: list[MenuItemInput]) -> float:
    """
    计算菜品识别率（0~1）。

    定义：所有菜品 confidence 的平均值。
    没有菜品时识别率为 0（无法分析）。
    TODO: 未来可改为"识别成功条数 / 应识别总条数"，需要文档解析层提供应识别总数。
    """
    if not items:
        return 0.0
    return round(sum(it.confidence for it in items) / len(items), 4)
