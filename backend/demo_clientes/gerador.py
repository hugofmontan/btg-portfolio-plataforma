"""Gerador dos 5 clientes fictícios da demo, um por perfil (DESIGN §4.2 e §4.3).

Cada cliente nasce de uma semente: dados pessoais, as respostas subjetivas da suitability em dois eixos
(DESIGN §4.1: os itens objetivos saem da própria ficha), os eixos e as inconsistências que a regra tem de
devolver, um ajuste proposital sobre a carteira-modelo do perfil declarado e o alerta que esse ajuste tem de
disparar. O gerador monta a ficha, confere a suitability e os alertas esperados e só então grava a KB de
todos: `dados/<id>/ficha.json`, 3 notas tipadas em `notas/` (mesmo construtor da migração, `kb.notas_de_registros`),
`indice.json` e `memoria.md`. Carlos e Rafael vêm das personas da Sprint 1; Marina, Bruno e Patrícia são novos.

Uso, a partir de `backend/`::

    .venv\\Scripts\\python.exe -m demo_clientes.gerador [--narrativa] [--manter-narradas] [--llm-aux]

Sem `--narrativa`, as notas saem do template (sem rede). Com `--narrativa`, a LLM da demo reescreve cada
registro; resposta vazia, com percentual ou com número que não está na ficha cai no template (o problema
plantado e os textos das opções de suitability não contam como ficha). `--manter-narradas` preserva as notas
`ligacao` e `evento-de-vida` que já existem (narradas em 19/11) e reescreve só a `reuniao-de-suitability`, cujo
texto descreve o bloco de suitability. `--llm-aux` usa o modelo auxiliar nos resumos das notas e na memória.
Tudo é determinístico: nenhuma data depende de "hoje".
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
import re
import sys
from pathlib import Path

from montecarlo.dados import SIMULAVEIS

from demo_clientes import contexto, kb, memoria, suitability
from demo_clientes.kb import RAIZ_DADOS

_log = logging.getLogger(__name__)

# Campos da semente que vão para a ficha como estão (DESIGN §4.3), nesta ordem.
_CAMPOS_PESSOAIS = (
    "id", "nome", "idade", "profissao", "cidade", "familia", "patrimonio_total", "patrimonio_investido_btg",
    "horizonte_anos", "liquidez", "objetivos", "restricoes",
)
# A nota do gerador cujo texto descreve a suitability: é reescrita mesmo com `manter_narradas`.
SLUG_REUNIAO = "reuniao-de-suitability"

# Ajustes medidos em 19/11/2026 com o contexto do motor (n=2000, semente 42, piso de 10%); ver o
# relatório da Task 2. A carteira de cada cliente é a carteira-modelo do perfil declarado + `ajuste`.
# Revisão 26/11/2026 (base de 12 séries): as carteiras-modelo passaram a ter IDA DI, IDA IPCA e IHFA
# (crédito e Retorno absoluto com série própria) e menos CDI; os ajustes de Marina, Bruno e Rafael
# foram remedidos para manter o problema plantado e os alertas esperados de cada um.
SEMENTES: list[dict] = [
    {
        "id": "carlos-almeida",
        "nome": "Carlos Almeida",
        "idade": 64,
        "profissao": "Empresário aposentado (vendeu a empresa familiar)",
        "cidade": "Porto Alegre (RS)",
        "familia": "Casado, três filhos adultos e dois netos",
        "patrimonio_total": 25_000_000,
        "patrimonio_investido_btg": 20_000_000,
        "horizonte_anos": 5,
        "liquidez": {"necessidade": "reserva para impostos e custos da sucessão", "prazo_meses": 60, "valor": 3_000_000},
        "objetivos": [
            "Preservar o capital e o poder de compra",
            "Ter renda recorrente e previsível",
            "Planejar a sucessão e a herança com segurança",
        ],
        "restricoes": [
            "Confirmação do banker antes de qualquer mudança na carteira",
            "Prefere linguagem simples, reuniões presenciais e relatórios impressos",
        ],
        # Vive da renda da carteira; venderia tudo em qualquer queda; nunca investiu em bolsa; não troca o P1 pelo P2.
        "suitability": {"dependencia_renda": 1, "queda_10": 1, "queda_20": 1, "experiencia": 1, "pares": 1},
        "eixos_esperados": ("P2", "P1"),
        "inconsistencias_esperadas": [],
        "perfil_declarado": "P1",
        "ajuste": {"IBOV": +0.20, "CDI": -0.20},
        "alerta_esperado": ["fora_do_perfil", "desvio_classe"],
        "banker": "Ricardo Lacerda",
        "cliente_desde": "2021-08-16",
        "problema_plantado": "Risco acima do perfil: 20% em IBOV numa carteira P1 leva a volatilidade para a faixa de outro perfil.",
        "historico": {
            "reuniao": {
                "data": "2025-09-15",
                "nota": "Carlos reforçou que não quer perder o que construiu e que prefere decidir pessoalmente, "
                        "com o relatório impresso em mãos. Comentou que tira da carteira a renda da família e que "
                        "pode ajudar os filhos na compra de imóveis no próximo ano.",
            },
            "ligacao": {
                "data": "2026-04-08",
                "titulo": "Ligação: pedido para investir em bolsa",
                "texto": "Carlos ligou depois de um almoço com um amigo que ganhou dinheiro com ações. Pediu para "
                         "tirar uma parte do CDI e colocar num fundo de índice da bolsa brasileira. O banker lembrou "
                         "que o perfil dele é conservador e que a bolsa oscila bastante; Carlos confirmou o pedido e "
                         "a aplicação foi feita. Ficou combinado rever a posição na próxima reunião.",
            },
            "evento": {
                "data": "2026-10-02",
                "titulo": "Evento de vida: planejamento da sucessão",
                "texto": "Carlos e a esposa decidiram organizar a sucessão: estudam com o advogado da família uma "
                         "doação em vida aos filhos e a criação de uma holding. Ele pediu que a reserva para os "
                         "impostos e custos da sucessão fique em aplicações seguras.",
            },
        },
    },
    {
        "id": "marina-teles",
        "nome": "Marina Teles",
        "idade": 47,
        "profissao": "Médica cardiologista, sócia de uma clínica",
        "cidade": "Recife (PE)",
        "familia": "Divorciada, dois filhos adolescentes",
        "patrimonio_total": 12_000_000,
        "patrimonio_investido_btg": 10_000_000,
        "horizonte_anos": 10,
        "liquidez": {"necessidade": "reforma e equipamentos da clínica", "prazo_meses": 10, "valor": 1_200_000},
        "objetivos": [
            "Ganhar acima da inflação sem grandes oscilações",
            "Custear a faculdade dos filhos",
            "Complementar a aposentadoria",
        ],
        "restricoes": [
            "Pouco tempo para acompanhar o mercado",
            "Prefere produtos que entende",
        ],
        # Renda vem da clínica; reduziria a posição numa queda; pouca experiência, por fundos; aceita o P2, não o P3.
        "suitability": {"dependencia_renda": 5, "queda_10": 2, "queda_20": 2, "experiencia": 2, "pares": 2},
        "eixos_esperados": ("P3", "P2"),
        "inconsistencias_esperadas": [],
        "perfil_declarado": "P2",
        # Dentro das classes do P2 (desvio de 4,5 p.p.) e na volatilidade do P2 (3,2%), mas com o
        # crédito privado (IDA DI, IDA IPCA) trocado por CDI e IMA-B, menos IHFA e menos bolsa,
        # inclusive a americana (S&P BRL, a de melhor Sharpe): a fronteira rende 1 p.p. a mais.
        "ajuste": {
            "CDI": +0.295, "IDA DI": -0.25, "IDA IPCA": -0.20, "IMA-B": +0.30, "IMA-B5": -0.03, "IMA-B5+": -0.025,
            "IHFA": -0.045, "IBOV": -0.02, "S&P BRL": -0.005, "BTG ALPHA": -0.02,
        },
        "alerta_esperado": ["longe_da_fronteira"],
        "banker": "Ricardo Lacerda",
        "cliente_desde": "2018-05-07",
        "problema_plantado": "Alinhada ao P2, mas ineficiente: a fronteira rende 1 p.p. a mais no mesmo risco.",
        "historico": {
            "reuniao": {
                "data": "2025-11-20",
                "nota": "Marina disse que quer ganhar acima da inflação sem sustos e que acompanha pouco o mercado "
                        "por falta de tempo.",
            },
            "ligacao": {
                "data": "2026-05-14",
                "titulo": "Ligação: preferência por títulos de inflação",
                "texto": "Marina pediu para concentrar a renda fixa em títulos públicos atrelados à inflação, que ela "
                         "conhece, e reduzir os fundos de ações, inclusive o de bolsa americana, que acha difíceis de "
                         "acompanhar. O banker fez a troca mantendo a carteira dentro do perfil moderado. Ela pediu "
                         "para ser avisada se houver jeito de render mais sem aumentar o risco.",
            },
            "evento": {
                "data": "2026-08-25",
                "titulo": "Evento de vida: ampliação da clínica",
                "texto": "Marina e os sócios decidiram ampliar a clínica, com reforma e compra de equipamentos. A parte "
                         "dela vai sair da carteira no BTG.",
            },
        },
    },
    {
        "id": "bruno-okada",
        "nome": "Bruno Okada",
        "idade": 41,
        "profissao": "Engenheiro, diretor de operações de uma indústria",
        "cidade": "Campinas (SP)",
        "familia": "Casado, uma filha pequena",
        "patrimonio_total": 9_000_000,
        "patrimonio_investido_btg": 6_000_000,
        "horizonte_anos": 10,
        "liquidez": {"necessidade": "reforma da casa", "prazo_meses": 18, "valor": 800_000},
        "objetivos": [
            "Equilibrar segurança e crescimento",
            "Aposentar-se mais cedo",
            "Garantir a educação da filha",
        ],
        "restricoes": [
            "Quer entender a conta por trás de cada sugestão",
        ],
        # Salário de diretor; mantém numa queda de 10%, reduz numa de 20%; alguns anos por fundos; aceita o P3, não o P4.
        "suitability": {"dependencia_renda": 5, "queda_10": 4, "queda_20": 2, "experiencia": 3, "pares": 3},
        "eixos_esperados": ("P4", "P3"),
        "inconsistencias_esperadas": [],
        "perfil_declarado": "P3",
        "ajuste": {"IMA-B5+": +0.37, "IDA DI": -0.15, "IDA IPCA": -0.15, "CDI": -0.07},
        "alerta_esperado": ["concentracao"],
        "banker": "Juliana Prado",
        "cliente_desde": "2020-02-10",
        "problema_plantado": "Concentração em duration longa: IMA-B5+ acima de 40% da carteira.",
        "historico": {
            "reuniao": {
                "data": "2026-02-09",
                "nota": "Bruno gosta de planilhas e pediu para ver a conta por trás de cada sugestão.",
            },
            "ligacao": {
                "data": "2026-06-30",
                "titulo": "Ligação: alongar os títulos de inflação",
                "texto": "Bruno acha que os juros reais vão cair e pediu para trocar boa parte do CDI por Tesouro IPCA+ "
                         "de vencimento longo, para travar a taxa até a aposentadoria. A banker explicou que títulos "
                         "longos oscilam muito com os juros e que a posição ficaria grande num só ativo; Bruno manteve "
                         "o pedido.",
            },
            "evento": {
                "data": "2026-09-14",
                "titulo": "Evento de vida: promoção e reforma da casa",
                "texto": "Bruno foi promovido e o bônus vai ajudar na reforma da casa da família. Comentou que o resto "
                         "deve sair da carteira no BTG.",
            },
        },
    },
    {
        "id": "patricia-lemos",
        "nome": "Patrícia Lemos",
        "idade": 52,
        "profissao": "Diretora financeira de uma mineradora",
        "cidade": "Belo Horizonte (MG)",
        "familia": "Casada, dois filhos universitários",
        "patrimonio_total": 30_000_000,
        "patrimonio_investido_btg": 18_000_000,
        "horizonte_anos": 15,
        "liquidez": {"necessidade": "despesas em dólar da temporada nos EUA", "prazo_meses": 18, "valor": 1_500_000},
        "objetivos": [
            "Fazer o patrimônio crescer, aceitando oscilações",
            "Temporada da família nos EUA em 2028",
            "Reduzir a carga de trabalho nos próximos anos",
        ],
        "restricoes": [
            "Quer ver o pior cenário junto com o retorno esperado",
        ],
        # Diretora financeira: mantém nas quedas, anos de experiência e aceita até o P5 nos pares; a capacidade
        # (fatia de 60% do patrimônio, 52 anos) é o que a segura no P4.
        "suitability": {"dependencia_renda": 5, "queda_10": 4, "queda_20": 4, "experiencia": 4, "pares": 5},
        "eixos_esperados": ("P4", "P5"),
        "inconsistencias_esperadas": [],
        "perfil_declarado": "P4",
        "ajuste": {"BRL": +0.12, "CDI": -0.12},
        "alerta_esperado": ["moedas"],
        "banker": "Ricardo Lacerda",
        "cliente_desde": "2016-09-19",
        "problema_plantado": "Exposição a dólar: 12% em BRL contra 0% de Moedas em todos os perfis do BTG.",
        "historico": {
            "reuniao": {
                "data": "2025-12-03",
                "nota": "Patrícia, que é de finanças, pediu para ver sempre o pior cenário junto com o retorno "
                        "esperado.",
            },
            "ligacao": {
                "data": "2026-07-22",
                "titulo": "Ligação: compra de dólar",
                "texto": "Patrícia pediu para comprar dólar com parte do CDI, pensando nas despesas da temporada nos "
                         "EUA. O banker comentou que moeda estrangeira não entra na alocação estratégica dos perfis do "
                         "BTG e que o dólar oscila muito; ela preferiu manter a posição como proteção para a viagem.",
            },
            "evento": {
                "data": "2026-10-27",
                "titulo": "Evento de vida: temporada nos EUA confirmada",
                "texto": "Patrícia confirmou a temporada da família nos EUA: o marido aceitou um posto acadêmico por lá "
                         "e os filhos vão junto. As despesas da temporada serão em dólar.",
            },
        },
    },
    {
        "id": "rafael-moreira",
        "nome": "Rafael Moreira",
        "idade": 32,
        "profissao": "Sócio-fundador de startup de tecnologia",
        "cidade": "São Paulo (SP)",
        "familia": "Solteiro",
        "patrimonio_total": 6_500_000,
        "patrimonio_investido_btg": 4_000_000,
        "horizonte_anos": 15,
        "liquidez": {"necessidade": "aporte na startup", "prazo_meses": 6, "valor": 1_500_000},
        "objetivos": [
            "Maximizar o crescimento do patrimônio no longo prazo",
            "Diversificar além de ações de tecnologia e do mercado brasileiro",
            "Manter parte do capital líquida para aportes na própria empresa",
        ],
        "restricoes": [
            "Quer participar das decisões e entender o porquê de cada alocação",
            "Desconfia de carteiras prontas, iguais para todos os clientes",
        ],
        # Tolerância máxima (aporta na queda, aceita o P5), mas a capacidade cai para P4: precisa de 37,5% do investido
        # em 6 meses e tem 62% do patrimônio aqui. A regra acusa o P5 declarado e a liquidez curta com tolerância P5.
        "suitability": {"dependencia_renda": 5, "queda_10": 5, "queda_20": 4, "experiencia": 4, "pares": 5},
        "eixos_esperados": ("P4", "P5"),
        "inconsistencias_esperadas": ["perfil_declarado", "liquidez_curta"],
        "perfil_declarado": "P5",
        "ajuste": {"BTG ALPHA": +0.33, "IDA IPCA": -0.15, "IHFA": -0.10, "CDI": -0.08},
        "alerta_esperado": ["concentracao", "liquidez"],
        "banker": "Juliana Prado",
        "cliente_desde": "2023-04-03",
        "problema_plantado": "BTG ALPHA acima de 40% e CDI insuficiente para o aporte de R$ 1,5 mi na startup em 6 meses.",
        "historico": {
            "reuniao": {
                "data": "2025-10-06",
                "nota": "Rafael respondeu que não precisaria resgatar nada nos próximos doze meses e que tolera "
                        "oscilações quando entende o motivo.",
            },
            "ligacao": {
                "data": "2026-03-18",
                "titulo": "Ligação: concentrar no BTG ALPHA",
                "texto": "Rafael viu a rentabilidade recente do fundo de ações BTG ALPHA e pediu para concentrar nele "
                         "boa parte da carteira, tirando do CDI e dos títulos de inflação. A banker alertou para a "
                         "concentração num só fundo; ele preferiu seguir, dizendo que olha o longo prazo.",
            },
            "evento": {
                "data": "2026-11-05",
                "titulo": "Evento de vida: nova rodada da startup",
                "texto": "A startup do Rafael vai abrir uma nova rodada de investimento e os sócios combinaram um aporte "
                         "próprio antes da entrada do fundo. Ele vai precisar de dinheiro disponível em pouco tempo.",
            },
        },
    },
]


def _semente(cid: str) -> dict:
    for s in SEMENTES:
        if s["id"] == cid:
            return s
    raise KeyError(f"Nenhuma semente com id {cid!r}.")


# ----------------------------------------------------------------------------- ficha


def _carteira(perfil: str, ajuste: dict[str, float]) -> dict[str, float]:
    """Carteira-modelo do perfil + ajuste, sem zeros, somando 1 com 4 casas (resto na maior posição)."""
    pesos = dict(contexto.perfil_btg(perfil)["pesos"])
    for serie, delta in ajuste.items():
        if serie not in SIMULAVEIS:
            raise ValueError(f"Série {serie!r} do ajuste não é simulável; use uma de {', '.join(SIMULAVEIS)}.")
        pesos[serie] = pesos.get(serie, 0.0) + delta
    negativos = sorted(s for s, w in pesos.items() if w < -1e-9)
    if negativos:
        raise ValueError(f"O ajuste deixa peso negativo em {', '.join(negativos)}.")
    pesos = {s: pesos[s] for s in SIMULAVEIS if pesos.get(s, 0.0) > 1e-9}
    total = sum(pesos.values())
    carteira = {s: round(w / total, 4) for s, w in pesos.items()}
    maior = max(carteira, key=carteira.get)
    carteira[maior] = round(carteira[maior] + 1.0 - sum(carteira.values()), 4)
    return carteira


def montar_ficha(semente: dict) -> dict:
    """Ficha do cliente (DESIGN §4.3) a partir da semente.

    A suitability em dois eixos (DESIGN §4.1) sai dos itens objetivos da própria ficha
    (`suitability.respostas_da_ficha`) mais as respostas subjetivas da semente; o bloco fica como confirmado
    pelo `gerador` na data da reunião de suitability. Recusa (ValueError) semente cujos eixos ou
    inconsistências não batem com `eixos_esperados` / `inconsistencias_esperadas` (a história plantada), e
    ajuste que deixa peso negativo ou usa série não simulável.
    """
    declarado = semente["perfil_declarado"]
    ficha = {campo: copy.deepcopy(semente[campo]) for campo in _CAMPOS_PESSOAIS}
    respostas = {k: v["pontos"] for k, v in suitability.respostas_da_ficha(ficha).items()}
    respostas.update(semente["suitability"])
    bloco = suitability.avaliar(respostas, ficha, declarado)
    eixos = (bloco["capacidade"]["nivel"], bloco["tolerancia"]["nivel"])
    if eixos != tuple(semente["eixos_esperados"]):
        raise ValueError(
            f"{semente['id']}: a suitability deu capacidade {eixos[0]} e tolerância {eixos[1]}, e a semente esperava "
            f"{semente['eixos_esperados']} (declarado {declarado})."
        )
    ids = [i["id"] for i in bloco["inconsistencias"]]
    if ids != list(semente["inconsistencias_esperadas"]):
        raise ValueError(
            f"{semente['id']}: inconsistências {ids} diferentes das esperadas {semente['inconsistencias_esperadas']} "
            f"(declarado {declarado}, calculado {bloco['perfil']})."
        )
    bloco["confirmado_em"] = semente["historico"]["reuniao"]["data"]
    bloco["confirmado_por"] = "gerador"
    ficha.update({
        "suitability": bloco,
        "perfil_declarado": declarado,
        "carteira": _carteira(declarado, semente["ajuste"]),
        "banker": semente["banker"],
        "cliente_desde": semente["cliente_desde"],
        "problema_plantado": semente["problema_plantado"],
    })
    return ficha


# ------------------------------------------------------------------------- registros


def _reais(valor: float) -> str:
    """1500000 → 'R$ 1.500.000'."""
    return f"R$ {valor:,.0f}".replace(",", ".")


def registros_template(ficha: dict) -> list[dict]:
    """3 registros `{data, slug, titulo, texto}`: reunião de suitability, ligação e evento de vida.

    As datas e os relatos vêm da semente do cliente; os únicos números do texto são os da ficha
    (pontos de 1 a 5 dos itens de suitability e a necessidade de liquidez). Os níveis vão como "P2".
    """
    h = _semente(ficha["id"])["historico"]
    primeiro = ficha["nome"].split()[0]
    suit = ficha["suitability"]
    reuniao = (
        f"Reunião com {primeiro} para revisar a suitability em dois eixos (regra do grupo). "
        f"Capacidade {suit['capacidade']['nivel']} e tolerância {suit['tolerancia']['nivel']}: perfil {suit['perfil']}, "
        + ("com os dois eixos no mesmo nível. " if suit["eixo_limitante"] == "ambos"
           else f"limitado pela {suitability.ROTULO_EIXO[suit['eixo_limitante']]}. ")
        + f"Itens (pontos de um a cinco): {suitability.resumo_eixos(suit)}. "
    )
    if suit["inconsistencias"]:
        reuniao += "Inconsistências: " + " ".join(i["texto"] for i in suit["inconsistencias"]) + " "
    reuniao += f"Objetivos: {'; '.join(o[0].lower() + o[1:] for o in ficha['objetivos'])}. "
    if ficha["restricoes"]:
        reuniao += f"Restrições: {'; '.join(r[0].lower() + r[1:] for r in ficha['restricoes'])}. "
    reuniao += h["reuniao"]["nota"]
    liq = ficha["liquidez"]
    evento = (
        f"{h['evento']['texto']} Necessidade de liquidez registrada na ficha: {liq['necessidade']}, "
        f"{_reais(liq['valor'])} em até {liq['prazo_meses']} meses."
    )
    return [
        {"data": h["reuniao"]["data"], "slug": SLUG_REUNIAO, "titulo": "Reunião de suitability", "texto": reuniao},
        {"data": h["ligacao"]["data"], "slug": "ligacao", "titulo": h["ligacao"]["titulo"],
         "texto": h["ligacao"]["texto"]},
        {"data": h["evento"]["data"], "slug": "evento-de-vida", "titulo": h["evento"]["titulo"], "texto": evento},
    ]


historico_template = registros_template  # nome antigo (S3)


# Número solto no texto: "1.500.000", "6,5", "2028"; não pega os dígitos de "P5", "IMA-B5" ou "S&P500".
_NUMERO = re.compile(r"(?<!\w)\d+(?:[.,]\d+)*(?!\w)")


def _valor(trecho: str) -> float | None:
    """'1.500.000' → 1500000; '6,5' → 6.5; '2.5' → 2.5 (ponto só é milhar em grupos de 3 dígitos).

    Trecho que não forma um número ('1,500,000', '15.09.2025', '1,2,3') → None.
    """
    if "," in trecho:
        trecho = trecho.replace(".", "").replace(",", ".")
    else:
        partes = trecho.split(".")
        if len(partes) > 1 and all(len(p) == 3 for p in partes[1:]):
            trecho = "".join(partes)
    try:
        return float(trecho)
    except ValueError:
        return None


def _numeros_da_ficha(valor, saida: set[float]) -> set[float]:
    """Todo número da ficha (também os escritos dentro dos textos), e os valores grandes em mil e em milhões."""
    if isinstance(valor, dict):
        for v in valor.values():
            _numeros_da_ficha(v, saida)
    elif isinstance(valor, list):
        for v in valor:
            _numeros_da_ficha(v, saida)
    elif isinstance(valor, str):
        valores = (_valor(m) for m in _NUMERO.findall(valor))
        saida.update(round(v, 6) for v in valores if v is not None)
    elif isinstance(valor, (int, float)) and not isinstance(valor, bool):
        saida.add(round(float(valor), 6))
        if abs(valor) >= 1_000:
            saida.add(round(valor / 1_000, 6))  # "R$ 800 mil"
        if abs(valor) >= 1_000_000:
            saida.add(round(valor / 1_000_000, 6))  # "R$ 6,5 milhões"
    return saida


def _fatos_da_ficha(ficha: dict) -> dict:
    """A parte da ficha que conta como fonte de números: sem `problema_plantado` (não vai para a LLM)
    e, na suitability, só os pontos de cada item; os textos das perguntas e opções ("caísse 10%", "12 meses",
    "De 25% a 50%") e das inconsistências descrevem o questionário, não o cliente."""
    fatos = {k: v for k, v in ficha.items() if k != "problema_plantado"}
    suit = fatos.get("suitability")
    if isinstance(suit, dict):
        fatos["suitability"] = {
            eixo: [i.get("pontos") for i in (suit.get(eixo) or {}).get("itens", []) if isinstance(i, dict)]
            for eixo in suitability.EIXOS
        }
    return fatos


def numeros_fora_da_ficha(texto: str, ficha: dict) -> list[str]:
    """Trechos numéricos do texto que não são nenhum número da ficha, na ordem em que aparecem.

    Só os fatos da ficha contam (`_fatos_da_ficha`: sem o problema plantado e sem os textos das
    perguntas e opções de suitability). Trecho que nem forma um número ('1,500,000', '15.09.2025')
    também conta como fora da ficha.
    """
    conhecidos = _numeros_da_ficha(_fatos_da_ficha(ficha), set())
    fora = []
    for m in _NUMERO.findall(texto):
        v = _valor(m)
        if v is None or round(v, 6) not in conhecidos:
            fora.append(m)
    return fora


# ------------------------------------------------------------------------- narrativa

SISTEMA_NARRATIVA = (
    "Você escreve o histórico de relacionamento de um cliente fictício de Wealth Management, como anotação "
    "interna do banker. Reescreva o registro-base em português do Brasil, em 3 a 6 frases, com tom profissional "
    "e natural, mantendo os fatos. Não invente fatos, valores, datas nem produtos. Não escreva percentuais e não "
    "use nenhum número que não esteja na ficha do cliente. Responda só com o texto do registro, sem título e sem data."
)


def _texto_da_resposta(resposta) -> str:
    """Texto de `completar`: `.texto` do `llm.Resposta` (ou de outro objeto) ou `["texto"]` de um dict."""
    bruto = resposta.get("texto") if isinstance(resposta, dict) else getattr(resposta, "texto", None)
    return (bruto or "").strip()  # texto que não é str levanta AttributeError: o registro fica no template


def _narrado(registro: dict, ficha: dict, llm) -> dict:
    """O registro com o texto reescrito pela LLM, ou o próprio registro do template se a LLM falhar."""
    publica = {k: v for k, v in ficha.items() if k != "problema_plantado"}
    base = {"data": registro["data"], "titulo": registro["titulo"], "texto": registro["texto"]}
    mensagens = [
        {"role": "system", "content": SISTEMA_NARRATIVA},
        {"role": "user", "content": json.dumps({"ficha": publica, "registro_base": base}, ensure_ascii=False)},
    ]
    # A chamada e a conferência da resposta ficam no mesmo try: qualquer erro, da rede ou de uma
    # resposta que nem dá para conferir, deixa o registro no template.
    try:
        texto = _texto_da_resposta(llm.completar(mensagens, []))
        if not texto:
            motivo = "resposta vazia"
        elif "%" in texto:
            motivo = "percentual no texto"
        elif fora := numeros_fora_da_ficha(texto, publica):
            motivo = f"números fora da ficha: {', '.join(fora)}"
        else:
            return {**registro, "texto": texto}
    except Exception as e:  # rede, chave, limite, resposta sem texto
        motivo = type(e).__name__  # nunca str(e): a mensagem do provedor pode trazer parte da chave
    _log.warning("Narrativa de %s/%s ficou no template (%s).", ficha["id"], registro["slug"], motivo)
    return registro


# ------------------------------------------------------------------------------ gerar


def gerar(raiz: Path = RAIZ_DADOS, narrativa: bool = False, llm=None, manter_narradas: bool = False) -> list[dict]:
    """Monta, confere e grava a KB dos 5 clientes; devolve `[{id, perfil_declarado, suitability, perfil_carteira, alertas}]`.

    Confere todos antes de gravar qualquer um: se a suitability não bate com a semente (ValueError) ou o
    alerta esperado de algum cliente não aparece (AssertionError com o cliente e os alertas obtidos), não grava
    nada. Com `narrativa=True`, `llm.completar(mensagens, ferramentas)` reescreve os registros; os registros
    dos 5 ficam prontos antes da primeira gravação, então uma interrupção no meio das chamadas também não deixa
    a KB pela metade. As notas vão direto para `notas/` (`kb.notas_de_registros` + `kb.gravar_nota`, o mesmo
    caminho da migração), seguidas de `indice.json` e `memoria.md`; o resumo de cada nota e a memória saem do
    modelo auxiliar quando `llm` tem `auxiliar`, senão da regra. Nota do gerador que já existe é reescrita, a
    não ser com `manter_narradas`: aí `ligacao` e `evento-de-vida` ficam como estão e só a
    `reuniao-de-suitability` (cujo texto descreve o bloco de suitability) é reescrita. Anotações do banker ficam.
    """
    if narrativa and llm is None:
        raise ValueError("narrativa=True precisa de uma llm com completar(mensagens, ferramentas).")
    clientes = []
    for semente in SEMENTES:
        ficha = montar_ficha(semente)
        ctx = contexto.contexto_numerico(ficha)
        obtidos = [a["id"] for a in contexto.alertas(ficha, ctx)]
        faltando = [a for a in semente["alerta_esperado"] if a not in obtidos]
        if faltando:
            raise AssertionError(
                f"{ficha['id']}: o alerta esperado {faltando} não apareceu; alertas obtidos: {obtidos}."
            )
        clientes.append((ficha, ctx["perfil_proximo"]["id"], obtidos))

    registros_todos = []  # todos prontos (com as chamadas à LLM) antes de gravar o primeiro cliente
    for ficha, _, _ in clientes:
        registros = registros_template(ficha)
        registros_todos.append([_narrado(r, ficha, llm) for r in registros] if narrativa else registros)

    saida = []
    for (ficha, perfil_carteira, obtidos), registros in zip(clientes, registros_todos, strict=True):
        cid = ficha["id"]
        kb.gravar_ficha(ficha, raiz)
        pasta_notas = Path(raiz) / cid / "notas"
        for nota in kb.notas_de_registros(registros):
            existe = (pasta_notas / f"{nota['id']}.md").is_file()
            if manter_narradas and existe and not nota["id"].endswith(SLUG_REUNIAO):
                continue
            nota["resumo"] = memoria.gerar_resumo(nota, ficha, llm)
            kb.gravar_nota(cid, nota, raiz)
        kb.regenerar_indice(cid, raiz)
        memoria.atualizar_memoria(cid, raiz, llm)
        suit = ficha["suitability"]
        saida.append({"id": cid, "perfil_declarado": ficha["perfil_declarado"],
                      "suitability": f"{suit['capacidade']['nivel']}/{suit['tolerancia']['nivel']}->{suit['perfil']}",
                      "perfil_carteira": perfil_carteira, "alertas": obtidos})
    return saida


# -------------------------------------------------------------------------------- CLI


def tabela(clientes: list[dict]) -> str:
    """Tabela de texto: id · declarado · suitability (capacidade/tolerância→perfil) · pela carteira · alertas."""
    linhas = [("id", "declarado", "cap/tol->perfil", "pela carteira", "alertas")] + [
        (c["id"], c["perfil_declarado"], c.get("suitability", "-"), c["perfil_carteira"], ", ".join(c["alertas"]) or "-")
        for c in clientes
    ]
    larguras = [max(len(linha[i]) for linha in linhas) for i in range(4)]
    return "\n".join(
        "  ".join(campo.ljust(larguras[i]) for i, campo in enumerate(linha[:4])) + "  " + linha[4] for linha in linhas
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m demo_clientes.gerador",
        description="Gera a KB dos 5 clientes fictícios da demo em demo_clientes/dados/ (ficha, notas, índice e memória).",
    )
    parser.add_argument("--narrativa", action="store_true",
                        help="a LLM (OPENAI_API_KEY em backend/.env) reescreve as notas; sem isso, template")
    parser.add_argument("--manter-narradas", action="store_true",
                        help="mantém as notas ligacao e evento-de-vida que já existem; reescreve só a reuniao-de-suitability")
    parser.add_argument("--llm-aux", action="store_true",
                        help="resumos das notas e memória pelo modelo auxiliar (precisa da chave); sem isso, por regra")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    llm = None
    if args.narrativa or args.llm_aux:
        from demo_clientes import llm as modulo_llm  # só quem fala com a OpenAI precisa do adaptador

        modulo_llm.carregar_env()
        llm = modulo_llm.llm_do_ambiente()
        if llm is None:
            print("Sem OPENAI_API_KEY em backend/.env: rode sem --narrativa/--llm-aux para usar o template.", file=sys.stderr)
            return 2
    print(tabela(gerar(narrativa=args.narrativa, llm=llm, manter_narradas=args.manter_narradas)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
