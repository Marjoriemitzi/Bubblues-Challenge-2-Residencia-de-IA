"""Perfil (persona) usado para adaptar o tom do texto e a cadencia da voz (RNF03)."""

from __future__ import annotations

from typing import Any


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def resolver_perfil(state: Any) -> str:
    """`helena`, `carla` ou `neutro`: `user_profile` explicito ou, sem ele, os requisitos de acessibilidade."""
    perfil = str(state.get("user_profile") or "").lower()
    for nome in ("helena", "carla"):
        if nome in perfil:
            return nome
    acessibilidade = _get(state.get("structured_request"), "accessibility_requirements")
    if _get(acessibilidade, "wheelchair_required", False) or _get(acessibilidade, "elder_friendly", False):
        return "helena"
    return "neutro"
