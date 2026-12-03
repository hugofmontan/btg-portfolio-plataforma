import { useMemo } from "react";
import { num } from "../format";
import { useECharts, type OpcaoGrafico } from "../hooks/useECharts";
import { PALETA_RESERVA, PALETA_SERIES, cores, esc } from "../tema";
import type { MetricaSerie } from "../types";

/** Fonte dos números no canvas do ECharts (ele não lê variáveis de CSS). */
const MONO = '"IBM Plex Mono", ui-monospace, Consolas, monospace';

interface Props {
  metricas: MetricaSerie[];
  destaque: string | null;
  aoDestacar: (serie: string | null) => void;
}

/** Painel R×R da tela Mercado: volatilidade × retorno anual de cada série, com a linha do CDI. */
export function RiscoRetornoChart({ metricas, destaque, aoDestacar }: Props) {
  const opcao = useMemo<OpcaoGrafico>(() => {
    const c = cores();
    const cdi = metricas.find((m) => m.papel === "classe_e_rf");
    const eixo = { color: c.suave, fontSize: 10, fontFamily: MONO };
    return {
      animation: false,
      grid: { left: 40, right: 24, top: 12, bottom: 34 },
      tooltip: {
        trigger: "item",
        confine: true,
        backgroundColor: c.superficie,
        borderColor: c.n300,
        textStyle: { color: c.texto, fontSize: 11 },
        formatter: (p) => {
          const m = metricas[(p as { dataIndex: number }).dataIndex];
          return `<b>${esc(m.serie)}</b><br/>Vol ${num(m.volatilidade * 100, 1)}% · retorno ${num(m.retorno_anualizado * 100, 1)}% a.a.<br/>Sharpe ${num(m.sharpe, 2)}`;
        },
      },
      xAxis: { type: "value", min: 0, name: "Volatilidade anual (%)", nameLocation: "middle", nameGap: 22, nameTextStyle: { color: c.suave, fontSize: 10 }, axisLabel: eixo, splitLine: { lineStyle: { color: c.n100 } } },
      yAxis: { type: "value", scale: true, axisLabel: { ...eixo, formatter: (v: number) => num(v, 0) }, splitLine: { lineStyle: { color: c.n100 } } },
      series: [
        {
          type: "scatter",
          cursor: "pointer",
          data: metricas.map((m, i) => ({
            value: [m.volatilidade * 100, m.retorno_anualizado * 100],
            symbolSize: m.serie === destaque ? 15 : 10,
            itemStyle: {
              color: PALETA_SERIES[m.serie] ?? PALETA_RESERVA[i % PALETA_RESERVA.length],
              opacity: destaque && m.serie !== destaque ? 0.25 : 1,
              borderColor: c.superficie,
              borderWidth: 1,
            },
          })),
          label: { show: true, position: "right", fontSize: 9.5, color: c.n700, formatter: (p) => metricas[p.dataIndex].serie },
          labelLayout: { hideOverlap: true },
          markLine: cdi
            ? {
                silent: true,
                symbol: "none",
                lineStyle: { color: c.suave, type: "dashed" },
                label: { formatter: "CDI", fontSize: 9, color: c.suave, position: "insideEndTop" },
                data: [{ yAxis: cdi.retorno_anualizado * 100 }],
              }
            : undefined,
        },
      ],
    };
  }, [metricas, destaque]);
  const ref = useECharts(opcao, (e) => {
    if (typeof e.dataIndex === "number") {
      const s = metricas[e.dataIndex].serie;
      aoDestacar(destaque === s ? null : s);
    }
  });
  return <div ref={ref} className="fx-grafico" role="img" aria-label="Volatilidade e retorno anual de cada série" />;
}
