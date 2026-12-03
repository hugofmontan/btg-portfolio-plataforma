import { useEffect, useMemo, useState, type ReactNode } from "react";
import { comoApiError, ehAbort, type ApiError } from "../api";
import { NOME_CURTO_CLASSE, ORDEM_CLASSES } from "../classes";
import { Estado } from "../components/Estado";
import { Painel } from "../components/Painel";
import { data as fmtData, num, pct } from "../format";
import { useECharts, type OpcaoGrafico } from "../hooks/useECharts";
import { cores, esc } from "../tema";
import type { ClasseBTGId } from "../types";
import { obterPerformance } from "./apiClientes";
import { moeda } from "./formato";
import type { ClienteDetalhe, LinhaPerformance, LinhaPerformanceId, PerformanceCliente, SerieTempo } from "./tipos";

/**
 * DEMO clientes: aba "Visão geral" da ficha (proposta aprovada em 03/12/2026, artifact "Ficha do Cliente
 * Repaginada" v4, sem o painel de alertas). Metade gráficos (rentabilidade, contra o CDI) e metade perfil
 * (fatos e perfil encaixado, carteira contra o perfil com a vol de 12 meses, classes e posições), sem rolagem.
 */

const ROTULO_CURTO: Record<LinhaPerformanceId, string> = { carteira: "Carteira", sugerida: "Sug.", perfil: "Modelo", cdi: "CDI", ibov: "IBOV" };
/** Linhas do painel de rentabilidade (03/12/2026): a carteira, o modelo do perfil, o CDI e o IBOV; a sugerida fica fora. */
const LINHAS_RENTABILIDADE: LinhaPerformanceId[] = ["carteira", "perfil", "cdi", "ibov"];
const PERIODO_CURTO: Record<string, string> = { "12m": "12M", "36m": "3A", "60m": "5A", tudo: "2015" };

/** Cor e traço de cada linha: carteira no azul do header, sugerida verde, modelo azul claro, IBOV âmbar, CDI tracejado. */
function estiloLinha(id: LinhaPerformanceId) {
  const c = cores();
  return {
    carteira: { cor: c.b900, largura: 2, tipo: "solid" as const },
    sugerida: { cor: c.sucesso, largura: 1.5, tipo: "solid" as const },
    perfil: { cor: c.b300, largura: 1.5, tipo: "solid" as const },
    cdi: { cor: c.suave, largura: 1.2, tipo: "dashed" as const },
    ibov: { cor: c.aviso, largura: 1.3, tipo: "solid" as const },
  }[id];
}

function nomeLinha(id: LinhaPerformanceId, perfil: string): string {
  return { carteira: "Carteira", sugerida: `Sugerida ${perfil}`, perfil: `Modelo ${perfil}`, cdi: "CDI", ibov: "IBOV" }[id];
}

/** Fonte dos números no canvas do ECharts (ele não lê variáveis de CSS). */
const MONO = '"IBM Plex Mono", ui-monospace, Consolas, monospace';

const pp1 = (x: number) => `${x < 0 ? "−" : "+"}${num(Math.abs(x) * 100, 1)}`;
const pts = (s: SerieTempo) => s.datas.map((d, i) => [d, s.valores[i]] as [string, number]);

function eixos() {
  const c = cores();
  const rotulo = { color: c.suave, fontSize: 10, fontFamily: MONO, hideOverlap: true };
  return {
    x: { type: "time" as const, axisLabel: rotulo, axisLine: { lineStyle: { color: c.n300 } }, axisTick: { show: false }, splitLine: { show: false } },
    y: { axisLabel: rotulo, axisLine: { show: false }, axisTick: { show: false }, splitLine: { lineStyle: { color: c.n100 } } },
    dica: { backgroundColor: c.superficie, borderColor: c.n300, textStyle: { color: c.texto, fontSize: 11 } },
  };
}

function Grafico({ opcao, rotulo }: { opcao: OpcaoGrafico; rotulo: string }) {
  const ref = useECharts(opcao);
  return <div ref={ref} className="fx-grafico" role="img" aria-label={rotulo} />;
}

/* ------------------------------------------------------------------ PERF */

/** Rentabilidade acumulada no período, em %: base 100 → (nível / 100 − 1). */
function opcaoRentabilidade(linhas: LinhaPerformance[], perfil: string): OpcaoGrafico {
  const e = eixos();
  const acum = (s: SerieTempo) => s.datas.map((d, i) => [d, s.valores[i] / 100 - 1] as [string, number]);
  const pctSinal = (x: number, casas: number) => `${x < 0 ? "−" : "+"}${num(Math.abs(x) * 100, casas)}%`;
  return {
    animation: false,
    grid: { left: 46, right: 96, top: 8, bottom: 20 },
    tooltip: {
      trigger: "axis", confine: true, ...e.dica,
      formatter: (params) => {
        const lista = Array.isArray(params) ? params : [params];
        const d = String((lista[0]?.value as [string, number])[0]);
        return [`<b>${fmtData(d)}</b>`, ...lista.map((q) => `${q.marker}${esc(q.seriesName ?? "")} <b>${pctSinal((q.value as [string, number])[1], 1)}</b>`)].join("<br/>");
      },
    },
    xAxis: e.x,
    yAxis: { type: "value", scale: true, ...e.y, axisLabel: { ...e.y.axisLabel, formatter: (v: number) => `${num(v * 100, 0)}%` } },
    series: linhas.map((l) => {
      const s = estiloLinha(l.id);
      const ultimo = l.base100.valores[l.base100.valores.length - 1] / 100 - 1;
      return {
        type: "line" as const, name: nomeLinha(l.id, perfil), showSymbol: false, z: l.id === "carteira" ? 4 : 2,
        data: acum(l.base100),
        lineStyle: { color: s.cor, width: s.largura, type: s.tipo }, itemStyle: { color: s.cor },
        endLabel: { show: true, formatter: `${pctSinal(ultimo, 0)} ${ROTULO_CURTO[l.id]}`, color: s.cor, fontSize: 10, fontFamily: MONO, fontWeight: 600 },
        labelLayout: { moveOverlap: "shiftY" as const },
      };
    }),
  };
}

function TabelaPeriodo({ linhas, inicio, perfil }: { linhas: LinhaPerformance[]; inicio: string; perfil: string }) {
  const cel = (v: number | null, casas = 1, sinal = true) => (
    <td className={sinal && v != null && v < 0 ? "fx-neg" : undefined}>{pct(v, casas)}</td>
  );
  return (
    <table className="fx-tabela">
      <thead>
        <tr>
          <th scope="col">A partir de {fmtData(inicio)}</th>
          <th scope="col">Acum.</th>
          <th scope="col">a.a.</th>
          <th scope="col">Vol.</th>
          <th scope="col">Sharpe</th>
          <th scope="col">Queda máx.</th>
          <th scope="col">Pior 12m</th>
        </tr>
      </thead>
      <tbody>
        {linhas.map((l) => {
          const m = l.metricas;
          const cdi = l.id === "cdi";
          return (
            <tr key={l.id} className={l.id === "carteira" ? "fx-eu" : undefined}>
              <td>
                <span className="fx-amostra" data-linha={l.id} aria-hidden="true" />
                {nomeLinha(l.id, perfil)}
              </td>
              {cel(m.retorno_acumulado)}
              {cel(m.retorno_anualizado)}
              {cel(m.volatilidade, 2, false)}
              <td>{cdi ? "—" : num(m.sharpe, 2)}</td>
              {cdi ? <td>—</td> : cel(m.queda_maxima)}
              {cel(m.pior_12m)}
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

/* ------------------------------------------------------------------ CDI */

function opcaoRelativoCdi(linhas: LinhaPerformance[], perfil: string): OpcaoGrafico {
  const e = eixos();
  const c = cores();
  const cdi = linhas.find((l) => l.id === "cdi")!;
  const mapa = new Map(cdi.base100.datas.map((d, i) => [d, cdi.base100.valores[i]]));
  const series = linhas.filter((l) => l.id !== "cdi" && l.id !== "ibov").map((l) => {
    const s = estiloLinha(l.id);
    const dados = l.base100.datas.flatMap((d, i) => (mapa.has(d) ? [[d, (100 * l.base100.valores[i]) / mapa.get(d)!] as [string, number]] : []));
    return {
      type: "line" as const, name: nomeLinha(l.id, perfil), showSymbol: false, data: dados, z: l.id === "carteira" ? 4 : 2,
      lineStyle: { color: s.cor, width: s.largura }, itemStyle: { color: s.cor },
      endLabel: { show: true, formatter: num(dados[dados.length - 1]?.[1], 0), color: s.cor, fontSize: 10, fontFamily: MONO, fontWeight: 600 },
      labelLayout: { moveOverlap: "shiftY" as const },
    };
  });
  return {
    animation: false,
    grid: { left: 34, right: 34, top: 8, bottom: 18 },
    tooltip: { trigger: "axis", confine: true, ...e.dica, valueFormatter: (v) => num(Number(v), 1) },
    xAxis: e.x,
    yAxis: { type: "value", scale: true, ...e.y },
    series: [
      ...series,
      {
        type: "line", data: [], silent: true,
        markLine: { silent: true, symbol: "none", lineStyle: { color: c.suave, type: "dashed" }, label: { formatter: "CDI", color: c.suave, fontSize: 9, position: "insideEndTop" }, data: [{ yAxis: 100 }] },
      },
    ],
  };
}

function opcaoAnos(p: PerformanceCliente): OpcaoGrafico {
  const e = eixos();
  const c = cores();
  const anos = p.anos;
  return {
    animation: false,
    grid: { left: 30, right: 6, top: 14, bottom: 18 },
    tooltip: {
      trigger: "axis", axisPointer: { type: "shadow" }, confine: true, ...e.dica,
      formatter: (params) => {
        const q = Array.isArray(params) ? params[0] : params;
        const a = anos[q?.dataIndex ?? 0];
        return `<b>${a.ano}${a.parcial ? " (parcial)" : ""}</b><br/>Carteira ${pct(a.carteira, 1)} · CDI ${pct(a.cdi, 1)}<br/>Modelo ${p.perfil} ${pct(a.perfil, 1)}<br/>Diferença <b>${pp1(a.carteira - a.cdi)} p.p.</b>`;
      },
    },
    xAxis: { type: "category", data: anos.map((a) => `'${String(a.ano).slice(2)}${a.parcial ? "*" : ""}`), axisLabel: e.x.axisLabel, axisLine: e.x.axisLine, axisTick: { show: false } },
    yAxis: { type: "value", ...e.y, axisLabel: { ...e.y.axisLabel, formatter: (v: number) => num(v, 0) } },
    series: [
      {
        type: "bar", barMaxWidth: 14,
        data: anos.map((a) => ({ value: Number(((a.carteira - a.cdi) * 100).toFixed(2)), itemStyle: { color: a.carteira >= a.cdi ? c.b600 : c.alerta } })),
        label: { show: true, position: "top", fontSize: 9, fontFamily: MONO, color: c.n700, formatter: (q) => `${Number(q.value) > 0 ? "+" : ""}${num(Number(q.value), 1)}` },
      },
    ],
  };
}

/* ------------------------------------------------------------------ RISK */

function opcaoVol(p: PerformanceCliente): OpcaoGrafico {
  const e = eixos();
  const c = cores();
  const { regime, alvo, vol12 } = p.risco;
  const linha = (id: "carteira" | "sugerida" | "perfil") => {
    const s = vol12[id];
    if (!s) return [];
    const est = estiloLinha(id);
    return [{ type: "line" as const, name: nomeLinha(id, p.perfil), showSymbol: false, data: pts(s), z: id === "carteira" ? 4 : 2, lineStyle: { color: est.cor, width: id === "carteira" ? 1.5 : 1.2 }, itemStyle: { color: est.cor } }];
  };
  return {
    animation: false,
    grid: { left: 30, right: 8, top: 8, bottom: 18 },
    tooltip: { trigger: "axis", confine: true, ...e.dica, valueFormatter: (v) => `${num(Number(v), 1)}%` },
    xAxis: e.x,
    yAxis: { type: "value", min: 0, ...e.y, axisLabel: { ...e.y.axisLabel, formatter: (v: number) => num(v, 0) } },
    series: [
      ...linha("carteira").map((s) => ({
        ...s,
        // faixa de volatilidade do perfil (mesma regra da nuvem do Monte Carlo) e a vol esperada tracejada
        markArea: {
          silent: true,
          itemStyle: { color: c.sucesso, opacity: 0.1 },
          label: { show: true, position: "insideTopLeft" as const, formatter: `Regime ${p.perfil}`, color: c.sucesso, fontSize: 9, fontWeight: 600 },
          data: [[{ yAxis: regime.inf * 100 }, regime.sup == null ? { y: "0%" } : { yAxis: regime.sup * 100 }]] as never,
        },
        markLine: { silent: true, symbol: "none", lineStyle: { color: c.sucesso, type: "dashed" as const, width: 1 }, label: { show: false }, data: [{ yAxis: alvo.vol * 100 }] },
      })),
      ...linha("sugerida"),
      ...linha("perfil"),
    ],
  };
}

function opcaoQueda(p: PerformanceCliente): OpcaoGrafico {
  const e = eixos();
  const c = cores();
  const { queda } = p.risco;
  return {
    animation: false,
    grid: { left: 30, right: 8, top: 8, bottom: 18 },
    tooltip: { trigger: "axis", confine: true, ...e.dica, valueFormatter: (v) => `${num(Number(v), 1)}%` },
    xAxis: e.x,
    yAxis: { type: "value", max: 0, ...e.y, axisLabel: { ...e.y.axisLabel, formatter: (v: number) => num(v, 0) } },
    series: [
      ...(queda.carteira ? [{ type: "line" as const, name: "Carteira", showSymbol: false, data: pts(queda.carteira), lineStyle: { color: c.b900, width: 1.3 }, itemStyle: { color: c.b900 }, areaStyle: { color: c.alerta, opacity: 0.12 } }] : []),
      ...(queda.sugerida ? [{ type: "line" as const, name: `Sugerida ${p.perfil}`, showSymbol: false, data: pts(queda.sugerida), lineStyle: { color: c.sucesso, width: 1.3 }, itemStyle: { color: c.sucesso } }] : []),
    ],
  };
}

type Estado3 = "v" | "a" | "r";
const Ponto = ({ e, titulo }: { e: Estado3; titulo: string }) => <span className={`fx-est fx-est-${e}`} title={titulo} />;

function TabelaRisco({ cliente, p }: { cliente: ClienteDetalhe; p: PerformanceCliente }) {
  const tudo = p.periodos.find((x) => x.id === "tudo")!.linhas;
  const m = (id: LinhaPerformanceId) => tudo.find((l) => l.id === id)?.metricas ?? null;
  const cart = m("carteira")!;
  const sug = m("sugerida");
  const mod = m("perfil")!;
  const perfil = p.perfil;
  const noPerfil = cliente.contexto.perfil_proximo.id === perfil;
  const contra = (a: number | null, b: number | null, folga: number): Estado3 =>
    a == null || b == null ? "a" : a >= b - 1e-9 ? "v" : a >= b - folga ? "a" : "r";
  const ret: Estado3 = cart.retorno_anualizado >= p.risco.alvo.retorno ? "v" : cart.retorno_anualizado >= p.risco.alvo.retorno - 0.01 ? "a" : "r";
  const linhas: [string, ReactNode, string, string, string][] = [
    ["Volatilidade", <>{pct(cart.volatilidade, 2)}<Ponto e={noPerfil ? "v" : "r"} titulo={noPerfil ? "no regime do perfil" : "fora do regime do perfil"} /></>, pct(sug?.volatilidade, 2), pct(mod.volatilidade, 2), `${pct(p.risco.alvo.vol, 1)} esp.`],
    ["Retorno a.a.", <>{pct(cart.retorno_anualizado, 1)}<Ponto e={ret} titulo="contra o alvo CDI + target" /></>, pct(sug?.retorno_anualizado, 1), pct(mod.retorno_anualizado, 1), `${pct(p.risco.alvo.retorno, 1)} alvo`],
    ["Sharpe", <>{num(cart.sharpe, 2)}<Ponto e={contra(cart.sharpe, mod.sharpe, 0.1)} titulo="contra o modelo" /></>, num(sug?.sharpe, 2), num(mod.sharpe, 2), "—"],
    ["Queda máxima", <>{pct(cart.queda_maxima, 1)}<Ponto e={contra(cart.queda_maxima, mod.queda_maxima, 0.03)} titulo="contra o modelo" /></>, pct(sug?.queda_maxima, 1), pct(mod.queda_maxima, 1), "—"],
    ["Pior 12 meses", <>{pct(cart.pior_12m, 1)}<Ponto e={contra(cart.pior_12m, mod.pior_12m, 0.02)} titulo="contra o modelo" /></>, pct(sug?.pior_12m, 1), pct(mod.pior_12m, 1), "—"],
  ];
  return (
    <table className="fx-tabela">
      <thead>
        <tr>
          <th scope="col">Métrica</th>
          <th scope="col">Carteira</th>
          <th scope="col">Sug. {perfil}</th>
          <th scope="col">Mod. {perfil}</th>
          <th scope="col">Perfil</th>
        </tr>
      </thead>
      <tbody>
        {linhas.map(([nome, cartV, sugV, modV, perfilV]) => (
          <tr key={nome}>
            <td>{nome}</td>
            <td className="fx-forte">{cartV}</td>
            <td className="fx-sug">{sugV}</td>
            <td>{modV}</td>
            <td className="fx-mudo">{perfilV}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/* ------------------------------------------------------------------ PRFL */

function PainelPerfil({ cliente }: { cliente: ClienteDetalhe }) {
  const f = cliente.ficha;
  const s = f.suitability;
  return (
    <Painel cod="PRFL" titulo="Perfil do cliente">
      <dl className="fx-fatos">
        <div><dt>Patrimônio</dt><dd>{moeda(f.patrimonio_total)}</dd></div>
        <div><dt>No BTG</dt><dd>{moeda(f.patrimonio_investido_btg)} · {pct(f.patrimonio_investido_btg / f.patrimonio_total, 0)}</dd></div>
        <div><dt>Horizonte</dt><dd>{f.horizonte_anos} anos</dd></div>
        <div><dt>Liquidez</dt><dd title={f.liquidez.necessidade}>{moeda(f.liquidez.valor)} em {f.liquidez.prazo_meses} meses</dd></div>
        <div><dt>Banker</dt><dd className="fx-txt">{f.banker}</dd></div>
        <div><dt>Cliente desde</dt><dd>{fmtData(f.cliente_desde)}</dd></div>
        {/* só o perfil em que o cliente se encaixa; a suitability detalhada volta depois (pedido de 03/12/2026) */}
        <div className="fx-fato-largo">
          <dt>Perfil encaixado</dt>
          <dd>{s?.perfil ?? f.perfil_declarado}</dd>
        </div>
      </dl>
      <div className="fx-sub"><span>Objetivos</span></div>
      <ul className="fx-objetivos">
        {f.objetivos.map((o) => (
          <li key={o}>{o}</li>
        ))}
      </ul>
    </Painel>
  );
}

/* ------------------------------------------------------------------ COMP */

function PainelComposicao({ cliente, p }: { cliente: ClienteDetalhe; p: PerformanceCliente }) {
  const carteira = cliente.contexto.classes_da_carteira;
  const modelo = cliente.contexto.perfil_btg.classes_na_base;
  const sug = p.sugerida?.classes ?? {};
  const linhas = ORDEM_CLASSES.map((id) => ({ id, c: carteira[id] ?? 0, m: modelo[id] ?? 0, s: sug[id as ClasseBTGId] ?? 0 })).filter(
    (l) => l.c > 5e-4 || l.m > 5e-4 || l.s > 5e-4,
  );
  return (
    <Painel cod="COMP" titulo="Classes e posições" className="fx-largo">
      <div className="fx-lado">
        <div>
          <table className="fx-tabela">
            <thead>
              <tr><th scope="col">Classe</th><th scope="col">Carteira</th><th scope="col">Mod. {p.perfil}</th><th scope="col">Sug. {p.perfil}</th><th scope="col">Δ mod.</th></tr>
            </thead>
            <tbody>
              {linhas.map((l) => {
                const fora = Math.abs(l.c - l.m) > 0.05;
                return (
                  <tr key={l.id}>
                    <td>{NOME_CURTO_CLASSE[l.id]}</td>
                    <td className={fora ? "fx-fora" : undefined}>{pct(l.c, 0)}<span className="fx-barrinha" style={{ width: `${l.c * 36}px` }} aria-hidden="true" /></td>
                    <td>{pct(l.m, 0)}</td>
                    <td className="fx-sug">{pct(l.s, 0)}</td>
                    <td className={fora ? "fx-fora" : "fx-mudo"}>{pp1(l.c - l.m)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {p.sugerida && (
            <p className="fx-nota">
              Sugerida {p.perfil}: {Object.entries(p.sugerida.pesos).map(([a, w]) => `${a} ${pct(w, 1)}`).join(" · ")} ·{" "}
              {pct(p.sugerida.fracao_no_regime, 0)} da nuvem de estresse no regime do perfil. Em vermelho, classes a mais de 5 p.p. do modelo.
            </p>
          )}
        </div>
        <div>
          <table className="fx-tabela">
            <thead>
              <tr><th scope="col">Posição</th><th scope="col">Peso</th><th scope="col">Ret. a.a.</th><th scope="col">Vol.</th><th scope="col" title="Contribuição ao retorno médio anual, em p.p.">Contrib.</th></tr>
            </thead>
            <tbody>
              {p.contribuicao.map((a) => (
                <tr key={a.ativo}>
                  <td title={NOME_CURTO_CLASSE[a.classe]}>{a.ativo}</td>
                  <td>{pct(a.peso, 1)}</td>
                  <td>{pct(a.retorno_anualizado, 1)}</td>
                  <td>{pct(a.volatilidade, 1)}</td>
                  <td>{num(a.contribuicao * 100, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </Painel>
  );
}

/* ------------------------------------------------------------------ a aba */

interface Props {
  cliente: ClienteDetalhe;
}

export function FichaVisao({ cliente }: Props) {
  const id = cliente.ficha.id;
  const [carga, setCarga] = useState<{ id: string; dados: PerformanceCliente | null; erro: ApiError | null } | null>(null);
  const [periodo, setPeriodo] = useState("tudo");
  const [grafRisco, setGrafRisco] = useState<"vol" | "queda">("vol");

  useEffect(() => {
    const ac = new AbortController();
    obterPerformance(id, ac.signal)
      .then((dados) => setCarga({ id, dados, erro: null }))
      .catch((e) => {
        if (!ehAbort(e)) setCarga({ id, dados: null, erro: comoApiError(e) });
      });
    return () => ac.abort();
  }, [id]);

  const p = carga?.id === id ? carga.dados : null;
  const per = p?.periodos.find((x) => x.id === periodo) ?? p?.periodos[p.periodos.length - 1] ?? null;
  const tudo = p?.periodos.find((x) => x.id === "tudo") ?? null;

  const linhasRent = useMemo(
    () => (per ? LINHAS_RENTABILIDADE.flatMap((id) => per.linhas.filter((l) => l.id === id)) : []),
    [per],
  );
  const opRent = useMemo(() => (p && per ? opcaoRentabilidade(linhasRent, p.perfil) : null), [p, per, linhasRent]);
  const opRel = useMemo(() => (p && tudo ? opcaoRelativoCdi(tudo.linhas, p.perfil) : null), [p, tudo]);
  const opAnos = useMemo(() => (p ? opcaoAnos(p) : null), [p]);
  const opRisco = useMemo(() => (p ? (grafRisco === "vol" ? opcaoVol(p) : opcaoQueda(p)) : null), [p, grafRisco]);

  if (carga?.id === id && carga.erro) {
    return <Estado tipo="erro" erro={carga.erro} titulo="Não foi possível calcular a performance do cliente" />;
  }
  if (!p || !per || !tudo || !opRent || !opRel || !opAnos || !opRisco) {
    return <Estado tipo="carregando" mensagem="Calculando o histórico da carteira…" />;
  }

  const cartTudo = tudo.linhas.find((l) => l.id === "carteira")!;
  const relFim = (() => {
    const cdi = tudo.linhas.find((l) => l.id === "cdi")!;
    return cartTudo.base100.valores[cartTudo.base100.valores.length - 1] / cdi.base100.valores[cdi.base100.valores.length - 1] - 1;
  })();
  const anosAcima = p.anos.filter((a) => a.carteira >= a.cdi).length;
  const v12 = p.risco.vol12.carteira;
  const dentro = v12
    ? v12.valores.filter((v) => v >= p.risco.regime.inf * 100 && (p.risco.regime.sup == null || v < p.risco.regime.sup * 100)).length / v12.valores.length
    : 0;
  const sugTudo = tudo.linhas.find((l) => l.id === "sugerida");

  return (
    <div className="fx-geral">
      <div className="fx-metade fx-graficos">
        <Painel
          cod="PERF"
          titulo="Rentabilidade acumulada"
          ctl={
            <div role="group" aria-label="Período">
              {p.periodos.map((x) => (
                <button key={x.id} type="button" aria-pressed={x.id === per.id} onClick={() => setPeriodo(x.id)}>
                  {PERIODO_CURTO[x.id] ?? x.nome}
                </button>
              ))}
            </div>
          }
        >
          <div className="fx-legenda-linhas" aria-hidden="true">
            {linhasRent.map((l) => (
              <span key={l.id}><i data-linha={l.id} />{nomeLinha(l.id, p.perfil)}</span>
            ))}
          </div>
          <Grafico opcao={opRent} rotulo="Rentabilidade acumulada da carteira, do modelo do perfil, do CDI e do IBOV" />
          <TabelaPeriodo linhas={linhasRent} inicio={per.inicio} perfil={p.perfil} />
        </Painel>
        <Painel cod="CDI" titulo="Contra o CDI">
          <div className="fx-lado fx-cresce">
            <div>
              <div className="fx-sub"><span>Carteira ÷ CDI · base 100</span><span className="fx-m">{pp1(relFim)} p.p. desde 2015</span></div>
              <Grafico opcao={opRel} rotulo="Carteira e sugerida em relação ao CDI" />
            </div>
            <div>
              <div className="fx-sub"><span>Carteira − CDI por ano (p.p.)</span><span className="fx-m">{anosAcima} de {p.anos.length} anos acima</span></div>
              <Grafico opcao={opAnos} rotulo="Diferença anual entre a carteira e o CDI" />
            </div>
          </div>
        </Painel>
      </div>

      <div className="fx-metade fx-perfil">
        <PainelPerfil cliente={cliente} />
        <Painel cod="RISK" titulo="Carteira contra o perfil · desde 2015">
          <TabelaRisco cliente={cliente} p={p} />
          <div className="fx-sub fx-sub-ctl">
            <div className="fx-ctl" role="group" aria-label="Gráfico de risco">
              <button type="button" aria-pressed={grafRisco === "vol"} onClick={() => setGrafRisco("vol")}>Vol 12m</button>
              <button type="button" aria-pressed={grafRisco === "queda"} onClick={() => setGrafRisco("queda")}>Queda</button>
            </div>
            <span className="fx-m">
              {grafRisco === "vol"
                ? `${num(dentro * 100, 0)}% das janelas no regime ${p.perfil} · hoje ${num(v12?.valores[v12.valores.length - 1], 1)}%`
                : `máx. ${pct(cartTudo.metricas.queda_maxima, 1)}${sugTudo ? ` · sug. ${pct(sugTudo.metricas.queda_maxima, 1)}` : ""}`}
            </span>
          </div>
          <Grafico opcao={opRisco} rotulo={grafRisco === "vol" ? "Volatilidade de 12 meses contra a faixa do perfil" : "Queda desde o pico"} />
        </Painel>
        <PainelComposicao cliente={cliente} p={p} />
      </div>
    </div>
  );
}
