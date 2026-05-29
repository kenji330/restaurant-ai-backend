"""
菜单分析 API 路由。

接口：POST /api/v1/menu/analyze
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.menu import MenuAnalyzeRequest, MenuAnalyzeResponse
from app.services.menu_analysis import analyze_menu

router = APIRouter(prefix="/menu", tags=["menu"])


@router.post(
    "/analyze",
    response_model=MenuAnalyzeResponse,
    summary="菜单分析",
    description=(
        "输入标准化后的菜品列表与门店上下文，返回：规则计算指标、"
        "（过质检后的）大模型调价/删菜/爆品建议、缺失数据说明。"
    ),
)
def analyze(
    payload: MenuAnalyzeRequest,
    db: Session = Depends(get_db),
) -> MenuAnalyzeResponse:
    """执行菜单分析。质检不通过时仅返回初步摘要与规则指标。"""
    return analyze_menu(payload, db)
