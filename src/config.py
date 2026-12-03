"""Configuração central do projeto: caminhos, modelo LLM e parâmetros de execução.

Todos os caminhos são absolutos e derivados da localização deste arquivo, de modo
que os scripts funcionam independentemente do diretório de onde são executados.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# --- Caminhos -----------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DOCS_DIR = ROOT_DIR / "docs"

CSV_PATH = DATA_DIR / "dados_srag.csv"
DB_PATH = DATA_DIR / "srag_dados.db"
ENV_PATH = ROOT_DIR / ".env"

AUDIT_LOG_PATH = DOCS_DIR / "agent_audit.log"
REPORT_PATH = DOCS_DIR / "relatorio_teste_srag.md"
ETL_QUALITY_PATH = DOCS_DIR / "etl_qualidade.json"
GRAFICO_DIARIO_NOME = "grafico_diario_30d.png"
GRAFICO_MENSAL_NOME = "grafico_mensal_12m.png"

# --- Banco de dados -------------------------------------------------------------
TABELA_SRAG = "srag_info"
MAX_LINHAS_SQL = 50  # limite de linhas devolvidas ao LLM pela tool SQL complementar

# --- Parâmetros epidemiológicos -------------------------------------------------
JANELA_DIAS = 30  # janela da taxa de aumento e do gráfico diário
DIAS_ATRASO_NOTIFICACAO = 7  # últimos dias da base considerados sujeitos a atraso
JANELA_ETL_DIAS = 365  # o ETL mantém no máximo os últimos 12 meses da base

# --- LLM ------------------------------------------------------------------------
MODELO_PADRAO = "gemini-3.5-flash-lite"
# Obs.: a família Gemini 3.5 usa parâmetros de amostragem fixos; por isso não
# enviamos `temperature` (a API ignoraria o valor e emitiria um aviso).
MAX_RETRIES_SDK = 2  # retentativas internas do SDK do Gemini
RECURSION_LIMIT_AGENTE = 40

# --- Resiliência (retry com exponential backoff em torno da execução do agente) --
MAX_TENTATIVAS = 4
ESPERA_INICIAL_S = 15

# --- Busca de notícias ----------------------------------------------------------
REGIAO_BUSCA = "br-pt"
MAX_NOTICIAS = 6
PERIODOS_BUSCA = ("m", "y")  # tenta último mês e, se vazio, último ano


def carregar_ambiente() -> None:
    """Carrega as variáveis do arquivo `.env` da raiz do projeto (se existir)."""
    load_dotenv(ENV_PATH)


def obter_modelo() -> str:
    """Retorna o modelo configurado em `GEMINI_MODEL` ou o modelo padrão."""
    return os.getenv("GEMINI_MODEL", "").strip() or MODELO_PADRAO


def obter_api_key() -> str:
    """Retorna a `GOOGLE_API_KEY` ou falha com uma mensagem clara."""
    chave = os.getenv("GOOGLE_API_KEY", "").strip().strip('"').strip("'")
    if not chave:
        raise RuntimeError(
            "GOOGLE_API_KEY não encontrada. Crie o arquivo .env na raiz do projeto "
            "(veja .env.example) com GOOGLE_API_KEY=\"sua_chave\"."
        )
    return chave
