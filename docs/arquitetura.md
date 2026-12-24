# Arquitetura e reprodução

## Orquestração

```mermaid
flowchart LR
    S[setup] --> B[bronze_bra]
    S --> A[bronze_arg]
    S --> P[bronze_pry]
    S --> U[bronze_ury]
    B --> V[silver]
    A --> V
    P --> V
    U --> V
    V --> G[gold]
    G --> Q[auditoria]
```

O [Job](../resources/mercosul_job.yml) permite uma execução simultânea por
destino. Cada Bronze usa o ID da execução e lê apenas os arquivos do seu país.
A Silver espera o sucesso das quatro tarefas. A [auditoria](../05_auditoria.ipynb)
usa o mesmo ID ou a captura de origem em um replay. Consulte também as
[conferências preservadas](validacoes_bronze.md).

## Isolamento do Bundle

O [Bundle](../databricks.yml) usa o perfil passado por `--profile`. O target padrão
é `dev`. Sempre informe `-t homolog` para testar a homologação. Ambos estão no
modo de desenvolvimento. A identidade do usuário, a pasta `incremental` e o
target separam o estado do Bundle da implantação original.

| Recurso | dev | homolog |
|---|---|---|
| Job antes do prefixo da CLI | mercosul-energy-pipeline-dev | mercosul-energy-pipeline-homolog |
| Catálogo | mercosul_energy_dev | mercosul_energy_homolog |
| Volume | mercosul_energy_dev.bronze.landing | mercosul_energy_homolog.bronze.landing |
| Secret scope | mercosul-energy | mercosul-energy-homolog |

As tarefas recebem `ambiente` do target e `catalogo` das variáveis do Bundle.
[mercosul_config.py](../mercosul_config.py) exige um nome iniciado por letra,
com letras minúsculas, dígitos ou sublinhados e o sufixo do ambiente. A ausência
dos parâmetros, o catálogo original `mercosul_energy` e o sufixo de outro ambiente
interrompem a tarefa antes do acesso a dados. Tabelas e caminhos usam o catálogo
validado, independentemente do catálogo padrão da sessão.

Os checkpoints ficam em `/Volumes/<catalogo>/bronze/landing/checkpoints/<pais>/`.
Os dados prontos ficam em `prontos/<pais>/` no mesmo volume. A homologação usa
o próprio volume gerenciado. Não reutilize locais externos do ambiente original.

A separação por nomes protege as operações deste código. Para restringir também
as permissões, use uma identidade de homologação sem escrita no catálogo original.
Conceda apenas os acessos necessários ao catálogo de teste e ao secret scope.
Se a identidade não puder criar catálogos, solicite o pré-provisionamento do
catálogo isolado e valide os privilégios do setup antes de executar o Job.

## Variáveis

- `catalogo` pode ser alterado por target com `--var="catalogo=energia_homolog"`.
  Preserve a mesma configuração nas validações e na implantação.
- `ano_inicio` e `ano_fim` definem os padrões históricos da extração e da DQ05.
  No Job, os parâmetros de extração e `dq_ano_inicio` / `dq_ano_fim` são independentes.
  Um reprocessamento parcial não restringe a validação do histórico.
- `janela_anos` define o número de anos conhecidos a reconsultar. O padrão é 2.
- `secret_scope` e `secret_key` são nomes. Somente a tarefa Bronze recupera a chave,
  quando uma nova requisição é necessária. O notebook 00 é um diagnóstico opcional,
  fora do Job e da sincronização.
- O ano-base de 2020 e a cobertura mínima da referência acadêmica de 2000 a 2025
  pertencem ao contrato analítico. Uma ampliação preserva essa base.

## Módulos e testes

Os notebooks e os seis módulos `mercosul_*.py` ficam na raiz. A regra
`sync.include` inclui esses arquivos na distribuição. A suíte local importa
os módulos em uma pasta temporária isolada e verifica as dependências do Job.
Os módulos foram importados no serverless nas duas [execuções completas em homologação](homologacao.md).

Em ambiente virtual, use [requirements-test.txt](../requirements-test.txt) e
execute `python -B -m unittest discover -s tests -v` na raiz. A variável opcional
`MERCOSUL_BACKUP` aceita caminho relativo ou absoluto. Exemplo no PowerShell:

```powershell
$env:MERCOSUL_BACKUP = "../dados/Etapa0"
python -B -m unittest discover -s tests -v
```

A pasta deve conter `landing/`, `bronze/`, `silver/`, `gold/` e `schemas/`.
Sem ela, os testes de regressão com a captura real são ignorados. O snapshot é
externo ao Git. Confira a [migração e recuperação](landing.md) antes de usá-lo.

## Contrato Silver

A chave de negócio é `entity_code + ano + series`.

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

O hash SHA-256 utiliza os oito primeiros campos na ordem declarada, após os
casts e a serialização do struct em JSON. O timestamp indica a observação da
resposta. A Ember pode revisar anos anteriores sem publicar uma versão por linha.

| Regra | Falha crítica |
|---|---|
| DQ01 | Nulo em campo obrigatório ou ID de captura |
| DQ02 | Mesma chave repetida dentro da captura |
| DQ03 | Energia negativa fora de `Net imports` |
| DQ04 | Participação acima de 100% fora de `Demand` |
| DQ05 | País ou ano fora do escopo ou entidade agregada |

Hashes diferentes para a mesma chave e timestamp interrompem a Silver.
O MERGE insere chaves novas e atualiza apenas com timestamp posterior e hash
diferente. Não há exclusão automática. A auditoria considera as versões
vigentes e preserva a diferença de timestamp quando o conteúdo não mudou.

## Contrato Gold

A matriz tem grão país, ano e fonte. As demais tabelas têm grão país e ano.
A evolução solar e a eólica usam a observação anterior disponível para a variação
anual. O índice base 100 divide a geração atual pela de 2020 e multiplica por 100.
O crescimento acumulado subtrai 1 da razão antes da multiplicação. A evolução
em pontos percentuais subtrai a participação de 2020. Denominadores zero
produzem valores nulos. Os indicadores normalizados começam em 2020.

Os resultados [históricos](resultados.md) documentam a referência de regressão.
A comparação entre as fontes individuais e a geração total alerta sobre desvios
acima de 0,02 TWh. A igualdade com o mesmo recorte da Silver é obrigatória.
