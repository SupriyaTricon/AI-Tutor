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
    llm_base_url: str = "https://api.cohere.ai/compatibility/v1"
    llm_api_key: str = ""
    llm_model: str = "command-a-plus-05-2026"
    llm_max_tokens: int = 1024

    # Guardrail
    guardrail_threshold: float = 0.35

    # Retrieval — optional cross-encoder reranking (M3)
    retrieval_rerank: bool = False
    retrieval_rerank_candidates: int = 20
    # Minimum cosine similarity for a retrieved chunk to count as relevant
    # grounding. Below this, the tutor answers from the LLM's general knowledge
    # instead of the course material.
    retrieval_grounding_threshold: float = 0.45

    # Session memory
    session_memory_turns: int = 10

    # Supabase — JWT auth + document storage
    supabase_jwt_secret: str = ""
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""

    # App
    log_level: str = "INFO"
    environment: str = "development"

    # CORS — comma-separated list of allowed frontend origins
    cors_origins: str = "http://localhost:5173"

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse the comma-separated CORS origins into a clean list."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
