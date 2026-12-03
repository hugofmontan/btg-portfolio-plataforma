import { useMemo } from "react";
import { data as fmtData, num } from "../format";
import { useECharts, type OpcaoGrafico } from "../hooks/useECharts";
import { PALETA_RESERVA, PALETA_SERIES, cores, esc } from "../tema";
import type { PerformanceResposta } from "../types";

interface Props {
  resposta: PerformanceResposta;
  ordem: string[];
  escalaLog: boolean;
  /** série em destaque (as outras esmaecem); null = todas iguais */
  destaque?: string | null;
  /** painel da tela Mercado: sem legenda (rótulo no fim de cada linha) e sem a barra de zoom */
  compacto?: boolean;
}

/** O fundo de ações do BTG (FIA) é a série em destaque. */
const FIA = "BTG ALPHA";

function opcao(r: PerformanceResposta, ordem: string[], log: boolean, destaque: string | null, compacto: boolean): OpcaoGrafico {
  const c = cores();
  const nomes = ordem.filter((n) => r.base100[n]);
  for (const n of Object.keys(r.base100)) if (!nomes.includes(n)) nomes.push(n);

  let reserva = 0;
  const corDe = (n: string) => {
    if (n === FIA) return c.alerta;
    return PALETA_SERIES[n] ?? PALETA_RESERVA[reserva++ % PALETA_RESERVA.length];
  };

  return {
    animation: false,
    textStyle: { fontFamily: c.fonte },
    grid: compacto ? { left: 44, right: 88, top: 10, bottom: 22 } : { left: 56, right: 24, top: 48, bottom: 78 },
    legend: {
      show: !compacto,
      top: 0,
      left: 0,
      right: 0,
      type: "scroll",
      itemWidth: 16,
      itemHeight: 8,
      textStyle: { color: c.n700, fontSize: 12 },
      data: nomes,
    },
    tooltip: {
      trigger: "axis",
      confine: true,
      textStyle: { fontSize: 12 },
      axisPointer: { type: "line", lineStyle: { color: c.n300 } },
      formatter: (params) => {
        const lista = (Array.isArray(params) ? params : [params]).filter(
          (p) => Array.isArray(p.value) && p.value.length === 2,
        );
        if (!lista.length) return "";
        const dataEixo = String((lista[0].value as [string, number])[0]);
        const linhas = lista
          .map((p) => ({ p, v: Number((p.value as [string, number])[1]) }))
          .sort((a, b) => b.v - a.v)
          .map(
            ({ p, v }) =>
              `<div style="display:flex;justify-content:space-between;gap:16px">` +
              `<span>${p.marker ?? ""}${esc(String(p.seriesName))}</span>` +
              `<b style="font-variant-numeric:tabular-nums">${num(v, 1)}</b></div>`,
          )
          .join("");
        return `<div style="margin-bottom:4px"><b>${fmtData(dataEixo)}</b> · base 100</div>${linhas}`;
      },
    },
    xAxis: {
      type: "time",
      axisLabel: {
        color: c.suave,
        hideOverlap: true,
        formatter: { year: "{yyyy}", month: "{MM}/{yyyy}", day: "{dd}/{MM}/{yy}" },
      },
      axisLine: { lineStyle: { color: c.n300 } },
      splitLine: { show: false },
    },
    yAxis: {
      type: log ? "log" : "value",
      name: compacto ? undefined : "Base 100",
      nameLocation: "middle",
      nameGap: 42,
      nameTextStyle: { color: c.n700, fontSize: 12 },
      scale: true,
      // no eixo log o `scale` não se aplica: aperta o intervalo à mão
      ...(log
        ? {
            min: (e: { min: number }) => e.min * 0.97,
            max: (e: { max: number }) => e.max * 1.03,
          }
        : {}),
      axisLabel: { color: c.suave, formatter: (v: number) => num(v, 0), hideOverlap: true },
      splitLine: { lineStyle: { color: c.n100 } },
    },
    dataZoom: compacto ? [{ type: "inside", xAxisIndex: 0, filterMode: "none" }] : [
      {
        type: "slider",
        xAxisIndex: 0,
        bottom: 12,
        height: 22,
        borderColor: c.n100,
        fillerColor: "rgba(43,116,223,0.12)",
        handleStyle: { color: c.b600 },
        moveHandleStyle: { color: c.b300 },
        dataBackground: { lineStyle: { color: c.n300 }, areaStyle: { color: c.n100 } },
        labelFormatter: (v: number) => fmtData(new Date(v).toISOString()),
        textStyle: { color: c.suave, fontSize: 11 },
      },
    ],
    series: nomes.map((n) => {
      const s = r.base100[n];
      const fia = n === FIA;
      const cor = corDe(n);
      return {
        name: n,
        type: "line" as const,
        data: s.datas.map((d, i) => [d, s.valores[i]]),
        showSymbol: false,
        symbol: "none",
        sampling: "lttb" as const,
        lineStyle: { width: n === destaque ? 2.5 : fia ? 2.5 : 1.5, color: cor, opacity: destaque && n !== destaque ? 0.18 : 1 },
        itemStyle: { color: cor },
        z: n === destaque ? 6 : fia ? 5 : 2,
        endLabel: {
          show: compacto && (!destaque || n === destaque),
          formatter: n,
          color: cor,
          fontSize: 10,
          fontWeight: 600 as const,
        },
        labelLayout: { moveOverlap: "shiftY" as const },
        emphasis: { focus: "series" as const },
      };
    }),
  };
}

export function PerformanceChart({ resposta, ordem, escalaLog, destaque = null, compacto = false }: Props) {
  const op = useMemo(() => opcao(resposta, ordem, escalaLog, destaque, compacto), [resposta, ordem, escalaLog, destaque, compacto]);
  const ref = useECharts(op);
  return (
    <div
      ref={ref}
      className={compacto ? "fx-grafico" : "grafico-perf"}
      role="img"
      aria-label="Evolução em base 100 de cada série da base no período escolhido"
    />
  );
}
