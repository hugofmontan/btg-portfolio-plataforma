/**
 * Classes de ativo do BTG Portfolio Solutions: ordem da tabela da carteira, nomes e
 * o mapa série → classe usado enquanto GET /perfis não respondeu (ou falhou).
 */

import type { ClasseBTGId, PerfisResposta } from "./types";

/** Ordem dos grupos na tabela da carteira e na linha de subtotais. */
export const ORDEM_CLASSES: ClasseBTGId[] = [
  "pos_fixado",
  "inflacao",
  "renda_variavel",
  "moedas",
  "pre_fixado",
  "retorno_absoluto",
];

export const NOME_CLASSE: Record<ClasseBTGId, string> = {
  pos_fixado: "Renda fixa pós-fixado",
  inflacao: "Renda fixa inflação",
  pre_fixado: "Renda fixa pré-fixado",
  moedas: "Moedas",
  retorno_absoluto: "Retorno absoluto",
  renda_variavel: "Renda variável",
};

/** Nome curto, para a linha "por classe" da carteira selecionada. */
export const NOME_CURTO_CLASSE: Record<ClasseBTGId, string> = {
  pos_fixado: "Pós-fixado",
  inflacao: "Inflação",
  pre_fixado: "Pré-fixado",
  moedas: "Moedas",
  retorno_absoluto: "Retorno absoluto",
  renda_variavel: "Renda variável",
};

/**
 * Classe de cada série da base (tabela de classes do BTG, 26/11/2026; 12 séries).
 * IDA DI = crédito privado CDI+ (pós-fixado); IDA IPCA = crédito privado IPCA+ (inflação).
 */
export const CLASSE_PADRAO: Record<string, ClasseBTGId> = {
  CDI: "pos_fixado",
  "IDA DI": "pos_fixado",
  "IRF-M": "pre_fixado",
  "IMA-B5": "inflacao",
  "IMA-B": "inflacao",
  "IMA-B5+": "inflacao",
  "IDA IPCA": "inflacao",
  IHFA: "retorno_absoluto",
  IBOV: "renda_variavel",
  "BTG ALPHA": "renda_variavel",
  "S&P BRL": "renda_variavel",
  BRL: "moedas",
};

export type MapaClasses = Record<string, ClasseBTGId>;

/** série → classe: o que veio de GET /perfis por cima do mapa padrão. */
export function mapaClasses(perfis: PerfisResposta | null): MapaClasses {
  const m: MapaClasses = { ...CLASSE_PADRAO };
  for (const s of perfis?.series ?? []) m[s.serie] = s.classe;
  return m;
}

/** Nome da classe como veio da API, ou o padrão. */
export function nomeClasse(id: ClasseBTGId, perfis: PerfisResposta | null): string {
  return perfis?.classes.find((c) => c.id === id)?.nome ?? NOME_CLASSE[id];
}

/** Soma dos pesos (decimais) por classe, na ordem de ORDEM_CLASSES; só classes com peso > 0,05%. */
export function somaPorClasse(
  pesos: Record<string, number>,
  classes: MapaClasses,
): { id: ClasseBTGId; soma: number }[] {
  const acc = new Map<ClasseBTGId, number>();
  for (const [a, w] of Object.entries(pesos)) {
    const c = classes[a];
    if (!c) continue;
    acc.set(c, (acc.get(c) ?? 0) + w);
  }
  return ORDEM_CLASSES.filter((id) => (acc.get(id) ?? 0) > 0.0005).map((id) => ({
    id,
    soma: acc.get(id) ?? 0,
  }));
}
