# Relatório Executivo de Inteligência Epidemiológica: Síndrome Respiratória Aguda Grave (SRAG)

- **Data e Hora de Emissão:** 25/11/2026 02:47 (UTC-0300)
- **Período Coberto pela Base:** 29/12/2024 a 26/06/2025 (180 dias; 165.397 notificações no SIVEP-Gripe / Open DATASUS)
- **Defasagem Operacional da Base:** 517 dias em relação à emissão atual
- **Agente Orquestrador:** Indicium HealthCare (Modelo: gemini-3.5-flash-lite)

---

## 1. Sumário Executivo

Este relatório apresenta a análise consolidada das notificações de Síndrome Respiratória Aguda Grave (SRAG) com base no sistema SIVEP-Gripe. No período de 180 dias avaliado (29/12/2024 a 26/06/2025), foram registradas **165.397 notificações**. A análise evidencia uma alta expressiva de casos no primeiro semestre de 2025, com pico diário em 02/06/2025 (2.770 casos) e pico mensal em maio de 2025 (50.869 casos). 

Destaca-se uma **taxa de aumento de casos ajustada ao atraso de notificação de +19,94%** na janela recente, enquanto a taxa bruta aponta -8,15% devido à subnotificação inerente aos últimos 7 dias da base. A letalidade hospitalar entre os casos com desfecho conhecido situa-se em **7,96%**, com **29,42%** de admissão em UTI entre os registros com a informação preenchida (proxy). A cobertura vacinal entre os internados com resposta válida é de **76,09%** para Covid-19 e **32,14%** para Influenza.

---

## 2. Tabela Consolidada das Métricas Obrigatórias

| Métrica | Valor Calculado | Numerador / Denominador | Definição Curta |
| :--- | :---: | :---: | :--- |
| **Taxa de Aumento de Casos (Bruta / Ajustada)** | Bruta: **-8,15%**<br>Ajustada: **+19,94%** | Bruta: (44.486 / 48.431) - 1<br>Ajustada: (51.654 / 43.067) - 1 | Variação percentual do nº de casos notificados nos últimos 30 dias da base vs. os 30 dias imediatamente anteriores (com e sem exclusão dos últimos 7 dias). |
| **Taxa de Mortalidade (Letalidade Hospitalar)** | **7,96%** (sobre desfechos conhecidos)<br>**5,98%** (sobre o total) | Óbitos por SRAG (9.885) / Desfechos conhecidos (124.188) [Total: 165.397] | Proporção de óbitos por SRAG entre os pacientes internados com desfecho encerrado (Cura ou Óbito). |
| **Taxa de Ocupação de UTI (Proxy)** | **29,42%** (sobre válidos)<br>**25,71%** (sobre o total) | Internados em UTI (42.519) / Registros válidos de UTI (144.540) [Total: 165.397] | Proporção de pacientes com SRAG admitidos em unidade de terapia intensiva entre os casos com informação preenchida. |
| **Taxa de Vacinação (Internados)** | Covid-19: **76,09%** (ou **75,46%** do total)<br>Influenza: **32,14%** (ou **29,05%** do total) | Covid: 124.808 / 164.025<br>Influenza: 48.055 / 149.529 [Total: 165.397] | Proporção de vacinados entre os casos de SRAG notificados com a informação preenchida (1=Sim ou 2=Não). |

---

## 3. Interpretação Detalhada das Métricas e Limitações Metodológicas

1. **Taxa de Aumento de Casos:** A versão bruta aponta uma variação de -8,15%, mas trata-se de um artefato estatístico decorrente do **atraso de notificação** (período de 20/06/2025 a 26/06/2025). Ao excluir os últimos 7 dias (ajuste), a variação real revela um crescimento de **+19,94%** nas internações por SRAG, demonstrando aceleração da circulação viral no período pré-inverno.
2. **Taxa de Mortalidade (Letalidade Hospitalar):** O valor de 7,96% refere-se exclusivamente aos pacientes cujo desfecho foi encerrado (cura ou óbito por SRAG). Há 37.470 registros sem desfecho preenchido na base, o que significa que a letalidade final poderá sofrer ajustes à medida que esses casos forem encerrados pelos serviços de saúde.
3. **Taxa de Ocupação de UTI (Proxy):** O percentual de 29,42% indica que quase um terço dos pacientes graves notificados necessitaram de suporte intensivo. Ressalta-se que **não** se trata da taxa de ocupação física de leitos hospitalares, uma vez que a base do SIVEP-Gripe não contabiliza a capacidade total de leitos instalados na rede (dado que exigiria cruzamento com o CNES).
4. **Taxa de Vacinação entre Internados:** A cobertura de 76,09% para Covid-19 e 32,14% para Influenza reflete **apenas** o perfil dos indivíduos que desenvolveram SRAG grave a ponto de necessitar de notificação hospitalar. Trata-se de um **viés de seleção**: estes números não representam a cobertura vacinal da população geral e não permitem inferir a eficácia ou efetividade vacinal de forma isolada, sendo necessários dados populacionais complementares (SI-PNI).

---

## 4. Evolução Temporal e Análise Gráfica

### 4.1. Gráfico Diário (Últimos 30 Dias da Base)
O gráfico abaixo exibe a evolução diária das notificações de SRAG entre 28/05/2025 e 26/06/2025.

![Casos diários de SRAG – últimos 30 dias da base](grafico_diario_30d.png)

**Comentário Analítico:** A curva diária exibe patamares elevados de internações ao longo de junho, com pico em 02/06/2025 (2.770 casos e média diária estável de 1.672,4 casos). A queda abrupta observada nos últimos 7 dias da série (encerrando com 3 casos em 26/06/2025) **não reflete uma trégua epidemiológica**, mas sim o atraso inerente ao fluxo de digitação e encerramento de fichas de notificação no SIVEP-Gripe.

### 4.2. Gráfico Mensal (Janela de 12 Meses)
O gráfico abaixo sintetiza o volume mensal de casos na janela de 12 meses coberta pela base (29/12/2024 a 26/06/2025).

![Casos mensais de SRAG – janela de 12 meses](grafico_mensal_12m.png)

**Comentário Analítico:** A base de dados cobre um período de 180 dias (5 meses completos: janeiro a maio de 2025, além de meses parciais em dezembro de 2024 e junho de 2025). Os meses de julho a novembro de 2024 encontram-se fora do escopo da base ("sem dados"). Observa-se uma nítida escalada sazonal a partir de fevereiro de 2025 (14.871 casos), acelerando fortemente em abril (29.377) e atingindo o ápice em maio de 2025 com **50.869 casos**, evidenciando a forte pressão sobre a rede hospitalar no período de transição para o outono/inverno.

---

## 5. Contexto de Notícias Recentes

Para complementar a análise histórica do primeiro semestre de 2025 com o panorama atual de circulação de vírus respiratórios, foram mapeadas as publicações mais recentes de órgãos de saúde e imprensa especializada:

* A Fundação Oswaldo Cruz (Fiocruz) emitiu novos alertas apontando tendência de crescimento de casos de Síndrome Respiratória Aguda Grave (SRAG) associados à **Covid-19** e a outros vírus respiratórios no cenário nacional ([InfoGripe: casos de SRAG no RJ apresentam nível de alerta com tendência de aumento](https://agencia.fiocruz.br/infogripe-casos-de-srag-no-rj-apresentam-nivel-de-alerta-com-tendencia-de-aumento), Agência Fiocruz de Notícias, 19/11/2026; [Covid-19 volta a crescer no Brasil, enquanto Acre permanece fora dos grupos de alerta para SRAG](https://portalacre.com.br/2026/11/covid-19-volta-a-crescer-no-brasil-enquanto-acre-permanece-fora-dos-grupos-de-alerta-para-srag/), portalacre, 20/11/2026).
* Dados epidemiológicos recentes indicam que patógenos como o **rinovírus** e o **metapneumovírus** mantêm forte relevância na etiologia das internações por SRAG, com destaque para o acometimento de crianças pequenas ([Rinovírus é o vírus mais identificado em pacientes com Srag, mostra a Fiocruz](https://agorarn.com.br/saude/rinovirus-casos-srag-fiocruz-resfriado/), Agora RN, 13/11/2026; [InfoGripe alerta para casos graves em crianças pequenas: os sinais na respiração que exigem atenção](https://www.msn.com/pt-br/noticias/noticias/infogripe-alerta-para-casos-graves-em-crianças-pequenas-os-sinais-na-respiração-que-exigem-atenção/ar-AA2huNZP), Tua Saúde, 16/11/2026; [InfoGripe aponta alta de casos graves por metapneumovírus, rinovírus e Covid-19](https://agorarn.com.br/saude/infogripe-alta-casos-graves-virus/), Agora RN, 10/11/2026).
* *Nota metodológica:* As notícias refletem o contexto atual de monitoramento (novembro de 2026), enquanto a base de dados estruturados (SIVEP-Gripe) abrange o período de dezembro de 2024 a junho de 2025. Portanto, as menções jornalísticas servem como contexto de vigilância contínua e não substituem os achados numéricos retrospectivos da base hospitalar.

---

## 6. Fontes e Referências Externas

1. Agência Fiocruz de Notícias (19/11/2026) – *InfoGripe: casos de SRAG no RJ apresentam nível de alerta com tendência de aumento*. Disponível em: [https://agencia.fiocruz.br/infogripe-casos-de-srag-no-rj-apresentam-nivel-de-alerta-com-tendencia-de-aumento](https://agencia.fiocruz.br/infogripe-casos-de-srag-no-rj-apresentam-nivel-de-alerta-com-tendencia-de-aumento).
2. portalacre (20/11/2026) – *Covid-19 volta a crescer no Brasil, enquanto Acre permanece fora dos grupos de alerta para SRAG*. Disponível em: [https://portalacre.com.br/2026/11/covid-19-volta-a-crescer-no-brasil-enquanto-acre-permanece-fora-dos-grupos-de-alerta-para-srag/](https://portalacre.com.br/2026/11/covid-19-volta-a-crescer-no-brasil-enquanto-acre-permanece-fora-dos-grupos-de-alerta-para-srag/).
3. Agora RN (13/11/2026) – *Rinovírus é o vírus mais identificado em pacientes com Srag, mostra a Fiocruz*. Disponível em: [https://agorarn.com.br/saude/rinovirus-casos-srag-fiocruz-resfriado/](https://agorarn.com.br/saude/rinovirus-casos-srag-fiocruz-resfriado/).
4. Tua Saúde / MSN (16/11/2026) – *InfoGripe alerta para casos graves em crianças pequenas: os sinais na respiração que exigem atenção*. Disponível em: [https://www.msn.com/pt-br/noticias/noticias/infogripe-alerta-para-casos-graves-em-crianças-pequenas-os-sinais-na-respiração-que-exigem-atenção/ar-AA2huNZP](https://www.msn.com/pt-br/noticias/noticias/infogripe-alerta-para-casos-graves-em-crianças-pequenas-os-sinais-na-respiração-que-exigem-atenção/ar-AA2huNZP).
5. Agora RN (10/11/2026) – *InfoGripe aponta alta de casos graves por metapneumovírus, rinovírus e Covid-19*. Disponível em: [https://agorarn.com.br/saude/infogripe-alta-casos-graves-virus/](https://agorarn.com.br/saude/infogripe-alta-casos-graves-virus/).
6. Tua Saúde / MSN (14/11/2026) – *Fiocruz emite alerta sobre alta de infecções respiratórias e Covid-19 no Brasil: veja os sintomas mais comuns*. Disponível em: [https://www.msn.com/pt-br/noticias/noticias/fiocruz-emite-alerta-sobre-alta-de-infecções-respiratórias-e-covid-19-no-brasil-veja-os-sintomas-mais-comuns/ar-AA2hqjiv](https://www.msn.com/pt-br/noticias/noticias/fiocruz-emite-alerta-sobre-alta-de-infecções-respiratórias-e-covid-19-no-brasil-veja-os-sintomas-mais-comuns/ar-AA2hqjiv).

---
### Metadados de execução (gerados automaticamente pelo código, não pelo LLM)

| Campo | Valor |
| :--- | :--- |
| ID da execução | `f8bd1ae14350` |
| Data/hora da execução | 25/11/2026 02:47:10 (UTC-0300) |
| Modelo LLM | `gemini-3.5-flash-lite` |
| Período da base | 29/12/2024 a 26/06/2025 (165397 notificações) |
| Ferramentas acionadas | calcular_metricas_srag, gerar_graficos_srag, buscar_noticias_srag |
| URLs citadas rastreáveis à busca | 6 de 6 retornadas |
| Verificação automática de saída | Aprovado |
| Trilha de auditoria | `docs/agent_audit.log` (filtrar pelo ID da execução) |

> **Revisão humana pós-geração (03/12/2026):** correção ortográfica ("emiu" → "emitiu") e padronização do Sumário Executivo para os percentuais sobre respostas válidas, alinhados à tabela principal. Nenhum valor numérico foi alterado.
