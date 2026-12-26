process.env.API_KEY = 'chave-de-teste';
const test = require('node:test');
const assert = require('node:assert');
const app = require('../app');
const { mapearCodigoParaSabor } = require('../utils/PedidoUtils');

let server;
let base;
test.before(async () => {
  server = app.listen(0);
  await new Promise((r) => server.once('listening', r));
  base = `http://127.0.0.1:${server.address().port}`;
});
test.after(() => server.close());

test('cardápio da API concorda com o do bot', () => {
  assert.equal(mapearCodigoParaSabor(1), 'Calabresa');
  assert.equal(mapearCodigoParaSabor(2), 'Napolitana');
  assert.equal(mapearCodigoParaSabor(3), '4 Queijos');
  assert.equal(mapearCodigoParaSabor(4), 'Margherita');
});

test('sem chave de API retorna 401', async () => {
  const r = await fetch(`${base}/pedidos`);
  assert.equal(r.status, 401);
});

test('pedido inválido retorna 400 sem tocar no banco', async () => {
  const r = await fetch(`${base}/pedidos`, {
    method: 'POST',
    headers: { 'content-type': 'application/json', 'x-api-key': 'chave-de-teste' },
    body: JSON.stringify({ chat_id: 123, nome_usuario: '', item: 99 }),
  });
  assert.equal(r.status, 400);
});

test('id inválido retorna 400', async () => {
  const r = await fetch(`${base}/pedidos/abc`, {
    method: 'DELETE',
    headers: { 'x-api-key': 'chave-de-teste' },
  });
  assert.equal(r.status, 400);
});
