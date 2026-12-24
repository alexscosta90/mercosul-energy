# Mercosul Energy Analytics

Como comparar a expansão das renováveis em mercados de tamanhos tão diferentes?
O projeto analisa a geração elétrica anual de Brasil, Argentina, Paraguai e Uruguai
entre 2000 e 2025. Combina geração em TWh, participação na matriz e crescimento
relativo à base de 2020. O recorte cobre quatro países e mede energia gerada.

**Homologação no Databricks serverless** — a carga histórica e o replay passaram
nas oito tarefas, incluindo a auditoria. A extração incremental real foi validada para o Brasil.

## Resultados de referência

O replay dos quatro JSONs históricos reproduziu os hashes da Silver e as 1.300
linhas das cinco tabelas Gold, inclusive schemas, precisões decimais e nulos.

| Indicador | Resultado histórico |
|---|---:|
| Chaves únicas na Silver | 1.716 |
| Combinações de país e ano | 104 |
| Geração renovável acumulada | 14.219,35 TWh |
| Geração solar acumulada | 305,18 TWh |
| Geração eólica acumulada | 910,14 TWh |

Entre 2020 e 2025, a geração solar brasileira passou de 10,75 para 88,02 TWh
(+718,79%). A geração eólica argentina cresceu 97,98%. No Uruguai, a eólica
representou 40,56% da matriz em 2025, mesmo com queda de geração desde 2020.

Veja [resultados, gráficos e evidências da versão anterior](docs/resultados.md).

## Regressão e incrementalidade

- No segundo replay, o Auto Loader ingeriu zero arquivos novos e o MERGE da Silver
  registrou zero inserções, atualizações e exclusões. A Gold regravou as mesmas linhas.
- Em ensaio isolado, uma revisão atualizou uma chave. O replay antigo preservou
  a versão vigente e um checkpoint vazio permitiu reler quatro arquivos sem duplicação.
- Com a mesma cobertura, dois anos em vez de 26 reduzem o volume potencial de
  1.716 para 132 registros (92,31%). A economia financeira não foi medida.

Uma consulta à Ember trouxe 32 registros de BRA em 2024–2025, todos iguais ao backup.
Veja [execuções, métricas e validação da Ember](docs/homologacao.md).
O futuro dashboard deve consumir exclusivamente as cinco tabelas Gold homologadas.

## Arquitetura

Databricks Asset Bundles e Jobs orquestram oito tarefas. Unity Catalog governa
os volumes e as tabelas Delta. O processamento usa PySpark, Spark SQL e Auto Loader.

```mermaid
flowchart LR
    E[Ember anual] --> L[Landing imutável]
    L --> V[Capturas validadas]
    V --> A[Auto Loader · AvailableNow]
    C[Checkpoints por país] --> A
    A --> B[Bronze · histórico]
    B --> S[Silver · versões e qualidade]
    S --> G[Gold · cinco tabelas]
    L -.-> Q[Auditoria]
    B -.-> Q
    S -.-> Q
    G --> Q
```

A Bronze preserva capturas. A Silver consolida uma versão por país, ano e série.
A Gold lê exclusivamente a Silver. A auditoria confronta o lote da execução
com o Landing e compara a Silver com as versões vigentes do histórico.

[Contratos, regras de qualidade e DAG](docs/arquitetura.md) · [Ingestão e recuperação](docs/landing.md)

## Reprodução

Use Python 3.12, Databricks CLI, Unity Catalog e serverless. Confira permissões
de catálogo, volumes e Jobs. Apenas novas capturas exigem acesso à Ember.

```bash
git clone https://github.com/alexscosta90/mercosul-energy.git
cd mercosul-energy
```

### 1. Autenticar e validar

Substitua `SEU-WORKSPACE` pelo endereço do workspace. A CLI guarda a configuração
no perfil local. O repositório não precisa da URL nem de tokens.

```bash
databricks auth login --host https://SEU-WORKSPACE --profile mercosul-energy
databricks bundle validate -t homolog --profile mercosul-energy --strict
```

| Target | Catálogo padrão | Secret scope |
|---|---|---|
| dev | `mercosul_energy_dev` | `mercosul-energy` |
| homolog | `mercosul_energy_homolog` | `mercosul-energy-homolog` |

Cada destino tem Job, diretório do Bundle, tabelas, volume e checkpoints próprios.
O código rejeita o catálogo original. Consulte [isolamento e variáveis](docs/arquitetura.md).

### 2. Obter e configurar a chave Ember

1. Acesse a [página da API Ember](https://ember-energy.org/data/api/).
2. Em **Signup**, selecione **API Signup** e cadastre seu e-mail.
3. Confirme o endereço e obtenha a chave enviada pela Ember.
4. Crie o scope se ainda não existir. Use o comando de inclusão apenas para
   cadastrar ou substituir a chave. Digite o valor no prompt da CLI.

```bash
databricks secrets create-scope mercosul-energy-homolog --profile mercosul-energy
databricks secrets put-secret mercosul-energy-homolog ember-api-key --profile mercosul-energy
```

Nunca grave a chave no Git, no YAML ou em argumentos do shell.
A [documentação da Ember](https://api.ember-energy.org/v1/docs) descreve a fonte anual.
O replay de uma captura existente dispensa a chave.

### 3. Publicar e executar após autorização operacional

Os comandos a seguir criam recursos e processam dados no destino selecionado.
Para uma reprodução da captura histórica sem acesso à API, siga antes o
[procedimento de migração](docs/landing.md).

```bash
databricks bundle deploy -t homolog --profile mercosul-energy
databricks bundle run -t homolog --profile mercosul-energy --params modo_carga=inicial mercosul_energy_job
```

| Modo | Uso |
|---|---|
| `inicial` | Primeira carga do histórico de 2000 a 2025 |
| `incremental` | Rotina padrão após a inicialização, com dois anos de sobreposição |
| `reprocessamento` | `acao=recaptura` consulta o período indicado. `acao=replay` reutiliza `captura_origem` |

```bash
databricks bundle run -t homolog --profile mercosul-energy mercosul_energy_job
databricks bundle run -t homolog --profile mercosul-energy --params modo_carga=reprocessamento,acao=recaptura,ano_inicio=2018,ano_fim=2019 mercosul_energy_job
```

Acompanhe as oito tarefas em **Jobs & Pipelines** e confira a auditoria final.
A janela incremental busca publicações até o ano corrente. Para publicar anos
posteriores a 2025, ajuste também `dq_ano_fim` após aprovar a ampliação do recorte.

## Testes locais

```bash
python -m pip install -r requirements-test.txt
python -B -m unittest discover -s tests -v
```

Para a regressão completa, defina `MERCOSUL_BACKUP` com o diretório do snapshot
da Etapa 0. Sem ele, os testes dependentes desse conjunto são ignorados.
Os testes locais simulam Spark e streaming. A validação da CLI não executa o Job.

## Autor

[Alex Santos da Costa](https://github.com/alexscosta90) · Engenharia de Dados e Engenharia Elétrica

Projeto desenvolvido no programa EmpregaDados.
