"""Serviço de observabilidade via Langfuse.

Instrumenta a execução do copilot (traces, spans, prompts, inputs/outputs, custos, tokens,
latência) através do callback handler do LangChain. Se as chaves do Langfuse não estiverem
configuradas, o serviço opera como **no-op** — nenhuma chamada externa, nada quebra. Isso
permite rodar localmente sem Langfuse e ligar a observabilidade apenas via variáveis de
ambiente.
"""

from __future__ import annotations

from typing import Any

from banco_copilot.config import Settings
from banco_copilot.logging_config import get_logger

logger = get_logger(__name__)


def _install_langchain_compat() -> None:
    """Torna o ``CallbackHandler`` do Langfuse v2 compatível com LangChain 1.x.

    O handler v2 (``langfuse.callback``) importa de ``langchain.callbacks.base`` e
    ``langchain.schema.*`` — módulos que o **LangChain 1.x removeu** (migrados para
    ``langchain_core``). Registramos esses caminhos legados apontando para os equivalentes
    do ``langchain_core``, permitindo que o handler v2 carregue sob LangChain 1.x.

    É idempotente e seguro: se o layout legado já existir (LangChain 0.x), não faz nada;
    se o ``langchain_core`` não estiver disponível, também é no-op.
    """
    try:  # layout legado presente (LangChain 0.x) → nada a fazer
        from langchain.callbacks.base import BaseCallbackHandler  # noqa: F401

        return
    except ImportError:
        pass

    try:
        from langchain_core.agents import AgentAction, AgentFinish
        from langchain_core.callbacks.base import BaseCallbackHandler
        from langchain_core.documents import Document
    except ImportError:  # langchain_core ausente — não há o que mapear
        return

    import sys
    import types

    def _ensure(name: str, **attrs: Any) -> None:
        module = sys.modules.get(name)
        if module is None:
            module = types.ModuleType(name)
            sys.modules[name] = module
        for key, value in attrs.items():
            if not hasattr(module, key):
                setattr(module, key, value)

    _ensure("langchain.callbacks")
    _ensure("langchain.callbacks.base", BaseCallbackHandler=BaseCallbackHandler)
    _ensure("langchain.schema")
    _ensure("langchain.schema.agent", AgentAction=AgentAction, AgentFinish=AgentFinish)
    _ensure("langchain.schema.document", Document=Document)


class LangfuseService:
    """Fachada para o Langfuse. Vira no-op quando desabilitado."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: Any | None = None
        self._handler: Any | None = None
        if settings.langfuse_active:
            self._init_client()

    def _init_client(self) -> None:
        # Exporta as credenciais para o ambiente: o CallbackHandler do Langfuse v3/v4 as lê
        # de lá, e o construtor do client v2 também as aceita explicitamente abaixo.
        import os

        os.environ.setdefault("LANGFUSE_PUBLIC_KEY", self._settings.langfuse_public_key or "")
        os.environ.setdefault("LANGFUSE_SECRET_KEY", self._settings.langfuse_secret_key or "")
        os.environ.setdefault("LANGFUSE_HOST", self._settings.langfuse_host)

        try:
            from langfuse import Langfuse

            self._client = Langfuse(
                public_key=self._settings.langfuse_public_key,
                secret_key=self._settings.langfuse_secret_key,
                host=self._settings.langfuse_host,
            )
            logger.info("langfuse_enabled", host=self._settings.langfuse_host)
        except Exception as exc:  # noqa: BLE001 - observabilidade nunca deve derrubar a app
            logger.warning("langfuse_init_failed", error=str(exc))
            self._client = None
            self._handler = None
            return

        # O CallbackHandler do LangChain é best-effort: ele adiciona sub-spans das chamadas
        # ao LLM dentro da trace. Versões recentes do langchain movem/removem módulos que o
        # handler v2 importa — se isso falhar, o tracing explícito (client.trace) continua
        # funcionando, então NÃO derrubamos o client por causa do handler.
        try:
            self._handler = self._build_handler()
        except Exception as exc:  # noqa: BLE001
            logger.warning("langfuse_handler_unavailable", error=str(exc))
            self._handler = None

    def _build_handler(self) -> Any:
        """Constrói o ``CallbackHandler`` lidando com as mudanças de API entre versões.

        * Langfuse v3/v4: ``from langfuse.langchain import CallbackHandler`` (sem args; lê env).
        * Langfuse v2:    ``from langfuse.callback import CallbackHandler`` (recebe as chaves).
        """
        try:
            from langfuse.langchain import CallbackHandler

            return CallbackHandler()
        except ImportError:
            _install_langchain_compat()
            from langfuse.callback import CallbackHandler

            return CallbackHandler(
                public_key=self._settings.langfuse_public_key,
                secret_key=self._settings.langfuse_secret_key,
                host=self._settings.langfuse_host,
            )

    @property
    def enabled(self) -> bool:
        """True quando o tracing está ativo (client criado), independente do callback handler."""
        return self._client is not None

    def callback_handler(self) -> Any | None:
        """Retorna o ``CallbackHandler`` do LangChain (ou ``None`` se indisponível)."""
        return self._handler

    def start_trace(
        self,
        name: str,
        input: dict,
        metadata: dict | None = None,
        *,
        session_id: str | None = None,
        user_id: str | None = None,
        tags: list[str] | None = None,
    ) -> Any | None:
        """Abre uma trace no Langfuse para o bloco de trabalho indicado.

        ``session_id`` agrupa múltiplas traces de uma mesma conversa na aba **Sessions**
        (use o ``thread_id``); ``user_id`` habilita as analytics por usuário; ``tags``
        permite filtrar traces na UI/métricas.

        Retorna o objeto trace (para atualizar com output/scores depois) ou ``None`` se
        desabilitado.
        """
        if self._client is None:
            return None
        try:
            return self._client.trace(
                name=name,
                input=input,
                metadata=metadata or {},
                session_id=session_id,
                user_id=user_id,
                tags=tags,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("langfuse_trace_start_failed", error=str(exc))
            return None

    def score(
        self,
        trace: Any,
        *,
        name: str,
        value: float | str,
        data_type: str | None = None,
        comment: str | None = None,
    ) -> None:
        """Anexa um score (métrica de qualidade) à trace.

        ``value`` deve ser ``float`` para scores ``NUMERIC``/``BOOLEAN`` (1.0/0.0) e ``str``
        para ``CATEGORICAL``. No-op quando a trace é ``None`` (Langfuse desabilitado).
        """
        if trace is None:
            return
        try:
            trace.score(name=name, value=value, data_type=data_type, comment=comment)
        except Exception as exc:  # noqa: BLE001
            logger.warning("langfuse_score_failed", error=str(exc))

    def end_trace(self, trace: Any, output: dict, metadata: dict | None = None) -> None:
        """Fecha a trace com o output final."""
        if trace is None:
            return
        try:
            trace.update(output=output, metadata=metadata or {})
        except Exception as exc:  # noqa: BLE001
            logger.warning("langfuse_trace_end_failed", error=str(exc))

    def flush(self) -> None:
        """Garante o envio dos eventos pendentes (chamar no shutdown)."""
        if self._client is not None:
            try:
                self._client.flush()
            except Exception as exc:  # noqa: BLE001
                logger.warning("langfuse_flush_failed", error=str(exc))
