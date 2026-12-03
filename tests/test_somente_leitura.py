"""Testes do SQLite em modo somente leitura e da tool SQL complementar."""

import json
import sqlite3

import pytest

from guardrails import conectar_somente_leitura, executar_consulta_somente_leitura
from tools import ContextoExecucao, criar_tools


def _contar(db_path):
    conexao = sqlite3.connect(db_path)
    try:
        return conexao.execute("SELECT COUNT(*) FROM srag_info").fetchone()[0]
    finally:
        conexao.close()


def test_leitura_funciona(db_teste):
    conexao = conectar_somente_leitura(db_teste)
    try:
        assert conexao.execute("SELECT COUNT(*) FROM srag_info").fetchone()[0] == 75
    finally:
        conexao.close()


@pytest.mark.parametrize(
    "comando",
    [
        "INSERT INTO srag_info (DT_NOTIFIC) VALUES ('2025-01-01')",
        "UPDATE srag_info SET UTI = 1",
        "DELETE FROM srag_info",
        "DROP TABLE srag_info",
        "CREATE TABLE invasora (x INTEGER)",
        "PRAGMA journal_mode = DELETE",
    ],
)
def test_escrita_bloqueada_no_banco_somente_leitura(db_teste, comando):
    conexao = conectar_somente_leitura(db_teste)
    try:
        with pytest.raises(sqlite3.DatabaseError):
            conexao.execute(comando)
            conexao.commit()
    finally:
        conexao.close()
    assert _contar(db_teste) == 75


def test_attach_bloqueado(db_teste, tmp_path):
    conexao = conectar_somente_leitura(db_teste)
    try:
        with pytest.raises(sqlite3.DatabaseError):
            conexao.execute(f"ATTACH DATABASE '{tmp_path / 'outro.db'}' AS outro")
    finally:
        conexao.close()
    assert not (tmp_path / "outro.db").exists()


def test_banco_inexistente_nao_e_criado(tmp_path):
    caminho = tmp_path / "nao_existe.db"
    with pytest.raises(FileNotFoundError):
        conectar_somente_leitura(caminho)
    assert not caminho.exists()


def test_execucao_limita_linhas(db_teste):
    colunas, linhas, truncado = executar_consulta_somente_leitura(
        db_teste, "SELECT DT_NOTIFIC, COUNT(*) FROM srag_info GROUP BY DT_NOTIFIC", max_linhas=2
    )
    assert colunas == ["DT_NOTIFIC", "COUNT(*)"]
    assert len(linhas) == 2 and truncado is True


def _tool(ctx, nome):
    return next(t for t in criar_tools(ctx) if t.name == nome)


def test_tool_sql_bloqueia_escrita_sem_executar(db_teste, tmp_path):
    ctx = ContextoExecucao(db_path=db_teste, docs_dir=tmp_path)
    resposta = _tool(ctx, "consultar_banco_srag").invoke({"consulta_sql": "DELETE FROM srag_info"})
    assert "BLOQUEADA PELO GUARDRAIL" in resposta
    assert _contar(db_teste) == 75


def test_tool_sql_executa_consulta_agregada(db_teste, tmp_path):
    ctx = ContextoExecucao(db_path=db_teste, docs_dir=tmp_path)
    resposta = _tool(ctx, "consultar_banco_srag").invoke(
        {"consulta_sql": "SELECT UTI, COUNT(*) AS n FROM srag_info WHERE UTI IS NOT NULL GROUP BY UTI ORDER BY UTI"}
    )
    dados = json.loads(resposta)
    assert dados["colunas"] == ["UTI", "n"]
    assert dados["linhas"] == [[1, 15], [2, 45], [9, 5]]
