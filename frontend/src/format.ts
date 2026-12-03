const cacheFmt = new Map<string, Intl.NumberFormat>();

function fmt(min: number, max: number): Intl.NumberFormat {
  const chave = `${min}|${max}`;
  let f = cacheFmt.get(chave);
  if (!f) {
    f = new Intl.NumberFormat("pt-BR", {
      minimumFractionDigits: min,
      maximumFractionDigits: max,
      useGrouping: true,
    });
    cacheFmt.set(chave, f);
  }
  return f;
}

const TRACO = "—";

function valido(x: number | null | undefined): x is number {
  return typeof x === "number" && Number.isFinite(x);
}

/** 0.1234 -> "12,34%" */
export function pct(x: number | null | undefined, casas = 2): string {
  if (!valido(x)) return TRACO;
  return `${fmt(casas, casas).format(x * 100)}%`;
}

/** 0.04 -> "4%", 0.015 -> "1,5%": sem casas quando o percentual é inteiro. */
export function pctCurto(x: number | null | undefined): string {
  if (!valido(x)) return TRACO;
  const p = x * 100;
  return pct(x, Math.abs(p - Math.round(p)) < 1e-9 ? 0 : 1);
}

/** 0.6061 -> "0,606" */
export function num(x: number | null | undefined, casas = 3): string {
  if (!valido(x)) return TRACO;
  return fmt(casas, casas).format(x);
}

/** 10000 -> "10.000" */
export function milhar(n: number | null | undefined): string {
  if (!valido(n)) return TRACO;
  return fmt(0, 0).format(Math.round(n));
}

const SOBRESCRITO: Record<string, string> = {
  "0": "⁰",
  "1": "¹",
  "2": "²",
  "3": "³",
  "4": "⁴",
  "5": "⁵",
  "6": "⁶",
  "7": "⁷",
  "8": "⁸",
  "9": "⁹",
  "-": "⁻",
};

/** 20054.9 -> "2,0×10⁴" */
export function cientifico(x: number | null | undefined, casas = 1): string {
  if (!valido(x)) return TRACO;
  if (x === 0) return "0";
  let exp = Math.floor(Math.log10(Math.abs(x)));
  let mant = x / 10 ** exp;
  // o arredondamento pode levar 9,96 a "10,0"
  if (Math.abs(Number(mant.toFixed(casas))) >= 10) {
    exp += 1;
    mant = x / 10 ** exp;
  }
  const sup = String(exp)
    .split("")
    .map((c) => SOBRESCRITO[c] ?? c)
    .join("");
  return `${fmt(casas, casas).format(mant)}×10${sup}`;
}

/** "2026-10-30" -> "30/10/2026" */
export function data(iso: string | null | undefined): string {
  if (!iso) return TRACO;
  const [a, m, d] = iso.slice(0, 10).split("-");
  if (!a || !m || !d) return iso;
  return `${d}/${m}/${a}`;
}

/** Lista "A, B e C". */
export function listaPt(itens: string[]): string {
  if (itens.length <= 1) return itens.join("");
  return `${itens.slice(0, -1).join(", ")} e ${itens[itens.length - 1]}`;
}
