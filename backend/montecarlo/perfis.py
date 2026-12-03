"""Classes de ativos e perfis de investimento do BTG Portfolio Solutions (SPEC §4.13, ADR 0009).

Fonte: "PortfolioSolutions - Multiclasses Nov26.pdf", p. 18 (alocação estratégica local por
perfil, target de retorno e volatilidade esperada) e p. 27–39 (instrumentos de cada perfil).
Cada série da base é mapeada para uma classe e um sub-bucket do BTG; cada perfil vira uma
carteira sobre as séries simuláveis.

Revisão 26/11/2026: a classe de cada série vem da tabela que o BTG mandou com a base de 12
séries (`CLASSE_DA_SERIE`, com a observação do parceiro); o crédito privado ganhou série
própria (IDA DI para CDI+, IDA IPCA para IPCA+) e o Retorno absoluto volta ao IHFA.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from montecarlo.dados import SIMULAVEIS
from montecarlo.erros import MotorErro

CLASSES: dict[str, str] = {
    "pos_fixado": "Renda fixa pós-fixado",
    "inflacao": "Renda fixa inflação",
    "pre_fixado": "Renda fixa pré-fixado",
    "moedas": "Moedas",
    "retorno_absoluto": "Retorno absoluto",
    "renda_variavel": "Renda variável",
}

# Série da base → (classe do BTG, observação do BTG / sub-bucket equivalente na p. 18).
# Tabela enviada pelo BTG em 26/11/2026 junto com a base de 12 séries. "Renda variável
# internacional" (S&P BRL) e "Câmbio" (BRL) do material entram como `renda_variavel` e `moedas`.
CLASSE_DA_SERIE: dict[str, tuple[str, str]] = {
    "CDI": ("pos_fixado", "Risco soberano; liquidez (PS Liquidez, D+0)"),
    "IDA DI": ("pos_fixado", "Crédito privado CDI+ (IDA DI)"),
    "IRF-M": ("pre_fixado", "Soberano, duration curta (0% estratégico no BTG)"),
    "IMA-B5": ("inflacao", "Soberano, duration curta (Tesouro IPCA curto)"),
    "IMA-B": ("inflacao", "Soberano, duration média (agregado IMA-B)"),
    "IMA-B5+": ("inflacao", "Soberano, duration longa (Tesouro IPCA longo)"),
    "IDA IPCA": ("inflacao", "Crédito privado IPCA+ (IDA IPCA)"),
    "IHFA": ("retorno_absoluto", "Fundos multimercados"),
    "IBOV": ("renda_variavel", "Brasil, índice (passivo)"),
    "BTG ALPHA": ("renda_variavel", "Brasil, fundos de ações de gestão ativa (FIA)"),
    "S&P BRL": ("renda_variavel", "Internacional: S&P 500 com hedge cambial, em BRL"),
    "BRL": ("moedas", "Câmbio: dólar-real (0% estratégico no BTG)"),
}


@dataclass(frozen=True)
class Perfil:
    """Alocação estratégica de um perfil do BTG, em decimal do PL.

    Os sub-buckets vêm da p. 18 do material: Pós-fixado = liquidez + crédito privado CDI+;
    Inflação = duration curta + duration longa + crédito privado IPCA+; Renda variável =
    global em BRL + Brasil (long only / long biased).
    """

    id: str
    nome: str
    liquidez: float
    credito_pos: float
    inflacao_curta: float
    inflacao_longa: float
    credito_ipca: float
    retorno_absoluto: float
    rv_global: float
    rv_brasil: float
    target_cdi_mais: float  # p.p. acima do CDI, em decimal (0,02 = CDI + 2)
    vol_esperada: float

    @property
    def classes(self) -> dict[str, float]:
        return {
            "pos_fixado": self.liquidez + self.credito_pos,
            "inflacao": self.inflacao_curta + self.inflacao_longa + self.credito_ipca,
            "pre_fixado": 0.0,
            "moedas": 0.0,
            "retorno_absoluto": self.retorno_absoluto,
            "renda_variavel": self.rv_global + self.rv_brasil,
        }


PERFIS: dict[str, Perfil] = {
    p.id: p
    for p in (
        Perfil("P1", "Perfil 1", 0.30, 0.35, 0.10, 0.00, 0.15, 0.10, 0.000, 0.000, 0.010, 0.010),
        Perfil("P2", "Perfil 2", 0.175, 0.25, 0.075, 0.025, 0.20, 0.20, 0.025, 0.05, 0.015, 0.025),
        Perfil("P3", "Perfil 3", 0.15, 0.20, 0.05, 0.05, 0.20, 0.20, 0.05, 0.10, 0.020, 0.040),
        Perfil("P4", "Perfil 4", 0.15, 0.10, 0.05, 0.075, 0.20, 0.20, 0.05, 0.175, 0.030, 0.055),
        Perfil("P5", "Perfil 5", 0.15, 0.00, 0.05, 0.10, 0.20, 0.20, 0.075, 0.225, 0.035, 0.070),
    )
}


def carteira_do_perfil(perfil_id: str, simulaveis: tuple[str, ...] = SIMULAVEIS) -> pd.Series:
    """Carteira do perfil do BTG sobre as séries simuláveis da base.

    Regras de mapeamento (ADR 0009, revisão 26/11/2026 com a base de 12 séries):
    - Pós-fixado: liquidez → CDI; crédito privado CDI+ → IDA DI (fallback CDI).
    - Inflação: duration curta → IMA-B5; duration longa → IMA-B5+ (fallback IMA-B); crédito
      privado IPCA+ → IDA IPCA (fallback IMA-B, depois IMA-B5).
    - Retorno absoluto → IHFA; se o IHFA não for simulável, o peso vai para a liquidez (CDI),
      a opção que manteve a volatilidade do perfil mais perto da esperada pelo BTG na S3.
    - Renda variável: global em BRL → S&P BRL (fallback IBOV); Brasil → IBOV e BTG ALPHA em
      partes iguais (só IBOV se o BTG ALPHA não for simulável).
    - Pré-fixado e Moedas: 0% estratégico no BTG; IRF-M e BRL ficam com zero. O IMA-B só
      entra como fallback.

    Devolve uma Series sobre `simulaveis` (zeros incluídos), somando 1, com 4 casas.
    """
    if perfil_id not in PERFIS:
        raise MotorErro(
            f"Perfil {perfil_id!r} não existe. Os perfis são {list(PERFIS)}.",
            code="perfil_desconhecido",
            details={"perfil": perfil_id, "disponiveis": list(PERFIS)},
        )
    p = PERFIS[perfil_id]
    disp = set(simulaveis)
    w: dict[str, float] = {s: 0.0 for s in simulaveis}

    def por(serie: str, valor: float, *alternativas: str) -> None:
        """Soma `valor` na primeira série disponível entre `serie` e as alternativas, nessa ordem."""
        for candidata in (serie, *alternativas):
            if candidata in disp:
                w[candidata] += valor
                return
        raise MotorErro(
            f"O perfil {perfil_id} precisa da série {serie} (ou {list(alternativas)}), que não está entre as simuláveis.",
            code="perfil_sem_serie",
            details={"perfil": perfil_id, "serie": serie, "alternativas": list(alternativas), "simulaveis": list(simulaveis)},
        )

    por("CDI", p.liquidez)
    por("IDA DI", p.credito_pos, "CDI")
    por("IMA-B5", p.inflacao_curta)
    por("IMA-B5+", p.inflacao_longa, "IMA-B")
    por("IDA IPCA", p.credito_ipca, "IMA-B", "IMA-B5")
    por("S&P BRL", p.rv_global, "IBOV")
    if "BTG ALPHA" in disp:
        por("IBOV", p.rv_brasil / 2)
        por("BTG ALPHA", p.rv_brasil / 2)
    else:
        por("IBOV", p.rv_brasil)
    # Retorno absoluto → IHFA; sem ele entre as simuláveis, o peso fica em liquidez (CDI).
    por("IHFA", p.retorno_absoluto, "CDI")

    serie = pd.Series(w, index=list(simulaveis), dtype=float)
    serie = serie / serie.sum()
    arredondada = serie.round(4)
    # ajusta a maior posição para a soma fechar exatamente em 1 depois do arredondamento
    arredondada[arredondada.idxmax()] += 1.0 - float(arredondada.sum())
    return arredondada.round(4)


def perfil_mais_proximo(volatilidade: float) -> Perfil:
    """O perfil do BTG cuja volatilidade esperada está mais perto da volatilidade dada."""
    return min(PERFIS.values(), key=lambda p: abs(p.vol_esperada - float(volatilidade)))


def alvos_dos_perfis(rf: float) -> list[dict]:
    """Pontos-alvo (volatilidade esperada, CDI + target) de cada perfil, para o gráfico."""
    return [
        {"id": p.id, "nome": p.nome, "volatilidade": p.vol_esperada, "retorno": float(rf) + p.target_cdi_mais,
         "target_cdi_mais": p.target_cdi_mais}
        for p in PERFIS.values()
    ]


def classe_total(pesos: pd.Series) -> dict[str, float]:
    """Soma dos pesos por classe do BTG."""
    total = {c: 0.0 for c in CLASSES}
    for serie, peso in pesos.items():
        classe = CLASSE_DA_SERIE.get(str(serie), (None, None))[0]
        if classe is not None:
            total[classe] += float(peso)
    return total


def pisos_por_ativo(pesos_base: np.ndarray, peso_minimo: float) -> np.ndarray:
    """Piso por ativo para a fronteira e a nuvem (ADR 0008): mín(peso_minimo, peso informado).

    Todo ativo selecionado (peso > 0) fica com no mínimo `peso_minimo`; se o gestor informou
    menos que isso, o piso é o próprio peso informado, para a carteira dele continuar viável.
    Ativos com 0% ficam com piso 0 (fora do sorteio e da fronteira).
    """
    w = np.asarray(pesos_base, dtype=float)
    return np.where(w > 0, np.minimum(float(peso_minimo), w), 0.0)
