from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    # ── App ────────────────────────────────────────────────────────────
    app_env: str = Field(default="development", alias="APP_ENV")
    app_debug: bool = Field(default=True, alias="APP_DEBUG")
    app_log_level: str = Field(default="info", alias="APP_LOG_LEVEL")
    cors_origins: list[str] = Field(
        default=["http://localhost:3000", "http://localhost:8501"],
        alias="CORS_ORIGINS",
    )

    # ── Database ───────────────────────────────────────────────────────
    database_url: str = Field(
        default="postgresql+asyncpg://contextweaver:cw_dev_secret@localhost:5432/contextweaver",
        alias="DATABASE_URL",
    )

    # ── Neo4j ──────────────────────────────────────────────────────────
    neo4j_uri: str = Field(default="bolt://localhost:7687", alias="NEO4J_URI")
    neo4j_user: str = Field(default="neo4j", alias="NEO4J_USER")
    neo4j_password: str = Field(default="cw_dev_secret", alias="NEO4J_PASSWORD")

    # ── Redis ──────────────────────────────────────────────────────────
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

    # ── MinIO ──────────────────────────────────────────────────────────
    minio_endpoint: str = Field(default="localhost:9000", alias="MINIO_ENDPOINT")
    minio_access_key: str = Field(default="minioadmin", alias="MINIO_ACCESS_KEY")
    minio_secret_key: str = Field(default="minioadmin", alias="MINIO_SECRET_KEY")
    minio_bucket: str = Field(default="contextweaver", alias="MINIO_BUCKET")

    # ── LLM ────────────────────────────────────────────────────────────
    openai_api_key: str = Field(default="sk-placeholder", alias="OPENAI_API_KEY")
    openai_base_url: str = Field(default="https://api.openai.com/v1", alias="OPENAI_BASE_URL")
    llm_model: str = Field(default="gpt-4o-mini", alias="LLM_MODEL")
    embedding_model: str = Field(default="BAAI/bge-m3", alias="EMBEDDING_MODEL")
    embedding_dim: int = 1024  # BGE-M3 dimension

    # ── LangSmith ──────────────────────────────────────────────────────
    langsmith_api_key: str | None = Field(default=None, alias="LANGSMITH_API_KEY")
    langsmith_project: str = Field(default="contextweaver", alias="LANGSMITH_PROJECT")
    langsmith_tracing: bool = Field(default=False, alias="LANGSMITH_TRACING")

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
