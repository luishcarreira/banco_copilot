"""Testes de cache distribuído: hit/miss nos repositórios e degradação sem Redis."""

from __future__ import annotations

from decimal import Decimal

import pytest

from banco_copilot.config import Settings
from banco_copilot.repositories.credit_repository import CreditRepository
from banco_copilot.repositories.customer_repository import CustomerRepository
from banco_copilot.repositories.risk_repository import RiskRepository
from tests.conftest import FakeCacheService


# ─── Helpers ────────────────────────────────────────────────────────────────


def make_settings(**overrides) -> Settings:
    base = dict(
        llm_enabled=False, openai_api_key=None, rag_enabled=False,
        langfuse_public_key=None, langfuse_secret_key=None,
        demo_username="analista", demo_password="copilot123",
        jwt_secret_key="test-secret",
        redis_enabled=True, redis_url="redis://localhost:6379/0",
    )
    base.update(overrides)
    return Settings(**base)


# ─── CustomerRepository ──────────────────────────────────────────────────────


async def test_customer_get_by_id_populates_cache(db_session):
    cache = FakeCacheService()
    settings = make_settings()
    repo = CustomerRepository(db_session, cache=cache, settings=settings)

    customer = await repo.get_by_id(1)
    assert customer is not None
    assert "bc:customer:1" in cache._store


async def test_customer_get_by_id_cache_hit(db_session):
    cache = FakeCacheService()
    settings = make_settings()
    repo = CustomerRepository(db_session, cache=cache, settings=settings)

    first = await repo.get_by_id(1)
    # Corrompemos a sessão para garantir que a segunda chamada não bate no banco
    await db_session.close()

    second = await repo.get_by_id(1)
    assert second is not None
    assert second.id == first.id
    assert second.name == first.name


async def test_customer_list_populates_cache(db_session):
    cache = FakeCacheService()
    settings = make_settings()
    repo = CustomerRepository(db_session, cache=cache, settings=settings)

    customers = await repo.list_customers(limit=10, offset=0)
    assert len(customers) > 0
    assert "bc:customers:10:0" in cache._store


async def test_customer_no_cache_when_disabled(db_session):
    settings = make_settings()
    repo = CustomerRepository(db_session, cache=None, settings=settings)

    customer = await repo.get_by_id(1)
    assert customer is not None


# ─── CreditRepository ────────────────────────────────────────────────────────


async def test_credit_operations_populates_cache(db_session):
    cache = FakeCacheService()
    settings = make_settings()
    repo = CreditRepository(db_session, cache=cache, settings=settings)

    ops = await repo.list_operations_by_customer(1)
    assert len(ops) > 0
    assert "bc:credit:1" in cache._store


async def test_credit_operations_cache_hit(db_session):
    cache = FakeCacheService()
    settings = make_settings()
    repo = CreditRepository(db_session, cache=cache, settings=settings)

    first = await repo.list_operations_by_customer(1)
    await db_session.close()

    second = await repo.list_operations_by_customer(1)
    assert len(second) == len(first)
    assert second[0].id == first[0].id


async def test_exposure_above_populates_cache(db_session):
    cache = FakeCacheService()
    settings = make_settings()
    repo = CreditRepository(db_session, cache=cache, settings=settings)

    threshold = Decimal("1000000")
    result = await repo.exposure_above(threshold)
    key = f"bc:exposure:all:{threshold}"
    assert key in cache._store


async def test_portfolio_exposure_populates_cache(db_session):
    cache = FakeCacheService()
    settings = make_settings()
    repo = CreditRepository(db_session, cache=cache, settings=settings)

    total = await repo.total_portfolio_exposure()
    assert total > 0
    assert "bc:portfolio:all" in cache._store


async def test_portfolio_exposure_cache_hit(db_session):
    cache = FakeCacheService()
    settings = make_settings()
    repo = CreditRepository(db_session, cache=cache, settings=settings)

    first = await repo.total_portfolio_exposure()
    await db_session.close()

    second = await repo.total_portfolio_exposure()
    assert second == first


# ─── RiskRepository ──────────────────────────────────────────────────────────


async def test_risk_get_by_customer_populates_cache(db_session):
    cache = FakeCacheService()
    settings = make_settings()
    repo = RiskRepository(db_session, cache=cache, settings=settings)

    analysis = await repo.get_by_customer(1)
    assert analysis is not None
    assert "bc:risk:1" in cache._store


async def test_risk_get_by_customer_cache_hit(db_session):
    cache = FakeCacheService()
    settings = make_settings()
    repo = RiskRepository(db_session, cache=cache, settings=settings)

    first = await repo.get_by_customer(1)
    await db_session.close()

    second = await repo.get_by_customer(1)
    assert second is not None
    assert second.id == first.id
    assert second.rating == first.rating


async def test_risk_list_populates_cache(db_session):
    cache = FakeCacheService()
    settings = make_settings()
    repo = RiskRepository(db_session, cache=cache, settings=settings)

    analyses = await repo.list_analyses()
    assert len(analyses) > 0
    assert "bc:risk:all:all" in cache._store


# ─── TTL diferenciado ────────────────────────────────────────────────────────


async def test_ttl_values_are_distinct():
    settings = make_settings(
        redis_ttl_customer=14400,
        redis_ttl_credit=14400,
        redis_ttl_risk=86400,
        redis_ttl_exposure=7200,
    )
    assert settings.redis_ttl_risk > settings.redis_ttl_customer
    assert settings.redis_ttl_customer > settings.redis_ttl_exposure


# ─── Graceful degradation ────────────────────────────────────────────────────


async def test_cache_service_disabled_when_redis_off():
    from banco_copilot.services.cache_service import CacheService

    settings = make_settings(redis_enabled=False)
    svc = CacheService(settings)
    assert svc._client is None
    result = await svc.get("any-key")
    assert result is None
    await svc.set("any-key", "value", ttl=60)  # não deve lançar
