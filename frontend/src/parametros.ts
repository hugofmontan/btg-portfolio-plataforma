/** Formulário do painel de Monte Carlo (carteira informada + estresse) e sua validação. */

import type { MonteCarloPedido } from "./types";

export interface ParametrosForm {
  /** texto do input, em %, por série simulável ("" = vazio, conta como 0) */
  pesosPct: Record<string, string>;
  /** texto do input, em pontos percentuais */
  amplitudePp: string;
  /** texto do input, em %: piso por ativo selecionado na fronteira e na nuvem (0 = sem piso) */
  pesoMinimoPct: string;
  n: string;
  semente: string;
}

/** Tolerância da soma dos pesos, em p.p. */
export const TOLERANCIA_SOMA_PP = 0.01;

export const MSG_CARTEIRA = "Os pesos precisam somar 100% em pelo menos 2 séries.";

/** Converte o texto de um input numérico ("12,5", "12.5", "") em número; "" vira 0. */
export function lerNumero(texto: string): number {
  const t = texto.trim().replace(",", ".");
  if (t === "") return 0;
  return Number(t);
}

/** Resumo da carteira digitada: soma em %, séries com peso > 0 e valores inválidos. */
export function resumoCarteira(pesosPct: Record<string, string>, ordem: string[]) {
  let soma = 0;
  let positivos = 0;
  let invalidos = 0;
  for (const a of ordem) {
    const v = lerNumero(pesosPct[a] ?? "");
    if (!Number.isFinite(v) || v < 0) {
      invalidos++;
      continue;
    }
    soma += v;
    if (v > 0) positivos++;
  }
  const fecha = Math.abs(soma - 100) <= TOLERANCIA_SOMA_PP;
  return { soma, positivos, invalidos, fecha };
}

/** 100/k em cada série, com 1 casa; a última fecha os 100. */
export function pesosIguais(ordem: string[]): Record<string, string> {
  const k = ordem.length;
  const out: Record<string, string> = {};
  if (k === 0) return out;
  const cada = Math.round((100 / k) * 10) / 10;
  ordem.forEach((a, i) => {
    const v = i === k - 1 ? Math.round((100 - cada * (k - 1)) * 10) / 10 : cada;
    out[a] = String(v);
  });
  return out;
}

/** Soma (em %) dos pesos válidos de um subconjunto de séries, para o subtotal por classe. */
export function somaPct(pesosPct: Record<string, string>, nomes: string[]): number {
  let soma = 0;
  for (const a of nomes) {
    const v = lerNumero(pesosPct[a] ?? "");
    if (Number.isFinite(v) && v > 0) soma += v;
  }
  return soma;
}

/** Valida o formulário; devolve o pedido (em decimais) ou a lista de problemas. */
export function validarParametros(
  p: ParametrosForm,
  ordem: string[],
): { ok: true; pedido: MonteCarloPedido } | { ok: false; problemas: string[] } {
  const problemas: string[] = [];

  const r = resumoCarteira(p.pesosPct, ordem);
  if (r.invalidos > 0) problemas.push("Cada peso precisa ser um número ≥ 0.");
  else if (!r.fecha || r.positivos < 2) problemas.push(MSG_CARTEIRA);

  const textoAmp = p.amplitudePp.trim();
  const amplitudePp = Number(textoAmp.replace(",", "."));
  if (textoAmp === "" || !Number.isFinite(amplitudePp) || amplitudePp <= 0 || amplitudePp > 100)
    problemas.push("Amplitude precisa ser maior que 0 e no máximo 100 p.p.");

  const textoPiso = p.pesoMinimoPct.trim();
  const pesoMinimoPct = Number(textoPiso.replace(",", "."));
  if (textoPiso === "" || !Number.isFinite(pesoMinimoPct) || pesoMinimoPct < 0 || pesoMinimoPct > 100)
    problemas.push("Peso mínimo por ativo precisa ser um número entre 0 e 100% (0 = sem piso).");

  const n = Number(p.n);
  if (!Number.isInteger(n) || n < 1 || n > 200000)
    problemas.push("Carteiras (n) precisa ser um inteiro entre 1 e 200.000.");
  let semente: number | null = null;
  if (p.semente.trim() !== "") {
    semente = Number(p.semente);
    if (!Number.isInteger(semente) || semente < 0)
      problemas.push("Semente precisa ser um inteiro ≥ 0 (ou vazia).");
  }
  if (problemas.length) return { ok: false, problemas };

  // A tela aceita soma a 0,01 p.p. de 100; a API exige 1e-6. Dividir pela soma
  // fecha o arredondamento sem mudar a carteira de forma perceptível.
  const pesos: Record<string, number> = {};
  for (const a of ordem) {
    const v = lerNumero(p.pesosPct[a] ?? "");
    if (v > 0) pesos[a] = v / r.soma;
  }
  return {
    ok: true,
    pedido: {
      pesos,
      amplitude: amplitudePp / 100,
      peso_minimo: pesoMinimoPct / 100,
      n,
      semente,
    },
  };
}
