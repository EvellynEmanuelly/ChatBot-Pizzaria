# Chatbot Pizzaria MammaMia 🍕

Chatbot para pedidos da Pizzaria MammaMia (fictícia), feito em Python e Node.js. Projeto acadêmico realizado em grupo na faculdade.

O cliente conversa com o bot no Telegram, escolhe a pizza pelo número do cardápio, informa o endereço e confirma o pedido. Os pedidos ficam salvos em um banco MySQL e podem ser consultados, editados e removidos pela API REST (protegida por chave).

## Cardápio

Fonte única em [`cardapio.json`](cardapio.json), usada pelo bot e pela API:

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
├── cardapio.json       # Cardápio único (bot + API)
├── .env.example        # Modelo de configuração (copie para .env)
├── bot/                # Bot do Telegram em Python
│   ├── Telegram.py     # Bot principal (menu, pedidos, salvamento)
│   ├── requirements.txt
│   └── test_bot.py
├── backend/            # API REST em Node.js + Express
│   ├── app.js          # Rotas de pedidos (GET, POST, PUT, DELETE)
│   ├── db.js           # Pool de conexões com o MySQL
│   ├── env.js          # Leitura do .env da raiz
│   ├── savePedidos.js  # Exporta pedidos p/ arquivo local (fora do Git)
│   └── utils/PedidoUtils.js
├── database/
│   └── schema.sql      # Criação do banco e da tabela de pedidos
├── demo/
│   └── index.html      # Demonstração web simulada (sem servidor)
└── legacy-v1/          # v1.0 original, sanitizada por segurança
```

## Como rodar

### 1. Banco de dados

Crie o banco e a tabela com o MySQL:

```bash
mysql -u root -p < database/schema.sql
```

### 2. Configuração

Copie `.env.example` para `.env` na raiz e preencha: token do bot (gerado no
[@BotFather](https://t.me/BotFather)), acesso ao MySQL e uma `API_KEY` longa e
aleatória. **Nunca commite o `.env`** — ele já está no `.gitignore`.

### 3. Bot (Python)

```bash
pip install -r bot/requirements.txt
python bot/Telegram.py
```

### 4. Backend (Node.js)

```bash
cd backend
npm install
npm start          # API em http://localhost:3000
```

Toda rota `/pedidos` exige o header `x-api-key` com o valor de `API_KEY`:

```bash
curl -H "x-api-key: SUA_CHAVE" http://localhost:3000/pedidos
```

| Método | Rota | Descrição |
|--------|------|-----------|
| GET | `/pedidos` | Lista os pedidos (com sabor e endereço) |
| POST | `/pedidos` | Cria pedido (`chat_id`, `nome_usuario`, `item`, `endereco` opcional) |
| PUT | `/pedidos/:id` | Edita campos do pedido (404 se não existir) |
| DELETE | `/pedidos/:id` | Remove o pedido (404 se não existir) |
| GET | `/saude` | Verificação simples, sem chave |

## Testes

```bash
python -m unittest bot/test_bot.py   # lógica de conversa, sem Telegram/banco
cd backend && npm test               # autenticação, validação e cardápio
```

## Segurança

- Segredos só via `.env` (token, senha do banco, chave da API); nada no código.
- API com autenticação por chave, validação de entrada e CORS restrito à
  origem configurada em `CORS_ORIGIN`.
- Exportações de pedidos (`pedidos-export.json`) ficam fora do Git, pois podem
  conter dados pessoais.

> ⚠️ Versões antigas deste repositório continham um token de bot e uma senha
> de banco no código, além de pedidos reais. Eles foram removidos dos arquivos
> atuais, mas **continuam no histórico do Git**: o token antigo deve ser
> revogado no BotFather (`/revoke`) e a senha trocada.

## Demonstração e versão original

- **Demo simulada:** [`demo/index.html`](demo/index.html) replica a conversa
  no navegador, sem servidor e sem token, com pedidos salvos no aparelho.
  Ela roda dentro do portfólio:
  https://evellynemanuelly.github.io/projetos/chatbot-pizzaria/?v=1
  É uma demonstração — o bot real é o do Telegram, com API Node/MySQL.
- **Legacy:** [`legacy-v1/`](legacy-v1/) guarda a v1.0 acadêmica como era,
  sanitizada por segurança (segredos e pedidos reais viraram placeholders
  e exemplos fictícios).

## Tecnologias

- Python, Telegram Bot API, MySQL
- Node.js, Express, MySQL
