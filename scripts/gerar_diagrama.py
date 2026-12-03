"""Gera docs/diagrama_arquitetura_srag.pdf (A4 paisagem, 2 páginas) com Matplotlib.

Uso:  python scripts/gerar_diagrama.py
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
# Fontes TrueType embutidas (Type 42): renderização fiel em visualizadores web como o do GitHub.
matplotlib.rcParams["pdf.fonttype"] = 42
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT_DIR = Path(__file__).resolve().parent.parent
SAIDA = ROOT_DIR / "docs" / "diagrama_arquitetura_srag.pdf"
SAIDA_PNG = ROOT_DIR / "docs" / "diagrama_arquitetura_srag.png"  # prévia exibida no README

LARGURA, ALTURA = 100.0, 70.7  # proporção A4 paisagem
AZUL_ESCURO, AZUL, VERDE, LARANJA, CINZA, ROXO = "#0b1f3a", "#1f6fb2", "#2a9d8f", "#e76f51", "#6c757d", "#6a4c93"


def nova_pagina():
    fig = plt.figure(figsize=(11.69, 8.27))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, LARGURA)
    ax.set_ylim(0, ALTURA)
    ax.axis("off")
    return fig, ax


def cabecalho(ax, titulo: str, subtitulo: str, pagina: int) -> None:
    ax.text(3, 67.6, "CERTIFICAÇÃO ARTIFICIAL INTELLIGENCE ENGINEER — INDICIUM AI", fontsize=9,
            color=AZUL, fontweight="bold")
    ax.text(3, 64.6, titulo, fontsize=17, color=AZUL_ESCURO, fontweight="bold")
    ax.text(3, 62.3, subtitulo, fontsize=9, color=CINZA)
    ax.plot([3, 97], [61.4, 61.4], color=AZUL_ESCURO, linewidth=1.2)
    ax.text(3, 1.2, "Indicium HealthCare Inc. — Agente de Inteligência Epidemiológica de SRAG", fontsize=7.5, color=CINZA)
    ax.text(97, 1.2, f"Página {pagina} de 2", fontsize=7.5, color=CINZA, ha="right")


def caixa(ax, x, y, w, h, titulo, linhas=(), borda=AZUL, fundo="white", cor_titulo=None, tam=7.4, tracejada=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.25,rounding_size=0.8", linewidth=1.3,
                                edgecolor=borda, facecolor=fundo, linestyle="--" if tracejada else "-"))
    ax.text(x + w / 2, y + h - 1.3, titulo, ha="center", va="top", fontsize=tam + 1.4, fontweight="bold",
            color=cor_titulo or borda)
    for i, linha in enumerate(linhas):
        ax.text(x + w / 2, y + h - 3.6 - i * 1.75, linha, ha="center", va="top", fontsize=tam, color="#222222")


def seta(ax, origem, destino, cor=AZUL_ESCURO, estilo="-|>", tracejada=False, curva=0.0, texto=None, desloc=(0, 0.8)):
    ax.add_patch(FancyArrowPatch(origem, destino, arrowstyle=estilo, mutation_scale=11, color=cor, linewidth=1.2,
                                 linestyle="--" if tracejada else "-", connectionstyle=f"arc3,rad={curva}"))
    if texto:
        mx, my = (origem[0] + destino[0]) / 2 + desloc[0], (origem[1] + destino[1]) / 2 + desloc[1]
        ax.text(mx, my, texto, fontsize=6.4, color=cor, ha="center", va="bottom", style="italic")


def pagina_diagrama(pdf: PdfPages) -> None:
    fig, ax = nova_pagina()
    cabecalho(ax, "Diagrama Conceitual da Arquitetura da Solução (PoC)",
              "Agente Orquestrador (LangChain create_agent sobre LangGraph, padrão ReAct) que consulta o banco SRAG, "
              "gera gráficos e busca notícias para produzir um relatório auditável.", 1)

    # Coluna 1 — usuário e relatório
    caixa(ax, 2.5, 47, 17, 9, "Analista de Saúde", ["Solicita o relatório", "(HumanMessage)"], borda=AZUL_ESCURO)
    caixa(ax, 2.5, 16, 17, 17, "Relatório Executivo", ["docs/relatorio_teste_srag.md", "4 métricas + limitações",
          "2 gráficos comentados", "Notícias: URL + data", "Metadados de execução", "(anexados pelo código)"],
          borda=VERDE, fundo="#eef8f6")

    # Camada de governança
    ax.add_patch(FancyBboxPatch((22.5, 5.5), 37.5, 54, boxstyle="round,pad=0.3,rounding_size=1", linewidth=1.2,
                                edgecolor=CINZA, facecolor="#f7f8fa", linestyle="--"))
    ax.text(41.25, 58.3, "CAMADA DE GOVERNANÇA, GUARDRAILS E AUDITORIA", ha="center", fontsize=8,
            fontweight="bold", color=CINZA)
    caixa(ax, 24.5, 44.5, 33.5, 12.3, "Agente Principal (Orquestrador) — src/agent.py",
          ["LangChain create_agent → grafo ReAct no LangGraph", "System prompt com data real da execução e período da base",
           "Retry com exponential backoff (429 / 5xx)"], borda=AZUL_ESCURO, fundo="#e8eef7", cor_titulo=AZUL_ESCURO)
    caixa(ax, 24.5, 26.5, 15.5, 14.5, "LLM — Google Gemini", ["gemini-3.5-flash-lite", "(configurável: GEMINI_MODEL)",
          "Raciocínio, escolha das", "tools e redação do", "relatório (não calcula", "as métricas)"], borda=AZUL, fundo="#eaf3fb")
    caixa(ax, 42, 26.5, 16, 14.5, "Guardrails em código", ["validar_sql: 1 SELECT/WITH", "agregado, sem DDL/DML",
          "SQLite mode=ro + autorizador", "Escopo da busca web", "Anti prompt injection", "Validação de saída"],
          borda=LARANJA, fundo="#fdf0eb")
    caixa(ax, 24.5, 7.5, 33.5, 15.5, "Auditoria e Transparência — src/audit.py",
          ["Logger dedicado srag.audit → docs/agent_audit.log", "Formato: timestamp | nível | run_id | EVENTO | JSON",
           "DECISAO_AGENTE, TOOL_INICIO/FIM, SQL_VALIDADA/EXECUTADA,", "GUARDRAIL_*, NOTICIAS_RETORNADAS (URLs e datas),",
           "VALIDACAO_SAIDA, EXECUCAO_INICIO/FIM", "Ruído HTTP de bibliotecas externas silenciado"],
          borda=ROXO, fundo="#f3eff8")

    # Coluna 3 — tools
    tools = [
        (49.5, "Tool 1: calcular_metricas_srag", ["SQL fixo e determinístico", "4 métricas + período da base"]),
        (38.0, "Tool 2: consultar_banco_srag", ["SQL complementar validado", "somente leitura e agregado"]),
        (26.5, "Tool 3: gerar_graficos_srag", ["Pandas + Matplotlib", "diário 30 d e mensal 12 m"]),
        (15.0, "Tool 4: buscar_noticias_srag", ["DuckDuckGo News estruturado", "título, veículo, URL e data"]),
    ]
    for y, titulo, linhas in tools:
        caixa(ax, 64, y, 17, 8.5, titulo, linhas, borda=VERDE, tam=7)

    # Coluna 4 — dados e fontes externas
    caixa(ax, 84.5, 52, 13, 7, "Open DATASUS", ["CSV SIVEP-Gripe (SRAG)"], borda=CINZA, tam=7)
    caixa(ax, 84.5, 41.5, 13, 8, "ETL — src/etl.py", ["Minimização (LGPD)", "Idade via TP_IDADE"], borda=CINZA, tam=7)
    caixa(ax, 84.5, 30, 13, 9, "Banco SQLite", ["srag_dados.db", "tabela srag_info", "aberto em mode=ro"], borda=AZUL, tam=7)
    caixa(ax, 84.5, 21, 13, 6.5, "Gráficos PNG", ["docs/grafico_*.png"], borda=AZUL, tam=7)
    caixa(ax, 84.5, 7.5, 13, 11, "Web (notícias)", ["DuckDuckGo News", "conteúdo isolado como", "DADO NÃO CONFIÁVEL"],
          borda=LARANJA, tam=7)

    # Setas principais
    seta(ax, (19.7, 51.5), (24.3, 51.5), texto="pedido")
    seta(ax, (29, 44.3), (29, 41.2), texto="prompt + tools", desloc=(3.6, -0.6))
    seta(ax, (36, 41.2), (36, 44.3), texto="tool calls / texto", desloc=(4.6, -0.6))
    seta(ax, (24.3, 46), (19.7, 30), curva=0.25, cor=VERDE, texto="relatório", desloc=(-1.2, 0))
    # Barramento de tools
    ax.plot([58.2, 61.5], [50.5, 50.5], color=AZUL_ESCURO, linewidth=1.2)
    ax.plot([61.5, 61.5], [19.25, 53.75], color=AZUL_ESCURO, linewidth=1.2)
    for y, *_ in tools:
        seta(ax, (61.5, y + 4.25), (63.8, y + 4.25))
    seta(ax, (61.5, 33.7), (58.2, 33.7), cor=LARANJA, tracejada=True, estilo="<|-|>", texto="valida", desloc=(0, 0.3))
    seta(ax, (61.5, 16), (58.2, 16), cor=ROXO, tracejada=True, texto="eventos", desloc=(0, 0.3))
    # Dados
    seta(ax, (91, 51.8), (91, 49.7), cor=CINZA)
    seta(ax, (91, 41.3), (91, 39.2), cor=CINZA)
    seta(ax, (81.2, 53.75), (84.3, 36.5), cor=AZUL, texto="leitura", desloc=(-2.2, 1.2))
    seta(ax, (81.2, 42.25), (84.3, 34.5), cor=AZUL)
    seta(ax, (81.2, 30.75), (84.3, 32.5), cor=AZUL)
    seta(ax, (81.2, 29), (84.3, 24.25), cor=AZUL, texto="salva", desloc=(-0.4, -0.2))
    seta(ax, (84.3, 13), (81.2, 19.25), cor=LARANJA, estilo="<|-|>", texto="consulta / resultados", desloc=(-3.5, -5.2))

    ax.text(50, 3.3, "Fluxo: pedido → Orquestrador ↔ LLM → tools (métricas, SQL, gráficos, notícias) → guardrails e "
            "auditoria em cada passo → validação de saída → relatório com metadados.", ha="center", fontsize=7.6,
            color=AZUL_ESCURO)
    fig.savefig(SAIDA_PNG, dpi=130)
    pdf.savefig(fig)
    plt.close(fig)


LINHAS_TABELA = [
    ("Agente Principal (Orquestrador)", "LangChain create_agent (grafo ReAct do LangGraph) — src/agent.py",
     "Decide a ordem das tools; recebe no system prompt a data real da execução e o período da base; retry com "
     "exponential backoff; anexa metadados de execução gerados pelo código."),
    ("LLM", "Google Gemini gemini-3.5-flash-lite (configurável via GEMINI_MODEL no .env)",
     "Raciocina, escolhe ferramentas e redige o relatório. Não calcula as métricas (reduz alucinação numérica)."),
    ("Métricas determinísticas", "Tool calcular_metricas_srag — src/metrics.py",
     "SQL fixo e testado: taxa de aumento (bruta e ajustada ao atraso de notificação), letalidade hospitalar, "
     "proporção de casos em UTI (proxy) e vacinação entre internados."),
    ("Banco de dados", "SQLite srag_dados.db + tool consultar_banco_srag",
     "Conexão mode=ro com autorizador; validador: 1 SELECT/WITH agregado, sem comentários, DDL/DML, PRAGMA ou "
     "ATTACH, só a tabela srag_info; máximo de 50 linhas."),
    ("Gráficos", "Tool gerar_graficos_srag — src/charts.py",
     "Diário dos últimos 30 dias com faixa de atraso de notificação; mensal de 12 meses com meses parciais e sem "
     "cobertura sinalizados (nunca exibidos como zero)."),
    ("Fontes de notícias", "Tool buscar_noticias_srag — DuckDuckGo News (langchain-community / ddgs)",
     "Retorno estruturado (título, veículo, URL, data); escopo validado; sanitização e delimitadores de dado não "
     "confiável contra prompt injection indireto."),
    ("Governança e auditoria", "Logger dedicado srag.audit → docs/agent_audit.log — src/audit.py",
     "Uma linha por evento com run_id e JSON: decisões do agente, argumentos das tools, SQL validada, bloqueios de "
     "guardrails e URLs das notícias. Ruído HTTP silenciado."),
    ("Guardrail de saída", "src/report.py",
     "Verifica presença das 4 métricas e dos 2 gráficos, período real da base, URLs rastreáveis à busca e "
     "ausência de dados pessoais; resultado registrado no log e no relatório."),
    ("Dados sensíveis (LGPD)", "Pipeline ETL — src/etl.py",
     "Minimização: 8 colunas analíticas; identificadores descartados; idade normalizada com TP_IDADE e faixa "
     "etária; códigos fora do dicionário anulados; relatório docs/etl_qualidade.json."),
]


def pagina_tabela(pdf: PdfPages) -> None:
    fig, ax = nova_pagina()
    cabecalho(ax, "Especificação dos Componentes e Critérios de Avaliação",
              "Mapeamento entre componentes da arquitetura, tecnologia implementada e papel na governança.", 2)
    colunas = [(3, 19, 26, "Componente / Critério"), (22, 28, 44, "Tecnologia implementada"),
               (50, 47, 92, "Papel na arquitetura e na governança")]
    y = 59.5
    altura_cab = 3
    ax.add_patch(plt.Rectangle((3, y - altura_cab), 94, altura_cab, color=AZUL_ESCURO))
    for x, _, _, titulo in colunas:
        ax.text(x + 0.8, y - altura_cab / 2, titulo, va="center", fontsize=9, color="white", fontweight="bold")
    y -= altura_cab
    for i, (comp, tec, papel) in enumerate(LINHAS_TABELA):
        textos = [textwrap.wrap(t, largura) for t, (_, _, largura, _) in zip((comp, tec, papel), colunas)]
        altura = max(len(t) for t in textos) * 1.5 + 1.3
        ax.add_patch(plt.Rectangle((3, y - altura), 94, altura, facecolor="#f4f6f9" if i % 2 else "white",
                                   edgecolor="#d0d5dd", linewidth=0.6))
        for (x, _, _, _), linhas, negrito in zip(colunas, textos, (True, False, False)):
            for j, linha in enumerate(linhas):
                ax.text(x + 0.8, y - 1.0 - j * 1.5, linha, va="top", fontsize=7.6, color="#222222",
                        fontweight="bold" if negrito else "normal")
        y -= altura
    for x in (22, 50):
        ax.plot([x, x], [59.5, y], color="#d0d5dd", linewidth=0.6)
    ax.text(3, y - 2.5, "Limitações declaradas: a base contém apenas casos de SRAG notificados (majoritariamente hospitalizados); "
            "vacinação é medida entre internados; UTI é proxy (sem total de leitos);", fontsize=7.6, color=CINZA)
    ax.text(3, y - 4.3, "os últimos dias da base sofrem atraso de notificação. Detalhes no README.md.", fontsize=7.6,
            color=CINZA)
    pdf.savefig(fig)
    plt.close(fig)


def main() -> None:
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    with PdfPages(SAIDA) as pdf:
        pagina_diagrama(pdf)
        pagina_tabela(pdf)
        info = pdf.infodict()
        info["Title"] = "Diagrama Conceitual da Arquitetura — Agente SRAG"
        info["Author"] = "Wendell Barbosa Costa"
    print(f"Diagrama gerado em {SAIDA.relative_to(ROOT_DIR)} e {SAIDA_PNG.relative_to(ROOT_DIR)}")


if __name__ == "__main__":
    main()
