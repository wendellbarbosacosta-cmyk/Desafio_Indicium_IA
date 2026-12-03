"""Testes do cálculo determinístico das métricas e dos gráficos.

Base sintética (conftest.py): 75 casos
- datas: 5 em 10/01, 40 em 15/02, 20 em 15/03 e 10 em 31/03/2025 (fim da base)
- EVOLUCAO: 6 óbitos SRAG, 4 óbitos outras causas, 50 curas, 5 ignorados, 10 sem desfecho
- UTI: 15 sim, 45 não, 5 ignorados, 10 nulos
- VACINA_COV: 45 sim, 15 não, 15 ignorados | VACINA: 12 sim, 48 não, 15 nulos
"""

from datetime import date

import pandas as pd

from charts import carregar_serie_diaria, gerar_graficos, serie_mensal_12_meses, serie_ultimos_dias
from metrics import calcular_metricas, obter_periodo_base, percentual, variacao_percentual


def test_funcoes_auxiliares():
    assert percentual(1, 3) == 33.33
    assert percentual(1, 0) is None
    assert variacao_percentual(30, 40) == -25.0
    assert variacao_percentual(10, 0) is None


def test_periodo_da_base(db_teste):
    assert obter_periodo_base(db_teste) == {
        "inicio": "2025-01-10", "fim": "2025-03-31", "total_registros": 75, "dias_cobertos": 81,
    }


def test_taxa_de_aumento_bruta_e_ajustada(db_teste):
    aumento = calcular_metricas(db_teste, janela=30, dias_atraso=7)["taxa_aumento_casos"]
    # bruta: (01/03, 31/03] = 30 casos vs (30/01, 01/03] = 40 casos
    assert aumento["bruta"]["janela_atual"]["casos"] == 30
    assert aumento["bruta"]["janela_anterior"]["casos"] == 40
    assert aumento["bruta"]["variacao_percentual"] == -25.0
    # ajustada (exclui 7 dias): (22/02, 24/03] = 20 casos vs (23/01, 22/02] = 40 casos
    ajustada = aumento["ajustada_atraso_notificacao"]
    assert ajustada["janela_atual"] == {"inicio": "2025-02-23", "fim": "2025-03-24", "casos": 20}
    assert ajustada["janela_anterior"]["casos"] == 40
    assert ajustada["variacao_percentual"] == -50.0
    assert ajustada["dias_recentes_excluidos"] == 7


def test_mortalidade_uti_e_vacinacao(db_teste):
    m = calcular_metricas(db_teste)
    mort = m["taxa_mortalidade"]
    assert (mort["obitos_srag"], mort["desfechos_conhecidos"], mort["sem_desfecho_registrado"]) == (6, 60, 10)
    assert mort["percentual_sobre_desfechos_conhecidos"] == 10.0
    assert mort["percentual_sobre_total_notificacoes"] == 8.0

    uti = m["taxa_ocupacao_uti"]
    assert (uti["internados_uti"], uti["registros_validos"]) == (15, 60)
    assert uti["percentual_sobre_validos"] == 25.0
    assert uti["percentual_sobre_total_notificacoes"] == 20.0
    assert "proxy" in uti["definicao"].lower()

    vac = m["taxa_vacinacao"]
    assert vac["covid19"]["percentual_sobre_validos"] == 75.0
    assert vac["influenza"]["percentual_sobre_validos"] == 20.0
    assert "população geral" in vac["limitacao"]


def test_metricas_sao_deterministicas(db_teste):
    assert calcular_metricas(db_teste) == calcular_metricas(db_teste)


def test_serie_diaria_preenche_dias_sem_casos(db_teste):
    serie30 = serie_ultimos_dias(carregar_serie_diaria(db_teste), janela=30)
    assert len(serie30) == 30
    assert serie30.index[-1] == pd.Timestamp("2025-03-31")
    assert serie30.sum() == 30 and serie30.loc["2025-03-20"] == 0


def test_serie_mensal_sinaliza_meses_parciais_e_sem_cobertura():
    serie = pd.Series([3, 100, 50], index=pd.to_datetime(["2024-12-29", "2025-01-15", "2025-06-26"]))
    df12 = serie_mensal_12_meses(serie, date(2024, 12, 29), date(2025, 6, 26))
    assert df12["rotulo"].tolist()[0] == "jul/24" and df12["rotulo"].tolist()[-1] == "jun/25"
    status = dict(zip(df12["rotulo"], df12["status"]))
    assert status["nov/24"] == "sem_cobertura" and status["dez/24"] == "parcial"
    assert status["jan/25"] == "completo" and status["jun/25"] == "parcial"
    assert df12.loc[df12["rotulo"] == "nov/24", "casos"].isna().all()  # sem cobertura ≠ zero
    assert df12.loc[df12["rotulo"] == "fev/25", "casos"].iloc[0] == 0  # mês coberto sem casos = 0


def test_gerar_graficos_cria_pngs(db_teste, tmp_path):
    resumo = gerar_graficos(db_teste, tmp_path, dias_atraso=7)
    assert (tmp_path / "grafico_diario_30d.png").stat().st_size > 0
    assert (tmp_path / "grafico_mensal_12m.png").stat().st_size > 0
    assert len(resumo["mensal_12m"]) == 12
    assert resumo["diario_30d"]["casos_ultimo_dia"] == 10
