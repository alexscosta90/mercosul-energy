# Mercosul Energy Analytics

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white) ![Databricks](https://img.shields.io/badge/Databricks-FF3621?logo=databricks&logoColor=white) ![Spark](https://img.shields.io/badge/Apache%20Spark-E25A1C?logo=apachespark&logoColor=white) ![Delta Lake](https://img.shields.io/badge/Delta%20Lake-0088CC) ![SQL](https://img.shields.io/badge/SQL-336791) ![GitHub](https://img.shields.io/badge/GitHub-181717?logo=github)

Projeto de Engenharia de Dados desenvolvido em Databricks para ingestão, tratamento e análise da evolução da matriz elétrica de Brasil, Argentina, Paraguai e Uruguai entre 2000 e 2025.

O projeto demonstra a construção de um **pipeline Lakehouse ponta a ponta**, desde a ingestão de dados externos via API até a disponibilização de tabelas analíticas confiáveis para apoiar a tomada de decisão no setor energético.

A solução implementa arquitetura Medalhão (Bronze, Silver e Gold), ingestão parametrizada, Delta MERGE idempotente, Data Quality, Unity Catalog e orquestração automatizada com Databricks Asset Bundles.

## Destaques técnicos

- Ingestão parametrizada de API REST em formato JSON.
- Processamento distribuído com PySpark e Spark SQL.
- Delta MERGE com controle de versão e idempotência comprovada.
- Cinco regras de Data Quality orientadas ao contexto de negócio.
- Governança e organização de dados com Unity Catalog.
- Orquestração com Databricks Asset Bundles e ingestões em paralelo.
- Gerenciamento de credenciais com Databricks Secrets.
- Versionamento incremental com Git, branches e Pull Request.

## 1. Pergunta de negócio

Quais dos países analisados lideraram a expansão da geração renovável entre 2000 e 2025 e como comparar esse crescimento entre mercados com matrizes elétricas de diferentes dimensões?

A análise busca compreender a evolução da composição energética, identificar tendências de expansão das fontes solar e eólica e avaliar a participação das energias renováveis na geração elétrica de cada país.

## 2. Resultados do projeto

O pipeline processou **1.716 registros históricos**, consolidando 26 anos de informações de quatro países em cinco tabelas analíticas voltadas ao acompanhamento da transição energética na região.

| Indicador | Resultado |
|---|---:|
| Países analisados | 4 |
| Período | 2000–2025 |
| Anos de dados históricos | 26 |
| Registros Bronze | 1.716 |
| Registros Silver | 1.716 |
| Chaves duplicadas na Silver | 0 |
| Tabelas Gold | 5 |
| Linhas analíticas na Gold | 1.300 |
| Registros alterados no segundo MERGE | 0 |
| Tarefas concluídas no Job | 7/7 |
| Duração da execução de referência | 3 min 37 s |

### Principais insights de negócio

- **Brasil:** crescimento de 718,79% na geração solar entre 2020 e 2025.
- **Argentina:** crescimento de 97,98% na geração eólica no mesmo período.
- **Uruguai:** energia eólica representando 40,56% da geração elétrica em 2025.
- **Paraguai:** predominância hidrelétrica e presença de exportações líquidas de energia.

## 3. Fonte de dados

- **API:** [Ember Electricity Data API](https://ember-energy.org/data/api/).
- **Documentação:** [API Docs](https://api.ember-energy.org/v1/docs).
- **Endpoint:** `https://api.ember-energy.org/v1/electricity-generation/yearly`.
- **Formato:** JSON.
- **Recorte:** BRA, ARG, PRY e URY; frequência anual; 2000–2025.
- **Autenticação:** chave de API armazenada em Databricks Secrets.

Os dados representam geração elétrica em TWh e participação percentual na geração. Não representam capacidade instalada em MW nem exclusivamente geração distribuída. O recorte geográfico não pretende abranger todos os membros do Mercosul.

## 4. Arquitetura

Arquitetura Medalhão com armazenamento Delta Lake, processamento Spark, governança via Unity Catalog e orquestração com Databricks Asset Bundles.

```mermaid
flowchart TD
    A[Ember API - JSON] --> L[Landing Volume - por país]
    L --> B[Bronze - quatro tabelas]
    B --> S[Silver - tipagem, qualidade e MERGE]
    S --> G1[Matriz elétrica]
    S --> G2[Renováveis]
    S --> G3[Balanço elétrico]
    S --> G4[Evolução solar]
    S --> G5[Evolução eólica]
```

### Unity Catalog

```text
mercosul_energy
├── bronze
│   ├── landing (Volume)
│   ├── generation_arg_raw
│   ├── generation_bra_raw
│   ├── generation_pry_raw
│   └── generation_ury_raw
├── silver
│   └── generation
└── gold
    ├── matriz_eletrica
    ├── evolucao_renovaveis
    ├── balanco_eletrico
    ├── evolucao_solar
    └── evolucao_eolica
```

![Estrutura do Unity Catalog](docs/images/unity_catalog.png)

## 5. Camada Bronze

Um único notebook parametrizado realiza a ingestão dos quatro países. Os widgets `pais`, `ano_inicio` e `ano_fim` definem o recorte da consulta. O país determina a pasta de destino no Landing e a tabela Bronze correspondente.

O JSON é armazenado no Volume antes da transformação em registros tabulares. O timestamp da resposta é preservado como `extraido_em`.

| País | Registros Bronze |
|---|---:|
| Argentina | 416 |
| Brasil | 416 |
| Paraguai | 442 |
| Uruguai | 442 |
| **Total** | **1.716** |

O contrato da API inclui entidade, código da entidade, data, série energética, indicadores de agregação, geração em TWh e participação percentual. O notebook compara a quantidade informada pela API com os registros recebidos, relê o JSON salvo no Landing e confere a contagem da tabela Bronze. As verificações individuais interrompem a execução em caso de divergência. O período de referência do pipeline é fixado em 2000–2025.

## 6. Camada Silver

Tabela consolidada: `mercosul_energy.silver.generation`.

**Grão:** um registro por país, ano e série energética.

**Chave composta:** `entity_code + ano + series`.

| Coluna | Tipo | Finalidade |
|---|---|---|
| entity_code | STRING | Código do país |
| entity | STRING | Nome do país |
| ano | INT | Ano de referência |
| series | STRING | Série energética |
| generation_twh | DECIMAL(18,4) | Geração em TWh |
| share_of_generation_pct | DECIMAL(10,4) | Participação percentual |
| is_aggregate_entity | BOOLEAN | Indicador de entidade agregada |
| is_aggregate_series | BOOLEAN | Indicador de série agregada |
| extraido_em | TIMESTAMP | Timestamp da extração |
| hash_registro | STRING | Identificação de alterações no conteúdo |

O schema é definido explicitamente, com comentários nas colunas. A Silver mantém séries individuais, agregadas e intercâmbios líquidos para permitir diferentes análises na Gold. Nenhum dos 1.716 registros Bronze foi descartado na consolidação observada.

### Estratégia de atualização e idempotência

A API não disponibiliza um campo de versão por registro. A estratégia adotada combina a chave de negócio, o hash do conteúdo e o timestamp da captura para identificar mudanças em snapshots mais recentes. O timestamp da resposta não deve ser interpretado como data de atualização individual na origem.

O Delta MERGE insere novas chaves e permite atualizar registros cujo conteúdo mudou em uma captura mais recente. Reprocessamentos com conteúdo inalterado não devem gerar novas linhas ou atualizações.

| Versão Delta | Recebidos | Inseridos | Atualizados | Excluídos |
|---|---:|---:|---:|---:|
| 1 | 1.716 | 1.716 | 0 | 0 |
| 2 a 5 (cada execução) | 1.716 | 0 | 0 | 0 |

![Histórico das operações MERGE](docs/images/silver_idempotencia.png)

### Qualidade dos dados

As regras foram orientadas pelo comportamento observado na base, evitando descartar valores válidos apenas por parecerem anômalos.

| Regra | Violações observadas | Tratamento em caso de violação |
|---|---:|---|
| DQ01 — Valores nulos | 0 | Interromper o Job |
| DQ02 — Chaves duplicadas | 0 | Interromper o Job |
| DQ03 — Valor energético negativo fora de `Net imports` | 0 | Interromper o Job |
| DQ04 — Percentual superior a 100% fora de `Demand` | 0 | Interromper o Job |
| DQ05 — Registros fora do escopo | 0 | Interromper o Job |

Os valores negativos de `Net imports` e os percentuais superiores a 100% de `Demand` são exceções válidas, preservadas na Silver. Não constituem violações das regras DQ03 e DQ04.

As 41 ocorrências negativas distribuem-se entre Paraguai (26) e Uruguai (15). As 63 participações acima de 100% distribuem-se entre Argentina (26), Brasil (26) e Uruguai (11).

![Validação de unicidade da Silver](docs/images/silver_unicidade.png)

## 7. Camada Gold

As tabelas analíticas são construídas em SQL com `CREATE OR REPLACE`, permitindo sua reconstrução a partir da Silver.

| Tabela | Registros | Objetivo |
|---|---:|---|
| matriz_eletrica | 884 | Composição da geração por fonte individual |
| evolucao_renovaveis | 104 | Evolução da geração renovável e participação |
| balanco_eletrico | 104 | Geração, demanda e intercâmbio líquido |
| evolucao_solar | 104 | Crescimento e participação da energia solar |
| evolucao_eolica | 104 | Crescimento e participação da energia eólica |

A matriz elétrica exclui séries agregadas e `Net imports` para evitar dupla contagem e separar geração de intercâmbio. As cinco tabelas somam 1.300 linhas analíticas, não 1.300 eventos independentes.

### Conciliação Silver × Gold

| Recorte equivalente | Silver (TWh) | Gold (TWh) |
|---|---:|---:|
| Matriz elétrica | 18.892,68 | 18.892,68 |
| Renováveis | 14.219,35 | 14.219,35 |
| Solar | 305,18 | 305,18 |

![Conciliação da geração renovável](docs/images/gold_validacao.png)

Uma auditoria adicional comparou a soma das fontes individuais com `Total generation` em 104 combinações de país e ano: 73 apresentaram igualdade exata e 31 apresentaram diferenças, com desvio absoluto máximo de 0,02 TWh e médio de aproximadamente 0,0033 TWh. Os desvios são compatíveis com arredondamento, mas sua causa não foi comprovada.

## 8. Análise dos resultados

Para comparar mercados de diferentes tamanhos, foi adotado o índice de base 100 em 2020:

`Índice = (geração no ano / geração em 2020) × 100`

As métricas de crescimento utilizam `LAG`, funções de janela e divisão segura. Quando a base é zero, o índice permanece nulo. Os indicadores normalizados são apresentados a partir de 2020, embora as tabelas preservem o histórico desde 2000.

### Energia solar

| País | 2020 (TWh) | 2025 (TWh) | Crescimento | Participação em 2025 |
|---|---:|---:|---:|---:|
| Brasil | 10,75 | 88,02 | +718,79% | 11,52% |
| Argentina | 1,77 | 5,53 | +212,43% | 3,60% |
| Paraguai | 0,01 | 0,05 | +400,00% | 0,11% |
| Uruguai | 0,46 | 0,62 | +34,78% | 5,20% |

![Evolução da geração solar](docs/images/solar_evolucao.png)

O Brasil apresentou o maior crescimento proporcional e absoluto no recorte. O Paraguai teve crescimento percentual expressivo, mas partiu de uma base muito pequena, sensível ao arredondamento dos dados.

### Energia eólica

| País | 2020 (TWh) | 2025 (TWh) | Crescimento | Participação em 2025 |
|---|---:|---:|---:|---:|
| Brasil | 57,05 | 115,84 | +103,05% | 15,17% |
| Argentina | 9,41 | 18,63 | +97,98% | 12,12% |
| Uruguai | 5,48 | 4,87 | −11,13% | 40,56% |
| Paraguai | 0,00 | 0,00 | Não aplicável | 0,00% |

![Evolução da geração eólica](docs/images/eolica_evolucao.png)

Brasil e Argentina aproximadamente duplicaram a geração eólica. O Uruguai manteve elevada participação da fonte mesmo com redução da geração absoluta. O Paraguai não aparece no gráfico normalizado porque a geração no ano-base é zero.

A predominância hidrelétrica e as exportações líquidas do Paraguai levantam uma hipótese de menor necessidade histórica de diversificação eólica, mas a base analisada não permite demonstrar causalidade.

## 9. Orquestração e automação

O pipeline utiliza Databricks Asset Bundles, com configuração em `databricks.yml` e [`resources/mercosul_job.yml`](resources/mercosul_job.yml). As tarefas Bronze recebem parâmetros por país e executam em paralelo. Silver depende das quatro ingestões e Gold depende da Silver.

```mermaid
flowchart TD
    setup --> bronze_arg
    setup --> bronze_bra
    setup --> bronze_pry
    setup --> bronze_ury
    bronze_arg --> silver
    bronze_bra --> silver
    bronze_pry --> silver
    bronze_ury --> silver
    silver --> gold
```

Execução de referência em 05/12/2026: sete tarefas concluídas com sucesso em 3 min 37 s, utilizando compute serverless.

![Execução bem-sucedida do Job](docs/images/pipeline_success.png)

![Timeline e paralelismo das ingestões](docs/images/pipeline_timeline.png)

## 10. Estrutura do repositório

```text
mercosul-energy/
├── 00_teste_conectividade.ipynb
├── 01_setup.ipynb
├── 02_bronze.ipynb
├── 03_silver.ipynb
├── 04_gold.ipynb
├── databricks.yml
├── resources/
│   └── mercosul_job.yml
├── docs/
│   └── images/
├── .gitignore
└── README.md
```

## 11. Como reproduzir

Pré-requisitos: workspace Databricks com Unity Catalog e compute serverless, Databricks CLI, Git, acesso à API Ember e permissões para criação dos recursos.

### 1. Obter a chave da API Ember

1. Acesse a [página da API Ember](https://ember-energy.org/data/api/).
2. Na seção **Signup**, clique em **API Signup** e cadastre seu e-mail.
3. Confirme seu endereço de e-mail e obtenha a chave (API Key) enviada pela Ember.

Para consultar os endpoints disponíveis, acesse a [documentação da API Ember](https://api.ember-energy.org/v1/docs).

### 2. Clonar o repositório

```bash
git clone https://github.com/alexscosta90/mercosul-energy.git
cd mercosul-energy
```

### 3. Configurar o Databricks

Substitua `https://SEU-WORKSPACE` pela URL do seu workspace Databricks e autentique-se com o perfil `mercosul-energy`.

```bash
databricks auth login --host https://SEU-WORKSPACE --profile mercosul-energy
```

No arquivo `databricks.yml`, atualize o campo `workspace.host` do target `dev` com a mesma URL.

### 4. Configurar a chave da API

Crie o secret scope `mercosul-energy`. Se ele já existir no seu workspace, pule este comando.

```bash
databricks secrets create-scope mercosul-energy --profile mercosul-energy
```

Execute o comando abaixo e insira a chave obtida na Ember quando o terminal solicitar.

```bash
databricks secrets put-secret mercosul-energy ember-api-key --profile mercosul-energy
```

O notebook Bronze recupera automaticamente a credencial armazenada no Databricks Secrets durante a execução.

```python
api_key = dbutils.secrets.get(scope="mercosul-energy", key="ember-api-key")
```

Nunca armazene credenciais diretamente no código ou no GitHub.

### 5. Validar, implantar e executar o pipeline

Na raiz do repositório, valide a configuração do Bundle, implante os recursos e execute o job.

```bash
databricks bundle validate --profile mercosul-energy
databricks bundle deploy --profile mercosul-energy
databricks bundle run mercosul_energy_job --profile mercosul-energy
```

No workspace Databricks, abra **Jobs & Pipelines** e acompanhe a execução das sete tarefas do job. Após a conclusão, abra **Catalog** e consulte as tabelas no catálogo `mercosul_energy`.

O target `dev` do Bundle define o ambiente de implantação. No Git, a branch `develop` é usada para a evolução do projeto e a branch `main` mantém a versão estável.

## 12. Limitações e próximos passos

- A análise utiliza dados anuais e quatro países selecionados, sem cobertura mensal ou de todos os membros do Mercosul.
- O timestamp da captura não é uma versão individual fornecida pela origem.
- Índices com denominadores pequenos podem apresentar crescimento percentual elevado; bases iguais a zero não permitem calcular crescimento relativo.
- A base não diferencia necessariamente geração distribuída de geração centralizada.
- Evoluções futuras: dashboard interativo, monitoramento de qualidade e ampliação da cobertura geográfica.

## Autor

**Alex Santos da Costa**

**Engenharia de Dados | Databricks | Python | SQL | Apache Spark | Delta Lake | Engenheiro Eletricista**

Profissional com experiência no setor elétrico, conectando conhecimentos de Engenharia Elétrica e Engenharia de Dados para desenvolver pipelines, automações e soluções analíticas orientadas a problemas reais de negócio.

[GitHub](https://github.com/alexscosta90)

---

Projeto desenvolvido no programa EmpregaDados, aplicando os conceitos de arquitetura Lakehouse, qualidade de dados, idempotência e orquestração de pipelines.
