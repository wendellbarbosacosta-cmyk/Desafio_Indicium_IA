"""Cálculo determinístico (SQL fixo e auditável) das 4 métricas obrigatórias.

O LLM não escreve o SQL das métricas: ele apenas interpreta os valores
calculados aqui. Todas as consultas usam a conexão somente leitura.

Limitações metodológicas (a base contém apenas casos de SRAG notificados,
majoritariamente hospitalizados):
- Mortalidade: letalidade hospitalar entre casos com desfecho conhecido.
- Ocupação de UTI: proporção de casos de SRAG admitidos em UTI (proxy; a base
  não informa o total de leitos disponíveis).
- Vacinação: cobertura entre internados por SRAG (viés de seleção), não é a
  cobertura vacinal da população geral.
- Taxa de aumento: os últimos dias sofrem atraso de notificação; por isso é
  reportada também uma versão que exclui os dias mais recentes.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from config import DIAS_ATRASO_NOTIFICACAO, JANELA_DIAS, TABELA_SRAG
from guardrails import conectar_somente_leitura

SQL_PERIODO = f"SELECT MIN(DATE(DT_NOTIFIC)), MAX(DATE(DT_NOTIFIC)), COUNT(*) FROM {TABELA_SRAG}"

SQL_CASOS_NO_INTERVALO = (
    f"SELECT COUNT(*) FROM {TABELA_SRAG} WHERE DATE(DT_NOTIFIC) > ? AND DATE(DT_NOTIFIC) <= ?"
)

SQL_INDICADORES = f"""
SELECT
    COUNT(*)                                              AS total,
    SUM(CASE WHEN EVOLUCAO = 1 THEN 1 ELSE 0 END)         AS curas,
    SUM(CASE WHEN EVOLUCAO = 2 THEN 1 ELSE 0 END)         AS obitos_srag,
    SUM(CASE WHEN EVOLUCAO = 3 THEN 1 ELSE 0 END)         AS obitos_outras_causas,
    SUM(CASE WHEN EVOLUCAO IN (1, 2, 3) THEN 1 ELSE 0 END) AS desfechos_conhecidos,
    SUM(CASE WHEN EVOLUCAO = 9 THEN 1 ELSE 0 END)         AS desfecho_ignorado,
    SUM(CASE WHEN EVOLUCAO IS NULL THEN 1 ELSE 0 END)     AS sem_desfecho_registrado,
    SUM(CASE WHEN UTI = 1 THEN 1 ELSE 0 END)              AS uti_sim,
    SUM(CASE WHEN UTI IN (1, 2) THEN 1 ELSE 0 END)        AS uti_validos,
    SUM(CASE WHEN VACINA_COV = 1 THEN 1 ELSE 0 END)       AS vac_covid_sim,
    SUM(CASE WHEN VACINA_COV IN (1, 2) THEN 1 ELSE 0 END) AS vac_covid_validos,
    SUM(CASE WHEN VACINA = 1 THEN 1 ELSE 0 END)           AS vac_gripe_sim,
    SUM(CASE WHEN VACINA IN (1, 2) THEN 1 ELSE 0 END)     AS vac_gripe_validos
FROM {TABELA_SRAG}
"""


def percentual(numerador: int | None, denominador: int | None) -> float | None:
    """Percentual com 2 casas; None quando o denominador é zero/ausente."""
    if not denominador:
        return None
    return round(100.0 * (numerador or 0) / denominador, 2)


def variacao_percentual(atual: int, anterior: int) -> float | None:
    """Variação percentual entre duas janelas; None se a anterior for zero."""
    if not anterior:
        return None
    return round(100.0 * (atual - anterior) / anterior, 2)


def obter_periodo_base(db_path: Path) -> dict:
    """Retorna início, fim, total de registros e dias cobertos pela base."""
    conexao = conectar_somente_leitura(db_path)
    try:
        inicio, fim, total = conexao.execute(SQL_PERIODO).fetchone()
    finally:
        conexao.close()
    if not inicio:
        raise ValueError("A tabela srag_info está vazia.")
    dias = (date.fromisoformat(fim) - date.fromisoformat(inicio)).days + 1
    return {"inicio": inicio, "fim": fim, "total_registros": total, "dias_cobertos": dias}


def _comparar_janelas(conexao, fim: date, janela: int) -> dict:
    """Compara (fim-janela, fim] com (fim-2*janela, fim-janela]."""
    inicio_atual = fim - timedelta(days=janela)
    inicio_anterior = fim - timedelta(days=2 * janela)
    atual = conexao.execute(SQL_CASOS_NO_INTERVALO, (inicio_atual.isoformat(), fim.isoformat())).fetchone()[0]
    anterior = conexao.execute(
        SQL_CASOS_NO_INTERVALO, (inicio_anterior.isoformat(), inicio_atual.isoformat())
    ).fetchone()[0]
    return {
        "janela_atual": {"inicio": (inicio_atual + timedelta(days=1)).isoformat(), "fim": fim.isoformat(), "casos": atual},
        "janela_anterior": {
            "inicio": (inicio_anterior + timedelta(days=1)).isoformat(),
            "fim": inicio_atual.isoformat(),
            "casos": anterior,
        },
        "variacao_percentual": variacao_percentual(atual, anterior),
    }


def calcular_metricas(
    db_path: Path, janela: int = JANELA_DIAS, dias_atraso: int = DIAS_ATRASO_NOTIFICACAO
) -> dict:
    """Calcula as 4 métricas obrigatórias de forma determinística."""
    periodo = obter_periodo_base(db_path)
    fim = date.fromisoformat(periodo["fim"])
    conexao = conectar_somente_leitura(db_path)
    try:
        bruta = _comparar_janelas(conexao, fim, janela)
        ajustada = _comparar_janelas(conexao, fim - timedelta(days=dias_atraso), janela)
        cursor = conexao.execute(SQL_INDICADORES)
        ind = dict(zip([d[0] for d in cursor.description], cursor.fetchone()))
    finally:
        conexao.close()

    cobertura_suficiente = periodo["dias_cobertos"] >= 2 * janela + dias_atraso
    return {
        "periodo_base": periodo,
        "taxa_aumento_casos": {
            "definicao": (
                f"Variação % do nº de casos notificados nos últimos {janela} dias da base "
                f"versus os {janela} dias imediatamente anteriores."
            ),
            "bruta": bruta,
            "ajustada_atraso_notificacao": {**ajustada, "dias_recentes_excluidos": dias_atraso},
            "cobertura_suficiente": cobertura_suficiente,
            "alerta": (
                f"Os últimos {dias_atraso} dias da base estão sujeitos a atraso de notificação/digitação "
                "(casos ainda não inseridos no SIVEP-Gripe), o que subestima a janela recente e tende a "
                "produzir uma queda artificial na taxa bruta. A versão ajustada exclui esses dias."
            ),
        },
        "taxa_mortalidade": {
            "definicao": (
                "Letalidade hospitalar: óbitos por SRAG (EVOLUCAO=2) / casos com desfecho conhecido "
                "(EVOLUCAO em 1, 2, 3). Também reportada sobre o total de notificações."
            ),
            "obitos_srag": ind["obitos_srag"],
            "obitos_outras_causas": ind["obitos_outras_causas"],
            "curas": ind["curas"],
            "desfechos_conhecidos": ind["desfechos_conhecidos"],
            "desfecho_ignorado": ind["desfecho_ignorado"],
            "sem_desfecho_registrado": ind["sem_desfecho_registrado"],
            "percentual_sobre_desfechos_conhecidos": percentual(ind["obitos_srag"], ind["desfechos_conhecidos"]),
            "percentual_sobre_total_notificacoes": percentual(ind["obitos_srag"], ind["total"]),
            "limitacao": (
                "Casos ainda em acompanhamento (sem desfecho) não entram no denominador principal; "
                "a taxa pode mudar à medida que os casos são encerrados."
            ),
        },
        "taxa_ocupacao_uti": {
            "definicao": (
                "Proxy: proporção de casos de SRAG admitidos em UTI (UTI=1) entre os registros com "
                "UTI informada (1 ou 2). Também reportada sobre o total de notificações."
            ),
            "internados_uti": ind["uti_sim"],
            "registros_validos": ind["uti_validos"],
            "percentual_sobre_validos": percentual(ind["uti_sim"], ind["uti_validos"]),
            "percentual_sobre_total_notificacoes": percentual(ind["uti_sim"], ind["total"]),
            "limitacao": (
                "Não é a taxa de ocupação de leitos: a base não informa o total de leitos de UTI "
                "disponíveis (necessário, p.ex., CNES)."
            ),
        },
        "taxa_vacinacao": {
            "definicao": (
                "Proporção de vacinados entre os casos de SRAG notificados com a informação "
                "preenchida (1=Sim ou 2=Não)."
            ),
            "covid19": {
                "vacinados": ind["vac_covid_sim"],
                "respostas_validas": ind["vac_covid_validos"],
                "percentual_sobre_validos": percentual(ind["vac_covid_sim"], ind["vac_covid_validos"]),
                "percentual_sobre_total_notificacoes": percentual(ind["vac_covid_sim"], ind["total"]),
            },
            "influenza": {
                "vacinados": ind["vac_gripe_sim"],
                "respostas_validas": ind["vac_gripe_validos"],
                "percentual_sobre_validos": percentual(ind["vac_gripe_sim"], ind["vac_gripe_validos"]),
                "percentual_sobre_total_notificacoes": percentual(ind["vac_gripe_sim"], ind["total"]),
            },
            "limitacao": (
                "Mede a cobertura entre internados por SRAG (viés de seleção). NÃO representa a "
                "cobertura vacinal da população geral e não permite concluir 'proteção populacional'; "
                "para isso seriam necessários dados do SI-PNI/IBGE."
            ),
        },
    }
