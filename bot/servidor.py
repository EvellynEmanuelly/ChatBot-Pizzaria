"""Servidor web do bot: webhook do Telegram + painel da pizzaria + API.

Pensado para hospedagem gratuita (Render) com Postgres gratuito (Neon):
- POST /webhook  recebe updates do Telegram (segredo no header).
- GET  /painel   painel da pizzaria (status/tempo), protegido por senha.
- GET  /api/pedidos  lista pedidos (header x-api-key).
- POST /admin/configurar-webhook  registra o webhook no Telegram (x-api-key).

Sem DATABASE_URL usa SQLite local (só para testar; em hospedagem gratuita o
disco é apagado ao dormir/reiniciar, por isso produção usa Postgres).
Segredos só por variáveis de ambiente — veja DEPLOY-TELEGRAM.md.
"""

import hmac
from html import escape
import json
import os
import sqlite3
from functools import wraps
from pathlib import Path

import requests
from flask import Flask, Response, abort, jsonify, redirect, request

from Telegram import ROTULOS_PAGAMENTO, ROTULOS_STATUS, TelegramBot, formatar_preco

STATUSES = list(ROTULOS_STATUS)


class Loja:
    """Pedidos e estados da conversa em Postgres (Neon) ou SQLite local."""

    def __init__(self, database_url=None, sqlite_path=None):
        self.url = database_url or os.environ.get("DATABASE_URL", "")
        self.postgres = self.url.startswith(("postgres://", "postgresql://"))
        self.sqlite_path = sqlite_path or os.environ.get(
            "SQLITE_PATH", str(Path(__file__).parent / "pedidos-local.db")
        )
        self._criar_tabelas()

    def _conectar(self):
        if self.postgres:
            import psycopg
            from psycopg.rows import dict_row

            return psycopg.connect(self.url, row_factory=dict_row)
        conexao = sqlite3.connect(self.sqlite_path)
        conexao.row_factory = sqlite3.Row
        return conexao

    @property
    def _ph(self):  # placeholder do driver
        return "%s" if self.postgres else "?"

    def _executar(self, sql, params=(), buscar=None):
        sql = sql.replace("?", self._ph)
        with self._conectar() as conexao:
            cursor = conexao.execute(sql, params)
            if buscar == "um":
                linha = cursor.fetchone()
                return dict(linha) if linha else None
            if buscar == "todos":
                return [dict(l) for l in cursor.fetchall()]
            if buscar == "id":
                if self.postgres:
                    return cursor.fetchone()["id"]
                return cursor.lastrowid
            return None

    def _criar_tabelas(self):
        id_sql = "SERIAL PRIMARY KEY" if self.postgres else "INTEGER PRIMARY KEY AUTOINCREMENT"
        self._executar(
            f"""CREATE TABLE IF NOT EXISTS pedidos (
                id {id_sql}, chat_id BIGINT, nome_usuario TEXT, itens TEXT,
                bebida INTEGER, endereco TEXT, pagamento TEXT, troco_para REAL,
                frete REAL, total REAL, tempo_entrega_min INTEGER,
                status TEXT DEFAULT 'recebido', criado_em TEXT)"""
        )
        self._executar(
            "CREATE TABLE IF NOT EXISTS estados (chat_id BIGINT PRIMARY KEY, estado TEXT)"
        )

    def salvar_pedido(self, pedido, chat_id, nome_usuario, hora):
        sql = (
            "INSERT INTO pedidos (chat_id, nome_usuario, itens, bebida, endereco,"
            " pagamento, troco_para, frete, total, tempo_entrega_min, status, criado_em)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'recebido', ?)"
        )
        if self.postgres:
            sql += " RETURNING id"
        return self._executar(
            sql,
            (
                chat_id, nome_usuario, json.dumps(pedido["itens"]), pedido["bebida"],
                pedido["endereco"], pedido["pagamento"], pedido["troco_para"],
                pedido["frete"], pedido["total"], pedido["tempo_entrega_min"], hora,
            ),
            buscar="id",
        )

    def listar_pedidos(self, limite=100):
        return self._executar(
            "SELECT * FROM pedidos ORDER BY id DESC LIMIT ?", (limite,), buscar="todos"
        )

    def atualizar_pedido(self, pedido_id, status=None, tempo=None):
        if status is not None:
            self._executar("UPDATE pedidos SET status=? WHERE id=?", (status, pedido_id))
        if tempo is not None:
            self._executar(
                "UPDATE pedidos SET tempo_entrega_min=? WHERE id=?", (tempo, pedido_id)
            )

    def carregar_estado(self, chat_id):
        linha = self._executar(
            "SELECT estado FROM estados WHERE chat_id=?", (chat_id,), buscar="um"
        )
        return json.loads(linha["estado"]) if linha else None

    def salvar_estado(self, chat_id, estado):
        if self.postgres:
            self._executar(
                "INSERT INTO estados (chat_id, estado) VALUES (?, ?)"
                " ON CONFLICT (chat_id) DO UPDATE SET estado=EXCLUDED.estado",
                (chat_id, json.dumps(estado)),
            )
        else:
            self._executar(
                "INSERT OR REPLACE INTO estados (chat_id, estado) VALUES (?, ?)",
                (chat_id, json.dumps(estado)),
            )


class BotHospedado(TelegramBot):
    """Mesmo fluxo do bot; pedidos/estados vão para a Loja (Postgres)."""

    def __init__(self, loja, **kwargs):
        self.loja = loja
        super().__init__(conectar_banco=False, **kwargs)

    def salvar_pedido(self, pedido, chat_id, nome_usuario, hora_enviada):
        try:
            return self.loja.salvar_pedido(pedido, chat_id, nome_usuario, hora_enviada)
        except Exception as erro:  # banco fora do ar não derruba a conversa
            print(f"Erro ao salvar pedido: {erro}")
            return None

    def processar_update(self, dado):
        chat_id = ((dado.get("message") or {}).get("from") or {}).get("id")
        if chat_id is not None:
            salvo = self.loja.carregar_estado(chat_id)
            if salvo:
                self.estados[chat_id] = salvo
        super().processar_update(dado)
        if chat_id is not None and chat_id in self.estados:
            self.loja.salvar_estado(chat_id, self.estados[chat_id])


def criar_app(bot=None, loja=None):
    app = Flask(__name__)
    loja = loja or Loja()
    bot = bot or BotHospedado(loja)

    def exige_api_key(funcao):
        @wraps(funcao)
        def wrapper(*args, **kwargs):
            esperada = os.environ.get("API_KEY", "")
            recebida = request.headers.get("x-api-key", "")
            if not esperada or not hmac.compare_digest(recebida, esperada):
                abort(401)
            return funcao(*args, **kwargs)

        return wrapper

    def exige_painel(funcao):
        @wraps(funcao)
        def wrapper(*args, **kwargs):
            senha = os.environ.get("PANEL_PASSWORD", "")
            auth = request.authorization
            if (
                not senha
                or not auth
                or not hmac.compare_digest(auth.password or "", senha)
            ):
                return Response(
                    "Senha do painel necessária.", 401,
                    {"WWW-Authenticate": 'Basic realm="Painel da pizzaria"'},
                )
            return funcao(*args, **kwargs)

        return wrapper

    @app.get("/")
    def saude():
        return jsonify(ok=True, servico="chatbot-pizzaria", versao="2.2.0")

    @app.post("/webhook")
    def webhook():
        segredo = os.environ.get("WEBHOOK_SECRET", "")
        recebido = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if segredo and not hmac.compare_digest(recebido, segredo):
            abort(403)
        dado = request.get_json(silent=True) or {}
        try:
            bot.processar_update(dado)
        except Exception as erro:  # responde 200 p/ Telegram não reenviar em loop
            print(f"Erro no webhook: {erro}")
        return jsonify(ok=True)

    @app.post("/admin/configurar-webhook")
    @exige_api_key
    def configurar_webhook():
        base = (
            os.environ.get("PUBLIC_URL")
            or os.environ.get("RENDER_EXTERNAL_URL", "")
        ).rstrip("/")
        if not base:
            return jsonify(erro="Defina PUBLIC_URL com o endereço público."), 400
        resposta = requests.post(
            f"{bot.url_base}setWebhook",
            json={
                "url": f"{base}/webhook",
                "secret_token": os.environ.get("WEBHOOK_SECRET", ""),
                "allowed_updates": ["message"],
            },
            timeout=15,
        )
        return jsonify(resposta.json()), resposta.status_code

    @app.get("/api/pedidos")
    @exige_api_key
    def api_pedidos():
        pedidos = loja.listar_pedidos()
        for pedido in pedidos:
            pedido["itens"] = json.loads(pedido["itens"] or "[]")
        return jsonify(pedidos)

    @app.get("/painel")
    @exige_painel
    def painel():
        cards = []
        for p in loja.listar_pedidos():
            itens = json.loads(p["itens"] or "[]")
            resumo = ", ".join(
                f"{i['quantidade']}x {'/'.join(bot.cardapio[c]['nome'] for c in i['sabores'])} ({i['tamanho']})"
                for i in itens
            )
            opcoes = "".join(
                f'<option value="{s}"{" selected" if s == p["status"] else ""}>{ROTULOS_STATUS[s]}</option>'
                for s in STATUSES
            )
            cards.append(
                f"""<article><h2>Pedido nº {p['id']} — {ROTULOS_STATUS.get(p['status'], p['status'])}</h2>
                <p>{resumo}<br>Cliente: {escape(p['nome_usuario'] or '-')} · {escape(p['endereco'] or '-')}<br>
                Pagamento: {ROTULOS_PAGAMENTO.get(p['pagamento'], p['pagamento'])}
                · Frete: {formatar_preco(p['frete'] or 0)} · Total: {formatar_preco(p['total'] or 0)}</p>
                <form method="post" action="/painel/pedido/{p['id']}">
                <label>Status <select name="status">{opcoes}</select></label>
                <label>Tempo (min) <input name="tempo" type="number" min="5" max="240" value="{p['tempo_entrega_min']}"></label>
                <button>Salvar</button></form></article>"""
            )
        corpo = "".join(cards) or "<p>Nenhum pedido ainda. 🍕</p>"
        return (
            "<!doctype html><html lang='pt-BR'><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>Painel da pizzaria</title>"
            "<style>body{font-family:system-ui;margin:1rem;background:#fff7ed}"
            "article{background:#fff;border-radius:16px;padding:1rem;margin:1rem 0;"
            "box-shadow:0 2px 8px #0001}button{background:#dc2626;color:#fff;border:0;"
            "border-radius:999px;padding:.5rem 1rem}</style>"
            f"<h1>🍕 Painel da pizzaria</h1>{corpo}</html>"
        )

    @app.post("/painel/pedido/<int:pedido_id>")
    @exige_painel
    def painel_atualizar(pedido_id):
        status = request.form.get("status")
        tempo = request.form.get("tempo", type=int)
        loja.atualizar_pedido(
            pedido_id,
            status=status if status in STATUSES else None,
            tempo=tempo if tempo and 5 <= tempo <= 240 else None,
        )
        return redirect("/painel")

    return app


app = None  # criado sob demanda pelo gunicorn via factory abaixo


def main():
    porta = int(os.environ.get("PORT", "10000"))
    criar_app().run(host="0.0.0.0", port=porta)


if __name__ == "__main__":
    main()
