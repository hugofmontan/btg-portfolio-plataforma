import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

/** Cliente que o banker abriu por último: aparece no selo da sub-navegação e alimenta o assistente. */
export interface ClienteEmSessao {
  id: string;
  nome: string;
  /** perfil declarado, "P1"…"P5" */
  perfil: string;
}

interface Sessao {
  cliente: ClienteEmSessao | null;
  abrir: (c: ClienteEmSessao) => void;
  /** sobe quando o assistente grava uma nota: a página do cliente recarrega */
  versao: number;
  avisarMudanca: () => void;
}

const CHAVE = "btg.clienteEmSessao";

// sessionStorage pode faltar (aba privada, bloqueio): sem ele a sessão vale só até recarregar
function ler(): ClienteEmSessao | null {
  try {
    const bruto = sessionStorage.getItem(CHAVE);
    return bruto ? (JSON.parse(bruto) as ClienteEmSessao) : null;
  } catch {
    return null;
  }
}

function gravar(c: ClienteEmSessao) {
  try {
    sessionStorage.setItem(CHAVE, JSON.stringify(c));
  } catch {
    // segue só em memória
  }
}

const Contexto = createContext<Sessao>({
  cliente: null,
  abrir: () => {},
  versao: 0,
  avisarMudanca: () => {},
});

export function SessaoProvider({ children }: { children: ReactNode }) {
  const [cliente, setCliente] = useState<ClienteEmSessao | null>(ler);
  const [versao, setVersao] = useState(0);

  const abrir = useCallback((c: ClienteEmSessao) => {
    setCliente((ant) => (ant?.id === c.id && ant.nome === c.nome && ant.perfil === c.perfil ? ant : c));
    gravar(c);
  }, []);
  const avisarMudanca = useCallback(() => setVersao((v) => v + 1), []);

  const valor = useMemo(() => ({ cliente, abrir, versao, avisarMudanca }), [cliente, abrir, versao, avisarMudanca]);
  return <Contexto.Provider value={valor}>{children}</Contexto.Provider>;
}

export function useSessao(): Sessao {
  return useContext(Contexto);
}
