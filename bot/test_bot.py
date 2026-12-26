"""Testes da lógica de conversa, sem Telegram nem banco reais.

Rodar: python -m unittest bot/test_bot.py  (a partir da raiz)
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent))
sys.modules.setdefault("requests", MagicMock())

from Telegram import TelegramBot  # noqa: E402


class TestConversa(unittest.TestCase):
    def setUp(self):
        self.bot = TelegramBot(token="token-de-teste", conectar_banco=False)
        self.bot.salvar_pedido = MagicMock(return_value=True)

    def test_fluxo_completo_salva_endereco(self):
        self.assertIn("Calabresa", self.bot.gerar_resposta(1, "oi"))
        self.assertIn("endereço", self.bot.gerar_resposta(1, "1"))
        resposta = self.bot.gerar_resposta(1, "Rua A, 123", nome_usuario="Ana")
        self.assertIn("Pedido Confirmado", resposta)
        args = self.bot.salvar_pedido.call_args[0]
        self.assertEqual(args[0], 1)  # item
        self.assertEqual(args[3], "Rua A, 123")  # endereço salvo

    def test_estado_separado_por_usuario(self):
        self.bot.gerar_resposta(1, "oi")
        self.bot.gerar_resposta(1, "2")  # usuário 1 aguardando endereço
        # usuário 2 começa do zero, sem herdar o estado do 1
        self.assertIn("Seja bem-vindo", self.bot.gerar_resposta(2, "oi"))
        self.assertIn("endereço", self.bot.gerar_resposta(2, "4"))
        resposta = self.bot.gerar_resposta(1, "Rua B, 456", nome_usuario="Bia")
        self.assertIn("Napolitana", resposta)

    def test_figurinha_nao_derruba(self):
        with patch.object(self.bot, "responder") as responder:
            self.bot.processar_update(
                {"update_id": 1, "message": {"sticker": {}, "from": {"id": 9}}}
            )
            responder.assert_not_called()

    def test_item_invalido_pede_de_novo(self):
        self.bot.gerar_resposta(3, "menu")
        self.assertIn("Não entendi", self.bot.gerar_resposta(3, "99"))


if __name__ == "__main__":
    unittest.main()
