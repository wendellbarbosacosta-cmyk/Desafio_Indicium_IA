"""Testes de auditoria, guardrail de saída, prompt e retry (sem chamadas ao Gemini)."""

import logging
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult

import audit
from agent import erro_de_modelo_invalido, erro_recuperavel, executar_com_retry
from prompts import montar_system_prompt
from report import extrair_texto, montar_metadados, validar_relatorio

PERIODO = {"inicio": "2024-12-29", "fim": "2025-06-26", "total_registros": 165397, "dias_cobertos": 180}


@pytest.fixture()
def log_auditoria(tmp_path):
    caminho = tmp_path / "audit.log"
    audit.configurar_auditoria(caminho, limpar=True)
    audit.definir_run_id("teste123")
    yield caminho
    for handler in list(logging.getLogger(audit.AUDIT_LOGGER_NAME).handlers):
        handler.close()
        logging.getLogger(audit.AUDIT_LOGGER_NAME).removeHandler(handler)


def test_log_estruturado_e_sem_ruido_http(log_auditoria):
    logging.getLogger("httpx").info("HTTP Request: POST https://exemplo 200 OK")
    audit.registrar_evento("SQL_VALIDADA", sql="SELECT COUNT(*) FROM srag_info")
    conteudo = log_auditoria.read_text(encoding="utf-8")
    assert "HTTP Request" not in conteudo
    assert '| INFO    | run=teste123 | SQL_VALIDADA | {"sql": "SELECT COUNT(*) FROM srag_info"}' in conteudo


def test_callback_registra_decisoes_e_tools(log_auditoria):
    handler = audit.AuditCallbackHandler()
    handler.on_chat_model_start({}, [[1, 2]], run_id=uuid4())
    mensagem = AIMessage(content="", tool_calls=[{"name": "calcular_metricas_srag", "args": {}, "id": "1"}])
    handler.on_llm_end(LLMResult(generations=[[ChatGeneration(message=mensagem)]]), run_id=uuid4())
    run_tool = uuid4()
    handler.on_tool_start({"name": "consultar_banco_srag"}, "x", run_id=run_tool, inputs={"consulta_sql": "SELECT 1"})
    handler.on_tool_end("resultado", run_id=run_tool)
    conteudo = log_auditoria.read_text(encoding="utf-8")
    assert "DECISAO_AGENTE" in conteudo and '"acao": "chamar_ferramentas"' in conteudo
    assert '"nome": "calcular_metricas_srag"' in conteudo
    assert 'TOOL_INICIO | {"ferramenta": "consultar_banco_srag", "argumentos": {"consulta_sql": "SELECT 1"}}' in conteudo
    assert '"ferramenta": "consultar_banco_srag", "resumo_resultado": "resultado"' in conteudo


RELATORIO_OK = """# Relatório
Emitido em 24/11/2026. Base: 29/12/2024 a 26/06/2025.
Taxa de aumento, mortalidade, UTI e vacinação.
![d](grafico_diario_30d.png) ![m](grafico_mensal_12m.png)
Fonte: [InfoGripe](https://agencia.fiocruz.br/infogripe-srag), 20/11/2026.
"""


def test_validacao_de_saida_aprova_relatorio_completo():
    resultado = validar_relatorio(RELATORIO_OK, {"https://agencia.fiocruz.br/infogripe-srag"}, PERIODO)
    assert resultado["aprovado"], resultado["problemas"]
    assert resultado["urls_citadas_rastreaveis"] == 1


def test_validacao_de_saida_detecta_problemas():
    texto = "Relatório sobre mortalidade. Veja https://site-inventado.com/x. CPF 123.456.789-00"
    resultado = validar_relatorio(texto, {"https://agencia.fiocruz.br/infogripe-srag"}, PERIODO)
    problemas = " ".join(resultado["problemas"])
    assert not resultado["aprovado"]
    for trecho in ("métricas ausentes", "gráficos ausentes", "não vieram da ferramenta", "dados pessoais", "período"):
        assert trecho in problemas


def test_metadados_sao_gerados_pelo_codigo():
    validacao = validar_relatorio(RELATORIO_OK, {"https://agencia.fiocruz.br/infogripe-srag"}, PERIODO)
    bloco = montar_metadados("abc", "gemini-3.5-flash-lite", datetime(2026, 11, 24, 21, 0, tzinfo=timezone.utc),
                             PERIODO, ["calcular_metricas_srag"], validacao)
    assert "gerados automaticamente pelo código" in bloco and "`abc`" in bloco and "Aprovado" in bloco


def test_extrair_texto_de_blocos():
    assert extrair_texto([{"type": "text", "text": "a"}, {"type": "thinking", "text": "x"}, "b"]) == "a\nb"


def test_system_prompt_injeta_datas_reais_e_limitacoes():
    agora = datetime(2026, 11, 24, 21, 30, tzinfo=timezone(timedelta(hours=-3)))
    prompt = montar_system_prompt(agora, PERIODO, "gemini-3.5-flash-lite")
    for trecho in ("24/11/2026", "29/12/2024 a 26/06/2025", "20/06/2025", "ENTRE INTERNADOS", "proxy",
                   "<<<INICIO_DADOS_EXTERNOS_NAO_CONFIAVEIS>>>", "gemini-3.5-flash-lite"):
        assert trecho in prompt


def test_retry_com_backoff_exponencial(log_auditoria):
    tentativas, esperas = [], []

    def instavel():
        tentativas.append(1)
        if len(tentativas) < 3:
            raise RuntimeError("429 RESOURCE_EXHAUSTED")
        return "ok"

    assert executar_com_retry(instavel, max_tentativas=4, espera_inicial=1, dormir=esperas.append) == "ok"
    assert esperas == [1, 2]
    assert "TENTATIVA_FALHA" in log_auditoria.read_text(encoding="utf-8")


def test_retry_nao_insiste_em_erro_nao_recuperavel(log_auditoria):
    esperas = []

    def modelo_inexistente():
        raise RuntimeError("404 NOT_FOUND: models/gemini-x is not found")

    with pytest.raises(RuntimeError):
        executar_com_retry(modelo_inexistente, max_tentativas=4, espera_inicial=1, dormir=esperas.append)
    assert esperas == []


def test_classificacao_de_erros():
    assert erro_recuperavel(RuntimeError("503 UNAVAILABLE"))
    assert not erro_recuperavel(RuntimeError("API key not valid"))
    assert erro_de_modelo_invalido(RuntimeError("404 NOT_FOUND: models/x is not found"))
    assert not erro_de_modelo_invalido(RuntimeError("429 RESOURCE_EXHAUSTED"))
