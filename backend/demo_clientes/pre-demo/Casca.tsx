import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink } from "react-router-dom";
import { api } from "../api";
import { data } from "../format";
import type { Janela } from "../types";

// Abas da plataforma. As áreas Cliente e Acompanhamento do Escopo entram aqui quando
// existirem (Sprints 4 e 5); nesta sprint só a área Carteira tem telas.
const ABAS = [
  { rotulo: "Performance dos ativos", para: "/carteira/performance" },
  { rotulo: "Monte Carlo", para: "/carteira/monte-carlo" },
];

const LOGO = `${import.meta.env.BASE_URL}logo-btg.png`;

interface Props {
  titulo: string;
  subtitulo?: string;
  children: ReactNode;
}

export function Casca({ titulo, subtitulo, children }: Props) {
  // A janela de análise vem da API (derivada da completude dos dados), nunca de texto fixo.
  const [janela, setJanela] = useState<Janela | null>(null);
  useEffect(() => {
    const ac = new AbortController();
    api.janela(ac.signal).then(setJanela).catch(() => setJanela(null));
    return () => ac.abort();
  }, []);

  return (
    <div className="casca">
      <header className="topo">
        <Link to="/carteira/monte-carlo" className="marca" aria-label="BTG Pactual · Portfolio">
          <img src={LOGO} alt="BTG Pactual" className="marca-logo" />
          <span className="marca-produto">Portfolio</span>
        </Link>

        <nav className="abas" aria-label="Navegação principal">
          {ABAS.map((aba) => (
            <NavLink
              key={aba.para}
              to={aba.para}
              className={({ isActive }) => `aba${isActive ? " ativa" : ""}`}
            >
              {aba.rotulo}
            </NavLink>
          ))}
        </nav>
      </header>

      <main className="conteudo">
        <div className="pagina-cabecalho">
          <h1>{titulo}</h1>
          {subtitulo && <p>{subtitulo}</p>}
        </div>
        <div className="pagina-corpo">{children}</div>
        <footer className="rodape">
          Dados: Base Dados Inteli (Bloomberg) · pregões da B3
          {janela
            ? ` · janela de dados completos ${data(janela.inicio)}–${data(janela.fim)} (${janela.ativos.length} séries simuláveis)`
            : ""}
        </footer>
      </main>
    </div>
  );
}
