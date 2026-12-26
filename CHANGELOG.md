# Histórico de versões

## 1.2.1 — polimento visual da demonstração

- Só visual, fluxo e cardápio iguais: cabeçalho com status “online”,
  bolhas com rabinho e horário, pizzas como cards tocáveis com preço,
  indicador “digitando”, animações leves de entrada, painel de pedidos
  com selo de confirmado e tema escuro automático.

## 1.2.0 — legacy sanitizado e demonstração no portfólio

- `legacy-v1/` preserva a v1.0 acadêmica como era, **sanitizada por
  segurança**: token do bot, senha do banco e pedidos reais substituídos
  por placeholders e pedidos fictícios de exemplo. Nada mais foi alterado.
- `demo/` com demonstração web simulada e estática da conversa (cardápio,
  escolha, endereço, confirmação, pedidos salvos no aparelho e painel para
  editar/remover), compilada dentro do portfólio em
  `projetos/chatbot-pizzaria/`. É demonstração: o bot real continua sendo
  o do Telegram com API Node/MySQL.
- Card do projeto no portfólio com botão “Abrir demo” e imagem da demo.

## 1.1.0 — limpeza e segurança da base

- Removidos dos arquivos atuais: token do Telegram e senha do MySQL que
  estavam escritos no código, `backend/pedidos.json` com pedidos reais e o
  script de teste `bot/telegram_simples.py`. Configuração agora só via
  `.env` (modelo em `.env.example`), com `.gitignore` na raiz.
  ⚠️ Os segredos antigos continuam no histórico do Git: revogar o token no
  BotFather (`/revoke`) e trocar a senha do banco.
- Cardápio único em `cardapio.json`, compartilhado pelo bot e pela API
  (antes os sabores discordavam entre os dois).
- Bot: estado de conversa separado por usuário, endereço de entrega salvo,
  figurinhas/fotos não derrubam mais o bot, timeouts e envio via POST JSON,
  reconexão com o banco e `requirements.txt`.
- API: autenticação por chave (`x-api-key`), validação de entrada, CORS
  restrito, 404 corretos em edição/remoção, pool de conexões, Express e
  mysql2 atualizados, removidos `mysql` duplicado e o `axios` não declarado
  (exportação agora usa `fetch`), scripts `start`/`test`/`exportar`.
- `database/schema.sql` para criar banco e tabela do zero; README completo;
  testes da conversa do bot e da API sem serviços reais.

## 1.0.0 — versão acadêmica original

Bot do Telegram em Python + API Node/Express com MySQL, unificados neste
repositório em dezembro de 2026.
