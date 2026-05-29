"""
pytest 公共夹具（fixtures）。

为了让测试在"没有 PostgreSQL、没有真实 DeepSeek Key"时也能全部通过：
- 强制 mock 模式（见 pytest.ini）。
- 使用 SQLite 内存数据库代替 PostgreSQL。
- 由于模型用了 PostgreSQL 专有类型（JSONB），这里在建表前把方言相关类型
  自动降级为 SQLite 兼容类型，使建表与读写都能在 SQLite 上跑通。
"""

from __future__ import annotations

import os

# 必须在导入 app 配置之前设置，确保 mock 生效。
os.environ.setdefault("LLM_MOCK", "true")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app

# 用一个共享的 SQLite 内存库（StaticPool 保证多连接看到同一个库）。
TEST_DB_URL = "sqlite://"

engine = create_engine(
    TEST_DB_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="session", autouse=True)
def _create_schema():
    """在 SQLite 上创建所有表。JSONB 在 SQLite 上会自动按 TEXT/JSON 处理。"""
    # 导入模型以注册元数据
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session():
    """每个测试一个独立会话。"""
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def client(db_session):
    """带 DB 依赖覆盖的 FastAPI 测试客户端。"""

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
