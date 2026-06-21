"""Entidades de domínio expressas como modelos Pydantic.

Estes modelos são o "contrato" interno da aplicação: repositories os retornam, skills os
consomem e a API os serializa. Mantê-los em Pydantic dá validação + type hints + OpenAPI.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from banco_copilot.domain.enums import ApprovalStatus, OperationStatus, RiskRating, Segment


class Customer(BaseModel):
    """Cliente da instituição financeira."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    document: str = Field(description="CNPJ/CPF mascarado")
    name: str
    segment: Segment
    relationship_manager: str
    city: str
    state: str
    annual_revenue: Decimal = Field(description="Faturamento anual estimado (BRL)")


class CreditOperation(BaseModel):
    """Operação de crédito contratada por um cliente."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: int
    product: str
    contracted_amount: Decimal
    outstanding_balance: Decimal = Field(description="Saldo devedor atual (BRL)")
    interest_rate: Decimal = Field(description="Taxa de juros a.a. (%)")
    status: OperationStatus
    disbursement_date: date
    maturity_date: date


class RiskAnalysis(BaseModel):
    """Análise de risco consolidada de um cliente."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: int
    rating: RiskRating
    probability_of_default: Decimal = Field(description="PD em fração (0-1)")
    exposure_at_default: Decimal
    loss_given_default: Decimal = Field(description="LGD em fração (0-1)")
    analysis_date: date


class OverdueInstallment(BaseModel):
    """Parcela vencida (atraso) de uma operação."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    operation_id: int
    customer_id: int
    due_date: date
    amount: Decimal
    days_overdue: int


# ─── Agregados / DTOs de leitura ────────────────────────────────────────────────


class CustomerExposure(BaseModel):
    """Exposição agregada de um cliente (soma dos saldos devedores)."""

    customer_id: int
    customer_name: str
    segment: Segment
    total_exposure: Decimal
    operations_count: int


class OverdueCustomer(BaseModel):
    """Cliente inadimplente, com agregação de atraso."""

    customer_id: int
    customer_name: str
    segment: Segment
    overdue_amount: Decimal
    max_days_overdue: int
    installments_count: int


class ReportApproval(BaseModel):
    """Relatório retido aguardando aprovação humana."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    thread_id: str | None
    question: str
    report: str
    intent: str | None
    status: ApprovalStatus
    reviewer: str | None = None
    reviewer_notes: str | None = None
    created_at: datetime
    reviewed_at: datetime | None = None


class PortfolioRisk(BaseModel):
    """Métricas de risco agregadas de uma carteira."""

    total_exposure: Decimal
    expected_loss: Decimal = Field(description="Perda esperada = Σ(PD·LGD·EAD)")
    expected_loss_ratio: Decimal = Field(description="Perda esperada / exposição total")
    customers_analyzed: int
    rating_distribution: dict[str, int]
