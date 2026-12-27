import base64, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
os.environ.update(API_KEY="chave-teste", PANEL_PASSWORD="senha-teste", WEBHOOK_SECRET="segredo-teste")
from servidor import BotHospedado, Loja, criar_app

class TestServidor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False); self.tmp.close()
        self.loja = Loja(database_url="", sqlite_path=self.tmp.name)
        self.bot = BotHospedado(self.loja, token="token-falso")
        self.respostas = []
        self.bot.responder = lambda texto, chat_id: self.respostas.append(texto)
        self.client = criar_app(bot=self.bot, loja=self.loja).test_client()

    def enviar(self, texto, segredo="segredo-teste"):
        return self.client.post("/webhook", json={"message": {"text": texto, "from": {"id": 42, "first_name": "Teste"}, "date": 1766880000}},
                                headers={"X-Telegram-Bot-Api-Secret-Token": segredo})

    def test_webhook_exige_segredo(self):
        self.assertEqual(self.enviar("menu", segredo="errado").status_code, 403)

    def test_fluxo_completo_salva_pedido_e_estado(self):
        for texto in ["menu", "1", "1", "M", "1", "não", "0", "Rua Teste, 123", "1", "sim"]:
            self.assertEqual(self.enviar(texto).status_code, 200)
        self.assertIn("confirmado", self.respostas[-1])
        pedidos = self.loja.listar_pedidos()
        self.assertEqual(len(pedidos), 1)
        self.assertEqual(pedidos[0]["status"], "recebido")
        self.assertIsNotNone(self.loja.carregar_estado(42))

    def test_api_e_painel_protegidos(self):
        self.assertEqual(self.client.get("/api/pedidos").status_code, 401)
        self.assertEqual(self.client.get("/api/pedidos", headers={"x-api-key": "chave-teste"}).status_code, 200)
        self.assertEqual(self.client.get("/painel").status_code, 401)
        auth = base64.b64encode(b"evy:senha-teste").decode()
        r = self.client.get("/painel", headers={"Authorization": f"Basic {auth}"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("Painel da pizzaria", r.get_data(as_text=True))

if __name__ == "__main__":
    unittest.main()
