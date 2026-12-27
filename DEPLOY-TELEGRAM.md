# Colocar o bot no Telegram de verdade 🍕

Caminho escolhido (gratuito, pensado para portfólio):

- **Render** (serviço web gratuito) roda o bot por *webhook* + painel da
  pizzaria. Limite honesto: o serviço gratuito **dorme após 15 minutos**
  sem uso e acorda na próxima mensagem — a primeira resposta pode levar
  cerca de 1 minuto. Depois disso, responde na hora.
  Fonte: https://render.com/docs/free
- **Neon** (Postgres gratuito, sem prazo de validade) guarda pedidos e o
  estado das conversas. Não usamos o Postgres gratuito do Render porque
  ele expira em 30 dias. Fonte: https://neon.com/guides/neon-vs-supabase-free-plan

> ⚠️ **Nunca cole o token do bot em chat, issue ou código.** Ele só vai
> nas variáveis de ambiente do Render (passo 4). O token antigo vazou no
> histórico deste repositório: revogar é obrigatório.

## Passo a passo (o que você faz)

1. **Revogar e gerar token novo no Telegram**
   - Abra o Telegram e fale com o **@BotFather**.
   - Envie `/revoke`, escolha o bot da pizzaria e confirme. O token
     antigo para de funcionar na hora.
   - O BotFather mostra o **token novo**. Guarde só para o passo 4.
   - (Opcional) `/setname` e `/setdescription` para deixar o bot bonito.

2. **Criar o banco gratuito no Neon**
   - Acesse https://neon.com e crie a conta (pode entrar com o GitHub).
   - Crie um projeto, por exemplo `pizzaria`.
   - Na tela do projeto, copie a **connection string** (começa com
     `postgresql://`). É o valor de `DATABASE_URL` no passo 4.

3. **Criar o serviço no Render**
   - Acesse https://render.com e crie a conta com o GitHub.
   - **New → Blueprint**, escolha este repositório
     (`ChatBot-Pizzaria`). O arquivo `render.yaml` já descreve o serviço
     gratuito; é só confirmar.
   - Se preferir manual: **New → Web Service**, runtime Python, plano
     **Free**, build `pip install -r bot/requirements.txt`, start
     `cd bot && gunicorn --bind 0.0.0.0:$PORT "servidor:criar_app()"`.

4. **Colar as variáveis de ambiente no Render**
   Em **Environment** do serviço, preencha (sem aspas):
   - `TELEGRAM_BOT_TOKEN` → token novo do passo 1
   - `DATABASE_URL` → connection string do Neon (passo 2)
   - `PANEL_PASSWORD` → uma senha só sua para o painel da pizzaria
   - `WEBHOOK_SECRET` e `API_KEY` → o Render gera sozinho pelo
     `render.yaml`; se criou manual, invente valores longos e aleatórios.
   - Salve e aguarde o deploy ficar **Live**. Anote o endereço do
     serviço, algo como `https://chatbot-pizzaria.onrender.com`.

5. **Ligar o webhook (uma vez)**
   No terminal (ou peça ajuda), trocando os valores:
   ```bash
   curl -X POST https://SEU-SERVICO.onrender.com/admin/configurar-webhook \
     -H "x-api-key: SUA_API_KEY"
   ```
   A resposta do Telegram deve trazer `"ok": true`.

6. **Testar**
   - Abra seu bot no Telegram, envie `menu` e faça um pedido completo.
     Se o serviço estava dormindo, a primeira resposta demora ~1 min.
   - Abra `https://SEU-SERVICO.onrender.com/painel`, entre com qualquer
     usuário e a `PANEL_PASSWORD`: o pedido aparece lá para mudar
     status e tempo de entrega.

7. **Trocar a senha antiga do MySQL** (pendência antiga): se aquele
   banco ainda existir em algum lugar, troque a senha — ela também
   estava no histórico do repositório. O deploy novo não usa MySQL.

## Depois que estiver no ar

Avise a ICY com o **@ do bot** (só o nome público, nunca o token) para
adicionar o botão **"Abrir no Telegram"** no card do portfólio, ao lado
da demonstração.

## Rodar localmente (opcional)

```bash
pip install -r bot/requirements.txt
cp .env.example .env   # preencha; sem DATABASE_URL usa SQLite local
python bot/servidor.py # http://localhost:10000
```
