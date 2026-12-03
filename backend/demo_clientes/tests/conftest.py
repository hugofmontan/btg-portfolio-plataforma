import json
import pytest

from demo_clientes.llm import Resposta, Uso

FICHA_P1 = {
    "id": "teste-p1", "nome": "Teste P1", "idade": 60, "profissao": "aposentado", "cidade": "Porto Alegre",
    "familia": "casado, 2 filhos", "patrimonio_total": 10_000_000, "patrimonio_investido_btg": 5_000_000,
    "horizonte_anos": 10,
    "liquidez": {"necessidade": "reserva para despesas", "prazo_meses": 6, "valor": 3_000_000},
    "objetivos": ["preservar capital"], "restricoes": [],
    # bloco em dois eixos (DESIGN §4.1) mínimo: só níveis, sem itens
    "suitability": {"regra": "x", "capacidade": {"itens": [], "nivel": "P1"}, "tolerancia": {"itens": [], "nivel": "P1"},
                    "perfil": "P1", "eixo_limitante": "ambos", "inconsistencias": [], "confirmado_em": None,
                    "confirmado_por": None},
    "perfil_declarado": "P1",
    "carteira": {"CDI": 0.55, "IMA-B5": 0.10, "IMA-B": 0.15, "IBOV": 0.20},
    "banker": "Ricardo", "cliente_desde": "2019-03-01", "problema_plantado": "risco acima do perfil",
}

@pytest.fixture
def raiz(tmp_path):
    d = tmp_path / "teste-p1"
    d.mkdir()
    (d / "ficha.json").write_text(json.dumps(FICHA_P1, ensure_ascii=False), encoding="utf-8")
    from demo_clientes import contexto
    contexto.limpar_cache()
    return tmp_path


@pytest.fixture(autouse=True)
def log_de_tokens_em_tmp(tmp_path, monkeypatch):
    """Nenhum teste escreve no log real `logs/tokens.jsonl`."""
    from demo_clientes import uso
    monkeypatch.setattr(uso, "ARQUIVO_LOG", tmp_path / "logs" / "tokens.jsonl")


@pytest.fixture(autouse=True)
def conversas_limpas():
    """As conversas (previous_response_id) ficam em memória no processo: cada teste começa sem nenhuma."""
    from demo_clientes import chat
    chat.conversas.limpar()
    yield
    chat.conversas.limpar()


class LLMFalsa:
    """LLM falsa com as duas interfaces do adaptador: `completar` (Chat Completions) e
    `responder`/`auxiliar` (Responses API + modelo auxiliar). O roteiro é consumido em ordem; um item
    `Exception` é levantado no lugar de devolvido."""

    modelo = "falsa"
    modelo_aux = "falsa-aux"

    def __init__(self, roteiro=(), roteiro_aux=()):
        self.roteiro, self.roteiro_aux = list(roteiro), list(roteiro_aux)
        self.recebidas = []    # completar: (mensagens, ferramentas)
        self.pedidos = []      # responder: {instrucoes, entrada, ferramentas, anterior, chave_cache}
        self.auxiliares = []   # auxiliar: (instrucoes, texto)
        self.n = 0

    def _proxima(self):
        item = self.roteiro.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def completar(self, mensagens, ferramentas):
        self.recebidas.append((mensagens, ferramentas))
        r = self._proxima()
        return Resposta(texto=r.texto, chamadas=r.chamadas, uso=Uso(self.modelo, 1000, 0, 50, 10))

    def responder(self, instrucoes, entrada, ferramentas, anterior=None, chave_cache=None):
        self.pedidos.append({"instrucoes": instrucoes, "entrada": entrada, "ferramentas": ferramentas,
                             "anterior": anterior, "chave_cache": chave_cache})
        r = self._proxima()
        self.n += 1
        return Resposta(texto=r.texto, chamadas=r.chamadas, id=f"resp_{self.n}",
                        uso=Uso(self.modelo, 1000, 500 if anterior else 0, 50, 10))

    def auxiliar(self, instrucoes, texto):
        self.auxiliares.append((instrucoes, texto))
        t = self.roteiro_aux.pop(0) if self.roteiro_aux else "- Resumo falso da conversa."
        if isinstance(t, Exception):
            raise t
        return Resposta(texto=t, chamadas=[], id=None, uso=Uso(self.modelo_aux, 200, 0, 20, 5))
