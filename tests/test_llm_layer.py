"""LLM 层单元测试：mock 模式 + JSON Schema 校验。"""

from __future__ import annotations

import pytest
from jsonschema import validate as jsonschema_validate

from app.schemas.menu import LLMAnalysis, MenuItemInput
from app.services.llm.deepseek_client import DeepSeekClient
from app.services.llm.menu_llm import LLMValidationError, run_llm_analysis
from app.services.llm.schema import LLM_ANALYSIS_JSON_SCHEMA
from app.services.rule_metrics import compute_rule_metrics


def _items() -> list[MenuItemInput]:
    return [
        MenuItemInput(category="热菜", name="红烧肉", price=58, confidence=0.95),
        MenuItemInput(category="凉菜", name="口水鸡", price=38, confidence=0.95),
    ]


def test_mock_client_returns_valid_schema():
    """mock 返回的数据必须通过 JSON Schema 校验。"""
    client = DeepSeekClient(mock=True)
    raw = client.chat_json("system", "user")
    # 不抛异常即通过
    jsonschema_validate(instance=raw, schema=LLM_ANALYSIS_JSON_SCHEMA)


def test_run_llm_analysis_mock_ok():
    """端到端走 mock，返回经过校验的 LLMAnalysis。"""
    metrics = compute_rule_metrics(_items())
    result = run_llm_analysis(
        items=_items(),
        rule_metrics=metrics,
        client=DeepSeekClient(mock=True),
    )
    assert isinstance(result, LLMAnalysis)
    assert result.structure_summary
    assert isinstance(result.reprice_suggestions, list)


def test_invalid_llm_output_rejected():
    """模拟一个返回脏数据的客户端，必须被校验拦截。"""

    class BadClient(DeepSeekClient):
        def chat_json(self, system_prompt: str, user_prompt: str) -> dict:
            # 缺少必填字段 structure_summary
            return {"reprice_suggestions": [], "remove_suggestions": []}

    metrics = compute_rule_metrics(_items())
    with pytest.raises(LLMValidationError):
        run_llm_analysis(
            items=_items(),
            rule_metrics=metrics,
            client=BadClient(mock=True),
        )
