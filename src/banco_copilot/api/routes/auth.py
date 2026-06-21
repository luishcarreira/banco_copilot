"""Rota de autenticação: emissão de token JWT."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from banco_copilot.api.schemas import TokenResponse
from banco_copilot.api.security import authenticate_user, create_access_token
from banco_copilot.config import Settings, get_settings

router = APIRouter(tags=["auth"])


@router.post("/auth/token", response_model=TokenResponse)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    """Autentica (usuário demo) e devolve um Bearer JWT.

    Use no Swagger via "Authorize" ou:
        curl -X POST .../auth/token -d 'username=analista&password=copilot123'
    """
    if not authenticate_user(form_data.username, form_data.password, settings):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciais inválidas",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token(form_data.username, settings)
    return TokenResponse(access_token=token)
