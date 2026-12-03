/** DEMO clientes: as 3 sugestões de pergunta do assistente, montadas a partir dos alertas. */

import type { Alerta, ClienteDetalhe } from "./tipos";

/**
 * Ordem para escolher o alerta das sugestões: causa antes de sintoma. Concentração e dólar são
 * posições que explicam o risco fora do perfil e o desvio de classe; o desvio de classe acompanha
 * quase todo desvio da carteira-modelo; o desvio da carteira ótima da CAL (26/11) dispara para todo
 * cliente e fica por último. O backend emite os alertas noutra ordem fixa (contexto.alertas), que segue
 * valendo na lista do Resumo.
 */
const PRIORIDADE = ["concentracao", "moedas", "fora_do_perfil", "liquidez", "longe_da_fronteira", "desvio_classe"];

function prioridade(id: string): number {
  const i = PRIORIDADE.indexOf(id);
  return i === -1 ? PRIORIDADE.length : i; // id desconhecido vai para o fim
}

/** O alerta que as sugestões 1 e 2 exploram; no empate, vale a ordem do backend. */
export function alertaPrincipal(alertas: Alerta[]): Alerta | undefined {
  let melhor: Alerta | undefined;
  for (const a of alertas) {
    if (!melhor || prioridade(a.id) < prioridade(melhor.id)) melhor = a;
  }
  return melhor;
}

/** Pergunta "E se…" coerente com o alerta principal; o motor simula e os números vêm dele. */
function perguntaESe(cliente: ClienteDetalhe): string {
  const alerta = alertaPrincipal(cliente.alertas);
  switch (alerta?.id) {
    case "concentracao": {
      const maior = Object.entries(cliente.ficha.carteira)
        .filter(([serie]) => serie !== "CDI")
        .sort((a, b) => b[1] - a[1])[0];
      if (maior) return `E se reduzirmos ${maior[0]} para 20%, levando a diferença para o CDI?`;
      break;
    }
    case "moedas":
      return "E se zerarmos o dólar (BRL), levando o peso para o CDI?";
    case "longe_da_fronteira":
      return "E se usarmos os pesos de máximo Sharpe da fronteira?";
    case "liquidez":
      return "E se aumentarmos o CDI para cobrir a necessidade de liquidez?";
    case "desvio_classe":
      return `E se aproximarmos as classes da carteira do perfil ${cliente.ficha.perfil_declarado}?`;
  }
  return "E se reduzirmos a renda variável à metade?";
}

export function sugestoesDe(cliente: ClienteDetalhe): string[] {
  const alerta = alertaPrincipal(cliente.alertas);
  return [
    alerta
      ? `Como explico ao cliente o alerta "${alerta.titulo}"?`
      : "Como explico ao cliente a carteira atual dele?",
    perguntaESe(cliente),
    "Anote que o cliente quer revisar a carteira em 3 meses.",
  ];
}
