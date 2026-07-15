from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database
    database_url_shared: str = ""
    database_url_team3: str

    # LLM
    llm_provider: str = "glm"
    llm_base_url: str
    llm_api_key: str
    llm_model: str = "glm-5.2"
    llm_max_tokens: int = 1024

    # Guardrail
    guardrail_threshold: float = 0.35

    # Session memory
    session_memory_turns: int = 10

    # App
    log_level: str = "INFO"
    environment: str = "development"


settings = Settings()
