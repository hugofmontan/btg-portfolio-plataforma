import { useEffect, useMemo, useState } from "react";
import { api, comoApiError, ehAbort, type ApiError } from "../api";
import { Casca } from "../components/Casca";
import { CorrelacaoChart } from "../components/CorrelacaoChart";
import { Estado } from "../components/Estado";
import { BarraTela, Painel } from "../components/Painel";
import { PerformanceChart } from "../components/PerformanceChart";
import { RiscoRetornoChart } from "../components/RiscoRetornoChart";
import { TabelaMetricas } from "../components/TabelaMetricas";
import { data, listaPt } from "../format";
import type { CorrelacaoResposta, PerformanceResposta } from "../types";

/** Último pregão da base, usado só até a primeira resposta de /performance chegar. */
const ULTIMO_PREGAO_PADRAO = "2026-11-19";

type Periodo = "12m" | "36m" | "60m" | "2015" | "max";

const PERIODOS: { id: Periodo; rotulo: string }[] = [
  { id: "12m", rotulo: "12M" },
  { id: "36m", rotulo: "3A" },
  { id: "60m", rotulo: "5A" },
  { id: "2015", rotulo: "2015" },
  { id: "max", rotulo: "Máx." },
];

/** "2026-11-13" menos N meses, em ISO (dia ajustado ao fim do mês se preciso). */
function menosMeses(iso: string, meses: number): string {
  const [a, m, d] = iso.split("-").map(Number);
  const alvo = new Date(Date.UTC(a, m - 1 - meses, 1));
  const ultimoDia = new Date(Date.UTC(alvo.getUTCFullYear(), alvo.getUTCMonth() + 1, 0)).getUTCDate();
  alvo.setUTCDate(Math.min(d, ultimoDia));
  return alvo.toISOString().slice(0, 10);
}

function inicioDe(p: Periodo, ultimoPregao: string): string | undefined {
  switch (p) {
    case "12m":
      return menosMeses(ultimoPregao, 12);
    case "36m":
      return menosMeses(ultimoPregao, 36);
    case "60m":
      return menosMeses(ultimoPregao, 60);
    case "2015":
      return "2015-01-30";
    case "max":
      return undefined;
  }
}

/**
 * Tela 2.1 Mercado (tela de terminal, 03/12/2026): base 100 das séries, métricas, risco × retorno e correlação
 * lado a lado, sem rolagem a partir de 1.100 px. Clicar numa série (tabela ou R×R) a destaca nos gráficos.
 */
export function Performance() {
  const [periodo, setPeriodo] = useState<Periodo>("2015");
  const [escalaLog, setEscalaLog] = useState(true);
  const [resposta, setResposta] = useState<PerformanceResposta | null>(null);
  const [erro, setErro] = useState<ApiError | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [destaque, setDestaque] = useState<string | null>(null);
  const [correlacao, setCorrelacao] = useState<CorrelacaoResposta | null>(null);
  // último pregão vem da própria base (maior `fim` entre as séries), não de uma data digitada
  const [ultimoPregao, setUltimoPregao] = useState(ULTIMO_PREGAO_PADRAO);

  useEffect(() => {
    const ac = new AbortController();
    api
      .performance(inicioDe(periodo, ultimoPregao), undefined, ac.signal)
      .then((r) => {
        setResposta(r);
        setErro(null);
        setCarregando(false);
        const fim = r.metricas.reduce((mx, m) => (m.fim > mx ? m.fim : mx), "");
        if (fim) setUltimoPregao(fim);
      })
      .catch((e) => {
        if (ehAbort(e)) return;
        setErro(comoApiError(e));
        setCarregando(false);
      });
    return () => ac.abort();
    // `ultimoPregao` fica de fora de propósito: ele só muda quando a resposta chega, e
    // refazer o pedido nesse momento repetiria a mesma consulta.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [periodo]);

  useEffect(() => {
    const ac = new AbortController();
    api.correlacao(ac.signal).then(setCorrelacao).catch(() => setCorrelacao(null));
    return () => ac.abort();
  }, []);

  const ordem = useMemo(() => resposta?.metricas.map((m) => m.serie) ?? [], [resposta]);

  // séries sem valor novo até o último pregão da base, agrupadas pela data
  const defasadas = useMemo(() => {
    if (!resposta?.metricas.length) return [];
    const ultimo = resposta.metricas.reduce((mx, m) => (m.fim > mx ? m.fim : mx), "");
    const grupos = new Map<string, string[]>();
    for (const m of resposta.metricas) {
      if (m.ultimo_valor_novo < ultimo) {
        const g = grupos.get(m.ultimo_valor_novo) ?? [];
        g.push(m.serie);
        grupos.set(m.ultimo_valor_novo, g);
      }
    }
    return [...grupos.entries()]
      .sort((a, b) => a[0].localeCompare(b[0]))
      .map(([d, nomes]) => ({ data: d, nomes, ultimo }));
  }, [resposta]);

  const periodoTexto = resposta
    ? `${resposta.inicio ? `desde ${data(resposta.inicio)}` : "histórico completo"}${resposta.fim ? ` até ${data(resposta.fim)}` : ""}`
    : "";

  const controles = (
    <>
      <div className="fx-ctl" role="group" aria-label="Período">
        {PERIODOS.map((p) => (
          <button
            key={p.id}
            type="button"
            aria-pressed={periodo === p.id}
            onClick={() => {
              if (p.id === periodo) return;
              setCarregando(true);
              setErro(null);
              setPeriodo(p.id);
            }}
          >
            {p.rotulo}
          </button>
        ))}
      </div>
      <div className="fx-ctl" role="group" aria-label="Escala">
        <button type="button" aria-pressed={!escalaLog} onClick={() => setEscalaLog(false)}>Linear</button>
        <button type="button" aria-pressed={escalaLog} onClick={() => setEscalaLog(true)}>Log</button>
      </div>
    </>
  );

  let corpo;
  if (erro && !resposta) corpo = <Estado tipo="erro" erro={erro} titulo="Não foi possível carregar as séries" />;
  else if (!resposta) corpo = <Estado tipo="carregando" mensagem="Carregando séries…" />;
  else
    corpo = (
      <div className="mk-grade">
        <Painel cod="BASE" titulo={`Base 100 · ${periodoTexto}`} ctl={controles}>
          <div className="fx-cresce carregando-sobre mk-coluna">
            {carregando && (
              <div className="veu">
                <div className="spinner" aria-label="Carregando" />
              </div>
            )}
            <PerformanceChart resposta={resposta} ordem={ordem} escalaLog={escalaLog} destaque={destaque} compacto />
          </div>
        </Painel>
        <Painel cod="METR" titulo="Métricas · clique numa série para destacar">
          {erro && <Estado tipo="erro" erro={erro} titulo="O novo período falhou; abaixo, o anterior" />}
          <TabelaMetricas metricas={resposta.metricas} compacta destaque={destaque} aoDestacar={setDestaque} />
          <p className="fx-nota">
            Sharpe contra o CDI médio nas mesmas datas da série; "(parcial)" = a série começa depois do início pedido.
            {defasadas.length > 0 &&
              ` ${defasadas.map((g) => `${listaPt(g.nomes)} sem valor novo desde ${data(g.data)}`).join("; ")} (último pregão: ${data(defasadas[0].ultimo)}).`}
          </p>
        </Painel>
        <Painel cod="R×R" titulo="Risco × retorno anual">
          <RiscoRetornoChart metricas={resposta.metricas} destaque={destaque} aoDestacar={setDestaque} />
        </Painel>
        <Painel cod="CORR" titulo="Correlação dos retornos diários · janela comum">
          {correlacao ? (
            <CorrelacaoChart dados={correlacao} destaque={destaque} />
          ) : (
            <Estado tipo="carregando" mensagem="Calculando a correlação…" />
          )}
        </Painel>
      </div>
    );

  return (
    <Casca titulo="Mercado" cheia>
      <div className="fx-tela-cheia">
        <BarraTela
          icone="2.1"
          titulo="Mercado"
          subtitulo={`Séries da base do BTG${resposta ? ` · ${resposta.metricas.length} séries` : ""}`}
          elos={destaque ? [{ rotulo: "Série em destaque", valor: destaque, detalhe: "clique de novo para soltar" }] : undefined}
        />
        {corpo}
      </div>
    </Casca>
  );
}
