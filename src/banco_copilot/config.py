"""Configuração centralizada da aplicação via variáveis de ambiente.

Usa ``pydantic-settings`` para carregar e validar todos os segredos/parâmetros a partir
do ambiente (12-factor). Nenhum segredo é hard-coded no código — todos vêm de env vars.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configurações da aplicação carregadas do ambiente / arquivo ``.env``."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Aplicação
    app_name: str = "Banco Copilot"
    environment: str = "local"
    log_level: str = "INFO"

    # Banco de dados
    database_url: str = "postgresql+asyncpg://copilot:copilot@localhost:5432/banco_copilot"

    # Segurança / JWT
    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60
    demo_username: str = "analista"
    demo_password: str = "copilot123"
    # Segundo usuário demo — permite diferenciar identidades (ex.: aba "Users" do Langfuse).
    demo_username_2: str = "gerente"
    demo_password_2: str = "copilot123"

    # Rate limiting
    rate_limit: str = "30/minute"

    # OpenAI / LLM
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o"
    openai_fallback_model: str = "gpt-4o-mini"
    openai_temperature: float = 0.1
    openai_timeout_seconds: int = 30
    llm_enabled: bool = True

    # Ollama / Local LLM
    ollama_enabled: bool = True
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "gemma3:4b"
    ollama_temperature: float = 0.1
    ollama_timeout_seconds: int = 30

    # Roteamento Híbrido (valores possíveis: "ollama" | "openai")
    llm_routing_intent: str = "ollama"
    llm_routing_planning: str = "ollama"
    llm_routing_risk: str = "ollama"
    llm_routing_compliance: str = "ollama"
    llm_routing_report: str = "openai"
    llm_routing_next_actions: str = "ollama"
    llm_routing_guardrail: str = "ollama"

    # Guardrails de entrada (prompt injection, exfiltração de segredos, burla de compliance,
    # escopo). Desligável para depuração; mesmo desligado, a validação de saída continua ativa.
    guardrails_enabled: bool = True


    # Langfuse
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_host: str = "http://localhost:3000"

    # RAG
    rag_enabled: bool = False
    rag_docs_path: str = "docs/policies"
    rag_collection: str = "banco_copilot_docs"
    rag_rerank_enabled: bool = True
    rag_rerank_top_n: int = 3
    rag_fetch_k: int = 8

    # MCP
    mcp_enabled: bool = True

    # CORS
    cors_origins: list[str] = ["*"]

    # Redis / Cache distribuído
    redis_enabled: bool = False
    redis_url: str = "redis://localhost:6379/0"
    redis_ttl_customer: int = 14400   # 4h
    redis_ttl_credit: int = 14400     # 4h
    redis_ttl_risk: int = 86400       # 24h
    redis_ttl_exposure: int = 7200    # 2h

    @property
    def demo_users(self) -> dict[str, str]:
        """Mapa ``username -> senha`` de todos os usuários demo configurados.

        Cada usuário gera um ``user_id`` distinto nas traces do Langfuse, permitindo
        a diferenciação por identidade na aba **Users**. Senhas vazias são ignoradas.
        """
        users = {self.demo_username: self.demo_password}
        if self.demo_username_2 and self.demo_password_2:
            users[self.demo_username_2] = self.demo_password_2
        return users

    @property
    def redis_active(self) -> bool:
        return self.redis_enabled and bool(self.redis_url)

    @property
    def llm_active(self) -> bool:
        """LLM está ativo se habilitado e configurado com OpenAI ou Ollama."""
        return self.llm_enabled and (bool(self.openai_api_key) or self.ollama_enabled)

    @property
    def langfuse_active(self) -> bool:
        """Langfuse só é instrumentado se ambas as chaves estiverem presentes."""
        return bool(self.langfuse_public_key and self.langfuse_secret_key)

    @property
    def sync_database_url(self) -> str:
        """Versão síncrona da URL (útil para ferramentas/migrations)."""
        return self.database_url.replace("+asyncpg", "")

    @property
    def psycopg_database_url(self) -> str:
        """URL com driver psycopg v3 (exigido pelo PGVector do langchain-postgres)."""
        return self.database_url.replace("+asyncpg", "+psycopg")


@lru_cache
def get_settings() -> Settings:
    """Retorna uma instância singleton de :class:`Settings` (cacheada)."""
    return Settings()
