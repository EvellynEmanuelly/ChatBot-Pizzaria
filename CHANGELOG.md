## 2.2.2

- Selo de SIMULADOR reforçado.

# Histórico de versões

## 2.2.1 — simulador no portfólio (decisão de 2026-12-27)

- Telegram hospedado dá trabalho (contas, token, manutenção): no lugar,
  a demo vira oficialmente **"Simulador — chatbot + sistema da
  pizzaria"** — conversa estilo Telegram + painéis do cliente e da
  pizzaria, sem hospedagem nem token, pedidos salvos no aparelho.
- Card do portfólio: descrição atualizada e botão "Abrir simulador".
- Bot real, API e preparação de deploy (v2.2.0) mantidos no repositório
  como referência, sem exigir contas para ver o projeto.

## 2.2.0 — preparação para o Telegram de verdade

- Novo `bot/servidor.py`: webhook do Telegram + painel da pizzaria
  (status/tempo, protegido por senha) + API de pedidos, num serviço só.
- Pedidos e estado das conversas em Postgres (Neon gratuito) via
  `DATABASE_URL`; sem ela, SQLite local para testar. O fluxo e o
  cardápio são os mesmos da v2.1.0.
- `render.yaml` para deploy gratuito no Render (dorme após 15 min sem
  uso; primeira resposta pode levar ~1 min) e guia passo a passo em
  `DEPLOY-TELEGRAM.md` (revogar token no BotFather, Neon, Render,
  variáveis e webhook). Nenhum segredo no código.

## 2.1.0 — dois painéis: cliente e pizzaria

- Demo com **dois painéis separados**: **Meus pedidos** (cliente acompanha
  status, previsão de entrega, itens, pagamento e valores) e **Painel da
  pizzaria** (todos os pedidos, colocar/avançar status, definir o tempo de
  entrega e editar/remover).
- **Frete explícito dos dois lados**: resumo e confirmação da conversa e os
  dois painéis mostram subtotal + frete (taxa de entrega, R$ 7,00) = total.
- **Tempo de entrega**: padrão de 45 min no `cardapio.json`
  (`tempo_entrega_minutos_padrao`); a pizzaria muda por pedido no painel e
  o cliente vê a previsão (minutos e horário aproximado).
- API: campos `frete` (definido pela pizzaria; divergente retorna 400),
  `tempo_entrega_min` (5–240, padrão 45) e `status` validados e devolvidos;
  schema SQL com `tempo_entrega_min` e migração comentada.
- Bot: mensagens com subtotal/frete/total detalhados e previsão de entrega;
  pedido salvo com frete e tempo estimado.

## 2.0.0 — sistema completo da pizzaria

- Fluxo completo e consistente no bot, na API e na demo: sabor(es) — 1
  sabor ou meio a meio (preço pelo sabor mais caro) — → tamanho P/M/G
  (preços anteriores viraram o M) → quantidade → outra pizza? (carrinho
  com várias pizzas) → bebida opcional →
  endereço → **pagamento (Pix, cartão na entrega ou dinheiro com troco)**
  → resumo com total e taxa de entrega → confirmar/cancelar → número do
  pedido e status.
- Cardápio com 10 sabores (novos: Mussarela, Portuguesa, Frango com
  Catupiry, Pepperoni, Baiana e Chocolate). `cardapio.json` segue fonte
  única, agora com tamanhos, bebidas, taxa de entrega, pagamentos e status.
- API: campos novos validados, total sempre calculado no servidor, troco
  obrigatório e suficiente em dinheiro, status do pedido editável
  (recebido → preparando → saiu para entrega → entregue); schema SQL
  atualizado com migração comentada para tabelas v1.x.
- Demo: painel da pizzaria com status em etapas, avançar status,
  editar (pizza/tamanho/quantidade/bebida/pagamento/troco/endereço) e
  remover, total e pagamento visíveis; pedidos antigos da demo migram.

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
