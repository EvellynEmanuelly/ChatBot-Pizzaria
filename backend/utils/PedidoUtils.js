const cardapio = require('../../cardapio.json');

// Fonte única do cardápio (cardapio.json na raiz), a mesma do bot e da demo.
const pizzas = Object.fromEntries(cardapio.pizzas.map((p) => [p.codigo, p]));
const bebidas = Object.fromEntries(cardapio.bebidas.map((b) => [b.codigo, b]));
const sabores = Object.fromEntries(cardapio.pizzas.map((p) => [p.codigo, p.nome]));
const TAMANHOS = cardapio.tamanhos;
const PAGAMENTOS = cardapio.pagamentos;
const STATUS = cardapio.status;
const TAXA_ENTREGA = Number(cardapio.taxa_entrega);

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
// Total sempre calculado aqui (servidor), nunca aceito do cliente.
function calcularTotal({ item, tamanho = 'M', quantidade = 1, bebida = null }) {
  const pizza = pizzas[item];
  if (!pizza || !TAMANHOS.includes(tamanho)) return null;
  const precoBebida = bebida ? (bebidas[bebida]?.preco ?? null) : 0;
  if (precoBebida === null) return null;
  return arredondar(pizza.precos[tamanho] * quantidade + precoBebida + TAXA_ENTREGA);
}
function formatarDadosPedidos(pedidos) {
  return pedidos.map((pedido) => ({
    id: pedido.id,
    numero: pedido.id,
    chat_id: pedido.chat_id,
    nome_usuario: pedido.nome_usuario,
    item: pedido.item,
    sabor: mapearCodigoParaSabor(pedido.item),
    tamanho: pedido.tamanho || 'M',
    quantidade: Number(pedido.quantidade || 1),
    bebida: pedido.bebida ?? null,
    bebida_nome: pedido.bebida ? (bebidas[pedido.bebida]?.nome ?? 'Desconhecida') : null,
    endereco: pedido.endereco ?? null,
    pagamento: pedido.pagamento || 'pix',
    troco_para: pedido.troco_para == null ? null : Number(pedido.troco_para),
    taxa_entrega: Number(pedido.taxa_entrega ?? TAXA_ENTREGA),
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
  calcularTotal, sabores, pizzas, bebidas, TAMANHOS, PAGAMENTOS, STATUS, TAXA_ENTREGA,
};
