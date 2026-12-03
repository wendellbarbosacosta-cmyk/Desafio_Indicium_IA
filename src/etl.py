"""ETL: CSV bruto do Open DATASUS (SIVEP-Gripe) -> SQLite analítico e minimizado.

Decisões (detalhadas no README):
- Minimização (LGPD): de ~190 colunas, apenas as necessárias às métricas são
  lidas; identificadores (NU_NOTIFIC, datas de nascimento, município, etc.) não
  chegam ao banco. NU_NOTIFIC é usado só para deduplicação e descartado em seguida.
- Idade: NU_IDADE_N é normalizada para anos usando TP_IDADE (1=dias, 2=meses,
  3=anos); valores negativos ou fora do limite plausível de cada unidade são
  descartados (viram NULL). A idade também é classificada em faixa etária.
- Códigos categóricos (EVOLUCAO, UTI, VACINA_COV, VACINA): valores fora do
  dicionário de dados viram NULL; o código 9 (ignorado) é preservado.
- Janela temporal: no máximo os últimos 365 dias da base, por data de notificação.

Uso:  python src/etl.py
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import timedelta
from pathlib import Path

import pandas as pd

from config import CSV_PATH, DB_PATH, ETL_QUALITY_PATH, JANELA_ETL_DIAS, ROOT_DIR, TABELA_SRAG

COLUNAS_ORIGEM = (
    "NU_NOTIFIC", "DT_NOTIFIC", "SG_UF_NOT", "NU_IDADE_N", "TP_IDADE",
    "EVOLUCAO", "UTI", "VACINA_COV", "VACINA",
)
COLUNAS_OBRIGATORIAS = tuple(c for c in COLUNAS_ORIGEM if c != "NU_NOTIFIC")
COLUNAS_SAIDA = (
    "DT_NOTIFIC", "SG_UF_NOT", "IDADE_ANOS", "FAIXA_ETARIA",
    "EVOLUCAO", "UTI", "VACINA_COV", "VACINA",
)

# Dicionário de dados SIVEP-Gripe
DOMINIOS_CODIGOS = {
    "EVOLUCAO": {1, 2, 3, 9},  # 1=Cura, 2=Óbito por SRAG, 3=Óbito outras causas, 9=Ignorado
    "UTI": {1, 2, 9},  # 1=Sim, 2=Não, 9=Ignorado
    "VACINA_COV": {1, 2, 9},
    "VACINA": {1, 2, 9},
}
UFS_VALIDAS = {
    "AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA",
    "PB", "PE", "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO",
}

# TP_IDADE -> (divisor para converter em anos, valor máximo plausível na unidade)
REGRAS_TP_IDADE = {1: (365.25, 31), 2: (12.0, 11), 3: (1.0, 120)}

FAIXAS_LIMITES = (0, 1, 5, 12, 18, 30, 40, 50, 60, 70, 80, float("inf"))
FAIXAS_ROTULOS = (
    "<1", "1-4", "5-11", "12-17", "18-29", "30-39", "40-49", "50-59", "60-69", "70-79", "80+",
)


def normalizar_idade_anos(idade: pd.Series, tipo_idade: pd.Series) -> pd.Series:
    """Converte NU_IDADE_N para anos usando TP_IDADE; inválidos viram NaN."""
    idade = pd.to_numeric(idade, errors="coerce")
    tipo = pd.to_numeric(tipo_idade, errors="coerce")
    divisor = tipo.map({k: v[0] for k, v in REGRAS_TP_IDADE.items()})
    maximo = tipo.map({k: v[1] for k, v in REGRAS_TP_IDADE.items()})
    valida = idade.notna() & divisor.notna() & (idade >= 0) & (idade <= maximo)
    return (idade / divisor).where(valida).round(2)


def classificar_faixa_etaria(idade_anos: pd.Series) -> pd.Series:
    """Classifica a idade (em anos) em faixas etárias; NaN permanece nulo."""
    faixas = pd.cut(idade_anos, bins=FAIXAS_LIMITES, labels=FAIXAS_ROTULOS, right=False)
    return faixas.astype(object).where(faixas.notna(), None)


def _converter_datas(serie: pd.Series) -> pd.Series:
    """Aceita ISO (AAAA-MM-DD) e, como fallback, DD/MM/AAAA (arquivos antigos)."""
    texto = serie.astype("string").str.strip()
    datas = pd.to_datetime(texto, format="%Y-%m-%d", errors="coerce")
    faltantes = datas.isna() & texto.notna()
    if faltantes.any():
        datas[faltantes] = pd.to_datetime(texto[faltantes], format="%d/%m/%Y", errors="coerce")
    return datas


def _limpar_codigo(serie: pd.Series, dominio: set[int]) -> tuple[pd.Series, int]:
    numerico = pd.to_numeric(serie, errors="coerce")
    fora_dominio = numerico.notna() & ~numerico.isin(dominio)
    return numerico.where(~fora_dominio).astype("Int64"), int(fora_dominio.sum())


def transformar(df_bruto: pd.DataFrame, janela_dias: int = JANELA_ETL_DIAS) -> tuple[pd.DataFrame, dict]:
    """Aplica seleção, limpeza, normalização e filtro temporal.

    Returns:
        (DataFrame pronto para o SQLite, relatório de qualidade dos dados)
    """
    faltantes = [c for c in COLUNAS_OBRIGATORIAS if c not in df_bruto.columns]
    if faltantes:
        raise ValueError(f"Colunas obrigatórias ausentes no CSV: {faltantes}")

    df = df_bruto.copy()
    qualidade: dict = {"registros_lidos": len(df)}

    if "NU_NOTIFIC" in df.columns:
        antes = len(df)
        df = df.drop_duplicates(subset="NU_NOTIFIC", keep="first")
        qualidade["duplicados_removidos"] = antes - len(df)
    else:
        qualidade["duplicados_removidos"] = 0

    df["DT_NOTIFIC"] = _converter_datas(df["DT_NOTIFIC"])
    qualidade["datas_invalidas_removidas"] = int(df["DT_NOTIFIC"].isna().sum())
    df = df.dropna(subset=["DT_NOTIFIC"])

    if not df.empty:
        data_maxima = df["DT_NOTIFIC"].max()
        corte = data_maxima - timedelta(days=janela_dias - 1)
        antes = len(df)
        df = df[df["DT_NOTIFIC"] >= corte]
        qualidade["fora_da_janela_removidos"] = antes - len(df)
    else:
        qualidade["fora_da_janela_removidos"] = 0

    uf = df["SG_UF_NOT"].astype("string").str.strip().str.upper()
    uf_invalida = ~uf.isin(UFS_VALIDAS)
    qualidade["uf_invalida_anulada"] = int(uf_invalida.sum())
    df["SG_UF_NOT"] = uf.where(~uf_invalida, None)

    df["IDADE_ANOS"] = normalizar_idade_anos(df["NU_IDADE_N"], df["TP_IDADE"])
    qualidade["idade_invalida_anulada"] = int(df["IDADE_ANOS"].isna().sum())
    df["FAIXA_ETARIA"] = classificar_faixa_etaria(df["IDADE_ANOS"])

    qualidade["codigos_fora_do_dominio_anulados"] = {}
    for coluna, dominio in DOMINIOS_CODIGOS.items():
        df[coluna], anulados = _limpar_codigo(df[coluna], dominio)
        qualidade["codigos_fora_do_dominio_anulados"][coluna] = anulados

    saida = df.loc[:, list(COLUNAS_SAIDA)].sort_values("DT_NOTIFIC").reset_index(drop=True)
    saida["DT_NOTIFIC"] = saida["DT_NOTIFIC"].dt.strftime("%Y-%m-%d")

    qualidade.update(
        registros_finais=len(saida),
        periodo_inicio=saida["DT_NOTIFIC"].min() if len(saida) else None,
        periodo_fim=saida["DT_NOTIFIC"].max() if len(saida) else None,
        colunas_mantidas=list(COLUNAS_SAIDA),
        nulos_por_coluna={c: int(saida[c].isna().sum()) for c in COLUNAS_SAIDA},
    )
    return saida, qualidade


def carregar_csv(caminho: Path = CSV_PATH) -> pd.DataFrame:
    """Lê apenas as colunas necessárias do CSV bruto do Open DATASUS."""
    if not caminho.exists():
        raise FileNotFoundError(
            f"CSV não encontrado em {caminho}. Baixe o arquivo de SRAG em "
            "https://dadosabertos.saude.gov.br/dataset/srag-2019-a-2026 e salve como data/dados_srag.csv"
        )
    return pd.read_csv(
        caminho,
        sep=";",
        usecols=lambda coluna: coluna in COLUNAS_ORIGEM,
        dtype={"NU_NOTIFIC": "string", "DT_NOTIFIC": "string", "SG_UF_NOT": "string"},
        encoding="latin-1",
        low_memory=False,
    )


def salvar_sqlite(df: pd.DataFrame, db_path: Path = DB_PATH) -> None:
    """Grava o banco de forma atômica (arquivo temporário + substituição)."""
    temporario = db_path.with_name(db_path.stem + ".tmp.db")
    temporario.unlink(missing_ok=True)
    conexao = sqlite3.connect(temporario)
    try:
        df.to_sql(
            TABELA_SRAG,
            conexao,
            index=False,
            dtype={
                "DT_NOTIFIC": "TEXT", "SG_UF_NOT": "TEXT", "IDADE_ANOS": "REAL",
                "FAIXA_ETARIA": "TEXT", "EVOLUCAO": "INTEGER", "UTI": "INTEGER",
                "VACINA_COV": "INTEGER", "VACINA": "INTEGER",
            },
        )
        conexao.execute(f"CREATE INDEX idx_{TABELA_SRAG}_dt ON {TABELA_SRAG}(DT_NOTIFIC)")
        conexao.commit()
    finally:
        conexao.close()
    os.replace(temporario, db_path)


def executar_etl(
    csv_path: Path = CSV_PATH, db_path: Path = DB_PATH, qualidade_path: Path = ETL_QUALITY_PATH
) -> dict:
    """Executa o pipeline completo e salva o relatório de qualidade em JSON."""
    df_limpo, qualidade = transformar(carregar_csv(csv_path))
    salvar_sqlite(df_limpo, db_path)
    qualidade_path.parent.mkdir(parents=True, exist_ok=True)
    qualidade_path.write_text(json.dumps(qualidade, ensure_ascii=False, indent=2), encoding="utf-8")
    return qualidade


def main() -> None:
    print("Executando ETL do SRAG (Open DATASUS)...")
    qualidade = executar_etl()
    print(json.dumps(qualidade, ensure_ascii=False, indent=2))
    print(f"Banco gerado em: {DB_PATH.relative_to(ROOT_DIR)}")
    print(f"Relatório de qualidade: {ETL_QUALITY_PATH.relative_to(ROOT_DIR)}")


if __name__ == "__main__":
    main()
