# syntax=docker/dockerfile:1
# ─── Imagem da aplicação Banco Copilot (API + worker) ─────────────────────────
FROM python:3.11-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependências de sistema mínimas (build de wheels nativas).
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential curl \
    && rm -rf /var/lib/apt/lists/*

# Instala o pacote primeiro (camada cacheável de dependências).
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --upgrade pip && pip install ".[mcp]"

# Código restante (prompts já vão em src; docs para RAG e db scripts no compose).
COPY docs ./docs

# Usuário não-root (segurança).
RUN useradd --create-home appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Default: sobe a API. O serviço "worker" sobrescreve o command no compose.
CMD ["uvicorn", "banco_copilot.main:app", "--host", "0.0.0.0", "--port", "8000"]
