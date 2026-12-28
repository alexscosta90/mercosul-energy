"""Testes locais sem rede, Spark ou acesso ao workspace."""

import hashlib
import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

import mercosul_landing as m


def resposta(inicio, fim, publicado):
    linhas = [dict(entity_code="BRA", date=str(ano), series="Solar")
              for ano in range(inicio, min(fim, publicado) + 1)]
    stats = dict(timestamp="2026-01-10T12:00:00.123456Z", number_of_records=len(linhas),
                 query_parameters_used=dict(entity_code=["BRA"], start_date=[str(inicio)],
                                            end_date=[str(fim)]))
    return b" \n" + json.dumps(dict(stats=stats, data=linhas), indent=3).encode() + b"\r\n"


class Landing(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)
        self.chave = Mock(return_value="chave-simulada")
        self.inicial = m.Pedido("BRA", "inicial", 2000, 2025)
        self.incremental = m.Pedido("BRA", "incremental", 2000, 2025)
        http = patch.object(m.requests, "get")
        self.http = http.start()
        self.addCleanup(http.stop)
        self.http.return_value.status_code = 200
        self.http.return_value.content = resposta(2000, 2025, 2025)

    def capturar(self, pedido, codigo="run-1", ultimo=None):
        return m.capturar(self.raiz, pedido, codigo, self.chave, ultimo)

    def test_bytes_recaptura_e_retry(self):
        a = self.capturar(self.inicial)
        arquivo = Path(a[0]["arquivo_origem"])
        original = self.http.return_value.content
        self.assertEqual(arquivo.read_bytes(), original)
        self.assertEqual(a[0]["sha256"], hashlib.sha256(original).hexdigest())
        self.http.return_value.content = original + b" "
        self.assertEqual(a, self.capturar(self.inicial))
        self.http.assert_called_once()
        outro, _ = self.capturar(m.Pedido("BRA", "reprocessamento", 2000, 2025), "run-2")
        self.assertNotEqual(outro["arquivo_origem"], str(arquivo))
        self.assertEqual(self.http.call_count, 2)
        with self.assertRaises(ValueError):
            m.gravar_exclusivo(arquivo, b"conflito")
        self.assertEqual(arquivo.read_bytes(), original)
        with self.assertRaises(ValueError):
            self.capturar(self.incremental)

    def test_janela(self):
        self.assertEqual(m.periodo(self.incremental, 2025, 2026), (2024, 2026))
        self.assertEqual(m.periodo(self.incremental, 2000, 2026), (2000, 2026))
        p = m.Pedido("BRA", "incremental", 2000, 2025, janela=4)
        self.assertEqual(m.periodo(p, 2026, 2027), (2023, 2027))
        with self.assertRaises(ValueError):
            self.capturar(self.incremental)
        self.http.assert_not_called()

    @patch.object(m, "datetime", wraps=datetime)
    def test_descoberta_e_retry_apos_avanco(self, relogio):
        relogio.now.return_value = datetime(2026, 12, 1)
        self.http.return_value.content = resposta(2024, 2026, 2025)
        antigo = self.capturar(self.incremental, "a", 2025)
        self.assertEqual(antigo[0]["ultimo_ano"], 2025)
        self.http.return_value.content = resposta(2024, 2026, 2026)
        novo = self.capturar(self.incremental, "b")
        self.assertEqual(novo[0]["ultimo_ano"], 2026)
        self.http.return_value.content = resposta(2025, 2026, 2026)
        self.assertEqual(self.capturar(self.incremental, "c", 2025)[0]["inicio"], 2025)
        self.assertEqual(antigo, self.capturar(self.incremental, "a", 2026))
        self.assertEqual(self.http.call_count, 3)

    def test_replay_e_integridade(self):
        original = self.capturar(self.inicial)
        self.http.reset_mock()
        self.chave.reset_mock()
        replay = m.Pedido("BRA", "reprocessamento", 2000, 2025, acao="replay", origem="run-1")
        self.assertEqual(original, self.capturar(replay))
        arquivo = Path(original[0]["arquivo_origem"])
        arquivo.write_bytes(arquivo.read_bytes() + b" ")  # corrupção apenas no diretório temporário
        with self.assertRaises(ValueError):
            self.capturar(replay)
        self.chave.assert_not_called()
        self.http.assert_not_called()

    def test_recusa_lacuna_duplicata_e_pais_errado(self):
        for caso in ("lacuna", "duplicata", "pais"):
            d = json.loads(resposta(2000, 2025, 2025))
            if caso == "lacuna":
                del d["data"][2]
            elif caso == "duplicata":
                d["data"].append(d["data"][0])
            else:
                d["data"][0]["entity_code"] = "ARG"
            d["stats"]["number_of_records"] = len(d["data"])
            self.http.return_value.content = json.dumps(d).encode()
            with self.assertRaises(ValueError):
                self.capturar(self.inicial)
            self.assertFalse(list(self.raiz.iterdir()))

    def test_falha_entre_json_e_manifesto(self):
        arquivo = self.raiz / "capturas/pais=BRA/run-1.json"
        m.gravar_exclusivo(arquivo, self.http.return_value.content)
        info, _ = self.capturar(self.inicial)
        self.assertEqual(info["arquivo_origem"], str(arquivo))
        self.assertTrue((self.raiz / "metadados/pais=BRA/run-1.json").is_file())
        self.chave.assert_not_called()
        self.http.assert_not_called()

    def test_parametros_invalidos_e_replay_ausente(self):
        for args in [("ARG", "outro", 2000, 2025), ("BRA", "inicial", 2025, 2024),
                     ("ARG", "incremental", 2000, 2025, 0), ("AAA", "inicial", 2000, 2025),
                     ("BRA", "reprocessamento", 2000, 2025, 2, "replay", "../outro")]:
            with self.assertRaises(ValueError):
                m.Pedido(*args)
        with self.assertRaises(ValueError):
            self.capturar(m.Pedido("BRA", "reprocessamento", 2000, 2025, 2, "replay", "ausente"))
        self.chave.assert_not_called()
        self.http.assert_not_called()

    @unittest.skipUnless(os.getenv("MERCOSUL_BACKUP"), "Backup local opcional")
    def test_backup_e_replay_legado(self):
        raiz = Path(os.environ["MERCOSUL_BACKUP"]) / "landing"
        for pais, total in zip(m.PAISES, (416, 416, 442, 442)):
            p = m.Pedido(pais, "reprocessamento", 2000, 2025, acao="replay", origem="legado")
            info, chaves = m.capturar(raiz, p, "teste", self.chave)
            self.assertEqual(len(chaves), total)
            self.http.assert_not_called()
            self.chave.assert_not_called()
            original = Path(info["arquivo_origem"]).read_bytes()
            self.http.return_value.content = original
            copia, atuais = self.capturar(m.Pedido(pais, "inicial", 2000, 2025))
            self.assertEqual(Path(copia["arquivo_origem"]).read_bytes(), original)
            self.assertEqual(atuais, chaves)
            m.validar_referencia(pais, atuais)
            with self.assertRaises(ValueError):
                m.validar_referencia(pais, atuais - {next(iter(atuais))})
            self.http.reset_mock()
            self.chave.reset_mock()
