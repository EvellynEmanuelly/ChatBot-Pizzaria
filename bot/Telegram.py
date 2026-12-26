"""Bot de pedidos da Pizzaria MammaMia no Telegram.

Fluxo completo: sabor(es) — 1 sabor ou meio a meio (preço pelo maior) —
→ tamanho (P/M/G) → quantidade → outra pizza? (carrinho) → bebida opcional →
endereço → pagamento (Pix, cartão na entrega ou dinheiro com troco) →
resumo com subtotal, frete e total → confirmar/cancelar → número do
pedido, status "recebido" e tempo estimado de entrega.

Configuração somente por variáveis de ambiente (arquivo .env na raiz do
repositório, veja .env.example). Nenhum segredo fica no código. Cardápio,
preços, bebidas e taxa vêm de cardapio.json (fonte única: bot, API e demo).
"""

import json
import os
import re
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
ROTULOS_PAGAMENTO = {
    "pix": "Pix",
    "cartao": "Cartão na entrega",
    "dinheiro": "Dinheiro",
}
ROTULOS_STATUS = {
    "recebido": "Recebido",
    "preparando": "Preparando",
    "saiu_para_entrega": "Saiu para entrega",
    "entregue": "Entregue",
}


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
    """Fonte única do cardápio, compartilhada com a API e a demo."""
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


def formatar_preco(valor):
    return f"R$ {valor:.2f}".replace(".", ",")


def analisar_valor(texto):
    """'50', '50,00' ou 'R$ 50' → 50.0; qualquer outra coisa → None."""
    limpo = re.sub(r"(?i)r\$|\s", "", texto or "").replace(".", "").replace(",", ".")
    try:
        valor = float(limpo)
    except ValueError:
        return None
    return valor if 0 < valor <= 1000 else None


class TelegramBot:
    def __init__(self, token=None, cardapio=None, conectar_banco=True):
        carregar_env()
        token = token or os.environ.get("TELEGRAM_BOT_TOKEN")
        if not token:
            raise RuntimeError(
                "TELEGRAM_BOT_TOKEN não definido. Copie .env.example para .env e preencha."
            )
        self.url_base = f"https://api.telegram.org/bot{token}/"
        dados = cardapio or carregar_cardapio()
        self.cardapio = {int(p["codigo"]): p for p in dados["pizzas"]}
        self.bebidas = {int(b["codigo"]): b for b in dados.get("bebidas", [])}
        self.tamanhos = list(dados.get("tamanhos", ["P", "M", "G"]))
        self.taxa_entrega = float(dados.get("taxa_entrega", 0))  # frete do cliente
        self.tempo_entrega_min = int(dados.get("tempo_entrega_minutos_padrao", 45))
        # Estado separado por conversa: {chat_id: {...pedido em andamento...}}
        self.estados = {}
        self._proximo_numero_local = 1001  # sem banco, numera localmente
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

    def salvar_pedido(self, pedido, chat_id, nome_usuario, hora_enviada):
        """Salva o pedido completo; devolve o número (id) ou None sem banco."""
        if self.connection is None or not self.connection.is_connected():
            self.connection = self._conectar()
        if self.connection is None:
            print("Sem conexão com o banco; pedido não salvo.")
            return None
        cursor = None
        try:
            cursor = self.connection.cursor()
            cursor.execute(
                "INSERT INTO pedidos (chat_id, nome_usuario, item, itens, tamanho, quantidade,"
                " bebida, endereco, pagamento, troco_para, taxa_entrega, total,"
                " tempo_entrega_min, status, hora_enviada, confirmado)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    chat_id, nome_usuario, pedido["itens"][0]["sabores"][0],
                    json.dumps(pedido["itens"]), pedido["itens"][0]["tamanho"],
                    pedido["itens"][0]["quantidade"], pedido["bebida"], pedido["endereco"],
                    pedido["pagamento"], pedido["troco_para"], self.taxa_entrega,
                    pedido["total"], pedido.get("tempo_entrega_min", self.tempo_entrega_min),
                    "recebido", hora_enviada, True,
                ),
            )
            self.connection.commit()
            print("Pedido salvo no banco de dados.")
            return cursor.lastrowid
        except MySQLError as erro:
            print(f"Erro ao salvar pedido: {erro}")
            return None
        finally:
            if cursor is not None:
                cursor.close()

    # ---------- preços ----------
    def preco_pizza(self, sabores, tamanho):
        """1 sabor ou meio a meio: vale o maior preço entre os sabores."""
        return max(self.cardapio[c]["precos"][tamanho] for c in sabores)

    def calcular_subtotal(self, pedido):
        subtotal = sum(
            self.preco_pizza(i["sabores"], i["tamanho"]) * i["quantidade"]
            for i in pedido["itens"]
        )
        if pedido.get("bebida"):
            subtotal += self.bebidas[pedido["bebida"]]["preco"]
        return round(subtotal, 2)

    def calcular_total(self, pedido):
        return round(self.calcular_subtotal(pedido) + self.taxa_entrega, 2)

    def nome_pizza(self, item):
        nomes = [self.cardapio[c]["nome"] for c in item["sabores"]]
        return " / ".join(nomes) + (" (meio a meio)" if len(nomes) == 2 else "")

    # ---------- conversa ----------
    def texto_menu(self):
        linhas = ["Olá! 😊 Seja bem-vindo à Pizzaria MammaMia! Escolha o número da pizza:"]
        emojis = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
        for codigo in sorted(self.cardapio):
            pizza = self.cardapio[codigo]
            emoji = emojis[codigo - 1] if 1 <= codigo <= len(emojis) else f"{codigo}."
            precos = " · ".join(
                f"{t} {formatar_preco(pizza['precos'][t])}" for t in self.tamanhos
            )
            linhas.append(f"{emoji} - Pizza {pizza['nome']} 🍕 {precos}")
        linhas.append(f"Frete (taxa de entrega): {formatar_preco(self.taxa_entrega)} · Meio a meio: preço pelo sabor mais caro")
        linhas.append(f"Tempo estimado de entrega: até {self.tempo_entrega_min} min (a pizzaria confirma)")
        return "\n".join(linhas)

    def _novo_estado(self):
        return {
            "etapa": "aguardando_item", "itens": [], "atual": None,
            "bebida": None, "endereco": None,
            "pagamento": None, "troco_para": None,
        }

    def _texto_resumo(self, estado):
        linhas = ["Confere pra mim? 🧾"]
        for item in estado["itens"]:
            linhas.append(
                f"🍕 {item['quantidade']}x Pizza {self.nome_pizza(item)} ({item['tamanho']})"
                f" — {formatar_preco(self.preco_pizza(item['sabores'], item['tamanho']) * item['quantidade'])}"
            )
        if estado["bebida"]:
            bebida = self.bebidas[estado["bebida"]]
            linhas.append(f"🥤 {bebida['nome']} — {formatar_preco(bebida['preco'])}")
        linhas.append(f"🧾 Subtotal — {formatar_preco(self.calcular_subtotal(estado))}")
        linhas.append(f"🚚 Frete (taxa de entrega) — {formatar_preco(self.taxa_entrega)}")
        linhas.append(f"🏠 Entrega: {estado['endereco']}")
        pagamento = ROTULOS_PAGAMENTO[estado["pagamento"]]
        if estado["pagamento"] == "dinheiro":
            pagamento += f" (troco para {formatar_preco(estado['troco_para'])})"
        linhas.append(f"💳 Pagamento: {pagamento}")
        linhas.append(f"💰 Total (subtotal + frete): {formatar_preco(self.calcular_total(estado))}")
        linhas.append(f"🛵 Tempo estimado de entrega: até {self.tempo_entrega_min} min")
        linhas.append('Posso confirmar? Responda "sim" ou "não".')
        return "\n".join(linhas)

    def _lista_sabores(self):
        return "\n".join(
            f"{c} - {self.cardapio[c]['nome']}" for c in sorted(self.cardapio)
        )

    def _pergunta_tamanho(self, estado):
        sabores = estado["atual"]["sabores"]
        precos = " · ".join(
            f"{t} {formatar_preco(self.preco_pizza(sabores, t))}" for t in self.tamanhos
        )
        return f"Qual tamanho? {precos}"

    def gerar_resposta(self, chat_id, mensagem, nome_usuario="", hora_enviada=None):
        """Avança a conversa daquele chat e devolve o texto de resposta."""
        texto = (mensagem or "").strip()
        baixo = texto.lower()
        estado = self.estados.setdefault(chat_id, self._novo_estado())

        if baixo in ("oi", "olá", "ola", "menu", "/start", "cancelar"):
            self.estados[chat_id] = self._novo_estado()
            return self.texto_menu()

        etapa = estado["etapa"]

        if etapa == "aguardando_sabores":
            if baixo in ("1", "um", "um sabor", "inteira"):
                estado["etapa"] = "aguardando_tamanho"
                return self._pergunta_tamanho(estado)
            if baixo in ("2", "dois", "meio a meio", "meio"):
                estado["etapa"] = "aguardando_segundo_sabor"
                return "Qual o outro sabor? Escolha o número:\n" + self._lista_sabores()
            return 'Quantos sabores? Responda "1" (um sabor) ou "2" (meio a meio) 🍕'

        if etapa == "aguardando_segundo_sabor":
            if not texto.isdigit() or int(texto) not in self.cardapio:
                return "Escolha o número do outro sabor 🍕"
            if int(texto) == estado["atual"]["sabores"][0]:
                return "Esse já é o primeiro sabor 😅 Escolha outro para o meio a meio."
            estado["atual"]["sabores"].append(int(texto))
            estado["etapa"] = "aguardando_tamanho"
            return self._pergunta_tamanho(estado)

        if etapa == "aguardando_tamanho":
            tamanho = texto.upper()
            if tamanho not in self.tamanhos:
                return f"Qual tamanho? Responda {' , '.join(self.tamanhos)} 🍕"
            estado["atual"]["tamanho"] = tamanho
            estado["etapa"] = "aguardando_quantidade"
            return "Quantas dessa pizza? Responda um número de 1 a 10 🔢"

        if etapa == "aguardando_quantidade":
            if not texto.isdigit() or not 1 <= int(texto) <= 10:
                return "Quantas dessa pizza? Responda um número de 1 a 10 🔢"
            estado["atual"]["quantidade"] = int(texto)
            estado["itens"].append(estado["atual"])
            estado["atual"] = None
            estado["etapa"] = "aguardando_outra"
            total_pizzas = sum(i["quantidade"] for i in estado["itens"])
            return (
                f"Anotado! 🛒 Carrinho com {total_pizzas} pizza(s). "
                'Quer adicionar outra pizza? Responda "sim" ou "não".'
            )

        if etapa == "aguardando_outra":
            if baixo in ("sim", "s", "quero", "outra"):
                estado["etapa"] = "aguardando_item"
                return "Qual pizza? Escolha o número:\n" + self._lista_sabores()
            if baixo not in ("não", "nao", "n", "só isso", "so isso"):
                return 'Quer adicionar outra pizza? Responda "sim" ou "não" 🍕'
            estado["etapa"] = "aguardando_bebida"
            linhas = ["Quer uma bebida? 🥤"]
            for codigo in sorted(self.bebidas):
                bebida = self.bebidas[codigo]
                linhas.append(f"{codigo} - {bebida['nome']} {formatar_preco(bebida['preco'])}")
            linhas.append('0 - Sem bebida')
            return "\n".join(linhas)

        if etapa == "aguardando_bebida":
            if texto == "0" or baixo in ("não", "nao", "sem", "nenhuma"):
                estado.update(etapa="aguardando_endereco", bebida=None)
            elif texto.isdigit() and int(texto) in self.bebidas:
                estado.update(etapa="aguardando_endereco", bebida=int(texto))
            else:
                return 'Escolha o número da bebida ou responda "0" para sem bebida 🥤'
            return "Digite seu endereço para entrega: 🏠"

        if etapa == "aguardando_endereco":
            if len(texto) < 5:
                return "Pode me passar o endereço completo de entrega? 🏠"
            estado.update(etapa="aguardando_pagamento", endereco=texto[:255])
            return (
                "Como você quer pagar? 💳\n"
                "1 - Pix\n2 - Cartão na entrega\n3 - Dinheiro"
            )

        if etapa == "aguardando_pagamento":
            opcoes = {"1": "pix", "pix": "pix", "2": "cartao", "cartão": "cartao",
                      "cartao": "cartao", "3": "dinheiro", "dinheiro": "dinheiro"}
            pagamento = opcoes.get(baixo)
            if not pagamento:
                return "Escolha: 1 - Pix, 2 - Cartão na entrega ou 3 - Dinheiro 💳"
            estado["pagamento"] = pagamento
            if pagamento == "dinheiro":
                estado["etapa"] = "aguardando_troco"
                total = self.calcular_total(estado)
                return (
                    f"O total é {formatar_preco(total)}. "
                    "Vai pagar com quanto? (para o troco) 💵"
                )
            estado.update(etapa="aguardando_confirmacao", troco_para=None)
            return self._texto_resumo(estado)

        if etapa == "aguardando_troco":
            valor = analisar_valor(texto)
            total = self.calcular_total(estado)
            if valor is None:
                return "Me diga o valor em dinheiro, por exemplo: 50 💵"
            if valor < total:
                return (
                    f"Esse valor é menor que o total ({formatar_preco(total)}). "
                    "Vai pagar com quanto? 💵"
                )
            estado.update(etapa="aguardando_confirmacao", troco_para=valor)
            return self._texto_resumo(estado)

        if etapa == "aguardando_confirmacao":
            if baixo in ("não", "nao", "n", "corrigir"):
                self.estados[chat_id] = self._novo_estado()
                return "Sem problema! Vamos recomeçar. 😊\n" + self.texto_menu()
            if baixo not in ("sim", "s", "confirmar", "confirmo"):
                return 'É só responder "sim" para confirmar ou "não" para recomeçar 😊'
            pedido = dict(estado)
            pedido["subtotal"] = self.calcular_subtotal(estado)
            pedido["frete"] = self.taxa_entrega
            pedido["total"] = self.calcular_total(estado)
            pedido["tempo_entrega_min"] = self.tempo_entrega_min
            hora = hora_enviada or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            numero = self.salvar_pedido(pedido, chat_id, nome_usuario, hora)
            if numero is None:
                numero = self._proximo_numero_local
                self._proximo_numero_local += 1
            self.estados[chat_id] = self._novo_estado()
            resumo_itens = ", ".join(
                f"{i['quantidade']}x {self.nome_pizza(i)} ({i['tamanho']})"
                for i in pedido["itens"]
            )
            troco = ""
            if pedido["pagamento"] == "dinheiro":
                troco = f" (troco de {formatar_preco(pedido['troco_para'] - pedido['total'])})"
            return (
                f"Pedido nº {numero} confirmado! 🎉🍕\n"
                f"{resumo_itens} a caminho de: {pedido['endereco']} 🚚\n"
                f"Pagamento: {ROTULOS_PAGAMENTO[pedido['pagamento']]}{troco}\n"
                f"Subtotal: {formatar_preco(pedido['subtotal'])} · "
                f"Frete: {formatar_preco(pedido['frete'])} · "
                f"Total: {formatar_preco(pedido['total'])}\n"
                f"🛵 Previsão de entrega: até {pedido['tempo_entrega_min']} min\n"
                f"Status: {ROTULOS_STATUS['recebido']} ✅\n"
                'Para um novo pedido, digite "menu".'
            )

        if texto.isdigit() and int(texto) in self.cardapio:
            item = int(texto)
            estado["atual"] = {"sabores": [item], "tamanho": None, "quantidade": None}
            estado["etapa"] = "aguardando_sabores"
            nome = self.cardapio[item]["nome"]
            return (
                f"Pizza {nome} anotada! 🍕 Quantos sabores?\n"
                "1 - Um sabor (inteira)\n2 - Meio a meio (preço pelo sabor mais caro)"
            )

        if etapa == "aguardando_item":
            return 'Não entendi 😅 Escolha o número da pizza no menu ou digite "menu".'

        self.estados[chat_id] = self._novo_estado()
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
