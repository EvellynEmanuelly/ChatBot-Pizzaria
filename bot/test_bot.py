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
        self.bot.salvar_pedido = MagicMock(return_value=42)

    def _fluxo(self, chat, passos, nome="Ana"):
        resposta = ""
        for passo in passos:
            resposta = self.bot.gerar_resposta(chat, passo, nome_usuario=nome)
        return resposta

    def test_fluxo_completo_dinheiro_com_troco(self):
        # 1x Calabresa M (32) + refrigerante (6) + taxa (7) = 45; troco p/ 50
        resposta = self._fluxo(
            1, ["oi", "1", "1", "M", "1", "não", "1", "Rua A, 123", "3", "50"]
        )
        self.assertIn("Subtotal — R$ 38,00", resposta)
        self.assertIn("Frete (taxa de entrega) — R$ 7,00", resposta)
        self.assertIn("Total (subtotal + frete): R$ 45,00", resposta)
        self.assertIn("Tempo estimado de entrega: até 45 min", resposta)
        self.assertIn("Dinheiro", resposta)
        resposta = self.bot.gerar_resposta(1, "sim", nome_usuario="Ana")
        self.assertIn("Pedido nº 42 confirmado", resposta)
        self.assertIn("troco de R$ 5,00", resposta)
        self.assertIn("Frete: R$ 7,00", resposta)
        self.assertIn("Previsão de entrega: até 45 min", resposta)
        self.assertIn("Status: Recebido", resposta)
        pedido = self.bot.salvar_pedido.call_args[0][0]
        self.assertEqual(pedido["itens"], [{"sabores": [1], "tamanho": "M", "quantidade": 1}])
        self.assertEqual(pedido["bebida"], 1)
        self.assertEqual(pedido["endereco"], "Rua A, 123")
        self.assertEqual(pedido["pagamento"], "dinheiro")
        self.assertEqual(pedido["troco_para"], 50.0)
        self.assertEqual(pedido["subtotal"], 38.0)
        self.assertEqual(pedido["frete"], 7.0)
        self.assertEqual(pedido["total"], 45.0)
        self.assertEqual(pedido["tempo_entrega_min"], 45)

    def test_fluxo_pix_meio_a_meio_e_carrinho(self):
        # 2x Margherita/Pepperoni G meio a meio (maior: 54) = 108
        # + 1x Chocolate P (28) + taxa (7) = 143
        resposta = self._fluxo(1, ["menu", "4", "2", "8", "g", "2", "sim",
                                   "10", "1", "P", "1", "não", "0",
                                   "Rua B, 456", "1"])
        self.assertIn("meio a meio", resposta)
        self.assertIn("Total (subtotal + frete): R$ 143,00", resposta)
        self.assertIn("Pix", resposta)
        resposta = self.bot.gerar_resposta(1, "sim")
        self.assertIn("confirmado", resposta)
        pedido = self.bot.salvar_pedido.call_args[0][0]
        self.assertIsNone(pedido["bebida"])
        self.assertIsNone(pedido["troco_para"])

    def test_troco_menor_que_total_pede_de_novo(self):
        resposta = self._fluxo(1, ["oi", "1", "1", "M", "1", "não", "0", "Rua A, 123", "dinheiro", "20"])
        self.assertIn("menor que o total", resposta)
        resposta = self.bot.gerar_resposta(1, "50,00")
        self.assertIn("Confere pra mim", resposta)

    def test_cancelar_no_resumo_recomeca(self):
        self._fluxo(1, ["oi", "2", "1", "P", "1", "não", "0", "Rua C, 789", "2"])
        resposta = self.bot.gerar_resposta(1, "não")
        self.assertIn("recomeçar", resposta)
        self.bot.salvar_pedido.assert_not_called()

    def test_estado_separado_por_usuario(self):
        self._fluxo(1, ["oi", "2", "1"])  # usuário 1 aguardando tamanho
        self.assertIn("Seja bem-vindo", self.bot.gerar_resposta(2, "oi"))
        self.assertIn("sabores", self.bot.gerar_resposta(2, "4").lower())
        resposta = self.bot.gerar_resposta(1, "M")
        self.assertIn("Quantas dessa pizza", resposta)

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
