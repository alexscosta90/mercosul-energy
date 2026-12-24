"""Valida todas as versões antes de reduzir o histórico a uma linha por chave."""

from mercosul_landing import PAISES

CHAVE = "entity_code, ano, series"
CAMPOS_HASH = [
    "entity_code", "entity", "ano", "series", "generation_twh",
    "share_of_generation_pct", "is_aggregate_entity", "is_aggregate_series",
]
COLUNAS = ", ".join(CAMPOS_HASH + ["extraido_em", "hash_registro"])
DESTINO = "{catalogo}.silver.generation"


def tipar_e_calcular_hash(bronze):
    from pyspark.sql import functions as F

    tipada = bronze.select(
        F.col("entity_code").cast("string"),
        F.col("entity").cast("string"),
        F.col("date").cast("int").alias("ano"),
        F.col("series").cast("string"),
        F.col("generation_twh").cast("decimal(18,4)"),
        F.col("share_of_generation_pct").cast("decimal(10,4)"),
        F.col("is_aggregate_entity").cast("boolean"),
        F.col("is_aggregate_series").cast("boolean"),
        F.col("extraido_em").cast("timestamp"),
        "captura_id",
    )
    return tipada.withColumn("hash_registro", F.sha2(F.to_json(F.struct(*CAMPOS_HASH)), 256))


def regras(inicio, fim):
    inicio, fim = int(inicio), int(fim)
    if not 1000 <= inicio <= fim <= 9999:
        raise ValueError("Limites temporais inválidos para DQ05.")
    nulos = " OR ".join(f"{c} IS NULL" for c in CAMPOS_HASH + ["extraido_em", "captura_id"])
    return f"""
        WITH verificacao AS (
            SELECT *, row_number() OVER (
                PARTITION BY captura_id, {CHAVE} ORDER BY extraido_em
            ) AS ocorrencia
            FROM observacoes_ember
        )
        SELECT count_if({nulos}) AS DQ01,
               count_if(ocorrencia = 2) AS DQ02,
               count_if(generation_twh < 0 AND series <> 'Net imports') AS DQ03,
               count_if(share_of_generation_pct > 100 AND series <> 'Demand') AS DQ04,
               count_if(entity_code NOT IN {tuple(PAISES)}
                        OR ano NOT BETWEEN {inicio} AND {fim} OR is_aggregate_entity) AS DQ05
        FROM verificacao
    """


def conflitos(destino):
    # Também verifica uma Silver previamente migrada, mesmo se o timestamp
    # original dela não estiver nas capturas disponíveis da Bronze.
    return f"""
        SELECT {CHAVE}, extraido_em FROM (
            SELECT {CHAVE}, extraido_em, hash_registro FROM observacoes_ember
            UNION ALL
            SELECT {CHAVE}, extraido_em, hash_registro FROM {destino}
        ) AS versoes
        GROUP BY {CHAVE}, extraido_em
        HAVING count(DISTINCT hash_registro) > 1
        LIMIT 10
    """


# Todo o histórico por chave, inclusive revisões sem mudança de hash.
# Assim uma captura intermediária reprocessada não regride o valor vigente.
VIGENTES = f"""
    SELECT {COLUNAS} FROM (
        SELECT *, row_number() OVER (
            PARTITION BY {CHAVE} ORDER BY extraido_em DESC, captura_id DESC
        ) AS posicao
        FROM observacoes_ember
    ) AS ordenadas
    WHERE posicao = 1
"""


def preparar_silver(spark, catalogo, inicio, fim):
    from functools import reduce

    tabelas = [spark.table(f"{catalogo}.bronze.generation_{p.lower()}_raw") for p in PAISES]
    bronze = reduce(lambda a, b: a.unionByName(b), tabelas)
    tipar_e_calcular_hash(bronze).createOrReplaceTempView("observacoes_ember")
    resultado = spark.sql(regras(inicio, fim)).first().asDict()
    print(resultado)
    if any(resultado.values()):
        raise ValueError("Violação de qualidade antes da seleção de versões.")
    divergentes = spark.sql(conflitos(DESTINO.format(catalogo=catalogo))).collect()
    if divergentes:
        raise ValueError(f"Hashes distintos para a mesma chave e timestamp: {divergentes}")
    return spark.sql(VIGENTES)
