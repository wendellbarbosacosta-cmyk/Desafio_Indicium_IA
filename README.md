# Agente de IA para Inteligência Epidemiológica de SRAG — Desafio Indicium

Solução de **IA Generativa baseada em agente** desenvolvida para a Prova de Conceito (PoC) da Indicium HealthCare Inc. Um **Agente Orquestrador** consulta dados reais de internações por Síndrome Respiratória Aguda Grave (SRAG) do Open DATASUS. Ele calcula as métricas obrigatórias de forma determinística, gera os gráficos e busca notícias em tempo real. Com isso, produz um relatório executivo auditável, com fontes citadas e limitações declaradas.

- 📄 Diagrama conceitual da arquitetura: [`docs/diagrama_arquitetura_srag.pdf`](docs/diagrama_arquitetura_srag.pdf)
- 📊 Relatório gerado pelo agente: [`docs/relatorio_teste_srag.md`](docs/relatorio_teste_srag.md)
- 🧾 Trilha de auditoria: [`docs/agent_audit.log`](docs/agent_audit.log)
- 🧹 Relatório de qualidade do ETL: [`docs/etl_qualidade.json`](docs/etl_qualidade.json)

---

## 1. Arquitetura

```mermaid
flowchart LR
    U[Analista de Saúde] --> O["Agente Orquestrador<br/>LangChain create_agent (LangGraph / ReAct)"]
    O <--> L["LLM Google Gemini<br/>gemini-3.5-flash-lite"]
    O --> T1["calcular_metricas_srag<br/>SQL fixo e determinístico"]
    O --> T2["consultar_banco_srag<br/>SQL validado, somente leitura"]
    O --> T3["gerar_graficos_srag<br/>Pandas + Matplotlib"]
    O --> T4["buscar_noticias_srag<br/>DuckDuckGo News estruturado"]
    T1 & T2 & T3 --> DB[("SQLite srag_dados.db<br/>mode=ro")]
    T4 --> W[(Web)]
    O --> R["Relatório + metadados"]
    O -.-> A["docs/agent_audit.log"]
    G["Guardrails em código"] -.-> T2 & T4 & R
```

| Componente | Tecnologia | Papel |
| :--- | :--- | :--- |
| Orquestrador | `langchain.agents.create_agent`, que compila um grafo ReAct no **LangGraph** | Decide quando e como usar cada ferramenta e sintetiza o relatório |
| LLM | Google Gemini `gemini-3.5-flash-lite` (configurável) | Raciocínio, escolha das tools e redação. **Não calcula métricas** |
| Tool 1 | `calcular_metricas_srag` ([src/metrics.py](src/metrics.py)) | 4 métricas por SQL fixo e testado (determinístico e auditável) |
| Tool 2 | `consultar_banco_srag` ([src/tools.py](src/tools.py)) | Recortes complementares (UF, faixa etária) via SQL validado e somente leitura |
| Tool 3 | `gerar_graficos_srag` ([src/charts.py](src/charts.py)) | Gráfico diário (30 dias) e mensal (12 meses) |
| Tool 4 | `buscar_noticias_srag` ([src/tools.py](src/tools.py)) | Notícias com título, veículo, URL e data, isoladas como dado não confiável |
| Guardrails | [src/guardrails.py](src/guardrails.py), [src/report.py](src/report.py) | SQL, escopo, anti prompt injection e validação de saída |
| Auditoria | [src/audit.py](src/audit.py) | Logger dedicado com decisões, argumentos, SQL, bloqueios e fontes |

**Por que essa arquitetura?**
- O padrão ReAct permite que o agente decida a sequência de ferramentas e faça consultas complementares quando necessário.
- Os números críticos ficam fora do LLM. As métricas vêm de uma função determinística e testada, o que elimina alucinação numérica e permite reproduzir cada valor.
- O LLM fica responsável pelo que faz bem: interpretar, contextualizar com notícias e redigir.
- Os guardrails são aplicados **em código** e a auditoria é registrada **em cada passo**, não apenas no prompt.

---

## 2. Estrutura do projeto

```
Desafio_Indicium_IA/
├── data/
│   ├── srag_dados.db                     # SQLite analítico (tabela srag_info) gerado pelo ETL
│   ├── Dicionario_de_Dados_SRAG_Hospitalizado.pdf
│   └── dados_srag.csv                    # CSV bruto (NÃO versionado, > 100 MB, ver seção 3)
├── docs/
│   ├── diagrama_arquitetura_srag.pdf     # Diagrama conceitual (A4 paisagem)
│   ├── relatorio_teste_srag.md           # Relatório gerado pelo agente
│   ├── grafico_diario_30d.png            # Casos diários – últimos 30 dias da base
│   ├── grafico_mensal_12m.png            # Casos mensais – janela de 12 meses
│   ├── agent_audit.log                   # Trilha de auditoria do agente
│   └── etl_qualidade.json                # Métricas de qualidade/limpeza do ETL
├── scripts/
│   └── gerar_diagrama.py                 # Regenera o PDF do diagrama
├── src/
│   ├── config.py                         # Caminhos (pathlib), modelo e parâmetros
│   ├── etl.py                            # CSV -> SQLite (minimização, limpeza, idade)
│   ├── guardrails.py                     # Validador SQL, SQLite mode=ro, anti-injection
│   ├── metrics.py                        # Métricas determinísticas
│   ├── charts.py                         # Gráficos obrigatórios
│   ├── tools.py                          # Tools do agente
│   ├── prompts.py                        # System prompt com contexto temporal real
│   ├── report.py                         # Guardrail de saída e metadados
│   ├── audit.py                          # Logger de auditoria + callback do LangChain
│   └── agent.py                          # Orquestrador (ponto de entrada)
├── tests/                                # Testes unitários (pytest, sem chamadas à API)
├── .env.example
├── pytest.ini
├── requirements.txt
└── README.md
```

Todos os caminhos são resolvidos com `pathlib.Path(__file__).resolve().parent.parent`. Por isso, os scripts funcionam a partir de qualquer diretório.

---

## 3. Dados (Open DATASUS)

- **Fonte:** [SRAG 2019 a 2026 – Open DATASUS](https://dadosabertos.saude.gov.br/dataset/srag-2019-a-2026)
- **Arquivo de dados:** https://dadosabertos.saude.gov.br/dataset/srag-2019-a-2026/resource/d96d6348-083a-4184-a39a-794b5e8ec337
- **Dicionário de dados:** https://dadosabertos.saude.gov.br/dataset/srag-2019-a-2026/resource/3135ac9c-2019-4989-a893-2ed50ebd8e68 (cópia em `data/`)

Baixe o CSV e salve como **`data/dados_srag.csv`**. O arquivo usa separador `;` e não é versionado por ter mais de 100 MB. O banco `data/srag_dados.db` já está versionado, então o agente roda sem o CSV.

**Período coberto pelo arquivo utilizado:** 29/12/2024 a 26/06/2025, com 165.397 notificações (~6 meses).

### Decisões do ETL ([src/etl.py](src/etl.py))

| Coluna de origem | Uso | Tratamento |
| :--- | :--- | :--- |
| `NU_NOTIFIC` | Deduplicação | Usada só para remover duplicatas e **descartada** (identificador) |
| `DT_NOTIFIC` | Séries temporais, taxa de aumento | Conversão de data (ISO ou DD/MM/AAAA). Datas inválidas são removidas. Janela máxima de 365 dias |
| `SG_UF_NOT` | Recortes geográficos | Padronização. UF fora das 27 válidas vira NULL |
| `NU_IDADE_N` + `TP_IDADE` | Idade | Normalizada para anos (`TP_IDADE`: 1=dias, 2=meses, 3=anos). Valores negativos ou acima do limite da unidade (31 dias, 11 meses, 120 anos) viram NULL, por exemplo −9 e 141. Gera `IDADE_ANOS` e `FAIXA_ETARIA` |
| `EVOLUCAO`, `UTI`, `VACINA_COV`, `VACINA` | Métricas | Códigos fora do dicionário viram NULL. O código 9 (ignorado) é preservado |

As cerca de 180 demais colunas não são lidas: nome, datas de nascimento, município, raça, CPF etc. ficam de fora. Os resultados da limpeza ficam em `docs/etl_qualidade.json`. Na base atual, 6 idades inválidas foram anuladas e não havia duplicatas nem datas inválidas. O banco é gravado de forma atômica, em arquivo temporário seguido de substituição.

---

## 4. Métricas e definições

Todas são calculadas por `calcular_metricas_srag` sobre a base inteira, com SQL fixo.

| Métrica | Fórmula | Observação |
| :--- | :--- | :--- |
| **Taxa de aumento de casos** | (casos nos últimos 30 dias − casos nos 30 dias anteriores) / casos nos 30 dias anteriores | Reportada **bruta** e **ajustada**. A ajustada exclui os 7 dias mais recentes, que sofrem atraso de notificação |
| **Taxa de mortalidade** | óbitos por SRAG (`EVOLUCAO=2`) / casos com desfecho conhecido (`EVOLUCAO` ∈ {1,2,3}) | Letalidade hospitalar. Também é reportada sobre o total |
| **Taxa de ocupação de UTI** | casos com `UTI=1` / casos com `UTI` ∈ {1,2} | **Proxy**: proporção de casos admitidos em UTI, já que a base não traz o total de leitos |
| **Taxa de vacinação** | vacinados (`=1`) / respostas válidas (`1` ou `2`), para Covid-19 (`VACINA_COV`) e Influenza (`VACINA`) | Cobertura **entre internados** por SRAG, não da população |

---

## 5. Guardrails (aplicados em código)

1. **SQL somente leitura em duas camadas.**
   - O SQLite é aberto com URI `mode=ro`, junto de um *authorizer* que nega qualquer ação que não seja leitura.
   - Antes de qualquer execução, `validar_sql` exige uma única instrução `SELECT`/`WITH`.
   - O validador bloqueia `INSERT/UPDATE/DELETE/DROP/ALTER/CREATE/ATTACH/PRAGMA/...`, ponto-e-vírgula múltiplo, comentários (`--`, `/* */`), tabelas internas `sqlite_*` e qualquer tabela que não seja `srag_info`.
   - Por privacidade, só aceita consultas agregadas. O resultado é limitado a 50 linhas.
2. **Defesa contra prompt injection indireto.**
   - Cada campo retornado pela busca é sanitizado: remoção de caracteres de controle, neutralização de padrões como "ignore as instruções anteriores" e truncamento.
   - O bloco é isolado entre `<<<INICIO_DADOS_EXTERNOS_NAO_CONFIAVEIS>>>` e `<<<FIM_DADOS_EXTERNOS_NAO_CONFIAVEIS>>>`. O conteúdo externo não consegue forjar esses delimitadores.
   - O system prompt instrui o modelo a ignorar comandos contidos nesses trechos.
3. **Escopo.** A busca web só aceita consultas sobre saúde pública e vírus respiratórios.
4. **URLs.** Só links `http(s)` bem formados chegam ao LLM.
5. **Validação de saída** ([src/report.py](src/report.py)). Antes de salvar, o código verifica:
   - se as 4 métricas e os 2 gráficos estão presentes;
   - se o período real da base foi informado;
   - se as URLs citadas foram de fato retornadas pela busca;
   - se não há padrões de dados pessoais.

   O resultado vai para o log e para os metadados do relatório.
6. **Contexto temporal real.** A data da execução e o período coberto pela base são injetados no system prompt, o que evita datas inventadas.

## 6. Governança e transparência (auditoria)

O logger dedicado `srag.audit` grava em `docs/agent_audit.log`, com um evento estruturado por linha:

```
2026-11-25 02:50:01,123 | INFO    | run=3f9a1c2b7d4e | SQL_VALIDADA | {"sql": "SELECT SG_UF_NOT, COUNT(*) ..."}
```

- **Eventos registrados:** `EXECUCAO_INICIO/FIM`, `TENTATIVA_*`/`BACKOFF`, `LLM_CHAMADA`, `DECISAO_AGENTE` (ferramentas escolhidas e argumentos), `TOOL_INICIO/FIM`, `METRICAS_CALCULADAS`, `SQL_RECEBIDA/VALIDADA/EXECUTADA`, `GUARDRAIL_*` (bloqueios), `NOTICIAS_RETORNADAS` (URLs, datas e veículos), `GRAFICOS_GERADOS` e `VALIDACAO_SAIDA`.
- **Ruído silenciado:** o ruído HTTP de bibliotecas externas (`httpx`, `urllib3`, `google`, `ddgs`...) é silenciado.
- **Correlação:** cada execução tem um `run_id`, que também aparece nos metadados no fim do relatório.

## 7. Tratamento de dados sensíveis (LGPD)

- **Minimização:** só 8 colunas analíticas chegam ao banco. Nenhum identificador direto é armazenado.
- **Agregação:** o agente só acessa os dados por ferramentas que retornam agregados. A tool SQL bloqueia consultas não agregadas.
- **Saída:** o guardrail de saída procura padrões de dados pessoais (CPF, CNS, identificador de notificação).
- **Segredos:** a chave da API fica no `.env`, que é ignorado pelo Git. Há um modelo em `.env.example`.

---

## 8. Como executar

Requisitos: **Python 3.10+**. Testado com Python 3.14, LangChain 1.5, LangGraph 1.2 e langchain-google-genai 4.5.

```bash
# 1. Clonar e instalar
git clone https://github.com/wendellbarbosacosta-cmyk/Desafio_Indicium_IA.git
cd Desafio_Indicium_IA
python -m venv .venv && .venv\Scripts\activate      # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# 2. Configurar a chave (copie .env.example para .env)
#    GOOGLE_API_KEY="sua_chave"
#    GEMINI_MODEL=gemini-3.5-flash-lite   (opcional; este é o padrão)

# 3. (Opcional) Regenerar o banco a partir do CSV salvo em data/dados_srag.csv
python src/etl.py

# 4. Rodar os testes unitários (não chamam a API do Gemini nem a internet)
pytest

# 5. Executar o agente
python src/agent.py

# (Opcional) Regenerar o PDF do diagrama
python scripts/gerar_diagrama.py
```

O agente exibe o passo a passo no terminal. Ele salva os gráficos em `docs/`, grava o relatório em `docs/relatorio_teste_srag.md` e registra a trilha em `docs/agent_audit.log`.

> **Cota da API:** o plano gratuito do Gemini tem limite diário de requisições. Em erros 429/503, o agente faz retry com *exponential backoff*. Erros de autenticação ou de modelo inexistente não são repetidos. Se o modelo configurado não existir, o agente lista os IDs disponíveis na conta.

---

## 9. Limitações metodológicas

1. **Apenas casos de SRAG notificados.** A base contém praticamente só pacientes hospitalizados. As taxas descrevem essa população, não a população geral.
2. **Vacinação.** Mede a cobertura entre internados, com viés de seleção. Não permite concluir "proteção populacional" nem eficácia vacinal, o que exigiria dados do SI-PNI/IBGE.
3. **Ocupação de UTI.** É um proxy, a proporção de casos de SRAG admitidos em UTI. A taxa real de ocupação exigiria o total de leitos, disponível por exemplo no CNES.
4. **Mortalidade.** É a letalidade entre casos com desfecho conhecido. Os casos em aberto (~23% sem desfecho) podem alterar o valor.
5. **Atraso de notificação.** Os últimos dias da base estão incompletos (ex.: 26/06/2025 tem só 3 casos). Isso produz uma queda artificial na curva diária e na taxa de aumento bruta. Por isso o relatório traz a versão ajustada e o gráfico destaca esses dias.
6. **Janela de 12 meses incompleta.** O arquivo cobre só 29/12/2024 a 26/06/2025, com 5 meses completos. O gráfico mensal mostra a janela de 12 meses e sinaliza os meses parciais e os sem cobertura, que não aparecem como zero.
7. **Defasagem temporal.** As notícias refletem a data da execução, enquanto os dados terminam em 26/06/2025. Elas servem como contexto atual, não como explicação causal dos números da base.
8. **Busca web.** Depende da disponibilidade do DuckDuckGo. Se nada for encontrado, o relatório declara isso em vez de inventar fontes.

## 10. Testes

```bash
pytest
```

A suíte em `tests/` cobre:
- o validador SQL;
- o bloqueio de escrita no SQLite somente leitura;
- a sanitização e os delimitadores anti-injection, além do escopo da busca;
- a normalização de idade com `TP_IDADE` e a limpeza do ETL;
- o cálculo determinístico das métricas, sobre uma base sintética com resultados conhecidos;
- a sinalização dos meses nos gráficos;
- o formato do log de auditoria e o guardrail de saída;
- o retry com backoff.

Uma fixture autouse impede qualquer instanciação do cliente Gemini durante os testes.
