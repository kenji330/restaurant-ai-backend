"""
菜单分析编排服务（核心业务逻辑）。

职责：
1. 跑规则计算层（确定性指标）
2. 计算菜品识别率，判断质检门槛（< 80% 只出初步摘要）
3. 过质检才调 LLM 层生成调价/删菜/爆品建议
4. 收集缺失数据说明（绝不硬生成结论）
5. 落库（standard_menu_item + menu_analysis_result）
6. 返回响应 schema

这一层不直接碰 HTTP，方便单元测试。
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.menu import MenuAnalysisResult, StandardMenuItem
from app.schemas.menu import (
    LLMAnalysis,
    MenuAnalyzeRequest,
    MenuAnalyzeResponse,
    RuleMetrics,
)
from app.services.llm.deepseek_client import DeepSeekClient
from app.services.llm.menu_llm import LLMValidationError, run_llm_analysis
from app.services.rule_metrics import compute_recognition_rate, compute_rule_metrics


def _collect_missing_info(
    req: MenuAnalyzeRequest, rule_metrics: RuleMetrics
) -> list[str]:
    """收集缺失数据 / 不可分析项的说明。绝不在缺数据时硬下结论。"""
    missing: list[str] = []

    if not req.items:
        missing.append("未提供任何菜品数据，无法进行菜单分析。")
        return missing

    if rule_metrics.priced_items == 0:
        missing.append("所有菜品均无明确价格，无法计算人均与价格带分布。")
    elif rule_metrics.priced_items < rule_metrics.total_items:
        no_price = rule_metrics.total_items - rule_metrics.priced_items
        missing.append(
            f"有 {no_price} 道菜缺少价格，价格相关指标仅基于有价菜品计算。"
        )

    if not req.target_avg_price:
        missing.append("未提供目标人均，无法判断当前均价是否符合门店定位目标。")
    if not req.store_positioning:
        missing.append("未提供门店定位，菜单是否支撑定位的判断会受限。")
    if rule_metrics.category_count == 0:
        missing.append("菜品缺少分类信息，分类结构分析受限。")

    return missing


def _build_summary(
    rule_metrics: RuleMetrics, recognition_rate: float, passed_gate: bool
) -> str:
    """生成初步摘要（任何情况下都会返回，包括质检不通过时）。"""
    parts = [
        f"共识别菜品 {rule_metrics.total_items} 道（其中 {rule_metrics.priced_items} 道有明确价格）",
        f"分类 {rule_metrics.category_count} 个",
    ]
    if rule_metrics.avg_price is not None:
        parts.append(f"均价约 {rule_metrics.avg_price} 元")
    parts.append(
        f"菜单复杂度 {rule_metrics.complexity_score} 分（{rule_metrics.complexity_level}）"
    )
    parts.append(f"菜品识别率 {round(recognition_rate * 100, 1)}%")

    summary = "；".join(parts) + "。"
    if not passed_gate:
        summary += (
            f"（识别率低于 {int(settings.RECOGNITION_THRESHOLD * 100)}% 门槛，"
            "仅输出初步摘要，未生成调价/删菜/爆品建议，请补充更清晰的菜单后重试。）"
        )
    return summary


def analyze_menu(
    req: MenuAnalyzeRequest,
    db: Session,
    client: DeepSeekClient | None = None,
) -> MenuAnalyzeResponse:
    """执行完整菜单分析流程并落库，返回响应。"""

    # 1) 规则计算层（即使没有菜品也能安全返回）
    rule_metrics = compute_rule_metrics(req.items)
    recognition_rate = compute_recognition_rate(req.items)

    # 2) 质检门槛：识别率 >= 阈值 且 至少有菜品
    passed_gate = bool(req.items) and recognition_rate >= settings.RECOGNITION_THRESHOLD

    missing_info = _collect_missing_info(req, rule_metrics)

    # 3) LLM 分析层：仅在过质检 且 有有价菜品时尝试
    llm_analysis: LLMAnalysis | None = None
    if passed_gate and rule_metrics.priced_items > 0:
        try:
            llm_analysis = run_llm_analysis(
                items=req.items,
                rule_metrics=rule_metrics,
                store_positioning=req.store_positioning,
                city=req.city,
                target_avg_price=req.target_avg_price,
                client=client,
            )
        except LLMValidationError as exc:
            # LLM 输出未通过校验：不硬塞结论，降级为只给规则结果 + 说明。
            missing_info.append(f"大模型分析结果未通过校验，已跳过建议生成：{exc}")
    elif passed_gate and rule_metrics.priced_items == 0:
        missing_info.append("无有价菜品，跳过大模型调价/删菜建议生成。")

    status = "completed" if (passed_gate and llm_analysis is not None) else "partial"
    summary = _build_summary(rule_metrics, recognition_rate, passed_gate)

    # 4) 落库：先建分析结果，再挂菜品行
    result = MenuAnalysisResult(
        store_name=req.store_name,
        store_positioning=req.store_positioning,
        city=req.city,
        target_avg_price=req.target_avg_price,
        recognition_rate=recognition_rate,
        passed_quality_gate=passed_gate,
        rule_metrics=rule_metrics.model_dump(),
        llm_analysis=llm_analysis.model_dump() if llm_analysis else None,
        status=status,
        summary=summary,
        missing_info={"items": missing_info},
    )
    for it in req.items:
        result.items.append(
            StandardMenuItem(
                category=it.category,
                name=it.name,
                spec=it.spec,
                price=it.price,
                price_type=it.price_type,
                page_no=it.page_no,
                confidence=it.confidence,
            )
        )

    db.add(result)
    db.commit()
    db.refresh(result)

    # 5) 组装响应
    return MenuAnalyzeResponse(
        analysis_id=result.id,
        status=status,
        recognition_rate=recognition_rate,
        passed_quality_gate=passed_gate,
        summary=summary,
        rule_metrics=rule_metrics,
        llm_analysis=llm_analysis,
        missing_info=missing_info,
    )
