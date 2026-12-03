import { useEffect, useMemo, useState } from "react";
import { comoApiError, ehAbort, type ApiError } from "../api";
import { Estado } from "../components/Estado";
import { data as fmtData, num, pct } from "../format";
import { useECharts, type OpcaoGrafico } from "../hooks/useECharts";
import { cores, esc } from "../tema";
import { obterPerformance } from "./apiClientes";
import type { LinhaPerformance, LinhaPerformanceId, PerformanceCliente as Dados, PeriodoPerformance } from "./tipos";

/** Cor de cada linha: a carteira no azul do header, o modelo do BTG num azul claro, o CDI cinza tracejado. */
function estilo(id: LinhaPerformanceId) {
  const c = cores();
  if (id === "carteira") return { cor: c.b900, largura: 2.5, tipo: "solid" as const };
  if (id === "perfil") return { cor: c.b300, largura: 2, tipo: "solid" as const };
  return { cor: c.n700, largura: 1.5, tipo: "dashed" as const };
}

function opcaoBase100(p: PeriodoPerformance): OpcaoGrafico {
  const c = cores();
  return {
    animation: false,
    textStyle: { fontFamily: c.fonte },
    grid: { left: 52, right: 128, top: 16, bottom: 28 },
    tooltip: {
      trigger: "axis",
      confine: true,
      backgroundColor: c.superficie,
      borderColor: c.n100,
      textStyle: { color: c.texto, fontSize: 12 },
      formatter: (params) => {
        const lista = Array.isArray(params) ? params : [params];
        if (!lista.length) return "";
        const d = String((lista[0].value as [string, number])[0]);
        const linhas = lista.map((q) => {
          const v = (q.value as [string, number])[1];
          return `${q.marker} ${esc(q.seriesName ?? "")}: <b>${num(v, 1)}</b> (${pct(v / 100 - 1, 1)})`;
        });
        return [`<b>${fmtData(d)}</b>`, ...linhas].join("<br/>");
      },
    },
    xAxis: {
      type: "time",
      axisLabel: { color: c.suave, fontSize: 11, hideOverlap: true },
      axisLine: { lineStyle: { color: c.n300 } },
      splitLine: { show: false },
    },
    yAxis: {
      type: "value",
      scale: true,
      axisLabel: { color: c.suave, fontSize: 11 },
      splitLine: { lineStyle: { color: c.n100 } },
    },
    series: p.linhas.map((l) => {
      const e = estilo(l.id);
      const ultimo = l.base100.valores[l.base100.valores.length - 1];
      return {
        id: l.id,
        name: l.nome,
        type: "line" as const,
        showSymbol: false,
        data: l.base100.datas.map((d, i) => [d, l.base100.valores[i]]),
        lineStyle: { color: e.cor, width: e.largura, type: e.tipo },
        itemStyle: { color: e.cor },
        z: l.id === "carteira" ? 3 : 2,
        // rótulo direto no fim de cada linha: identidade sem depender só da cor
        endLabel: {
          show: true,
          formatter: `${l.id === "perfil" ? "Modelo BTG" : l.id === "cdi" ? "CDI" : "Carteira"} ${num(ultimo, 0)}`,
          color: c.texto,
          fontSize: 11,
          fontWeight: l.id === "carteira" ? 700 : 500,
        },
        labelLayout: { moveOverlap: "shiftY" },
      };
    }),
  };
}

function opcaoQueda(l: LinhaPerformance): OpcaoGrafico {
  const c = cores();
  const q = l.queda!;
  return {
    animation: false,
    textStyle: { fontFamily: c.fonte },
    grid: { left: 52, right: 128, top: 8, bottom: 24 },
    tooltip: {
      trigger: "axis",
      confine: true,
      backgroundColor: c.superficie,
      borderColor: c.n100,
      textStyle: { color: c.texto, fontSize: 12 },
      formatter: (params) => {
        const p = Array.isArray(params) ? params[0] : params;
        if (!p) return "";
        const [d, v] = p.value as [string, number];
        return `<b>${fmtData(d)}</b><br/>Abaixo do pico: <b>${num(v, 1)}%</b>`;
      },
    },
    xAxis: { type: "time", axisLabel: { show: false }, axisLine: { lineStyle: { color: c.n300 } }, splitLine: { show: false } },
    yAxis: {
      type: "value",
      max: 0,
      axisLabel: { color: c.suave, fontSize: 11, formatter: (v: number) => `${num(v, 0)}%` },
      splitLine: { lineStyle: { color: c.n100 } },
    },
    series: [
      {
        type: "line",
        name: "Queda desde o pico",
        showSymbol: false,
        data: q.datas.map((d, i) => [d, q.valores[i]]),
        lineStyle: { color: c.alerta, width: 1.5 },
        itemStyle: { color: c.alerta },
        areaStyle: { color: c.alerta, opacity: 0.12 },
      },
    ],
  };
}

function GraficoBase100({ periodo }: { periodo: PeriodoPerformance }) {
  const opcao = useMemo(() => opcaoBase100(periodo), [periodo]);
  const ref = useECharts(opcao);
  return (
    <div
      ref={ref}
      className="perfcli-grafico"
      role="img"
      aria-label={`Base 100 de ${fmtData(periodo.inicio)} a ${fmtData(periodo.fim)}: carteira do cliente, carteira-modelo do BTG e CDI`}
    />
  );
}

function GraficoQueda({ linha }: { linha: LinhaPerformance }) {
  const opcao = useMemo(() => opcaoQueda(linha), [linha]);
  const ref = useECharts(opcao);
  return (
    <div
      ref={ref}
      className="perfcli-queda"
      role="img"
      aria-label={`Queda da carteira desde o pico, máxima de ${pct(linha.metricas.queda_maxima, 1)}`}
    />
  );
}

const COLUNAS: { chave: keyof LinhaPerformance["metricas"]; rotulo: string; tipo: "pct" | "num" }[] = [
  { chave: "retorno_acumulado", rotulo: "Acumulado", tipo: "pct" },
  { chave: "retorno_anualizado", rotulo: "Ao ano", tipo: "pct" },
  { chave: "volatilidade", rotulo: "Volatilidade", tipo: "pct" },
  { chave: "sharpe", rotulo: "Sharpe", tipo: "num" },
  { chave: "queda_maxima", rotulo: "Queda máxima", tipo: "pct" },
  { chave: "pior_12m", rotulo: "Pior 12 meses", tipo: "pct" },
  { chave: "melhor_12m", rotulo: "Melhor 12 meses", tipo: "pct" },
];

function TabelaMetricas({ periodo }: { periodo: PeriodoPerformance }) {
  return (
    <div className="tabela-envelope">
      <table className="tabela perfcli-metricas">
        <thead>
          <tr>
            <th scope="col">Carteira</th>
            {COLUNAS.map((col) => (
              <th key={col.chave} scope="col">
                {col.rotulo}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {periodo.linhas.map((l) => (
            <tr key={l.id} className={l.id === "carteira" ? "destaque" : undefined}>
              <td>
                <span className="perfcli-amostra" data-linha={l.id} aria-hidden="true" />
                {l.nome}
              </td>
              {COLUNAS.map((col) => {
                const v = l.metricas[col.chave];
                // Sharpe do CDI é zero por construção: traço em vez de 0,00
                const vazio = v === null || (l.id === "cdi" && (col.chave === "sharpe" || col.chave === "queda_maxima"));
                return (
                  <td key={col.chave} className={!vazio && typeof v === "number" && v < 0 ? "negativo" : undefined}>
                    {vazio ? "—" : col.tipo === "pct" ? pct(v as number, 2) : num(v as number, 2)}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function TabelaAnos({ dados }: { dados: Dados }) {
  const anos = [...dados.anos].reverse();
  return (
    <div className="tabela-envelope">
      <table className="tabela perfcli-anos">
        <caption className="card-titulo perfcli-legenda-tabela">Retorno por ano</caption>
        <thead>
          <tr>
            <th scope="col">Ano</th>
            <th scope="col">Carteira</th>
            <th scope="col">Modelo {dados.perfil}</th>
            <th scope="col">CDI</th>
            <th scope="col">Carteira − CDI</th>
          </tr>
        </thead>
        <tbody>
          {anos.map((a) => {
            const dif = a.carteira - a.cdi;
            return (
              <tr key={a.ano}>
                <td>
                  {a.ano}
                  {a.parcial && <span className="parcial">parcial</span>}
                </td>
                <td className={a.carteira < 0 ? "negativo" : undefined}>{pct(a.carteira, 1)}</td>
                <td className={a.perfil < 0 ? "negativo" : undefined}>{pct(a.perfil, 1)}</td>
                <td>{pct(a.cdi, 1)}</td>
                <td className={dif < 0 ? "negativo" : undefined}>
                  {dif < 0 ? "−" : "+"}
                  {num(Math.abs(dif) * 100, 1)} p.p.
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function TabelaContribuicao({ dados }: { dados: Dados }) {
  const total = dados.contribuicao.reduce((s, c) => s + c.contribuicao, 0);
  return (
    <div className="tabela-envelope">
      <table className="tabela perfcli-contribuicao">
        <caption className="card-titulo perfcli-legenda-tabela">Contribuição por ativo (desde 2015)</caption>
        <thead>
          <tr>
            <th scope="col">Ativo</th>
            <th scope="col">Peso</th>
            <th scope="col">Retorno a.a.</th>
            <th scope="col">Vol. a.a.</th>
            <th scope="col">Contribuição</th>
          </tr>
        </thead>
        <tbody>
          {dados.contribuicao.map((c) => (
            <tr key={c.ativo}>
              <td>{c.ativo}</td>
              <td>{pct(c.peso, 1)}</td>
              <td>{pct(c.retorno_anualizado, 1)}</td>
              <td>{pct(c.volatilidade, 1)}</td>
              <td>
                {num(c.contribuicao * 100, 2)} p.p.
                <span className="parcial">{pct(total > 0 ? c.contribuicao / total : 0, 0)}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** DEMO clientes: histórico da carteira do cliente contra a carteira-modelo do perfil declarado e o CDI. */
export function PerformanceCliente({ id }: { id: string }) {
  const [carga, setCarga] = useState<{ id: string; dados: Dados | null; erro: ApiError | null } | null>(null);
  const [periodoId, setPeriodoId] = useState("tudo");

  useEffect(() => {
    const ac = new AbortController();
    obterPerformance(id, ac.signal)
      .then((dados) => setCarga({ id, dados, erro: null }))
      .catch((e) => {
        if (!ehAbort(e)) setCarga({ id, dados: null, erro: comoApiError(e) });
      });
    return () => ac.abort();
  }, [id]);

  const atual = carga?.id === id ? carga : null;
  const dados = atual?.dados ?? null;
  const periodo = dados?.periodos.find((p) => p.id === periodoId) ?? dados?.periodos[dados.periodos.length - 1] ?? null;
  const carteira = periodo?.linhas.find((l) => l.id === "carteira") ?? null;

  return (
    <section className="card perfcli" aria-label="Performance da carteira">
      <div className="perfcli-topo">
        <h2 className="card-titulo">Performance da carteira</h2>
        {dados && (
          <div className="segmentado" role="group" aria-label="Período">
            {dados.periodos.map((p) => (
              <button key={p.id} type="button" aria-pressed={p.id === periodo?.id} onClick={() => setPeriodoId(p.id)}>
                {p.nome}
              </button>
            ))}
          </div>
        )}
      </div>

      {!atual && <Estado tipo="carregando" mensagem="Calculando o histórico da carteira…" />}
      {atual?.erro && <Estado tipo="erro" erro={atual.erro} titulo="Não foi possível calcular a performance" />}

      {dados && periodo && (
        <>
          <p className="ajuda">
            {fmtData(periodo.inicio)} a {fmtData(periodo.fim)} · base 100 no início do período. {dados.metodo}
          </p>
          <GraficoBase100 periodo={periodo} />
          {carteira?.queda && (
            <>
              <h3 className="perfcli-subtitulo">Queda da carteira desde o pico</h3>
              <GraficoQueda linha={carteira} />
            </>
          )}
          <TabelaMetricas periodo={periodo} />
          <div className="perfcli-tabelas">
            <TabelaAnos dados={dados} />
            <TabelaContribuicao dados={dados} />
          </div>
        </>
      )}
    </section>
  );
}
