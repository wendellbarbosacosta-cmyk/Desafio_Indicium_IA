"""Pós-processamento do relatório: extração do texto, guardrail de saída e metadados."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from charts import data_br
from config import GRAFICO_DIARIO_NOME, GRAFICO_MENSAL_NOME

_RE_URL = re.compile(r"https?://[^\s)\]>\"'<]+")
_PADROES_DADOS_PESSOAIS = {
    "cpf": re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b"),
    "cns": re.compile(r"\b\d{15}\b"),
    "identificador_notificacao": re.compile(r"NU_NOTIFIC", re.IGNORECASE),
}
METRICAS_ESPERADAS = {
    "taxa_aumento_casos": re.compile(r"aumento|varia[cç][aã]o", re.IGNORECASE),
    "taxa_mortalidade": re.compile(r"mortalidade|letalidade", re.IGNORECASE),
    "taxa_ocupacao_uti": re.compile(r"\bUTI\b", re.IGNORECASE),
    "taxa_vacinacao": re.compile(r"vacina", re.IGNORECASE),
}


def extrair_texto(conteudo: object) -> str:
    """Extrai o texto da resposta do modelo (string ou lista de blocos)."""
    if isinstance(conteudo, str):
        return conteudo
    if isinstance(conteudo, list):
        partes = []
        for bloco in conteudo:
            if isinstance(bloco, str):
                partes.append(bloco)
            elif isinstance(bloco, dict) and bloco.get("type", "text") == "text":
                partes.append(bloco.get("text", ""))
        return "\n".join(p for p in partes if p)
    return str(conteudo or "")


def _normalizar_url(url: str) -> str:
    return url.rstrip(".,;:").rstrip("/")


def validar_relatorio(texto: str, urls_retornadas: set[str], periodo_base: dict) -> dict:
    """Guardrail de saída: verifica requisitos mínimos e rastreabilidade das fontes."""
    permitidas = {_normalizar_url(u) for u in urls_retornadas}
    citadas = {_normalizar_url(u) for u in _RE_URL.findall(texto)}
    nao_rastreaveis = sorted(citadas - permitidas)
    metricas_ausentes = [nome for nome, padrao in METRICAS_ESPERADAS.items() if not padrao.search(texto)]
    graficos_ausentes = [g for g in (GRAFICO_DIARIO_NOME, GRAFICO_MENSAL_NOME) if g not in texto]
    dados_pessoais = [nome for nome, padrao in _PADROES_DADOS_PESSOAIS.items() if padrao.search(texto)]
    periodo_ok = data_br(periodo_base["inicio"]) in texto and data_br(periodo_base["fim"]) in texto

    problemas = []
    if metricas_ausentes:
        problemas.append(f"métricas ausentes: {metricas_ausentes}")
    if graficos_ausentes:
        problemas.append(f"gráficos ausentes: {graficos_ausentes}")
    if permitidas and not (citadas & permitidas):
        problemas.append("nenhuma URL retornada pela busca foi citada")
    if nao_rastreaveis:
        problemas.append(f"URLs citadas que não vieram da ferramenta de busca: {nao_rastreaveis}")
    if dados_pessoais:
        problemas.append(f"possíveis dados pessoais: {dados_pessoais}")
    if not periodo_ok:
        problemas.append("período real da base não informado no relatório")

    return {
        "aprovado": not problemas,
        "problemas": problemas,
        "urls_citadas_rastreaveis": len(citadas & permitidas),
        "urls_retornadas_pela_busca": len(permitidas),
    }


def montar_metadados(
    run_id: str, modelo: str, data_execucao: datetime, periodo_base: dict,
    ferramentas: list[str], validacao: dict,
) -> str:
    """Bloco de metadados anexado pelo código (não gerado pelo LLM)."""
    status = "Aprovado" if validacao["aprovado"] else "Reprovado – " + "; ".join(validacao["problemas"])
    linhas = [
        "---",
        "### Metadados de execução (gerados automaticamente pelo código, não pelo LLM)",
        "",
        "| Campo | Valor |",
        "| :--- | :--- |",
        f"| ID da execução | `{run_id}` |",
        f"| Data/hora da execução | {data_execucao.strftime('%d/%m/%Y %H:%M:%S (UTC%z)')} |",
        f"| Modelo LLM | `{modelo}` |",
        f"| Período da base | {data_br(periodo_base['inicio'])} a {data_br(periodo_base['fim'])} "
        f"({periodo_base['total_registros']} notificações) |",
        f"| Ferramentas acionadas | {', '.join(ferramentas) or 'nenhuma'} |",
        f"| URLs citadas rastreáveis à busca | {validacao['urls_citadas_rastreaveis']} de "
        f"{validacao['urls_retornadas_pela_busca']} retornadas |",
        f"| Verificação automática de saída | {status} |",
        "| Trilha de auditoria | `docs/agent_audit.log` (filtrar pelo ID da execução) |",
    ]
    return "\n".join(linhas) + "\n"


def salvar_relatorio(texto: str, caminho: Path) -> None:
    """Salva o relatório Markdown em UTF-8."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(texto, encoding="utf-8")
