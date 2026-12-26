const cardapio = require('../../cardapio.json');

// Fonte única do cardápio (cardapio.json na raiz), a mesma do bot e da demo.
const pizzas = Object.fromEntries(cardapio.pizzas.map((p) => [p.codigo, p]));
const bebidas = Object.fromEntries(cardapio.bebidas.map((b) => [b.codigo, b]));
const sabores = Object.fromEntries(cardapio.pizzas.map((p) => [p.codigo, p.nome]));
const TAMANHOS = cardapio.tamanhos;
const PAGAMENTOS = cardapio.pagamentos;
const STATUS = cardapio.status;
const TAXA_ENTREGA = Number(cardapio.taxa_entrega); // frete cobrado do cliente
const TEMPO_ENTREGA_PADRAO = Number(cardapio.tempo_entrega_minutos_padrao || 45);

function mapearCodigoParaSabor(codigo) {
  return sabores[codigo] || 'Desconhecido';
}
function itemValido(codigo) {
  return Number.isInteger(codigo) && codigo in pizzas;
}
function bebidaValida(codigo) {
  return codigo === null || (Number.isInteger(codigo) && codigo in bebidas);
}
function arredondar(v) {
  return Math.round(Number(v) * 100) / 100;
}
// Preço de uma pizza: 1 sabor ou meio a meio (2 sabores) — vale o MAIOR
// preço entre os sabores naquele tamanho (regra declarada no cardápio).
function precoPizza(sabores, tamanho) {
  if (!Array.isArray(sabores) || sabores.length < 1 || sabores.length > 2) return null;
  if (!TAMANHOS.includes(tamanho)) return null;
  const precos = sabores.map((c) => pizzas[c]?.precos[tamanho]);
  if (precos.some((v) => v == null)) return null;
  return Math.max(...precos);
}
function itensValidos(itens) {
  return Array.isArray(itens) && itens.length >= 1 && itens.length <= 10 &&
    itens.every((i) => i && Array.isArray(i.sabores) &&
      i.sabores.length >= 1 && i.sabores.length <= 2 &&
      new Set(i.sabores).size === i.sabores.length &&
      i.sabores.every(itemValido) && TAMANHOS.includes(i.tamanho) &&
      Number.isInteger(i.quantidade) && i.quantidade >= 1 && i.quantidade <= 10);
}
function normalizarItens(pedido) {
  if (Array.isArray(pedido.itens) && pedido.itens.length) return pedido.itens;
  return [{ sabores: [pedido.item], tamanho: pedido.tamanho || 'M',
            quantidade: Number(pedido.quantidade || 1) }];
}
// Total sempre calculado aqui (servidor), nunca aceito do cliente.
function calcularTotal(pedido) {
  const itens = normalizarItens(pedido);
  if (!itensValidos(itens)) return null;
  let total = TAXA_ENTREGA;
  for (const i of itens) total += precoPizza(i.sabores, i.tamanho) * i.quantidade;
  if (pedido.bebida) {
    const precoBebida = bebidas[pedido.bebida]?.preco;
    if (precoBebida == null) return null;
    total += precoBebida;
  }
  return arredondar(total);
}
function formatarItens(pedido) {
  return normalizarItens(pedido).map((i) => ({
    sabores: i.sabores,
    nomes: i.sabores.map(mapearCodigoParaSabor),
    meio_a_meio: i.sabores.length === 2,
    tamanho: i.tamanho,
    quantidade: i.quantidade,
    preco_unitario: precoPizza(i.sabores, i.tamanho),
  }));
}
function formatarDadosPedidos(pedidos) {
  return pedidos.map((pedido) => ({
    id: pedido.id,
    numero: pedido.id,
    chat_id: pedido.chat_id,
    nome_usuario: pedido.nome_usuario,
    item: pedido.item,
    sabor: mapearCodigoParaSabor(pedido.item),
    itens: formatarItens({
      ...pedido,
      itens: typeof pedido.itens === 'string' ? JSON.parse(pedido.itens) : pedido.itens,
    }),
    tamanho: pedido.tamanho || 'M',
    quantidade: Number(pedido.quantidade || 1),
    bebida: pedido.bebida ?? null,
    bebida_nome: pedido.bebida ? (bebidas[pedido.bebida]?.nome ?? 'Desconhecida') : null,
    endereco: pedido.endereco ?? null,
    pagamento: pedido.pagamento || 'pix',
    troco_para: pedido.troco_para == null ? null : Number(pedido.troco_para),
    taxa_entrega: Number(pedido.taxa_entrega ?? TAXA_ENTREGA),
    frete: Number(pedido.taxa_entrega ?? TAXA_ENTREGA),
    tempo_entrega_min: Number(pedido.tempo_entrega_min ?? TEMPO_ENTREGA_PADRAO),
    total: pedido.total == null
      ? calcularTotal(pedido)
      : Number(pedido.total),
    status: pedido.status || 'recebido',
    hora_enviada: pedido.hora_enviada,
    confirmado: Boolean(pedido.confirmado),
  }));
}

module.exports = {
  formatarDadosPedidos, mapearCodigoParaSabor, itemValido, bebidaValida,
  calcularTotal, precoPizza, itensValidos, normalizarItens, formatarItens, sabores, pizzas, bebidas, TAMANHOS, PAGAMENTOS, STATUS, TAXA_ENTREGA, TEMPO_ENTREGA_PADRAO,
};
