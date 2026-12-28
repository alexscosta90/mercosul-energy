"""Regressão offline. DuckDB executa os SELECTs da Gold com TRY_DIVIDE local."""

import json
import os
import re
import unittest
from decimal import Decimal
from pathlib import Path

import duckdb
import yaml

import mercosul_gold as gold
from mercosul_auditoria import conferir_captura, conferir_gold, conferir_silver
from mercosul_landing import PAISES, Pedido, capturar


ROOT = Path(__file__).resolve().parents[1]
CONTAGENS = dict(matriz_eletrica=884, evolucao_renovaveis=104, balanco_eletrico=104,
                 evolucao_solar=104, evolucao_eolica=104)


def ler(con, tabela):
    cursor = con.execute(f"SELECT * FROM {tabela}")
    nomes = [c[0] for c in cursor.description]
    return [dict(zip(nomes, linha)) for linha in cursor.fetchall()]


class Contrato(unittest.TestCase):
    def test_linhagem_e_job(self):
        self.assertEqual(set(gold.CONSULTAS), set(CONTAGENS))
        for _, sql in gold.CONSULTAS.values():
            self.assertEqual(re.findall(r"\{catalogo\}\.\w+\.\w+", sql), [gold.SILVER])
            self.assertNotIn("bronze", sql.lower())
        for nome in ("04_gold", "05_auditoria"):
            nb = json.loads((ROOT / f"{nome}.ipynb").read_bytes())
            for c in nb["cells"]:
                src = "".join(c["source"])
                if c["cell_type"] == "code":
                    compile(src, nome, "exec")
                if nome == "04_gold":
                    self.assertNotRegex(src.lower(), r"bronze|drop table|evolucao_solar_eolica")
        job = yaml.safe_load((ROOT.parent / "resources/mercosul_job.yml").read_bytes())
        tarefas = job["resources"]["jobs"]["mercosul_energy_job"]["tasks"]
        self.assertEqual(len(tarefas), 8)
        ts = {t["task_key"]: t for t in tarefas}
        self.assertEqual(ts["auditoria"]["depends_on"], [{"task_key": "gold"}])
        self.assertEqual(ts["gold"]["depends_on"], [{"task_key": "silver"}])
        for pais in PAISES:
            for k in ("auditoria", "bronze_" + pais.lower()):
                self.assertEqual(ts[k]["notebook_task"]["base_parameters"]["captura_id"], "run-{{job.run_id}}")


@unittest.skipUnless(os.getenv("MERCOSUL_BACKUP"), "Backup da Etapa 0")
class Gold(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["MERCOSUL_BACKUP"])
        db = cls.db = duckdb.connect()
        cls.addClassCleanup(db.close)
        db.execute("CREATE MACRO try_divide(a,b) AS a / nullif(b,0)")
        db.execute("CREATE TABLE silver AS SELECT * FROM read_parquet(?)",
                   [str(cls.root / "silver/generation.parquet")])
        cls.silver = ler(db, "silver")
        cls.tabelas = {}
        for nome, (_, sql) in gold.CONSULTAS.items():
            db.execute(f"CREATE TABLE {nome} AS " + sql.replace(gold.SILVER, "silver"))
            db.execute(f"CREATE TABLE ref_{nome} AS SELECT * FROM read_parquet(?)",
                       [str(cls.root / f"gold/{nome}.parquet")])
            cls.tabelas[nome] = ler(db, nome)

    def test_regressao_integral(self):
        tipos = {"string": "VARCHAR", "int": "INTEGER"}
        for nome, n in CONTAGENS.items():
            with self.subTest(tabela=nome):
                schema = json.loads((self.root / f"schemas/gold.{nome}.json").read_bytes())
                esperado = [(c["name"], tipos.get(c["type"], c["type"].upper()), c["nullable"]) for c in schema]
                atual = self.db.execute(f"DESCRIBE {nome}").fetchall()
                self.assertEqual([(r[0], r[1], r[2] == "YES") for r in atual], esperado)
                self.assertEqual(len(self.tabelas[nome]), n)
                for a, b in [(nome, "ref_" + nome), ("ref_" + nome, nome)]:
                    self.assertEqual(self.db.execute(f"SELECT * FROM {a} EXCEPT ALL SELECT * FROM {b}").fetchall(), [])
                dimensoes = ["entity_code", "ano"] + (["fonte"] if nome == "matriz_eletrica" else [])
                def posicoes(linhas):
                    return {tuple(r[k] for k in dimensoes): {k for k, v in r.items() if v is None}
                            for r in linhas}
                chaves = posicoes(self.tabelas[nome])
                self.assertEqual(len(chaves), n)
                self.assertEqual(chaves, posicoes(ler(self.db, "ref_" + nome)))
        self.assertEqual(sum(map(len, self.tabelas.values())), 1300)

    def test_divisao_por_zero_e_base(self):
        eolica = self.tabelas["evolucao_eolica"]
        pry = next(r for r in eolica if r["entity_code"] == "PRY" and r["ano"] == 2025)
        for k in ("crescimento_anual_pct", "indice_base_100", "crescimento_acumulado_pct"):
            self.assertIsNone(pry[k])
        self.assertEqual(pry["evolucao_participacao_pp"], 0)
        for r in self.tabelas["evolucao_solar"]:
            if r["ano"] < 2020:
                self.assertIsNone(r["indice_base_100"])
            if r["ano"] == 2020 and r["solar_twh"]:
                self.assertEqual(r["indice_base_100"], 100)
                self.assertEqual(r["crescimento_acumulado_pct"], 0)

    def test_conciliacao_e_falhas_criticas(self):
        vigentes = [dict(r) for r in self.silver]
        silver = conferir_silver(self.silver, vigentes)
        resumo = conferir_gold(silver, self.tabelas)
        self.assertEqual(resumo, dict(combinacoes=104, exatas=73, maior_desvio=Decimal("0.0200"),
                                      media_desvio=Decimal("0.0033"), matriz_twh=Decimal("18892.6800")))
        with self.assertRaises(AssertionError):
            conferir_silver(self.silver, vigentes[:-1])
        vigentes[0]["hash_registro"] = "divergente"
        with self.assertRaises(AssertionError):
            conferir_silver(self.silver, vigentes)
        matriz = self.tabelas["matriz_eletrica"]
        for invalida in [matriz[:-1], matriz + matriz[:1], [dict(matriz[0], generation_twh=-123)] + matriz[1:]]:
            with self.assertRaises(AssertionError):
                conferir_gold(silver, dict(self.tabelas, matriz_eletrica=invalida))

    def test_landing_captura_e_historico(self):
        for pais in PAISES:
            pedido = Pedido(pais, "reprocessamento", 2000, 2025, acao="replay", origem="legado")
            info, _ = capturar(self.root / "landing", pedido, "teste", None)
            arquivo = self.root / f"bronze/generation_{pais.lower()}_raw.parquet"
            self.db.execute("CREATE OR REPLACE TABLE br AS SELECT * FROM read_parquet(?)", [str(arquivo)])
            lote = [dict(r, **info) for r in ler(self.db, "br")]
            historico = lote + [dict(r, captura_id="outra") for r in lote]
            atual = [r for r in historico if r["captura_id"] == "legado"]
            resultado = conferir_captura(self.root / "landing", pais, "legado", atual)
            self.assertEqual(resultado["diferenca"], 0)
            with self.assertRaises(AssertionError):
                conferir_captura(self.root / "landing", pais, "legado", atual[:-1])
            with self.assertRaises(AssertionError):
                conferir_captura(self.root / "landing", pais, "legado", [dict(atual[0], sha256="x")] + atual[1:])
