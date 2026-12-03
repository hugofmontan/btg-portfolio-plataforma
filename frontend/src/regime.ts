import type { AlvoPerfil } from "./types";

/**
 * Regime de volatilidade de um perfil do BTG: as volatilidades mais perto da esperada por ele
 * do que da de qualquer outro perfil. É a mesma regra de `perfil_mais_proximo` no backend
 * (`montecarlo/perfis.py`), que dá o "perfil próximo" da informada: os limites ficam no ponto
 * médio entre as volatilidades esperadas vizinhas (P1 < 1,75% · P2 1,75–3,25% · P3 3,25–4,75% ·
 * P4 4,75–6,25% · P5 ≥ 6,25% com os perfis de nov/2026).
 */
export interface Regime {
  perfil: string;
  /** volatilidade anual (decimal), inclusive */
  inf: number;
  /** volatilidade anual (decimal), exclusive; Infinity no último perfil */
  sup: number;
}

/** Perfis em ordem crescente de volatilidade esperada. */
function ordenados(alvos: AlvoPerfil[]): AlvoPerfil[] {
  return [...alvos].sort((a, b) => a.volatilidade - b.volatilidade);
}

export function regimeDoPerfil(alvos: AlvoPerfil[], id: string): Regime | null {
  const lista = ordenados(alvos);
  const k = lista.findIndex((a) => a.id === id);
  if (k < 0) return null;
  const inf = k === 0 ? 0 : (lista[k - 1].volatilidade + lista[k].volatilidade) / 2;
  const sup = k === lista.length - 1 ? Infinity : (lista[k].volatilidade + lista[k + 1].volatilidade) / 2;
  return { perfil: id, inf, sup };
}

export function noRegime(vol: number, r: Regime): boolean {
  return vol >= r.inf && vol < r.sup;
}

/** Perfil cuja volatilidade esperada é a mais próxima (empate fica com o de menor vol). */
export function perfilDaVolatilidade(alvos: AlvoPerfil[], vol: number): string | null {
  let melhor: AlvoPerfil | null = null;
  for (const a of ordenados(alvos)) {
    if (!melhor || Math.abs(a.volatilidade - vol) < Math.abs(melhor.volatilidade - vol)) melhor = a;
  }
  return melhor?.id ?? null;
}
