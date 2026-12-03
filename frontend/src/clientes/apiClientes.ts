/** DEMO clientes: chamadas a /clientes, com a mesma forma de erro de src/api.ts. */

import { API_URL, ApiError } from "../api";
import type {
  Anotacao,
  ClienteDetalhe,
  ConfirmacaoSuitability,
  EstadoSuitability,
  Extracao,
  ListaClientes,
  MensagemChat,
  NotaKB,
  PerformanceCliente,
  RespostaChat,
  TipoNota,
} from "./tipos";

/*
 * Dívida aceita da demo: `ehCorpoDeErro` e `pedirDemo` são cópia literal de `ehCorpoDeErro` e `pedir`
 * de src/api.ts, que não os exporta e fica fora da demo (remover.sh só restaura App, Casca e MonteCarlo;
 * DESIGN §9). A cópia sai com src/clientes/ no remover.sh. Se `pedir` mudar antes disso, copie de novo.
 * Conferir (de frontend/; saída vazia = cópia em dia):
 *   diff <(sed -n '/^function ehCorpoDeErro/,/^}/p;/^async function pedir</,/^}/p' src/api.ts | tr -d '\r') \
 *        <(sed -n '/^function ehCorpoDeErro/,/^}/p;/^async function pedirDemo</,/^}/p' src/clientes/apiClientes.ts | tr -d '\r' | sed 's/pedirDemo/pedir/')
 */
function ehCorpoDeErro(x: unknown): x is { code: string; message: string; details?: unknown } {
  return (
    typeof x === "object" &&
    x !== null &&
    typeof (x as { code?: unknown }).code === "string" &&
    typeof (x as { message?: unknown }).message === "string"
  );
}

async function pedirDemo<T>(caminho: string, init?: RequestInit, sinal?: AbortSignal): Promise<T> {
  let resp: Response;
  try {
    resp = await fetch(`${API_URL}${caminho}`, {
      ...init,
      signal: sinal,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    });
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw new ApiError(
      "sem_conexao",
      `Não foi possível falar com a API em ${API_URL}. O backend está rodando?`,
      { causa: String(e) },
      0,
    );
  }
  let corpo: unknown = null;
  const texto = await resp.text();
  if (texto) {
    try {
      corpo = JSON.parse(texto);
    } catch {
      corpo = texto;
    }
  }
  if (!resp.ok) {
    if (ehCorpoDeErro(corpo)) {
      throw new ApiError(corpo.code, corpo.message, corpo.details ?? null, resp.status);
    }
    // FastAPI devolve {detail: [...]} em erro de validação do pydantic
    const detalhe =
      typeof corpo === "object" && corpo !== null && "detail" in corpo
        ? JSON.stringify((corpo as { detail: unknown }).detail)
        : String(corpo ?? resp.statusText);
    throw new ApiError(`http_${resp.status}`, detalhe, corpo, resp.status);
  }
  return corpo as T;
}

function caminhoCliente(id: string): string {
  return `/clientes/${encodeURIComponent(id)}`;
}

export function listarClientes(sinal?: AbortSignal): Promise<ListaClientes> {
  return pedirDemo<ListaClientes>("/clientes", undefined, sinal);
}

export function obterCliente(id: string, sinal?: AbortSignal): Promise<ClienteDetalhe> {
  return pedirDemo<ClienteDetalhe>(caminhoCliente(id), undefined, sinal);
}

/** Histórico da carteira do cliente contra a carteira-modelo do perfil e o CDI. */
export function obterPerformance(id: string, sinal?: AbortSignal): Promise<PerformanceCliente> {
  return pedirDemo<PerformanceCliente>(`${caminhoCliente(id)}/performance`, undefined, sinal);
}

/**
 * Envia a pergunta com `conversa_id` (devolvido pela resposta anterior): o backend encadeia o
 * previous_response_id e só a mensagem nova vai à OpenAI. A conversa inteira continua no corpo (só papel
 * e texto) como reserva, para o backend reconstruir a conversa se o id tiver se perdido (reinício).
 */
export function conversar(
  id: string,
  mensagens: Pick<MensagemChat, "papel" | "texto">[],
  conversaId: string | null,
  sinal?: AbortSignal,
): Promise<RespostaChat> {
  const corpo = {
    mensagens: mensagens.map(({ papel, texto }) => ({ papel, texto })),
    conversa_id: conversaId,
  };
  return pedirDemo<RespostaChat>(
    `${caminhoCliente(id)}/chat`,
    { method: "POST", body: JSON.stringify(corpo) },
    sinal,
  );
}

/** Grava na KB a nota que o banker aprovou (o backend regenera a memória do cliente em seguida). */
/** Grava uma nota na KB. `origem` "chat": proposta pelo assistente; "banker": escrita ou subida na aba Agente. */
export function salvarNota(
  id: string,
  titulo: string,
  texto: string,
  tipo: TipoNota = "anotacao",
  origem: "chat" | "banker" = "chat",
): Promise<Anotacao> {
  return pedirDemo<Anotacao>(`${caminhoCliente(id)}/anotacoes`, {
    method: "POST",
    body: JSON.stringify({ titulo, texto, tipo, origem }),
  });
}

/** A nota inteira da KB, para o leitor da aba Agente. */
export function obterNota(id: string, nota: string, sinal?: AbortSignal): Promise<NotaKB> {
  return pedirDemo<NotaKB>(`${caminhoCliente(id)}/notas/${encodeURIComponent(nota)}`, undefined, sinal);
}

/** Suitability em dois eixos (DESIGN §4.1): o bloco atual, os itens com opções e os pares com números do motor. */
export function obterSuitability(id: string, sinal?: AbortSignal): Promise<EstadoSuitability> {
  return pedirDemo<EstadoSuitability>(`${caminhoCliente(id)}/suitability`, undefined, sinal);
}

/** O modelo auxiliar propõe uma resposta por item a partir da ficha e das notas; nada é gravado. */
export function extrairSuitability(id: string, sinal?: AbortSignal): Promise<Extracao> {
  return pedirDemo<Extracao>(`${caminhoCliente(id)}/suitability/extrair`, { method: "POST" }, sinal);
}

/** O banker confirma as respostas: a regra calcula os eixos e o perfil, grava na ficha e numa nota `decisao`. */
export function confirmarSuitability(
  id: string,
  respostas: Record<string, number>,
  aplicarPerfil: boolean,
): Promise<ConfirmacaoSuitability> {
  return pedirDemo<ConfirmacaoSuitability>(`${caminhoCliente(id)}/suitability`, {
    method: "POST",
    body: JSON.stringify({ respostas, aplicar_perfil: aplicarPerfil }),
  });
}


