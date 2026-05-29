"""
LLM 分析层：调用 DeepSeek 生成菜单建议，并做双重校验。

流程：
1. 用规则计算结果 + 菜品清单拼出 prompt
2. 调 DeepSeekClient 拿到 JSON（mock 或真实）
3. 用 jsonschema 校验结构（第一道）
4. 用 Pydantic LLMAnalysis 校验类型（第二道）

任何一道校验失败都抛 LLMValidationError，绝不把脏数据当结论返回。
"""

from __future__ import annotations

import json

from jsonschema import ValidationError as JSONSchemaValidationError
from jsonschema import validate as jsonschema_validate

from app.schemas.menu import LLMAnalysis, MenuItemInput, RuleMetrics
from app.services.llm.deepseek_client import DeepSeekClient
from app.services.llm.schema import LLM_ANALYSIS_JSON_SCHEMA

SYSTEM_PROMPT = (
    "你是餐饮菜单分析专家。你只能基于提供的数据给建议，"
    "缺数据时要保守，不要编造。必须严格按给定 JSON 结构输出，不要输出多余文字。"
)


class LLMValidationError(RuntimeError):
    """LLM 输出未通过校验。"""


def _build_user_prompt(
    items: list[MenuItemInput],
    rule_metrics: RuleMetrics,
    store_positioning: str | None,
    city: str | None,
    target_avg_price: float | None,
) -> str:
    """把上下文拼成给模型的输入。"""
    items_brief = [
        {
            "category": it.category,
            "name": it.name,
            "spec": it.spec,
            "price": it.price,
        }
        for it in items
    ]
    payload = {
        "门店定位": store_positioning,
        "城市": city,
        "目标人均": target_avg_price,
        "规则计算指标": rule_metrics.model_dump(),
        "菜品清单": items_brief,
        "输出要求": {
            "structure_summary": "一段菜单结构总结",
            "reprice_suggestions": "调价建议数组，每项含 item_name/current_price/suggested_price/reason",
            "remove_suggestions": "删菜建议数组，每项含 item_name/reason",
            "hero_suggestions": "爆品建议数组，每项含 item_name/reason",
        },
    }
    return json.dumps(payload, ensure_ascii=False)


def run_llm_analysis(
    items: list[MenuItemInput],
    rule_metrics: RuleMetrics,
    store_positioning: str | None = None,
    city: str | None = None,
    target_avg_price: float | None = None,
    client: DeepSeekClient | None = None,
) -> LLMAnalysis:
    """
    执行 LLM 分析层并返回经过校验的 LLMAnalysis。

    出错时抛 LLMValidationError，由调用方决定如何降级（如只返回摘要）。
    """
    client = client or DeepSeekClient()
    user_prompt = _build_user_prompt(
        items, rule_metrics, store_positioning, city, target_avg_price
    )

    raw = client.chat_json(SYSTEM_PROMPT, user_prompt)

    # 第一道：JSON Schema 结构校验
    try:
        jsonschema_validate(instance=raw, schema=LLM_ANALYSIS_JSON_SCHEMA)
    except JSONSchemaValidationError as exc:
        raise LLMValidationError(
            f"LLM 输出未通过 JSON Schema 校验：{exc.message}"
        ) from exc

    # 第二道：Pydantic 强类型校验
    try:
        return LLMAnalysis.model_validate(raw)
    except Exception as exc:
        raise LLMValidationError(
            f"LLM 输出未通过 Pydantic 校验：{exc}"
        ) from exc
