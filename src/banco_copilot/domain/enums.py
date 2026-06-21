"""Enums do domínio bancário."""

from __future__ import annotations

from enum import StrEnum


class RiskRating(StrEnum):
    """Classificação de risco (escala simplificada estilo rating interno)."""

    AA = "AA"
    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"


class OperationStatus(StrEnum):
    """Situação de uma operação de crédito."""

    ACTIVE = "ativa"
    SETTLED = "liquidada"
    OVERDUE = "inadimplente"
    RENEGOTIATED = "renegociada"


class Segment(StrEnum):
    """Segmento/carteira do cliente."""

    AGRO = "agro"
    CORPORATE = "corporate"
    SME = "pme"
    RETAIL = "varejo"


class ApprovalStatus(StrEnum):
    """Estado de uma aprovação humana de relatório."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class Intent(StrEnum):
    """Intenções suportadas pelo copilot (saída da etapa de Intent Analysis)."""

    CREDIT_EXPOSURE = "credit_exposure"
    OVERDUE_CUSTOMERS = "overdue_customers"
    PORTFOLIO_RISK = "portfolio_risk"
    CUSTOMER_PROFILE = "customer_profile"
    EXECUTIVE_SUMMARY = "executive_summary"
    BOARD_REPORT = "board_report"
    POLICY_QUESTION = "policy_question"
    UNKNOWN = "unknown"
