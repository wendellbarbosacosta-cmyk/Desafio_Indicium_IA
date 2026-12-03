"""Geração dos dois gráficos obrigatórios a partir do banco (somente leitura).

- Gráfico diário: últimos 30 dias da base, com destaque para os dias sujeitos a
  atraso de notificação.
- Gráfico mensal: janela de 12 meses terminando no mês mais recente da base;
  meses parciais e meses sem cobertura na base são sinalizados explicitamente.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # backend sem janela (execução em servidor/threads)
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from config import (  # noqa: E402
    DIAS_ATRASO_NOTIFICACAO,
    GRAFICO_DIARIO_NOME,
    GRAFICO_MENSAL_NOME,
    JANELA_DIAS,
    TABELA_SRAG,
)
from guardrails import conectar_somente_leitura  # noqa: E402

MESES_PT = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
FONTE = "Fonte: SIVEP-Gripe / Open DATASUS (data de notificação)"
COR_PRINCIPAL = "#005b96"
COR_COMPLETO = "#2a9d8f"
COR_PARCIAL = "#9bd3cb"
COR_ATRASO = "#f4a261"

SQL_SERIE_DIARIA = (
    f"SELECT DATE(DT_NOTIFIC) AS dia, COUNT(*) AS casos FROM {TABELA_SRAG} GROUP BY dia ORDER BY dia"
)


def data_br(valor: date | str) -> str:
    """Formata uma data como DD/MM/AAAA."""
    if isinstance(valor, str):
        valor = date.fromisoformat(valor[:10])
    return valor.strftime("%d/%m/%Y")


def rotulo_mes(periodo: pd.Period) -> str:
    """Rótulo de mês em português, ex.: 'jan/25'."""
    return f"{MESES_PT[periodo.month - 1]}/{str(periodo.year)[2:]}"


def carregar_serie_diaria(db_path: Path) -> pd.Series:
    """Série de casos por dia de notificação (índice = Timestamp diário)."""
    conexao = conectar_somente_leitura(db_path)
    try:
        df = pd.read_sql_query(SQL_SERIE_DIARIA, conexao)
    finally:
        conexao.close()
    serie = pd.Series(df["casos"].to_numpy(), index=pd.to_datetime(df["dia"]), name="casos")
    return serie


def serie_ultimos_dias(serie: pd.Series, janela: int = JANELA_DIAS) -> pd.Series:
    """Últimos `janela` dias até a data máxima, preenchendo dias sem casos com 0."""
    fim = serie.index.max()
    indice = pd.date_range(end=fim, periods=janela, freq="D")
    return serie.reindex(indice, fill_value=0)


def serie_mensal_12_meses(serie: pd.Series, inicio_base: date, fim_base: date) -> pd.DataFrame:
    """Casos por mês nos 12 meses que terminam no mês de `fim_base`.

    Cada mês recebe um status: 'completo', 'parcial' (base cobre só parte do mês)
    ou 'sem_cobertura' (mês fora do período da base; casos = NaN, não zero).
    """
    meses = pd.period_range(end=pd.Period(fim_base, freq="M"), periods=12, freq="M")
    contagem = serie.groupby(serie.index.to_period("M")).sum()
    linhas = []
    for mes in meses:
        primeiro, ultimo = mes.start_time.date(), mes.end_time.date()
        if ultimo < inicio_base or primeiro > fim_base:
            status, casos = "sem_cobertura", float("nan")
        else:
            completo = inicio_base <= primeiro and fim_base >= ultimo
            status = "completo" if completo else "parcial"
            casos = float(contagem.get(mes, 0))
        linhas.append({"mes": mes, "rotulo": rotulo_mes(mes), "casos": casos, "status": status})
    return pd.DataFrame(linhas)


def gerar_grafico_diario(serie30: pd.Series, caminho: Path, dias_atraso: int = DIAS_ATRASO_NOTIFICACAO) -> None:
    """Gráfico de linha dos casos diários com faixa de atraso de notificação."""
    fig, ax = plt.subplots(figsize=(11, 5.5))
    inicio_atraso = serie30.index[-dias_atraso] - pd.Timedelta(hours=12)
    ax.axvspan(inicio_atraso, serie30.index[-1] + pd.Timedelta(hours=12), color=COR_ATRASO, alpha=0.18,
               label=f"Últimos {dias_atraso} dias: sujeitos a atraso de notificação")
    ax.plot(serie30.index, serie30.values, marker="o", color=COR_PRINCIPAL, linewidth=2, label="Casos notificados")
    ax.set_title(
        "Número diário de casos de SRAG – últimos 30 dias da base\n"
        f"{data_br(serie30.index[0].date())} a {data_br(serie30.index[-1].date())}",
        fontsize=13, fontweight="bold",
    )
    ax.set_xlabel("Data de notificação")
    ax.set_ylabel("Casos notificados")
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
    ax.grid(True, linestyle="--", alpha=0.5)
    ax.legend(loc="upper right", fontsize=9)
    fig.text(0.01, 0.01, FONTE + ". Quedas nos fins de semana refletem o ciclo de digitação.",
             fontsize=8, color="#555555")
    fig.autofmt_xdate(rotation=45)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(caminho, dpi=150)
    plt.close(fig)


def gerar_grafico_mensal(df12: pd.DataFrame, caminho: Path, inicio_base: date, fim_base: date) -> None:
    """Gráfico de barras mensal com meses parciais/sem cobertura sinalizados."""
    completos = int((df12["status"] == "completo").sum())
    fig, ax = plt.subplots(figsize=(11, 5.5))
    x = range(len(df12))
    altura_max = max(df12["casos"].max(skipna=True), 1)
    for i, linha in df12.iterrows():
        if linha["status"] == "sem_cobertura":
            ax.text(i, altura_max * 0.02, "sem dados\nna base", ha="center", va="bottom", fontsize=8,
                    color="#888888", rotation=90)
            continue
        parcial = linha["status"] == "parcial"
        barra = ax.bar(i, linha["casos"], color=COR_PARCIAL if parcial else COR_COMPLETO,
                       edgecolor="black", hatch="//" if parcial else None)
        rotulo = f"{int(linha['casos']):,}".replace(",", ".") + ("\n(parcial)" if parcial else "")
        ax.text(barra[0].get_x() + barra[0].get_width() / 2, linha["casos"], rotulo, ha="center",
                va="bottom", fontsize=8)
    ax.set_xticks(list(x), df12["rotulo"], rotation=45)
    ax.set_xlim(-0.7, len(df12) - 0.3)
    ax.set_ylim(0, altura_max * 1.18)
    ax.set_title(
        f"Número mensal de casos de SRAG – janela de 12 meses ({df12['rotulo'].iloc[0]} a {df12['rotulo'].iloc[-1]})\n"
        f"A base cobre apenas {data_br(inicio_base)} a {data_br(fim_base)}: {completos} meses completos",
        fontsize=12, fontweight="bold",
    )
    ax.set_xlabel("Mês de notificação")
    ax.set_ylabel("Casos notificados")
    ax.grid(axis="y", linestyle="--", alpha=0.5)
    ax.legend(handles=[
        Patch(facecolor=COR_COMPLETO, edgecolor="black", label="Mês completo na base"),
        Patch(facecolor=COR_PARCIAL, edgecolor="black", hatch="//", label="Mês parcial na base"),
        Patch(facecolor="white", edgecolor="#888888", label="Mês sem cobertura na base"),
    ], loc="upper left", fontsize=9)
    fig.text(0.01, 0.01, FONTE + ". O último mês também sofre atraso de notificação.", fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(caminho, dpi=150)
    plt.close(fig)


def gerar_graficos(db_path: Path, docs_dir: Path, dias_atraso: int = DIAS_ATRASO_NOTIFICACAO) -> dict:
    """Gera os dois gráficos e devolve um resumo estruturado para o agente."""
    docs_dir.mkdir(parents=True, exist_ok=True)
    serie = carregar_serie_diaria(db_path)
    inicio_base, fim_base = serie.index.min().date(), serie.index.max().date()

    serie30 = serie_ultimos_dias(serie)
    gerar_grafico_diario(serie30, docs_dir / GRAFICO_DIARIO_NOME, dias_atraso)

    df12 = serie_mensal_12_meses(serie, inicio_base, fim_base)
    gerar_grafico_mensal(df12, docs_dir / GRAFICO_MENSAL_NOME, inicio_base, fim_base)

    estaveis = serie30.iloc[:-dias_atraso]
    recentes = serie30.iloc[-dias_atraso:]
    return {
        "arquivos": {"diario_30d": GRAFICO_DIARIO_NOME, "mensal_12m": GRAFICO_MENSAL_NOME},
        "periodo_base": {"inicio": inicio_base.isoformat(), "fim": fim_base.isoformat()},
        "diario_30d": {
            "inicio": serie30.index[0].date().isoformat(),
            "fim": serie30.index[-1].date().isoformat(),
            "total_casos": int(serie30.sum()),
            "media_diaria_dias_estaveis": round(float(estaveis.mean()), 1),
            "media_diaria_ultimos_dias_atraso": round(float(recentes.mean()), 1),
            "dia_pico": serie30.idxmax().date().isoformat(),
            "casos_dia_pico": int(serie30.max()),
            "casos_ultimo_dia": int(serie30.iloc[-1]),
        },
        "mensal_12m": [
            {"mes": linha["rotulo"], "casos": None if pd.isna(linha["casos"]) else int(linha["casos"]),
             "status": linha["status"]}
            for _, linha in df12.iterrows()
        ],
        "meses_completos_na_base": int((df12["status"] == "completo").sum()),
        "alerta": (
            f"Os últimos {dias_atraso} dias (faixa destacada no gráfico diário) estão sujeitos a atraso de "
            "notificação; a queda aparente no fim da curva não deve ser interpretada como redução real. "
            "Meses fora da cobertura da base aparecem como 'sem dados', não como zero."
        ),
    }
