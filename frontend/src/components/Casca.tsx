import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { api } from "../api";
import { data } from "../format";
import type { Janela } from "../types";
// DEMO clientes (início)
import { useSessao } from "../clientes/sessao";
// DEMO clientes (fim)

interface SubAba {
  rotulo: string;
  para: string;
  /** ativa também nas rotas abaixo dela (ex.: a ficha e a aba Agente do cliente) */
  prefixo?: boolean;
}

interface Area {
  rotulo: string;
  para: string;
  prefixo: string;
  sub: SubAba[];
}

// Áreas da plataforma na barra superior (Acompanhamento saiu em 03/12/2026) e as telas de cada uma na sub-navegação
// (protótipo de alta fidelidade no Figma, dez/2026).
function areas(clienteId: string | null): Area[] {
  return [
    // DEMO clientes (início)
    {
      rotulo: "Clientes",
      para: "/clientes",
      prefixo: "/clientes",
      sub: [
        { rotulo: "1.1 Carteira de clientes", para: "/clientes" },
        ...(clienteId ? [{ rotulo: "1.2 Ficha do cliente", para: `/clientes/${clienteId}`, prefixo: true }] : []),
      ],
    },
    // DEMO clientes (fim)
    {
      rotulo: "Simulação carteiras",
      para: "/carteira/monte-carlo",
      prefixo: "/carteira",
      sub: [
        { rotulo: "2.1 Mercado", para: "/carteira/performance" },
        { rotulo: "2.2 Monte Carlo (estresse)", para: "/carteira/monte-carlo" },
      ],
    },
  ];
}

const LOGO = `${import.meta.env.BASE_URL}logo-btg.png`;

interface Props {
  titulo: string;
  subtitulo?: string;
  /**
   * Tela cheia (ficha do cliente): o conteúdo ocupa a altura que sobra entre a sub-navegação e o rodapé,
   * sem título de página; o título vira só o nome acessível da área principal.
   */
  cheia?: boolean;
  children: ReactNode;
}

export function Casca({ titulo, subtitulo, cheia = false, children }: Props) {
  // A janela de análise vem da API (derivada da completude dos dados), nunca de texto fixo.
  const [janela, setJanela] = useState<Janela | null>(null);
  useEffect(() => {
    const ac = new AbortController();
    api.janela(ac.signal).then(setJanela).catch(() => setJanela(null));
    return () => ac.abort();
  }, []);

  const { pathname } = useLocation();
  // DEMO clientes (início)
  const { cliente } = useSessao();
  // DEMO clientes (fim)
  const lista = areas(cliente?.id ?? null);
  const atual = lista.find((a) => pathname.startsWith(a.prefixo)) ?? null;

  return (
    <div className={`casca${cheia ? " casca-cheia" : ""}`}>
      <header className="topo">
        <Link to="/carteira/monte-carlo" className="marca" aria-label="BTG Pactual · Portfolio">
          <img src={LOGO} alt="BTG Pactual" className="marca-logo" />
          <span className="marca-produto">Portfolio</span>
        </Link>

        <nav className="abas" aria-label="Áreas da plataforma">
          {lista.map((a) => (
            <Link
              key={a.prefixo}
              to={a.para}
              className={`aba${a === atual ? " ativa" : ""}`}
              aria-current={a === atual ? "page" : undefined}
            >
              {a.rotulo}
            </Link>
          ))}
        </nav>
      </header>

      <div className="subnav">
        {atual && (
          <nav className="subabas" aria-label={`Telas de ${atual.rotulo.replace(/^\d+\.\s*/, "")}`}>
            {atual.sub.map((s) => (
              <NavLink key={s.para} to={s.para} end={!s.prefixo} className={({ isActive }) => `subaba${isActive ? " ativa" : ""}`}>
                {s.rotulo}
              </NavLink>
            ))}
          </nav>
        )}
        {/* DEMO clientes (início) */}
        {cliente && (
          <Link to={`/clientes/${cliente.id}`} className="selo-tag subnav-cliente" title="Abrir a ficha do cliente">
            Cliente em sessão: {cliente.nome} · {cliente.perfil}
          </Link>
        )}
        {/* DEMO clientes (fim) */}
      </div>

      {cheia ? (
        <main className="conteudo-cheio" aria-label={titulo}>
          {children}
        </main>
      ) : (
        <main className="conteudo">
          <div className="pagina-cabecalho">
            <h1>{titulo}</h1>
            {subtitulo && <p>{subtitulo}</p>}
          </div>
          <div className="pagina-corpo">{children}</div>
        </main>
      )}

      <footer className="rodape">
        <p>
          Dados: Base Dados Inteli (Bloomberg) · pregões da B3
          {janela
            ? ` · janela de dados completos ${data(janela.inicio)}–${data(janela.fim)} (${janela.ativos.length} séries simuláveis)`
            : ""}
        </p>
        <p className="rodape-escopo">Projeto acadêmico · sem execução de ordens nem recomendação regulada</p>
      </footer>
    </div>
  );
}
