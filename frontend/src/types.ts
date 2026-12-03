export type Papel = "classe" | "classe_e_rf" | "fia" | "referencia";

export interface Alerta {
  code: string;
  message: string;
  details: Record<string, unknown> | null;
}

export interface Serie {
  nome: string;
  ticker: string;
  papel: Papel;
  /** false para séries que só aparecem na performance (hoje nenhuma: as 12 entram na simulação). */
  simulavel: boolean;
  primeiro_pregao: string;
  ultimo_pregao: string;
  ultimo_valor_novo: string;
}

/** Janela de dados completos das séries simuláveis, derivada da base (GET /janela). */
export interface Janela {
  inicio: string;
  fim: string;
  ativos: string[];
}

/** Classes de ativo do BTG Portfolio Solutions (Multiclasses nov/2026). */
export type ClasseBTGId =
  | "pos_fixado"
  | "inflacao"
  | "pre_fixado"
  | "moedas"
  | "retorno_absoluto"
  | "renda_variavel";

export interface ClasseBTG {
  id: ClasseBTGId;
  nome: string;
}

/** Classe e sub-bucket de cada série da base (GET /perfis → series). */
export interface SerieClasseBTG {
  serie: string;
  classe: ClasseBTGId;
  sub_bucket: string;
  simulavel: boolean;
}

/** Carteira-modelo do BTG (P1..P5): alvo de volatilidade, retorno e pesos por série simulável. */
export interface PerfilBTG {
  /** "P1".."P5" */
  id: string;
  /** "Perfil 1".."Perfil 5" */
  nome: string;
  /** retorno-alvo acima do CDI, em decimal (0,02 = CDI + 2 p.p.) */
  target_cdi_mais: number;
  /** volatilidade esperada, em decimal */
  vol_esperada: number;
  classes: Record<ClasseBTGId, number>;
  sub_buckets: Record<string, number>;
  /** pesos sobre as séries simuláveis, decimais somando 1 */
  pesos: Record<string, number>;
}

/** Ponto-alvo de um perfil no gráfico: x = vol. esperada, y = CDI (rf) + target. */
export interface AlvoPerfil {
  id: string;
  nome: string;
  volatilidade: number;
  retorno: number;
  target_cdi_mais: number;
}

/** Carteira sugerida para um perfil: a nuvem de estresse dela cabe no regime de vol do perfil. */
export interface CarteiraSugerida {
  perfil: string;
  /** pesos em decimal, somando 1 */
  pesos: Record<string, number>;
  retorno: number;
  volatilidade: number;
  sharpe: number;
  /** fração da nuvem do motor (±5 p.p., piso 10%) dentro do regime do perfil */
  fracao_no_regime: number;
}

/** GET /correlacao: correlação dos retornos diários das séries simuláveis (a mesma Σ do motor). */
export interface CorrelacaoResposta {
  ativos: string[];
  matriz: number[][];
  janela: { inicio: string; fim: string };
}

export interface PerfisResposta {
  classes: ClasseBTG[];
  series: SerieClasseBTG[];
  perfis: PerfilBTG[];
  alvos: AlvoPerfil[];
  rf: number;
  fonte: string;
  /** ausente em backend antigo; `carteiras` vazio quando o arquivo não foi gerado */
  sugeridas?: { metodo?: string; carteiras: CarteiraSugerida[] };
}

/** Carteira informada pelo gestor (pesos em decimal, somando 1) e parâmetros do estresse. */
export interface MonteCarloPedido {
  pesos: Record<string, number>;
  /** desvio de cada peso, em decimal (0,05 = ±5 p.p.) */
  amplitude: number;
  /** piso por ativo selecionado (peso > 0) na fronteira e na nuvem, em decimal (0 = sem piso) */
  peso_minimo: number;
  n: number;
  semente: number | null;
}

export interface Percentis3 {
  p5: number;
  p50: number;
  p95: number;
}

export interface AtivoIsolado {
  ativo: string;
  papel: Papel;
  retorno: number;
  volatilidade: number;
  sharpe: number | null;
}

/** Ponto ótimo da fronteira de Markowitz (pesos em decimal, por ativo com peso > 0 na informada). */
export interface PontoMarkowitz {
  retorno: number;
  volatilidade: number;
  sharpe: number | null;
  pesos: Record<string, number>;
}

export interface MonteCarloResposta {
  /**
   * Fronteira de Markowitz (SLSQP, Otimizador do grupo) sobre os ativos com peso > 0,
   * 50 pontos em ordem crescente de volatilidade. `null` com um só ativo.
   */
  fronteira: {
    /** piso efetivo por ativo com peso (decimal): min(peso_minimo, peso informado) */
    pisos: Record<string, number>;
    retorno: number[];
    volatilidade: number[];
    sharpe: (number | null)[];
    pesos: Record<string, number[]>;
  } | null;
  variancia_minima: PontoMarkowitz | null;
  maximo_sharpe: PontoMarkowitz | null;
  /** Distância da informada até a fronteira (decimais); `null` quando fora do alcance dela. */
  comparacao_fronteira: {
    retorno_fronteira_mesmo_risco: number | null;
    ganho_retorno_mesmo_risco: number | null;
    vol_fronteira_mesmo_retorno: number | null;
    reducao_vol_mesmo_retorno: number | null;
  } | null;
  /** Janela de dados completos usada para μ e Σ (datas ISO). */
  janela: { inicio: string; fim: string };
  ativos: string[];
  rf: number;
  parametros: { n: number; amplitude: number; semente: number | null; peso_minimo: number };
  carteira_base: {
    retorno: number;
    volatilidade: number;
    sharpe: number | null;
    pesos: Record<string, number>;
  };
  estresse: {
    percentis: { retorno: Percentis3; volatilidade: Percentis3; sharpe: Percentis3 };
    frac_sharpe_maior: number;
    frac_domina: number;
    /** fração dos pesos truncados em zero pelo ruído (sempre 0 com piso ligado) */
    frac_pesos_zerados: number;
    /** fração dos pesos (entre os ativos com piso) que ficaram exatamente no piso (0 sem piso) */
    frac_pesos_no_piso: number;
    desvio_medio_pesos: number;
    media_pesos: Record<string, number>;
  };
  nuvem: {
    retorno: number[];
    volatilidade: number[];
    sharpe: (number | null)[];
    pesos: Record<string, number[]>;
  };
  /** `faixa`: número da faixa de volatilidade; salto > 2 entre vizinhos = faixas vazias (linha quebra) */
  borda: { volatilidade: number[]; retorno: number[]; indice: number[]; faixa: number[] };
  melhor_sorteada: {
    indice: number;
    retorno: number;
    volatilidade: number;
    sharpe: number;
    pesos: Record<string, number>;
  };
  limiar_destaque: number;
  ativos_isolados: AtivoIsolado[];
  /** Perfil do BTG cuja volatilidade esperada é a mais próxima da volatilidade da informada. */
  perfil_proximo: { id: string; nome: string; vol_esperada: number; target_cdi_mais: number };
  /** Soma dos pesos informados por classe do BTG (decimais). */
  classes_da_carteira: Record<ClasseBTGId, number>;
  /** Os 5 pontos-alvo dos perfis do BTG (x = vol. esperada, y = CDI + target). */
  alvos_perfis: AlvoPerfil[];
  diagnostico: {
    pregoes: number;
    primeiro_retorno: string;
    ultimo_retorno: string;
    condicao: number;
    alertas: Alerta[];
    alertas_s2: string[];
  };
  leitura: string;
  tempo_ms: number;
}

export interface MetricaSerie {
  serie: string;
  papel: Papel;
  inicio_efetivo: string;
  fim: string;
  n_retornos: number;
  retorno_acumulado: number;
  retorno_anualizado: number;
  volatilidade: number;
  sharpe: number | null;
  drawdown_maximo: number;
  ultimo_valor_novo: string;
  historico_parcial: boolean;
}

export interface PerformanceResposta {
  inicio: string | null;
  fim: string | null;
  metricas: MetricaSerie[];
  base100: Record<string, { datas: string[]; valores: number[] }>;
}

/** Carteira mostrada na coluna "Carteira selecionada": um ponto da nuvem/fronteira, a melhor variação ou a informada. */
export interface CarteiraEscolhida {
  /** identifica o ponto clicado (destaque no gráfico) */
  chave: string;
  /** ex.: "Variação nº 1.234", "Fronteira: ponto nº 12", "Máximo Sharpe (Markowitz)" ou "Carteira informada" */
  rotulo: string;
  retorno: number;
  volatilidade: number;
  sharpe: number | null;
  /** pesos em decimal, por ativo */
  pesos: Record<string, number>;
}
