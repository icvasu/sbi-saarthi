from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    anthropic_api_key: str
    database_url: str
    redis_url: str = "redis://localhost:6379"
    openai_api_key: str = ""
    langchain_api_key: str = ""
    langchain_tracing_v2: bool = False
    langchain_project: str = "sbi-saarthi"
    secret_key: str = "dev-secret-change-in-production"
    debug: bool = True

    # Agent thresholds
    signal_confidence_threshold: float = 0.85
    suppression_days: int = 90

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
