"""Compliance Agent — valida regras e restrições sobre a resposta gerada.

Aplica primeiro verificações determinísticas (heurísticas de compliance) como **gate duro**
e, quando um LLM está disponível, complementa com validação semântica via o prompt
``compliance_validation`` (saída JSON). O bloqueio determinístico sempre prevalece: o LLM pode
adicionar observações e/ou reprovar, mas nunca liberar uma resposta já barrada (ex.: documento
não mascarado). Sem LLM ativo, o comportamento é idêntico ao determinístico.
"""

from __future__ import annotations

import json
import re

from banco_copilot.prompts import load_prompt
from banco_copilot.services.llm_service import LLMService, LLMUnavailableError

# Detecta documentos não mascarados (CPF/CNPJ completos) que não deveriam vazar.
_UNMASKED_DOC = re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b|\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b")

# Termos que sugerem decisão de crédito (exigem aprovação humana — human-in-the-loop).
_DECISION_TERMS = ("aprovar crédito", "negar crédito", "conceder limite", "rejeitar proposta")


class ComplianceAgent:
    """Valida a resposta final contra regras internas (determinístico + LLM opcional)."""

    def validate(
        self,
        question: str,
        response_text: str,
        llm: LLMService | None = None,
    ) -> tuple[bool, str]:
        """Retorna ``(approved, notes)``.

        ``llm`` é opcional: quando ativo, agrega a validação semântica do LLM ao resultado
        determinístico. O gate determinístico (documento não mascarado) sempre prevalece.
        """
        notes: list[str] = []
        approved = True

        # --- Gate determinístico (hard block) ---
        if _UNMASKED_DOC.search(response_text):
            approved = False
            notes.append("Resposta contém documento não mascarado.")

        lowered = (question + " " + response_text).lower()
        if any(term in lowered for term in _DECISION_TERMS):
            notes.append("Solicitação envolve decisão de crédito — requer aprovação humana.")

        # --- Validação semântica via LLM (complementar, opcional) ---
        if llm is not None and llm.active:
            llm_approved, llm_note = self._validate_with_llm(llm, question, response_text)
            if llm_note:
                notes.append(f"[LLM] {llm_note}")
            # O LLM só pode endurecer a decisão, nunca liberar o que foi barrado.
            approved = approved and llm_approved

        return approved, "; ".join(notes) if notes else "OK"

    def _validate_with_llm(
        self, llm: LLMService, question: str, response_text: str
    ) -> tuple[bool, str]:
        """Consulta o LLM de compliance; em qualquer falha, é neutro (aprova, sem nota)."""
        try:
            system = load_prompt("compliance_validation")
            user = f"Pergunta: {question}\n\nResposta gerada:\n{response_text}"
            raw = llm.complete(system, user, service_type="compliance")
            data = json.loads(raw)
            return bool(data.get("approved", True)), str(data.get("notes", "")).strip()
        except (LLMUnavailableError, json.JSONDecodeError, KeyError, TypeError):
            return True, ""

    def requires_approval(self, question: str, response_text: str) -> bool:
        """Retorna True se o conteúdo envolve decisão de crédito e precisa de aprovação humana."""
        lowered = (question + " " + response_text).lower()
        return any(term in lowered for term in _DECISION_TERMS)
