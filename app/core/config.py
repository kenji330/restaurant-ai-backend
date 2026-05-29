"""
全局配置模块。

所有配置都从环境变量读取，方便在本地 / Docker / 服务器之间切换。
使用 pydantic-settings 自动从 .env 文件加载。
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用配置。字段会自动从同名（大写）环境变量读取。"""

    # ---- 应用基础信息 ----
    APP_NAME: str = "restaurant-ai-backend"
    API_V1_PREFIX: str = "/api/v1"
    DEBUG: bool = True

    # ---- 数据库连接 ----
    # docker-compose 中的服务名为 db，所以默认主机是 db。
    # 本地直接跑（不走 Docker）时，会用 .env 里的 localhost 覆盖。
    POSTGRES_USER: str = "restaurant"
    POSTGRES_PASSWORD: str = "restaurant"
    POSTGRES_DB: str = "restaurant_ai"
    POSTGRES_HOST: str = "db"
    POSTGRES_PORT: int = 5432

    # ---- DeepSeek 大模型配置 ----
    # 重要：真实 Key 从环境变量 DEEPSEEK_API_KEY 读取，绝不写死在代码里。
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    DEEPSEEK_MODEL: str = "deepseek-chat"

    # ---- Mock（假数据）开关 ----
    # LLM_MOCK=true 时，不调用真实 DeepSeek，使用本地假数据。
    # 这样在没有真实 Key 时也能跑通整个流程和测试。
    LLM_MOCK: bool = True

    # ---- 质检门槛 ----
    # 菜品识别率（置信度/识别率）低于该值时，只输出初步摘要，
    # 不生成调价 / 删菜 / 爆品建议。设计文档要求 80%。
    RECOGNITION_THRESHOLD: float = 0.80

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @property
    def database_url(self) -> str:
        """同步 SQLAlchemy 连接串（Alembic 和普通 ORM 都用它）。"""
        return (
            f"postgresql+psycopg2://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )


@lru_cache
def get_settings() -> Settings:
    """缓存配置实例，避免重复读取 .env。"""
    return Settings()


settings = get_settings()
