import { useMemo, useState } from "react";
import { data, num, pct } from "../format";
import type { MetricaSerie } from "../types";
import { SeloPapel } from "./PainelControle";

type Coluna =
  | "serie"
  | "inicio_efetivo"
  | "retorno_acumulado"
  | "retorno_anualizado"
  | "volatilidade"
  | "sharpe"
  | "drawdown_maximo"
  | "ultimo_valor_novo";

const COLUNAS: { id: Coluna; rotulo: string }[] = [
  { id: "serie", rotulo: "Série" },
  { id: "inicio_efetivo", rotulo: "Início efetivo" },
  { id: "retorno_acumulado", rotulo: "Retorno acumulado" },
  { id: "retorno_anualizado", rotulo: "Retorno anualizado" },
  { id: "volatilidade", rotulo: "Volatilidade" },
  { id: "sharpe", rotulo: "Sharpe" },
  { id: "drawdown_maximo", rotulo: "Drawdown máximo" },
  { id: "ultimo_valor_novo", rotulo: "Último valor novo" },
];

interface Props {
  metricas: MetricaSerie[];
  /** tela Mercado: tabela densa, sem as colunas de datas, e linhas que destacam a série nos gráficos */
  compacta?: boolean;
  destaque?: string | null;
  aoDestacar?: (serie: string | null) => void;
}

const COLUNAS_COMPACTAS: { id: Coluna; rotulo: string }[] = [
  { id: "serie", rotulo: "Série" },
  { id: "retorno_anualizado", rotulo: "Ret. a.a." },
  { id: "volatilidade", rotulo: "Vol." },
  { id: "sharpe", rotulo: "Sharpe" },
  { id: "drawdown_maximo", rotulo: "Queda máx." },
  { id: "retorno_acumulado", rotulo: "Acumulado" },
];

function classeNum(x: number | null): string | undefined {
  return x !== null && x < 0 ? "negativo" : undefined;
}

export function TabelaMetricas({ metricas, compacta = false, destaque = null, aoDestacar }: Props) {
  const colunas = compacta ? COLUNAS_COMPACTAS : COLUNAS;
  const [ordem, setOrdem] = useState<{ col: Coluna; dir: "asc" | "desc" } | null>(null);

  const linhas = useMemo(() => {
    if (!ordem) return metricas;
    const fator = ordem.dir === "asc" ? 1 : -1;
    return [...metricas].sort((a, b) => {
      const va = a[ordem.col];
      const vb = b[ordem.col];
      if (va === null) return 1;
      if (vb === null) return -1;
      if (typeof va === "number" && typeof vb === "number") return (va - vb) * fator;
      return String(va).localeCompare(String(vb), "pt-BR") * fator;
    });
  }, [metricas, ordem]);

  const clicar = (col: Coluna) =>
    setOrdem((o) =>
      o?.col === col ? { col, dir: o.dir === "asc" ? "desc" : "asc" } : { col, dir: "asc" },
    );

  return (
    <div className={compacta ? undefined : "tabela-envelope"}>
      <table className={compacta ? "fx-tabela fx-tabela-ordenavel" : "tabela"}>
        <thead>
          <tr>
            {colunas.map((c) => {
              const ativa = ordem?.col === c.id;
              return (
                <th
                  key={c.id}
                  scope="col"
                  aria-sort={ativa ? (ordem.dir === "asc" ? "ascending" : "descending") : "none"}
                >
                  <button type="button" onClick={() => clicar(c.id)}>
                    {c.rotulo}{" "}
                    <span className="seta" aria-hidden="true">
                      {ativa ? (ordem.dir === "asc" ? "▲" : "▼") : ""}
                    </span>
                  </button>
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {linhas.map((m) =>
            compacta ? (
              <tr
                key={m.serie}
                className={`fx-clicavel${destaque === m.serie ? " fx-eu" : ""}`}
                onClick={() => aoDestacar?.(destaque === m.serie ? null : m.serie)}
                aria-selected={destaque === m.serie}
              >
                <td>
                  {m.serie}
                  {m.historico_parcial && <span className="fx-mudo"> (parcial)</span>}
                </td>
                <td className={classeNum(m.retorno_anualizado) && "fx-neg"}>{pct(m.retorno_anualizado, 1)}</td>
                <td>{pct(m.volatilidade, 1)}</td>
                <td className={classeNum(m.sharpe) && "fx-neg"}>{m.papel === "classe_e_rf" ? "—" : num(m.sharpe, 2)}</td>
                <td className={classeNum(m.drawdown_maximo) && "fx-neg"}>{m.papel === "classe_e_rf" ? "—" : pct(m.drawdown_maximo, 1)}</td>
                <td>{pct(m.retorno_acumulado, 0)}</td>
              </tr>
            ) : (
              <tr key={m.serie} className={m.papel === "fia" ? "destaque" : undefined}>
                <td>
                  <span className="serie-nome">{m.serie}</span>
                  <SeloPapel papel={m.papel} />
                </td>
                <td>
                  {data(m.inicio_efetivo)}
                  {m.historico_parcial && <span className="parcial">(parcial)</span>}
                </td>
                <td className={classeNum(m.retorno_acumulado)}>{pct(m.retorno_acumulado)}</td>
                <td className={classeNum(m.retorno_anualizado)}>{pct(m.retorno_anualizado)}</td>
                <td>{pct(m.volatilidade)}</td>
                <td className={classeNum(m.sharpe)}>{num(m.sharpe)}</td>
                <td className={classeNum(m.drawdown_maximo)}>{pct(m.drawdown_maximo)}</td>
                <td>{data(m.ultimo_valor_novo)}</td>
              </tr>
            ),
          )}
        </tbody>
      </table>
    </div>
  );
}
