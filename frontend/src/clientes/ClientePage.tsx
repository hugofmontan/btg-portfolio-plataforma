import { useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { comoApiError, ehAbort, type ApiError } from "../api";
import { Casca } from "../components/Casca";
import { Estado } from "../components/Estado";
import { pct } from "../format";
import { obterCliente } from "./apiClientes";
import "./clientes.css";
import { FichaAgente } from "./FichaAgente";
import "./ficha.css";
import { FichaVisao } from "./FichaVisao";
import { useSessao } from "./sessao";
import type { ClienteDetalhe } from "./tipos";

/** Cliente carregado (ou o erro) para um id da rota. */
interface Carga {
  id: string;
  cliente: ClienteDetalhe | null;
  erro: ApiError | null;
}

const nivel = (p: string) => Number(p.slice(1));

/**
 * Barra do cliente: quem é, as duas sub-abas e a cadeia de perfis (declarado, suitability, perfil em que a
 * carteira age pela volatilidade). As ações principais ficam à direita das sub-abas.
 */
function BarraCliente({ cliente, aba }: { cliente: ClienteDetalhe; aba: "geral" | "agente" }) {
  const f = cliente.ficha;
  const id = encodeURIComponent(f.id);
  const age = cliente.contexto.perfil_proximo.id;
  const d = nivel(age) - nivel(f.perfil_declarado);
  const regra = f.suitability?.perfil ?? null;
  const suitDif = regra !== null && regra !== f.perfil_declarado;
  const iniciais = f.nome.split(" ").slice(0, 2).map((p) => p[0]).join("");
  return (
    <div className="fx-barra">
      <div className="fx-quem">
        <span className="fx-ini" aria-hidden="true">{iniciais}</span>
        <div>
          <h1>{f.nome}</h1>
          <p title={`${f.idade} anos · ${f.profissao} · ${f.cidade}`}>
            {f.idade} anos · {f.profissao} · {f.cidade} · dados fictícios
          </p>
        </div>
      </div>
      <nav className="fx-abas" aria-label="Telas do cliente">
        <Link to={`/clientes/${id}`} aria-current={aba === "geral" ? "page" : undefined}>Visão geral</Link>
        <Link to={`/clientes/${id}/agente`} aria-current={aba === "agente" ? "page" : undefined}>
          Agente<span className="fx-cont">{cliente.indice.length} notas</span>
        </Link>
      </nav>
      <div className="fx-acoes">
        <Link className="fx-btn fx-btn-pri" to={`/carteira/monte-carlo?cliente=${id}`}>Simular no Monte Carlo</Link>
      </div>
      <dl className="fx-cadeia" aria-label="Perfis">
        <div className="fx-elo">
          <dt>Declarado</dt>
          <dd><span className="fx-p">{f.perfil_declarado}</span><span className="fx-s fx-mudo">vol {pct(cliente.contexto.perfil_btg.vol_esperada, 1)}</span></dd>
        </div>
        <div className={`fx-elo ${suitDif ? "fx-elo-atencao" : "fx-elo-ok"}`}>
          <dt>Suitability</dt>
          <dd><span className="fx-p">{regra ?? "—"}</span><span className="fx-s">{regra === null ? "a confirmar" : suitDif ? "≠ declarado" : "= declarado"}</span></dd>
        </div>
        <div className={`fx-elo ${d === 0 ? "fx-elo-ok" : "fx-elo-ruim"}`}>
          <dt>Carteira age como</dt>
          <dd>
            <span className="fx-p">{age}</span>
            <span className="fx-s">{d === 0 ? "no perfil" : `${d > 0 ? "▲" : "▼"} ${Math.abs(d)} ${Math.abs(d) === 1 ? "perfil" : "perfis"}`}</span>
          </dd>
        </div>
      </dl>
    </div>
  );
}

/** DEMO clientes: ficha do cliente em tela cheia, com as sub-abas Visão geral e Agente (03/12/2026). */
export function ClientePage() {
  const { id = "" } = useParams();
  const { pathname } = useLocation();
  const aba = pathname.endsWith("/agente") ? "agente" : "geral";
  const [carga, setCarga] = useState<Carga | null>(null);
  // sobe quando o assistente, o formulário de notas ou a suitability gravam algo: recarrega o cliente
  const { abrir, versao, avisarMudanca } = useSessao();

  useEffect(() => {
    const ac = new AbortController();
    obterCliente(id, ac.signal)
      .then((cliente) => {
        setCarga({ id, cliente, erro: null });
        abrir({ id: cliente.ficha.id, nome: cliente.ficha.nome, perfil: cliente.ficha.perfil_declarado });
      })
      .catch((e) => {
        if (ehAbort(e)) return;
        // se a recarga falhar, fica o cliente que já está na tela
        setCarga((ant) => (ant?.id === id && ant.cliente ? ant : { id, cliente: null, erro: comoApiError(e) }));
      });
    return () => ac.abort();
  }, [id, versao, abrir]);

  const atual = carga?.id === id ? carga : null;
  let corpo;
  if (atual?.cliente) {
    const c = atual.cliente;
    corpo = (
      <div className="fx-ficha">
        <BarraCliente cliente={c} aba={aba} />
        {aba === "geral" ? (
          <FichaVisao cliente={c} />
        ) : (
          <FichaAgente cliente={c} aoMudar={avisarMudanca} />
        )}
      </div>
    );
  } else if (atual?.erro) {
    corpo = <Estado tipo="erro" erro={atual.erro} titulo="Não foi possível carregar o cliente" />;
  } else {
    corpo = <Estado tipo="carregando" mensagem="Carregando cliente…" />;
  }

  return (
    <Casca titulo="Ficha do cliente" cheia>
      {corpo}
    </Casca>
  );
}
