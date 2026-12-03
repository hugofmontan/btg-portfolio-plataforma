# Demo de clientes, KB e chatbot do banker — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 5 clientes fictícios com base de conhecimento em arquivos, rotas `/clientes` sobre a API atual e uma aba "Clientes" com resumo + assistente (OpenAI) que responde, simula pelo motor e propõe notas.

**Architecture:** pacote `backend/demo_clientes` monta um router sobre `montecarlo.api.app` sem editar `api.py`; o contexto numérico vem sempre de `montecarlo.api.monte_carlo()`; a LLM fica atrás de um adaptador (`llm.py`) para os testes rodarem sem rede. Frontend em `frontend/src/clientes/` + três edições marcadas `DEMO clientes`.

**Tech Stack:** Python 3.13, FastAPI, pandas/numpy, SDK `openai` 3.55 (já instalado no `.venv`), pytest; React 19 + react-router 7 + Vite 8 + TypeScript 7, oxlint.

**Spec:** `backend/demo_clientes/DESIGN.md` (ler antes de qualquer task).

## Global Constraints

- **Nada é commitado.** Não rodar `git add`/`git commit`. Os caminhos novos estão em `.git/info/exclude`; ao fim de cada task, `git -C C:\dev\g04 status --short` não pode listar nada de `demo_clientes`, `src/clientes` ou `backend/.env`.
- **Não editar** nenhum arquivo de `backend/montecarlo/`, `backend/tests/`, `SPEC.md`, `README.md`, `docs/`. No frontend, só `App.tsx`, `components/Casca.tsx` e `pages/MonteCarlo.tsx` podem mudar, com cada trecho entre `// DEMO clientes (início)` e `// DEMO clientes (fim)` (em JSX: `{/* DEMO clientes (início) */}` … `{/* DEMO clientes (fim) */}`). As cópias originais estão em `backend/demo_clientes/pre-demo/`.
- A chave fica só em `backend/.env` (`OPENAI_API_KEY`, `OPENAI_MODEL`). Nunca em `VITE_*`, nunca em log, nunca em corpo de resposta ou mensagem de erro.
- Comandos Python sempre com `backend\.venv\Scripts\python.exe`, a partir de `backend/`.
- Testes da demo: `.venv\Scripts\python.exe -m pytest demo_clientes/tests -q`. Os 194 testes originais (`-m pytest -q`) continuam passando.
- Séries simuláveis (ordem canônica): `CDI, IMA-B5, IMA-B, IMA-B5+, IBOV, S&P BRL, BTG ALPHA, BRL`. Pesos decimais somando 1; de 2 a 20 séries com peso > 0.
- Limiares: concentração > 40% num ativo que não seja o CDI; desvio de classe > 5 p.p.; longe da fronteira com ganho ≥ 1 p.p. no mesmo risco; liquidez com prazo ≤ 12 meses.
- Contexto do motor com `n=2000`, `semente=42`, `amplitude=0.05`, `peso_minimo=0.10`.
- Português em código, nomes, mensagens e textos (padrão do artefato). Cores só por `var(--…)` de `styles/tokens.css`.
- Faixa "Dados fictícios" visível em toda tela de cliente.

---

### Task 1: Núcleo da KB — suitability, leitura/gravação e contexto com alertas

**Files:**
- Create: `backend/demo_clientes/__init__.py`, `suitability.py`, `kb.py`, `contexto.py`, `dados/.gitkeep`
- Test: `backend/demo_clientes/tests/__init__.py`, `tests/conftest.py`, `tests/test_suitability.py`, `tests/test_kb.py`, `tests/test_contexto.py`

**Interfaces:**
- Produces:
  - `suitability.PERGUNTAS: list[dict]` — 6 itens `{"id", "texto", "opcoes": [{"texto", "pontos"}]}` com ids `horizonte, objetivo, queda, liquidez, experiencia, fatia`, 5 opções cada (pontos 1..5).
  - `suitability.perfil_por_pontos(pontos: int) -> str` — 6–10 P1, 11–15 P2, 16–20 P3, 21–25 P4, 26–30 P5; `ValueError` fora de 6..30.
  - `suitability.pontuar(respostas: dict[str, int]) -> dict` — `{"respostas": [{"pergunta", "opcao", "pontos"}], "pontos": int, "perfil": str, "regra": "Regra de suitability do grupo (o questionário do BTG não foi recebido)"}`; `ValueError` se faltar pergunta ou pontos fora de 1..5.
  - `kb.RAIZ_DADOS: Path` (= `Path(__file__).parent / "dados"`).
  - `kb.ClienteDesconhecido(MotorErro)` com `code="cliente_desconhecido"`.
  - `kb.ids_clientes(raiz=RAIZ_DADOS) -> list[str]`; `kb.ler_ficha(cid, raiz) -> dict`; `kb.gravar_ficha(ficha, raiz) -> Path`; `kb.ler_historico(cid, raiz) -> list[dict]` (`{"arquivo","data","titulo","texto"}` por data); `kb.gravar_historico(cid, registros: list[dict], raiz) -> None` (registro = `{"data","slug","titulo","texto"}`, grava `historico/AAAA-MM-DD-slug.md` com `# titulo\n\ndata: AAAA-MM-DD\n\ntexto`); `kb.ler_anotacoes(cid, raiz) -> list[dict]`; `kb.gravar_anotacao(cid, titulo, texto, raiz=RAIZ_DADOS, data=None) -> dict` (`{"data","titulo","texto","origem":"chat"}`, append em `anotacoes.jsonl`, `ValueError` com título/texto vazio ou > 2000 chars).
  - `contexto.N_CONTEXTO = 2000`, `LIMIAR_CONCENTRACAO = 0.40`, `LIMIAR_DESVIO_CLASSE = 0.05`, `LIMIAR_GANHO_FRONTEIRA = 0.01`, `PRAZO_LIQUIDEZ_MESES = 12`.
  - `contexto.resumo_motor(pesos: dict[str, float]) -> dict` — chama `montecarlo.api.monte_carlo(MonteCarloRequest(pesos=pesos, n=2000, semente=42))` e devolve só `carteira_base, perfil_proximo, classes_da_carteira, comparacao_fronteira, maximo_sharpe, variancia_minima, estresse, leitura, janela, rf, alertas_perfis` (= `alvos_perfis`), `diagnostico_alertas` (= `diagnostico["alertas"]`). Sem `nuvem`, `borda`, `fronteira`, `melhor_sorteada`.
  - `contexto.perfil_btg(perfil_id: str) -> dict` — `{"id","nome","classes","classes_na_base","sub_buckets","target_cdi_mais","vol_esperada","pesos"}` (mesmo formato de `GET /perfis`, `pesos` só > 0). `classes` = alocação do PDF (p. 18); `classes_na_base` = `classe_total(carteira_do_perfil(id))`, isto é, o perfil depois do mapeamento nas 8 séries (Retorno absoluto vai para o CDI → conta como pós-fixado).
  - `contexto.desvio_classes(classes_carteira: dict, classes_perfil: dict) -> dict[str, float]` — carteira − perfil por classe, arredondado a 4 casas.
  - `contexto.contexto_numerico(ficha: dict) -> dict` — `{**resumo_motor(ficha["carteira"]), "perfil_btg": perfil_btg(ficha["perfil_declarado"]), "desvio_classes": desvio_classes(classes_da_carteira, perfil_btg["classes_na_base"]), "parametros": {"n": 2000, "semente": 42, "amplitude": 0.05, "peso_minimo": 0.10}}`.
  - `contexto.alertas(ficha: dict, ctx: dict) -> list[dict]` — itens `{"id","titulo","detalhe","severidade"}`, `severidade ∈ {"alta","media"}`, ids possíveis `fora_do_perfil, desvio_classe, concentracao, moedas, longe_da_fronteira, liquidez`.
  - `contexto.kb_completa(cid: str, raiz=RAIZ_DADOS) -> dict` — `{"ficha": ficha sem "problema_plantado", "historico", "anotacoes", "contexto", "alertas"}`; `contexto_numerico` em cache com chave `(perfil_declarado, tuple(sorted(carteira.items())))` — função pura das entradas, então pastas diferentes nos testes não se contaminam (dict no módulo; `limpar_cache()` para testes).

- [ ] **Step 1: Write the failing tests**

`tests/conftest.py`:
```python
import json
import pytest

FICHA_P1 = {
    "id": "teste-p1", "nome": "Teste P1", "idade": 60, "profissao": "aposentado", "cidade": "Porto Alegre",
    "familia": "casado, 2 filhos", "patrimonio_total": 10_000_000, "patrimonio_investido_btg": 5_000_000,
    "horizonte_anos": 10,
    "liquidez": {"necessidade": "reserva para despesas", "prazo_meses": 6, "valor": 3_000_000},
    "objetivos": ["preservar capital"], "restricoes": [],
    "suitability": {"respostas": [], "pontos": 8, "perfil": "P1", "regra": "x"},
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
```

`tests/test_suitability.py`:
```python
import pytest
from demo_clientes.suitability import PERGUNTAS, perfil_por_pontos, pontuar

def test_seis_perguntas_cinco_opcoes():
    assert [p["id"] for p in PERGUNTAS] == ["horizonte", "objetivo", "queda", "liquidez", "experiencia", "fatia"]
    assert all([o["pontos"] for o in p["opcoes"]] == [1, 2, 3, 4, 5] for p in PERGUNTAS)

@pytest.mark.parametrize("pontos,perfil", [(6, "P1"), (10, "P1"), (11, "P2"), (20, "P3"), (21, "P4"), (30, "P5")])
def test_faixas(pontos, perfil):
    assert perfil_por_pontos(pontos) == perfil

def test_pontuar_soma_e_rotula():
    r = pontuar({"horizonte": 5, "objetivo": 5, "queda": 4, "liquidez": 4, "experiencia": 5, "fatia": 4})
    assert r["pontos"] == 27 and r["perfil"] == "P5" and len(r["respostas"]) == 6
    assert "grupo" in r["regra"]

def test_pontuar_recusa_incompleto_e_fora_da_escala():
    with pytest.raises(ValueError):
        pontuar({"horizonte": 5})
    with pytest.raises(ValueError):
        pontuar({p["id"]: 6 for p in PERGUNTAS})
```

`tests/test_kb.py`:
```python
import pytest
from demo_clientes import kb

def test_ids_e_ficha(raiz):
    assert kb.ids_clientes(raiz) == ["teste-p1"]
    assert kb.ler_ficha("teste-p1", raiz)["perfil_declarado"] == "P1"

def test_cliente_desconhecido(raiz):
    with pytest.raises(kb.ClienteDesconhecido) as e:
        kb.ler_ficha("nao-existe", raiz)
    assert e.value.code == "cliente_desconhecido"

def test_historico_ordenado(raiz):
    kb.gravar_historico("teste-p1", [
        {"data": "2026-10-01", "slug": "ligacao", "titulo": "Ligação", "texto": "B"},
        {"data": "2026-03-10", "slug": "reuniao", "titulo": "Reunião anual", "texto": "A"},
    ], raiz)
    h = kb.ler_historico("teste-p1", raiz)
    assert [x["titulo"] for x in h] == ["Reunião anual", "Ligação"] and h[0]["data"] == "2026-03-10"

def test_anotacao_append(raiz):
    kb.gravar_anotacao("teste-p1", "Revisar", "Revisar em 3 meses", raiz, data="2026-11-19")
    kb.gravar_anotacao("teste-p1", "Sucessão", "Agendar com o especialista", raiz, data="2026-11-19")
    a = kb.ler_anotacoes("teste-p1", raiz)
    assert [x["titulo"] for x in a] == ["Revisar", "Sucessão"] and a[0]["origem"] == "chat"
    with pytest.raises(ValueError):
        kb.gravar_anotacao("teste-p1", "", "x", raiz)
```

`tests/test_contexto.py`:
```python
import json
from demo_clientes import contexto
from demo_clientes.tests.conftest import FICHA_P1

def test_resumo_sem_arrays_e_pequeno():
    r = contexto.resumo_motor({"CDI": 0.75, "IMA-B5": 0.10, "IMA-B": 0.15})
    assert not {"nuvem", "borda", "fronteira", "melhor_sorteada"} & set(r)
    assert {"carteira_base", "perfil_proximo", "comparacao_fronteira", "estresse", "leitura", "rf"} <= set(r)
    assert len(json.dumps(r, default=str)) < 15_000

def test_perfil_btg_p1():
    p = contexto.perfil_btg("P1")
    assert p["vol_esperada"] == 0.01 and p["pesos"] == {"CDI": 0.75, "IMA-B5": 0.10, "IMA-B": 0.15}
    assert p["classes"]["retorno_absoluto"] == 0.10 and p["classes_na_base"]["retorno_absoluto"] == 0.0
    assert abs(p["classes_na_base"]["pos_fixado"] - 0.75) < 1e-9

def test_cache_nao_mistura_carteiras():
    a = contexto.contexto_numerico({**FICHA_P1})
    b = contexto.contexto_numerico({**FICHA_P1, "carteira": {"CDI": 0.75, "IMA-B5": 0.10, "IMA-B": 0.15}})
    assert a["carteira_base"]["volatilidade"] > b["carteira_base"]["volatilidade"]

def test_alertas_do_p1_com_bolsa():
    ctx = contexto.contexto_numerico(FICHA_P1)
    ids = {a["id"] for a in contexto.alertas(FICHA_P1, ctx)}
    assert "fora_do_perfil" in ids          # 20% de IBOV tira a volatilidade da faixa do P1
    assert "desvio_classe" in ids           # renda variável 20 p.p. acima do perfil na base (0%)
    assert "liquidez" in ids                # 55% × 5 mi = 2,75 mi < 3 mi em 6 meses
    assert "moedas" not in ids and "concentracao" not in ids

def test_carteira_modelo_nao_dispara_alerta():
    for p in ["P1", "P2", "P3", "P4", "P5"]:
        ficha = {**FICHA_P1, "perfil_declarado": p, "carteira": contexto.perfil_btg(p)["pesos"],
                 "liquidez": {"necessidade": "", "prazo_meses": 60, "valor": 0}}
        assert contexto.alertas(ficha, contexto.contexto_numerico(ficha)) == [], p

def test_kb_completa_esconde_problema_plantado(raiz):
    k = contexto.kb_completa("teste-p1", raiz)
    assert "problema_plantado" not in k["ficha"]
    assert set(k) == {"ficha", "historico", "anotacoes", "contexto", "alertas"}
```

- [ ] **Step 2: Run the tests and confirm they fail** — `.venv\Scripts\python.exe -m pytest demo_clientes/tests -q` → `ModuleNotFoundError: demo_clientes.suitability`.

- [ ] **Step 3: Implement**

`kb.py` essentials:
```python
from __future__ import annotations
import json, re
from datetime import date
from pathlib import Path
from montecarlo.erros import MotorErro

RAIZ_DADOS = Path(__file__).parent / "dados"

class ClienteDesconhecido(MotorErro):
    def __init__(self, cid: str):
        super().__init__(f"Cliente '{cid}' não existe na base da demo.", code="cliente_desconhecido", details={"id": cid})

def _pasta(cid: str, raiz: Path) -> Path:
    if not re.fullmatch(r"[a-z0-9-]{1,40}", cid or ""):
        raise ClienteDesconhecido(str(cid))
    p = Path(raiz) / cid
    if not (p / "ficha.json").is_file():
        raise ClienteDesconhecido(cid)
    return p
```
(`ids_clientes` lista subpastas com `ficha.json`, ordenadas; `ler_historico` lê `historico/*.md`, tira `# título` da 1ª linha e `data:` da linha que começa assim, texto = o resto sem linhas vazias nas pontas; `gravar_anotacao` usa `date.today().isoformat()` quando `data is None`, grava JSON por linha com `ensure_ascii=False`.)

`contexto.py` essentials (alertas):
```python
def alertas(ficha: dict, ctx: dict) -> list[dict]:
    saida = []
    declarado, proximo = ficha["perfil_declarado"], ctx["perfil_proximo"]["id"]
    vol = ctx["carteira_base"]["volatilidade"]
    if proximo != declarado:
        saida.append({"id": "fora_do_perfil", "severidade": "alta", "titulo": "Risco fora do perfil",
                      "detalhe": f"Volatilidade histórica de {vol:.2%} fica mais perto do {proximo} "
                                 f"({ctx['perfil_proximo']['vol_esperada']:.1%} esperada) que do {declarado} declarado "
                                 f"({ctx['perfil_btg']['vol_esperada']:.1%})."})
    grandes = {c: d for c, d in ctx["desvio_classes"].items() if abs(d) > LIMIAR_DESVIO_CLASSE}
    if grandes: ...  # "desvio_classe", media, detalhe lista "Renda variável +20,0 p.p." usando CLASSES[c]
    # CDI fica fora: é a liquidez e a r_f, e as carteiras-modelo têm de 35% a 75% nele
    concentrados = {a: w for a, w in ficha["carteira"].items() if a != "CDI" and w > LIMIAR_CONCENTRACAO}
    if concentrados: ...  # "concentracao", alta
    if ficha["carteira"].get("BRL", 0) > 0: ...  # "moedas", media: "Moedas é 0% em todos os perfis do BTG"
    ganho = ctx["comparacao_fronteira"]["ganho_retorno_mesmo_risco"]
    if ganho is not None and ganho >= LIMIAR_GANHO_FRONTEIRA: ...  # "longe_da_fronteira", media
    liq = ficha.get("liquidez") or {}
    disponivel = ficha["carteira"].get("CDI", 0) * ficha["patrimonio_investido_btg"]
    if liq.get("prazo_meses", 999) <= PRAZO_LIQUIDEZ_MESES and disponivel < liq.get("valor", 0): ...  # "liquidez", alta
    return saida
```
Percentuais no `detalhe` em pt-BR (vírgula decimal): use um helper `_pct(x, casas=1)` que formata `0.2` → `"20,0%"` e `_pp(x)` → `"+20,0 p.p."`. Ordem fixa dos alertas: a da lista acima.

- [ ] **Step 4: Run the tests and confirm they pass** — `-m pytest demo_clientes/tests -q` → todos passam. Se `test_carteira_modelo_nao_dispara_alerta` falhar por `longe_da_fronteira`, **não** mude o limiar sem medir: rode a carteira-modelo e informe o ganho medido no relatório da task.

- [ ] **Step 5: Gate** — `-m pytest -q` (194 originais passam) e `git -C C:\dev\g04 status --short` sem nada da demo.

---

### Task 2: Gerador dos 5 clientes

**Files:**
- Create: `backend/demo_clientes/gerador.py`, `backend/demo_clientes/tests/test_gerador.py`
- Generates: `backend/demo_clientes/dados/<id>/ficha.json`, `historico/*.md`

**Interfaces:**
- Consumes: `suitability.pontuar`, `kb.gravar_ficha`, `kb.gravar_historico`, `contexto.perfil_btg`, `contexto.contexto_numerico`, `contexto.alertas`, `contexto.limpar_cache`.
- Produces:
  - `gerador.SEMENTES: list[dict]` — 5 itens, um por perfil, com `id` (`carlos-almeida`, `marina-teles`, `bruno-okada`, `patricia-lemos`, `rafael-moreira`), dados pessoais (ver DESIGN §4.2 e as personas Carlos/Rafael em `C:\Users\Inteli\OneDrive\Desktop\AD08\Entregaveis\Semana 02\Artefatos\S02 - Entendimento dos usuários e do contexto de uso.md`), `respostas_suitability` (dict 6 ids → pontos, cuja soma cai no perfil declarado), `ajuste` (dict série → peso a somar ou subtrair da carteira-modelo), `alerta_esperado: list[str]`, `problema_plantado: str`.
  - `gerador.montar_ficha(semente: dict) -> dict` — carteira = `perfil_btg(perfil)["pesos"]` + `ajuste`, zeros removidos, renormalizada para soma 1 e arredondada a 4 casas (resto na maior posição, como `carteira_do_perfil`).
  - `gerador.historico_template(ficha: dict) -> list[dict]` — 3 registros (reunião de suitability, ligação, evento de vida) sem nenhum número além dos da ficha.
  - `gerador.gerar(raiz=RAIZ_DADOS, narrativa=False, llm=None) -> list[dict]` — grava fichas e históricos; com `narrativa=True` usa `llm.completar` (Task 3) para escrever os 3 registros e cai no template se a LLM falhar; **verifica** que cada `alerta_esperado` aparece em `alertas()` e levanta `AssertionError` com o cliente e os alertas obtidos se não aparecer. Devolve `[{id, perfil_declarado, perfil_carteira, alertas}]`.
  - CLI: `python -m demo_clientes.gerador [--narrativa]` imprime a tabela id · declarado · pela carteira · alertas.

Ajustes iniciais (o implementador **mede** e corrige até o alerta esperado disparar e os demais ficarem plausíveis; registrar os valores finais no relatório):
- Carlos (P1): `{"IBOV": +0.20, "CDI": -0.20}` → `fora_do_perfil` (+ `desvio_classe`), liquidez para sucessão com prazo 60 meses (não dispara `liquidez`).
- Marina (P2): troca de renda fixa por ativos de pior relação risco/retorno mantendo a vol perto de 2,5%, p.ex. `{"BRL": ...}` **não** (isso é `moedas`); usar mais IMA-B e menos IMA-B5 / mais BTG ALPHA e menos S&P BRL até `ganho_retorno_mesmo_risco ≥ 0,01` sem `fora_do_perfil`.
- Bruno (P3): `{"IMA-B5+": +0.37, "CDI": -0.30, "IMA-B": -0.07}` → `concentracao` (IMA-B5+ > 40%).
- Patrícia (P4): `{"BRL": +0.12, "CDI": -0.12}` → `moedas`; objetivo "temporada nos EUA em 2028" justifica.
- Rafael (P5): `{"BTG ALPHA": +0.33, "CDI": -0.25, "IMA-B": -0.08}` → `concentracao`; liquidez `{"necessidade": "aporte na startup", "prazo_meses": 6, "valor": 1_500_000}` com `patrimonio_investido_btg` tal que CDI × investido < 1,5 mi → `liquidez`.

- [ ] **Step 1: Write the failing test** (`tests/test_gerador.py`):
```python
import json
from demo_clientes import gerador, kb, contexto

def test_gera_cinco_um_por_perfil(tmp_path):
    out = gerador.gerar(raiz=tmp_path)
    assert sorted(o["perfil_declarado"] for o in out) == ["P1", "P2", "P3", "P4", "P5"]
    assert kb.ids_clientes(tmp_path) == sorted(s["id"] for s in gerador.SEMENTES)

def test_carteiras_validas_e_suitability_coerente(tmp_path):
    gerador.gerar(raiz=tmp_path)
    for cid in kb.ids_clientes(tmp_path):
        f = kb.ler_ficha(cid, tmp_path)
        w = f["carteira"]
        assert abs(sum(w.values()) - 1) < 1e-9 and 2 <= sum(v > 0 for v in w.values()) <= 20
        assert set(w) <= {"CDI", "IMA-B5", "IMA-B", "IMA-B5+", "IBOV", "S&P BRL", "BTG ALPHA", "BRL"}
        assert f["suitability"]["perfil"] == f["perfil_declarado"]
        assert len(kb.ler_historico(cid, tmp_path)) == 3

def test_problema_plantado_aparece(tmp_path):
    gerador.gerar(raiz=tmp_path)
    for s in gerador.SEMENTES:
        k = contexto.kb_completa(s["id"], tmp_path)
        assert set(s["alerta_esperado"]) <= {a["id"] for a in k["alertas"]}, (s["id"], k["alertas"])

def test_deterministico(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    gerador.gerar(raiz=a); gerador.gerar(raiz=b)
    for cid in kb.ids_clientes(a):
        assert (a / cid / "ficha.json").read_text(encoding="utf-8") == (b / cid / "ficha.json").read_text(encoding="utf-8")

def test_template_sem_numeros_novos(tmp_path):
    gerador.gerar(raiz=tmp_path)
    import re
    for cid in kb.ids_clientes(tmp_path):
        for h in kb.ler_historico(cid, tmp_path):
            assert not re.search(r"\d+[,.]?\d*\s*%", h["texto"]), (cid, h["titulo"])
```
- [ ] **Step 2: Run, confirm fail** (`AttributeError: module 'demo_clientes.gerador'` / import error).
- [ ] **Step 3: Implement `gerador.py`** per Interfaces (fichas serializadas com `json.dumps(..., ensure_ascii=False, indent=2, sort_keys=False)` para o teste de determinismo; nenhuma data dependente de "hoje": `cliente_desde` e datas do histórico fixas na semente).
- [ ] **Step 4: Run, confirm pass**; rodar `python -m demo_clientes.gerador` para gerar `dados/` reais e colar a tabela no relatório.
- [ ] **Step 5: Gate** — idem Task 1.

---

### Task 3: Adaptador da LLM, prompt, verificação de números, ensaio e loop do chat

**Files:**
- Create: `backend/demo_clientes/llm.py`, `prompt.md`, `verificacao.py`, `ensaio.py`, `chat.py`
- Test: `tests/test_verificacao.py`, `tests/test_ensaio.py`, `tests/test_chat.py`

**Interfaces:**
- Consumes: `contexto.kb_completa`, `contexto.resumo_motor`, `contexto.perfil_btg`, `kb.RAIZ_DADOS`, `kb.ler_ficha`; `MotorErro`.
- Produces:
  - `llm.Chamada` (dataclass `id: str, nome: str, argumentos: dict`), `llm.Resposta` (dataclass `texto: str | None, chamadas: list[Chamada]`).
  - `llm.LLM` (Protocol): `modelo: str`; `completar(self, mensagens: list[dict], ferramentas: list[dict]) -> Resposta`. `mensagens` no formato da Chat Completions (`role`, `content`, `tool_calls`, `tool_call_id`).
  - `llm.OpenAILLM(chave: str, modelo: str)` — usa `openai.OpenAI(api_key=chave, timeout=60)` e `client.chat.completions.create(model=..., messages=..., tools=... or omit when empty)` — **sem `temperature`** (medido em 19/11 com a chave: `gpt-5.5` recusa `temperature=0.2` com 400; a família `gpt-6.x` não aceita function tools nesta API; os `gpt-5.x` mandam os pesos em percentual, ex. `{"CDI": 75}`, e por isso `simular` normaliza para soma 1); **conferir no SDK 3.55 instalado** (`inspect`) que essa chamada existe e o formato de `tool_calls`; argumentos JSON inválidos viram `{}`.
  - `llm.carregar_env()` — `dotenv.load_dotenv(Path(__file__).parents[1] / ".env")` sem sobrescrever variáveis já definidas.
  - `llm.MODELO_PADRAO: str` — provisório `"gpt-4.1-mini"`; Task 7 confirma com a lista de modelos da chave.
  - `llm.llm_do_ambiente() -> LLM | None` — `None` se `OPENAI_API_KEY` vazia; modelo = `OPENAI_MODEL` ou `MODELO_PADRAO`.
  - `llm.status() -> dict` — `{"configurado": bool, "modelo": str | None}` (nunca a chave).
  - `verificacao.numeros_citados(texto: str) -> list[tuple[str, float, int]]` — `(trecho, valor em pontos percentuais, casas decimais)` para cada `12,5%`, `-0,8 p.p.`, `0.44pp` etc.
  - `verificacao.valores_de_fonte(*fontes) -> list[float]` — percorre dicts/listas e devolve todo float `x` como `x*100` (decimal → %) e `x` (já em %); ignora bool e int > 1000 (patrimônio).
  - `verificacao.numeros_sem_fonte(texto: str, *fontes) -> list[str]` — trechos cujo valor não bate com nenhum candidato dentro de `0.5 * 10**-casas + 1e-9`; também aceita o valor absoluto (ex.: "queda de 0,8 p.p." contra `-0.008`).
  - `ensaio.chave_pergunta(texto: str) -> str` — minúsculas, sem acento, espaços colapsados, sem pontuação final.
  - `ensaio.Ensaio(pasta: Path)`: `gravar(cid, pergunta, resposta: dict)`, `buscar(cid, pergunta) -> dict | None`; arquivo `ensaio/<cid>.json`. `ensaio.modo() -> str` lê `DEMO_ENSAIO` (`""`, `"gravar"`, `"reproduzir"`).
  - `chat.FERRAMENTAS: list[dict]` — duas tools no formato Chat Completions: `simular_carteira` (`pesos`: object de série → number, descrição listando as 8 séries simuláveis e dizendo que é normalizado para soma 1) e `propor_nota` (`titulo`, `texto`).
  - `chat.MAX_RODADAS = 4`.
  - `chat.simular(pesos: dict, ficha: dict) -> dict` — valida (séries simuláveis, pesos ≥ 0, 2..20 com peso), normaliza, chama `resumo_motor`, devolve `{"pesos", "carteira_base", "perfil_proximo", "classes_da_carteira", "comparacao_fronteira", "diferenca": {"retorno","volatilidade","sharpe"}}` (nova − atual). Entrada inválida → `ValueError` com mensagem em pt-BR.
  - `chat.prompt_de_sistema(kb: dict) -> str` — `prompt.md` + `"\n\n## Base de conhecimento do cliente (JSON)\n"` + `json.dumps(kb, ensure_ascii=False, default=str)`.
  - `chat.responder(cid: str, mensagens: list[dict], llm: LLM | None = None, raiz=RAIZ_DADOS, ensaio: Ensaio | None = None) -> dict` — `mensagens` = `[{"papel": "banker"|"assistente", "texto"}]` (última é do banker; 1..30 itens; texto ≤ 4000 chars, senão `MotorErro(code="entrada_invalida")`). Devolve `{"resposta","simulacoes","nota_proposta","numeros_sem_fonte","origem","modelo"}`. Sem LLM → `MotorErro(code="chave_ausente")` (salvo ensaio com resposta gravada → devolve com `origem="ensaio"`). Exceção da LLM → ensaio se houver, senão `MotorErro(code="llm_indisponivel", details={"tipo": type(e).__name__})` (nunca `str(e)`). Em modo `gravar`, grava a resposta. Em modo `reproduzir`, busca antes de chamar a LLM.

`prompt.md` deve cobrir, em português, todas as regras de DESIGN §5.3 e mais: quem fala é o banker; a base de conhecimento abaixo é a única fonte sobre o cliente; números só do JSON ou de `simular_carteira` (citar com 1 ou 2 casas como estão); janela e r_f do JSON; "alvo do BTG = CDI + target (prospectivo, material Portfolio Solutions nov/26, p. 18)" × "retorno histórico 2015–2026"; carteiras-modelo ficam abaixo do alvo no histórico; piso de 10% e regra de suitability são do grupo; `perfil_proximo` compara só volatilidade; nunca prometer retorno; ao sugerir mudança, terminar com "Sugestão para discussão com o cliente; não é recomendação (Res. CVM 20/2021)."; quando o banker pedir "anote/registre/salve", chamar `propor_nota` e dizer que a nota aguarda confirmação; para "e se…", montar os pesos completos (todas as séries com peso) e chamar `simular_carteira`; respostas ≤ 8 linhas, no máximo 1 lista.

- [ ] **Step 1: Write the failing tests**

`tests/test_verificacao.py`:
```python
from demo_clientes.verificacao import numeros_citados, numeros_sem_fonte

def test_extrai_percentuais_e_pp():
    v = numeros_citados("Retorno de 11,65% ao ano, ganho de 0,44 p.p. e queda de -0.8pp; 7%.")
    assert [(round(x, 4), c) for _, x, c in v] == [(11.65, 2), (0.44, 2), (-0.8, 1), (7.0, 0)]

def test_confere_contra_fontes():
    fontes = {"carteira_base": {"retorno": 0.1165, "volatilidade": 0.064}, "ganho": 0.0044, "vol_esperada": 0.07}
    assert numeros_sem_fonte("Retorno de 11,65%, vol. de 6,4%, ganho de 0,44 p.p., perfil de 7%.", fontes) == []
    assert numeros_sem_fonte("Retorno de 13,2%.", fontes) == ["13,2%"]

def test_arredondamento_pelas_casas_citadas():
    assert numeros_sem_fonte("cerca de 12%", {"r": 0.1165}) == []
    assert numeros_sem_fonte("cerca de 11,7%", {"r": 0.1165}) == []
    assert numeros_sem_fonte("cerca de 11,8%", {"r": 0.1165}) == ["11,8%"]

def test_sinal_e_ignora_patrimonio():
    assert numeros_sem_fonte("caiu 0,8 p.p.", {"d": -0.008}) == []
    assert numeros_sem_fonte("100%", {"patrimonio": 25_000_000, "soma": 1.0}) == []
```

`tests/test_ensaio.py`:
```python
from demo_clientes.ensaio import Ensaio, chave_pergunta

def test_chave_normaliza():
    assert chave_pergunta("  Como EXPLICO a carteira?? ") == chave_pergunta("como explico a carteira")

def test_grava_e_busca(tmp_path):
    e = Ensaio(tmp_path)
    e.gravar("c1", "Oi?", {"resposta": "olá"})
    assert e.buscar("c1", "oi") == {"resposta": "olá"} and e.buscar("c1", "outra") is None
```

`tests/test_chat.py`:
```python
import pytest
from demo_clientes import chat, gerador
from demo_clientes.ensaio import Ensaio
from demo_clientes.llm import Chamada, Resposta
from montecarlo.erros import MotorErro

class LLMFalsa:
    modelo = "falsa"
    def __init__(self, roteiro):
        self.roteiro, self.recebidas = list(roteiro), []
    def completar(self, mensagens, ferramentas):
        self.recebidas.append((mensagens, ferramentas))
        if isinstance(self.roteiro[0], Exception):
            raise self.roteiro.pop(0)
        return self.roteiro.pop(0)

@pytest.fixture(scope="module")
def raiz(tmp_path_factory):
    r = tmp_path_factory.mktemp("dados")
    gerador.gerar(raiz=r)
    return r

PERGUNTA = [{"papel": "banker", "texto": "Por que o Carlos está fora do perfil?"}]

def test_resposta_direta_com_numeros_conferidos(raiz):
    from demo_clientes.contexto import kb_completa
    vol = kb_completa("carlos-almeida", raiz)["contexto"]["carteira_base"]["volatilidade"]
    llm = LLMFalsa([Resposta(texto=f"A volatilidade é {vol*100:.2f}%.".replace(".", ",", 1), chamadas=[])])
    r = chat.responder("carlos-almeida", PERGUNTA, llm=llm, raiz=raiz)
    assert r["origem"] == "openai" and r["numeros_sem_fonte"] == [] and r["simulacoes"] == []
    sistema = llm.recebidas[0][0][0]
    assert sistema["role"] == "system" and "carlos-almeida" in sistema["content"] and "problema_plantado" not in sistema["content"]
    assert llm.recebidas[0][0][-1] == {"role": "user", "content": PERGUNTA[0]["texto"]}

def test_simulacao_pelo_motor(raiz):
    pesos = {"CDI": 0.75, "IMA-B5": 0.10, "IMA-B": 0.15}
    llm = LLMFalsa([
        Resposta(texto=None, chamadas=[Chamada("t1", "simular_carteira", {"pesos": pesos})]),
        Resposta(texto="Simulei a carteira sem bolsa.", chamadas=[]),
    ])
    r = chat.responder("carlos-almeida", [{"papel": "banker", "texto": "E se tirarmos o IBOV?"}], llm=llm, raiz=raiz)
    s = r["simulacoes"][0]
    assert s["pesos"] == pesos and s["perfil_proximo"]["id"] == "P1" and s["diferenca"]["volatilidade"] < 0
    tool_msg = llm.recebidas[1][0][-1]
    assert tool_msg["role"] == "tool" and tool_msg["tool_call_id"] == "t1"

def test_simulacao_invalida_volta_como_erro_para_a_llm(raiz):
    llm = LLMFalsa([
        Resposta(texto=None, chamadas=[Chamada("t1", "simular_carteira", {"pesos": {"PETR4": 1.0}})]),
        Resposta(texto="Não consegui simular PETR4.", chamadas=[]),
    ])
    r = chat.responder("carlos-almeida", PERGUNTA, llm=llm, raiz=raiz)
    assert r["simulacoes"] == [] and "PETR4" in llm.recebidas[1][0][-1]["content"]

def test_nota_proposta_nao_grava(raiz):
    from demo_clientes import kb
    antes = len(kb.ler_anotacoes("carlos-almeida", raiz))
    llm = LLMFalsa([
        Resposta(texto=None, chamadas=[Chamada("t1", "propor_nota", {"titulo": "Sucessão", "texto": "Agendar especialista."})]),
        Resposta(texto="Deixei a nota para você confirmar.", chamadas=[]),
    ])
    r = chat.responder("carlos-almeida", [{"papel": "banker", "texto": "Anote: agendar sucessão"}], llm=llm, raiz=raiz)
    assert r["nota_proposta"] == {"titulo": "Sucessão", "texto": "Agendar especialista."}
    assert len(kb.ler_anotacoes("carlos-almeida", raiz)) == antes

def test_limite_de_rodadas(raiz):
    laco = [Resposta(texto=None, chamadas=[Chamada(f"t{i}", "propor_nota", {"titulo": "x", "texto": "y"})]) for i in range(chat.MAX_RODADAS)]
    llm = LLMFalsa([*laco, Resposta(texto="fim", chamadas=[])])
    r = chat.responder("carlos-almeida", PERGUNTA, llm=llm, raiz=raiz)
    assert r["resposta"] == "fim" and llm.recebidas[-1][1] == []   # última rodada sem ferramentas

def test_sem_chave_e_falha_com_ensaio(raiz, tmp_path):
    with pytest.raises(MotorErro) as e:
        chat.responder("carlos-almeida", PERGUNTA, llm=None, raiz=raiz)
    assert e.value.code == "chave_ausente"
    ens = Ensaio(tmp_path)
    ens.gravar("carlos-almeida", PERGUNTA[0]["texto"], {"resposta": "gravada", "simulacoes": [], "nota_proposta": None,
                                                        "numeros_sem_fonte": [], "origem": "openai", "modelo": "x"})
    r = chat.responder("carlos-almeida", PERGUNTA, llm=LLMFalsa([RuntimeError("sk-segredo caiu")]), raiz=raiz, ensaio=ens)
    assert r["origem"] == "ensaio" and r["resposta"] == "gravada"
    with pytest.raises(MotorErro) as e2:
        chat.responder("carlos-almeida", PERGUNTA, llm=LLMFalsa([RuntimeError("sk-segredo caiu")]), raiz=raiz)
    assert e2.value.code == "llm_indisponivel" and "sk-segredo" not in str(e2.value.details) and "sk-segredo" not in e2.value.message

def test_entrada_invalida(raiz):
    with pytest.raises(MotorErro) as e:
        chat.responder("carlos-almeida", [{"papel": "assistente", "texto": "x"}], llm=LLMFalsa([]), raiz=raiz)
    assert e.value.code == "entrada_invalida"
```
- [ ] **Step 2: Run, confirm fail.**
- [ ] **Step 3: Implement** the five files per Interfaces. Loop core:
```python
def responder(cid, mensagens, llm=None, raiz=RAIZ_DADOS, ensaio=None):
    _validar(mensagens)
    pergunta = mensagens[-1]["texto"]
    modo = modo_ensaio()
    if ensaio and modo == "reproduzir" and (g := ensaio.buscar(cid, pergunta)):
        return {**g, "origem": "ensaio"}
    k = kb_completa(cid, raiz)               # ClienteDesconhecido sobe com 404
    if llm is None:
        if ensaio and (g := ensaio.buscar(cid, pergunta)):
            return {**g, "origem": "ensaio"}
        raise MotorErro("Assistente indisponível: configure OPENAI_API_KEY em backend/.env.", code="chave_ausente")
    msgs = [{"role": "system", "content": prompt_de_sistema(k)}] + [
        {"role": "user" if m["papel"] == "banker" else "assistant", "content": m["texto"]} for m in mensagens]
    simulacoes, nota = [], None
    try:
        for rodada in range(MAX_RODADAS + 1):
            r = llm.completar(msgs, FERRAMENTAS if rodada < MAX_RODADAS else [])
            if not r.chamadas:
                break
            msgs.append({"role": "assistant", "content": r.texto or "", "tool_calls": [
                {"id": c.id, "type": "function", "function": {"name": c.nome, "arguments": json.dumps(c.argumentos, ensure_ascii=False)}}
                for c in r.chamadas]})
            for c in r.chamadas:
                saida = _executar(c, k["ficha"], simulacoes)   # devolve dict; erros viram {"erro": "..."}
                if c.nome == "propor_nota" and "erro" not in saida:
                    nota = {"titulo": c.argumentos["titulo"], "texto": c.argumentos["texto"]}
                msgs.append({"role": "tool", "tool_call_id": c.id, "content": json.dumps(saida, ensure_ascii=False, default=str)})
    except MotorErro:
        raise
    except Exception as e:  # rede, chave inválida, limite
        if ensaio and (g := ensaio.buscar(cid, pergunta)):
            return {**g, "origem": "ensaio"}
        raise MotorErro("O assistente não respondeu (OpenAI indisponível).", code="llm_indisponivel",
                        details={"tipo": type(e).__name__}) from None
    texto = (r.texto or "").strip()
    saida = {"resposta": texto, "simulacoes": simulacoes, "nota_proposta": nota,
             "numeros_sem_fonte": numeros_sem_fonte(texto, k, simulacoes, PARAMETROS_CONHECIDOS),
             "origem": "openai", "modelo": llm.modelo}
    if ensaio and modo == "gravar":
        ensaio.gravar(cid, pergunta, saida)
    return saida
```
`PARAMETROS_CONHECIDOS` = `{"peso_minimo": 0.10, "concentracao": 0.40, "desvio_classe": 0.05, "ganho_fronteira": 0.01}`.
- [ ] **Step 4: Run, confirm pass.**
- [ ] **Step 5: Gate** — idem Task 1.

---

### Task 4: Rotas `/clientes` e app da demo

**Files:**
- Create: `backend/demo_clientes/rotas.py`, `backend/demo_clientes/app.py`, `backend/demo_clientes/README.md` (como rodar, gerar, gravar ensaio e remover)
- Test: `backend/demo_clientes/tests/test_rotas.py`

**Interfaces:**
- Consumes: Tasks 1–3.
- Produces (contrato DESIGN §6, exato):
  - `GET /clientes` → `{"clientes": [{"id","nome","idade","profissao","cidade","patrimonio_total","perfil_declarado","perfil_carteira","alertas": [{"id","titulo","severidade"}]}], "llm": llm.status()}`; ordem por perfil declarado.
  - `GET /clientes/{id}` → `{"ficha","historico","anotacoes","contexto","alertas"}` (= `kb_completa`).
  - `POST /clientes/{id}/chat` corpo `{"mensagens": [...]}` → saída de `chat.responder`.
  - `POST /clientes/{id}/anotacoes` corpo `{"titulo","texto"}` → nota gravada.
  - `rotas.RAIZ` (variável de módulo, `kb.RAIZ_DADOS` por padrão) e `rotas.ENSAIO` (`Ensaio(Path(__file__).parent / "ensaio")`) para os testes trocarem; `rotas.obter_llm` (função, padrão `llm.llm_do_ambiente`) idem.
  - `app.py`: `llm.carregar_env()`; `from montecarlo.api import app, STATUS_POR_CODIGO`; `STATUS_POR_CODIGO.update({"cliente_desconhecido": 404, "chave_ausente": 503, "llm_indisponivel": 502, "entrada_invalida": 400})`; `app.include_router(rotas.router)`; erros de `ValueError` em anotações viram `MotorErro(code="entrada_invalida")`.

- [ ] **Step 1: Write the failing test** (`tests/test_rotas.py`):
```python
import pytest
from fastapi.testclient import TestClient
from demo_clientes import gerador, rotas
from demo_clientes.app import app
from demo_clientes.llm import Resposta

@pytest.fixture
def cli(tmp_path, monkeypatch):
    gerador.gerar(raiz=tmp_path)
    monkeypatch.setattr(rotas, "RAIZ", tmp_path)
    monkeypatch.setattr(rotas, "ENSAIO", None)
    return TestClient(app)

def test_api_original_continua(cli):
    assert cli.get("/saude").json() == {"status": "ok"}

def test_lista(cli, monkeypatch):
    monkeypatch.setattr(rotas, "obter_llm", lambda: None)
    r = cli.get("/clientes").json()
    assert [c["perfil_declarado"] for c in r["clientes"]] == ["P1", "P2", "P3", "P4", "P5"]
    assert r["llm"]["configurado"] in (True, False) and "OPENAI" not in str(r)

def test_detalhe_e_404(cli):
    d = cli.get("/clientes/carlos-almeida").json()
    assert set(d) == {"ficha", "historico", "anotacoes", "contexto", "alertas"}
    e = cli.get("/clientes/nao-existe")
    assert e.status_code == 404 and e.json()["code"] == "cliente_desconhecido"

def test_chat_sem_chave_503(cli, monkeypatch):
    monkeypatch.setattr(rotas, "obter_llm", lambda: None)
    r = cli.post("/clientes/carlos-almeida/chat", json={"mensagens": [{"papel": "banker", "texto": "oi"}]})
    assert r.status_code == 503 and r.json()["code"] == "chave_ausente"

def test_chat_com_llm_falsa(cli, monkeypatch):
    class F:
        modelo = "falsa"
        def completar(self, m, f): return Resposta(texto="Olá.", chamadas=[])
    monkeypatch.setattr(rotas, "obter_llm", lambda: F())
    r = cli.post("/clientes/carlos-almeida/chat", json={"mensagens": [{"papel": "banker", "texto": "oi"}]})
    assert r.status_code == 200 and r.json()["resposta"] == "Olá." and r.json()["modelo"] == "falsa"

def test_anotacao(cli):
    r = cli.post("/clientes/carlos-almeida/anotacoes", json={"titulo": "Revisão", "texto": "Em 3 meses"})
    assert r.status_code == 200 and r.json()["origem"] == "chat"
    assert cli.get("/clientes/carlos-almeida").json()["anotacoes"][-1]["titulo"] == "Revisão"
    assert cli.post("/clientes/carlos-almeida/anotacoes", json={"titulo": "", "texto": "x"}).status_code == 400
```
- [ ] **Step 2: Run, confirm fail.**
- [ ] **Step 3: Implement** `rotas.py` (`APIRouter(prefix="/clientes", tags=["demo clientes"])`, modelos pydantic `Mensagem{papel: Literal["banker","assistente"], texto: str}`, `ChatPedido{mensagens: list[Mensagem]}`, `NotaPedido{titulo: str, texto: str}`; handlers chamam as funções com `RAIZ`, `ENSAIO`, `obter_llm()` lidos em tempo de chamada) e `app.py`.
- [ ] **Step 4: Run, confirm pass**; subir `uvicorn demo_clientes.app:app --port 8001` em background, `curl` em `/clientes` e `/clientes/carlos-almeida`, derrubar.
- [ ] **Step 5: Gate** — idem Task 1.

---

### Task 5: Frontend — aba Clientes, página do cliente com assistente, Monte Carlo com `?cliente=`

**Files:**
- Create: `frontend/src/clientes/tipos.ts`, `apiClientes.ts`, `formato.ts`, `ClientesPage.tsx`, `ClientePage.tsx`, `Assistente.tsx`, `clientes.css`
- Modify (só trechos `DEMO clientes`): `frontend/src/App.tsx`, `frontend/src/components/Casca.tsx` (ABAS), `frontend/src/pages/MonteCarlo.tsx`

**Interfaces:**
- Consumes: contrato HTTP da Task 4 (DESIGN §6); `API_URL`, `ApiError`, `comoApiError`, `ehAbort` de `src/api.ts`; `Casca`, `Estado` de `src/components`; classes `.card`, `.card-titulo`, `.btn`, `.btn-primario`, `.btn-pequeno`, `.link`, `.ajuda`, `.selo`, `.avancado`, `.sel-numeros`, `.sel-pesos`, `.sel-trilho`, `.sel-barra` de `styles/app.css`; tokens de `styles/tokens.css` (`--btg-*`, `--neutro-*`, `--alerta`, `--alerta-fundo`, `--aviso-*`, `--fundo`, `--superficie`, `--texto`, `--texto-suave`, `--raio`, `--sombra`, `--selecionado-fundo`).
- Produces:
  - `tipos.ts`: `ClienteResumo`, `ListaClientes`, `Alerta`, `Ficha`, `RegistroHistorico`, `Anotacao`, `ContextoCliente`, `ClienteDetalhe`, `MensagemChat {papel: "banker"|"assistente"; texto: string; extra?: RespostaChat}`, `Simulacao`, `RespostaChat` — campos exatamente como DESIGN §6.
  - `apiClientes.ts`: `listarClientes(sinal?)`, `obterCliente(id, sinal?)`, `conversar(id, mensagens: {papel, texto}[], sinal?)`, `salvarNota(id, titulo, texto)`; mesma forma de erro de `api.ts` (`ApiError` com `code`; `fetch` falho → `sem_conexao`). Como `pedir` não é exportado, reimplementar um `pedirDemo<T>` local de 30 linhas com o mesmo comportamento.
  - Rotas: `/clientes` → `ClientesPage`; `/clientes/:id` → `ClientePage`.
  - ABAS: `{ rotulo: "Clientes", para: "/clientes" }` como **primeira** aba.

Comportamento:
- `ClientesPage`: `Casca titulo="Clientes" subtitulo="Carteira fictícia do banker; dados gerados para a demonstração"`; faixa "Dados fictícios"; tabela (`.tabela` ou cards) com nome (link), "idade · profissão · cidade", patrimônio (`R$ 25 mi`), "P1 declarado → P3 pela carteira" (destacado quando diferente), selos dos alertas (alta → `--alerta`); estados carregando/erro com `Estado`.
- `ClientePage`: duas colunas (`grid-template-columns: minmax(320px, 2fr) 3fr`, uma coluna abaixo de 900 px). Esquerda "Resumo": faixa "Dados fictícios"; nome, idade, profissão, cidade, família; perfil declarado + "Regra de suitability do grupo" (pontos); patrimônio total e investido; horizonte; liquidez; objetivos; carteira por classe × perfil BTG (barras pareadas por classe usando `contexto.classes_da_carteira` e `contexto.perfil_btg.classes_na_base`, com rótulos em %; nota curta: "perfil do BTG mapeado nas séries da base; Retorno absoluto conta como pós-fixado"); números da carteira (retorno, vol., Sharpe da `carteira_base`); alertas (título + detalhe); botão "Abrir no Monte Carlo" → `/carteira/monte-carlo?cliente=<id>`; `<details className="avancado">` "Histórico e anotações (N)". Direita: `<Assistente>`.
- `Assistente` (props `cliente: ClienteDetalhe`, `llmConfigurado: boolean`, `aoSalvarNota: () => void`): lista de mensagens (banker à direita, assistente à esquerda, `white-space: pre-wrap`); 3 sugestões geradas a partir dos alertas (1ª: "Como explico ao cliente o alerta \"<título do 1º alerta>\"?"; 2ª: uma "E se…" coerente com o alerta — ex.: "E se reduzirmos a renda variável à metade?"; 3ª: "Anote que o cliente quer revisar a carteira em 3 meses."); `textarea` (Enter envia, Shift+Enter quebra linha) + botão "Enviar"; "Pensando…" durante a chamada (AbortController no unmount); para cada simulação da resposta, mini-tabela Retorno / Volatilidade / Sharpe "atual → simulada" (atual = `cliente.contexto.carteira_base`) e o perfil pela carteira simulada; se `nota_proposta`, cartão "Salvar na base do cliente?" com título/texto e botões "Salvar" (chama `salvarNota`, depois `aoSalvarNota()` recarrega o cliente, cartão vira "Nota salva") e "Descartar"; selo por resposta: "números conferidos" ou "N números sem fonte" (lista no `title`) e "ensaio" quando `origem === "ensaio"`; erro `chave_ausente` → aviso "Assistente indisponível: configure OPENAI_API_KEY em backend/.env"; outros erros → mensagem do `ApiError`. Se `llmConfigurado` for falso, a caixa continua habilitada (o ensaio pode responder) mas mostra o aviso acima.
- `MonteCarlo.tsx` (trechos DEMO): lê `?cliente=` com `useSearchParams`; depois que `/series` carrega e o form é preenchido vazio, se houver cliente, busca `obterCliente`, monta `pesosPct` com `String(Math.round(w * 10000) / 100)` para cada série (vazio para as ausentes) e guarda o nome; acima da `.mc-grade` mostra `<p className="ajuda">Carteira de {nome} (dados fictícios) · <Link to={`/clientes/${id}`}>voltar ao cliente</Link></p>`. Falha ao buscar → ignora (tela segue vazia).
- `clientes.css` importado pelas páginas da demo; só `var(--…)`; nenhuma cor hex.

- [ ] **Step 1:** Ler `src/api.ts`, `src/components/Casca.tsx`, `src/pages/MonteCarlo.tsx`, `src/components/CarteiraSelecionada.tsx`, `src/styles/app.css` e `tokens.css` para seguir os padrões.
- [ ] **Step 2:** Criar `tipos.ts` e `apiClientes.ts`; `npm run build` compila.
- [ ] **Step 3:** Criar `ClientesPage`, `ClientePage`, `Assistente`, `formato.ts` (`moeda(25e6) → "R$ 25 mi"`, `pct(0.1165, 2) → "11,65%"`, `pp(0.0044) → "+0,44 p.p."`), `clientes.css`; editar `App.tsx` e `Casca.tsx` com os marcadores.
- [ ] **Step 4:** Editar `MonteCarlo.tsx` com os marcadores.
- [ ] **Step 5:** `npm run build` e `npm run lint` sem erro nem aviso novo; `backend .venv\Scripts\python.exe -m pytest tests/test_docs.py -q` passa (sem hex em `pages/`, `components/`, `App.tsx`); `diff` de cada arquivo editado contra `backend/demo_clientes/pre-demo/` mostra só trechos entre marcadores.

---

### Task 6: Integração ponta a ponta no navegador (sem chave)

**Files:**
- Create: `backend/demo_clientes/remover.sh`; scratchpad: script de captura `shot-demo.mjs` (Chrome headless via CDP, como `shot8.mjs` no scratchpad da sessão).

- [ ] **Step 1:** Parar o uvicorn atual da porta 8000 e subir `uvicorn demo_clientes.app:app --port 8000` (backend/); `npm run dev` segue na 5173.
- [ ] **Step 2:** Capturar: `/clientes`; `/clientes/carlos-almeida`; envio de uma pergunta sem chave (aviso "Assistente indisponível"); "Abrir no Monte Carlo" → tabela preenchida com a carteira do Carlos e "Carteira de Carlos Almeida"; clicar "Gerar fronteira" → gráfico. Olhar cada captura.
- [ ] **Step 3:** `remover.sh`: confere (com `diff`) que os 3 arquivos só diferem das cópias de `pre-demo/` em trechos marcados, restaura as cópias, apaga `frontend/src/clientes/` e por fim `backend/demo_clientes/`. **Não executar**; testar a checagem num diretório temporário copiado.
- [ ] **Step 4:** Corrigir o que a integração quebrar; repetir as capturas.

---

### Task 7: Com a chave — modelo, narrativa, ensaio gravado

Pré-requisito: `backend/.env` com `OPENAI_API_KEY` preenchida pelo usuário.

- [ ] **Step 1:** Listar os modelos que a chave acessa (`openai.OpenAI().models.list()`, imprimir só os ids) e escolher o mais capaz da família de chat com tools com latência adequada; gravar em `llm.MODELO_PADRAO` (sem escrever a chave em lugar algum).
- [ ] **Step 2:** `python -m demo_clientes.gerador --narrativa` (históricos escritos pela LLM, sem números novos; conferir com `test_template_sem_numeros_novos` adaptado aos arquivos reais).
- [ ] **Step 3:** `DEMO_ENSAIO=gravar`: para cada cliente, as 3 sugestões da tela + 1 pergunta livre; registrar respostas, `numeros_sem_fonte` e tempo.
- [ ] **Step 4:** Ajustar `prompt.md` até nenhuma resposta ter número sem fonte, nenhuma chamar a carteira-modelo de "abaixo do alvo" sem a ressalva, toda sugestão de mudança trazer a ressalva CVM e toda "E se" chamar `simular_carteira`. Regravar o ensaio.

### Task 8: Revisão adversária e entrega

- [ ] **Step 1:** Revisores independentes (código e segurança da chave; números e prompt; tela "o básico primeiro"; testes) tentam refutar: chave fora do `.env` (bundle `dist/`, logs, respostas de erro), número sem fonte, alerta errado, edição fora dos marcadores, arquivo da demo no `git status`.
- [ ] **Step 2:** Corrigir os achados confirmados; `pytest` (194 + demo), `npm run build`, `npm run lint`, capturas finais.
- [ ] **Step 3:** Roteiro de 2 minutos para a apresentação (cliente, pergunta, simulação, nota) em `demo_clientes/README.md`.
