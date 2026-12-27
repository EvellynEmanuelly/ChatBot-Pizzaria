# Chatbot Pizzaria MammaMia 🍕

Chatbot para pedidos da Pizzaria MammaMia (fictícia), feito em Python e Node.js. Projeto acadêmico realizado em grupo na faculdade.

O cliente conversa com o bot no Telegram e faz o pedido completo: sabor(es) — 1 sabor ou meio a meio —, tamanho (P/M/G), quantidade, outras pizzas no carrinho, bebida opcional, endereço e **forma de pagamento (Pix, cartão na entrega ou dinheiro com troco)**. O bot mostra o resumo detalhado (**subtotal + frete = total**), o cliente confirma e recebe o **número do pedido**, o status inicial "recebido" e a **previsão de entrega**. Os pedidos ficam salvos em um banco MySQL: o cliente acompanha os dele ("Meus pedidos") e o sistema da pizzaria acompanha todos pela API REST (protegida por chave) — consultar, colocar/avançar status (recebido → preparando → saiu para entrega → entregue), definir o tempo de entrega, editar e remover, sempre com o frete cobrado visível.

## Cardápio

Fonte única em [`cardapio.json`](cardapio.json), usada pelo bot e pela API:

| Nº | Pizza | P | M | G |
|----|-------|---|---|---|
| 1 | Calabresa | R$ 24,00 | R$ 32,00 | R$ 42,00 |
| 2 | Napolitana | R$ 27,00 | R$ 35,00 | R$ 45,00 |
| 3 | 4 Queijos | R$ 32,00 | R$ 40,00 | R$ 52,00 |
| 4 | Margherita | R$ 27,00 | R$ 35,00 | R$ 45,00 |
| 5 | Mussarela | R$ 26,00 | R$ 34,00 | R$ 44,00 |
| 6 | Portuguesa | R$ 30,00 | R$ 38,00 | R$ 48,00 |
| 7 | Frango com Catupiry | R$ 32,00 | R$ 40,00 | R$ 50,00 |
| 8 | Pepperoni | R$ 34,00 | R$ 42,00 | R$ 54,00 |
| 9 | Baiana | R$ 30,00 | R$ 38,00 | R$ 48,00 |
| 10 | Chocolate | R$ 28,00 | R$ 36,00 | R$ 46,00 |

Cada pizza pode ser de **1 sabor ou meio a meio (2 sabores)** — no meio a
meio vale o **preço do sabor mais caro** naquele tamanho. O pedido aceita
**várias pizzas** (carrinho), cada uma com sabores, tamanho e quantidade.

Bebidas: refrigerante (lata) R$ 6,00 · suco natural R$ 9,00 · água mineral
R$ 4,00. **Frete (taxa de entrega): R$ 7,00**, cobrado do cliente e
mostrado detalhado no resumo e nos painéis. Tempo estimado de entrega
padrão: até 45 min (a pizzaria ajusta por pedido). Pagamento: Pix, cartão
na entrega ou dinheiro (com troco).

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
│   └── index.html      # Simulador web (chatbot + sistema, sem servidor)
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
| GET | `/pedidos` | Lista os pedidos completos (sabor, tamanho, bebida, pagamento, total, status) |
| POST | `/pedidos` | Cria pedido (`chat_id`, `nome_usuario`, `itens` (lista de pizzas com `sabores` [1 ou 2 códigos], `tamanho`, `quantidade`), `bebida` opcional, `endereco`, `pagamento`, `troco_para` se dinheiro); total calculado no servidor |
| PUT | `/pedidos/:id` | Edita campos/status do pedido, recalculando o total (404 se não existir) |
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

## Simulador e versão original

- **Simulador — chatbot + sistema da pizzaria:**
  [`demo/index.html`](demo/index.html) roda o sistema completo no
  navegador (conversa estilo Telegram com pagamento + **dois painéis
  separados**: "Meus pedidos" do cliente e painel da pizzaria com status,
  tempo de entrega e frete), sem servidor, sem hospedagem e sem token,
  com pedidos salvos no aparelho. Ele roda dentro do portfólio:
  https://evellynemanuelly.github.io/projetos/chatbot-pizzaria/?v=6
  Decisão de 2026-12-27: em vez de manter o bot hospedado no Telegram
  (contas, token e manutenção), o portfólio apresenta o simulador; o bot
  real e a API continuam neste repositório como referência, prontos para
  deploy (veja abaixo) se um dia fizer sentido.
- **Legacy:** [`legacy-v1/`](legacy-v1/) guarda a v1.0 acadêmica como era,
  sanitizada por segurança (segredos e pedidos reais viraram placeholders
  e exemplos fictícios).

## Tecnologias

- Python, Telegram Bot API, MySQL
- Node.js, Express, MySQL

## Bot no Telegram de verdade (referência)

O código do bot real e o deploy gratuito (Render + Neon) com webhook e painel da pizzaria ficam como referência, sem exigir contas para ver o projeto: veja [DEPLOY-TELEGRAM.md](DEPLOY-TELEGRAM.md).
