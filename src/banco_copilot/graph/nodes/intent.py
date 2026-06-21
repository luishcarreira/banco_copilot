"""Nó de Intent Analysis.

Classifica a intenção do usuário e extrai parâmetros. Usa o LLM quando disponível
(prompt ``intent_detection``, saída JSON) e cai para uma heurística determinística baseada
em palavras-chave quando o LLM está indisponível — assim o pipeline funciona ponta a ponta
mesmo sem chave de API.
"""

from __future__ import annotations

import json
import re
from typing import Any

from banco_copilot.domain.enums import Intent
from banco_copilot.graph.dependencies import GraphDependencies
from banco_copilot.graph.state import CopilotState
from banco_copilot.prompts import load_prompt
from banco_copilot.services.llm_service import LLMUnavailableError

_SEGMENTS = ("agro", "corporate", "pme", "varejo")


def _extract_amount(text: str) -> float | None:
    """Extrai um valor monetário do texto (suporta 'milhão/milhões', 'mil', e números)."""
    lowered = text.lower()
    m = re.search(r"(\d+[.,]?\d*)\s*(milh[õo]es|milh[ãa]o|mi\b)", lowered)
    if m:
        return float(m.group(1).replace(",", ".")) * 1_000_000
    m = re.search(r"(\d+[.,]?\d*)\s*(mil)\b", lowered)
    if m:
        return float(m.group(1).replace(",", ".")) * 1_000
    m = re.search(r"r\$\s*([\d.]+)", lowered)
    if m:
        return float(m.group(1).replace(".", ""))
    return None


def _extract_days(text: str) -> int | None:
    m = re.search(r"(\d+)\s*dias", text.lower())
    return int(m.group(1)) if m else None


def _extract_segment(text: str) -> str | None:
    lowered = text.lower()
    return next((s for s in _SEGMENTS if s in lowered), None)


def _extract_customer_id(text: str) -> int | None:
    """Extrai o id de um cliente de expressões como 'cliente 12', 'cliente nº 12', 'id 12'."""
    m = re.search(r"cliente\s*(?:n[ºo°.]?\s*|id\s*)?(\d+)", text.lower())
    return int(m.group(1)) if m else None


def _heuristic_intent(question: str) -> dict[str, Any]:
    """Classificação determinística por palavras-chave (fallback sem LLM)."""
    q = question.lower()
    params: dict[str, Any] = {
        "threshold": _extract_amount(question),
        "segment": _extract_segment(question),
        "min_days": _extract_days(question),
        "customer_id": _extract_customer_id(question),
    }

    if any(w in q for w in ("inadimplent", "atraso", "vencid", "cobrança")):
        intent = Intent.OVERDUE_CUSTOMERS
    elif any(w in q for w in ("exposi", "acima de", "saldo devedor", "maior carteira")):
        intent = Intent.CREDIT_EXPOSURE
    elif any(w in q for w in ("risco", "perda esperada", "rating", "maior risco")):
        intent = Intent.PORTFOLIO_RISK
    elif any(w in q for w in ("relatório consolidado", "conselho", "board")):
        intent = Intent.BOARD_REPORT
    elif any(w in q for w in ("resumo executivo", "resumo da carteira", "panorama")):
        intent = Intent.EXECUTIVE_SUMMARY
    elif any(w in q for w in ("política", "norma", "compliance", "manual", "faq")):
        intent = Intent.POLICY_QUESTION
    elif params["customer_id"] is not None or any(
        w in q for w in ("perfil do cliente", "dossiê", "dossie")
    ):
        intent = Intent.CUSTOMER_PROFILE
    else:
        intent = Intent.UNKNOWN

    return {"intent": intent.value, "parameters": params}


def make_intent_node(deps: GraphDependencies):
    """Cria o nó de detecção de intenção vinculado às dependências."""

    async def intent_node(state: CopilotState) -> dict[str, Any]:
        question = state["question"]
        result: dict[str, Any]
        try:
            system = load_prompt("intent_detection")
            history = state.get("history", [])
            history_str = ""
            if history:
                history_str = "Histórico da conversa:\n"
                for h in history:
                    role = "Usuário" if h["role"] == "user" else "Assistente"
                    history_str += f"- {role}: {h['content']}\n"
                history_str += "\n"
            
            user_msg = f"{history_str}Nova Pergunta: {question}"
            raw = deps.llm.complete(system, user_msg, service_type="intent")
            result = json.loads(raw)
            # Garante que parâmetros mínimos existam.
            result.setdefault("parameters", {})
        except (LLMUnavailableError, json.JSONDecodeError, KeyError):
            result = _heuristic_intent(question)

        trace = state.get("trace", []) + [f"intent:{result['intent']}"]
        return {
            "intent": result["intent"],
            "parameters": result.get("parameters", {}),
            "trace": trace,
        }

    return intent_node
