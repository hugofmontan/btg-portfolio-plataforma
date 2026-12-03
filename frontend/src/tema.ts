import { cssVar } from "./hooks/useECharts";

/** Escala do Sharpe nos gráficos: claro = Sharpe baixo, escuro = alto. */
export const ESCALA_SHARPE = ["#A9C7E8", "#6BAAFF", "#2B74DF", "#10408D", "#001E61"];

/**
 * Cores fixas por série na tela de Performance: azuis da marca, neutros,
 * um verde-petróleo e um âmbar discretos. O BTG ALPHA (FIA) usa --alerta.
 * Revisão 26/11/2026: IDA IPCA e IDA DI (crédito privado, base de 12 séries) reusam
 * tokens da marca (--btg-600 e --btg-400); nenhuma cor nova.
 */
export const PALETA_SERIES: Record<string, string> = {
  CDI: "#8C939D",
  "IRF-M": "#6BAAFF",
  "IMA-B5": "#2B74DF",
  "IMA-B": "#10408D",
  "IMA-B5+": "#05132A",
  IHFA: "#1F7A7A",
  IBOV: "#B7862B",
  "S&P BRL": "#56677F",
  "BTG ALPHA": "#C0392B",
  BRL: "#B4B8BF",
  "IDA IPCA": "#195AB4",
  "IDA DI": "#549CFF",
};

/** Reserva para séries fora da lista acima (mesma família de cores). */
export const PALETA_RESERVA = [
  "#195AB4",
  "#549CFF",
  "#0B2859",
  "#233446",
  "#4A5A6E",
  "#A9C7E8",
];

/** Cores de tokens.css lidas em tempo de execução para o canvas do ECharts. */
export function cores() {
  return {
    base: cssVar("--btg-base", "#05132A"),
    b900: cssVar("--btg-900", "#001E61"),
    b800: cssVar("--btg-800", "#0B2859"),
    b700: cssVar("--btg-700", "#10408D"),
    b600: cssVar("--btg-600", "#195AB4"),
    b500: cssVar("--btg-500", "#2B74DF"),
    b300: cssVar("--btg-300", "#6BAAFF"),
    b200: cssVar("--btg-200", "#A9C7E8"),
    superficie: cssVar("--superficie", "#FFFFFF"),
    n100: cssVar("--neutro-100", "#E6E7EA"),
    n300: cssVar("--neutro-300", "#B4B8BF"),
    n700: cssVar("--neutro-700", "#233446"),
    alerta: cssVar("--alerta", "#C0392B"),
    aviso: cssVar("--aviso", "#B7862B"),
    sucesso: cssVar("--sucesso", "#177564"),
    texto: cssVar("--texto", "#05132A"),
    suave: cssVar("--texto-suave", "#4A5A6E"),
    fonte: cssVar("--fonte", "Inter, system-ui, sans-serif"),
  };
}

/** Escapa texto que vai para tooltips HTML do ECharts (ex.: "S&P BRL"). */
export function esc(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
