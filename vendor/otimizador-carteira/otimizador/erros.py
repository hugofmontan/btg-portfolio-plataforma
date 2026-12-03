"""Erro do módulo: entrada fora do contrato (SPEC §4.9).

O módulo recusa a entrada em vez de corrigi-la, como o `RiskInputError` da Sprint 2: um
número errado que sai com status de sucesso chega ao gestor como se fosse verdade.
"""

from __future__ import annotations

from market_data_pipeline.exceptions import PipelineError


class OtimizadorErro(PipelineError):
    """Entrada recusada pelo otimizador. `code` identifica a regra; `details` traz o caso."""

    def __init__(self, message: str, *, code: str, details: dict | None = None):
        super().__init__(message, code=code, details=details)
