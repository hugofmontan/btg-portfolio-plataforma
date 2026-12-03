"""Base de conhecimento (KB) de cada cliente fictício, em arquivos (DESIGN §10).

Uma pasta por cliente em `dados/<id>/`:
- `ficha.json`: cadastro, liquidez, objetivos, suitability, perfil declarado e carteira;
- `notas/AAAA-MM-DD-<slug>.md`: notas tipadas com frontmatter YAML (`id`, `tipo`, `data`, `titulo`,
  `resumo` de uma linha, `links`, `origem`) e o texto em Markdown. Números do motor nunca ficam em nota;
- `indice.json`: `[{id, tipo, data, titulo, resumo}]`, regenerado a cada gravação (é o que vai no prompt);
- `memoria.md`: fatos consolidados do cliente em lista (≤ 1,5 KB), reescrita só quando o banker aprova uma nota.

Legado (antes de 26/11/2026): `historico/*.md` (`# título`, linha `data:`) e `anotacoes.jsonl`. Quem ainda
os grava é o `gerador`; `ler_notas` os lê como notas (`tipo` pelo slug) e `migrar_kb` os converte de vez.

Os arquivos são gravados em UTF-8 com quebra de linha `\\n` em qualquer sistema. Toda função recebe
`raiz` para os testes usarem uma pasta temporária.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import date
from pathlib import Path

from montecarlo.erros import MotorErro

RAIZ_DADOS = Path(__file__).parent / "dados"
LIMITE_ANOTACAO = 2000
# nota que o banker sobe na aba Agente (texto colado ou arquivo .md/.txt): cabe uma ata de reunião
LIMITE_NOTA_BANKER = 20000
LIMITE_RESUMO = 140          # caracteres da linha `resumo`
LIMITE_MEMORIA = 1536        # bytes de `memoria.md` (1,5 KB)
TIPOS_NOTA = ("objetivo", "restricao", "evento", "reuniao", "decisao", "anotacao")
ORIGENS_NOTA = ("gerador", "banker", "chat")
LINK_FICHA = {"tipo": "ficha", "alvo": "ficha"}

_ID = re.compile(r"[a-z0-9-]{1,40}")
_SLUG = re.compile(r"[a-z0-9-]{1,60}")
_DATA = re.compile(r"\d{4}-\d{2}-\d{2}")
_NOTA_ID = re.compile(r"\d{4}-\d{2}-\d{2}-[a-z0-9-]{1,80}")
_ALVO = re.compile(r"[a-z0-9_-]{1,90}")
_FRONTMATTER = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?(.*)\Z", re.DOTALL)
_FRASE = re.compile(r"(?<=[.!?])\s+")
_PALAVRA = re.compile(r"\w+")
# Tipo da nota legada pelo slug do arquivo do histórico (gerador: reuniao-de-suitability, ligacao, evento-de-vida).
_TIPO_POR_SLUG = (("reuniao", "reuniao"), ("ligacao", "decisao"), ("evento", "evento"))


class ClienteDesconhecido(MotorErro):
    def __init__(self, cid: str):
        super().__init__(f"Cliente '{cid}' não existe na base da demo.", code="cliente_desconhecido", details={"id": cid})


def _pasta(cid: str, raiz: Path) -> Path:
    if not isinstance(cid, str) or not _ID.fullmatch(cid):
        raise ClienteDesconhecido(str(cid))
    p = Path(raiz) / cid
    if not (p / "ficha.json").is_file():
        raise ClienteDesconhecido(cid)
    return p


def pasta_cliente(cid: str, raiz: Path = RAIZ_DADOS) -> Path:
    """A pasta `dados/<id>/` (ClienteDesconhecido se não houver ficha)."""
    return _pasta(cid, raiz)


def _escrever(caminho: Path, conteudo: str) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(conteudo, encoding="utf-8", newline="\n")


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def slug(texto: str) -> str:
    """"Reunião anual: objetivos" → "reuniao-anual-objetivos" (minúsculas, sem acento, até 60 caracteres)."""
    s = re.sub(r"[^a-z0-9]+", "-", _sem_acento(str(texto)).lower()).strip("-")
    return s[:60].rstrip("-") or "nota"


def resumo_basico(texto: str, limite: int = LIMITE_RESUMO) -> str:
    """A primeira frase do texto, numa linha, cortada em `limite` caracteres com "…" quando passa."""
    plano = " ".join(str(texto).split())
    primeira = _FRASE.split(plano, maxsplit=1)[0] if plano else ""
    if len(primeira) <= limite:
        return primeira
    corte = primeira[: limite - 1]
    if " " in corte:
        corte = corte[: corte.rfind(" ")]
    return corte.rstrip(" ,;:") + "…"


# ----------------------------------------------------------------------------- ficha


def ids_clientes(raiz: Path = RAIZ_DADOS) -> list[str]:
    """Ids das pastas que têm `ficha.json`, em ordem alfabética."""
    raiz = Path(raiz)
    if not raiz.is_dir():
        return []
    return sorted(p.name for p in raiz.iterdir() if p.is_dir() and _ID.fullmatch(p.name) and (p / "ficha.json").is_file())


def ler_ficha(cid: str, raiz: Path = RAIZ_DADOS) -> dict:
    return json.loads((_pasta(cid, raiz) / "ficha.json").read_text(encoding="utf-8"))


def gravar_ficha(ficha: dict, raiz: Path = RAIZ_DADOS) -> Path:
    """Grava `<raiz>/<ficha["id"]>/ficha.json` (cria a pasta) e devolve o caminho."""
    cid = ficha.get("id")
    if not isinstance(cid, str) or not _ID.fullmatch(cid):
        raise ValueError(f"Id de cliente inválido: {cid!r} (use letras minúsculas, dígitos e hífen, até 40).")
    caminho = Path(raiz) / cid / "ficha.json"
    _escrever(caminho, json.dumps(ficha, ensure_ascii=False, indent=2) + "\n")
    return caminho


# ------------------------------------------------------------------------ frontmatter


def _escalar(valor: str):
    """Valor escalar do frontmatter: texto entre aspas duplas é JSON; entre simples, literal; o resto, como está."""
    v = valor.strip()
    if v.startswith('"'):
        return json.loads(v)
    if len(v) >= 2 and v.startswith("'") and v.endswith("'"):
        return v[1:-1]
    return v


def _mapa_em_linha(trecho: str) -> dict:
    """`{tipo: ficha, alvo: ficha}` (YAML em fluxo) ou um objeto JSON → dict."""
    s = trecho.strip()
    try:
        valor = json.loads(s)
        if isinstance(valor, dict):
            return valor
    except ValueError:
        pass
    if not (s.startswith("{") and s.endswith("}")):
        raise ValueError(f"Link do frontmatter fora do formato {{tipo: …, alvo: …}}: {trecho!r}.")
    saida = {}
    for par in s[1:-1].split(","):
        chave, sep, v = par.partition(":")
        if not sep:
            raise ValueError(f"Link do frontmatter fora do formato {{tipo: …, alvo: …}}: {trecho!r}.")
        saida[chave.strip().strip('"\'')] = _escalar(v)
    return saida


def analisar_nota(conteudo: str, id_padrao: str | None = None) -> dict:
    """Nota em Markdown com frontmatter → `{id, tipo, data, titulo, resumo, links, origem, texto}`.

    Lê o subconjunto de YAML que `serializar_nota` escreve: `chave: valor` (valor plano ou JSON entre
    aspas) e `links` como lista de mapas em fluxo (`- {tipo: x, alvo: y}`) ou em bloco (`- tipo: x` /
    `  alvo: y`). Frontmatter ausente, linha fora do formato ou campo inválido → `ValueError`.
    """
    m = _FRONTMATTER.match(conteudo)
    if not m:
        raise ValueError("Nota sem frontmatter YAML (bloco entre linhas '---').")
    cabecalho, texto = m.group(1), m.group(2)
    campos: dict = {}
    links: list[dict] = []
    em_links, item = False, None
    for linha in cabecalho.splitlines():
        if not linha.strip():
            continue
        if em_links and linha[0] in " -":
            s = linha.strip()
            if s.startswith("- "):
                s = s[2:].strip()
                if s.startswith("{"):
                    links.append(_mapa_em_linha(s))
                    item = None
                else:
                    chave, sep, v = s.partition(":")
                    if not sep:
                        raise ValueError(f"Link do frontmatter fora do formato: {linha!r}.")
                    item = {chave.strip(): _escalar(v)}
                    links.append(item)
            else:
                chave, sep, v = s.partition(":")
                if not sep or item is None:
                    raise ValueError(f"Link do frontmatter fora do formato: {linha!r}.")
                item[chave.strip()] = _escalar(v)
            continue
        em_links = False
        chave, sep, v = linha.partition(":")
        if not sep or linha[0] in " \t":
            raise ValueError(f"Linha do frontmatter sem 'chave: valor': {linha!r}.")
        chave = chave.strip()
        if chave == "links":
            em_links = True
            v = v.strip()
            if v and v != "[]":
                lista = json.loads(v)
                if not isinstance(lista, list):
                    raise ValueError("`links` precisa ser uma lista.")
                links = lista
            continue
        campos[chave] = _escalar(v)
    nota = {
        "id": campos.get("id") or id_padrao or "",
        "tipo": campos.get("tipo", ""),
        "data": str(campos.get("data", "")),
        "titulo": campos.get("titulo", ""),
        "resumo": campos.get("resumo", ""),
        "links": links,
        "origem": campos.get("origem", ""),
        "texto": texto.strip(),
    }
    _validar_nota(nota)
    return nota


def _validar_nota(n: dict) -> None:
    if n.get("tipo") not in TIPOS_NOTA:
        raise ValueError(f"O tipo da nota é inválido: {n.get('tipo')!r}; use um de {', '.join(TIPOS_NOTA)}.")
    if not isinstance(n.get("data"), str) or not _DATA.fullmatch(n["data"]):
        raise ValueError(f"A data da nota está fora do formato AAAA-MM-DD: {n.get('data')!r}.")
    if not isinstance(n.get("id"), str) or not _NOTA_ID.fullmatch(n["id"]):  # depois da data: o id nasce dela
        raise ValueError(f"O id da nota é inválido: {n.get('id')!r} (formato AAAA-MM-DD-<slug>).")
    if not isinstance(n.get("titulo"), str) or not n["titulo"].strip():
        raise ValueError("O título da nota não pode ficar vazio.")
    if not isinstance(n.get("resumo"), str) or len(n["resumo"]) > LIMITE_RESUMO or "\n" in n["resumo"]:
        raise ValueError(f"O resumo da nota precisa ser uma linha de até {LIMITE_RESUMO} caracteres.")
    if n.get("origem") not in ORIGENS_NOTA:
        raise ValueError(f"A origem da nota é inválida: {n.get('origem')!r}; use uma de {', '.join(ORIGENS_NOTA)}.")
    links = n.get("links")
    if not isinstance(links, list) or not all(
        isinstance(l, dict) and set(l) == {"tipo", "alvo"} and isinstance(l["tipo"], str) and isinstance(l["alvo"], str)
        and _ALVO.fullmatch(l["tipo"]) and _ALVO.fullmatch(l["alvo"]) for l in links
    ):
        raise ValueError("`links` da nota precisa ser uma lista de {tipo, alvo} (ids de notas ou 'ficha').")
    if not isinstance(n.get("texto"), str):
        raise ValueError("O texto da nota precisa ser um texto.")


def serializar_nota(nota: dict) -> str:
    """Frontmatter + texto, no formato que `analisar_nota` lê de volta."""
    _validar_nota(nota)
    linhas = [
        "---",
        f"id: {nota['id']}",
        f"tipo: {nota['tipo']}",
        f"data: {nota['data']}",
        f"titulo: {json.dumps(nota['titulo'], ensure_ascii=False)}",
        f"resumo: {json.dumps(nota['resumo'], ensure_ascii=False)}",
    ]
    if nota["links"]:
        linhas.append("links:")
        linhas += [f"  - {{tipo: {l['tipo']}, alvo: {l['alvo']}}}" for l in nota["links"]]
    else:
        linhas.append("links: []")
    linhas += [f"origem: {nota['origem']}", "---", nota["texto"].strip(), ""]
    return "\n".join(linhas)


# ----------------------------------------------------------------------------- notas


def _notas_da_pasta(pasta: Path) -> list[dict]:
    pasta_notas = pasta / "notas"
    if not pasta_notas.is_dir():
        return []
    return [analisar_nota(p.read_text(encoding="utf-8"), id_padrao=p.stem) for p in sorted(pasta_notas.glob("*.md"))]


def _tipo_legado(slug_arquivo: str) -> str:
    for trecho, tipo in _TIPO_POR_SLUG:
        if trecho in slug_arquivo:
            return tipo
    return "anotacao"


def _ler_registro(caminho: Path) -> dict:
    """Histórico legado: `# título` na 1ª linha, a primeira linha `data:` e o resto como texto."""
    linhas = caminho.read_text(encoding="utf-8").splitlines()
    titulo = ""
    if linhas and linhas[0].startswith("#"):
        titulo, linhas = linhas[0].lstrip("#").strip(), linhas[1:]
    data = caminho.name[:10]  # sem linha `data:`, vale a data do nome do arquivo
    for i, linha in enumerate(linhas):
        if linha.startswith("data:"):
            data, linhas = linha[len("data:"):].strip(), linhas[:i] + linhas[i + 1:]
            break
    return {"arquivo": caminho.name, "data": data, "titulo": titulo, "texto": "\n".join(linhas).strip()}


def _historico_legado(pasta: Path) -> list[dict]:
    p = pasta / "historico"
    if not p.is_dir():
        return []
    return sorted((_ler_registro(x) for x in p.glob("*.md")), key=lambda r: (r["data"], r["arquivo"]))


def _anotacoes_legadas(pasta: Path) -> list[dict]:
    arquivo = pasta / "anotacoes.jsonl"
    if not arquivo.is_file():
        return []
    return [json.loads(l) for l in arquivo.read_text(encoding="utf-8").splitlines() if l.strip()]


def notas_de_registros(registros: list[dict]) -> list[dict]:
    """Registros do gerador `{data, slug, titulo, texto}` (ordem cronológica) → notas completas: id
    `<data>-<slug>`, tipo pelo slug (reunião; ligação → decisão; evento), resumo básico, origem `gerador`,
    link para a ficha e, a partir do segundo, link `anterior` para o registro imediatamente antes (a cadeia de
    relacionamento). É o mesmo construtor da migração do legado; nada é gravado."""
    notas: list[dict] = []
    anterior = None
    for r in registros:
        data, slug_ = str(r["data"]), str(r["slug"])
        if not _DATA.fullmatch(data):
            raise ValueError(f"Data do registro fora do formato AAAA-MM-DD: {data!r}.")
        if not _SLUG.fullmatch(slug_):
            raise ValueError(f"Slug do registro inválido: {slug_!r} (use letras minúsculas, dígitos e hífen).")
        nid = f"{data}-{slug_}"
        links = [dict(LINK_FICHA)] + ([{"tipo": "anterior", "alvo": anterior}] if anterior else [])
        notas.append({"id": nid, "tipo": _tipo_legado(slug_), "data": data, "titulo": str(r["titulo"]),
                      "resumo": resumo_basico(r["texto"]), "links": links, "origem": "gerador", "texto": str(r["texto"])})
        anterior = nid
    return notas


def notas_legadas(cid: str, raiz: Path = RAIZ_DADOS) -> list[dict]:
    """`historico/*.md` e `anotacoes.jsonl` lidos como notas: tipo pelo slug (reunião, ligação → decisão,
    evento) ou `anotacao`, resumo básico, link para a ficha e, nos registros do histórico, link `anterior`
    para o registro imediatamente antes (a cadeia de relacionamento). Nada é gravado."""
    pasta = _pasta(cid, raiz)
    registros = [{"data": h["data"], "slug": h["arquivo"][11:-3] if h["arquivo"].endswith(".md") else h["arquivo"][11:],
                  "titulo": h["titulo"], "texto": h["texto"]} for h in _historico_legado(pasta)]
    notas = notas_de_registros(registros)
    for a in _anotacoes_legadas(pasta):
        data = str(a.get("data", ""))
        origem = a.get("origem") if a.get("origem") in ORIGENS_NOTA else "chat"
        notas.append({"id": f"{data}-{slug(a.get('titulo', ''))}", "tipo": "anotacao", "data": data,
                      "titulo": str(a.get("titulo", "")), "resumo": resumo_basico(a.get("texto", "")),
                      "links": [dict(LINK_FICHA)], "origem": origem, "texto": str(a.get("texto", ""))})
    return notas


def ler_notas(cid: str, raiz: Path = RAIZ_DADOS) -> list[dict]:
    """Todas as notas do cliente (`notas/` mais o legado ainda não migrado, sem repetir id), da mais
    antiga à mais nova."""
    pasta = _pasta(cid, raiz)
    por_id = {n["id"]: n for n in _notas_da_pasta(pasta)}
    for n in notas_legadas(cid, raiz):
        por_id.setdefault(n["id"], n)
    return sorted(por_id.values(), key=lambda n: (n["data"], n["id"]))


def ler_nota(cid: str, nid: str, raiz: Path = RAIZ_DADOS) -> dict | None:
    """A nota de id `nid`, ou None."""
    if not isinstance(nid, str) or not _NOTA_ID.fullmatch(nid):
        return None
    return next((n for n in ler_notas(cid, raiz) if n["id"] == nid), None)


def _entrada_indice(n: dict) -> dict:
    return {c: n[c] for c in ("id", "tipo", "data", "titulo", "resumo")}


def regenerar_indice(cid: str, raiz: Path = RAIZ_DADOS) -> list[dict]:
    """Reescreve `indice.json` a partir das notas e devolve a lista `[{id, tipo, data, titulo, resumo}]`."""
    lista = [_entrada_indice(n) for n in ler_notas(cid, raiz)]
    _escrever(_pasta(cid, raiz) / "indice.json", json.dumps(lista, ensure_ascii=False, indent=2) + "\n")
    return lista


def indice(cid: str, raiz: Path = RAIZ_DADOS) -> list[dict]:
    """O índice da base: `indice.json` quando existe; senão, calculado das notas (sem gravar)."""
    arquivo = _pasta(cid, raiz) / "indice.json"
    if arquivo.is_file():
        lista = json.loads(arquivo.read_text(encoding="utf-8"))
        if isinstance(lista, list):
            return lista
    return [_entrada_indice(n) for n in ler_notas(cid, raiz)]


def gravar_nota(cid: str, nota: dict, raiz: Path = RAIZ_DADOS) -> dict:
    """Grava `notas/<id>.md` (id = `<data>-<slug do título>` quando não vem) e regenera o índice.

    Padrões: `origem` "banker", `links` só para a ficha, `resumo` = primeira frase do texto. Campos
    inválidos → `ValueError` em pt-BR. Devolve a nota completa como ficou gravada.
    """
    pasta = _pasta(cid, raiz)
    n = {k: nota.get(k) for k in ("id", "tipo", "data", "titulo", "resumo", "links", "origem", "texto")}
    n["texto"] = n["texto"].strip() if isinstance(n["texto"], str) else n["texto"]
    if n["origem"] is None:
        n["origem"] = "banker"
    if n["links"] is None:
        n["links"] = [dict(LINK_FICHA)]
    if not n["resumo"] and isinstance(n["texto"], str):
        n["resumo"] = resumo_basico(n["texto"])
    if not n["id"] and isinstance(n["titulo"], str) and isinstance(n["data"], str):
        n["id"] = f"{n['data']}-{slug(n['titulo'])}"
    _validar_nota(n)
    _escrever(pasta / "notas" / f"{n['id']}.md", serializar_nota(n))
    regenerar_indice(cid, raiz)
    return n


def _tokens(texto: str) -> list[str]:
    return [t for t in _PALAVRA.findall(_sem_acento(texto).lower()) if len(t) > 2]


def buscar_notas(cid: str, consulta: str, raiz: Path = RAIZ_DADOS, limite: int = 5) -> list[dict]:
    """Busca por palavras (sem acento nem caixa) em título, resumo e texto; título e resumo pesam mais.
    Devolve `[{id, tipo, data, titulo, resumo}]` das notas que batem, da mais relevante à menos."""
    termos = set(_tokens(consulta or ""))
    if not termos:
        return []
    pontuadas = []
    for n in ler_notas(cid, raiz):
        titulo, resumo, texto = set(_tokens(n["titulo"])), set(_tokens(n["resumo"])), _tokens(n["texto"])
        pontos = 0
        for t in termos:
            pontos += 3 * (t in titulo) + 2 * (t in resumo) + min(texto.count(t), 3)
        if pontos:
            pontuadas.append((-pontos, n["data"], n["id"], n))
    pontuadas.sort(key=lambda x: (x[0], -int(x[1].replace("-", "") or 0), x[2]))
    return [_entrada_indice(n) for _, _, _, n in pontuadas[:limite]]


# ----------------------------------------------------------------------------- memória


def ler_memoria(cid: str, raiz: Path = RAIZ_DADOS) -> str:
    """`memoria.md` sem espaços nas pontas; "" quando não existe."""
    arquivo = _pasta(cid, raiz) / "memoria.md"
    return arquivo.read_text(encoding="utf-8").strip() if arquivo.is_file() else ""


def gravar_memoria(cid: str, texto: str, raiz: Path = RAIZ_DADOS) -> Path:
    """Reescreve `memoria.md` (≤ 1,5 KB em UTF-8, senão `ValueError`)."""
    if not isinstance(texto, str):
        raise ValueError("A memória precisa ser um texto.")
    conteudo = texto.strip()
    if len(conteudo.encode("utf-8")) > LIMITE_MEMORIA:
        raise ValueError(f"A memória passa de 1,5 KB ({LIMITE_MEMORIA} bytes).")
    caminho = _pasta(cid, raiz) / "memoria.md"
    _escrever(caminho, conteudo + "\n")
    return caminho


# -------------------------------------------------------------------- histórico (legado)


def ler_historico(cid: str, raiz: Path = RAIZ_DADOS) -> list[dict]:
    """Registros do gerador como `{arquivo, data, titulo, texto}`, do mais antigo ao mais novo: da pasta
    `historico/` enquanto ela existir; depois da migração, das notas com origem `gerador`."""
    pasta = _pasta(cid, raiz)
    if (pasta / "historico").is_dir():
        return _historico_legado(pasta)
    return [{"arquivo": f"{n['id']}.md", "data": n["data"], "titulo": n["titulo"], "texto": n["texto"]}
            for n in ler_notas(cid, raiz) if n["origem"] == "gerador"]


def gravar_historico(cid: str, registros: list[dict], raiz: Path = RAIZ_DADOS) -> None:
    """Grava cada `{data, slug, titulo, texto}` em `historico/AAAA-MM-DD-<slug>.md` (formato legado do gerador).

    Mesmo nome de arquivo sobrescreve; arquivos que já estavam na pasta não são apagados.
    """
    pasta = _pasta(cid, raiz) / "historico"
    for r in registros:
        data, slug_ = str(r["data"]), str(r["slug"])
        if not _DATA.fullmatch(data):
            raise ValueError(f"Data do histórico fora do formato AAAA-MM-DD: {data!r}.")
        if not _SLUG.fullmatch(slug_):
            raise ValueError(f"Slug do histórico inválido: {slug_!r} (use letras minúsculas, dígitos e hífen).")
        _escrever(pasta / f"{data}-{slug_}.md", f"# {r['titulo']}\n\ndata: {data}\n\n{r['texto']}\n")


# ------------------------------------------------------------------------- anotações


def ler_anotacoes(cid: str, raiz: Path = RAIZ_DADOS) -> list[dict]:
    """Notas aprovadas pelo banker (origem diferente de `gerador`), da mais antiga à mais nova."""
    return [{c: n[c] for c in ("id", "tipo", "data", "titulo", "texto", "origem")}
            for n in ler_notas(cid, raiz) if n["origem"] != "gerador"]


def gravar_anotacao(cid: str, titulo: str, texto: str, raiz: Path = RAIZ_DADOS, data: str | None = None,
                    tipo: str = "anotacao", origem: str = "chat") -> dict:
    """Grava a nota aprovada pelo banker e devolve `{id, tipo, data, titulo, texto, origem}`. Origem `chat`: proposta
    pelo assistente e confirmada na tela; `banker`: escrita ou subida pelo banker na aba Agente (texto até
    LIMITE_NOTA_BANKER). Mesmo título no mesmo dia ganha sufixo -2, -3…"""
    pasta = _pasta(cid, raiz)
    if origem not in ("chat", "banker"):
        raise ValueError(f"A origem da anotação é inválida: {origem!r}; use chat ou banker.")
    limite = {"título": LIMITE_ANOTACAO, "texto": LIMITE_NOTA_BANKER if origem == "banker" else LIMITE_ANOTACAO}
    campos = {"título": titulo, "texto": texto}
    for nome, valor in campos.items():
        if not isinstance(valor, str) or not valor.strip():
            raise ValueError(f"O {nome} da anotação não pode ficar vazio.")
        if len(valor) > limite[nome]:
            raise ValueError(f"O {nome} da anotação passa de {limite[nome]} caracteres.")
    if tipo not in TIPOS_NOTA:
        raise ValueError(f"O tipo da nota é inválido: {tipo!r}; use um de {', '.join(TIPOS_NOTA)}.")
    data = data if data is not None else date.today().isoformat()
    base = f"{data}-{slug(titulo)}"
    nid, k = base, 1
    while (pasta / "notas" / f"{nid}.md").exists():
        k += 1
        nid = f"{base}-{k}"
    n = gravar_nota(cid, {"id": nid, "tipo": tipo, "data": data, "titulo": titulo.strip(), "texto": texto.strip(),
                          "origem": origem}, raiz)
    return {c: n[c] for c in ("id", "tipo", "data", "titulo", "texto", "origem")}
