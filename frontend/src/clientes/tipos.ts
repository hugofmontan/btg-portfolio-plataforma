/**
 * DEMO clientes: contrato HTTP de /clientes (backend/demo_clientes/DESIGN.md §6 e §11).
 * Valores em decimal (0,12 = 12%), patrimônio em R$, datas em ISO.
 */

import type { ClasseBTGId, MonteCarloResposta } from "../types";

export interface AlertaResumo {
  id: string;
  titulo: string;
  /** "alta" pinta o selo com a cor de alerta; as demais, com a de aviso */
  severidade: string;
}

/** Alerta derivado por código (fora_do_perfil, desvio_classe, concentracao, moedas, longe_da_fronteira, liquidez). */
export interface Alerta extends AlertaResumo {
  /** texto com os números do alerta */
  detalhe: string;
}

/** Uma janela do retorno recente (tela 1.1): carteira e CDI desde `desde`; null sem histórico até lá. */
export interface JanelaRecente {
  id: "mes" | "m3" | "ano" | "m12" | "m24";
  nome: string;
  desde: string;
  carteira: number | null;
  cdi: number | null;
}

/** Retorno recente da carteira de hoje contra o CDI (GET /clientes, campo `recente`). */
export interface RecenteCliente {
  /** último pregão da base (ISO) */
  fim: string;
  janelas: JanelaRecente[];
  /** base 100 dos últimos 12 meses, para o gráfico da linha */
  doze_meses: { datas: string[]; carteira: number[]; cdi: number[] };
}

/** Linha da tela 1.1 Carteira de clientes (GET /clientes). */
export interface ClienteResumo {
  id: string;
  nome: string;
  idade: number;
  profissao: string;
  cidade: string;
  patrimonio_total: number;
  /** "P1".."P5", pela regra de suitability do grupo */
  perfil_declarado: string;
  /** perfil do BTG cuja vol. esperada é a mais próxima da vol. da carteira */
  perfil_carteira: string;
  alertas: AlertaResumo[];
  /** da ficha (cartões da aba Clientes) */
  horizonte_anos: number;
  /** ISO, "2021-08-16" */
  cliente_desde: string;
  /** nome completo do banker responsável */
  banker: string;
  recente: RecenteCliente;
}

export interface ListaClientes {
  clientes: ClienteResumo[];
  /** modelo da conversa, modelo auxiliar (resumo rolante, memória) e esforço de raciocínio; null sem chave */
  llm: { configurado: boolean; modelo: string | null; modelo_aux: string | null; reasoning: string | null };
}

/** Um item respondido de um dos eixos (DESIGN §4.1): a opção escolhida e os pontos (1–5). */
export interface ItemSuitability {
  id: string;
  nome: string;
  pergunta: string;
  opcao: string;
  pontos: number;
}

export interface EixoSuitability {
  itens: ItemSuitability[];
  /** "P1".."P5" */
  nivel: string;
  /** só na tolerância: nível do par mais arrojado aceito e o teto das reações */
  nivel_pares?: string;
  teto_reacoes?: string;
}

export interface Inconsistencia {
  /** perfil_declarado | eixos_distantes | liquidez_curta | horizonte_curto */
  id: string;
  texto: string;
}

export type EixoLimitante = "capacidade" | "tolerancia" | "ambos";

/** Bloco `suitability` da ficha: dois eixos, perfil = o menor, confirmado pelo banker (ou pelo gerador). */
export interface Suitability {
  regra: string;
  capacidade: EixoSuitability;
  tolerancia: EixoSuitability;
  perfil: string;
  eixo_limitante: EixoLimitante;
  inconsistencias: Inconsistencia[];
  /** ISO; null quando o bloco ainda não foi confirmado */
  confirmado_em: string | null;
  /** "banker" | "gerador" */
  confirmado_por: string | null;
}

export interface OpcaoItem {
  texto: string;
  pontos: number;
}

/** Item do questionário com as opções (GET /clientes/{id}/suitability). */
export interface ItemQuestionario {
  id: string;
  nome: string;
  eixo: "capacidade" | "tolerancia";
  pergunta: string;
  opcoes: OpcaoItem[];
}

/** Um lado de um par P_k × P_k+1: alvo do BTG e perda histórica da carteira-modelo (decimais). */
export interface LadoPar {
  id: string;
  nome: string;
  vol_esperada: number;
  alvo_cdi_mais: number;
  retorno_alvo: number;
  pior_12m: number;
  data_pior_12m: string;
  queda_maxima: number;
  retorno_historico: number;
  vol_historica: number;
}

export interface ParCarteiras {
  /** "P1-P2" … "P4-P5" */
  id: string;
  /** pontos do item `pares` quando este par é o mais arrojado aceito */
  pontos: number;
  opcao: string;
  de: LadoPar;
  para: LadoPar;
}

/** GET /clientes/{id}/suitability */
export interface EstadoSuitability {
  suitability: Suitability | null;
  perfil_declarado: string;
  itens: ItemQuestionario[];
  pares: ParCarteiras[];
  fonte_pares: string;
}

/** Proposta de resposta de um item (POST /clientes/{id}/suitability/extrair). */
export interface PropostaItem {
  pontos: number;
  opcao: string;
  /** "ficha": item objetivo derivado da ficha; "notas": proposto pelo modelo auxiliar */
  origem: "ficha" | "notas";
  evidencia: { trecho: string; nota: string | null };
  confianca: number | null;
}

export interface ItemExtraido extends ItemQuestionario {
  proposta: PropostaItem | null;
}

export interface Extracao {
  itens: ItemExtraido[];
  pares: ParCarteiras[];
  fonte_pares: string;
  aviso: string | null;
}

/** POST /clientes/{id}/suitability */
export interface ConfirmacaoSuitability extends EstadoSuitability {
  nota: Anotacao;
}

/** Linha de GET /acompanhamento (DESIGN §12). */
export interface LinhaAcompanhamento {
  id: string;
  nome: string;
  perfil_declarado: string;
  perfil_carteira: string;
  banker: string;
  idade: number;
  profissao: string;
  cidade: string;
  alertas: Alerta[];
  /** "alta" | "media" | "baixa" | "nenhuma" */
  severidade_maxima: string;
  ultima_nota: EntradaIndiceCurta | null;
  notas_por_tipo: Record<string, number>;
  total_notas: number;
  /** da mais antiga à mais nova */
  indice: EntradaIndiceCurta[];
}

export interface EntradaIndiceCurta {
  id: string;
  data: string;
  tipo: string;
  titulo: string;
}

export interface Acompanhamento {
  clientes: LinhaAcompanhamento[];
}

/** ficha.json do cliente (DESIGN §4.3). */
export interface Ficha {
  id: string;
  nome: string;
  idade: number;
  profissao: string;
  cidade: string;
  familia: string;
  patrimonio_total: number;
  patrimonio_investido_btg: number;
  horizonte_anos: number;
  liquidez: { necessidade: string; prazo_meses: number; valor: number };
  objetivos: string[];
  restricoes: string[];
  suitability: Suitability;
  perfil_declarado: string;
  /** série simulável → peso decimal, somando 1 */
  carteira: Record<string, number>;
  banker: string;
  cliente_desde: string;
  /** só no ficha.json: GET /clientes/{id} o remove (o problema é para a demo, não para a tela nem a LLM) */
  problema_plantado?: string;
}

/** Registro do gerador (nota com origem "gerador"), no formato antigo do histórico. */
export interface RegistroHistorico {
  arquivo: string;
  data: string;
  titulo: string;
  texto: string;
}

/** Tipos de nota da KB (DESIGN §10). */
export type TipoNota = "objetivo" | "restricao" | "evento" | "reuniao" | "decisao" | "anotacao";

/** Nota aprovada pelo banker (origem "chat": proposta pelo assistente e confirmada na tela). */
export interface Anotacao {
  id: string;
  tipo: TipoNota;
  data: string;
  titulo: string;
  texto: string;
  origem: string;
}

/** Linha de indice.json: o que vai no cabeçalho do prompt (o texto da nota só por ferramenta). */
export interface EntradaIndice {
  id: string;
  tipo: TipoNota;
  data: string;
  titulo: string;
  resumo: string;
}

/** Perfil declarado do BTG, com as classes do PDF e as classes mapeadas nas séries da base. */
export interface PerfilBTGCliente {
  id: string;
  nome: string;
  /** classes do PDF do BTG (decimais) */
  classes: Record<ClasseBTGId, number>;
  /** classes da carteira-modelo nas séries da base (Retorno absoluto vai para o CDI) */
  classes_na_base: Record<ClasseBTGId, number>;
  target_cdi_mais: number;
  vol_esperada: number;
  pesos: Record<string, number>;
}

/** Resumo do motor para a carteira do cliente (n = 2000, semente = 42). */
export interface ContextoCliente {
  carteira_base: MonteCarloResposta["carteira_base"];
  perfil_proximo: MonteCarloResposta["perfil_proximo"];
  classes_da_carteira: Record<ClasseBTGId, number>;
  perfil_btg: PerfilBTGCliente;
  /** carteira − perfil mapeado na base, por classe (decimais) */
  desvio_classes: Record<ClasseBTGId, number>;
  comparacao_fronteira: MonteCarloResposta["comparacao_fronteira"];
  /** percentis e frações do estresse */
  estresse: Pick<MonteCarloResposta["estresse"], "percentis" | "frac_sharpe_maior" | "frac_domina">;
  leitura: string;
  janela: MonteCarloResposta["janela"];
  rf: number;
}

/** GET /clientes/{id} */
export interface ClienteDetalhe {
  ficha: Ficha;
  historico: RegistroHistorico[];
  anotacoes: Anotacao[];
  /** índice das notas (indice.json) */
  indice: EntradaIndice[];
  /** memoria.md: fatos consolidados, reescrita só quando o banker aprova uma nota ("" sem memória) */
  memoria: string;
  contexto: ContextoCliente;
  alertas: Alerta[];
}

/** Carteira simulada pelo motor a pedido do assistente (ferramenta simular_carteira). */
export interface Simulacao {
  pesos: Record<string, number>;
  carteira_base: MonteCarloResposta["carteira_base"];
  perfil_proximo: MonteCarloResposta["perfil_proximo"];
  classes_da_carteira: Record<ClasseBTGId, number>;
  comparacao_fronteira: MonteCarloResposta["comparacao_fronteira"];
  /** simulada − atual (decimais) */
  diferenca: { retorno: number; volatilidade: number; sharpe: number | null };
}

/** Nota proposta pelo assistente (ferramenta propor_nota); só é gravada quando o banker clica em Salvar. */
export interface NotaProposta {
  titulo: string;
  texto: string;
  tipo: TipoNota;
}

/** Tokens do turno: todas as chamadas à OpenAI que a resposta exigiu (ferramentas e resumo rolante incluídos). */
export interface UsoChat {
  chamadas: number;
  tokens_entrada: number;
  /** parte de tokens_entrada servida pelo cache de prompt da OpenAI */
  tokens_cache: number;
  tokens_saida: number;
  modelo: string;
}

/** POST /clientes/{id}/chat */
export interface RespostaChat {
  resposta: string;
  simulacoes: Simulacao[];
  nota_proposta: NotaProposta | null;
  /** percentuais da resposta que não existem no contexto nem nas simulações */
  numeros_sem_fonte: string[];
  origem: "openai" | "ensaio";
  modelo: string | null;
  /** id da conversa: vai de volta no próximo pedido para encadear o previous_response_id */
  conversa_id: string | null;
  /** null quando a resposta veio do ensaio */
  uso: UsoChat | null;
}

export type PapelChat = "banker" | "assistente";

export interface MensagemChat {
  papel: PapelChat;
  texto: string;
  /** resposta completa do assistente (simulações, nota proposta, verificação, uso) */
  extra?: RespostaChat;
}

// ------------------------------------------------------- performance da carteira (03/12/2026)

export interface SerieTempo {
  datas: string[];
  valores: number[];
}

export interface MetricasPerformance {
  retorno_acumulado: number;
  retorno_anualizado: number;
  volatilidade: number;
  sharpe: number | null;
  queda_maxima: number;
  /** null quando o período não passa de 12 meses */
  pior_12m: number | null;
  melhor_12m: number | null;
  pregoes: number;
}

export type LinhaPerformanceId = "carteira" | "sugerida" | "perfil" | "cdi" | "ibov";

export interface LinhaPerformance {
  id: LinhaPerformanceId;
  nome: string;
  metricas: MetricasPerformance;
  base100: SerieTempo;
  /** só na carteira: queda desde o pico, em % (≤ 0) */
  queda?: SerieTempo;
}

export interface PeriodoPerformance {
  id: string;
  nome: string;
  inicio: string;
  fim: string;
  linhas: LinhaPerformance[];
}

export interface AnoPerformance {
  ano: number;
  parcial: boolean;
  carteira: number;
  sugerida?: number;
  perfil: number;
  cdi: number;
}

export interface ContribuicaoAtivo {
  ativo: string;
  classe: ClasseBTGId;
  peso: number;
  retorno_anualizado: number;
  volatilidade: number;
  contribuicao: number;
}

/** Sugerida do perfil declarado (montecarlo.sugeridas): a nuvem de estresse dela cabe no regime do perfil. */
export interface SugeridaCliente {
  perfil: string;
  pesos: Record<string, number>;
  classes: Partial<Record<ClasseBTGId, number>>;
  fracao_no_regime: number;
}

/** Painel de risco: vol de 12 meses contra a faixa do perfil e queda desde o pico (séries em %). */
export interface RiscoPerformance {
  /** faixa de volatilidade do perfil (decimais); sup null no último perfil */
  regime: { inf: number; sup: number | null };
  alvo: { vol: number; retorno: number };
  vol12: Partial<Record<"carteira" | "sugerida" | "perfil", SerieTempo>>;
  queda: Partial<Record<"carteira" | "sugerida", SerieTempo>>;
}

export interface PerformanceCliente {
  metodo: string;
  janela: { inicio: string; fim: string };
  perfil: string;
  sugerida: SugeridaCliente | null;
  periodos: PeriodoPerformance[];
  anos: AnoPerformance[];
  contribuicao: ContribuicaoAtivo[];
  risco: RiscoPerformance;
}

/** GET /clientes/{id}/notas/{nota}: a nota inteira da KB. */
export interface NotaKB {
  id: string;
  tipo: TipoNota;
  data: string;
  titulo: string;
  resumo: string;
  origem: "gerador" | "banker" | "chat";
  texto: string;
}
