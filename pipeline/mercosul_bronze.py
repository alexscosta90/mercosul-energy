"""Publicação e ingestão por país. O único consumidor de prontos/ é o Auto Loader."""

import hashlib
import json
from pathlib import Path

from mercosul_landing import (
    PAISES, REFERENCIA, gravar_exclusivo, validar, validar_id, validar_referencia,
)

CAMPOS = {
    "date": "STRING", "entity": "STRING", "entity_code": "STRING",
    "generation_twh": "DOUBLE", "is_aggregate_entity": "BOOLEAN",
    "is_aggregate_series": "BOOLEAN", "series": "STRING",
    "share_of_generation_pct": "DOUBLE",
}
META = {
    "extraido_em": "STRING", "captura_id": "STRING", "pais": "STRING",
    "modo": "STRING", "inicio": "INT", "fim": "INT", "ultimo_ano": "INT",
    "arquivo_origem": "STRING", "sha256": "STRING", "registros": "INT",
}
ESQUEMA = ", ".join(f"{k} {v}" for k, v in META.items()) + ", data ARRAY<STRUCT<" + (
    ", ".join(f"{k}:{v}" for k, v in CAMPOS.items())
) + ">>"
COLUNAS = {**CAMPOS, **META}
DDL = ", ".join(f"{k} {v}" for k, v in COLUNAS.items())
BASE = {
    "BRA": "dc61f9dd374b973c69c3c991648a6379b03c532de751467e97726ffb604cd045",
    "ARG": "2c84c1d7203644b19da85064d7e55b612aad0f4723c604964da8f4045b5bee46",
    "PRY": "cee71d07b70c104f8ec5d2663769798a11899500af38342fe5e7a4c1ed1fdb9f",
    "URY": "b999549f1effa9f9ec90c36c28d6e542e3bee8a79c4b42b2a32fdbd1ba076735",
}


def caminhos(landing, pais):
    if pais not in PAISES:
        raise ValueError("País inválido.")
    return Path(landing) / "prontos" / pais, Path(landing) / "checkpoints" / pais


def publicar(landing, info):
    """Revalida os bytes antes de criar o envelope imutável de ingestão."""
    pais = info["pais"]
    pasta, _ = caminhos(landing, pais)
    validar_id(info["captura_id"])
    arquivo = Path(info["arquivo_origem"])
    conteudo = arquivo.read_bytes()
    if hashlib.sha256(conteudo).hexdigest() != info["sha256"]:
        raise ValueError("Checksum divergente na publicação.")
    if info["captura_id"] == "legado":
        if info["sha256"] != BASE[pais] or (info["inicio"], info["fim"]) != REFERENCIA:
            raise ValueError("Legado diferente do backup validado.")
        info = dict(info, modo="migracao")
    chaves, timestamp, ultimo = validar(
        conteudo, pais, info["inicio"], info["fim"], info["ultimo_ano"]
    )
    if (len(chaves), timestamp, ultimo) != (info["registros"], info["extraido_em"], info["ultimo_ano"]):
        raise ValueError("Metadados incompatíveis com o conteúdo.")
    if info["modo"] in ("inicial", "migracao") and (info["inicio"], info["fim"]) == REFERENCIA:
        validar_referencia(pais, chaves)
    linhas = json.loads(conteudo)["data"]
    if any(any(linha.get(k) is None for k in CAMPOS) for linha in linhas):
        raise ValueError("Registro sem campos obrigatórios ou com valores nulos.")
    envelope = {k: info[k] for k in META}
    envelope["data"] = linhas
    destino = pasta / (info["captura_id"] + ".ember.json")
    pronto = json.dumps(envelope, sort_keys=True, allow_nan=False, indent=2).encode()
    gravar_exclusivo(destino, pronto)
    # Atestar somente após fechar e reler o arquivo. Se a publicação cair antes
    # deste ponto, nenhum AvailableNow subsequente lerá o arquivo incompleto.
    recibo = Path(landing) / "confirmadas" / pais / f"{destino.name}.{len(pronto)}.ok"
    gravar_exclusivo(recibo, hashlib.sha256(pronto).hexdigest().encode())
    return destino


def verificar_publicacoes(landing, pais):
    pasta, checkpoint = caminhos(landing, pais)
    recuperar = not checkpoint.exists() or not any(checkpoint.iterdir())
    recibos = Path(landing) / "confirmadas" / pais
    confirmados = {p.name for p in recibos.glob("*.ok") if p.stat().st_size == 64}
    for arquivo in pasta.rglob("*.ember.json"):
        nome = f"{arquivo.name}.{arquivo.stat().st_size}.ok"
        if arquivo.parent != pasta or nome not in confirmados:
            raise RuntimeError(f"Publicação incompleta ou sem recibo: {arquivo.name}")
        if recuperar and hashlib.sha256(arquivo.read_bytes()).hexdigest() != (recibos / nome).read_text():
            raise RuntimeError(f"Checksum divergente na recuperação: {arquivo.name}")


def preparar_destino(spark, tabela, checkpoint, modo):
    existe = spark.catalog.tableExists(tabela)
    if not existe and checkpoint.exists() and any(checkpoint.iterdir()):
        raise RuntimeError("Checkpoint sem tabela. Reconciliar o destino antes de retomar.")
    if existe and set(spark.table(tabela).columns) != set(COLUNAS):
        raise RuntimeError("Bronze legada ou incompatível. Prepare a migração antes de prosseguir.")
    ultimo = None
    if existe:
        ultimo = spark.sql(f"""
            SELECT max(ultimo_ano) FROM {tabela}
            WHERE modo IN ('inicial', 'incremental', 'migracao')
        """).first()[0]
    if ultimo is None and modo not in ("inicial", "migracao"):
        raise ValueError("Primeira carga: execute inicial ou migre a referência validada.")
    return ultimo


# Em um lote, uma captura deve ter exatamente uma linha por chave.
INVALIDAS = """
    SELECT captura_id FROM (
        SELECT *, count(*) OVER (PARTITION BY captura_id, entity_code, date, series) AS repeticoes
        FROM lote_ember
    ) AS chaves
    GROUP BY captura_id
    HAVING count(*) <> max(registros)
        OR max(repeticoes) > 1
        OR count(DISTINCT sha256) <> 1
        OR count(DISTINCT date) <> max(ultimo_ano) - min(inicio) + 1
        OR min(cast(date AS INT)) <> min(inicio)
        OR max(cast(date AS INT)) <> max(ultimo_ano)
        OR count_if(entity_code IS NULL OR entity_code <> pais OR pais <> '{pais}'
                    OR captura_id IS NULL OR series IS NULL OR registros IS NULL
                    OR sha256 IS NULL OR extraido_em IS NULL OR pais IS NULL) > 0
"""
CONFLITO = """
    SELECT b.captura_id FROM {tabela} b JOIN (
        SELECT DISTINCT captura_id, entity_code, sha256 FROM lote_ember
    ) l
    ON b.captura_id = l.captura_id AND b.entity_code = l.entity_code
    WHERE b.sha256 <> l.sha256 LIMIT 1
"""
INSERIR = """
    MERGE INTO {tabela} AS b USING lote_ember AS l
    ON b.captura_id = l.captura_id AND b.entity_code = l.entity_code
       AND b.date = l.date AND b.series = l.series
    WHEN NOT MATCHED THEN INSERT *
"""


def gravador(tabela, pais):
    # Spark Connect serializa o callback. Não capturar spark, dbutils ou segredos.
    validar_lote = INVALIDAS.format(pais=pais)
    conflito = CONFLITO.format(tabela=tabela)
    inserir = INSERIR.format(tabela=tabela)

    def inserir_lote(lote, batch_id):
        sessao = lote.sparkSession
        lote.createOrReplaceTempView("lote_ember")
        if sessao.sql(validar_lote).take(1):
            raise ValueError(f"Lote {batch_id} incompleto ou duplicado.")
        if sessao.sql(conflito).take(1):
            raise ValueError("Captura já existente com outro conteúdo.")
        sessao.sql(inserir)

    return inserir_lote


def ingerir(spark, landing, tabela, info):
    pais = info["pais"]
    pasta, checkpoint = caminhos(landing, pais)
    verificar_publicacoes(landing, pais)
    spark.sql(f"CREATE TABLE IF NOT EXISTS {tabela} ({DDL}) USING DELTA")
    fluxo = (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "json")
        .option("cloudFiles.schemaEvolutionMode", "none")
        .option("cloudFiles.includeExistingFiles", "true")
        .option("cloudFiles.allowOverwrites", "false")
        .option("pathGlobFilter", "*.ember.json")
        .option("multiLine", "true")
        .option("mode", "FAILFAST")
        .schema(ESQUEMA)
        .load(str(pasta))
        .selectExpr(*META, "explode_outer(data) AS registro")
        .select("registro.*", *META)
    )
    consulta = (
        fluxo.writeStream.outputMode("append")
        .option("checkpointLocation", str(checkpoint))
        .trigger(availableNow=True)
        .foreachBatch(gravador(tabela, pais))
        .start()
    )
    consulta.awaitTermination()
    # Repetições sem microbatch também precisam confirmar o lote solicitado.
    bronze = spark.table(tabela)
    atual = bronze.where(bronze["captura_id"] == info["captura_id"])
    controle = atual.selectExpr(
        "count(*)", "count(distinct struct(entity_code, date, series))",
        "min(sha256)", "max(sha256)"
    ).first()
    if tuple(controle) != (info["registros"], info["registros"], info["sha256"], info["sha256"]):
        raise RuntimeError("Captura não reconciliada na Bronze. Verifique o checkpoint.")
