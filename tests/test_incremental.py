"""SQL real no DuckDB. Fonte, gatilho, checkpoints e Spark Connect são simulados."""

import hashlib
import json
import os
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import MagicMock, Mock

import duckdb

import mercosul_bronze as b
import mercosul_landing as l
import mercosul_silver as s


RAIZ = Path(__file__).resolve().parents[1]
CELULAS = json.loads((RAIZ / "03_silver.ipynb").read_bytes())["cells"]
MERGE = next("".join(c["source"]) for c in CELULAS if "MERGE INTO" in "".join(c["source"]))
MERGE = MERGE.split('"""')[1].replace(s.DESTINO, "silver")


def exemplo(codigo, dia, valor, ano=2025):
    linha = dict(date=str(ano), entity="Brazil", entity_code="BRA", generation_twh=valor,
                 is_aggregate_entity=False, is_aggregate_series=False, series="Solar",
                 share_of_generation_pct=10.0)
    return dict(captura_id=codigo, pais="BRA", modo="incremental", inicio=ano, fim=ano,
                ultimo_ano=ano, registros=1, arquivo_origem=codigo,
                sha256=hashlib.sha256(json.dumps(linha).encode()).hexdigest(),
                extraido_em=f"2026-01-{dia:02d}T00:00:00.123456Z", data=[linha])


class Regressao(unittest.TestCase):
    def setUp(self):
        self.db = duckdb.connect()
        self.addCleanup(self.db.close)
        self.sql = self.db.execute
        self.sql(f"CREATE TABLE bronze ({b.DDL})")
        self.sql("CREATE TABLE lote_ember AS SELECT * FROM bronze LIMIT 0")
        # Mesmo contrato de casts e JSON do Spark, inclusive os zeros finais.
        self.sql("""
            CREATE VIEW tipada AS SELECT entity_code, entity, CAST(date AS INT) AS ano,
            series, CAST(generation_twh AS DECIMAL(18,4)) AS generation_twh,
            CAST(share_of_generation_pct AS DECIMAL(10,4)) AS share_of_generation_pct,
            is_aggregate_entity,is_aggregate_series,CAST(extraido_em AS TIMESTAMPTZ) AS extraido_em,
            captura_id FROM bronze
        """)
        self.sql("""
            CREATE VIEW observacoes_ember AS SELECT *,
            sha256(printf(
            '{"entity_code":%s,"entity":%s,"ano":%d,"series":%s,"generation_twh":%.4f,"share_of_generation_pct":%.4f,"is_aggregate_entity":%s,"is_aggregate_series":%s}',
            to_json(entity_code),to_json(entity),ano,to_json(series),generation_twh,
            share_of_generation_pct,CAST(is_aggregate_entity AS VARCHAR),
            CAST(is_aggregate_series AS VARCHAR))) AS hash_registro FROM tipada
        """)
        self.sql("CREATE VIEW vw_generation_silver AS " + s.VIGENTES)
        self.sql("CREATE TABLE silver AS SELECT * FROM vw_generation_silver LIMIT 0")

    def bronze(self, envelope):
        self.sql("DELETE FROM lote_ember")
        linhas = [{**r, **{k: envelope[k] for k in b.META}} for r in envelope["data"]]
        self.sql("INSERT INTO lote_ember BY NAME SELECT unnest(from_json(?, ?), recursive:=true)",
                 [json.dumps(linhas), json.dumps([b.COLUNAS])])
        # O callback de produção recebe apenas uma adaptação da API de sessão.
        lote = Mock()

        def executar(query):
            rows = self.sql(query).fetchall()
            return Mock(take=lambda n: rows[:n])

        lote.sparkSession.sql.side_effect = executar
        b.gravador("bronze", envelope["pais"])(lote, 0)

    def silver(self, fim=2025):
        dq = self.sql(s.regras(2000, fim)).fetchone()
        if any(dq):
            raise ValueError(f"DQ {dq}")
        if self.sql(s.conflitos("silver")).fetchall():
            raise ValueError("conflito")
        return self.sql(MERGE).fetchone()[0]

    def test_inicial_retry_revisao_novo_ano_e_ausencia(self):
        a = exemplo("primeira", 1, 1)
        self.bronze(a)
        self.assertEqual(self.silver(), 1)
        self.bronze(a)
        self.assertEqual(self.silver(), 0)
        self.bronze(exemplo("outra", 2, 1))
        self.assertEqual(self.silver(), 0)
        self.assertEqual(self.sql("SELECT count(*) FROM bronze").fetchone()[0], 2)
        self.bronze(exemplo("revisao", 3, 2))
        self.assertEqual(self.silver(), 1)
        self.bronze(exemplo("novo", 4, 3, 2026))
        with self.assertRaisesRegex(ValueError, "DQ"):
            self.silver()
        self.assertEqual(self.silver(2026), 1)
        self.bronze(a)
        self.assertEqual(self.silver(2026), 0)
        self.assertEqual(self.sql("SELECT ano,generation_twh FROM silver ORDER BY ano").fetchall(),
                         [(2025, 2), (2026, 3)])

    def test_t1_a_t3_a_t2_b(self):
        for dia, valor, alteracoes in [(1, 10, 1), (3, 10, 0), (2, 20, 0)]:
            self.bronze(exemplo(f"t{dia}", dia, valor))
            self.assertEqual(self.silver(), alteracoes)
        self.assertEqual(self.sql("SELECT generation_twh FROM silver").fetchone()[0], 10)

    def test_conflito_historico_mesmo_timestamp(self):
        self.bronze(exemplo("um", 1, 10))
        self.bronze(exemplo("recente", 3, 30))
        self.silver()
        self.bronze(exemplo("colisao", 1, 11))
        with self.assertRaisesRegex(ValueError, "conflito"):
            self.silver()

    def test_duplicata_dentro_da_captura_e_id_em_conflito(self):
        a = exemplo("a", 1, 10)
        duplo = deepcopy(a)
        duplo["data"] *= 2
        duplo["registros"] = 2
        with self.assertRaises(ValueError):
            self.bronze(duplo)
        self.bronze(a)
        with self.assertRaises(ValueError):
            self.bronze(exemplo("a", 1, 20))
        self.sql("INSERT INTO bronze SELECT * FROM bronze")
        self.assertEqual(self.sql(s.regras(2000, 2025)).fetchone()[1], 1)

    def test_dq_nulos_energia_percentual_e_escopo(self):
        self.bronze(exemplo("a", 1, -1))
        self.sql("UPDATE bronze SET entity=NULL, share_of_generation_pct=101, is_aggregate_entity=true")
        self.assertEqual(self.sql(s.regras(2000, 2025)).fetchone(), (1, 0, 1, 1, 1))

    def test_releitura_sem_checkpoint(self):
        capturas = [exemplo("a", 1, 11), exemplo("b", 2, 12)]
        for e in capturas:
            self.bronze(e)
        self.silver()
        for e in reversed(capturas):
            self.bronze(e)
        self.assertEqual(self.sql("SELECT count(*) FROM bronze").fetchone()[0], 2)
        self.assertEqual(self.silver(), 0)

    @unittest.skipUnless(os.getenv("MERCOSUL_BACKUP"), "Backup da Etapa 0")
    def test_regressao_completa(self):
        backup = Path(os.environ["MERCOSUL_BACKUP"])
        with tempfile.TemporaryDirectory() as tmp:
            for pais in l.PAISES:
                p = l.Pedido(pais, "reprocessamento", 2000, 2025, acao="replay", origem="legado")
                info, _ = l.capturar(backup / "landing", p, "local", None)
                envelope = b.publicar(tmp, info)
                self.assertEqual(envelope, b.publicar(tmp, info))
                b.verificar_publicacoes(tmp, pais)
                self.bronze(json.loads(envelope.read_bytes()))
            self.assertEqual(len(list(Path(tmp).rglob("*.ember.json"))), 4)
        self.assertEqual(self.silver(), 1716)
        self.sql("CREATE TABLE referencia AS SELECT * FROM read_parquet(?)",
                 [str(backup / "silver/generation.parquet")])
        campos = ", ".join(s.CAMPOS_HASH + ["hash_registro"])
        for origem, destino in [("silver", "referencia"), ("referencia", "silver")]:
            self.assertEqual(self.sql(f"SELECT {campos} FROM {origem} EXCEPT ALL "
                                      f"SELECT {campos} FROM {destino}").fetchall(), [])
        self.assertEqual(self.sql("SELECT count_if(generation_twh < 0), "
                                  "count_if(share_of_generation_pct > 100) FROM silver").fetchone(), (41, 63))
        # Com Silver preexistente, o MERGE preserva os timestamps da Etapa 0.
        self.sql("DELETE FROM silver")
        self.sql("INSERT INTO silver SELECT * FROM referencia")
        self.assertEqual(self.silver(), 0)
        self.assertEqual(self.sql("SELECT * FROM silver EXCEPT ALL SELECT * FROM referencia").fetchall(), [])


class Publicacao(unittest.TestCase):
    def test_arquivo_incompleto_bloqueia_fluxo(self):
        with tempfile.TemporaryDirectory() as tmp:
            entrada, _ = b.caminhos(tmp, "ARG")
            entrada.mkdir(parents=True)
            (entrada / "interrompido.ember.json").write_text("{")
            spark = Mock()
            with self.assertRaises(RuntimeError):
                b.ingerir(spark, tmp, "bronze", {"pais": "ARG"})
            self.assertFalse(spark.mock_calls)

    def test_configuracao_do_fluxo_simulado(self):
        with tempfile.TemporaryDirectory() as tmp:
            spark = MagicMock()
            leitor = spark.readStream.format.return_value
            leitor.option.return_value = leitor
            leitor.schema.return_value = leitor
            escrita = leitor.load.return_value.selectExpr.return_value.select.return_value.writeStream
            escrita.outputMode.return_value = escrita
            escrita.option.return_value = escrita
            escrita.trigger.return_value = escrita
            escrita.foreachBatch.return_value = escrita
            spark.table.return_value.where.return_value.selectExpr.return_value.first.return_value = (
                1, 1, "sha", "sha")
            b.ingerir(spark, tmp, "bronze", dict(pais="BRA", registros=1, captura_id="a", sha256="sha"))
            spark.readStream.format.assert_called_once_with("cloudFiles")
            leitor.schema.assert_called_once_with(b.ESQUEMA)
            leitor.option.assert_any_call("multiLine", "true")
            leitor.option.assert_any_call("pathGlobFilter", "*.ember.json")
            origem, checkpoint = b.caminhos(tmp, "BRA")
            leitor.load.assert_called_once_with(str(origem))
            escrita.option.assert_called_once_with("checkpointLocation", str(checkpoint))
            escrita.outputMode.assert_called_once_with("append")
            escrita.trigger.assert_called_once_with(availableNow=True)
            escrita.start.return_value.awaitTermination.assert_called_once()

    def test_falha_antes_de_publicar(self):
        with tempfile.TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "parcial.json"
            caminho.write_bytes(b"{")
            info = dict(arquivo_origem=str(caminho), captura_id="a", pais="BRA", sha256="errado")
            with self.assertRaises(ValueError):
                b.publicar(tmp, info)
            self.assertFalse(list(Path(tmp).rglob("*.ember.json")))

    def test_primeira_carga_e_checkpoint_orfao(self):
        spark = Mock()
        spark.catalog.tableExists.return_value = False
        with tempfile.TemporaryDirectory() as tmp:
            pastas = [b.caminhos(tmp, pais) for pais in l.PAISES]
            self.assertEqual(len({str(p) for par in pastas for p in par}), 8)
            entrada, estado = pastas[0]
            self.assertFalse(estado.is_relative_to(entrada))
            with self.assertRaises(ValueError):
                b.preparar_destino(spark, "bronze", estado, "incremental")
            self.assertIsNone(b.preparar_destino(spark, "bronze", estado, "inicial"))
            estado.mkdir(parents=True)
            (estado / "metadata").touch()
            with self.assertRaises(RuntimeError):
                b.preparar_destino(spark, "bronze", estado, "inicial")
