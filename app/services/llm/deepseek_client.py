"""
DeepSeek 调用封装（独立模块）。

设计要点（对应任务 4）：
- API Key 只从环境变量 DEEPSEEK_API_KEY 读取，绝不写死。
- 提供 mock（假数据）模式：LLM_MOCK=true 时返回本地假数据，
  让你在没有真实 Key 时也能跑通整个流程和所有测试。
- 真实调用走 OpenAI 兼容协议（DeepSeek 与 OpenAI SDK 兼容）。

调用方只需要 `DeepSeekClient().chat_json(...)`，
拿到一个 dict（已是 JSON），后续再做 JSON Schema 校验。
"""

from __future__ import annotations

import json

from app.core.config import settings


class DeepSeekError(RuntimeError):
    """DeepSeek 调用相关错误。"""


class DeepSeekClient:
    """DeepSeek 客户端。封装真实调用与 mock 两种模式。"""

    def __init__(self, mock: bool | None = None) -> None:
        # 允许构造时显式指定 mock，否则跟随全局配置。
        self.mock = settings.LLM_MOCK if mock is None else mock
        self.api_key = settings.DEEPSEEK_API_KEY
        self.base_url = settings.DEEPSEEK_BASE_URL
        self.model = settings.DEEPSEEK_MODEL

    # ---------- 对外主入口 ----------

    def chat_json(self, system_prompt: str, user_prompt: str) -> dict:
        """
        发起一次对话，要求模型返回 JSON，解析成 dict 返回。

        mock 模式下：直接返回本地假数据，不联网。
        真实模式下：调用 DeepSeek 的 chat/completions（JSON 模式）。
        """
        if self.mock:
            return self._mock_response(user_prompt)
        return self._real_response(system_prompt, user_prompt)

    # ---------- mock 模式 ----------

    def _mock_response(self, user_prompt: str) -> dict:
        """
        返回一份结构正确、内容合理的假数据。

        注意：这里不做真实分析，只为让流程 / 测试跑通。
        真实分析请把 LLM_MOCK 设为 false 并配置 DEEPSEEK_API_KEY。
        """
        return {
            "structure_summary": (
                "（MOCK 假数据）菜单整体结构较为均衡，热菜占比偏高，"
                "价格带集中在中端区间，适合中端定位门店。建议关注高价菜动销与引流菜组合。"
            ),
            "reprice_suggestions": [
                {
                    "item_name": "示例招牌菜",
                    "current_price": 88.0,
                    "suggested_price": 98.0,
                    "reason": "（MOCK）招牌菜价格仍有上探空间，可小幅提价提升客单价。",
                },
                {
                    "item_name": "示例引流菜",
                    "current_price": 28.0,
                    "suggested_price": 22.0,
                    "reason": "（MOCK）引流菜可适度下调，强化到店吸引力。",
                },
            ],
            "remove_suggestions": [
                {
                    "item_name": "示例冷门菜",
                    "reason": "（MOCK）与其他菜品重叠度高、预估动销低，建议下架精简菜单。",
                }
            ],
            "hero_suggestions": [
                {
                    "item_name": "示例爆品候选",
                    "reason": "（MOCK）性价比突出、易标准化出品，建议作为爆品重点推广。",
                }
            ],
        }

    # ---------- 真实模式 ----------

    def _real_response(self, system_prompt: str, user_prompt: str) -> dict:
        """
        调用真实 DeepSeek API。

        采用 OpenAI 兼容 SDK。仅在非 mock 模式下需要 openai 包与真实 Key。
        """
        if not self.api_key:
            raise DeepSeekError(
                "未配置 DEEPSEEK_API_KEY。请在 .env 中填写真实 Key，"
                "或将 LLM_MOCK 设为 true 使用假数据模式。"
            )

        try:
            # 延迟导入：mock 模式下完全不依赖 openai 包。
            from openai import OpenAI
        except ImportError as exc:  # pragma: no cover - 仅真实模式触发
            raise DeepSeekError(
                "缺少 openai 依赖，请先 pip install openai。"
            ) from exc

        client = OpenAI(api_key=self.api_key, base_url=self.base_url)

        try:
            resp = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                # DeepSeek 支持 JSON 输出模式，强制返回合法 JSON。
                response_format={"type": "json_object"},
                temperature=0.3,
            )
        except Exception as exc:  # pragma: no cover - 网络/鉴权错误
            raise DeepSeekError(f"DeepSeek 调用失败：{exc}") from exc

        content = resp.choices[0].message.content or "{}"
        try:
            return json.loads(content)
        except json.JSONDecodeError as exc:  # pragma: no cover
            raise DeepSeekError(
                f"DeepSeek 返回的内容不是合法 JSON：{content[:200]}"
            ) from exc
