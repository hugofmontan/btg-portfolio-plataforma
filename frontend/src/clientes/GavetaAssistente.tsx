import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { comoApiError, ehAbort, type ApiError } from "../api";
import { Estado } from "../components/Estado";
import { listarClientes, obterCliente } from "./apiClientes";
import { Assistente } from "./Assistente";
import "./clientes.css";
import { useSessao } from "./sessao";
import type { ClienteDetalhe } from "./tipos";

const ICONE_ASSISTENTE = `${import.meta.env.BASE_URL}icone-assistente.svg`;

interface Carga {
  id: string;
  cliente: ClienteDetalhe | null;
  erro: ApiError | null;
}

/**
 * Botão flutuante "Assistente de carteira" + gaveta lateral (protótipo de alta fidelidade, Figma).
 * Fica fora das rotas: a conversa sobrevive à troca de tela. O assistente conversa sobre o cliente em sessão.
 */
export function GavetaAssistente() {
  const { cliente: sessao, versao, avisarMudanca } = useSessao();
  // na aba Agente da ficha o assistente já está na tela: o botão flutuante e a gaveta somem
  const naAbaAgente = /^\/clientes\/[^/]+\/agente$/.test(useLocation().pathname);
  const [aberta, setAberta] = useState(false);
  const [carga, setCarga] = useState<Carga | null>(null);
  const [llmConfigurado, setLlmConfigurado] = useState(true);
  const fab = useRef<HTMLButtonElement>(null);
  const fechar = useRef<HTMLButtonElement>(null);
  const id = sessao?.id ?? null;

  // carrega o cliente da sessão só depois que a gaveta abriu uma vez; recarrega quando uma nota é salva
  const [jaAbriu, setJaAbriu] = useState(false);
  function abrir() {
    setAberta(true);
    setJaAbriu(true);
  }

  useEffect(() => {
    if (!jaAbriu || !id) return;
    const ac = new AbortController();
    obterCliente(id, ac.signal)
      .then((cliente) => setCarga({ id, cliente, erro: null }))
      .catch((e) => {
        if (ehAbort(e)) return;
        setCarga((ant) => (ant?.id === id && ant.cliente ? ant : { id, cliente: null, erro: comoApiError(e) }));
      });
    return () => ac.abort();
  }, [jaAbriu, id, versao]);

  useEffect(() => {
    if (!jaAbriu) return;
    const ac = new AbortController();
    listarClientes(ac.signal)
      .then((l) => setLlmConfigurado(l.llm.configurado))
      .catch(() => {
        // sem /clientes: o aviso de chave só aparece se o chat responder chave_ausente
      });
    return () => ac.abort();
  }, [jaAbriu]);

  // foco: entra no "Fechar" ao abrir e volta ao botão flutuante ao fechar
  const primeiraVez = useRef(true);
  useEffect(() => {
    if (primeiraVez.current) {
      primeiraVez.current = false;
      return;
    }
    if (aberta) fechar.current?.focus();
    else fab.current?.focus();
  }, [aberta]);

  useEffect(() => {
    if (!aberta) return;
    const aoTeclar = (e: KeyboardEvent) => {
      if (e.key === "Escape") setAberta(false);
    };
    window.addEventListener("keydown", aoTeclar);
    return () => window.removeEventListener("keydown", aoTeclar);
  }, [aberta]);

  const atual = carga?.id === id ? carga : null;
  let corpo;
  if (!sessao) {
    corpo = (
      <div className="gav-vazio">
        <p>O assistente conversa sobre um cliente. Abra um cliente na área Clientes para começar.</p>
        <Link to="/clientes" className="btn btn-secundario" onClick={() => setAberta(false)}>
          Escolher cliente
        </Link>
      </div>
    );
  } else if (atual?.cliente) {
    corpo = (
      <Assistente key={atual.id} cliente={atual.cliente} llmConfigurado={llmConfigurado} aoSalvarNota={avisarMudanca} />
    );
  } else if (atual?.erro) {
    corpo = (
      <div className="gav-vazio">
        <Estado tipo="erro" erro={atual.erro} titulo="Não foi possível carregar o cliente" />
      </div>
    );
  } else {
    corpo = <Estado tipo="carregando" mensagem="Carregando cliente…" />;
  }

  return (
    <>
      {!aberta && !naAbaAgente && (
        <button ref={fab} type="button" className="fab-assistente" onClick={abrir}>
          <img src={ICONE_ASSISTENTE} alt="" width={18} height={18} />
          Assistente de carteira
        </button>
      )}

      {/* montada desde a primeira abertura: fechar só esconde, a conversa continua */}
      {jaAbriu && !naAbaAgente && (
        <aside className="gaveta" aria-label="Assistente de carteira" hidden={!aberta}>
          <header className="gav-cabecalho">
            <div>
              <h2>Assistente de Carteira</h2>
              <p>Assistente especializado · IA explica, o otimizador calcula</p>
            </div>
            <button ref={fechar} type="button" className="gav-fechar" onClick={() => setAberta(false)}>
              Fechar
            </button>
          </header>

          {sessao && (
            <div className="gav-contexto">
              <span className="rotulo-maiusculo">Contexto ativo em análise</span>
              <p>
                {sessao.nome} · perfil declarado {sessao.perfil} · dados fictícios
              </p>
            </div>
          )}

          {corpo}
        </aside>
      )}
    </>
  );
}
