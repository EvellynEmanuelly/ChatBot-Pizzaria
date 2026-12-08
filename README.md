# Chatbot Pizzaria MammaMia 🍕

Chatbot para pedidos da Pizzaria MammaMia (ficticia), feito em Python e Node.js. Projeto acadêmico realizado em grupo na faculdade.

O cliente conversa com o bot no Telegram, escolhe a pizza pelo número do cardápio e confirma o pedido. Os pedidos ficam salvos em um banco MySQL e podem ser consultados, editados e removidos pela API.

## Cardápio

| Nº | Pizza | Preço |
|----|-------|-------|
| 1 | Calabresa | R$ 32,00 |
| 2 | Napolitana | R$ 35,00 |
| 3 | 4 Queijos | R$ 40,00 |
| 4 | Margherita | R$ 35,00 |

Para pedir, basta enviar `oi` ou `menu` no Telegram e seguir as instruções do bot.

## Estrutura

```
chatbot-pizzaria/
├── bot/        # Bot do Telegram em Python
│   ├── Telegram.py          # Bot principal (menu, pedidos e salvamento no banco)
│   └── telegram_simples.py  # Versão simples do bot
└── backend/    # API REST em Node.js + Express
    ├── app.js               # Rotas de pedidos (GET, POST, PUT, DELETE)
    ├── db.js                # Conexão com o MySQL
    ├── savePedidos.js       # Salvamento de pedidos em arquivo
    ├── pedidos.json         # Exemplo de pedidos salvos
    └── utils/
        └── PedidoUtils.js   # Formatação dos dados dos pedidos
```

## Como rodar

### Bot (Python)

1. Instale as dependências: `requests` e `mysql-connector-python`.
2. Configure o token do bot do Telegram e o acesso ao banco MySQL.
3. Rode o bot com `python bot/Telegram.py`.

### Backend (Node.js)

1. Entre na pasta `backend/` e instale as dependências com `npm install`.
2. Configure o acesso ao banco MySQL.
3. Inicie o servidor — a API fica disponível em `http://localhost:3000`, com a rota `/pedidos`.

## Tecnologias

- Python, Telegram Bot API, MySQL
- Node.js, Express, MySQL
