import { useEffect, useRef, useState, type DragEvent, type FormEvent } from "react";
import { comoApiError, ehAbort, type ApiError } from "../api";
import { Estado } from "../components/Estado";
import { data as fmtData } from "../format";
import { listarClientes, obterNota, salvarNota } from "./apiClientes";
import { Assistente } from "./Assistente";
import type { ClienteDetalhe, NotaKB, TipoNota } from "./tipos";

/**
 * DEMO clientes: aba "Agente" da ficha (proposta aprovada em 03/12/2026). A base de conhecimento do cliente
 * (memória fixada e notas tipadas, com busca e filtro), o leitor da nota ou o formulário para subir uma nova
 * (texto ou arquivo .md/.txt, origem "banker") e a conversa com o assistente do banker.
 */

const TIPOS: Record<TipoNota, string> = {
  anotacao: "Anotação",
  reuniao: "Reunião",
  decisao: "Decisão",
  evento: "Evento",
  objetivo: "Objetivo",
  restricao: "Restrição",
};
const MEMORIA = "__memoria";
const LIMITE_TEXTO = 20000; // LIMITE_NOTA_BANKER do backend

interface Props {
  cliente: ClienteDetalhe;
  /** chamado depois de gravar uma nota (pelo formulário ou pelo assistente), para recarregar o cliente */
  aoMudar: () => void;
}

/** Nota da KB em Markdown com frontmatter: título e tipo vão para o formulário, fica só o corpo. */
function lerFrontmatter(texto: string): { titulo?: string; tipo?: TipoNota; corpo: string } {
  const m = texto.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n?/);
  if (!m) return { corpo: texto };
  const titulo = m[1].match(/^titulo:\s*"?(.+?)"?\s*$/m)?.[1];
  const tipo = m[1].match(/^tipo:\s*(\w+)/m)?.[1];
  return { titulo, tipo: tipo && tipo in TIPOS ? (tipo as TipoNota) : undefined, corpo: texto.slice(m[0].length) };
}

function FormularioNota({ cliente, aoSalvar, aoCancelar }: { cliente: ClienteDetalhe; aoSalvar: (id: string) => void; aoCancelar: () => void }) {
  const [tipo, setTipo] = useState<TipoNota>("anotacao");
  const [titulo, setTitulo] = useState("");
  const [texto, setTexto] = useState("");
  const [aviso, setAviso] = useState<{ erro: boolean; texto: string } | null>(null);
  const [sobre, setSobre] = useState(false);
  const [salvando, setSalvando] = useState(false);
  const arquivo = useRef<HTMLInputElement>(null);

  function lerArquivo(f: File | undefined) {
    if (!f) return;
    if (!/\.(md|txt)$/i.test(f.name)) {
      setAviso({ erro: true, texto: `${f.name}: só arquivos .md ou .txt.` });
      return;
    }
    const r = new FileReader();
    r.onload = () => {
      const lido = lerFrontmatter(String(r.result));
      if (lido.titulo) setTitulo(lido.titulo);
      else if (!titulo) setTitulo(f.name.replace(/\.(md|txt)$/i, ""));
      if (lido.tipo) setTipo(lido.tipo);
      setTexto(lido.corpo.trim());
      setAviso({ erro: false, texto: `${f.name} lido (${lido.corpo.trim().length.toLocaleString("pt-BR")} caracteres).` });
    };
    r.onerror = () => setAviso({ erro: true, texto: `Não foi possível ler ${f.name}.` });
    r.readAsText(f, "utf-8");
  }

  async function enviar(e: FormEvent) {
    e.preventDefault();
    if (!titulo.trim() || !texto.trim()) {
      setAviso({ erro: true, texto: "Preencha o título e o texto, ou suba um arquivo." });
      return;
    }
    if (texto.length > LIMITE_TEXTO) {
      setAviso({ erro: true, texto: `O texto passa de ${LIMITE_TEXTO.toLocaleString("pt-BR")} caracteres; divida em mais de uma nota.` });
      return;
    }
    setSalvando(true);
    try {
      const nota = await salvarNota(cliente.ficha.id, titulo.trim(), texto.trim(), tipo, "banker");
      aoSalvar(nota.id);
    } catch (err) {
      setAviso({ erro: true, texto: comoApiError(err).message });
      setSalvando(false);
    }
  }

  const soltar = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setSobre(false);
    lerArquivo(e.dataTransfer.files[0]);
  };

  return (
    <form className="ag-form" onSubmit={enviar} noValidate>
      <label>
        Tipo
        <select id="ag-tipo" value={tipo} onChange={(e) => setTipo(e.target.value as TipoNota)}>
          {Object.entries(TIPOS).map(([v, r]) => (
            <option key={v} value={v}>{r}</option>
          ))}
        </select>
      </label>
      <label>
        Data
        <input type="text" value="hoje (data da gravação)" disabled />
      </label>
      <label className="ag-largo">
        Título
        <input id="ag-titulo" type="text" maxLength={200} value={titulo} onChange={(e) => setTitulo(e.target.value)} placeholder="Ex.: Ligação sobre a holding familiar" />
      </label>
      <label className="ag-largo">
        Texto
        <textarea id="ag-texto" value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="O que o cliente disse, o que foi decidido, próximos passos" />
      </label>
      <div
        className={`ag-soltar${sobre ? " sobre" : ""}`}
        onDragOver={(e) => {
          e.preventDefault();
          setSobre(true);
        }}
        onDragLeave={() => setSobre(false)}
        onDrop={soltar}
      >
        Arraste um arquivo .md ou .txt aqui, ou{" "}
        <button type="button" className="fx-link" onClick={() => arquivo.current?.click()}>escolha um arquivo</button>
        <input ref={arquivo} type="file" accept=".md,.txt,text/plain,text/markdown" hidden onChange={(e) => lerArquivo(e.target.files?.[0])} />
      </div>
      <div className="ag-botoes">
        <span className={`ag-aviso${aviso?.erro ? " fx-neg" : ""}`} role="status">
          {aviso?.texto ?? "A nota entra na base e o assistente passa a usá-la; a memória do cliente é reescrita."}
        </span>
        <button type="button" className="fx-btn" onClick={aoCancelar} disabled={salvando}>Cancelar</button>
        <button type="submit" className="fx-btn fx-btn-pri" disabled={salvando}>{salvando ? "Salvando…" : "Salvar na base"}</button>
      </div>
    </form>
  );
}

function Leitor({ cliente, sel }: { cliente: ClienteDetalhe; sel: string }) {
  const id = cliente.ficha.id;
  const [carga, setCarga] = useState<{ chave: string; nota: NotaKB | null; erro: ApiError | null } | null>(null);
  const chave = `${id}/${sel}`;

  useEffect(() => {
    if (sel === MEMORIA) return;
    const ac = new AbortController();
    obterNota(id, sel, ac.signal)
      .then((nota) => setCarga({ chave: `${id}/${sel}`, nota, erro: null }))
      .catch((e) => {
        if (!ehAbort(e)) setCarga({ chave: `${id}/${sel}`, nota: null, erro: comoApiError(e) });
      });
    return () => ac.abort();
  }, [id, sel]);

  if (sel === MEMORIA) {
    return (
      <article className="ag-leitor">
        <h3>Memória do cliente</h3>
        <p className="ag-meta">fixada · usada em toda conversa · reescrita quando uma nota entra na base</p>
        <div className="ag-corpo">{cliente.memoria || "Sem memória ainda: ela nasce da primeira nota aprovada."}</div>
      </article>
    );
  }
  const atual = carga?.chave === chave ? carga : null;
  if (!atual) return <Estado tipo="carregando" mensagem="Abrindo a nota…" />;
  if (atual.erro) return <Estado tipo="erro" erro={atual.erro} titulo="Não foi possível abrir a nota" />;
  const n = atual.nota;
  if (!n) return null;
  return (
    <article className="ag-leitor">
      <h3>{n.titulo}</h3>
      <p className="ag-meta">
        <span>tipo <b>{TIPOS[n.tipo] ?? n.tipo}</b></span>
        <span>data <b>{fmtData(n.data)}</b></span>
        <span>origem <b>{n.origem}</b></span>
        <span>id <b>{n.id}</b></span>
      </p>
      <div className="ag-resumo">{n.resumo}</div>
      <div className="ag-corpo">{n.texto}</div>
    </article>
  );
}

export function FichaAgente({ cliente, aoMudar }: Props) {
  const [sel, setSel] = useState<string>(MEMORIA);
  const [form, setForm] = useState(false);
  const [filtro, setFiltro] = useState<string>("todas");
  const [busca, setBusca] = useState("");
  const [llmConfigurado, setLlmConfigurado] = useState(true);

  useEffect(() => {
    const ac = new AbortController();
    listarClientes(ac.signal)
      .then((l) => setLlmConfigurado(l.llm.configurado))
      .catch(() => {
        // sem /clientes: o chat ainda avisa se a resposta vier com chave_ausente
      });
    return () => ac.abort();
  }, []);

  const notas = [...cliente.indice].sort((a, b) => b.data.localeCompare(a.data));
  const tipos = ["todas", ...new Set(notas.map((n) => n.tipo))];
  const termo = busca.trim().toLowerCase();
  const visiveis = notas.filter(
    (n) => (filtro === "todas" || n.tipo === filtro) && (!termo || `${n.titulo} ${n.resumo}`.toLowerCase().includes(termo)),
  );

  return (
    <div className="ag-grade">
      <section className="fx-painel" aria-label="Base de conhecimento do cliente">
        <header className="fx-cabeca">
          <span className="fx-cod">KB</span>
          <h2>Base de conhecimento · {notas.length} notas</h2>
          <div className="fx-ctl">
            <button type="button" aria-pressed={form} onClick={() => setForm((f) => !f)}>+ Subir nota</button>
          </div>
        </header>
        <div className="ag-busca">
          <input type="search" value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Buscar nas notas" aria-label="Buscar nas notas" />
          <div className="ag-filtros" role="group" aria-label="Tipo de nota">
            {tipos.map((t) => (
              <button key={t} type="button" aria-pressed={filtro === t} onClick={() => setFiltro(t)}>
                {t === "todas" ? "Todas" : (TIPOS[t as TipoNota] ?? t)}
              </button>
            ))}
          </div>
        </div>
        <div className="fx-corpo">
          <ul className="ag-lista">
            <li className="ag-fixa">
              <button type="button" aria-current={!form && sel === MEMORIA} onClick={() => { setSel(MEMORIA); setForm(false); }}>
                <b>Memória do cliente</b><span className="ag-tipo">fixada</span>
                <p>Resumo vivo das notas, reescrito a cada nota aprovada.</p>
              </button>
            </li>
            {visiveis.map((n) => (
              <li key={n.id}>
                <button type="button" aria-current={!form && sel === n.id} onClick={() => { setSel(n.id); setForm(false); }}>
                  <b>{n.titulo}</b><span className="ag-tipo">{TIPOS[n.tipo] ?? n.tipo}</span>
                  <time dateTime={n.data}>{fmtData(n.data)}</time>
                  <p>{n.resumo}</p>
                </button>
              </li>
            ))}
            {visiveis.length === 0 && <li className="ag-vazio">Nenhuma nota com esse filtro.</li>}
          </ul>
        </div>
      </section>

      <section className="fx-painel" aria-label={form ? "Subir nota" : "Nota"}>
        <header className="fx-cabeca">
          <span className="fx-cod">DOC</span>
          <h2>{form ? "Subir nota para a base" : sel === MEMORIA ? "Memória do cliente" : "Nota"}</h2>
        </header>
        <div className="fx-corpo">
          {form ? (
            <FormularioNota
              cliente={cliente}
              aoCancelar={() => setForm(false)}
              aoSalvar={(nid) => {
                setForm(false);
                setSel(nid);
                aoMudar();
              }}
            />
          ) : (
            <Leitor cliente={cliente} sel={sel} />
          )}
        </div>
      </section>

      <section className="fx-painel ag-chat" aria-label="Assistente do banker">
        <header className="fx-cabeca">
          <span className="fx-cod">AGNT</span>
          <h2>Assistente do banker</h2>
        </header>
        <Assistente key={cliente.ficha.id} cliente={cliente} llmConfigurado={llmConfigurado} aoSalvarNota={aoMudar} />
      </section>
    </div>
  );
}
