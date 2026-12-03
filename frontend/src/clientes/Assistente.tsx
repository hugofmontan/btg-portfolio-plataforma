import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { comoApiError, ehAbort, type ApiError } from "../api";
import { Estado } from "../components/Estado";
import { num, pctCurto } from "../format";
import { conversar, salvarNota } from "./apiClientes";
import { comSinal, pct, pp } from "./formato";
import { sugestoesDe } from "./sugestoes";
import type { ClienteDetalhe, MensagemChat, NotaProposta, RespostaChat, Simulacao, UsoChat } from "./tipos";

const ICONE_ENVIAR = `${import.meta.env.BASE_URL}icone-enviar.svg`;
const AVISO_CHAVE = "Assistente indisponível: configure OPENAI_API_KEY em backend/.env";

interface Props {
  cliente: ClienteDetalhe;
  /** GET /clientes → llm.configurado; falso mostra o aviso, mas a caixa segue aberta (o ensaio pode responder) */
  llmConfigurado: boolean;
  /** chamado depois que a nota é gravada, para recarregar o cliente */
  aoSalvarNota: () => void;
}

type EstadoNota = { fase: "salvando" | "salva" | "descartada" } | { fase: "erro"; mensagem: string };

/** Retorno, volatilidade e Sharpe: atual → simulada, e o perfil pela carteira simulada. */
function TabelaSimulacao({ atual, simulacao }: { atual: ClienteDetalhe["contexto"]["carteira_base"]; simulacao: Simulacao }) {
  const nova = simulacao.carteira_base;
  const dif = simulacao.diferenca;
  const pesos = Object.entries(simulacao.pesos)
    .filter(([, w]) => w > 0.0005)
    .sort((a, b) => b[1] - a[1])
    .map(([serie, w]) => `${serie} ${pctCurto(w)}`)
    .join(" · ");

  return (
    <div className="cli-simulacao">
      <table>
        <caption title={pesos}>Carteira simulada</caption>
        <thead>
          <tr>
            <th scope="col">Métrica</th>
            <th scope="col">Atual</th>
            <th scope="col">Simulada</th>
            <th scope="col">Diferença</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Retorno</th>
            <td>{pct(atual.retorno, 2)}</td>
            <td>{pct(nova.retorno, 2)}</td>
            <td>{pp(dif.retorno)}</td>
          </tr>
          <tr>
            <th scope="row">Volatilidade</th>
            <td>{pct(atual.volatilidade, 2)}</td>
            <td>{pct(nova.volatilidade, 2)}</td>
            <td>{pp(dif.volatilidade)}</td>
          </tr>
          <tr>
            <th scope="row">Sharpe</th>
            <td>{num(atual.sharpe, 2)}</td>
            <td>{num(nova.sharpe, 2)}</td>
            <td>{comSinal(dif.sharpe, 2)}</td>
          </tr>
        </tbody>
      </table>
      <p>
        Perfil pela carteira simulada: <strong>{simulacao.perfil_proximo.id}</strong>
      </p>
    </div>
  );
}

/** "números conferidos" ou "N números sem fonte" (lista no title), e "ensaio" quando veio gravada. */
function SelosResposta({ resposta }: { resposta: RespostaChat }) {
  const n = resposta.numeros_sem_fonte.length;
  return (
    <span className="cli-selos">
      {n === 0 ? (
        <span className="selo selo-rf">números conferidos</span>
      ) : (
        <span className="selo cli-selo-aviso" title={resposta.numeros_sem_fonte.join(", ")}>
          {n} {n === 1 ? "número sem fonte" : "números sem fonte"}
        </span>
      )}
      {resposta.origem === "ensaio" && (
        <span className="selo selo-breve" title="Resposta gravada no ensaio, reproduzida sem chamar a OpenAI">
          ensaio
        </span>
      )}
    </span>
  );
}

/** 2134 → "2,1k"; 980 → "980" */
function tokensCurto(n: number): string {
  return n >= 1000 ? `${num(n / 1000, 1)}k` : String(n);
}

/** Custo do último turno, sob a caixa de texto: "3 chamadas · 2,1k tokens, 68% em cache". */
function UsoLinha({ uso }: { uso: UsoChat }) {
  const total = uso.tokens_entrada + uso.tokens_saida;
  const cache = uso.tokens_entrada > 0 ? Math.round((100 * uso.tokens_cache) / uso.tokens_entrada) : 0;
  return (
    <span className="cli-uso" title={`Modelo ${uso.modelo}; tokens de entrada ${uso.tokens_entrada}, saída ${uso.tokens_saida}`}>
      {uso.chamadas} {uso.chamadas === 1 ? "chamada" : "chamadas"} · {tokensCurto(total)} tokens, {cache}% em cache
    </span>
  );
}

interface PropsNota {
  nota: NotaProposta;
  estado: EstadoNota | undefined;
  aoSalvar: () => void;
  aoDescartar: () => void;
}

/** Nota proposta pelo assistente: só vai para a base do cliente quando o banker clica em Salvar. */
function CartaoNota({ nota, estado, aoSalvar, aoDescartar }: PropsNota) {
  if (estado?.fase === "descartada") return null;
  if (estado?.fase === "salva") {
    return (
      <div className="cli-nota" role="status">
        <h4>Nota salva</h4>
        <p>{nota.titulo}</p>
      </div>
    );
  }
  const salvando = estado?.fase === "salvando";
  return (
    <div className="cli-nota">
      <h4>Salvar na base do cliente?</h4>
      <strong>{nota.titulo}</strong>
      <p>{nota.texto}</p>
      {estado?.fase === "erro" && (
        <p className="ajuda-alerta" role="alert">
          <span className="icone-alerta" aria-hidden="true">
            !
          </span>
          {estado.mensagem}
        </p>
      )}
      <div className="cli-nota-botoes">
        <button type="button" className="btn btn-pequeno btn-primario" onClick={aoSalvar} disabled={salvando}>
          {salvando ? "Salvando…" : "Salvar"}
        </button>
        <button type="button" className="btn btn-pequeno" onClick={aoDescartar} disabled={salvando}>
          Descartar
        </button>
      </div>
    </div>
  );
}

/** DEMO clientes: chat do banker sobre o cliente (responde, simula pelo motor e propõe notas). */
export function Assistente({ cliente, llmConfigurado, aoSalvarNota }: Props) {
  const [mensagens, setMensagens] = useState<MensagemChat[]>([]);
  // id da conversa devolvido pelo backend: volta em cada pedido para encadear o previous_response_id
  const [conversaId, setConversaId] = useState<string | null>(null);
  const [texto, setTexto] = useState("");
  const [pensando, setPensando] = useState(false);
  const [erro, setErro] = useState<ApiError | null>(null);
  // estado de cada nota proposta, pelo índice da mensagem do assistente
  const [notas, setNotas] = useState<Record<number, EstadoNota>>({});
  const controle = useRef<AbortController | null>(null);
  const lista = useRef<HTMLOListElement>(null);
  const id = cliente.ficha.id;

  useEffect(() => () => controle.current?.abort(), []);

  // a última mensagem fica à vista
  useEffect(() => {
    const el = lista.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [mensagens, pensando]);

  /**
   * `daCaixa`: a pergunta é o texto da caixa, que esvazia no envio e o recebe de volta se der erro.
   * Uma sugestão não mexe na caixa: o rascunho que o banker já tinha digitado continua lá.
   */
  async function enviar(pergunta: string, daCaixa: boolean) {
    const t = pergunta.trim();
    if (!t || pensando) return;
    const anteriores = mensagens;
    const conversa: MensagemChat[] = [...anteriores, { papel: "banker", texto: t }];
    setMensagens(conversa);
    if (daCaixa) setTexto("");
    setErro(null);
    setPensando(true);
    const ac = new AbortController();
    controle.current = ac;
    try {
      const r = await conversar(id, conversa, conversaId, ac.signal);
      if (r.conversa_id) setConversaId(r.conversa_id);
      setMensagens([...conversa, { papel: "assistente", texto: r.resposta, extra: r }]);
    } catch (e) {
      if (ehAbort(e)) return;
      // a pergunta da caixa volta para ela (o banker reenvia sem redigitar); a sugestão segue no botão
      setMensagens(anteriores);
      if (daCaixa) setTexto(t);
      setErro(comoApiError(e));
    } finally {
      if (controle.current === ac) setPensando(false);
    }
  }

  async function salvar(indice: number, nota: NotaProposta) {
    setNotas((n) => ({ ...n, [indice]: { fase: "salvando" } }));
    try {
      await salvarNota(id, nota.titulo, nota.texto, nota.tipo);
      setNotas((n) => ({ ...n, [indice]: { fase: "salva" } }));
      aoSalvarNota();
    } catch (e) {
      setNotas((n) => ({ ...n, [indice]: { fase: "erro", mensagem: comoApiError(e).message } }));
    }
  }

  function aoTeclar(e: KeyboardEvent<HTMLTextAreaElement>) {
    // Enter envia; Shift+Enter quebra a linha
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      void enviar(texto, true);
    }
  }

  const semChave = !llmConfigurado || erro?.code === "chave_ausente";
  // o uso do último turno respondido pela OpenAI (resposta do ensaio não tem uso)
  const ultimoUso = [...mensagens].reverse().find((m) => m.extra?.uso)?.extra?.uso ?? null;

  return (
    <div className="cli-assistente">
      {semChave && (
        <div className="gav-faixa">
          <Estado tipo="alerta">{AVISO_CHAVE}</Estado>
        </div>
      )}

      <div className="gav-sugestoes" aria-label="Sugestões de pergunta">
        <span className="rotulo-maiusculo">Sugestões rápidas</span>
        {sugestoesDe(cliente).map((s) => (
          <button key={s} type="button" className="chip-sugestao" onClick={() => void enviar(s, false)} disabled={pensando}>
            {s}
          </button>
        ))}
      </div>

      <ol className="cli-mensagens" ref={lista} aria-live="polite">
        {mensagens.length === 0 && (
          <li className="ajuda">Pergunte sobre o cliente, peça uma simulação ("e se…") ou peça para anotar algo.</li>
        )}
        {mensagens.map((m, i) => {
          const nota = m.extra?.nota_proposta ?? null;
          return (
            <li key={i} className={`cli-msg cli-msg-${m.papel}`}>
              <div className="cli-balao">
                <span className="cli-balao-autor">{m.papel === "banker" ? "Banker" : "Assistente"}</span>
                {m.texto}
                {m.extra && <SelosResposta resposta={m.extra} />}
              </div>
              {m.extra?.simulacoes.map((s, j) => (
                <TabelaSimulacao key={j} atual={cliente.contexto.carteira_base} simulacao={s} />
              ))}
              {nota && (
                <CartaoNota
                  nota={nota}
                  estado={notas[i]}
                  aoSalvar={() => void salvar(i, nota)}
                  aoDescartar={() => setNotas((n) => ({ ...n, [i]: { fase: "descartada" } }))}
                />
              )}
            </li>
          );
        })}
        {pensando && (
          <li className="cli-msg cli-msg-assistente">
            <div className="cli-balao cli-pensando">
              <span className="cli-balao-autor">Assistente</span>
              Pensando…
            </div>
          </li>
        )}
      </ol>

      <div className="gav-entrada">
        {erro && erro.code !== "chave_ausente" && (
          <p className="ajuda-alerta" role="alert">
            <span className="icone-alerta" aria-hidden="true">
              !
            </span>
            {erro.message}
          </p>
        )}
        <div className="cli-compositor">
          <textarea
            aria-label="Mensagem para o assistente"
            placeholder="Pergunte sobre risco, fronteira ou desvios da carteira…"
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            onKeyDown={aoTeclar}
            rows={2}
          />
          <button
            type="button"
            className="cli-enviar"
            aria-label="Enviar"
            onClick={() => void enviar(texto, true)}
            disabled={pensando || !texto.trim()}
          >
            <img src={ICONE_ENVIAR} alt="" width={16} height={16} />
          </button>
          <p className="cli-compositor-nota">
            Enter envia · Shift+Enter quebra a linha · dados fictícios
            {ultimoUso && (
              <>
                {" · "}
                <UsoLinha uso={ultimoUso} />
              </>
            )}
          </p>
        </div>
      </div>
    </div>
  );
}
