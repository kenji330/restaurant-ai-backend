"""规则计算层单元测试（纯函数，不依赖数据库 / 大模型）。"""

from __future__ import annotations

from app.schemas.menu import MenuItemInput
from app.services.rule_metrics import (
    compute_complexity_score,
    compute_price_band_distribution,
    compute_recognition_rate,
    compute_rule_metrics,
)


def _items() -> list[MenuItemInput]:
    return [
        MenuItemInput(category="凉菜", name="拍黄瓜", price=18, confidence=0.95),
        MenuItemInput(category="凉菜", name="口水鸡", price=38, confidence=0.9),
        MenuItemInput(category="热菜", name="红烧肉", price=58, spec="大份", confidence=0.92),
        MenuItemInput(category="热菜", name="清蒸鱼", price=128, spec="例", confidence=0.88),
        MenuItemInput(category="主食", name="米饭", price=4, confidence=0.99),
    ]


def test_recognition_rate_average():
    rate = compute_recognition_rate(_items())
    # 平均置信度应在 0~1 之间且接近 0.928
    assert 0.9 <= rate <= 0.95


def test_recognition_rate_empty():
    assert compute_recognition_rate([]) == 0.0


def test_price_band_distribution_sums_to_one():
    dist = compute_price_band_distribution(_items())
    total_ratio = sum(b.ratio for b in dist)
    # 全部有价菜品，占比之和应约等于 1
    assert abs(total_ratio - 1.0) < 1e-6
    # 5 道菜全部有价
    assert sum(b.count for b in dist) == 5


def test_rule_metrics_basic():
    m = compute_rule_metrics(_items())
    assert m.total_items == 5
    assert m.priced_items == 5
    assert m.category_count == 3
    assert m.min_price == 4
    assert m.max_price == 128
    assert m.avg_price is not None
    assert m.complexity_level in {"低", "中", "高"}


def test_complexity_score_range():
    score, level = compute_complexity_score(_items())
    assert 0 <= score <= 100
    assert level in {"低", "中", "高"}


def test_no_price_items():
    items = [
        MenuItemInput(name="时价海鲜", price=None, confidence=0.9),
        MenuItemInput(name="时价龙虾", price=None, confidence=0.9),
    ]
    m = compute_rule_metrics(items)
    assert m.total_items == 2
    assert m.priced_items == 0
    assert m.avg_price is None  # 无价时不硬算均价
