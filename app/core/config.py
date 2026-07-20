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
    # Reasoning-capable models (e.g. Cohere Command A) spend a variable chunk
    # of this budget on internal chain-of-thought before the visible answer —
    # too low a value causes frequent truncation (finish_reason="length").
    llm_max_tokens: int = 4096

    # Guardrail — cosine similarity floor between a query and the roadmap's
    # allowed_topics before it counts as in-scope. Empirically calibrated
    # against bge-small-en-v1.5: genuinely off-topic queries scored 0.47-0.57
    # against short topic-label phrases (e.g. "Python", "PyTorch"), while
    # on-topic queries scored 0.82-0.83 — 0.35 let off-topic queries straight
    # through. Re-tune if guardrail_logs shows false positives/negatives.
    guardrail_threshold: float = 0.6

    # Retrieval — optional cross-encoder reranking (M3)
    retrieval_rerank: bool = False
    retrieval_rerank_candidates: int = 20
    # Minimum cosine similarity for a retrieved chunk to count as relevant
    # grounding. Below this, the tutor answers from the LLM's general knowledge
    # instead of the course material.
    retrieval_grounding_threshold: float = 0.45

    # Session memory
    session_memory_turns: int = 10

    # Team 2 — recommendation/roadmap API. May be unreachable; callers fall
    # back to dummy roadmap data (see app/integrations/team2_client.py).
    team2_api_base_url: str = "http://127.0.0.1:8000/api/v1"
    team2_api_token: str = ""
    team2_api_timeout_seconds: float = 3.0

    # Team 4 — assessment eligibility API. Best-effort push; failures are
    # logged, never raised (see app/integrations/team4_client.py).
    team4_api_base_url: str = "http://127.0.0.1:8001/api/v1"
    team4_api_token: str = ""
    team4_api_timeout_seconds: float = 3.0

    # Supabase — document storage
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""

    # App
    log_level: str = "INFO"
    environment: str = "development"
    host: str = "0.0.0.0"
    port: int = 8000

    # CORS — comma-separated list of allowed frontend origins
    cors_origins: str = "http://localhost:5173, http://172.16.20.97:5173"

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse the comma-separated CORS origins into a clean list."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
