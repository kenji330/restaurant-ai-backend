"""
数据库连接与会话管理。

提供：
- engine：数据库引擎
- SessionLocal：会话工厂
- Base：所有 ORM 模型的基类
- get_db：FastAPI 依赖，自动管理会话生命周期
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

# pool_pre_ping=True：每次取连接前先 ping 一下，避免数据库重启后拿到失效连接。
engine = create_engine(settings.database_url, pool_pre_ping=True)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """所有 ORM 模型的基类。"""

    pass


def get_db() -> Generator[Session, None, None]:
    """FastAPI 依赖：每个请求获得一个独立会话，请求结束自动关闭。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
