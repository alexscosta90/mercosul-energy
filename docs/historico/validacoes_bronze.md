# Conferências consolidadas da Bronze

Origem em `02_bronze.ipynb`, commit `520d477`, células 9 e 18.
A tarefa [auditoria](../../pipeline/05_auditoria.ipynb) executa as conferências após a Gold.
Ela utiliza o ID da execução ou a captura de origem no replay. Cada país
pode ter seu próprio intervalo incremental. O histórico completo é usado
para determinar as chaves vigentes que devem estar na Silver.

1. Exigir os quatro países esperados, exatamente uma vez cada. Comparar a
   contagem informada pela API com a quantidade de itens no JSON de cada país.
   Exibir os totais por país e consolidados. Uma busca por arquivos pode
   omitir um país ausente sem emitir erro.
2. Comparar os itens de cada JSON com as linhas da respectiva Bronze.
   Exibir diferenças e totais e interromper em caso de divergência.
   Comparar somente a captura correspondente, incluindo o checksum e o conteúdo.

## Código original para consulta

Os trechos abaixo dependem do contexto do notebook original e pressupõem
sobrescrita integral. A listagem do volume e o inventário de tabelas eram
apenas diagnósticos. A unicidade continua verificada por país na ingestão.

### Célula 9

```python
conferencia = []

for arquivo_json in Path(LANDING).glob(
    f"pais=*/generation_{ano_inicio}_{ano_fim}.json"
):
    with arquivo_json.open("r", encoding="utf-8") as f:
        conteudo = json.load(f)

    informados = conteudo["stats"]["number_of_records"]
    recebidos = len(conteudo["data"])

    conferencia.append({
        "pais": arquivo_json.parent.name.split("=")[1],
        "registros_api": informados,
        "registros_landing": recebidos,
        "validado": informados == recebidos
    })

display(spark.createDataFrame(conferencia))

print("Total API:", sum(r["registros_api"] for r in conferencia))
print("Total Landing:", sum(r["registros_landing"] for r in conferencia))
```

### Célula 18

```python
resultado = []

for codigo in ["BRA", "ARG", "PRY", "URY"]:

    tabela = (
        f"mercosul_energy.bronze.generation_{codigo.lower()}_raw"
    )

    caminho = (
        Path(LANDING)
        / f"pais={codigo}"
        / f"generation_{ano_inicio}_{ano_fim}.json"
    )

    with caminho.open("r", encoding="utf-8") as f:
        total_landing_pais = len(json.load(f)["data"])

    total_bronze_pais = spark.table(tabela).count()

    resultado.append({
        "pais": codigo,
        "landing": total_landing_pais,
        "bronze": total_bronze_pais,
        "diferenca": total_bronze_pais - total_landing_pais,
        "validado": total_bronze_pais == total_landing_pais
    })

display(spark.createDataFrame(resultado))

print("Total Landing:", sum(r["landing"] for r in resultado))
print("Total Bronze:", sum(r["bronze"] for r in resultado))

assert all(r["validado"] for r in resultado), "Divergência na Bronze"
```
