import { useMemo, useState } from "react";
import type { LabelLayoutOptionCallback } from "echarts";
import { useECharts, type EventoGrafico, type OpcaoGrafico } from "../hooks/useECharts";
import { milhar, num, pct, pctCurto } from "../format";
import { noRegime, perfilDaVolatilidade, type Regime } from "../regime";
import { ESCALA_SHARPE, cores } from "../tema";
import type { CarteiraEscolhida, MonteCarloResposta } from "../types";

/** Margens da área do gráfico (px); à direita fica a escala do Sharpe. */
const GRID = { left: 64, right: 96, top: 56, bottom: 52 };

/** Acima deste n o ECharts usa o modo "large" (um só traço, sem cor por ponto). */
const LIMIAR_LARGE = 20000;

const NOME_NUVEM = "Variações";
/** Legenda da nuvem quando há perfil de referência: só as factíveis ficam coloridas. */
const nomeFactiveis = (perfil: string) => `Factíveis no ${perfil}`;
/** "Fronteira eficiente (Markowitz, mín. 10% por ativo selecionado)" com o piso pedido. */
function nomeFronteira(r: MonteCarloResposta): string {
  const piso = Math.round((r.parametros.peso_minimo ?? 0) * 100);
  if (piso <= 0) return "Fronteira eficiente (Markowitz, sem piso)";
  return `Fronteira eficiente (Markowitz, mín. ${piso}% por ativo selecionado)`;
}
const NOME_BORDA = "Borda da nuvem";
const NOME_INFORMADA = "Carteira informada";
const NOME_VARMIN = "Variância mínima";
const NOME_MAXSHARPE = "Máximo Sharpe";
const ROTULO_VARMIN = "Variância mínima (Markowitz)";
const ROTULO_MAXSHARPE = "Máximo Sharpe (Markowitz)";

/** Estrela de 5 pontas (o ECharts não tem símbolo de estrela embutido). */
const ESTRELA =
  "path://M50,0 L61.8,35.4 L100,35.4 L69.1,57.3 L80.9,92.7 L50,70.8 L19.1,92.7 L30.9,57.3 L0,35.4 L38.2,35.4 Z";

/** Seta circular (o mesmo desenho do "restore" do ECharts), para o botão que volta ao gráfico inteiro. */
const ICONE_RESTAURAR =
  "path://M3.8,33.4 M47,18.9h9.8V8.7 M56.3,20.1 C52.1,9,40.5,0.6,26.8,2.1C12.6,3.7,1.6,16.2,2.1,30.6 M13,41.1H3.1v10.2 M3.7,39.9c4.2,11.1,15.8,19.5,29.5,18 c14.2-1.6,25.2-14.1,24.7-28.5";

/** Ganho de retorno (decimal) até o qual a informada é tratada como já na fronteira (0,05 p.p.). */
const LIMIAR_NA_FRONTEIRA = 0.0005;

/**
 * Dados da borda da nuvem com a linha interrompida onde há faixas de volatilidade vazias
 * (salto > 2 em `faixa`): com o ruído truncado, uma variação pode cair longe da nuvem
 * (ex.: 100% CDI) e a linha não deve atravessar o vazio até ela. Um `null` no y quebra
 * a linha no ECharts. Cada ponto leva o índice da variação na nuvem (3ª dimensão).
 */
function dadosDaBorda(b: MonteCarloResposta["borda"]) {
  const pontos: (number | null)[][] = [];
  for (let i = 0; i < b.volatilidade.length; i++) {
    if (i > 0 && b.faixa && b.faixa[i] - b.faixa[i - 1] > 2) {
      pontos.push([b.volatilidade[i], null, -1]);
    }
    pontos.push([b.volatilidade[i], b.retorno[i], b.indice[i]]);
  }
  return pontos;
}

type Caixa = { x: number; y: number; width: number; height: number };

function cruza(a: Caixa, b: Caixa): boolean {
  return a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;
}

/**
 * Arranjo dos rótulos dos marcadores (o `moveOverlap` do ECharts empilha só no eixo y e,
 * aqui, não separou os rótulos). Os fixos (informada, variância mínima, máximo Sharpe)
 * registram onde ficaram; um fixo que sairia pela esquerda do canvas sobe para cima do
 * símbolo. O móvel (losango), que vem depois na lista de séries, tenta abaixo, depois
 * acima, e por fim desce até sair de baixo de quem cruza.
 */
function criarArranjoDeRotulos() {
  const ocupado = new Map<string, Caixa>();
  const fixo =
    (id: string): LabelLayoutOptionCallback =>
    (p) => {
      let dx = 0;
      let dy = 0;
      if (p.labelRect.x < 2) {
        dx = 2 - p.labelRect.x;
        dy = -(p.labelRect.height / 2 + p.rect.height / 2 + 2);
      }
      ocupado.set(id, { ...p.labelRect, x: p.labelRect.x + dx, y: p.labelRect.y + dy });
      ocupado.set(`${id}:simbolo`, { ...p.rect });
      return { dx, dy };
    };
  const movel: LabelLayoutOptionCallback = (p) => {
    const l = p.labelRect;
    const outros = [...ocupado.values()];
    const quemCruza = (dy: number) => outros.find((o) => cruza({ ...l, y: l.y + dy }, o));
    if (!quemCruza(0)) return {};
    // de baixo para cima do símbolo: altura do rótulo + símbolo + as duas distâncias
    const acima = -(l.height + p.rect.height + 16);
    if (l.y + acima >= 2 && !quemCruza(acima)) return { dy: acima };
    let dy = 0;
    for (let i = 0; i <= outros.length; i++) {
      const o = quemCruza(dy);
      if (!o) break;
      dy = o.y + o.height + 2 - l.y;
    }
    return { dy };
  };
  return { fixo, movel };
}

/** Carteira da variação `i` da nuvem. */
function variacao(r: MonteCarloResposta, i: number, rotulo?: string): CarteiraEscolhida {
  const pesos: Record<string, number> = {};
  for (const a of r.ativos) pesos[a] = r.nuvem.pesos[a]?.[i] ?? 0;
  return {
    chave: `v-${i}`,
    rotulo: rotulo ?? `Variação nº ${milhar(i + 1)}`,
    retorno: r.nuvem.retorno[i],
    volatilidade: r.nuvem.volatilidade[i],
    sharpe: r.nuvem.sharpe[i],
    pesos,
  };
}

function informada(r: MonteCarloResposta): CarteiraEscolhida {
  const b = r.carteira_base;
  return {
    chave: "informada",
    rotulo: NOME_INFORMADA,
    retorno: b.retorno,
    volatilidade: b.volatilidade,
    sharpe: b.sharpe,
    pesos: b.pesos,
  };
}

/** A melhor variação sorteada (a da nuvem inteira, ou a melhor factível com perfil). */
function melhor(r: MonteCarloResposta, indice: number, perfil?: string): CarteiraEscolhida {
  const rotulo = `Melhor variação sorteada${perfil ? ` no ${perfil}` : ""}`;
  return { ...variacao(r, indice, rotulo), chave: "melhor" };
}

/** Índice da variação na nuvem, guardado na 4ª dimensão de cada ponto. */
function indiceDaNuvem(dado: unknown): number {
  return Array.isArray(dado) && typeof dado[3] === "number" ? dado[3] : -1;
}

/** Máximo Sharpe da fronteira dentro do regime: um ponto da fronteira com rótulo próprio. */
function maximoNoRegime(r: MonteCarloResposta, k: number, regime: Regime | null): CarteiraEscolhida | null {
  const p = pontoFronteira(r, k);
  if (!p || !regime) return p;
  return { ...p, chave: "maxregime", rotulo: `${NOME_MAXSHARPE} no ${regime.perfil} (fronteira)` };
}

/** Carteira do ponto `k` (0-based) da fronteira de Markowitz; ativos fora dela ficam com 0. */
function pontoFronteira(r: MonteCarloResposta, k: number): CarteiraEscolhida | null {
  const f = r.fronteira;
  if (!f || !(k >= 0 && k < f.retorno.length)) return null;
  const pesos: Record<string, number> = {};
  for (const a of r.ativos) pesos[a] = f.pesos[a]?.[k] ?? 0;
  return {
    chave: `f-${k}`,
    rotulo: `Fronteira: ponto nº ${k + 1}`,
    retorno: f.retorno[k],
    volatilidade: f.volatilidade[k],
    sharpe: f.sharpe[k] ?? null,
    pesos,
  };
}

/** Variância mínima ou máximo Sharpe de Markowitz. */
function otimo(r: MonteCarloResposta, qual: "varmin" | "maxsharpe"): CarteiraEscolhida | null {
  const p = qual === "varmin" ? r.variancia_minima : r.maximo_sharpe;
  if (!p) return null;
  const pesos: Record<string, number> = {};
  for (const a of r.ativos) pesos[a] = p.pesos[a] ?? 0;
  return {
    chave: qual,
    rotulo: qual === "varmin" ? ROTULO_VARMIN : ROTULO_MAXSHARPE,
    retorno: p.retorno,
    volatilidade: p.volatilidade,
    sharpe: p.sharpe,
    pesos,
  };
}

/**
 * Partição da nuvem e da fronteira pelo regime de volatilidade do perfil de referência
 * (proposta "Nuvem factível por perfil", 03/12/2026). Sem regime, tudo é factível.
 */
interface Particao {
  /** índices da nuvem dentro do regime */
  factiveis: number[];
  /** índices da nuvem fora do regime */
  fora: number[];
  /** maior Sharpe da nuvem dentro do regime (o losango); null quando nenhuma cabe */
  melhorFactivel: number | null;
  /** ponto da fronteira com maior Sharpe dentro do regime (a estrela); null quando nenhum cabe */
  maxSharpeRegime: number | null;
}

function particionar(r: MonteCarloResposta, regime: Regime | null): Particao {
  const n = r.nuvem.volatilidade.length;
  const factiveis: number[] = [];
  const fora: number[] = [];
  let melhorFactivel: number | null = null;
  for (let i = 0; i < n; i++) {
    if (!regime || noRegime(r.nuvem.volatilidade[i], regime)) {
      factiveis.push(i);
      const s = r.nuvem.sharpe[i];
      const sm = melhorFactivel === null ? null : r.nuvem.sharpe[melhorFactivel];
      if (s !== null && Number.isFinite(s) && (sm === null || s > sm)) melhorFactivel = i;
    } else fora.push(i);
  }
  let maxSharpeRegime: number | null = null;
  const f = r.fronteira;
  if (regime && f) {
    f.volatilidade.forEach((v, k) => {
      const s = f.sharpe[k];
      if (s === null || !noRegime(v, regime)) return;
      const atual = maxSharpeRegime === null ? null : f.sharpe[maxSharpeRegime];
      if (atual === null || atual === undefined || s > atual) maxSharpeRegime = k;
    });
  }
  return { factiveis, fora, melhorFactivel, maxSharpeRegime };
}

/** "Factível no P3" ou "Fora do P3 · age como P4" para a volatilidade dada. */
function situacao(r: MonteCarloResposta, regime: Regime, vol: number): string {
  if (noRegime(vol, regime)) return `Factível no ${regime.perfil}`;
  const como = perfilDaVolatilidade(r.alvos_perfis, vol);
  return `Fora do ${regime.perfil}${como ? ` · age como ${como}` : ""}`;
}

/** +2,42 / −3,77 (p.p., 2 casas, sinal explícito; o menos é o sinal tipográfico). */
function ppSinal(d: number): string {
  return `${d < 0 ? "−" : "+"}${num(Math.abs(d * 100), 2)}`;
}

/** Frase da distância da informada até a fronteira, no início da linha de resumo. */
function distanciaFronteira(r: MonteCarloResposta): string | null {
  const c = r.comparacao_fronteira;
  if (!c) return null;
  const ganho = c.ganho_retorno_mesmo_risco;
  if (ganho !== null && ganho <= LIMIAR_NA_FRONTEIRA) return "A carteira informada está na fronteira.";
  const fora = "fora do alcance da fronteira";
  const risco = ganho === null ? fora : `a fronteira rende ${ppSinal(ganho)} p.p.`;
  const red = c.reducao_vol_mesmo_retorno;
  // redução positiva = a fronteira tem menos volatilidade (sinal negativo na frase)
  const retorno = red === null ? fora : `tem ${ppSinal(-red)} p.p. de volatilidade`;
  return `No mesmo risco, ${risco} · no mesmo retorno, ${retorno}`;
}

function montarOpcao(
  r: MonteCarloResposta,
  sel: CarteiraEscolhida | null,
  regime: Regime | null,
  part: Particao,
  mostrarFora: boolean,
  inteira = true,
): OpcaoGrafico {
  const c = cores();
  // com perfil, os rótulos P1–P5 ficam acima da área do gráfico: desce o topo para não encostar na legenda
  const topo = regime ? GRID.top + 18 : GRID.top;

  // laço em vez de Math.min(...arr): n pode chegar a 200.000
  let sMin = Infinity;
  let sMax = -Infinity;
  for (const s of r.nuvem.sharpe) {
    if (s === null || !Number.isFinite(s)) continue;
    if (s < sMin) sMin = s;
    if (s > sMax) sMax = s;
  }
  if (!Number.isFinite(sMin)) {
    sMin = 0;
    sMax = 1;
  }

  // [vol, ret, sharpe (null -> mínimo), i]: i = índice da variação na nuvem (pesos e tooltip)
  const ponto = (i: number) => {
    const s = r.nuvem.sharpe[i];
    return [r.nuvem.volatilidade[i], r.nuvem.retorno[i], s === null || !Number.isFinite(s) ? sMin : s, i];
  };
  const dadosNuvem: number[][] = part.factiveis.map(ponto);
  // sem nenhuma factível a nuvem cinza fica sempre à vista: é ela que explica o vazio
  const dadosFora: number[][] = regime && (mostrarFora || part.factiveis.length === 0) ? part.fora.map(ponto) : [];
  const nomeNuvem = regime ? nomeFactiveis(regime.perfil) : NOME_NUVEM;

  // ADR 0004: a melhor sorteada é sempre rotulada como "não a ótima" (figura, texto e tela);
  // com perfil de referência, é a melhor entre as factíveis
  const m =
    regime && part.melhorFactivel !== null
      ? {
          indice: part.melhorFactivel,
          retorno: r.nuvem.retorno[part.melhorFactivel],
          volatilidade: r.nuvem.volatilidade[part.melhorFactivel],
          sharpe: r.nuvem.sharpe[part.melhorFactivel] ?? 0,
        }
      : regime
        ? null
        : r.melhor_sorteada;
  const ROTULO_MELHOR = m
    ? `Melhor variação sorteada${regime ? ` no ${regime.perfil}` : ""} (Sharpe ${num(m.sharpe, 2)}), não a ótima`
    : "";
  // [vol, ret, k]: k = posição do ponto na fronteira (pesos em fronteira.pesos[ativo][k]).
  // Com perfil, a fronteira sai em dois trechos de mesmo comprimento (null fora do trecho):
  // dentro do regime, sólida; fora, tracejada e esmaecida, ligada ao trecho sólido.
  const f = r.fronteira;
  const NOME_FRONTEIRA = nomeFronteira(r);
  const dentroFr = (k: number) => !regime || (f !== null && noRegime(f.volatilidade[k], regime));
  const dadosFronteira: (number | null)[][] = f
    ? f.volatilidade.map((v, k) => [v, dentroFr(k) ? f.retorno[k] : null, k])
    : [];
  const dadosFronteiraFora: (number | null)[][] =
    f && regime
      ? f.volatilidade.map((v, k) => {
          const liga = !dentroFr(k) || (k > 0 && !dentroFr(k - 1)) || (k < f.volatilidade.length - 1 && !dentroFr(k + 1));
          return [v, liga ? f.retorno[k] : null, k];
        })
      : [];

  // limite direito do que está desenhado (a faixa do último perfil não tem fim)
  let xMaxDados = 0;
  for (const v of r.nuvem.volatilidade) if (v > xMaxDados) xMaxDados = v;
  // enquadrar a nuvem (padrão na tela de terminal, 03/12/2026): o eixo vai até 1,35× a maior vol da nuvem e o
  // retorno acompanha a nuvem e o trecho da fronteira nesse alcance; "Fronteira inteira" abre o resto
  const xMaxNuvem = Math.max(xMaxDados, r.carteira_base.volatilidade) * 1.35;
  if (f) for (const v of f.volatilidade) if (v > xMaxDados) xMaxDados = v;
  let yMinNuvem = Infinity;
  let yMaxNuvem = -Infinity;
  for (const x of r.nuvem.retorno) {
    if (x < yMinNuvem) yMinNuvem = x;
    if (x > yMaxNuvem) yMaxNuvem = x;
  }
  if (f) f.volatilidade.forEach((v, k) => {
    if (v <= xMaxNuvem && f.retorno[k] > yMaxNuvem) yMaxNuvem = f.retorno[k];
  });
  const folgaY = (yMaxNuvem - yMinNuvem) * 0.08 || 0.002;
  // rótulo do losango cresce para o lado de dentro do gráfico (evita cortar na borda) e fica
  // abaixo dele (acima e à esquerda da nuvem passa a fronteira); se cruzar outro rótulo, desvia
  let vMin = Infinity;
  let vMax = -Infinity;
  for (const v of r.nuvem.volatilidade) {
    if (v < vMin) vMin = v;
    if (v > vMax) vMax = v;
  }
  const melhorNaEsquerda = m && vMax > vMin ? (m.volatilidade - vMin) / (vMax - vMin) < 0.5 : true;
  const b = r.carteira_base;
  const arranjo = criarArranjoDeRotulos();
  const rotuloFundo = {
    backgroundColor: c.superficie,
    padding: [3, 6],
    borderRadius: 3,
    fontWeight: 600 as const,
    fontSize: 12,
  };

  const series: Extract<OpcaoGrafico["series"], unknown[]> = [
    // nuvem (única série ligada ao visualMap)
    {
      id: "nuvem",
      name: nomeNuvem,
      type: "scatter",
      data: dadosNuvem,
      symbolSize: 4,
      large: true,
      largeThreshold: LIMIAR_LARGE,
      // desenho de uma vez: o modo progressivo deixa um requestAnimationFrame
      // pendente que quebra no dispose() (visto no StrictMode do React)
      progressive: 0,
      itemStyle: { opacity: 0.65, color: c.b500 },
      emphasis: { scale: 2.2, itemStyle: { opacity: 1, borderColor: c.base, borderWidth: 1 } },
      z: 2,
      cursor: "pointer",
    },
    // fora do regime do perfil: cinza, só contexto (clicável, com o selo "fora" no painel)
    {
      id: "fora",
      name: "Fora do perfil",
      type: "scatter",
      data: dadosFora,
      symbolSize: 4,
      large: true,
      largeThreshold: LIMIAR_LARGE,
      progressive: 0,
      itemStyle: { opacity: 0.5, color: c.n300 },
      emphasis: { scale: 2.2, itemStyle: { opacity: 1, borderColor: c.base, borderWidth: 1 } },
      z: 1,
      cursor: "pointer",
    },
    // borda superior da nuvem: só referência visual (não clicável)
    {
      id: "borda",
      name: NOME_BORDA,
      type: "line",
      data: dadosDaBorda(r.borda),
      connectNulls: false,
      showSymbol: false,
      // sem símbolo: na legenda aparece só o traço tracejado
      symbol: "none",
      lineStyle: { color: c.n300, width: 1, type: "dashed" },
      itemStyle: { color: c.n300 },
      silent: true,
      z: 3,
    },
    // fronteira eficiente de Markowitz (Otimizador do grupo): 50 pontos clicáveis
    {
      id: "fronteira",
      name: NOME_FRONTEIRA,
      type: "line",
      data: dadosFronteira,
      smooth: false,
      showSymbol: true,
      symbol: "circle",
      symbolSize: 4,
      lineStyle: { color: c.alerta, width: regime ? 2.5 : 2 },
      itemStyle: { color: c.alerta },
      emphasis: { scale: 2 },
      connectNulls: false,
      z: 4,
      cursor: "pointer",
    },
    // trecho da fronteira fora do regime do perfil (vazio sem perfil)
    {
      id: "fronteiraFora",
      name: "Fronteira fora do perfil",
      type: "line",
      data: dadosFronteiraFora,
      showSymbol: false,
      symbol: "circle",
      symbolSize: 4,
      connectNulls: false,
      lineStyle: { color: c.alerta, width: 1.5, type: "dashed", opacity: 0.45 },
      itemStyle: { color: c.alerta, opacity: 0.45 },
      emphasis: { scale: 2 },
      z: 3,
      cursor: "pointer",
    },
    // carteira informada (anel)
    {
      id: "base",
      name: NOME_INFORMADA,
      type: "scatter",
      data: [[b.volatilidade, b.retorno, b.sharpe ?? 0]],
      symbol: "circle",
      symbolSize: 18,
      itemStyle: { color: "transparent", borderColor: c.base, borderWidth: 2.5 },
      emphasis: { scale: 1.15, itemStyle: { borderColor: c.base, borderWidth: 3 } },
      label: {
        show: true,
        formatter: NOME_INFORMADA,
        position: "right",
        distance: 8,
        color: c.base,
        ...rotuloFundo,
      },
      labelLine: { show: false },
      labelLayout: arranjo.fixo("base"),
      z: 7,
      cursor: "pointer",
    },
  ];

  // os dois ótimos de Markowitz sobre a fronteira (fora da legenda)
  const vm = r.variancia_minima;
  if (vm) {
    series.push({
      id: "varmin",
      name: NOME_VARMIN,
      type: "scatter",
      data: [[vm.volatilidade, vm.retorno]],
      symbol: "triangle",
      symbolSize: 12,
      itemStyle: { color: c.base, borderColor: c.superficie, borderWidth: 1 },
      label: {
        show: true,
        formatter: NOME_VARMIN,
        position: "right",
        distance: 8,
        color: c.base,
        ...rotuloFundo,
      },
      labelLine: { show: false },
      labelLayout: arranjo.fixo("varmin"),
      z: 8,
      cursor: "pointer",
    });
  }
  // com perfil, a estrela é o maior Sharpe da fronteira dentro do regime (a ótima que o cliente
  // pode receber); o máximo Sharpe global fica de fora quando cai fora do regime
  const kRegime = part.maxSharpeRegime;
  const ms =
    regime && f
      ? kRegime === null
        ? null
        : { volatilidade: f.volatilidade[kRegime], retorno: f.retorno[kRegime], sharpe: f.sharpe[kRegime] ?? null }
      : r.maximo_sharpe;
  if (ms) {
    series.push({
      id: regime ? "maxregime" : "maxsharpe",
      name: NOME_MAXSHARPE,
      type: "scatter",
      data: [[ms.volatilidade, ms.retorno]],
      symbol: ESTRELA,
      symbolSize: 16,
      itemStyle: { color: c.alerta, borderColor: c.superficie, borderWidth: 1 },
      label: {
        show: true,
        formatter: `${NOME_MAXSHARPE}${regime ? ` no ${regime.perfil}` : ""} (${num(ms.sharpe, 2)})`,
        position: "left",
        distance: 8,
        color: c.alerta,
        ...rotuloFundo,
      },
      labelLine: { show: false },
      labelLayout: arranjo.fixo("maxsharpe"),
      z: 8,
      cursor: "pointer",
    });
  }

  // linha do CDI numa série própria, fora da legenda
  series.push({
    id: "cdi",
    name: "CDI",
    type: "line",
    data: [],
    silent: true,
    markLine: {
      silent: true,
      symbol: "none",
      lineStyle: { color: c.suave, type: "dashed", width: 1 },
      label: {
        formatter: `CDI médio ${pct(r.rf, 1)}`,
        position: "insideEndTop",
        color: c.suave,
        fontSize: 11,
      },
      data: [{ yAxis: r.rf }],
    },
  });

  // regime do perfil: faixa no eixo da volatilidade e as vols esperadas de P1–P5
  if (regime) {
    const limite = xMaxDados * 1.03;
    const sup = Math.min(regime.sup, limite);
    series.push({
      id: "regime",
      name: "Regime",
      type: "line",
      data: [],
      silent: true,
      markArea: {
        silent: true,
        itemStyle: { color: c.b200, opacity: 0.22, borderColor: c.b600, borderWidth: 1, borderType: "dashed" },
        label: {
          show: true,
          position: "insideTop",
          formatter: `Regime ${regime.perfil}`,
          color: c.b700,
          fontSize: 11,
          fontWeight: 600,
          // fundo da superfície: a linha do perfil passa por baixo do texto, não por cima
          backgroundColor: c.superficie,
          padding: [2, 5],
          borderRadius: 3,
        },
        data: regime.inf < limite ? [[{ xAxis: regime.inf }, { xAxis: sup }]] : [],
      },
      markLine: {
        silent: true,
        symbol: "none",
        lineStyle: { color: c.n300, type: "solid", width: 1 },
        label: { position: "end", color: c.suave, fontSize: 10, formatter: "{b}" },
        data: r.alvos_perfis
          .filter((a) => a.volatilidade <= limite)
          .map((a) => ({
            xAxis: a.volatilidade,
            name: a.id,
            ...(a.id === regime.perfil
              ? { lineStyle: { color: c.b600, width: 1.5 }, label: { color: c.b700, fontWeight: 700 } }
              : {}),
          })),
      },
      z: 0,
    });
  }

  // melhor variação (losango), depois dos marcadores fixos: o rótulo dele é o que se desvia
  if (m) series.push({
    id: "melhor",
    name: "Melhor variação sorteada",
    type: "scatter",
    data: [[m.volatilidade, m.retorno, m.sharpe]],
    symbol: "diamond",
    symbolSize: 16,
    itemStyle: { color: c.alerta, borderColor: c.superficie, borderWidth: 1.5 },
    label: {
      show: true,
      formatter: ROTULO_MELHOR,
      position: "bottom",
      distance: 8,
      align: melhorNaEsquerda ? "left" : "right",
      offset: [melhorNaEsquerda ? -10 : 10, 0],
      // o rótulo é longo ("…, não a ótima"): quebra em duas linhas em vez de sair do gráfico
      width: 170,
      overflow: "break",
      lineHeight: 14,
      color: c.alerta,
      ...rotuloFundo,
    },
    labelLine: { show: false },
    labelLayout: arranjo.movel,
    z: 7,
    cursor: "pointer",
  });

  // ponto selecionado: anel tracejado por cima, sem capturar o clique
  if (sel) {
    series.push({
      id: "selecionada",
      name: "Selecionada",
      type: "scatter",
      data: [[sel.volatilidade, sel.retorno]],
      symbol: "circle",
      symbolSize: 28,
      itemStyle: {
        color: "transparent",
        borderColor: c.b900,
        borderWidth: 2,
        borderType: "dashed",
      },
      label: {
        show: true,
        formatter: "Selecionada",
        position: "bottom",
        distance: 4,
        color: c.b900,
        fontSize: 11,
        fontWeight: 600,
        backgroundColor: c.superficie,
        padding: [2, 4],
        borderRadius: 3,
      },
      silent: true,
      z: 9,
    });
  }

  const linhas = (titulo: string, ret: number, vol: number, sharpe: number | null, sub?: string) =>
    [
      `<b>${titulo}</b>`,
      ...(sub ? [`<span style="color:${c.suave}">${sub}</span>`] : []),
      `Retorno: <b>${pct(ret)}</b>`,
      `Volatilidade: <b>${pct(vol)}</b>`,
      `Sharpe: <b>${num(sharpe, 2)}</b>`,
      `<span style="color:${c.suave}">Clique para ver os pesos</span>`,
    ].join("<br/>");

  return {
    animation: false,
    textStyle: { fontFamily: c.fonte },
    grid: { ...GRID, top: topo },
    // zoom: a rolagem aproxima e o arraste move (como na CAL); os botões do canto aproximam uma área
    // desenhada com o mouse e voltam ao gráfico inteiro. O zoom sobrevive a cliques e à troca de perfil.
    dataZoom: [
      { type: "inside", xAxisIndex: 0, filterMode: "none" },
      { type: "inside", yAxisIndex: 0, filterMode: "none" },
    ],
    // na coluna da direita, embaixo da barra do Sharpe (a legenda ocupa o topo)
    toolbox: {
      orient: "vertical",
      right: 30,
      top: topo + 240,
      itemSize: 16,
      itemGap: 14,
      iconStyle: { borderColor: c.n700, borderWidth: 1.5 },
      emphasis: { iconStyle: { borderColor: c.b600 } },
      feature: {
        dataZoom: {
          filterMode: "none",
          title: { zoom: "Aproximar uma área (desenhe um retângulo)", back: "Desfazer o último zoom" },
          brushStyle: { color: c.b200, opacity: 0.25, borderColor: c.b600, borderWidth: 1 },
        },
        // o "restore" do ECharts volta à última opção desenhada, que já traz o zoom preservado
        // (useECharts): este botão leva os dois eixos de volta ao gráfico inteiro
        myRestaurar: {
          show: true,
          title: "Ver o gráfico inteiro",
          icon: ICONE_RESTAURAR,
          onclick: ((...args: unknown[]) => {
            const api = args[1] as { dispatchAction: (acao: object) => void };
            api.dispatchAction({
              type: "dataZoom",
              batch: [
                { dataZoomIndex: 0, start: 0, end: 100 },
                { dataZoomIndex: 1, start: 0, end: 100 },
              ],
            });
          }) as () => void,
        },
      },
    },
    legend: {
      top: 4,
      left: 0,
      right: 0,
      itemWidth: 14,
      itemHeight: 10,
      textStyle: { color: c.n700, fontSize: 12 },
      data: [
        nomeNuvem,
        NOME_FRONTEIRA,
        // o ECharts põe um círculo no ícone de linha sem símbolo: escondido, fica só o tracejado
        { name: NOME_BORDA, itemStyle: { opacity: 0 } },
        NOME_INFORMADA,
      ],
    },
    graphic: [
      {
        type: "text",
        right: 10,
        top: topo - 18,
        style: { text: "Sharpe", fill: c.n700, fontSize: 12, fontWeight: 600 },
      },
    ],
    tooltip: {
      trigger: "item",
      confine: true,
      backgroundColor: c.superficie,
      borderColor: c.n100,
      textStyle: { color: c.texto, fontSize: 12 },
      formatter: (params) => {
        const p = Array.isArray(params) ? params[0] : params;
        if (!p) return "";
        const sub = (vol: number, extra?: string) =>
          [extra, regime ? situacao(r, regime, vol) : undefined].filter(Boolean).join(" · ") || undefined;
        if (p.seriesId === "nuvem" || p.seriesId === "fora") {
          const v = variacao(r, indiceDaNuvem(p.data));
          return linhas(v.rotulo, v.retorno, v.volatilidade, v.sharpe, sub(v.volatilidade));
        }
        if (p.seriesId === "fronteira" || p.seriesId === "fronteiraFora") {
          const v = pontoFronteira(r, p.dataIndex);
          return v
            ? linhas(v.rotulo, v.retorno, v.volatilidade, v.sharpe, sub(v.volatilidade, NOME_FRONTEIRA))
            : "";
        }
        if (p.seriesId === "maxregime" && kRegime !== null) {
          const v = maximoNoRegime(r, kRegime, regime);
          return v ? linhas(v.rotulo, v.retorno, v.volatilidade, v.sharpe, sub(v.volatilidade)) : "";
        }
        if (p.seriesId === "varmin" || p.seriesId === "maxsharpe") {
          const v = otimo(r, p.seriesId);
          return v ? linhas(v.rotulo, v.retorno, v.volatilidade, v.sharpe, sub(v.volatilidade)) : "";
        }
        if (p.seriesId === "melhor" && m)
          return linhas(ROTULO_MELHOR, m.retorno, m.volatilidade, m.sharpe, sub(m.volatilidade));
        if (p.seriesId === "base")
          return linhas(NOME_INFORMADA, b.retorno, b.volatilidade, b.sharpe, sub(b.volatilidade));
        return "";
      },
    },
    xAxis: {
      type: "value",
      name: "Volatilidade anual",
      nameLocation: "middle",
      nameGap: 30,
      nameTextStyle: { color: c.n700, fontSize: 12 },
      // alcance automático (inclui a fronteira inteira) ou enquadrado na nuvem; volatilidade ≥ 0
      min: 0,
      ...(inteira ? {} : { max: xMaxNuvem }),
      boundaryGap: [0, "3%"],
      axisLabel: { formatter: pctCurto, color: c.suave },
      axisLine: { lineStyle: { color: c.n300 } },
      splitLine: { lineStyle: { color: c.n100 } },
    },
    yAxis: {
      type: "value",
      name: "Retorno esperado anual",
      nameLocation: "middle",
      nameGap: 48,
      nameTextStyle: { color: c.n700, fontSize: 12 },
      scale: true,
      boundaryGap: ["3%", "3%"],
      ...(inteira ? {} : { min: yMinNuvem - folgaY, max: yMaxNuvem + folgaY }),
      axisLabel: { formatter: pctCurto, color: c.suave },
      axisLine: { lineStyle: { color: c.n300 } },
      splitLine: { lineStyle: { color: c.n100 } },
    },
    visualMap: [
      {
        type: "continuous",
        seriesIndex: 0,
        dimension: 2,
        // ADR 0005: com hoverLink (padrão) a barra do Sharpe reage ao mouse e redesenha a série a
        // cada movimento: 85,75 ms por hover com 10.000 pontos; desligado, 0,67 ms.
        hoverLink: false,
        min: sMin,
        max: sMax === sMin ? sMin + 1e-6 : sMax,
        calculable: true,
        realtime: true,
        inRange: { color: ESCALA_SHARPE },
        outOfRange: { color: c.n100 },
        orient: "vertical",
        right: 8,
        top: topo + 4,
        itemWidth: 12,
        itemHeight: 200,
        textStyle: { color: c.suave, fontSize: 11 },
        formatter: (v: unknown) => num(Number(v), 2),
      },
    ],
    series,
  };
}

/** De onde veio o perfil de referência, para a frase ao lado do seletor. */
export type OrigemPerfil = "escolhido" | "cliente" | "proximo";

interface Props {
  resposta: MonteCarloResposta;
  selecionada: CarteiraEscolhida | null;
  aoEscolher: (carteira: CarteiraEscolhida) => void;
  /** regime do perfil de referência; null mostra a nuvem inteira como antes */
  regime: Regime | null;
  origemPerfil: OrigemPerfil;
  aoMudarPerfil: (id: string) => void;
}

const ORIGEM: Record<OrigemPerfil, string> = {
  escolhido: "escolhido por você",
  cliente: "do cliente em sessão",
  proximo: "perfil próximo da informada",
};

/** Faixa do regime em texto: "3,25% ≤ σ < 4,75%". */
function faixaEmTexto(regime: Regime): string {
  if (regime.inf <= 0) return `σ < ${pct(regime.sup)}`;
  if (!Number.isFinite(regime.sup)) return `σ ≥ ${pct(regime.inf)}`;
  return `${pct(regime.inf)} ≤ σ < ${pct(regime.sup)}`;
}

/** Coluna 2: nuvem das variações, fronteira de Markowitz com os dois ótimos, borda da nuvem, informada e melhor variação. */
export function NuvemChart({ resposta, selecionada, aoEscolher, regime, origemPerfil, aoMudarPerfil }: Props) {
  const [mostrarFora, setMostrarFora] = useState(true);
  // padrão: o gráfico enquadra a nuvem; "Fronteira inteira" mostra a fronteira até o fim
  const [inteira, setInteira] = useState(false);
  const part = useMemo(() => particionar(resposta, regime), [resposta, regime]);
  const opcao = useMemo(
    () => montarOpcao(resposta, selecionada, regime, part, mostrarFora, inteira),
    [resposta, selecionada, regime, part, mostrarFora, inteira],
  );

  // só as séries abaixo selecionam carteira; a borda da nuvem não
  const ref = useECharts(opcao, (e: EventoGrafico) => {
    if (e.seriesId === "nuvem" || e.seriesId === "fora") {
      const i = indiceDaNuvem(e.data);
      if (i >= 0) aoEscolher(variacao(resposta, i));
    } else if ((e.seriesId === "fronteira" || e.seriesId === "fronteiraFora") && typeof e.dataIndex === "number") {
      const v = pontoFronteira(resposta, e.dataIndex);
      if (v) aoEscolher(v);
    } else if (e.seriesId === "maxregime" && part.maxSharpeRegime !== null) {
      const v = maximoNoRegime(resposta, part.maxSharpeRegime, regime);
      if (v) aoEscolher(v);
    } else if (e.seriesId === "varmin" || e.seriesId === "maxsharpe") {
      const v = otimo(resposta, e.seriesId);
      if (v) aoEscolher(v);
    } else if (e.seriesId === "melhor") {
      if (regime && part.melhorFactivel !== null) aoEscolher(melhor(resposta, part.melhorFactivel, regime.perfil));
      else if (!regime) aoEscolher(melhor(resposta, resposta.melhor_sorteada.indice));
    } else if (e.seriesId === "base") aoEscolher(informada(resposta));
  }, resposta);

  const n = resposta.nuvem.retorno.length;
  const est = resposta.estresse;
  const amp = resposta.parametros.amplitude * 100;
  const piso = Math.round(resposta.parametros.peso_minimo * 100);
  const distancia = distanciaFronteira(resposta);
  const nFactiveis = part.factiveis.length;
  let volMin = Infinity;
  let volMax = 0;
  for (const v of resposta.nuvem.volatilidade) {
    if (v < volMin) volMin = v;
    if (v > volMax) volMax = v;
  }
  const nAtivos = Object.values(resposta.carteira_base.pesos).filter((w) => w > 0).length;
  // nenhuma cabe: a nuvem inteira está abaixo ou acima do regime
  const abaixo = regime !== null && volMin >= regime.sup;

  return (
    <>
      <div className="regime-controles">
        <div className="regime-grupo">
          <span className="rotulo-maiusculo" id="rotulo-perfil-ref">
            Perfil de referência
          </span>
          <div className="segmentado" role="group" aria-labelledby="rotulo-perfil-ref">
            {resposta.alvos_perfis.map((a) => (
              <button
                key={a.id}
                type="button"
                aria-pressed={regime?.perfil === a.id}
                title={`Volatilidade esperada ${pct(a.volatilidade, 1)}`}
                onClick={() => aoMudarPerfil(a.id)}
              >
                {a.id}
              </button>
            ))}
          </div>
          {regime && <span className="ajuda">{ORIGEM[origemPerfil]}</span>}
        </div>
        {regime && nFactiveis > 0 && part.fora.length > 0 && (
          <label className="interruptor" htmlFor="mostrar-fora">
            <input
              id="mostrar-fora"
              type="checkbox"
              checked={mostrarFora}
              onChange={(e) => setMostrarFora(e.target.checked)}
            />
            Mostrar fora do perfil
          </label>
        )}
        <label className="interruptor" htmlFor="fronteira-inteira">
          <input id="fronteira-inteira" type="checkbox" checked={inteira} onChange={(e) => setInteira(e.target.checked)} />
          Fronteira inteira
        </label>
      </div>

      {regime && (
        <div className={`regime-resumo${nFactiveis === 0 ? " regime-resumo-vazio" : ""}`} role="status">
          {nFactiveis > 0 ? (
            <>
              <span className="selo-tag selo-tag-sucesso">Factíveis no {regime.perfil}</span>
              <span>
                <strong>{milhar(nFactiveis)}</strong> de {milhar(n)} variações ({pct(nFactiveis / n, 1)}) · regime{" "}
                {faixaEmTexto(regime)}
              </span>
            </>
          ) : (
            <>
              <span className="selo-tag selo-tag-alerta">Nenhuma carteira factível</span>
              <span>
                Regime {regime.perfil}: {faixaEmTexto(regime)}.{" "}
                {abaixo ? (
                  <>
                    A menor volatilidade da nuvem é <strong>{pct(volMin)}</strong>
                    {piso > 0 && nAtivos > 1 ? <>: com piso de {piso}% em {nAtivos} ativos, a carteira não desce até este perfil</> : null}
                    . Reduza o número de ativos, baixe o piso ou troque por ativos de menor volatilidade.
                  </>
                ) : (
                  <>
                    A maior volatilidade da nuvem é <strong>{pct(volMax)}</strong>: a carteira não sobe até este perfil.
                    Aumente a amplitude ou inclua ativos de maior risco.
                  </>
                )}
              </span>
            </>
          )}
        </div>
      )}

      <div
        ref={ref}
        className="grafico-nuvem"
        role="img"
        aria-label={`Fronteira eficiente de Markowitz sobre ${milhar(n)} variações de pesos da carteira informada: volatilidade anual no eixo horizontal, retorno esperado anual no vertical, cor pelo Sharpe${regime ? `; só as ${milhar(nFactiveis)} variações no regime do ${regime.perfil} ficam coloridas, as demais em cinza` : ""}. Clique num ponto para ver os pesos.`}
      />
      <p className="grafico-rodape">
        {distancia && (
          <>
            {distancia}
            {distancia.endsWith(".") ? " " : " · "}
          </>
        )}
        {milhar(n)} variações · amplitude ±{num(amp, Math.abs(amp - Math.round(amp)) < 1e-9 ? 0 : 1)}{" "}
        p.p. · {pct(est.frac_sharpe_maior, 1)} com Sharpe maior que a informada ·{" "}
        {pct(est.frac_domina, 1)} com menos risco e mais retorno · rolagem do mouse aproxima, arrastar move
        {n > LIMIAR_LARGE && <> · acima de {milhar(LIMIAR_LARGE)} variações a nuvem fica numa cor só</>}
        {est.frac_pesos_zerados > 0.1 && (
          <span className="grafico-rodape-alerta">
            {" "}
            · atenção: {pct(est.frac_pesos_zerados, 1)} dos pesos truncados em zero, reduza a
            amplitude
          </span>
        )}
        {est.frac_pesos_no_piso > 0.5 && (
          <span className="grafico-rodape-alerta">
            {" "}
            · atenção: {pct(est.frac_pesos_no_piso, 1)} dos pesos ficaram no piso de {piso}% — a
            amplitude é alta para esta carteira
          </span>
        )}
      </p>
    </>
  );
}
