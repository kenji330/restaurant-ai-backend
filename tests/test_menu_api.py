"""菜单分析 API 端到端测试（mock + SQLite）。"""

from __future__ import annotations


def _good_payload() -> dict:
    """一份识别率高、价格齐全的菜单（应过质检并生成完整建议）。"""
    return {
        "store_name": "测试餐厅",
        "store_positioning": "中端商务正餐",
        "city": "上海",
        "target_avg_price": 80,
        "items": [
            {"category": "凉菜", "name": "拍黄瓜", "price": 18, "confidence": 0.96},
            {"category": "凉菜", "name": "口水鸡", "price": 38, "confidence": 0.95},
            {"category": "热菜", "name": "红烧肉", "price": 58, "spec": "大份", "confidence": 0.94},
            {"category": "热菜", "name": "清蒸鱼", "price": 128, "confidence": 0.93},
            {"category": "主食", "name": "米饭", "price": 4, "confidence": 0.99},
        ],
    }


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["llm_mock"] is True  # 测试强制 mock


def test_analyze_pass_quality_gate(client):
    """高识别率：过质检，返回规则指标 + LLM 建议。"""
    resp = client.post("/api/v1/menu/analyze", json=_good_payload())
    assert resp.status_code == 200
    body = resp.json()

    assert body["passed_quality_gate"] is True
    assert body["status"] == "completed"
    assert body["recognition_rate"] >= 0.8
    assert body["rule_metrics"]["total_items"] == 5
    assert body["llm_analysis"] is not None
    assert body["llm_analysis"]["structure_summary"]
    assert "analysis_id" in body


def test_analyze_below_quality_gate(client):
    """低识别率（< 80%）：只出初步摘要，不生成 LLM 建议。"""
    payload = _good_payload()
    for it in payload["items"]:
        it["confidence"] = 0.5  # 把识别率压到门槛以下
    resp = client.post("/api/v1/menu/analyze", json=payload)
    assert resp.status_code == 200
    body = resp.json()

    assert body["passed_quality_gate"] is False
    assert body["status"] == "partial"
    assert body["llm_analysis"] is None  # 未生成建议
    assert body["rule_metrics"] is not None  # 规则指标仍给出
    assert body["summary"]  # 初步摘要必须有


def test_analyze_empty_items(client):
    """没有菜品：明确返回缺失说明，绝不硬生成结论。"""
    resp = client.post(
        "/api/v1/menu/analyze",
        json={"store_name": "空菜单店", "items": []},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["passed_quality_gate"] is False
    assert body["llm_analysis"] is None
    assert any("未提供任何菜品" in m for m in body["missing_info"])


def test_analyze_missing_price(client):
    """缺价格：相关说明出现在 missing_info，不硬算结论。"""
    payload = _good_payload()
    payload["items"].append(
        {"category": "海鲜", "name": "时价龙虾", "price": None,
         "price_type": "market", "confidence": 0.95}
    )
    resp = client.post("/api/v1/menu/analyze", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert any("缺少价格" in m for m in body["missing_info"])
