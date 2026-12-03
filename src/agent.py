"""Agente Orquestrador (LangChain `create_agent`, executado sobre LangGraph).

Fluxo: carrega configuração -> abre auditoria -> monta tools e system prompt com
contexto temporal real -> executa o agente (ReAct) com retry/backoff ->
guardrail de saída -> salva relatório com metadados de execução.

Uso:  python src/agent.py
"""

from __future__ import annotations

import logging
import sys
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any, TypeVar
from uuid import uuid4

from langchain.agents import create_agent
from langchain_core.messages import HumanMessage
from langchain_core.tools import BaseTool

from audit import AuditCallbackHandler, configurar_auditoria, definir_run_id, registrar_evento, resumir
from config import (
    AUDIT_LOG_PATH,
    DB_PATH,
    DOCS_DIR,
    ESPERA_INICIAL_S,
    MAX_RETRIES_SDK,
    MAX_TENTATIVAS,
    RECURSION_LIMIT_AGENTE,
    REPORT_PATH,
    ROOT_DIR,
    carregar_ambiente,
    obter_api_key,
    obter_modelo,
)
from metrics import obter_periodo_base
from prompts import PEDIDO_RELATORIO, montar_system_prompt
from report import extrair_texto, montar_metadados, salvar_relatorio, validar_relatorio
from tools import ContextoExecucao, criar_tools

T = TypeVar("T")

MARCADORES_NAO_RECUPERAVEIS = (
    "404", "NOT_FOUND", "is not found", "API_KEY_INVALID", "API key not valid",
    "PERMISSION_DENIED", "401", "403", "UNAUTHENTICATED",
)
MARCADORES_MODELO_INVALIDO = ("404", "NOT_FOUND", "is not found", "not supported for generateContent")


def erro_recuperavel(erro: BaseException) -> bool:
    """Erros de cota/indisponibilidade (429/5xx/rede) são recuperáveis; auth/modelo não."""
    mensagem = str(erro)
    return not any(marcador in mensagem for marcador in MARCADORES_NAO_RECUPERAVEIS)


def erro_de_modelo_invalido(erro: BaseException) -> bool:
    """Indica erro de identificador de modelo inexistente/indisponível."""
    mensagem = str(erro)
    return any(marcador in mensagem for marcador in MARCADORES_MODELO_INVALIDO)


def executar_com_retry(
    funcao: Callable[[], T],
    max_tentativas: int = MAX_TENTATIVAS,
    espera_inicial: float = ESPERA_INICIAL_S,
    dormir: Callable[[float], None] = time.sleep,
) -> T:
    """Executa `funcao` com retentativas e exponential backoff (espera dobra a cada falha)."""
    espera = espera_inicial
    for tentativa in range(1, max_tentativas + 1):
        try:
            registrar_evento("TENTATIVA_INICIO", tentativa=tentativa, max_tentativas=max_tentativas)
            return funcao()
        except Exception as erro:  # noqa: BLE001 - classificamos o erro abaixo
            recuperavel = erro_recuperavel(erro)
            registrar_evento(
                "TENTATIVA_FALHA", logging.WARNING, tentativa=tentativa,
                recuperavel=recuperavel, erro=resumir(erro, 400),
            )
            if not recuperavel or tentativa == max_tentativas:
                raise
            print(f"Falha na tentativa {tentativa}: aguardando {espera:.0f}s antes de tentar novamente...")
            registrar_evento("BACKOFF", espera_segundos=espera)
            dormir(espera)
            espera *= 2
    raise RuntimeError("número de tentativas inválido")  # pragma: no cover


def criar_llm(modelo: str, api_key: str):
    """Instancia o LLM Google Gemini."""
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(model=modelo, google_api_key=api_key, max_retries=MAX_RETRIES_SDK)


def criar_agente(llm: Any, tools: list[BaseTool], system_prompt: str):
    """Cria o Agente Orquestrador (grafo ReAct do LangGraph via `create_agent`)."""
    return create_agent(model=llm, tools=tools, system_prompt=system_prompt, name="orquestrador_srag")


def listar_modelos_disponiveis(api_key: str) -> list[str]:
    """Lista os modelos com suporte a generateContent disponíveis para a chave."""
    from google import genai

    cliente = genai.Client(api_key=api_key)
    nomes = []
    for modelo in cliente.models.list():
        acoes = getattr(modelo, "supported_actions", None) or []
        if not acoes or "generateContent" in acoes:
            nomes.append(modelo.name.removeprefix("models/"))
    return sorted(nomes)


def imprimir_passos(mensagens: list) -> None:
    """Exibe no terminal o passo a passo resumido do agente."""
    print("\n--- PASSO A PASSO DO AGENTE ---")
    for mensagem in mensagens:
        tipo = getattr(mensagem, "type", "?")
        chamadas = getattr(mensagem, "tool_calls", None) or []
        if chamadas:
            for chamada in chamadas:
                print(f"[decisão] chamar {chamada['name']} com {resumir(chamada['args'], 160)}")
        elif tipo == "tool":
            print(f"[tool:{mensagem.name}] {resumir(extrair_texto(mensagem.content), 160)}")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    carregar_ambiente()
    modelo = obter_modelo()
    api_key = obter_api_key()

    configurar_auditoria(AUDIT_LOG_PATH)
    run_id = uuid4().hex[:12]
    definir_run_id(run_id)
    data_execucao = datetime.now().astimezone()
    inicio = time.perf_counter()

    periodo_base = obter_periodo_base(DB_PATH)
    registrar_evento(
        "EXECUCAO_INICIO", modelo=modelo, banco=str(DB_PATH.relative_to(ROOT_DIR)),
        modo_banco="somente_leitura", periodo_base=periodo_base,
        data_execucao=data_execucao.isoformat(timespec="seconds"),
    )

    ctx = ContextoExecucao(db_path=DB_PATH, docs_dir=DOCS_DIR)
    tools = criar_tools(ctx)
    system_prompt = montar_system_prompt(data_execucao, periodo_base, modelo)
    agente = criar_agente(criar_llm(modelo, api_key), tools, system_prompt)
    registrar_evento("AGENTE_CRIADO", ferramentas=[t.name for t in tools])
    print(f"Agente criado (modelo {modelo}). Execução {run_id} iniciada...")

    def rodar_agente() -> dict:
        ctx.reiniciar()
        return agente.invoke(
            {"messages": [HumanMessage(content=PEDIDO_RELATORIO)]},
            config={"callbacks": [AuditCallbackHandler()], "recursion_limit": RECURSION_LIMIT_AGENTE},
        )

    try:
        resposta = executar_com_retry(rodar_agente)
    except Exception as erro:  # noqa: BLE001
        registrar_evento("EXECUCAO_FALHA", logging.ERROR, erro=resumir(erro, 500))
        print(f"\nA execução falhou: {resumir(erro, 500)}")
        if erro_de_modelo_invalido(erro):
            try:
                disponiveis = listar_modelos_disponiveis(api_key)
                print(f"\nO modelo '{modelo}' não está disponível. Modelos disponíveis na conta:")
                print("\n".join(f"  - {nome}" for nome in disponiveis))
                print("Defina GEMINI_MODEL no .env com um dos IDs acima.")
            except Exception as erro_lista:  # noqa: BLE001
                print(f"Não foi possível listar os modelos disponíveis: {erro_lista}")
        return 1

    imprimir_passos(resposta["messages"])
    texto = extrair_texto(resposta["messages"][-1].content).strip()
    validacao = validar_relatorio(texto, ctx.urls_noticias, periodo_base)
    registrar_evento(
        "VALIDACAO_SAIDA", logging.INFO if validacao["aprovado"] else logging.WARNING, **validacao
    )
    metadados = montar_metadados(
        run_id, modelo, data_execucao, periodo_base, list(dict.fromkeys(ctx.ferramentas_usadas)), validacao
    )
    salvar_relatorio(f"{texto}\n\n{metadados}", REPORT_PATH)
    duracao = round(time.perf_counter() - inicio, 1)
    registrar_evento(
        "EXECUCAO_FIM", relatorio=str(REPORT_PATH.relative_to(ROOT_DIR)), duracao_segundos=duracao,
        noticias_coletadas=len(ctx.noticias), validacao_aprovada=validacao["aprovado"],
    )
    print(f"\n[SUCESSO] Relatório salvo em {REPORT_PATH.relative_to(ROOT_DIR)} ({duracao}s).")
    if not validacao["aprovado"]:
        print(f"[ATENÇÃO] Verificação automática apontou: {validacao['problemas']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
