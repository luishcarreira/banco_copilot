"""Testes dos agentes (supervisor, sql, risk, compliance)."""

from __future__ import annotations

from banco_copilot.agents.compliance_agent import ComplianceAgent
from banco_copilot.agents.risk_agent import RiskAgent
from banco_copilot.agents.sql_agent import SQLAgent
from banco_copilot.agents.supervisor_agent import SupervisorAgent
from banco_copilot.domain.enums import Intent


def test_supervisor_routes_credit_exposure_to_sql():
    route = SupervisorAgent().route(Intent.CREDIT_EXPOSURE.value)
    assert route.agent == "sql"
    assert "GetCreditExposure" in route.skills


def test_supervisor_unknown_intent_falls_back():
    route = SupervisorAgent().route("nonsense")
    assert route.agent == "sql"


async def test_sql_agent_runs_selected_data_skills(skill_ctx):
    data = await SQLAgent().retrieve(["GetCreditExposure"], {"threshold": 1_000_000}, skill_ctx)
    assert "GetCreditExposure" in data
    assert data["GetCreditExposure"]["count"] == 2


async def test_risk_agent_assess_returns_metrics_and_interpretation(skill_ctx):
    result = await RiskAgent().assess({}, skill_ctx)
    assert "metrics" in result
    assert result["interpretation"]  # não-vazio mesmo sem LLM


def test_compliance_blocks_unmasked_document():
    approved, notes = ComplianceAgent().validate("perfil", "CPF 123.456.789-00 do cliente")
    assert approved is False
    assert "mascarado" in notes


def test_compliance_flags_credit_decision():
    approved, notes = ComplianceAgent().validate("devo aprovar crédito?", "sugiro aprovar crédito")
    assert "aprovação humana" in notes


class _FakeLLM:
    """LLM falso para exercitar o caminho de validação semântica do Compliance."""

    def __init__(self, raw: str | None, active: bool = True) -> None:
        self._raw = raw
        self.active = active

    def complete(self, system: str, user: str, service_type: str = "default") -> str:
        if self._raw is None:
            from banco_copilot.services.llm_service import LLMUnavailableError

            raise LLMUnavailableError("inativo")
        return self._raw


def test_compliance_llm_can_reject():
    llm = _FakeLLM('{"approved": false, "notes": "extrapola escopo"}')
    approved, notes = ComplianceAgent().validate("pergunta", "resposta", llm)
    assert approved is False
    assert "extrapola escopo" in notes


def test_compliance_deterministic_block_overrides_llm_approval():
    # LLM aprova, mas há documento não mascarado → gate determinístico vence.
    llm = _FakeLLM('{"approved": true, "notes": "ok"}')
    approved, notes = ComplianceAgent().validate("perfil", "CPF 123.456.789-00", llm)
    assert approved is False
    assert "mascarado" in notes


def test_compliance_llm_unavailable_falls_back_to_deterministic():
    llm = _FakeLLM(None)
    approved, notes = ComplianceAgent().validate("pergunta", "resposta normal", llm)
    assert approved is True
    assert notes == "OK"


def test_compliance_inactive_llm_is_ignored():
    llm = _FakeLLM('{"approved": false, "notes": "x"}', active=False)
    approved, notes = ComplianceAgent().validate("pergunta", "resposta normal", llm)
    assert approved is True
    assert notes == "OK"
