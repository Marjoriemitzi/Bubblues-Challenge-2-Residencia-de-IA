"""Configuracao comum dos testes do backend.

Sem APP_ENV o backend assume producao e recusa o segredo JWT de exemplo; os testes rodam como "test".
"""

from __future__ import annotations

import os

os.environ.setdefault("APP_ENV", "test")
