"""Segurança da API: autenticação JWT e rate limiting.

  * **JWT** — emissão/validação de tokens Bearer (HS256). Segredo vem de env var.
  * **Rate limiting** — via ``slowapi`` (limiter exposto para uso nas rotas).
  * **Input validation** — feita pelos modelos Pydantic nas rotas (defesa em profundidade).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from slowapi import Limiter
from slowapi.util import get_remote_address

from banco_copilot.config import Settings, get_settings

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/token")

# Limiter global; o key_func usa o IP remoto.
limiter = Limiter(key_func=get_remote_address)


def create_access_token(subject: str, settings: Settings) -> str:
    """Emite um JWT assinado para o ``subject`` (ex.: username)."""
    expire = datetime.now(UTC) + timedelta(minutes=settings.jwt_access_token_expire_minutes)
    payload: dict[str, Any] = {"sub": subject, "exp": expire}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def authenticate_user(username: str, password: str, settings: Settings) -> bool:
    """Valida credenciais contra os usuários demo (slice). Em produção, integrar IdP/LDAP.

    Suporta múltiplos usuários (ver :attr:`Settings.demo_users`) para diferenciar
    identidades nas traces do Langfuse.
    """
    expected = settings.demo_users.get(username)
    return expected is not None and password == expected


def get_current_user(
    token: str = Depends(oauth2_scheme),
    settings: Settings = Depends(get_settings),
) -> str:
    """Dependência que valida o Bearer token e retorna o ``sub`` (usuário)."""
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token inválido ou expirado",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        username = payload.get("sub")
        if not username:
            raise credentials_exc
        return str(username)
    except JWTError as exc:
        raise credentials_exc from exc
