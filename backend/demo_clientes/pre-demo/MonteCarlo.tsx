import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, comoApiError, ehAbort, type ApiError } from "../api";
import { Casca } from "../components/Casca";
import { CarteiraSelecionada } from "../components/CarteiraSelecionada";
import { Estado } from "../components/Estado";
import { NuvemChart } from "../components/NuvemChart";
import { PainelControle } from "../components/PainelControle";
import { mapaClasses } from "../classes";
import { validarParametros, type ParametrosForm } from "../parametros";
import type { CarteiraEscolhida, MonteCarloResposta, PerfisResposta, Serie } from "../types";

const GERANDO = "Variando os pesos da carteira…";

export function MonteCarlo() {
  const [series, setSeries] = useState<Serie[] | null>(null);
  const [erroInicial, setErroInicial] = useState<ApiError | null>(null);
  // classes do BTG: sem elas a tela funciona com o mapa padrão
  const [perfis, setPerfis] = useState<PerfisResposta | null>(null);

  const [form, setForm] = useState<ParametrosForm>({
    pesosPct: {},
    amplitudePp: "5",
    pesoMinimoPct: "10",
    n: "10000",
    semente: "42",
  });

  const [resposta, setResposta] = useState<MonteCarloResposta | null>(null);
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState<ApiError | null>(null);
  const [escolhida, setEscolhida] = useState<CarteiraEscolhida | null>(null);
  const controle = useRef<AbortController | null>(null);

  // séries para montar o painel
  useEffect(() => {
    const ac = new AbortController();
    api
      .series(ac.signal)
      .then((todas) => {
        // Só as séries simuláveis entram na carteira; o IHFA fica na tela de performance.
        const s = todas.filter((x) => x.simulavel);
        setSeries(s);
        setForm((f) => ({
          ...f,
          // carteira começa vazia: o gestor informa os pesos
          pesosPct: Object.fromEntries(s.map((x) => [x.nome, ""])),
        }));
      })
      .catch((e) => {
        if (!ehAbort(e)) setErroInicial(comoApiError(e));
      });
    return () => ac.abort();
  }, []);

  useEffect(() => {
    const ac = new AbortController();
    api
      .perfis(ac.signal)
      .then(setPerfis)
      .catch(() => {
        // sem /perfis (backend antigo ou falha): fica o mapa de classes padrão
      });
    return () => ac.abort();
  }, []);

  const classes = useMemo(() => mapaClasses(perfis), [perfis]);
  const ordem = useMemo(() => (series ?? []).map((s) => s.nome), [series]);
  const validacao = useMemo(() => validarParametros(form, ordem), [form, ordem]);
  const problemas = validacao.ok ? [] : validacao.problemas;

  const gerar = useCallback(async () => {
    if (!validacao.ok) return;
    controle.current?.abort();
    const ac = new AbortController();
    controle.current = ac;
    setCarregando(true);
    setErro(null);
    try {
      const r = await api.monteCarlo(validacao.pedido, ac.signal);
      setResposta(r);
      setEscolhida(null);
    } catch (e) {
      if (ehAbort(e)) return;
      setErro(comoApiError(e));
    } finally {
      if (controle.current === ac) setCarregando(false);
    }
  }, [validacao]);

  useEffect(() => () => controle.current?.abort(), []);

  let grafico;
  if (erroInicial) {
    grafico = <Estado tipo="erro" erro={erroInicial} titulo="Não foi possível carregar as séries" />;
  } else if (!series) {
    grafico = <Estado tipo="carregando" mensagem="Carregando séries…" />;
  } else if (!resposta) {
    if (carregando) grafico = <Estado tipo="carregando" mensagem={GERANDO} />;
    else if (erro) grafico = <Estado tipo="erro" erro={erro} titulo="A simulação falhou" />;
    else grafico = <Estado tipo="vazio" mensagem="Informe a carteira e clique em Gerar fronteira" />;
  } else {
    grafico = (
      <>
        {erro && <Estado tipo="erro" erro={erro} titulo="A nova simulação falhou; abaixo, a anterior" />}
        <div className="carregando-sobre">
          {carregando && (
            <div className="veu">
              <Estado tipo="carregando" mensagem={GERANDO} />
            </div>
          )}
          <NuvemChart resposta={resposta} selecionada={escolhida} aoEscolher={setEscolhida} />
        </div>
      </>
    );
  }

  return (
    <Casca titulo="Monte Carlo" subtitulo="Informe a carteira; o motor varia os pesos e desenha a fronteira">
      <div className="mc-grade">
        {series ? (
          <PainelControle
            series={series}
            perfis={perfis}
            classes={classes}
            valores={form}
            aoMudar={setForm}
            aoGerar={gerar}
            carregando={carregando}
            problemas={problemas}
          />
        ) : (
          <div className="card">
            <h2 className="card-titulo">Carteira</h2>
            <p className="ajuda">{erroInicial ? "Indisponível." : "Carregando…"}</p>
          </div>
        )}
        <section className="card mc-grafico" aria-label="Fronteira eficiente">
          {grafico}
        </section>
        <CarteiraSelecionada
          carteira={escolhida}
          informada={resposta?.carteira_base.pesos ?? null}
          classes={classes}
        />
      </div>
    </Casca>
  );
}
