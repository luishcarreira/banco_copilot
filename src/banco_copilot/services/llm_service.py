"""Serviço de LLM (OpenAI via LangChain) com retry e fallback entre modelos.

Características:
  * **Fallback entre modelos** — se o modelo primário falhar, tenta o modelo de fallback
    (atende ao requisito "Fallback entre modelos" do domínio).
  * **Retry policy** — tentativas com backoff exponencial via ``tenacity``.
  * **Modo degradado** — se o LLM não estiver ativo (sem chave/desabilitado), o serviço
    levanta :class:`LLMUnavailableError`; os nós do grafo capturam isso e seguem em modo
    determinístico (sem texto gerado), garantindo que o pipeline nunca quebre localmente.
"""

from __future__ import annotations

from tenacity import retry, stop_after_attempt, wait_exponential

from banco_copilot.config import Settings
from banco_copilot.logging_config import get_logger
from banco_copilot.services.langfuse_service import LangfuseService

logger = get_logger(__name__)


class LLMUnavailableError(RuntimeError):
    """Levantada quando o LLM não está configurado/ativo."""


class LLMService:
    """Wrapper sobre ``ChatOpenAI`` e ``ChatOllama`` com roteamento e fallback automático."""

    def __init__(self, settings: Settings, langfuse: LangfuseService | None = None) -> None:
        self._settings = settings
        self._langfuse = langfuse
        self._primary = None
        self._fallback = None
        self._ollama = None
        if settings.llm_active:
            self._build_clients()

    def _build_clients(self) -> None:
        # Constrói clientes OpenAI se chave configurada
        if self._settings.openai_api_key:
            from langchain_openai import ChatOpenAI
            common = {
                "api_key": self._settings.openai_api_key,
                "temperature": self._settings.openai_temperature,
                "timeout": self._settings.openai_timeout_seconds,
                "max_retries": 0,  # retry é controlado por tenacity aqui
            }
            self._primary = ChatOpenAI(model=self._settings.openai_model, **common)
            self._fallback = ChatOpenAI(model=self._settings.openai_fallback_model, **common)

        # Constrói cliente Ollama se habilitado
        if self._settings.ollama_enabled:
            try:
                from langchain_ollama import ChatOllama
                self._ollama = ChatOllama(
                    model=self._settings.ollama_model,
                    base_url=self._settings.ollama_host,
                    temperature=self._settings.ollama_temperature,
                    timeout=self._settings.ollama_timeout_seconds,
                )
            except Exception as exc:  # noqa: BLE001 - resiliência se langchain-ollama falhar
                logger.warning("ollama_init_failed", error=str(exc))
                self._ollama = None

    @property
    def active(self) -> bool:
        return self._primary is not None or self._ollama is not None

    def _resolve_provider(self, service_type: str) -> str:
        """Resolve o provedor ("ollama" ou "openai") conforme o tipo de serviço."""
        if service_type == "intent":
            return self._settings.llm_routing_intent
        if service_type == "planning":
            return self._settings.llm_routing_planning
        if service_type == "risk":
            return self._settings.llm_routing_risk
        if service_type == "compliance":
            return self._settings.llm_routing_compliance
        if service_type == "report":
            return self._settings.llm_routing_report
        if service_type == "next_actions":
            return self._settings.llm_routing_next_actions
        if service_type == "guardrail":
            return self._settings.llm_routing_guardrail
        return "openai"  # default

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=4),
        reraise=True,
    )
    def _invoke_model(self, model, system: str, user: str) -> str:
        messages = [("system", system), ("human", user)]
        config = {}
        handler = self._langfuse.callback_handler() if self._langfuse else None
        if handler is not None:
            config["callbacks"] = [handler]
        response = model.invoke(messages, config=config)
        return str(response.content)

    def complete(self, system: str, user: str, service_type: str = "default") -> str:
        """Gera uma completude escolhendo entre Ollama ou OpenAI dependendo da rota.

        Se o Ollama estiver selecionado mas falhar, cai automaticamente para a OpenAI.
        """
        if not self.active:
            raise LLMUnavailableError("Nenhum serviço de LLM está ativo (OpenAI ou Ollama desconfigurados).")

        provider = self._resolve_provider(service_type)

        if provider == "ollama" and self._ollama is not None:
            try:
                return self._invoke_model(self._ollama, system, user)
            except Exception as exc:  # noqa: BLE001 - fallback para nuvem se local der erro
                logger.warning(
                    "ollama_failed_falling_back_to_openai",
                    service_type=service_type,
                    error=str(exc),
                )

        # Fallback ou rota direta da OpenAI
        if self._primary is None:
            raise LLMUnavailableError(
                f"Provedor '{provider}' falhou/indisponível e OpenAI não configurada (sem chave)."
            )

        try:
            return self._invoke_model(self._primary, system, user)
        except Exception as exc:  # noqa: BLE001 - fallback entre modelos OpenAI
            logger.warning(
                "llm_primary_failed_fallback",
                primary=self._settings.openai_model,
                fallback=self._settings.openai_fallback_model,
                error=str(exc),
            )
            if self._fallback is None:
                raise LLMUnavailableError("Modelo de fallback da OpenAI não configurado.") from exc
            return self._invoke_model(self._fallback, system, user)

