"""Otimizador de Carteira com Fronteira Eficiente (Sprint 3).

Lê a base de dados do parceiro e, com SLSQP, encontra a carteira de variância mínima global,
a de máximo Índice de Sharpe e a Fronteira Eficiente das 7 classes de ativo (SPEC.md).
"""

try:
    import market_data_pipeline  # noqa: F401
except ImportError as exc:  # pragma: no cover - só dispara em instalação incompleta
    raise ImportError(
        "O módulo depende do Coletor da Sprint 1 e do módulo da Sprint 2. Rode "
        "`pip install -r requirements.txt` dentro da pasta do módulo."
    ) from exc

from otimizador.base import CDI, CLASSES, FIM_JANELA, INICIO_JANELA, BaseCarregada, carregar_base
from otimizador.carteiras import (
    Carteira,
    carteira_maximo_sharpe,
    carteira_variancia_minima,
    metricas_carteira,
    ponto_fronteira,
)
from otimizador.entrada import validar_entrada
from otimizador.erros import OtimizadorErro
from otimizador.estabilidade import estabilidade
from otimizador.fronteira import fronteira_eficiente
from otimizador.grafico import grafico_final
from otimizador.nuvem import nuvem_aleatoria
from otimizador.otimizacao import ResultadoOtimizacao, otimizar
from otimizador.relatorio import tabela_comparativa

__all__ = [
    "CDI",
    "CLASSES",
    "FIM_JANELA",
    "INICIO_JANELA",
    "BaseCarregada",
    "Carteira",
    "OtimizadorErro",
    "ResultadoOtimizacao",
    "carregar_base",
    "carteira_maximo_sharpe",
    "carteira_variancia_minima",
    "estabilidade",
    "fronteira_eficiente",
    "grafico_final",
    "metricas_carteira",
    "nuvem_aleatoria",
    "otimizar",
    "ponto_fronteira",
    "tabela_comparativa",
    "validar_entrada",
]

__version__ = "0.1.0"
