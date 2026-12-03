import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { Link } from "react-router-dom";
import { comoApiError, ehAbort, type ApiError } from "../api";
import { Casca } from "../components/Casca";
import { Estado } from "../components/Estado";
import { BarraTela, Painel, type Elo } from "../components/Painel";
import { data } from "../format";
import { listarClientes } from "./apiClientes";
import "./clientes.css";
import "./ficha.css";
import { classeSeveridade, comSinal, moeda, pp } from "./formato";
import "./lista.css";
import { useSessao } from "./sessao";
import type { ClienteResumo, JanelaRecente, ListaClientes, RecenteCliente } from "./tipos";

/**
 * DEMO clientes: tela 1.1 Carteira de clientes (versão "A · Lista" do artifact de 03/12/2026). A tela serve
 * para escolher o cliente: uma linha por cliente com o retorno recente da carteira de hoje em cinco janelas
 * (a diferença para o CDI embaixo), a linha do CDI fixa como régua, o gráfico de 12 meses contra o CDI e os
 * alertas. Clicar na linha põe o cliente em sessão; "Abrir ficha" leva à 1.2.
 */

/** "todos", "atencao" (algum alerta "alta") ou "banker:<nome completo>". */
type Filtro = string;
const TODOS: Filtro = "todos";
const ATENCAO: Filtro = "atencao";
const PREFIXO_BANKER = "banker:";
const TRACO = "—";
const JANELAS: JanelaRecente["id"][] = ["mes", "m3", "ano", "m12", "m24"];

/** null = ordem da API; "nome" de A a Z; janelas e alertas do maior para o menor. */
type Ordem = null | "nome" | "alertas" | JanelaRecente["id"];

/** Minúsculas e sem acento: "São Paulo" → "sao paulo". */
function normalizar(texto: string): string {
  return texto.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

function precisaAtencao(c: ClienteResumo): boolean {
  return c.alertas.some((a) => a.severidade === "alta");
}

function passaNoFiltro(c: ClienteResumo, filtro: Filtro): boolean {
  if (filtro === ATENCAO) return precisaAtencao(c);
  if (filtro.startsWith(PREFIXO_BANKER)) return c.banker === filtro.slice(PREFIXO_BANKER.length);
  return true;
}

/** `termo` já normalizado; procura no nome, na cidade e na profissão. */
function casaBusca(c: ClienteResumo, termo: string): boolean {
  if (!termo) return true;
  return [c.nome, c.cidade, c.profissao].some((t) => normalizar(t ?? "").includes(termo));
}

/** Bankers na ordem em que aparecem na lista, com quantos clientes cada um atende. */
function contarBankers(clientes: ClienteResumo[]): [string, number][] {
  const contagem = new Map<string, number>();
  for (const c of clientes) {
    if (c.banker) contagem.set(c.banker, (contagem.get(c.banker) ?? 0) + 1);
  }
  return [...contagem];
}

const primeiroNome = (nome: string) => nome.trim().split(/\s+/)[0];

function iniciais(nome: string): string {
  const p = nome.trim().split(/\s+/);
  return `${p[0][0]}${p.length > 1 ? p[p.length - 1][0] : ""}`.toUpperCase();
}

/** Distância em perfis entre o declarado e o da carteira ("P1" → "P4" = 3). */
const distancia = (c: ClienteResumo) => Number(c.perfil_carteira.slice(1)) - Number(c.perfil_declarado.slice(1));

const janela = (r: RecenteCliente, id: JanelaRecente["id"]) => r.janelas.find((j) => j.id === id);

/** +12,3% / −4,5% com sinal; traço sem número. */
const pctSinal = (x: number | null | undefined) => (x == null ? TRACO : `${comSinal(x * 100, 1)}%`);
const classeSinal = (x: number | null | undefined) => (x == null || x === 0 ? "" : x > 0 ? "cl-pos" : "cl-neg");

/** Retorno da carteira na janela, com a diferença para o CDI embaixo. */
function CelulaRetorno({ j }: { j: JanelaRecente | undefined }) {
  if (!j || j.carteira == null) return <td>{TRACO}</td>;
  const dif = j.cdi == null ? null : j.carteira - j.cdi;
  return (
    <td>
      <span className="cl-ret">
        <span className={`cl-ret-c ${classeSinal(j.carteira)}`}>{pctSinal(j.carteira)}</span>
        <span className={`cl-ret-d ${classeSinal(dif)}`} title="Diferença para o CDI no mesmo período">
          {pp(dif, 1)}
        </span>
      </span>
    </td>
  );
}

/** Base 100 dos últimos 12 meses: carteira (área e linha) e CDI tracejado, na mesma escala. */
function Spark({ r, nome }: { r: RecenteCliente; nome: string }) {
  const L = 120;
  const A = 34;
  const { carteira, cdi } = r.doze_meses;
  if (carteira.length < 2) return <span className="fx-mudo">{TRACO}</span>;
  const todos = [...carteira, ...cdi];
  const lo = Math.min(...todos);
  const hi = Math.max(...todos);
  const x = (i: number) => 2 + (i / (carteira.length - 1)) * (L - 8);
  const y = (v: number) => A - 3 - ((v - lo) / (hi - lo || 1)) * (A - 6);
  const linha = (s: number[]) => s.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join("");
  const n = carteira.length - 1;
  const area = `${linha(carteira)}L${x(n).toFixed(1)} ${A}L${x(0).toFixed(1)} ${A}Z`;
  return (
    <svg
      className="cl-spark"
      viewBox={`0 0 ${L} ${A}`}
      width={L}
      height={A}
      role="img"
      aria-label={`${nome}, 12 meses: carteira ${pctSinal(carteira[n] / 100 - 1)}, CDI ${pctSinal(cdi[n] / 100 - 1)}`}
    >
      <path className="cl-spark-area" d={area} />
      <path className="cl-spark-cdi" d={linha(cdi)} />
      <path className="cl-spark-cart" d={linha(carteira)} />
      <circle className="cl-spark-fim" cx={x(n)} cy={y(carteira[n])} r={3} />
    </svg>
  );
}

export function ClientesPage() {
  const [lista, setLista] = useState<ListaClientes | null>(null);
  const [erro, setErro] = useState<ApiError | null>(null);
  const [busca, setBusca] = useState("");
  const [filtro, setFiltro] = useState<Filtro>(TODOS);
  const [ordem, setOrdem] = useState<Ordem>(null);
  const campoBusca = useRef<HTMLInputElement>(null);
  const { cliente: emSessao, abrir } = useSessao();

  useEffect(() => {
    const ac = new AbortController();
    listarClientes(ac.signal)
      .then(setLista)
      .catch((e) => {
        if (!ehAbort(e)) setErro(comoApiError(e));
      });
    return () => ac.abort();
  }, []);

  const clientes = useMemo(() => lista?.clientes ?? [], [lista]);
  const total = clientes.length;
  const termo = normalizar(busca.trim());
  const visiveis = useMemo(() => {
    const v = clientes.filter((c) => passaNoFiltro(c, filtro) && casaBusca(c, termo));
    if (ordem === "nome") v.sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"));
    else if (ordem === "alertas") v.sort((a, b) => b.alertas.length - a.alertas.length);
    else if (ordem) {
      const valor = (c: ClienteResumo) => janela(c.recente, ordem)?.carteira ?? -Infinity;
      v.sort((a, b) => valor(b) - valor(a));
    }
    return v;
  }, [clientes, filtro, termo, ordem]);

  const filtros: { chave: Filtro; rotulo: string; n: number }[] = [
    { chave: TODOS, rotulo: "Todos", n: total },
    { chave: ATENCAO, rotulo: "Alerta alto", n: clientes.filter(precisaAtencao).length },
    ...contarBankers(clientes).map(([nome, n]) => ({ chave: `${PREFIXO_BANKER}${nome}`, rotulo: primeiroNome(nome), n })),
  ];

  // o CDI é o mesmo para todos: a linha de referência usa o do primeiro cliente
  const ref = clientes[0]?.recente ?? null;
  const elos: Elo[] = ref ? [{ rotulo: "Retornos até", valor: data(ref.fim), detalhe: "último pregão" }] : [];

  const selecionar = (c: ClienteResumo) => abrir({ id: c.id, nome: c.nome, perfil: c.perfil_declarado });
  const teclaNaLinha = (e: KeyboardEvent<HTMLTableRowElement>, c: ClienteResumo) => {
    if (e.target !== e.currentTarget) return;
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      selecionar(c);
    }
  };

  function limparFiltros() {
    setBusca("");
    setFiltro(TODOS);
    campoBusca.current?.focus();
  }

  /** Cabeçalho que ordena: clicar de novo volta à ordem da carteira. */
  const ordenavel = (id: Exclude<Ordem, null>, rotulo: string, classe?: string) => {
    const ativa = ordem === id;
    const sobe = id === "nome";
    return (
      <th key={id} scope="col" className={classe} aria-sort={ativa ? (sobe ? "ascending" : "descending") : undefined}>
        <button type="button" className="cl-ordenar" onClick={() => setOrdem(ativa ? null : id)}>
          {rotulo}
          {ativa && <span aria-hidden="true">{sobe ? " ↑" : " ↓"}</span>}
        </button>
      </th>
    );
  };

  const meio =
    total > 0 ? (
      <div className="cl-busca">
        <label htmlFor="cl-busca" className="sr-only">
          Buscar cliente
        </label>
        <input
          id="cl-busca"
          ref={campoBusca}
          type="search"
          placeholder="Buscar nome, cidade ou profissão"
          autoComplete="off"
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
        />
        <div className="fx-ctl" role="group" aria-label="Filtros">
          {filtros.map((f) => {
            const ativo = filtro === f.chave;
            return (
              <button key={f.chave} type="button" aria-pressed={ativo} onClick={() => setFiltro(ativo ? TODOS : f.chave)}>
                {f.rotulo} · {f.n}
              </button>
            );
          })}
        </div>
      </div>
    ) : undefined;

  let corpo;
  if (erro) corpo = <Estado tipo="erro" erro={erro} titulo="Não foi possível carregar os clientes" />;
  else if (!lista) corpo = <Estado tipo="carregando" mensagem="Carregando clientes…" />;
  else if (total === 0) corpo = <Estado tipo="vazio" mensagem="Nenhum cliente na base da demonstração" />;
  else
    corpo = (
      <Painel cod="CLNT" titulo="Clientes · rentabilidade recente e alertas">
        <div className="cl-rolagem">
          <table className="fx-tabela cl-tabela">
            <thead>
              <tr>
                {ordenavel("nome", "Cliente")}
                <th scope="col" className="cl-esq">
                  Perfil
                </th>
                <th scope="col">Patrimônio</th>
                {(ref?.janelas ?? []).map((j) => ordenavel(j.id, j.nome))}
                <th scope="col">12 meses × CDI</th>
                {ordenavel("alertas", "Alertas", "cl-esq")}
                <th scope="col">
                  <span className="sr-only">Ação</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {ref && (
                <tr className="cl-ref">
                  <td>CDI · referência</td>
                  <td />
                  <td />
                  {JANELAS.map((id) => (
                    <td key={id}>{pctSinal(janela(ref, id)?.cdi)}</td>
                  ))}
                  <td />
                  <td />
                  <td />
                </tr>
              )}
              {visiveis.length === 0 ? (
                <tr>
                  <td colSpan={11} className="cl-vazio">
                    Nenhum cliente com esse filtro.{" "}
                    <button type="button" className="fx-link" onClick={limparFiltros}>
                      Limpar filtros
                    </button>
                  </td>
                </tr>
              ) : (
                visiveis.map((c) => {
                  const d = distancia(c);
                  const eu = emSessao?.id === c.id;
                  return (
                    <tr
                      key={c.id}
                      className={`cl-linha${eu ? " cl-sel" : ""}`}
                      tabIndex={0}
                      aria-selected={eu}
                      onClick={() => selecionar(c)}
                      onKeyDown={(e) => teclaNaLinha(e, c)}
                    >
                      <td>
                        <span className="cl-quem">
                          <span className="cl-ini" aria-hidden="true">
                            {iniciais(c.nome)}
                          </span>
                          <span>
                            <b>{c.nome}</b>
                            <small>
                              {c.idade} anos · {c.cidade} · {primeiroNome(c.banker)}
                            </small>
                          </span>
                        </span>
                      </td>
                      <td className="cl-esq cl-perfil">
                        {c.perfil_declarado}
                        {d !== 0 && (
                          <span className="cl-fora" title={`Carteira age como ${c.perfil_carteira}`}>
                            {` → ${c.perfil_carteira} ${d > 0 ? "▲" : "▼"}${Math.abs(d)}`}
                          </span>
                        )}
                      </td>
                      <td>{moeda(c.patrimonio_total)}</td>
                      {JANELAS.map((id) => (
                        <CelulaRetorno key={id} j={janela(c.recente, id)} />
                      ))}
                      <td>
                        <Spark r={c.recente} nome={c.nome} />
                      </td>
                      <td className="cl-esq">
                        {c.alertas.length === 0 ? (
                          <span className="fx-mudo">Sem alertas</span>
                        ) : (
                          <ul className="cl-alertas" aria-label="Alertas">
                            {c.alertas.map((a, i) => (
                              <li key={`${a.id}-${i}`} className={classeSeveridade(a.severidade)}>
                                {a.titulo}
                              </li>
                            ))}
                          </ul>
                        )}
                      </td>
                      <td>
                        <Link
                          to={`/clientes/${encodeURIComponent(c.id)}`}
                          className="fx-btn fx-btn-pri cl-abrir"
                          onClick={(e) => e.stopPropagation()}
                        >
                          Abrir ficha<span className="sr-only"> de {c.nome}</span>
                        </Link>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
        <p className="fx-nota">
          Dados fictícios. Retorno da carteira de hoje (pesos constantes, rebalanceada todo pregão); embaixo de cada
          número, a diferença para o CDI no mesmo período. "No ano" conta desde 31/12 do ano anterior. Clicar na linha
          põe o cliente em sessão; o cabeçalho ordena.
        </p>
      </Painel>
    );

  return (
    <Casca titulo="Carteira de clientes" cheia>
      <div className="fx-tela-cheia">
        <BarraTela
          icone="1.1"
          titulo="Carteira de clientes"
          subtitulo={lista ? `${total} ${total === 1 ? "cliente" : "clientes"} · dados fictícios` : "Dados fictícios"}
          meio={meio}
          elos={elos}
        />
        {total > 0 && (
          <p className="sr-only" role="status">
            {visiveis.length === 0 ? "Nenhum cliente com esse filtro." : `${visiveis.length} de ${total} clientes`}
          </p>
        )}
        {corpo}
      </div>
    </Casca>
  );
}
