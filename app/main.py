"""
FastAPI 应用入口。

启动后：
- 文档地址：http://localhost:8000/docs
- 健康检查：http://localhost:8000/health
"""

from __future__ import annotations

from fastapi import FastAPI

from app.core.config import settings
from app.routers import menu_router

app = FastAPI(
    title="餐饮 AI 辅助决策系统 - 后端",
    description=(
        "餐饮多智能体方案的自建后端。第一版实现 T7 菜单分析模块：\n"
        "规则计算（确定性）+ DeepSeek 大模型建议（可 mock）+ 质检门槛。"
    ),
    version="0.1.0",
)

# 注册路由，统一加 /api/v1 前缀。
app.include_router(menu_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["system"], summary="健康检查")
def health() -> dict:
    """简单健康检查，确认服务存活，并回显当前是否为 mock 模式。"""
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "llm_mock": settings.LLM_MOCK,
    }


@app.get("/", tags=["system"], summary="根路径")
def root() -> dict:
    """根路径，给出文档入口。"""
    return {
        "message": "餐饮 AI 后端运行中。打开 /docs 查看接口文档。",
        "docs": "/docs",
    }
