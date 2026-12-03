import { useEffect, useState } from "react";
import { comoApiError, ehAbort, type ApiError } from "../api";
import { data } from "../format";
import { confirmarSuitability, extrairSuitability, obterSuitability } from "./apiClientes";
import { pct } from "./formato";
import type {
  ClienteDetalhe,
  EstadoSuitability,
  ItemExtraido,
  ItemQuestionario,
  ParCarteiras,
  PropostaItem,
  Suitability as BlocoSuitability,
} from "./tipos";

const NIVEIS = ["P1", "P2", "P3", "P4", "P5"];
const ROTULO_EIXO: Record<string, string> = { capacidade: "capacidade", tolerancia: "tolerância", ambos: "ambos" };
const SEM_RESPOSTA = 0;

interface Props {
  cliente: ClienteDetalhe;
  /** chamado depois de confirmar o perfil, para recarregar o cliente (ficha, notas, alertas) */
  aoConfirmar: () => void;
}

type Fase = { tipo: "parado" } | { tipo: "extraindo" } | { tipo: "confirmando" } | { tipo: "erro"; erro: ApiError } | { tipo: "confirmado"; titulo: string };

/** Escala P1–P5 com o nível preenchido (mesmo desenho da escala dos cartões). */
function Barra({ nivel, rotulo }: { nivel: string; rotulo: string }) {
  return (
    <div className="cli-escala" role="img" aria-label={`${rotulo}: ${nivel}`}>
      {NIVEIS.map((p) => (
        <span key={p} className={p === nivel ? "cli-escala-carteira" : undefined}>
          {p}
        </span>
      ))}
    </div>
  );
}

/** "CDI + 1,0 p.p. · pior 12 meses +2,5% · queda máx. −4,3%" de um lado do par. */
function ladoEmTexto(l: ParCarteiras["de"]): string {
  const sinal = (x: number) => (x > 0 ? "+" : x < 0 ? "−" : "") + pct(Math.abs(x), 1);
  return `${l.id}: CDI + ${(l.alvo_cdi_mais * 100).toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} p.p. · pior 12 meses ${sinal(l.pior_12m)} · queda máx. ${sinal(l.queda_maxima)}`;
}

/** Respostas iniciais: os pontos já na ficha (bloco confirmado) ou sem resposta. */
function respostasDaFicha(bloco: BlocoSuitability | null, itens: ItemQuestionario[]): Record<string, number> {
  const r: Record<string, number> = {};
  for (const it of itens) r[it.id] = SEM_RESPOSTA;
  if (bloco) {
    for (const i of [...bloco.capacidade.itens, ...bloco.tolerancia.itens]) r[i.id] = i.pontos;
  }
  return r;
}

function evidenciaEmTexto(p: PropostaItem | null): string {
  if (!p) return "sem evidência na ficha nem nas notas: escolha ao lado";
  const conf = p.confianca === null ? "" : ` · confiança ${Math.round(p.confianca * 100)}%`;
  if (p.origem === "ficha") return `da ficha: ${p.evidencia.trecho}`;
  const nota = p.evidencia.nota ? `nota ${p.evidencia.nota}` : "nota não identificada";
  return `${nota}: “${p.evidencia.trecho}”${conf}`;
}

/**
 * DEMO clientes: suitability em dois eixos (DESIGN §4.1). Barras de capacidade e tolerância, perfil
 * resultante, eixo limitante e inconsistências; "Extrair das notas" pede ao modelo auxiliar uma proposta
 * por item (com evidência), que o banker revisa nos selects e confirma. A regra decide; a LLM só propõe.
 */
export function Suitability({ cliente, aoConfirmar }: Props) {
  const bloco = cliente.ficha.suitability ?? null;
  const [estado, setEstado] = useState<EstadoSuitability | null>(null);
  const [itens, setItens] = useState<ItemExtraido[] | null>(null);
  const [respostas, setRespostas] = useState<Record<string, number>>({});
  const [aplicar, setAplicar] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);
  const [fase, setFase] = useState<Fase>({ tipo: "parado" });

  useEffect(() => {
    const ac = new AbortController();
    obterSuitability(cliente.ficha.id, ac.signal)
      .then((e) => {
        setEstado(e);
        setRespostas(respostasDaFicha(bloco, e.itens));
      })
      .catch((e) => {
        if (!ehAbort(e)) setFase({ tipo: "erro", erro: comoApiError(e) });
      });
    return () => ac.abort();
    // o bloco muda junto com o cliente (recarregado depois de confirmar)
  }, [cliente.ficha.id, bloco]);

  async function extrair() {
    setFase({ tipo: "extraindo" });
    try {
      const e = await extrairSuitability(cliente.ficha.id);
      setItens(e.itens);
      setAviso(e.aviso);
      setRespostas((atual) => {
        const r = { ...atual };
        for (const it of e.itens) if (it.proposta) r[it.id] = it.proposta.pontos;
        return r;
      });
      setFase({ tipo: "parado" });
    } catch (e) {
      setFase({ tipo: "erro", erro: comoApiError(e) });
    }
  }

  async function confirmar() {
    setFase({ tipo: "confirmando" });
    try {
      const r = await confirmarSuitability(cliente.ficha.id, respostas, aplicar);
      setFase({ tipo: "confirmado", titulo: r.nota.titulo });
      setItens(null);
      aoConfirmar();
    } catch (e) {
      setFase({ tipo: "erro", erro: comoApiError(e) });
    }
  }

  const listaItens: ItemQuestionario[] = itens ?? estado?.itens ?? [];
  const completo = listaItens.length > 0 && listaItens.every((it) => respostas[it.id] > SEM_RESPOSTA);
  const ocupado = fase.tipo === "extraindo" || fase.tipo === "confirmando";
  const pares = estado?.pares ?? [];

  return (
    <section className="card cli-suit" aria-label="Suitability em dois eixos">
      <h2 className="card-titulo">Suitability em dois eixos</h2>
      {bloco ? (
        <>
          <dl className="cli-suit-eixos">
            <div>
              <dt>Capacidade (fatos: horizonte, liquidez, fatia do patrimônio, dependência de renda, idade)</dt>
              <dd>
                <Barra nivel={bloco.capacidade.nivel} rotulo="Capacidade" />
              </dd>
            </div>
            <div>
              <dt>Tolerância (reação a quedas, experiência e escolha entre pares de carteiras)</dt>
              <dd>
                <Barra nivel={bloco.tolerancia.nivel} rotulo="Tolerância" />
              </dd>
            </div>
          </dl>
          <p className="cli-suit-resultado">
            <span>
              Perfil pela regra: <strong>{bloco.perfil}</strong>
            </span>
            <span className="ajuda">
              o menor dos dois eixos · limitante: {ROTULO_EIXO[bloco.eixo_limitante] ?? bloco.eixo_limitante}
              {bloco.perfil !== cliente.ficha.perfil_declarado ? ` · declarado: ${cliente.ficha.perfil_declarado}` : ""}
            </span>
            {bloco.inconsistencias.length === 0 ? (
              <span className="cli-chip cli-selo-baixa">sem inconsistências</span>
            ) : (
              bloco.inconsistencias.map((i) => (
                <span key={i.id} className="cli-chip cli-selo-aviso" title={i.id}>
                  {i.texto}
                </span>
              ))
            )}
          </p>
          <p className="ajuda">
            {bloco.confirmado_em
              ? `Confirmado em ${data(bloco.confirmado_em)} por ${bloco.confirmado_por ?? "?"}.`
              : "Ainda não confirmado."}{" "}
            Regra do grupo sobre o material Portfolio Solutions do BTG; o questionário do BTG não foi recebido.
          </p>
        </>
      ) : (
        <p className="ajuda">Cliente sem suitability em dois eixos: extraia das notas e confirme.</p>
      )}

      <div className="cli-suit-acoes">
        <button type="button" className="btn" onClick={extrair} disabled={ocupado || !estado}>
          {fase.tipo === "extraindo" ? "Extraindo…" : "Extrair das notas"}
        </button>
        {itens && (
          <>
            <label>
              <input type="checkbox" checked={aplicar} onChange={(e) => setAplicar(e.target.checked)} />
              aplicar como perfil declarado
            </label>
            <button type="button" className="btn btn-primario" onClick={confirmar} disabled={ocupado || !completo}>
              {fase.tipo === "confirmando" ? "Confirmando…" : "Confirmar perfil"}
            </button>
            {!completo && <span className="ajuda">responda todos os itens para confirmar</span>}
          </>
        )}
        {fase.tipo === "confirmado" && <span className="selo selo-rf">nota gravada: {fase.titulo}</span>}
        {fase.tipo === "erro" && <span className="ajuda-alerta">{fase.erro.message}</span>}
      </div>
      {aviso && itens && <p className="ajuda">{aviso}</p>}

      {itens && (
        <ul className="cli-suit-itens" aria-label="Itens da suitability">
          {itens.map((it) => (
            <li key={it.id}>
              <label htmlFor={`suit-${it.id}`}>
                {it.eixo === "capacidade" ? "Capacidade" : "Tolerância"} · {it.nome}
              </label>
              <span className="ajuda">{it.pergunta}</span>
              <select
                id={`suit-${it.id}`}
                value={respostas[it.id] ?? SEM_RESPOSTA}
                onChange={(e) => setRespostas({ ...respostas, [it.id]: Number(e.target.value) })}
              >
                <option value={SEM_RESPOSTA}>— escolha —</option>
                {it.opcoes.map((o) => (
                  <option key={o.pontos} value={o.pontos}>
                    {o.texto} ({o.pontos})
                  </option>
                ))}
              </select>
              <p className="cli-suit-evidencia">{evidenciaEmTexto(it.proposta)}</p>
              {it.id === "pares" && pares.length > 0 && (
                <ul className="cli-suit-pares" aria-label="Pares de carteiras-modelo">
                  {pares.map((p) => (
                    <li key={p.id}>
                      {ladoEmTexto(p.de)} → {ladoEmTexto(p.para)}
                    </li>
                  ))}
                  <li className="ajuda">{estado?.fonte_pares}</li>
                </ul>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
