"""Rotas de clientes (consulta direta, protegidas por JWT)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from banco_copilot.api.deps import get_customer_repository
from banco_copilot.api.security import get_current_user
from banco_copilot.domain.models import Customer
from banco_copilot.repositories.customer_repository import CustomerRepository

router = APIRouter(prefix="/customers", tags=["clientes"])


@router.get("", response_model=list[Customer])
async def list_customers(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    repo: CustomerRepository = Depends(get_customer_repository),
    _user: str = Depends(get_current_user),
) -> list[Customer]:
    """Lista clientes com paginação."""
    return await repo.list_customers(limit=limit, offset=offset)


@router.get("/{customer_id}", response_model=Customer)
async def get_customer(
    customer_id: int,
    repo: CustomerRepository = Depends(get_customer_repository),
    _user: str = Depends(get_current_user),
) -> Customer:
    """Recupera um cliente por ID."""
    customer = await repo.get_by_id(customer_id)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cliente não encontrado")
    return customer
