import { useMemo } from "react";
import { num } from "../format";
import { useECharts, type OpcaoGrafico } from "../hooks/useECharts";
import { cores, esc } from "../tema";
import type { CorrelacaoResposta } from "../types";

const MONO = '"IBM Plex Mono", ui-monospace, Consolas, monospace';

/** Painel CORR da tela Mercado: mapa de calor da correlação dos retornos diários (vermelho −1, azul +1). */
export function CorrelacaoChart({ dados, destaque }: { dados: CorrelacaoResposta; destaque: string | null }) {
  const opcao = useMemo<OpcaoGrafico>(() => {
    const c = cores();
    const at = dados.ativos;
    const eixo = { color: c.suave, fontSize: 9.5 };
    const pontos = at.flatMap((_, i) =>
      at.map((__, j) => {
        const v = dados.matriz[i][j];
        const foco = !destaque || at[i] === destaque || at[j] === destaque;
        return {
          value: [j, i, v],
          itemStyle: { opacity: foco ? 1 : 0.25 },
          label: { color: Math.abs(v) > 0.45 ? c.superficie : c.n700 },
        };
      }),
    );
    return {
      animation: false,
      grid: { left: 66, right: 46, top: 6, bottom: 58 },
      tooltip: {
        confine: true,
        backgroundColor: c.superficie,
        borderColor: c.n300,
        textStyle: { color: c.texto, fontSize: 11 },
        formatter: (p) => {
          const [j, i, v] = (p as unknown as { data: { value: [number, number, number] } }).data.value;
          return `<b>${esc(at[i])} × ${esc(at[j])}</b><br/>Correlação ${num(v, 2)}`;
        },
      },
      xAxis: { type: "category", data: at, axisLabel: { ...eixo, rotate: 45 }, axisTick: { show: false }, splitLine: { show: false } },
      yAxis: { type: "category", data: at, axisLabel: eixo, axisTick: { show: false }, splitLine: { show: false } },
      visualMap: {
        min: -1,
        max: 1,
        orient: "vertical",
        right: 2,
        top: "middle",
        itemHeight: 110,
        itemWidth: 9,
        text: ["+1", "−1"],
        textStyle: { color: c.suave, fontSize: 9 },
        inRange: { color: [c.alerta, c.n100, c.b900] },
      },
      series: [
        {
          type: "heatmap",
          data: pontos,
          label: { show: true, fontSize: 8.5, fontFamily: MONO, formatter: (p) => num((p.value as number[])[2], 1) },
          itemStyle: { borderColor: c.superficie, borderWidth: 1 },
        },
      ],
    };
  }, [dados, destaque]);
  const ref = useECharts(opcao);
  return <div ref={ref} className="fx-grafico" role="img" aria-label="Matriz de correlação dos retornos diários das séries" />;
}
