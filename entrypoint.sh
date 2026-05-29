#!/usr/bin/env bash
# 容器启动脚本：等数据库就绪 -> 跑数据库迁移 -> 启动 API 服务。
set -e

echo "[entrypoint] 等待数据库就绪..."
# 简单重试：最多等约 30 秒
for i in $(seq 1 30); do
  if python -c "
import sys
from sqlalchemy import create_engine, text
from app.core.config import settings
try:
    create_engine(settings.database_url).connect().execute(text('SELECT 1'))
except Exception:
    sys.exit(1)
" 2>/dev/null; then
    echo "[entrypoint] 数据库已就绪。"
    break
  fi
  echo "[entrypoint] 数据库未就绪，重试 ($i/30)..."
  sleep 1
done

echo "[entrypoint] 执行数据库迁移..."
alembic upgrade head

echo "[entrypoint] 启动 API 服务 (http://0.0.0.0:8000) ..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
