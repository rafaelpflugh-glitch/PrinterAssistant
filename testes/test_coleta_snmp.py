"""
Leitura SNMP em paralelo com o SYSDEBUG e a segunda tentativa.

Não usa rede.

    py -m unittest testes.test_coleta_snmp
"""

import asyncio
import contextlib
import io
import unittest
from unittest import mock

from core import device as dv

IDENT = {"ativo": True, "modelo": "Lexmark MX511de", "serial": "70157PHH1XXXX", "firmware": "FW", "contador": 100}
VAZIA = {"ativo": False, "modelo": None, "serial": None, "firmware": None, "contador": None}
TONER = [{"indice": "1.1", "nome": "Toner preto", "nome_original": "Black Cartridge", "tipo": "toner",
          "unidade": 7, "capacidade": 20000, "restante": 9000, "nivel": 45.0, "percentual": 45.0}]


class TestSegundaLeitura(unittest.TestCase):

    def coletar(self, idents, supplies, pjl="Lexmark"):
        """Cada lista traz as respostas em ordem; a última se repete."""
        self.chamadas = {"ident": 0, "supplies": 0}

        def fonte(nome, respostas):
            async def ler(_ip):
                i = min(self.chamadas[nome], len(respostas) - 1)
                self.chamadas[nome] += 1
                if isinstance(respostas[i], Exception):
                    raise respostas[i]
                return respostas[i]
            return ler

        aparelho = dv.PrinterDevice("10.0.0.1")
        with mock.patch.object(dv, "coletar_identificacao", return_value={"modelo": pjl}), \
                mock.patch.object(dv, "coletar_sysdebug", return_value={}), \
                mock.patch.object(dv, "coletar_identificacao_snmp", fonte("ident", idents)), \
                mock.patch.object(dv, "coletar_supplies", fonte("supplies", supplies)), \
                mock.patch.object(dv.CanonCollector, "eh_canon", mock.AsyncMock(return_value=False)), \
                contextlib.redirect_stdout(io.StringIO()):
            asyncio.run(aparelho.coletar())
        return aparelho

    def test_leitura_completa_nao_repete(self):
        aparelho = self.coletar([IDENT], [TONER])
        self.assertEqual(self.chamadas, {"ident": 1, "supplies": 1})
        self.assertEqual(aparelho.serial(), "70157PHH1XXXX")

    def test_falha_total_e_recuperada(self):
        for falha_ident, falha_supplies in ((TimeoutError(), TimeoutError()), (VAZIA, [])):
            with self.subTest(falha=falha_ident):
                aparelho = self.coletar([falha_ident, IDENT], [falha_supplies, TONER])
                self.assertEqual(aparelho.serial(), "70157PHH1XXXX")
                self.assertEqual(len(aparelho.supplies), 1)
                self.assertTrue(aparelho.conectividade["snmp"])

    def test_repete_so_o_que_faltou(self):
        self.assertEqual(len(self.coletar([IDENT], [[], TONER]).supplies), 1)
        self.assertEqual(self.chamadas, {"ident": 1, "supplies": 2})
        self.coletar([{**IDENT, "serial": None}, IDENT], [TONER])
        self.assertEqual(self.chamadas, {"ident": 2, "supplies": 1})

    def test_repeticao_sem_resposta_preserva_a_primeira(self):
        aparelho = self.coletar([{**IDENT, "contador": None}, VAZIA], [TONER])
        self.assertEqual(aparelho.serial(), "70157PHH1XXXX")
        self.assertTrue(aparelho.conectividade["snmp"])

    def test_outra_marca_sem_contador_nao_repete(self):
        self.coletar([{**IDENT, "modelo": "Pantum BM5220ADW", "contador": None}], [TONER], pjl=None)
        self.assertEqual(self.chamadas, {"ident": 1, "supplies": 1})

    def test_maquina_desligada_nao_repete(self):
        self.coletar([TimeoutError()], [TimeoutError()], pjl=None)
        self.assertEqual(self.chamadas, {"ident": 1, "supplies": 1})

    def test_sem_snmp_termina_sem_erro(self):
        aparelho = self.coletar([TimeoutError()], [TimeoutError()])
        self.assertEqual(self.chamadas, {"ident": 2, "supplies": 2})
        self.assertEqual(aparelho.supplies, [])
        self.assertFalse(aparelho.conectividade["snmp"])


if __name__ == "__main__":
    unittest.main()
