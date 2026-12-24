# Homologação no Databricks serverless

Em 23 e 24 de dezembro de 2026, os testes usaram o catálogo
`mercosul_energy_homolog`. As duas execuções completas usaram os quatro JSONs
da Etapa 0 com `modo_carga=reprocessamento`, `acao=replay`, `captura_origem=legado`,
`ano_inicio=2000` e `ano_fim=2025`. Nenhuma execução consultou a Ember.

| Etapa | Duração | Resultado |
|---|---:|---|
| 6B · Carga em ambiente vazio | 151,902 s | 8/8 tarefas, auditoria aprovada |
| 6C · Repetição do replay | 131,123 s | 8/8 tarefas, auditoria aprovada |
| 6C · Ensaio sintético isolado | 145,141 s | Cenários de Bronze e Silver em notebook separado |

## 6B · Regressão física

- **Landing** — os quatro SHA-256 coincidiram com o backup (450.465 bytes).
- **Bronze** — o Auto Loader processou quatro envelopes (448.562 bytes) com
  `cloudFiles`, JSON multiline, schema explícito, AvailableNow e foreachBatch.
  Cada país criou seu checkpoint com offset e commit do primeiro lote.
  BRA e ARG tiveram 416 registros cada, PRY e URY, 442 cada. Os nove campos
  originais coincidiram com a referência, além dos nove campos de rastreabilidade adicionados.
- **Silver** — 1.716 chaves únicas, 1.716 hashes equivalentes e zero violações
  DQ01–DQ05. Foram preservados os 41 valores negativos em `Net imports` e as
  63 participações acima de 100% em `Demand`. Os 1.716 timestamps de extração
  refletiram os JSONs mais recentes. A Silver anterior conservava o timestamp
  da última mudança de conteúdo, por isso a comparação separou esse campo do hash.
- **Gold** — as 1.300 linhas coincidiram com o backup em chaves, valores,
  schemas, precisão decimal e posições dos nulos. A matriz elétrica teve 884
  linhas. Balanço elétrico, renováveis, solar e eólica tiveram 104 cada.

## 6C · Idempotência e recuperação

No replay completo, nenhum novo arquivo entrou na Bronze. As quatro tabelas
permaneceram na versão Delta 1. A Silver passou de v1 para v2 com 1.716 linhas
de origem no MERGE (6.496 ms), zero inserções, zero atualizações e zero exclusões.
As cinco tabelas Gold passaram de v0 para v1 com a regravação de 1.300 linhas.
O `EXCEPT ALL` nos dois sentidos entre as versões da Silver e de cada Gold
retornou zero diferenças.

O ensaio separado usou capturas sintéticas derivadas do backup de BRA.
Cada nova captura parcial trouxe 32 observações de 2024–2025. A ordem de
chegada foi T1, T3, T2 e T4, com T2 anterior a T3 em tempo de observação.

| Cenário | Resultado observado |
|---|---|
| T1 · Histórico | 416 inserções em cada camada |
| T3 · Parcial idêntica | 32 novas linhas Bronze e nenhuma alteração Silver |
| T2 · Revisão atrasada | T1=A, T3=A e T2=B mantiveram A na Silver |
| T4 · Revisão mais recente | Uma única chave atualizada na Silver |
| Replay de T1 | Zero arquivos novos e nenhuma regressão |
| Checkpoint alternativo vazio | Quatro arquivos, 134.627 bytes e 512 linhas relidas, sem duplicação ou alteração da Silver |
| Hash divergente no instante T4 | Conflito detectado antes do MERGE, Silver preservada em v6 |

Os checkpoints homologados foram preservados. O conflito ficou na Bronze de
teste. O schema `sintetico_6c` contém os artefatos do ensaio, fora da cadeia
analítica. A Bronze regular continha apenas a captura `legado`. O futuro
dashboard deve ler exclusivamente `gold.matriz_eletrica`, `gold.balanco_eletrico`,
`gold.evolucao_renovaveis`, `gold.evolucao_solar` e `gold.evolucao_eolica`
do catálogo aprovado. O Git inclui apenas a descrição do ensaio e testes locais,
sem exportações das capturas ou tabelas.

## FinOps

Consulta de 24/12/2026 a `system.query.history` e `system.billing.usage`,
filtrada por workspace e ID de execução. Os totais somam as instruções
atribuídas a cada execução. Leituras podem contar a mesma linha várias vezes.
O tempo somado de tarefas de consulta difere da duração do Job.

| Execução | Consultas | Tarefas (ms) | Bytes lidos | Bytes escritos | Linhas lidas | Linhas escritas | DBU |
|---|---:|---:|---:|---:|---:|---:|---:|
| Carga inicial | 46 | 17.322 | 1.772.367 | 134.098 | 20.392 | 4.732 | 0,275371325 |
| Replay | 50 | 8.770 | 1.122.336 | 28.225 | 27.248 | 1.300 | Pendente |
| Ensaio isolado | 72 | 11.190 | 1.906.601 | 58.855 | 27.194 | 961 | Pendente |

A ausência de registros de faturamento para a 6C não significa consumo zero.
O ensaio isolado cobre vários cenários e tem escopo diferente do Job completo.

No backup, 2024–2025 somam 132 linhas (32 BRA, 32 ARG, 34 PRY e 34 URY).
Frente às 1.716 de 2000–2025, a redução potencial é **92,31%** em registros
se a cobertura for mantida e nenhum ano novo estiver disponível. Podem continuar
ocorrendo quatro requisições. Bytes HTTP, DBUs e economia financeira não podem
ser inferidos dessa proporção.

### Melhorias futuras

- Avaliar se vale evitar a reconstrução da Gold quando a Silver não mudou
  e a publicação anterior estiver completa. O replay regravou 28.225 bytes.
- Medir o custo da leitura integral da Bronze conforme crescer o histórico.
  Se necessário, limitar o cálculo às chaves afetadas, mantendo todas as versões
  dessas chaves para preservar a decisão no cenário T1/T3/T2.
- Medir leituras repetidas da Silver e da auditoria antes de consolidá-las.
  Avaliar o custo do setup e dos fluxos sem arquivos novos sem perder a
  recuperação de arquivos pendentes.

## 7B · Extração incremental real da Ember

Em 24/12/2026, uma execução avulsa no Databricks serverless utilizou o módulo
`mercosul_landing` do projeto. O volume `mercosul_energy_homolog.validacao_ember.landing`
estava vazio e fica fora das pastas monitoradas pelo Auto Loader. O notebook
recuperou a chave via Databricks Secrets. O pipeline permaneceu parado.

O pedido usou `pais=BRA`, `modo_carga=incremental`, `acao=recaptura`,
`captura_origem` vazia, `ano_inicio=2000`, `ano_fim=2025` e `janela_anos=2`.
O último ano confirmado no backup (2025) foi informado como `ultimo_bronze`.
No incremental, `ano_fim` delimita a referência histórica. A sobreposição
incluiu 2024 e 2025 e o pedido avançou até o ano UTC corrente, 2026.

| Verificação | Resultado |
|---|---|
| Requisição anual | Uma chamada HTTP, sem redirecionamentos, status 200 em 631 ms |
| Duração da execução avulsa | 18,167 s |
| Timestamp da resposta | `2026-12-24T18:18:16.797414Z` |
| Cobertura | 16 séries em 2024 e 16 em 2025. A resposta não incluiu 2026 |
| Integridade | 32 registros, 32 chaves únicas, sem lacunas ou duplicidades |
| Comparação com o backup | 32 chaves com os oito campos iguais, zero inclusões, ausências ou revisões |
| Persistência | 6.502 bytes, mesmo SHA-256 na resposta, no manifesto e na releitura independente |
| Retry com o mesmo ID | HTTP e leitura da chave bloqueados, mesmos bytes, manifesto e chaves |

SHA-256 do JSON de BRA recebido nesta validação

`d82bfdfea80ca581a48206d22043a61a5e4a0ae09b6799b7c6c0161dd0e432c0`

A captura trouxe 32 registros frente aos 416 do histórico brasileiro de
2000–2025, redução de 92,31% em linhas neste recorte. A validação não mediu
economia financeira nem consultou os outros países. A ausência de 2026 vale
apenas para esta resposta. Os arquivos permaneceram no volume isolado, sem
publicação em Bronze, Silver, Gold ou dashboard.
