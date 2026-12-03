"""Fixtures compartilhadas. Nenhum teste chama a API do Gemini nem a internet."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
import pytest


@pytest.fixture(autouse=True)
def bloquear_apis_externas(monkeypatch):
    """Trava de segurança: qualquer tentativa de instanciar o Gemini falha o teste."""
    import langchain_google_genai

    def _proibido(*_args, **_kwargs):
        raise AssertionError("Testes unitários não podem chamar a API do Gemini.")

    monkeypatch.setattr(langchain_google_genai.ChatGoogleGenerativeAI, "__init__", _proibido)
    monkeypatch.setenv("GOOGLE_API_KEY", "")


def _repetir(valores: list[tuple[object, int]]) -> list[object]:
    return [valor for valor, vezes in valores for _ in range(vezes)]


def montar_df_teste() -> pd.DataFrame:
    """75 casos sintéticos com resultados conhecidos (ver test_metrics.py)."""
    datas = _repetir([("2025-01-10", 5), ("2025-02-15", 40), ("2025-03-15", 20), ("2025-03-31", 10)])
    return pd.DataFrame(
        {
            "DT_NOTIFIC": datas,
            "SG_UF_NOT": ["SP"] * 75,
            "IDADE_ANOS": [30.0] * 75,
            "FAIXA_ETARIA": ["30-39"] * 75,
            "EVOLUCAO": _repetir([(2, 6), (3, 4), (1, 50), (9, 5), (None, 10)]),
            "UTI": _repetir([(1, 15), (2, 45), (9, 5), (None, 10)]),
            "VACINA_COV": _repetir([(1, 45), (2, 15), (9, 15)]),
            "VACINA": _repetir([(1, 12), (2, 48), (None, 15)]),
        }
    )


@pytest.fixture()
def db_teste(tmp_path: Path) -> Path:
    """Banco SQLite temporário com a mesma estrutura gerada pelo ETL."""
    caminho = tmp_path / "srag_teste.db"
    conexao = sqlite3.connect(caminho)
    montar_df_teste().to_sql("srag_info", conexao, index=False)
    conexao.close()
    return caminho
