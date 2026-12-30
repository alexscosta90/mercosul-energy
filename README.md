# Mercosul Energy Analytics

[![Abrir dashboard no Streamlit](https://img.shields.io/badge/Streamlit-Abrir_dashboard-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://mercosul-energy-analytics.streamlit.app/)

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Databricks](https://img.shields.io/badge/Databricks-Serverless-FF3621?logo=databricks&logoColor=white)
![PySpark](https://img.shields.io/badge/PySpark-E25A1C?logo=apachespark&logoColor=white)
![Delta Lake](https://img.shields.io/badge/Delta_Lake-0066CC)
![DuckDB](https://img.shields.io/badge/DuckDB-152033?logo=duckdb&logoColor=FFF000)
![Plotly](https://img.shields.io/badge/Plotly-3F4F75?logo=plotly&logoColor=white)

**Como comparar a transição elétrica de países com escalas de geração tão diferentes?**
O projeto transforma dados anuais da Ember em cinco tabelas analíticas no Databricks e em um dashboard interativo.
Explore geração, demanda e intercâmbio elétrico de **Argentina, Brasil, Paraguai e Uruguai** entre **2000 e 2025**.

![Panorama de 2025 com indicadores regionais, mapa e ranking da participação renovável](docs/images/dashboard_overview.png)

## Resultados em números

Em 2025, as renováveis responderam por **79,27%** da eletricidade gerada nos quatro países.
A participação regional divide a geração renovável somada pela geração total do conjunto.

| Indicador | Período | Resultado |
|---|---|---:|
| Geração elétrica | 2025 | 974,80 TWh |
| Demanda elétrica | 2025 | 982,75 TWh |
| Intercâmbio elétrico | 2025 | 7,95 TWh de importação líquida |
| Geração renovável acumulada | 2000–2025 | 14.219,35 TWh |
| Geração solar acumulada | 2000–2025 | 305,18 TWh |
| Geração eólica acumulada | 2000–2025 | 910,14 TWh |

## Dashboard interativo

[Explore as cinco páginas no Streamlit](https://mercosul-energy-analytics.streamlit.app/). Os filtros de países e período acompanham a navegação.

| Página | Pergunta de negócio |
|---|---|
| Panorama energético | Como os países se comparam em geração, demanda e participação renovável? |
| Matriz elétrica e transição | Quais fontes predominam e quanto mudou a participação renovável em pontos percentuais? |
| Solar e eólica | Como cada tecnologia evoluiu em TWh e em participação na geração nacional? |
| Balanço elétrico | Quais países geraram mais do que demandaram e como evoluiu o intercâmbio anual? |
| Evolução proporcional | Qual país ampliou mais a geração em relação ao próprio ponto de partida? |

### Composição da matriz elétrica

Em 2025, a hidráulica respondeu por 99,36% da geração paraguaia e o gás por 55,85% da argentina.
Ao filtrar fontes, o denominador continua sendo a geração elétrica total de cada país.

![Participação das fontes na geração elétrica dos quatro países em 2025](docs/images/dashboard_matriz_eletrica.png)

### Intercâmbio elétrico

Em 2025, o Paraguai exportou 15,70 TWh líquidos. Nos gráficos, valores negativos indicam exportação líquida e positivos indicam importação líquida.

![Intercâmbio por país em 2025 e evolução anual de 2015 a 2025 em TWh](docs/images/dashboard_intercambio.png)

### Evolução proporcional

Com 2015 igual a 100, a geração total cresceu **31,39% no Brasil** e **5,71% na Argentina** até 2025.
O dashboard usa o primeiro ano selecionado como base. Os indicadores de base fixa da Gold preservam 2020.

![Evolução da geração total dos quatro países com índice 100 em 2015 e variação acumulada até 2025](docs/images/dashboard_evolucao_proporcional.png)

## Arquitetura e destaques técnicos

```mermaid
flowchart TD
    E["Ember · dados anuais"] --> L["Landing imutável"]
    L -->|Auto Loader| B["Bronze · histórico de capturas"]
    B -->|PySpark e MERGE| S["Silver · versão vigente"]
    S -->|Spark SQL| G["Gold · cinco tabelas Delta"]
    L -.-> A["Auditoria consolidada"]
    B -.-> A
    S -.-> A
    G --> A
    G --> P["Snapshot Parquet versionado"]
    P --> D["DuckDB"]
    D --> T["Streamlit e Plotly"]
```

- **Orquestração** — oito tarefas no Databricks serverless, com quatro cargas Bronze em paralelo e auditoria após a Gold.
- **Rastreabilidade** — o Unity Catalog governa volumes e tabelas. Cada país tem seu próprio checkpoint do Auto Loader.
- **Consumo independente** — o dashboard valida o manifesto, os contratos e os checksums SHA-256 dos cinco Parquet antes das consultas locais.

## Qualidade, idempotência e incrementalidade

A homologação reproduziu **1.716 chaves únicas na Silver** e **1.300 registros na Gold**, com equivalência de hashes na Silver e de valores, schemas, precisões e nulos na Gold.

| Verificação | Resultado homologado |
|---|---|
| Qualidade | Zero violações das regras DQ01–DQ05, respeitadas as exceções de negócio |
| Replay histórico | Zero arquivos novos na Bronze e zero inserções, atualizações ou exclusões na Silver |
| Revisões | Uma revisão controlada atualizou uma chave. Um replay antigo preservou a versão vigente |
| Recuperação | Quatro arquivos relidos com checkpoint alternativo, sem duplicação |
| Extração incremental real | 32 registros do Brasil em 2024–2025, equivalentes à referência histórica |

**FinOps** — para os quatro países, a janela de 2024–2025 cobre 132 dos 1.716 registros históricos.
Isso representa **92,31% de redução potencial no volume extraído**. A economia financeira não foi medida.

O diretório `pipeline/` reúne notebooks, módulos e testes. O Job fica em `resources/` e o Bundle na raiz.
Em `dashboard/` ficam a aplicação e o snapshot. A documentação atual e as evidências anteriores ficam em `docs/` e `docs/historico/`, respectivamente.

## Execução local

Com Git, uv e Python 3.12, execute a partir da raiz do projeto após a clonagem.

```bash
git clone https://github.com/alexscosta90/mercosul-energy.git
cd mercosul-energy
uv sync --project dashboard --locked --python 3.12
uv run --project dashboard --locked streamlit run dashboard/app.py
```

O dashboard usa o snapshot Gold `v1.0.0` incluído no repositório. Dispensa credenciais, Databricks e chamadas à API Ember.

<details>
<summary>Reproduzir a engenharia de dados no Databricks</summary>

Use a CLI do Databricks em um workspace com Unity Catalog e serverless. Configure o perfil local e valide o Bundle.

```bash
databricks auth login --host https://SEU-WORKSPACE --profile mercosul-energy
databricks bundle validate -t homolog --profile mercosul-energy --strict
```

Para novas capturas, acesse a [API da Ember](https://ember-energy.org/data/api/), escolha **Signup → API Signup** e confirme o e-mail.
Crie o scope apenas se ainda não existir e informe a chave no prompt da CLI.

```bash
databricks secrets create-scope mercosul-energy-homolog --profile mercosul-energy
databricks secrets put-secret mercosul-energy-homolog ember-api-key --profile mercosul-energy
```

Use `inicial` para a primeira carga, `incremental` para a rotina com sobreposição de dois anos e `reprocessamento` para recaptura ou replay.
O [replay de capturas existentes](docs/landing.md) dispensa a chave. Confira o [isolamento dos ambientes](docs/arquitetura.md) antes da execução.

</details>

## Documentação

- [Dashboard, testes e publicação no Streamlit](dashboard/README.md)
- [Arquitetura, contratos e testes do pipeline](docs/arquitetura.md) · [Ingestão e recuperação](docs/landing.md)
- [Homologação e métricas FinOps](docs/homologacao.md) · [Evidências da versão anterior](docs/historico/resultados.md)
- [Dados da Ember adaptados sob CC BY 4.0](dashboard/data/v1.0.0/ATTRIBUTION.md)

## Autor

**Alex Santos da Costa** | [@alexscosta90](https://github.com/alexscosta90)

**Engenharia de Dados | Databricks | Python | SQL | Apache Spark | Delta Lake | Engenheiro Eletricista**

Profissional com experiência no setor elétrico, conectando conhecimentos de Engenharia Elétrica e Engenharia de Dados para desenvolver pipelines, automações e soluções analíticas orientadas a problemas reais.
