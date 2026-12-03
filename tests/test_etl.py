"""Testes do ETL: normalização de idade com TP_IDADE e limpeza dos dados."""

import math
import sqlite3

import pandas as pd
import pytest

from etl import classificar_faixa_etaria, normalizar_idade_anos, salvar_sqlite, transformar


def test_normaliza_idade_para_anos_com_tp_idade():
    idade = pd.Series([10, 6, 30, 0, 120])
    tipo = pd.Series([1, 2, 3, 3, 3])  # 1=dias, 2=meses, 3=anos
    assert normalizar_idade_anos(idade, tipo).tolist() == [0.03, 0.5, 30.0, 0.0, 120.0]


@pytest.mark.parametrize(
    "idade, tipo",
    [
        (-9, 2),  # negativo
        (141, 3),  # acima de 120 anos
        (63, 2),  # 63 meses deveria ter sido registrado em anos
        (45, 1),  # 45 dias deveria ter sido registrado em meses
        (30, 9),  # TP_IDADE inválido
        (None, 3),  # idade ausente
        (30, None),  # tipo ausente
    ],
)
def test_idades_invalidas_viram_nulo(idade, tipo):
    resultado = normalizar_idade_anos(pd.Series([idade]), pd.Series([tipo]))
    assert math.isnan(resultado.iloc[0])


def test_faixa_etaria():
    faixas = classificar_faixa_etaria(pd.Series([0.5, 4.99, 5, 30, 79.9, 85, float("nan")]))
    assert faixas.tolist() == ["<1", "1-4", "5-11", "30-39", "70-79", "80+", None]


def _df_bruto():
    return pd.DataFrame(
        {
            "NU_NOTIFIC": ["1", "1", "2", "3", "4", "5"],
            "DT_NOTIFIC": ["2025-06-01", "2025-06-01", "02/06/2025", "data ruim", "2025-06-03", "2023-01-01"],
            "SG_UF_NOT": ["sp", "sp", "RJ", "MG", "XX", "BA"],
            "NU_IDADE_N": [63, 63, 6, 40, 141, 20],
            "TP_IDADE": [3, 3, 2, 3, 3, 3],
            "EVOLUCAO": [1, 1, 2, 1, 7, 1],
            "UTI": [1, 1, 2, 9, None, 1],
            "VACINA_COV": [1, 1, 2, 1, 1, 1],
            "VACINA": [2, 2, 9, 1, 5, 1],
            "CS_SEXO": ["F", "F", "M", "M", "F", "M"],  # coluna extra deve ser descartada
        }
    )


def test_transformar_limpa_minimiza_e_relata_qualidade():
    saida, qualidade = transformar(_df_bruto(), janela_dias=365)

    assert list(saida.columns) == [
        "DT_NOTIFIC", "SG_UF_NOT", "IDADE_ANOS", "FAIXA_ETARIA", "EVOLUCAO", "UTI", "VACINA_COV", "VACINA",
    ]
    for coluna_sensivel in ("NU_NOTIFIC", "NU_IDADE_N", "TP_IDADE", "CS_SEXO"):
        assert coluna_sensivel not in saida.columns

    assert qualidade["duplicados_removidos"] == 1
    assert qualidade["datas_invalidas_removidas"] == 1
    assert qualidade["fora_da_janela_removidos"] == 1  # registro de 2023
    assert qualidade["registros_finais"] == 3
    assert saida["DT_NOTIFIC"].tolist() == ["2025-06-01", "2025-06-02", "2025-06-03"]  # DD/MM/AAAA convertido
    assert saida["SG_UF_NOT"].tolist()[:2] == ["SP", "RJ"] and pd.isna(saida["SG_UF_NOT"].iloc[2])
    assert saida["IDADE_ANOS"].tolist()[:2] == [63.0, 0.5] and pd.isna(saida["IDADE_ANOS"].iloc[2])
    assert qualidade["codigos_fora_do_dominio_anulados"]["EVOLUCAO"] == 1
    assert qualidade["codigos_fora_do_dominio_anulados"]["VACINA"] == 1
    assert saida["VACINA"].tolist()[1] == 9  # código "ignorado" é preservado


def test_transformar_exige_colunas():
    with pytest.raises(ValueError, match="TP_IDADE"):
        transformar(_df_bruto().drop(columns=["TP_IDADE"]))


def test_salvar_sqlite_e_atomico_e_legivel(tmp_path):
    saida, _ = transformar(_df_bruto(), janela_dias=365)
    destino = tmp_path / "srag.db"
    salvar_sqlite(saida, destino)
    conexao = sqlite3.connect(destino)
    try:
        assert conexao.execute("SELECT COUNT(*) FROM srag_info").fetchone()[0] == 3
    finally:
        conexao.close()
    assert not list(tmp_path.glob("*.tmp.db"))
