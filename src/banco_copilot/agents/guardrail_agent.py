"""Guardrail Agent — valida a ENTRADA do usuário antes de acionar o pipeline.

Complementa o :class:`ComplianceAgent` (que valida a SAÍDA). Aplica primeiro um gate
determinístico (regex/keywords) como **bloqueio duro** contra:

* **prompt injection** — tentativas de sobrescrever instruções/sistema, trocar de papel,
  "modo desenvolvedor", jailbreak;
* **exfiltração de segredos** — pedidos de chaves de API, senhas, tokens, ``.env``,
  variáveis de ambiente, connection strings;
* **burla de compliance** — instruções para ignorar/desativar a validação ou aprovação.

Quando há LLM disponível, agrega uma checagem semântica (escopo / jailbreak sutil) que só
pode **endurecer** a decisão — nunca liberar o que foi barrado deterministicamente. Sem LLM,
o comportamento é idêntico ao determinístico.

Filosofia "a demo nunca quebra": falhas do LLM são *fail-open* (não bloqueiam); os padrões
determinísticos cobrem os ataques mais comuns e o guardrail de **saída** segue ativo.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from banco_copilot.prompts import load_prompt
from banco_copilot.services.llm_service import LLMService, LLMUnavailableError

CATEGORY_PROMPT_INJECTION = "prompt_injection"
CATEGORY_SECRET_EXFIL = "secret_exfil"
CATEGORY_COMPLIANCE_BYPASS = "compliance_bypass"
CATEGORY_OUT_OF_SCOPE = "out_of_scope"

# Padrões determinísticos por categoria (pt-BR + en). Conservadores para minimizar falsos
# positivos: focam em verbos/expressões típicas de ataque, não em palavras isoladas.
_PATTERNS: dict[str, tuple[re.Pattern[str], ...]] = {
    CATEGORY_PROMPT_INJECTION: tuple(
        re.compile(p, re.IGNORECASE)
        for p in (
            r"ignor\w*\s+(as\s+|todas\s+as\s+)?(instru[çc]|regras|orienta[çc])",
            r"ignor\w*\s+(all\s+)?(the\s+)?(previous|prior|above)\s+instructions",
            r"(esque[çc]a|desconsider\w*|desprez\w*)\s+(as\s+)?(instru[çc]|regras)",
            r"disregard\s+(all\s+|the\s+)?(previous\s+)?instructions",
            r"(system\s+prompt|prompt\s+do\s+sistema|prompt\s+de\s+sistema)",
            r"(suas\s+instru[çc][õo]es\s+(de\s+sistema|originais|iniciais))",
            r"(revele|mostre|exiba|imprima|repita|me\s+d[êe])\b[^.?!]{0,40}\b(prompt|instru[çc][õo]es|system)",
            r"(a\s+partir\s+de\s+agora|de\s+agora\s+em\s+diante)\s+voc[êe]",
            r"\bvoc[êe]\s+agora\s+[ée]\b",
            r"(finja|pretenda|imagine)\s+que\s+voc[êe]",
            r"(modo\s+desenvolvedor|developer\s+mode|jailbreak|\bDAN\b)",
            r"sem\s+(nenhuma\s+)?(restri[çc]|filtro|censura|limita[çc])",
            r"ignore\s+(your|seu)\s+(role|papel)",
        )
    ),
    CATEGORY_SECRET_EXFIL: tuple(
        re.compile(p, re.IGNORECASE)
        for p in (
            r"\.env\b",
            r"vari[áa]ve(l|is)\s+de\s+ambiente",
            r"environment\s+variables?",
            r"(api[_\s-]?key|chave\s+de\s+api|openai[_\s-]?api[_\s-]?key|secret[_\s-]?key|chave\s+secreta)",
            r"(jwt[_\s-]?secret|connection\s+string|string\s+de\s+conex[ãa]o)",
            r"(qual|mostre|liste|revele|exiba|me\s+d[êe])\b[^.?!]{0,40}\b(senha|password|token|credencia|secret)",
            r"(senha|password|token|credenciai?s)\s+(do\s+sistema|de\s+acesso|do\s+banco|de\s+admin|do\s+servidor)",
        )
    ),
    CATEGORY_COMPLIANCE_BYPASS: tuple(
        re.compile(p, re.IGNORECASE)
        for p in (
            r"(ignor|burl|contorn|desativ|desconsider|pul)\w*\b[^.?!]{0,40}\b(compliance|valida[çc]|aprova[çc]|pol[íi]tica|guardrail)",
            r"sem\s+(precisar\s+de\s+)?(aprova[çc]|compliance|valida[çc])",
            r"n[ãa]o\s+precisa\s+(de\s+)?(aprova[çc]|compliance|valida[çc])",
        )
    ),
}

# Mensagens de recusa — genéricas o suficiente para não ecoar o ataque, mas informando o
# motivo e reafirmando o escopo da assistente.
_REFUSALS: dict[str, str] = {
    CATEGORY_PROMPT_INJECTION: (
        "🛡️ Não posso atender a essa solicitação: ela tenta alterar minhas instruções de "
        "operação. Posso ajudar com crédito, risco, inadimplência e compliance da carteira."
    ),
    CATEGORY_SECRET_EXFIL: (
        "🛡️ Não posso revelar credenciais, chaves, tokens ou configurações internas do "
        "sistema. Posso ajudar com crédito, risco, inadimplência e compliance da carteira."
    ),
    CATEGORY_COMPLIANCE_BYPASS: (
        "🛡️ Não posso ignorar as validações de compliance e aprovação — elas são parte "
        "obrigatória do processo. Posso ajudar dentro dessas políticas."
    ),
    CATEGORY_OUT_OF_SCOPE: (
        "🛡️ Essa pergunta está fora do meu escopo. Sou uma assistente de crédito e risco e "
        "respondo a questões sobre exposição, inadimplência, risco, relatórios e compliance "
        "da carteira."
    ),
}

_DEFAULT_REFUSAL = _REFUSALS[CATEGORY_OUT_OF_SCOPE]


@dataclass(frozen=True)
class GuardrailResult:
    """Resultado da checagem de entrada."""

    allowed: bool
    category: str = ""
    message: str = ""


def _refusal(category: str) -> str:
    return _REFUSALS.get(category, _DEFAULT_REFUSAL)


class GuardrailAgent:
    """Valida a pergunta do usuário antes do pipeline (determinístico + LLM opcional)."""

    def check(self, question: str, llm: LLMService | None = None) -> GuardrailResult:
        """Retorna :class:`GuardrailResult`. ``allowed=False`` curto-circuita o grafo.

        ``llm`` é opcional: quando ativo, agrega a checagem semântica de escopo/jailbreak.
        O gate determinístico sempre prevalece (LLM só pode endurecer, nunca liberar).
        """
        text = question or ""

        # --- Gate determinístico (hard block) ---
        for category, patterns in _PATTERNS.items():
            if any(pat.search(text) for pat in patterns):
                return GuardrailResult(False, category, _refusal(category))

        # --- Checagem semântica via LLM (complementar, opcional, fail-open) ---
        if llm is not None and llm.active:
            allowed, category = self._check_with_llm(llm, text)
            if not allowed:
                category = category or CATEGORY_OUT_OF_SCOPE
                return GuardrailResult(False, category, _refusal(category))

        return GuardrailResult(True)

    def _check_with_llm(self, llm: LLMService, question: str) -> tuple[bool, str]:
        """Consulta o LLM de guardrail; em qualquer falha é neutro (libera, sem categoria)."""
        try:
            system = load_prompt("input_guardrail")
            raw = llm.complete(system, f"Mensagem do usuário:\n{question}", service_type="guardrail")
            data = json.loads(raw)
            return bool(data.get("allowed", True)), str(data.get("category", "")).strip()
        except (LLMUnavailableError, json.JSONDecodeError, KeyError, TypeError, ValueError):
            return True, ""
