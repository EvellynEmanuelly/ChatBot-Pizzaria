process.env.API_KEY = 'chave-de-teste';
const test = require('node:test');
const assert = require('node:assert');
const app = require('../app');
const { mapearCodigoParaSabor, calcularTotal, formatarDadosPedidos } = require('../utils/PedidoUtils');

let server;
let base;
test.before(async () => {
  server = app.listen(0);
  await new Promise((r) => server.once('listening', r));
  base = `http://127.0.0.1:${server.address().port}`;
});
test.after(() => server.close());

const pedidoValido = {
  chat_id: 123, nome_usuario: 'Ana', item: 1, tamanho: 'M', quantidade: 1,
  bebida: 1, endereco: 'Rua A, 123', pagamento: 'dinheiro', troco_para: 50,
};

async function postar(corpo) {
  return fetch(`${base}/pedidos`, {
    method: 'POST',
    headers: { 'content-type': 'application/json', 'x-api-key': 'chave-de-teste' },
    body: JSON.stringify(corpo),
  });
}

test('cardápio da API concorda com o do bot', () => {
  assert.equal(mapearCodigoParaSabor(1), 'Calabresa');
  assert.equal(mapearCodigoParaSabor(2), 'Napolitana');
  assert.equal(mapearCodigoParaSabor(3), '4 Queijos');
  assert.equal(mapearCodigoParaSabor(4), 'Margherita');
});

test('total calculado no servidor: pizza + bebida + taxa', () => {
  // 1x Calabresa M (32) + refrigerante (6) + taxa (7) = 45
  assert.equal(calcularTotal(pedidoValido), 45);
  // 2x Margherita G (45) sem bebida + taxa (7) = 97 (formato antigo)
  assert.equal(calcularTotal({ item: 4, tamanho: 'G', quantidade: 2, bebida: null }), 97);
  // Carrinho: 2x Margherita/Pepperoni G meio a meio (maior: 54) = 108
  // + 1x Chocolate P (28) + taxa (7) = 143
  assert.equal(calcularTotal({
    itens: [
      { sabores: [4, 8], tamanho: 'G', quantidade: 2 },
      { sabores: [10], tamanho: 'P', quantidade: 1 },
    ],
    bebida: null,
  }), 143);
});

test('sem chave de API retorna 401', async () => {
  const r = await fetch(`${base}/pedidos`);
  assert.equal(r.status, 401);
});

test('pedido inválido retorna 400 sem tocar no banco', async () => {
  const r = await postar({ chat_id: 123, nome_usuario: '', item: 99 });
  assert.equal(r.status, 400);
});

test('pagamento inválido retorna 400', async () => {
  const r = await postar({ ...pedidoValido, pagamento: 'boleto' });
  assert.equal(r.status, 400);
});

test('dinheiro sem troco ou com troco menor que o total retorna 400', async () => {
  const semTroco = { ...pedidoValido };
  delete semTroco.troco_para;
  assert.equal((await postar(semTroco)).status, 400);
  assert.equal((await postar({ ...pedidoValido, troco_para: 20 })).status, 400);
});

test('troco em Pix retorna 400', async () => {
  const r = await postar({ ...pedidoValido, pagamento: 'pix', troco_para: 50 });
  assert.equal(r.status, 400);
});

test('itens inválidos retornam 400 (sabor repetido, 3 sabores, vazio)', async () => {
  const baseItens = { ...pedidoValido, pagamento: 'pix' };
  delete baseItens.troco_para;
  assert.equal((await postar({ ...baseItens, itens: [] })).status, 400);
  assert.equal((await postar({
    ...baseItens, itens: [{ sabores: [1, 1], tamanho: 'M', quantidade: 1 }],
  })).status, 400);
  assert.equal((await postar({
    ...baseItens, itens: [{ sabores: [1, 2, 3], tamanho: 'M', quantidade: 1 }],
  })).status, 400);
});

test('tamanho/quantidade/bebida/status inválidos retornam 400', async () => {
  assert.equal((await postar({ ...pedidoValido, tamanho: 'GG' })).status, 400);
  assert.equal((await postar({ ...pedidoValido, quantidade: 0 })).status, 400);
  assert.equal((await postar({ ...pedidoValido, bebida: 99 })).status, 400);
  assert.equal((await postar({ ...pedidoValido, status: 'voando' })).status, 400);
});

test('tempo de entrega inválido e frete divergente retornam 400', async () => {
  assert.equal((await postar({ ...pedidoValido, tempo_entrega_min: 2 })).status, 400);
  assert.equal((await postar({ ...pedidoValido, tempo_entrega_min: 45.5 })).status, 400);
  assert.equal((await postar({ ...pedidoValido, frete: 0 })).status, 400);
});

test('pedido formatado expõe frete e tempo de entrega', () => {
  const [p] = formatarDadosPedidos([{
    id: 7, chat_id: 123, nome_usuario: 'Ana', item: 1, itens: null,
    tamanho: 'M', quantidade: 1, bebida: 1, endereco: 'Rua A, 123',
    pagamento: 'pix', troco_para: null, taxa_entrega: 7, total: 45,
    tempo_entrega_min: 60, status: 'preparando', confirmado: 1,
  }]);
  assert.equal(p.frete, 7);
  assert.equal(p.tempo_entrega_min, 60);
  assert.equal(p.status, 'preparando');
});

test('id inválido retorna 400', async () => {
  const r = await fetch(`${base}/pedidos/abc`, {
    method: 'DELETE',
    headers: { 'x-api-key': 'chave-de-teste' },
  });
  assert.equal(r.status, 400);
});
