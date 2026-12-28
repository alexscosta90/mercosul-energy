# Landing da Ember e recuperação

O caminho raiz é `/Volumes/<catalogo>/bronze/landing/`. Use o catálogo
resolvido pelo [target do Bundle](arquitetura.md). Os caminhos abaixo são
relativos a esse volume, inclusive os checkpoints.

O Job opera em `incremental` por padrão. As quatro tarefas usam o mesmo
`run-{{job.run_id}}`. A identidade completa é o par país e ID da captura.
Uma nova execução produz outro ID. Numa tentativa da mesma execução o ID
permanece estável. No uso manual, informe um `captura_id` distinto para cada
nova captura e repita o mesmo ID para retomar. Em branco, cada execução manual
gera um UUID.

| Objetivo | modo_carga | acao | Parâmetros |
|---|---|---|---|
| Histórico | inicial | recaptura | ano_inicio=2000 e ano_fim=2025 por padrão |
| Revisões recentes e novos anos | incremental | recaptura | janela_anos=2 por padrão |
| Nova consulta histórica | reprocessamento | recaptura | ano_inicio e ano_fim explícitos |
| Reutilizar sem HTTP | reprocessamento | replay | captura_origem pelo ID original |

O incremental usa o maior ano observado na Bronze ou nos manifestos de
cargas iniciais e incrementais do próprio país. Uma recaptura histórica avulsa
não move esse limite. Sem histórico válido, execute primeiro a carga inicial.
A janela cobre os últimos anos conhecidos e avança até o ano UTC corrente,
sem usar `ano_fim` como teto. Com último ano 2025 e ano corrente 2026, consulta
2024–2026. Aceita 2024–2025 se 2026 ainda não tiver sido publicado.
Rejeita lacunas internas e a ausência do último ano já conhecido.
`ano_inicio` limita o recuo da janela.

Em ambiente vazio, escolha explicitamente a carga inicial ou a migração. O
incremental sem base confirmada na Bronze falha antes da chamada HTTP. No replay
por ID, o manifesto determina o período por país. Um replay do legado utiliza
2000–2025 e só é aceito com os checksums da Etapa 0.

Os parâmetros `dq_ano_inicio` e `dq_ano_fim` delimitam a Silver, independentemente
da janela consultada. Os padrões são 2000 e 2025. Um ano novo pode entrar na
Bronze e bloquear a publicação da Silver pela DQ05. Após aprovar a extensão,
amplie o limite e reexecute com replay. Nenhuma versão é descartada por um
filtro temporal silencioso.

## Organização do Volume

- `capturas/pais=BRA/run-123.json` guarda os bytes retornados por
  `response.content` sem serializar novamente o JSON.
- `metadados/pais=BRA/run-123.json` guarda o pedido, o caminho de origem,
  o timestamp da Ember, o intervalo consultado, o último ano recebido,
  a contagem e o SHA-256. O manifesto marca a conclusão da captura.
- `pais=BRA/generation_2000_2025.json` permanece no local legado. Use
  `captura_origem=legado` para replay ou `run-123` para uma captura nova.

Arquivos são abertos com criação exclusiva. Se faltar o manifesto após uma
falha, uma nova tentativa com o mesmo pedido revalida o JSON existente.
Se o conteúdo estiver incompleto ou divergir do manifesto, preserve o
arquivo para análise e faça uma recaptura com novo ID.

## Auto Loader e recuperação

- `prontos/BRA/*.ember.json` recebe o envelope com dados e metadados da captura
  validada. Somente essa pasta do país é lida pelo fluxo. O arquivo original
  permanece independente e seu SHA-256 fica na Bronze.
- `confirmadas/BRA/` guarda recibos do envelope gravado e relido. Antes do
  AvailableNow, o notebook confere presença e tamanho. Sem checkpoint, também
  confere os hashes dos envelopes. Um arquivo incompleto bloqueia a partida.
- `checkpoints/BRA/` pertence a um único fluxo. Cada país segue o mesmo padrão.
  Com checkpoint perdido e tabela íntegra, a redescoberta dos arquivos usa o
  mesmo MERGE somente de inserção por captura, país, ano e série. Um ID com
  outro checksum interrompe o lote. Checkpoint sem tabela bloqueia a execução.
  Não reutilize checkpoints entre destinos, ambientes ou países.

Aguarde o término de cada fluxo antes da Silver. Para o volume atual, a Silver
revalida o histórico inteiro das quatro tabelas, inclusive revisões antigas e
capturas sem mudança de conteúdo. A DQ02 vale dentro de cada captura. Conflitos
entre hashes no mesmo instante exigem investigação antes de retomar. Uma
recaptura posterior não apaga o conflito. Não há exclusão automática de séries.

## Migração por replay

Em homologação, a [carga inicial e a repetição](homologacao.md) usaram os quatro
JSONs legados, com a Silver inicialmente vazia. O roteiro abaixo permite repetir
o procedimento em um destino isolado.

1. Usar o target `homolog`. Após autorização operacional, implantar o Bundle
   nesse destino e executar somente o setup se o volume ainda não existir.
   A ingestão rejeita o schema legado de nove colunas. O catálogo original
   não é um destino válido.
2. Conferir `SHA256SUMS` do backup. Disponibilizar cópias dos quatro JSONs em
   `pais=<ISO>/generation_2000_2025.json`. Se já existirem, conferir
   os checksums antes de reutilizá-los. Nunca substituir o backup nem colocar
   os JSONs originais em `prontos/`.
3. Para conservar os timestamps da Silver histórica, preparar a Silver isolada
   com o schema original e as linhas de `silver/generation.parquet`. Uma
   reconstrução vazia terá o mesmo conteúdo de negócio, mas os timestamps do
   Landing. Os Parquet Bronze servem para conferência, sem segunda ingestão.
4. Usar `modo_carga=reprocessamento`, `acao=replay`, `captura_origem=legado`
   e intervalo 2000–2025. Cada tarefa confere o SHA-256 fixado na Etapa 0 e
   publica uma única captura de migração, sem HTTP. Esta operação só deve
   ocorrer depois da autorização para testes no ambiente isolado.
5. Conferir 416, 416, 442 e 442 linhas respectivamente em BRA, ARG, PRY e URY,
   1.716 chaves e hashes na Silver e 1.300 linhas na Gold. Repetir o replay
   sem novas inserções. Validar a recuperação em um destino descartável com
   checkpoint independente antes de ativar a rotina incremental.

Comandos para o ambiente isolado após autorização. Entre os dois comandos,
concluir a conferência e a cópia dos arquivos descritas acima.

```bash
databricks bundle run -t homolog --profile mercosul-energy --only setup mercosul_energy_job
databricks bundle run -t homolog --profile mercosul-energy --params modo_carga=reprocessamento,acao=replay,captura_origem=legado mercosul_energy_job
```

## Testes locais

Os testes usam DuckDB local para o SQL e simulam a interface do Spark.
Para incluir a regressão histórica, defina `MERCOSUL_BACKUP` com o caminho absoluto
do diretório que contém `landing/` antes de executar o uv. Veja os [pré-requisitos](arquitetura.md).
Execute da raiz do repositório:

```bash
uv run --no-project --directory pipeline --python 3.12 --with-requirements requirements-test.txt python -B -m unittest discover -s tests -v
```

O teste de referência lê os arquivos originais e escreve somente em pasta
temporária. Sem a variável, os testes com o snapshot são ignorados.
