"""
Configuração local e conferência do ZIP de atualização.

Não usa rede nem toca no config.json real.

    py -m unittest testes.test_config_e_updater
"""

import hashlib
import io
import json
import os
import subprocess
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from core import config, updater


class TestConfigAusente(unittest.TestCase):

    def test_recriar_config_preserva_credenciais_do_trello(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo, segredo = Path(pasta) / "config.json", Path(pasta) / "trello_secret.json"
            segredo.write_text(json.dumps({"trello_api_key": "chave", "trello_token": "token"}), encoding="utf-8")
            with mock.patch.object(config, "CONFIG_FILE", arquivo), mock.patch.object(config, "TRELLO_SECRET_FILE", segredo):
                lido = config.carregar_config()
            self.assertEqual((lido["trello_api_key"], lido["trello_token"]), ("chave", "token"))
            self.assertEqual(json.loads(segredo.read_text(encoding="utf-8")),
                             {"trello_api_key": "chave", "trello_token": "token"})
            self.assertEqual(json.loads(arquivo.read_text(encoding="utf-8"))["trello_token"], "")


class TestZipDaAtualizacao(unittest.TestCase):

    def setUp(self):
        memoria = io.BytesIO()
        with zipfile.ZipFile(memoria, "w") as zf:
            zf.writestr("PrinterAssistant_Beta/PrinterAssistant_Beta.exe", b"novo")
        self.zip = memoria.getvalue()
        self.sha = hashlib.sha256(self.zip).hexdigest()

    def aplicar(self, sha, conteudo=None):
        info = updater.UpdateInfo(download_url="https://exemplo.invalid/a.zip", asset_nome="a.zip", asset_sha256=sha)
        resposta = io.BytesIO(self.zip if conteudo is None else conteudo)
        resposta.headers = {}
        with tempfile.TemporaryDirectory() as pasta, \
                mock.patch.object(updater.tempfile, "mkdtemp", return_value=str(Path(pasta) / "tmp")), \
                mock.patch.object(updater.tempfile, "gettempdir", return_value=pasta), \
                mock.patch.object(updater.urllib.request, "urlopen", return_value=resposta) as rede:
            (Path(pasta) / "tmp").mkdir()
            ok, msg, bat = updater.aplicar_atualizacao_exe(info)
            return ok, msg, bat, rede.called

    def test_zip_integro_e_aceito(self):
        ok, msg, bat, _ = self.aplicar(self.sha)
        self.assertTrue(ok, msg)
        self.assertIsNotNone(bat)

    def test_zip_alterado_e_recusado(self):
        for conteudo in (self.zip[:-10], self.zip + b"x", b""):
            with self.subTest(tamanho=len(conteudo)):
                ok, msg, bat, _ = self.aplicar(self.sha, conteudo)
                self.assertFalse(ok)
                self.assertIsNone(bat)
                self.assertIn("não confere", msg)

    def test_sem_hash_nem_baixa(self):
        ok, _, _, usou_rede = self.aplicar("")
        self.assertFalse(ok)
        self.assertFalse(usou_rede)

    @unittest.skipUnless(os.name == "nt", "script .bat do Windows")
    def test_instalador_copia_arquivos_e_preserva_config(self):
        """Roda o .bat real numa instalação falsa; já travou por falta de console."""
        with tempfile.TemporaryDirectory() as pasta:
            app = Path(pasta) / "app"
            (app / "_internal").mkdir(parents=True)
            (app / "PrinterAssistant_Beta.exe").write_bytes(b"antigo")
            (app / "_internal" / "config.json").write_text("do tecnico", encoding="utf-8")
            morto = subprocess.Popen(["cmd.exe", "/c", "exit"])
            morto.wait()
            info = updater.UpdateInfo(download_url="https://exemplo.invalid/a.zip", asset_nome="a.zip", asset_sha256=self.sha)
            resposta = io.BytesIO(self.zip)
            resposta.headers = {}
            with mock.patch.object(updater, "get_app_dir", return_value=app), \
                    mock.patch.object(updater.sys, "executable", str(app / "PrinterAssistant_Beta.exe")), \
                    mock.patch.object(updater.os, "getpid", return_value=morto.pid), \
                    mock.patch.object(updater.urllib.request, "urlopen", return_value=resposta):
                ok, msg, bat = updater.aplicar_atualizacao_exe(info)
            self.assertTrue(ok, msg)
            # O exe falso não pode ser aberto: abriria um aviso do Windows.
            script = bat.read_text(encoding="cp1252")
            bat.write_text(script.replace('start "" "%EXE%"', "rem"), encoding="cp1252")
            updater.iniciar_script_atualizacao_exe(bat)
            limite = time.monotonic() + 20
            while bat.exists() and time.monotonic() < limite:
                time.sleep(0.2)
            self.assertFalse(bat.exists(), "o instalador não terminou")
            self.assertEqual((app / "PrinterAssistant_Beta.exe").read_bytes(), b"novo")
            self.assertEqual((app / "_internal" / "config.json").read_text(encoding="utf-8"), "do tecnico")

    def test_hash_vem_da_release(self):
        release = {"assets": [{"name": "a.zip", "browser_download_url": "u", "size": 3, "digest": f"sha256:{self.sha}"}]}
        self.assertEqual(updater._extrair_asset_zip(release), ("u", "a.zip", 3, self.sha))
        for ruim in (None, "", "md5:abc", "sha256:123"):
            release["assets"][0]["digest"] = ruim
            self.assertEqual(updater._extrair_asset_zip(release)[3], "")


if __name__ == "__main__":
    unittest.main()
