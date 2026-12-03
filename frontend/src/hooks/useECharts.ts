import { useEffect, useRef } from "react";
import * as echarts from "echarts";

export type OpcaoGrafico = echarts.EChartsOption;
export type EventoGrafico = echarts.ECElementEvent;

/**
 * Lê um token de cor do tokens.css (ECharts desenha em canvas e não entende var()).
 * Mantém a fonte única da identidade visual no CSS.
 */
export function cssVar(nome: string, reserva: string): string {
  if (typeof document === "undefined") return reserva;
  const v = getComputedStyle(document.documentElement).getPropertyValue(nome).trim();
  return v || reserva;
}

/**
 * Cria a instância ECharts (canvas) no elemento do ref, redimensiona com
 * ResizeObserver, aplica `setOption(opcao, { notMerge: true })` a cada nova
 * opção e descarta a instância ao desmontar.
 */
export function useECharts(
  opcao: OpcaoGrafico | null,
  aoClicar?: (evento: EventoGrafico) => void,
  /**
   * Com zoom (dataZoom): enquanto esta chave não muda, o zoom do usuário sobrevive às novas opções
   * (clicar num ponto, trocar o perfil); quando muda (nova simulação), o zoom volta ao gráfico inteiro.
   */
  chaveZoom?: unknown,
) {
  const ref = useRef<HTMLDivElement | null>(null);
  const graficoRef = useRef<echarts.ECharts | null>(null);
  const cliqueRef = useRef(aoClicar);
  const chaveRef = useRef<unknown>(undefined);

  useEffect(() => {
    cliqueRef.current = aoClicar;
  });

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const grafico = echarts.init(el, undefined, { renderer: "canvas" });
    graficoRef.current = grafico;
    grafico.on("click", (evento) => cliqueRef.current?.(evento as EventoGrafico));
    const observador = new ResizeObserver(() => grafico.resize());
    observador.observe(el);
    return () => {
      observador.disconnect();
      grafico.dispose();
      graficoRef.current = null;
    };
  }, []);

  useEffect(() => {
    const grafico = graficoRef.current;
    if (!grafico) return;
    if (!opcao) {
      grafico.clear();
      return;
    }
    // zoom atual (start/end em %) de cada dataZoom, reaplicado depois do notMerge
    const mesmaChave = chaveZoom !== undefined && chaveRef.current === chaveZoom;
    chaveRef.current = chaveZoom;
    const anteriores = mesmaChave
      ? ((grafico.getOption()?.dataZoom as { start?: number; end?: number }[] | undefined) ?? [])
      : [];
    if (Array.isArray(opcao.dataZoom) && anteriores.length) {
      const dataZoom = opcao.dataZoom.map((dz, i) =>
        anteriores[i] ? { ...dz, start: anteriores[i].start, end: anteriores[i].end } : dz,
      );
      grafico.setOption({ ...opcao, dataZoom }, { notMerge: true });
    } else grafico.setOption(opcao, { notMerge: true });
  }, [opcao, chaveZoom]);

  return ref;
}
