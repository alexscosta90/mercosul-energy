"""Verificações offline do isolamento e dos módulos distribuídos pelo Bundle."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

import yaml

from mercosul_config import destino


ROOT = Path(__file__).resolve().parents[2]
BUNDLE = yaml.safe_load((ROOT / "databricks.yml").read_bytes())
JOB = yaml.safe_load((ROOT / "resources/mercosul_job.yml").read_bytes())["resources"]["jobs"]["mercosul_energy_job"]


def resolver(ambiente, catalogo):
    utils = Mock()
    utils.widgets.get.side_effect = {"ambiente": ambiente, "catalogo": catalogo}.__getitem__
    return destino(utils)


class Bundle(unittest.TestCase):
    def test_isolamento(self):
        self.assertNotIn("host", BUNDLE["workspace"])
        self.assertIn("${bundle.target}", BUNDLE["workspace"]["root_path"])
        self.assertIn("${bundle.target}", JOB["name"])
        self.assertEqual(JOB["max_concurrent_runs"], 1)
        for target in ("dev", "homolog"):
            valores = BUNDLE["targets"][target]
            self.assertNotIn("host", valores.get("workspace", {}))
            nome = valores["variables"]["catalogo"]
            self.assertEqual(resolver(target, nome), f"mercosul_energy_{target}")
            for invalido in ("", "mercosul_energy", "MERCOSUL_ENERGY", "../teste_dev",
                             "mercosul_energy.bronze", "x;DROP TABLE x_" + target):
                with self.assertRaises(ValueError):
                    resolver(target, invalido)
        with self.assertRaises(ValueError):
            resolver("homolog", "mercosul_energy_dev")
        with self.assertRaises(ValueError):
            resolver("", "mercosul_energy_homolog")

    def test_tarefas(self):
        self.assertEqual(BUNDLE["include"], ["resources/*.yml"])
        self.assertEqual(BUNDLE["sync"]["include"], ["pipeline/mercosul_*.py"])
        self.assertCountEqual(BUNDLE["sync"]["exclude"], [
            "dashboard/**", ".streamlit/**", "docs/**", "README.md",
            "pipeline/00_teste_conectividade.ipynb", "pipeline/tests/**",
            "pipeline/requirements-test.txt",
        ])
        self.assertEqual(len(JOB["tasks"]), 8)
        caminhos = {"setup": "01_setup", "silver": "03_silver",
                    "gold": "04_gold", "auditoria": "05_auditoria"}
        tarefas = {t["task_key"]: t for t in JOB["tasks"]}
        bronze = {"bronze_" + p for p in ("bra", "arg", "pry", "ury")}
        self.assertEqual(set(tarefas), bronze | {"setup", "silver", "gold", "auditoria"})
        for nome, tarefa in tarefas.items():
            notebook = tarefa["notebook_task"]
            base = "02_bronze" if nome in bronze else caminhos[nome]
            self.assertEqual(notebook["notebook_path"], f"../pipeline/{base}.ipynb")
            params = notebook["base_parameters"]
            self.assertEqual(params["ambiente"], "${bundle.target}")
            self.assertEqual(params["catalogo"], "${var.catalogo}")
            deps = {d["task_key"] for d in tarefa.get("depends_on", [])}
            esperado = {"setup": set(), "silver": bronze, "gold": {"silver"}, "auditoria": {"gold"}}
            self.assertEqual(deps, esperado.get(nome, {"setup"}))
            arquivo = ROOT / "resources" / notebook["notebook_path"]
            codigo = "\n".join("".join(c["source"]) for c in json.loads(arquivo.read_bytes())["cells"]
                               if c["cell_type"] == "code")
            compile(codigo, arquivo.name, "exec")
            self.assertIn("catalogo = destino(dbutils)", codigo)
            self.assertNotIn("mercosul_energy.", codigo)
            self.assertNotIn("/Volumes/mercosul_energy/", codigo)

    def test_modulos_sem_repositorio_no_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            modulos = [p for padrao in BUNDLE["sync"]["include"] for p in ROOT.glob(padrao)]
            for arquivo in modulos:
                shutil.copyfile(arquivo, Path(tmp) / arquivo.name)
            imports = ["mercosul_config", "mercosul_landing", "mercosul_bronze",
                       "mercosul_silver", "mercosul_gold", "mercosul_auditoria"]
            self.assertEqual(set(imports), {p.stem for p in modulos})
            subprocess.run([sys.executable, "-I", "-B", "-c",
                            "import sys; sys.path.insert(0, '.'); import " + ", ".join(imports)],
                           cwd=tmp, check=True)
