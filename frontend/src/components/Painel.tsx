import type { ReactNode } from "react";

/** Painel em tela de terminal: cabeçalho com código curto (ex.: PERF, NUVM), título e controles à direita. */
export function Painel(props: { cod: string; titulo: string; ctl?: ReactNode; className?: string; children: ReactNode }) {
  return (
    <section className={`fx-painel ${props.className ?? ""}`} aria-label={props.titulo}>
      <header className="fx-cabeca">
        <span className="fx-cod">{props.cod}</span>
        <h2>{props.titulo}</h2>
        {props.ctl && <div className="fx-ctl">{props.ctl}</div>}
      </header>
      <div className="fx-corpo">{props.children}</div>
    </section>
  );
}

/** Um elo da cadeia à direita da barra da tela (ex.: "Age como · P3"). */
export interface Elo {
  rotulo: string;
  valor: string;
  detalhe?: string;
  estado?: "ok" | "atencao" | "ruim";
}

/**
 * Barra no topo de uma tela cheia: ícone e título à esquerda, conteúdo livre no meio e a cadeia de elos à
 * direita (o mesmo desenho da barra do cliente na ficha).
 */
export function BarraTela(props: { icone: string; titulo: string; subtitulo?: string; meio?: ReactNode; elos?: Elo[] }) {
  return (
    <div className="fx-barra">
      <div className="fx-tela">
        <span className="fx-ini" aria-hidden="true">{props.icone}</span>
        <div>
          <h1>{props.titulo}</h1>
          {props.subtitulo && <p>{props.subtitulo}</p>}
        </div>
      </div>
      {props.meio && <div className="fx-meio">{props.meio}</div>}
      {props.elos && props.elos.length > 0 && (
        <dl className="fx-cadeia">
          {props.elos.map((e) => (
            <div key={e.rotulo} className={`fx-elo${e.estado ? ` fx-elo-${e.estado}` : ""}`}>
              <dt>{e.rotulo}</dt>
              <dd>
                <span className="fx-p">{e.valor}</span>
                {e.detalhe && <span className="fx-s">{e.detalhe}</span>}
              </dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  );
}
