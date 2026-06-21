"""Carregamento de prompts versionados em arquivos ``.md``.

Manter prompts em arquivos separados (fora do código) facilita revisão, versionamento e
iteração de prompt engineering sem tocar na lógica.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

_PROMPTS_DIR = Path(__file__).parent


@lru_cache
def load_prompt(name: str) -> str:
    """Carrega o conteúdo de ``prompts/<name>.md`` (cacheado)."""
    path = _PROMPTS_DIR / f"{name}.md"
    if not path.exists():
        raise FileNotFoundError(f"Prompt não encontrado: {path}")
    return path.read_text(encoding="utf-8").strip()
