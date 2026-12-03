"""Linha de comando: gera a figura da nuvem e os resultados oficiais (SPEC §4.9).

    python -m montecarlo --saida ../docs [--n 10000] [--amplitude 0.05] [--semente 42] [--peso-minimo 0.05]

Escreve `<saida>/figures/nuvem.png` e `<saida>/evidence/resultados_oficiais.md` com a
carteira oficial (pesos iguais nas séries simuláveis) estressada na janela completa, mais a
exploração do espaço inteiro como referência (ADRs 0002 e 0003). É o que o avaliador roda
para ver o gráfico sem o frontend.

Revisão 26/11/2026: com 12 séries a 8,33% cada, o piso padrão da tela (10%) vale 8,33% em
todas e soma 100%, e a nuvem e a fronteira viram um ponto só. A evidência usa 5% por ativo
(`PISO_OFICIAL`, ajustável por `--peso-minimo`); a API e a tela continuam com 10% por padrão.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from montecarlo.dados import FIA, SIMULAVEIS
from montecarlo.estresse import estressar_carteira, resumo_estresse
from montecarlo.figura import figura_nuvem
from montecarlo.fronteira import PESO_MINIMO_PADRAO, comparar_com_fronteira, fronteira_markowitz
from montecarlo.leitura import milhar, num, pct, texto_estresse, texto_leitura
from montecarlo.motor import metricas_carteiras, simular_carteiras
from montecarlo.perfis import PERFIS, carteira_do_perfil, pisos_por_ativo
from montecarlo.regiao import ativos_isolados, borda_eficiente, melhor_sorteada
from montecarlo.mercado import preparar_mercado

TITULO = "Sacudindo os pesos da carteira informada: quanto o risco e o retorno mudam?"
AMPLITUDES = (0.02, 0.05, 0.10, 0.20)
# Piso por ativo da evidência: metade do padrão da tela, porque 12 × mín(10%, 8,33%) = 100%.
PISO_OFICIAL = 0.05


def carteira_oficial(ativos: list[str]) -> pd.Series:
    """Carteira do caso oficial: pesos iguais nas séries simuláveis (SPEC §5.3)."""
    return pd.Series(1.0 / len(ativos), index=ativos)


def _sharpe_otimo(mu, cov, rf) -> float | None:
    """Sharpe da carteira ótima pelo SLSQP, só para a evidência; None se o SciPy não existir."""
    try:
        from scipy.optimize import minimize
    except ImportError:  # pragma: no cover
        return None
    k = len(mu)
    m = mu.to_numpy()
    S = cov.to_numpy()
    res = minimize(
        lambda w: -(w @ m - rf) / np.sqrt(w @ S @ w), np.ones(k) / k, bounds=[(0, 1)] * k,
        constraints={"type": "eq", "fun": lambda w: w.sum() - 1}, method="SLSQP",
        options={"ftol": 1e-12, "maxiter": 1000},
    )
    w = res.x
    return float((w @ m - rf) / np.sqrt(w @ S @ w))


def _linhas_perfis(mu, cov, rf) -> list[str]:
    linhas = []
    for pid, p in PERFIS.items():
        w = carteira_do_perfil(pid)
        sel = [a for a in w.index if w[a] > 0]
        e = preparar_mercado(sel)
        ws = w[sel]
        ret = float(ws @ e.mu)
        vol = float(np.sqrt(ws @ e.cov @ ws))
        carteira = ", ".join(f"{a} {pct(w[a], 1)}" for a in sel)
        linhas.append(
            f"| {pid} | {carteira} | {pct(ret)} | {pct(vol)} | {num((ret - rf) * 100, 2)} p.p. | "
            f"{pct(p.vol_esperada, 1)} | CDI + {num(p.target_cdi_mais * 100, 1)} |"
        )
    return linhas


def gerar(saida: Path, n: int, amplitude: float, semente: int, peso_minimo: float = PISO_OFICIAL) -> tuple[Path, Path]:
    """Gera a figura e o relatório de resultados oficiais; devolve os dois caminhos."""
    entrada = preparar_mercado()
    mu, cov, rf = entrada.mu, entrada.cov, entrada.rf
    pesos = carteira_oficial(list(mu.index))
    t = time.perf_counter()
    pisos = pisos_por_ativo(pesos.to_numpy(), peso_minimo)  # mín(piso, peso) em cada ativo selecionado (ADR 0008)
    nuvem = estressar_carteira(pesos, mu, cov, rf, n=n, amplitude=amplitude, semente=semente, pisos=pisos)
    tempo_ms = (time.perf_counter() - t) * 1000
    resumo = resumo_estresse(nuvem, pesos, mu, cov, rf, pisos=pisos)
    borda = borda_eficiente(nuvem)
    isolados = ativos_isolados(mu, cov, rf)
    melhor = melhor_sorteada(nuvem)
    otimo = _sharpe_otimo(mu, cov, rf)
    fr = fronteira_markowitz(mu, cov, rf, pisos=pisos)
    fr_sem_piso = fronteira_markowitz(mu, cov, rf)
    comp = comparar_com_fronteira(float(resumo.base["retorno"]), float(resumo.base["volatilidade"]), fr)
    comp_sem_piso = comparar_com_fronteira(float(resumo.base["retorno"]), float(resumo.base["volatilidade"]), fr_sem_piso)

    (saida / "figures").mkdir(parents=True, exist_ok=True)
    (saida / "evidence").mkdir(parents=True, exist_ok=True)
    caminho_fig = saida / "figures" / "nuvem.png"
    figura_nuvem(nuvem, borda, isolados, rf, TITULO, fia=FIA, carteira_base=resumo.base, fronteira=fr).savefig(caminho_fig)

    linhas = [
        "# Resultados oficiais — Motor de Simulação de Monte Carlo",
        "",
        f"Gerado por `python -m montecarlo`. Janela completa ({entrada.janela_inicio} a {entrada.janela_fim}, "
        f"janela derivada da completude dos dados), {milhar(entrada.pregoes)} retornos, {len(mu)} séries "
        f"simuláveis (base do BTG de 26/11/2026; IDA IPCA com retorno ÷ 0,85), n = {milhar(n)}, "
        f"amplitude ±{pct(amplitude, 0)}, piso de {pct(peso_minimo, 0)} por ativo selecionado "
        f"(o padrão da tela, {pct(PESO_MINIMO_PADRAO, 0)}, com {len(mu)} séries a {pct(1 / len(mu), 2)} "
        f"deixaria só a carteira informada viável), semente {semente}. "
        f"Tempo da simulação: {tempo_ms:.1f} ms (linha ignorada pelo teste).",
        "",
        "## Entrada (analyze() da Sprint 2)",
        "",
        f"- Taxa livre de risco (CDI médio): {pct(rf)} a.a.",
        f"- Número de condição de Σ: {entrada.condicao:.3e}",
        "",
        "| Série | μ anual | σ anual | Sharpe isolado |",
        "|---|---:|---:|---:|",
    ]
    for s in isolados.index:
        linhas.append(
            f"| {s}{' (FIA)' if s == FIA else ''} | {pct(isolados.loc[s, 'retorno'])} | "
            f"{pct(isolados.loc[s, 'volatilidade'])} | {num(isolados.loc[s, 'sharpe'])} |"
        )
    b = resumo.base
    p = resumo.percentis
    linhas += [
        "",
        "## Carteira oficial (pesos iguais) e estresse (ADR 0007)",
        "",
        f"- Carteira informada: {pct(1 / len(mu))} em cada uma das {len(mu)} séries → retorno {pct(b['retorno'])}, "
        f"volatilidade {pct(b['volatilidade'])}, Sharpe {num(b['sharpe'], 4)}",
        f"- Nuvem (±{pct(amplitude, 0)}): volatilidade de {pct(p.loc['p5', 'volatilidade'])} a "
        f"{pct(p.loc['p95', 'volatilidade'])} (P5–P95), retorno de {pct(p.loc['p5', 'retorno'])} a "
        f"{pct(p.loc['p95', 'retorno'])}, Sharpe de {num(p.loc['p5', 'sharpe'])} a {num(p.loc['p95', 'sharpe'])}",
        f"- Sharpe máximo (melhor sorteada): {num(melhor['sharpe'], 4)}",
        f"- Variações com Sharpe maior que a informada: {pct(resumo.frac_sharpe_maior, 1)}; que a dominam "
        f"(menos risco e mais retorno): {pct(resumo.frac_domina, 1)}",
        f"- Pesos truncados em zero: {pct(resumo.frac_pesos_zerados, 2)}; desvio médio dos pesos: "
        f"{pct(resumo.desvio_medio_pesos, 2)}",
        f"- Borda eficiente: {len(borda)} pontos",
        "",
        "### Amplitude do estresse",
        "",
        "| Amplitude | Vol. P5–P95 | Retorno P5–P95 | Sharpe máximo | Sharpe > informada | Dominam | Pesos no piso | Desvio médio dos pesos | Maior desvio da média de um peso |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]

    def _linha_amplitude(a: float, piso) -> str:
        """Uma linha da tabela de amplitude; a coluna de pesos é "no piso" com piso e "zerados" sem."""
        nu = estressar_carteira(pesos, mu, cov, rf, n=n, amplitude=a, semente=semente, pisos=piso)
        r = resumo_estresse(nu, pesos, mu, cov, rf, pisos=piso)
        deslocamento = float((r.media_pesos - pesos).abs().max())
        coluna_pesos = r.frac_pesos_no_piso if piso is not None else r.frac_pesos_zerados
        return (
            f"| ±{pct(a, 0)} | {pct(r.percentis.loc['p5', 'volatilidade'])}–{pct(r.percentis.loc['p95', 'volatilidade'])} | "
            f"{pct(r.percentis.loc['p5', 'retorno'])}–{pct(r.percentis.loc['p95', 'retorno'])} | {num(nu['sharpe'].max(), 4)} | "
            f"{pct(r.frac_sharpe_maior, 1)} | {pct(r.frac_domina, 1)} | {pct(coluna_pesos, 2)} | "
            f"{pct(r.desvio_medio_pesos, 2)} | {pct(deslocamento, 2)} |"
        )

    linhas += [_linha_amplitude(a, pisos) for a in AMPLITUDES]
    linhas += [
        "",
        "### Amplitude do estresse sem piso (ADR 0007)",
        "",
        "| Amplitude | Vol. P5–P95 | Retorno P5–P95 | Sharpe máximo | Sharpe > informada | Dominam | Pesos zerados | Desvio médio dos pesos | Maior desvio da média de um peso |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
        *(_linha_amplitude(a, None) for a in AMPLITUDES),
    ]

    def _carteira_txt(c: pd.Series) -> str:
        pesos = ", ".join(f"{a} {pct(c[a], 1)}" for a in mu.index if c[a] > 0.005)
        return f"{pct(c['retorno'])} a.a., {pct(c['volatilidade'])} de volatilidade, Sharpe {num(c['sharpe'], 4)} ({pesos})"

    def _comp_txt(c) -> str:
        g = "fora do alcance" if c.ganho_retorno_mesmo_risco is None else f"+{num(c.ganho_retorno_mesmo_risco * 100, 2)} p.p. ({pct(c.retorno_fronteira_mesmo_risco)})"
        r_ = "fora do alcance" if c.reducao_vol_mesmo_retorno is None else f"−{num(c.reducao_vol_mesmo_retorno * 100, 2)} p.p. ({pct(c.vol_fronteira_mesmo_retorno)})"
        return f"no mesmo risco, a fronteira rende {g}; no mesmo retorno, tem {r_} de volatilidade"

    linhas += [
        "",
        f"## Fronteira de Markowitz (ADR 0008), piso de {pct(peso_minimo, 0)} em cada ativo selecionado",
        "",
        f"- Variância mínima: {_carteira_txt(fr.variancia_minima)}",
        f"- Máximo Sharpe: {_carteira_txt(fr.maximo_sharpe)}",
        f"- Fronteira: {len(fr.pontos)} pontos, volatilidade de {pct(fr.pontos['volatilidade'].min())} a "
        f"{pct(fr.pontos['volatilidade'].max())}, retorno até {pct(fr.pontos['retorno'].max())}",
        f"- Carteira informada × fronteira: {_comp_txt(comp)}",
        "",
        "### Sem piso (referência: o problema do Otimizador do grupo)",
        "",
        f"- Variância mínima: {_carteira_txt(fr_sem_piso.variancia_minima)}",
        f"- Máximo Sharpe: {_carteira_txt(fr_sem_piso.maximo_sharpe)}",
        f"- Carteira informada × fronteira: {_comp_txt(comp_sem_piso)}",
        "",
        "## Perfis do BTG nas séries simuláveis (ADR 0009)",
        "",
        "| Perfil | Carteira-modelo | μ | σ | CDI + | σ esperada (BTG) | Target (BTG) |",
        "|---|---|---:|---:|---:|---:|---:|",
        *_linhas_perfis(mu, cov, rf),
        "",
        "## Exploração do espaço inteiro (referência: ADRs 0002 e 0003)",
        "",
        "Nuvem sem carteira informada, pesos sorteados sobre todas as alocações possíveis.",
        "",
        "| Sorteio | Vol. mínima | Vol. máxima | Vol. média | Sharpe máximo | Maior peso (média) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    k = len(mu)
    U = np.random.default_rng(semente).random((n, k))
    W = U / U.sum(axis=1, keepdims=True)
    r_, v_, s_ = metricas_carteiras(W, mu.to_numpy(), cov.to_numpy(), rf)
    linhas.append(
        f"| Uniforme ÷ soma | {pct(v_.min(), 3)} | {pct(v_.max())} | {pct(v_.mean())} | "
        f"{num(np.nanmax(s_), 4)} | {num(W.max(axis=1).mean(), 2)} |"
    )
    for a in (1.0, 0.3, 0.1):
        nu = simular_carteiras(mu, cov, rf, n=n, alpha=a, semente=semente)
        Wa = nu[list(mu.index)].to_numpy()
        linhas.append(
            f"| Dirichlet α = {num(a, 1)} | {pct(nu['volatilidade'].min(), 3)} | "
            f"{pct(nu['volatilidade'].max())} | {pct(nu['volatilidade'].mean())} | "
            f"{num(nu['sharpe'].max(), 4)} | {num(Wa.max(axis=1).mean(), 2)} |"
        )
    linhas += ["", "### Convergência do Sharpe máximo (Dirichlet α = 1)", ""]
    for n_ in (100, 1_000, 10_000, 100_000):
        nu = simular_carteiras(mu, cov, rf, n=n_, alpha=1.0, semente=semente)
        linhas.append(f"- n = {milhar(n_)}: {num(nu['sharpe'].max(), 4)}")
    if otimo is not None:
        linhas.append(f"- Carteira ótima (SLSQP, oráculo dos testes): {num(otimo, 4)}")
    nuvem_global = simular_carteiras(mu, cov, rf, n=n, alpha=1.0, semente=semente)
    linhas += [
        "",
        "## Leitura",
        "",
        "**Estresse da carteira informada:** " + texto_estresse(resumo, amplitude, n, isolados, fia=FIA),
        "",
        "**Espaço inteiro (referência):** "
        + texto_leitura(nuvem_global, borda_eficiente(nuvem_global), isolados, rf, otimo, fia=FIA),
        "",
    ]
    caminho_md = saida / "evidence" / "resultados_oficiais.md"
    caminho_md.write_text("\n".join(linhas), encoding="utf-8")
    return caminho_fig, caminho_md


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m montecarlo", description=__doc__)
    parser.add_argument("--saida", required=True, help="pasta onde ficam figures/ e evidence/")
    parser.add_argument("--n", type=int, default=10_000)
    parser.add_argument("--amplitude", type=float, default=0.05, help="desvio do ruído nos pesos (0,05 = ±5 p.p.)")
    parser.add_argument("--semente", type=int, default=42)
    parser.add_argument(
        "--peso-minimo", type=float, default=PISO_OFICIAL,
        help=f"piso por ativo selecionado na nuvem e na fronteira (padrão {PISO_OFICIAL}; a tela usa {PESO_MINIMO_PADRAO})",
    )
    args = parser.parse_args(argv)
    fig, md = gerar(Path(args.saida), args.n, args.amplitude, args.semente, args.peso_minimo)
    print(f"figura: {fig}\nresultados: {md}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
