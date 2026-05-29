"""
LLM 输出的 JSON Schema 定义。

质量要求：所有大模型输出必须经过 JSON Schema 校验。
我们用标准 JSON Schema（jsonschema 库）做第一道校验，
再用 Pydantic（LLMAnalysis）做第二道强类型校验。
"""

# DeepSeek 必须严格按此结构返回。任何缺字段 / 类型错误都会被拦截。
LLM_ANALYSIS_JSON_SCHEMA: dict = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "structure_summary",
        "reprice_suggestions",
        "remove_suggestions",
        "hero_suggestions",
    ],
    "properties": {
        "structure_summary": {
            "type": "string",
            "minLength": 1,
            "description": "菜单结构总结",
        },
        "reprice_suggestions": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["item_name", "reason"],
                "properties": {
                    "item_name": {"type": "string"},
                    "current_price": {"type": ["number", "null"]},
                    "suggested_price": {"type": ["number", "null"]},
                    "reason": {"type": "string"},
                },
            },
        },
        "remove_suggestions": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["item_name", "reason"],
                "properties": {
                    "item_name": {"type": "string"},
                    "reason": {"type": "string"},
                },
            },
        },
        "hero_suggestions": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["item_name", "reason"],
                "properties": {
                    "item_name": {"type": "string"},
                    "reason": {"type": "string"},
                },
            },
        },
    },
}
