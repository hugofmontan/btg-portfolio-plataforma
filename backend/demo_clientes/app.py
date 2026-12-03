"""App da demo: a API do motor inteira (`montecarlo.api.app`) mais as rotas `/clientes` (DESIGN §3).

Uso, a partir de `backend/`::

    .venv\\Scripts\\python.exe -m uvicorn demo_clientes.app:app --port 8000

Carrega `backend/.env` (`OPENAI_API_KEY`, `OPENAI_MODEL`, `DEMO_ENSAIO`) sem sobrescrever o
ambiente. Nenhum arquivo de `montecarlo/` muda: o app é o mesmo objeto, só ganha o router e os
status dos códigos de erro da demo.
"""

from __future__ import annotations

from montecarlo.api import STATUS_POR_CODIGO, app

from demo_clientes import llm, rotas

llm.carregar_env()

STATUS_POR_CODIGO.update({
    "cliente_desconhecido": 404,
    "nota_desconhecida": 404,
    "chave_ausente": 503,
    "llm_indisponivel": 502,
    "entrada_invalida": 400,
})
app.include_router(rotas.router)
app.include_router(rotas.router_acompanhamento)  # pilar 4 (DESIGN §12): GET /acompanhamento
