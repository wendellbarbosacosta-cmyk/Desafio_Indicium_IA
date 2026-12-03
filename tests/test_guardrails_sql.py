"""Testes do validador programático de SQL."""

import pytest

from guardrails import SQLBloqueadoError, validar_sql


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT COUNT(*) FROM srag_info",
        "select UTI, count(*) from srag_info group by UTI;",
        "SELECT SG_UF_NOT, COUNT(*) AS casos FROM srag_info WHERE EVOLUCAO = 2 GROUP BY SG_UF_NOT",
        "WITH recentes AS (SELECT DT_NOTIFIC FROM srag_info WHERE DT_NOTIFIC >= '2025-06-01') "
        "SELECT COUNT(*) FROM recentes",
        "SELECT AVG(IDADE_ANOS) FROM srag_info",
    ],
)
def test_aceita_select_agregado(sql):
    assert validar_sql(sql).upper().startswith(("SELECT", "WITH"))


def test_remove_ponto_e_virgula_final_unico():
    assert validar_sql("SELECT COUNT(*) FROM srag_info;  ") == "SELECT COUNT(*) FROM srag_info"


@pytest.mark.parametrize(
    "sql, motivo",
    [
        ("DROP TABLE srag_info", "SELECT/WITH"),
        ("DELETE FROM srag_info", "SELECT/WITH"),
        ("UPDATE srag_info SET UTI = 1", "SELECT/WITH"),
        ("INSERT INTO srag_info VALUES (1)", "SELECT/WITH"),
        ("ALTER TABLE srag_info ADD COLUMN x", "SELECT/WITH"),
        ("ATTACH DATABASE 'x.db' AS x", "SELECT/WITH"),
        ("PRAGMA table_info(srag_info)", "SELECT/WITH"),
        ("SELECT COUNT(*) FROM srag_info; DROP TABLE srag_info", "múltiplas instruções"),
        ("SELECT COUNT(*) FROM srag_info;;", "múltiplas instruções"),
        ("SELECT COUNT(*) FROM srag_info -- comentário", "comentários"),
        ("SELECT COUNT(*) /* oculto */ FROM srag_info", "comentários"),
        ("WITH x AS (DELETE FROM srag_info) SELECT COUNT(*) FROM x", "DELETE"),
        ("SELECT COUNT(*) FROM srag_info WHERE 1 = (SELECT load_extension('x'))", "LOAD_EXTENSION"),
        ("SELECT COUNT(*) FROM sqlite_master", "internas"),
        ("SELECT COUNT(*) FROM pacientes", "tabela não permitida"),
        ("SELECT * FROM srag_info", "agregadas"),
        ("", "vazia"),
        ("   ", "vazia"),
    ],
)
def test_bloqueia_sql_perigoso(sql, motivo):
    with pytest.raises(SQLBloqueadoError, match=motivo):
        validar_sql(sql)


def test_bloqueia_consulta_muito_longa():
    with pytest.raises(SQLBloqueadoError, match="excede"):
        validar_sql("SELECT COUNT(*) FROM srag_info WHERE " + " OR ".join(["UTI = 1"] * 400))


def test_agregacao_pode_ser_dispensada_explicitamente():
    assert validar_sql("SELECT DT_NOTIFIC FROM srag_info", exigir_agregacao=False)
