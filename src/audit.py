"""Governança e transparência: logger de auditoria dedicado do agente.

Cada linha de `docs/agent_audit.log` segue o formato:

    <timestamp> | <nível> | run=<id da execução> | <EVENTO> | <payload JSON>

O ruído de bibliotecas externas (HTTP, SDKs) é silenciado e nunca chega ao
arquivo de auditoria, pois o logger dedicado não propaga para o logger raiz.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler

AUDIT_LOGGER_NAME = "srag.audit"
FORMATO_LOG = "%(asctime)s | %(levelname)-7s | %(message)s"

BIBLIOTECAS_RUIDOSAS = (
    "httpx",
    "httpcore",
    "urllib3",
    "requests",
    "google",
    "google_genai",
    "google.genai",
    "google.auth",
    "grpc",
    "langchain",
    "langchain_core",
    "langchain_community",
    "langchain_google_genai",
    "langgraph",
    "ddgs",
    "primp",
    "duckduckgo_search",
    "matplotlib",
    "PIL",
    "asyncio",
    "h2",
    "hpack",
)

_estado = {"run_id": "-"}


def silenciar_bibliotecas_ruidosas() -> None:
    """Eleva para WARNING o nível de log das bibliotecas externas ruidosas."""
    for nome in BIBLIOTECAS_RUIDOSAS:
        logging.getLogger(nome).setLevel(logging.WARNING)


def configurar_auditoria(caminho: Path, limpar: bool = False) -> logging.Logger:
    """Configura o logger dedicado de auditoria gravando em `caminho` (UTF-8).

    Args:
        caminho: arquivo de log de auditoria.
        limpar: se True, sobrescreve o arquivo (inicia um histórico limpo).
    """
    caminho.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(AUDIT_LOGGER_NAME)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)

    handler = logging.FileHandler(caminho, mode="w" if limpar else "a", encoding="utf-8")
    handler.setFormatter(logging.Formatter(FORMATO_LOG))
    logger.addHandler(handler)
    silenciar_bibliotecas_ruidosas()
    return logger


def definir_run_id(run_id: str) -> None:
    """Define o identificador da execução corrente (correlaciona os eventos)."""
    _estado["run_id"] = run_id


def resumir(texto: Any, limite: int = 400) -> str:
    """Converte para texto em linha única e trunca em `limite` caracteres."""
    plano = " ".join(str(texto).split())
    return plano if len(plano) <= limite else plano[:limite] + "…"


def registrar_evento(evento: str, nivel: int = logging.INFO, **dados: Any) -> None:
    """Registra um evento estruturado de auditoria."""
    payload = json.dumps(dados, ensure_ascii=False, default=str)
    logging.getLogger(AUDIT_LOGGER_NAME).log(
        nivel, "run=%s | %s | %s", _estado["run_id"], evento, payload
    )


def _texto_da_mensagem(mensagem: Any) -> str:
    return str(getattr(mensagem, "text", "") or "")


class AuditCallbackHandler(BaseCallbackHandler):
    """Callback do LangChain que registra os passos e decisões do agente."""

    def __init__(self) -> None:
        self.passo = 0
        self._ferramentas: dict[UUID, str] = {}

    def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs):  # noqa: D102
        self.passo += 1
        registrar_evento(
            "LLM_CHAMADA",
            passo=self.passo,
            mensagens_no_contexto=sum(len(lote) for lote in messages),
        )

    def on_llm_end(self, response, *, run_id, **kwargs):  # noqa: D102
        try:
            mensagem = response.generations[0][0].message
        except (AttributeError, IndexError):
            return
        chamadas = getattr(mensagem, "tool_calls", None) or []
        uso = getattr(mensagem, "usage_metadata", None) or {}
        tokens = {k: uso.get(k) for k in ("input_tokens", "output_tokens", "total_tokens")}
        texto = _texto_da_mensagem(mensagem)
        if chamadas:
            registrar_evento(
                "DECISAO_AGENTE",
                passo=self.passo,
                acao="chamar_ferramentas",
                ferramentas=[{"nome": c.get("name"), "argumentos": c.get("args")} for c in chamadas],
                raciocinio_visivel=resumir(texto, 300) if texto else None,
                tokens=tokens,
            )
        else:
            registrar_evento(
                "DECISAO_AGENTE",
                passo=self.passo,
                acao="resposta_final",
                caracteres=len(texto),
                tokens=tokens,
            )

    def on_llm_error(self, error, *, run_id, **kwargs):  # noqa: D102
        registrar_evento("LLM_ERRO", logging.ERROR, passo=self.passo, erro=resumir(error, 400))

    def on_tool_start(self, serialized, input_str, *, run_id, inputs=None, **kwargs):  # noqa: D102
        nome = (serialized or {}).get("name") or kwargs.get("name") or "desconhecida"
        self._ferramentas[run_id] = nome
        registrar_evento("TOOL_INICIO", ferramenta=nome, argumentos=inputs if inputs else resumir(input_str))

    def on_tool_end(self, output, *, run_id, **kwargs):  # noqa: D102
        conteudo = getattr(output, "content", output)
        registrar_evento(
            "TOOL_FIM",
            ferramenta=self._ferramentas.pop(run_id, "desconhecida"),
            resumo_resultado=resumir(conteudo, 300),
        )

    def on_tool_error(self, error, *, run_id, **kwargs):  # noqa: D102
        registrar_evento(
            "TOOL_ERRO",
            logging.ERROR,
            ferramenta=self._ferramentas.pop(run_id, "desconhecida"),
            erro=resumir(error, 400),
        )
