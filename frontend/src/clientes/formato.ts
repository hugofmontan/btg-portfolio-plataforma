/** DEMO clientes: formatos da aba Clientes (o pct é o mesmo de src/format.ts). */

import { num } from "../format";

export { pct } from "../format";

const TRACO = "—";

function valido(x: number | null | undefined): x is number {
  return typeof x === "number" && Number.isFinite(x);
}

const MILHOES = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 });
const MILHARES = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 0 });

/** 25e6 -> "R$ 25 mi", 6.5e6 -> "R$ 6,5 mi", 8e5 -> "R$ 800 mil" */
export function moeda(reais: number | null | undefined): string {
  if (!valido(reais)) return TRACO;
  if (reais >= 1e6) return `R$ ${MILHOES.format(reais / 1e6)} mi`;
  if (reais >= 1e3) return `R$ ${MILHARES.format(reais / 1e3)} mil`;
  return `R$ ${MILHARES.format(reais)}`;
}

/** 0.05 -> "+0,05", -0.12 -> "−0,12" (o menos é o sinal tipográfico; zero fica sem sinal). */
export function comSinal(x: number | null | undefined, casas = 2): string {
  if (!valido(x)) return TRACO;
  const texto = num(Math.abs(x), casas);
  if (texto === num(0, casas)) return texto;
  return `${x < 0 ? "−" : "+"}${texto}`;
}

/** 0.0044 -> "+0,44 p.p." (diferença de duas taxas em decimal) */
export function pp(x: number | null | undefined, casas = 2): string {
  if (!valido(x)) return TRACO;
  return `${comSinal(x * 100, casas)} p.p.`;
}

/** Classe do selo pela severidade do alerta: "alta" → alerta; "baixa" → neutro; o resto → aviso. */
export function classeSeveridade(severidade: string): string {
  if (severidade === "alta") return "cli-selo-alta";
  if (severidade === "baixa") return "cli-selo-baixa";
  return "cli-selo-aviso";
}
