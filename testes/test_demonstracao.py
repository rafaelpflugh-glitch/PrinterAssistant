"""
Página de Demonstração: nativa na MX611, imagem nas demais.

Usa uma impressora falsa em 127.0.0.1. Nada é impresso.

    py -m unittest testes.test_demonstracao
"""

import socket
import threading
import unittest
from types import SimpleNamespace

from reports import demonstracao as demo


class ImpressoraFalsa:

    def __enter__(self):
        self.servidor = socket.create_server(("127.0.0.1", 0))
        self.servidor.settimeout(10)
        self.porta = self.servidor.getsockname()[1]
        self.recebido = b""
        self.thread = threading.Thread(target=self._receber, daemon=True)
        self.thread.start()
        return self

    def _receber(self):
        conexao, _ = self.servidor.accept()
        with conexao:
            while bloco := conexao.recv(65536):
                self.recebido += bloco

    def __exit__(self, *_):
        self.thread.join(10)
        self.servidor.close()


def device(modelo):
    return SimpleNamespace(ip="127.0.0.1", identificacao={"modelo": modelo})


class TestDemonstracao(unittest.TestCase):

    def enviar(self, destino, **extra):
        with ImpressoraFalsa() as falsa:
            retorno = demo.imprimir_relatorio_demonstracao(destino, porta=falsa.porta, **extra)
        return retorno, falsa.recebido

    def test_mx611_usa_a_pagina_da_rom(self):
        for modelo in ("MX611dhe", "Lexmark MX611dhe", "LEXMARK MX611DE"):
            with self.subTest(modelo=modelo):
                retorno, recebido = self.enviar(device(modelo))
                self.assertEqual(
                    recebido,
                    b'\x1b%-12345X@PJL LRUNFILE DEVICE=rom FILENAME="Demo Page.demo"\r\n\x1b%-12345X',
                )
                self.assertEqual(retorno["protocolo"], "RAW/PJL")

    def test_demais_modelos_nao_recebem_o_comando(self):
        for modelo in ("Lexmark MX711dhe", "Lexmark MX610de", "Lexmark CX725", "Canon imageRUNNER 1643",
                       "TSC TTP-244CE", "Desconhecido", "", None):
            with self.subTest(modelo=modelo):
                self.assertFalse(demo.usa_demo_nativa(device(modelo)))
        self.assertFalse(demo.usa_demo_nativa("192.168.0.1"))
        self.assertFalse(demo.usa_demo_nativa(None))

    def test_outro_modelo_continua_recebendo_a_imagem(self):
        retorno, recebido = self.enviar(device("Lexmark MX711dhe"))
        self.assertEqual(recebido, demo.gerar_pcl(demo.localizar_imagem()))
        self.assertNotIn(b"LRUNFILE", recebido)
        self.assertEqual(retorno["protocolo"], "RAW/PCL")

    def test_imagem_informada_vence_a_nativa(self):
        _, recebido = self.enviar(device("Lexmark MX611dhe"), imagem=demo.localizar_imagem())
        self.assertNotIn(b"LRUNFILE", recebido)

    def test_impressora_fora_do_ar_gera_erro_claro(self):
        with socket.create_server(("127.0.0.1", 0)) as livre:
            porta = livre.getsockname()[1]
        with self.assertRaises(demo.DemonstracaoError):
            demo.imprimir_relatorio_demonstracao(device("Lexmark MX611dhe"), porta=porta, timeout=3)


if __name__ == "__main__":
    unittest.main()
