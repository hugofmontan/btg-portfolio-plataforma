import type {
  CorrelacaoResposta,
  Janela,
  MonteCarloPedido,
  MonteCarloResposta,
  PerfisResposta,
  PerformanceResposta,
  Serie,
} from "./types";

export const API_URL: string = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

export class ApiError extends Error {
  code: string;
  details: unknown;
  status: number;

  constructor(code: string, message: string, details: unknown, status: number) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.details = details;
    this.status = status;
  }
}

function ehCorpoDeErro(x: unknown): x is { code: string; message: string; details?: unknown } {
  return (
    typeof x === "object" &&
    x !== null &&
    typeof (x as { code?: unknown }).code === "string" &&
    typeof (x as { message?: unknown }).message === "string"
  );
}

async function pedir<T>(caminho: string, init?: RequestInit, sinal?: AbortSignal): Promise<T> {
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

export const api = {
  series: (sinal?: AbortSignal) => pedir<Serie[]>("/series", undefined, sinal),
  janela: (sinal?: AbortSignal) => pedir<Janela>("/janela", undefined, sinal),
  /** Classes, carteiras-modelo (P1..P5) e alvos do BTG Portfolio Solutions. */
  perfis: (sinal?: AbortSignal) => pedir<PerfisResposta>("/perfis", undefined, sinal),
  monteCarlo: (pedido: MonteCarloPedido, sinal?: AbortSignal) =>
    pedir<MonteCarloResposta>(
      "/monte-carlo",
      { method: "POST", body: JSON.stringify(pedido) },
      sinal,
    ),
  correlacao: (sinal?: AbortSignal) => pedir<CorrelacaoResposta>("/correlacao", undefined, sinal),
  performance: (inicio?: string, fim?: string, sinal?: AbortSignal) => {
    const q = new URLSearchParams();
    if (inicio) q.set("inicio", inicio);
    if (fim) q.set("fim", fim);
    const s = q.toString();
    return pedir<PerformanceResposta>(`/performance${s ? `?${s}` : ""}`, undefined, sinal);
  },
};

export function obterPerfis(sinal?: AbortSignal): Promise<PerfisResposta> {
  return api.perfis(sinal);
}

export function ehAbort(e: unknown): boolean {
  return e instanceof DOMException && e.name === "AbortError";
}

export function comoApiError(e: unknown): ApiError {
  if (e instanceof ApiError) return e;
  return new ApiError("erro_inesperado", e instanceof Error ? e.message : String(e), null, 0);
}
