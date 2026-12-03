import { NOME_CURTO_CLASSE, somaPorClasse, type MapaClasses } from "../classes";
import { num, pct } from "../format";
import { noRegime, perfilDaVolatilidade, type Regime } from "../regime";
import type { AlvoPerfil, CarteiraEscolhida } from "../types";

interface Props {
  carteira: CarteiraEscolhida | null;
  /** pesos da carteira informada, para a linha de diferença */
  informada: Record<string, number> | null;
  /** série -> classe do BTG, para a linha de subtotais por classe */
  classes: MapaClasses;
  /** regime do perfil de referência da nuvem: dá o selo "factível" ou "fora" */
  regime: Regime | null;
  alvos: AlvoPerfil[];
}

/** +3,2 / −2,1 (p.p., com sinal; o menos é o sinal tipográfico). */
function deltaPp(d: number): string {
  const v = Math.abs(d * 100);
  return `${d < 0 ? "−" : "+"}${num(v, 1)}`;
}

/** Coluna 3: os pesos do ponto clicado no gráfico. */
export function CarteiraSelecionada({ carteira, informada, classes, regime, alvos }: Props) {
  if (!carteira) {
    return (
      <aside className="card" aria-label="Carteira selecionada">
        <h2 className="card-titulo">Carteira selecionada</h2>
        <p className="ajuda">Clique num ponto da fronteira ou da nuvem para ver os pesos.</p>
      </aside>
    );
  }

  const pesos = Object.entries(carteira.pesos)
    // pontos de Markowitz trazem muitos pesos ~0 (ex.: 1e-17): só os > 0,05%
    .filter(([, w]) => w > 0.0005)
    .sort((x, y) => y[1] - x[1]);
  const maior = pesos[0]?.[1] ?? 1;
  const porClasse = somaPorClasse(carteira.pesos, classes);

  let diferenca: [string, number][] = [];
  if (informada && carteira.chave !== "informada") {
    const ativos = new Set([...Object.keys(carteira.pesos), ...Object.keys(informada)]);
    diferenca = [...ativos]
      .map((a) => [a, (carteira.pesos[a] ?? 0) - (informada[a] ?? 0)] as [string, number])
      .filter(([, d]) => Math.abs(d) >= 0.0005)
      .sort((x, y) => Math.abs(y[1]) - Math.abs(x[1]))
      .slice(0, 4);
  }

  return (
    <aside className="card" aria-label="Carteira selecionada" aria-live="polite">
      <div className="sel-cabecalho">
        <h2 className="card-titulo">Carteira selecionada</h2>
        {regime &&
          (noRegime(carteira.volatilidade, regime) ? (
            <span className="selo-tag selo-tag-sucesso">Factível no {regime.perfil}</span>
          ) : (
            <span className="selo-tag selo-tag-alerta">Fora do {regime.perfil}</span>
          ))}
      </div>
      <p className="sel-rotulo">{carteira.rotulo}</p>

      <dl className="sel-numeros">
        <div>
          <dt>Retorno</dt>
          <dd>{pct(carteira.retorno)}</dd>
        </div>
        <div>
          <dt>Volatilidade</dt>
          <dd>{pct(carteira.volatilidade)}</dd>
        </div>
        <div>
          <dt>Sharpe</dt>
          <dd>{num(carteira.sharpe, 2)}</dd>
        </div>
      </dl>

      {regime && !noRegime(carteira.volatilidade, regime) && (
        <p className="sel-fora">
          Age como {perfilDaVolatilidade(alvos, carteira.volatilidade) ?? "outro perfil"} pela volatilidade: não
          cabe num cliente {regime.perfil}.
        </p>
      )}

      <ul className="sel-pesos" aria-label="Pesos">
        {pesos.map(([a, w]) => (
          <li key={a}>
            <span className="sel-nome" title={a}>
              {a}
            </span>
            <span className="sel-trilho" aria-hidden="true">
              <span className="sel-barra" style={{ width: `${(w / maior) * 100}%` }} />
            </span>
            <span className="sel-pct">{pct(w, 1)}</span>
          </li>
        ))}
      </ul>

      {porClasse.length > 0 && (
        <p className="sel-classes">
          <span>Por classe (BTG)</span>
          {porClasse.map(({ id, soma }) => `${NOME_CURTO_CLASSE[id]} ${pct(soma, 1)}`).join(" · ")}
        </p>
      )}

      {informada && carteira.chave !== "informada" && (
        <p className="sel-diferenca">
          <span>Diferença para a informada (p.p.)</span>
          {diferenca.length > 0
            ? diferenca.map(([a, d]) => `${a} ${deltaPp(d)}`).join(" · ")
            : "nenhuma"}
        </p>
      )}
    </aside>
  );
}
