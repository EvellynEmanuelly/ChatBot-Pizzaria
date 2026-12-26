"""Bot de pedidos da Pizzaria MammaMia no Telegram.

Configuração somente por variáveis de ambiente (arquivo .env na raiz do
repositório, veja .env.example). Nenhum segredo fica no código.
"""

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

try:
    import mysql.connector
    from mysql.connector import Error as MySQLError
except ImportError:  # permite importar/testar a lógica sem o driver instalado
    mysql = None

    class MySQLError(Exception):
        pass


RAIZ = Path(__file__).resolve().parent.parent


def carregar_env(caminho=RAIZ / ".env"):
    """Lê um .env simples (CHAVE=valor) sem sobrescrever o ambiente."""
    try:
        linhas = Path(caminho).read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for linha in linhas:
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        os.environ.setdefault(chave.strip(), valor.strip().strip('"').strip("'"))


def carregar_cardapio(caminho=RAIZ / "cardapio.json"):
    """Fonte única do cardápio, compartilhada com a API (backend)."""
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    return {int(p["codigo"]): p for p in dados["pizzas"]}


class TelegramBot:
    def __init__(self, token=None, cardapio=None, conectar_banco=True):
        carregar_env()
        token = token or os.environ.get("TELEGRAM_BOT_TOKEN")
        if not token:
            raise RuntimeError(
                "TELEGRAM_BOT_TOKEN não definido. Copie .env.example para .env e preencha."
            )
        self.url_base = f"https://api.telegram.org/bot{token}/"
        self.cardapio = cardapio or carregar_cardapio()
        # Estado separado por conversa: {chat_id: {"etapa": ..., "item": ...}}
        self.estados = {}
        self.connection = self._conectar() if conectar_banco else None

    # ---------- banco ----------
    def _conectar(self):
        if mysql is None:
            print("mysql-connector-python não instalado; pedidos não serão salvos.")
            return None
        try:
            conexao = mysql.connector.connect(
                host=os.environ.get("DB_HOST", "127.0.0.1"),
                port=int(os.environ.get("DB_PORT", "3306")),
                user=os.environ.get("DB_USER", ""),
                password=os.environ.get("DB_PASSWORD", ""),
                database=os.environ.get("DB_NAME", "bot"),
                connection_timeout=10,
            )
            if conexao.is_connected():
                print("Conectado ao servidor MySQL com sucesso.")
                return conexao
        except MySQLError as erro:
            print(f"Erro ao conectar ao MySQL: {erro}")
        return None

    def salvar_pedido(self, item, chat_id, nome_usuario, endereco, hora_enviada):
        if self.connection is None or not self.connection.is_connected():
            self.connection = self._conectar()
        if self.connection is None:
            print("Sem conexão com o banco; pedido não salvo.")
            return False
        cursor = None
        try:
            cursor = self.connection.cursor()
            cursor.execute(
                "INSERT INTO pedidos (chat_id, nome_usuario, item, endereco, hora_enviada, confirmado)"
                " VALUES (%s, %s, %s, %s, %s, %s)",
                (chat_id, nome_usuario, item, endereco, hora_enviada, True),
            )
            self.connection.commit()
            print("Pedido salvo no banco de dados.")
            return True
        except MySQLError as erro:
            print(f"Erro ao salvar pedido: {erro}")
            return False
        finally:
            if cursor is not None:
                cursor.close()

    # ---------- conversa ----------
    def texto_menu(self):
        linhas = ["Olá! 😊 Seja bem-vindo à Pizzaria MammaMia! Escolha o número da pizza:"]
        emojis = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣"]
        for codigo in sorted(self.cardapio):
            pizza = self.cardapio[codigo]
            emoji = emojis[codigo - 1] if 1 <= codigo <= len(emojis) else f"{codigo}."
            preco = f"R${pizza['preco']:.2f}".replace(".", ",")
            linhas.append(f"{emoji} - Pizza {pizza['nome']} 🍕 {preco}")
        return "\n".join(linhas)

    def gerar_resposta(self, chat_id, mensagem, nome_usuario="", hora_enviada=None):
        """Avança a conversa daquele chat e devolve o texto de resposta."""
        texto = (mensagem or "").strip()
        estado = self.estados.setdefault(chat_id, {"etapa": "inicio", "item": None})

        if texto.lower() in ("oi", "olá", "ola", "menu", "/start"):
            estado.update(etapa="aguardando_item", item=None)
            return self.texto_menu()

        if estado["etapa"] == "aguardando_endereco":
            if len(texto) < 5:
                return "Pode me passar o endereço completo de entrega? 🏠"
            item = estado["item"]
            estado.update(etapa="inicio", item=None)
            hora = hora_enviada or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            self.salvar_pedido(item, chat_id, nome_usuario, texto, hora)
            nome = self.cardapio[item]["nome"]
            return (
                f"Pedido Confirmado! 🎉🍕 Pizza {nome} a caminho de: {texto} 🚚\n"
                'Para um novo pedido, digite "menu".'
            )

        if texto.isdigit() and int(texto) in self.cardapio:
            item = int(texto)
            estado.update(etapa="aguardando_endereco", item=item)
            nome = self.cardapio[item]["nome"]
            return f"Pizza {nome} anotada! 🍕 Digite seu endereço para entrega:"

        if estado["etapa"] == "aguardando_item":
            return 'Não entendi 😅 Escolha o número da pizza no menu ou digite "menu".'

        estado.update(etapa="aguardando_item", item=None)
        return self.texto_menu()

    # ---------- Telegram ----------
    def ler_novas_mensagens(self, update_id=None):
        params = {"timeout": 5}
        if update_id is not None:
            params["offset"] = update_id + 1
        resposta = requests.get(f"{self.url_base}getUpdates", params=params, timeout=15)
        resposta.raise_for_status()
        return resposta.json()

    def responder(self, texto, chat_id):
        if not texto:
            return
        requests.post(
            f"{self.url_base}sendMessage",
            json={"chat_id": chat_id, "text": texto},
            timeout=10,
        )

    def processar_update(self, dado):
        """Processa um update; ignora figurinhas/fotos e formatos inesperados."""
        mensagem = dado.get("message") or {}
        texto = mensagem.get("text")
        if not isinstance(texto, str):
            return
        remetente = mensagem.get("from") or {}
        chat_id = remetente.get("id")
        if chat_id is None:
            return
        nome_usuario = remetente.get("first_name", "")
        data = mensagem.get("date")
        hora = (
            datetime.fromtimestamp(data, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            if isinstance(data, (int, float))
            else None
        )
        resposta = self.gerar_resposta(chat_id, texto, nome_usuario, hora)
        self.responder(resposta, chat_id)

    def iniciar(self):
        update_id = None
        print("Bot iniciado. Pronto para receber mensagens.")
        while True:
            try:
                atualizacao = self.ler_novas_mensagens(update_id)
                for dado in atualizacao.get("result", []):
                    update_id = dado.get("update_id", update_id)
                    try:
                        self.processar_update(dado)
                    except Exception as erro:  # um update ruim não derruba o bot
                        print(f"Erro ao processar update: {erro}")
            except requests.RequestException as erro:
                print(f"Erro de rede com o Telegram: {erro}; tentando de novo…")
                time.sleep(3)


if __name__ == "__main__":
    TelegramBot().iniciar()
