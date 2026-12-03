import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, comoApiError, ehAbort, type ApiError } from "../api";
import { Casca } from "../components/Casca";
import { BarraTela, Painel, type Elo } from "../components/Painel";
import { CarteiraSelecionada } from "../components/CarteiraSelecionada";
import { Estado } from "../components/Estado";
import { NuvemChart, type OrigemPerfil } from "../components/NuvemChart";
import { PainelControle } from "../components/PainelControle";
import { mapaClasses } from "../classes";
import { num, pct } from "../format";
import { regimeDoPerfil } from "../regime";
import { validarParametros, type ParametrosForm } from "../parametros";
import type { CarteiraEscolhida, MonteCarloResposta, PerfisResposta, Serie } from "../types";
// DEMO clientes (início)
import { Link, useSearchParams } from "react-router-dom";
import { obterCliente } from "../clientes/apiClientes";
import { useSessao } from "../clientes/sessao";
// DEMO clientes (fim)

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
  // DEMO clientes (início)
  // ?cliente=<id>: a carteira do cliente fictício preenche o formulário depois de /series
  const [params] = useSearchParams();
  const clienteId = params.get("cliente");
  const [cliente, setCliente] = useState<{ id: string; nome: string } | null>(null);
  // a carteira aberta pelo cliente vira o "cliente em sessão" do assistente
  const { abrir: abrirSessao, cliente: clienteSessao } = useSessao();
  // DEMO clientes (fim)
  // perfil de referência da nuvem: o escolhido no gráfico, senão o do cliente em sessão,
  // senão o perfil próximo da informada (proposta "Nuvem factível por perfil", 03/12/2026)
  const [perfilEscolhido, setPerfilEscolhido] = useState<string | null>(null);

  // séries para montar o painel
  useEffect(() => {
    const ac = new AbortController();
    api
      .series(ac.signal)
      .then((todas) => {
        // Só as séries simuláveis entram na carteira (desde 26/11/2026, todas as 12 da base).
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
  // DEMO clientes (início)
  useEffect(() => {
    if (!series || !clienteId) return;
    const ac = new AbortController();
    obterCliente(clienteId, ac.signal)
      .then((c) => {
        setForm((f) => ({
          ...f,
          pesosPct: Object.fromEntries(
            series.map((s) => {
              const w = c.ficha.carteira[s.nome];
              return [s.nome, w ? String(Math.round(w * 10000) / 100) : ""];
            }),
          ),
        }));
        setCliente({ id: clienteId, nome: c.ficha.nome });
        abrirSessao({ id: c.ficha.id, nome: c.ficha.nome, perfil: c.ficha.perfil_declarado });
      })
      .catch(() => {
        // falha ao buscar o cliente: a tela segue com a carteira vazia
      });
    return () => ac.abort();
  }, [series, clienteId, abrirSessao]);
  // DEMO clientes (fim)

  const classes = useMemo(() => mapaClasses(perfis), [perfis]);
  let origemPerfil: OrigemPerfil = "proximo";
  let perfilRef: string | null = resposta?.perfil_proximo.id ?? null;
  if (perfilEscolhido) {
    perfilRef = perfilEscolhido;
    origemPerfil = "escolhido";
  } else if (clienteSessao?.perfil) {
    perfilRef = clienteSessao.perfil;
    origemPerfil = "cliente";
  }
  const regime = useMemo(
    () => (resposta && perfilRef ? regimeDoPerfil(resposta.alvos_perfis, perfilRef) : null),
    [resposta, perfilRef],
  );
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
          <NuvemChart
            resposta={resposta}
            selecionada={escolhida}
            aoEscolher={setEscolhida}
            regime={regime}
            origemPerfil={origemPerfil}
            aoMudarPerfil={setPerfilEscolhido}
          />
        </div>
      </>
    );
  }

  // barra da tela: a carteira gerada, o perfil em que ela age e o perfil de referência da nuvem
  const elos: Elo[] = [];
  if (resposta) {
    elos.push({ rotulo: "Vol · Sharpe", valor: pct(resposta.carteira_base.volatilidade, 2), detalhe: num(resposta.carteira_base.sharpe, 2) });
    const age = resposta.perfil_proximo.id;
    const ok = !perfilRef || age === perfilRef;
    elos.push({
      rotulo: "Age como",
      valor: age,
      detalhe: perfilRef ? (ok ? "= referência" : `≠ referência ${perfilRef}`) : undefined,
      estado: ok ? "ok" : "ruim",
    });
  }

  return (
    <Casca titulo="Monte Carlo" cheia>
      <div className="fx-tela-cheia">
        <BarraTela
          icone="2.2"
          titulo="Monte Carlo"
          subtitulo="Estresse de pesos e fronteira com piso"
          meio={
            /* DEMO clientes (início) */
            cliente && cliente.id === clienteId ? (
              <span className="fx-mudo">
                Carteira de {cliente.nome} (dados fictícios) ·{" "}
                <Link to={`/clientes/${cliente.id}`} className="link">
                  voltar ao cliente
                </Link>
              </span>
            ) : undefined
            /* DEMO clientes (fim) */
          }
          elos={elos}
        />
        <div className="mc-terminal">
          <Painel cod="CART" titulo="Carteira">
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
                aoAplicarSugerida={setPerfilEscolhido}
              />
            ) : (
              <p className="fx-nota">{erroInicial ? "Indisponível." : "Carregando…"}</p>
            )}
          </Painel>
          <Painel cod="NUVM" titulo="Nuvem e fronteira com piso">
            <div className="mc-nuvem">{grafico}</div>
          </Painel>
          <Painel cod="SEL" titulo="Carteira selecionada">
            <CarteiraSelecionada
              carteira={escolhida}
              informada={resposta?.carteira_base.pesos ?? null}
              classes={classes}
              regime={regime}
              alvos={resposta?.alvos_perfis ?? []}
            />
          </Painel>
        </div>
      </div>
    </Casca>
  );
}
