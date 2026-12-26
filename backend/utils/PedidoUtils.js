const cardapio = require('../../cardapio.json');

// Fonte única do cardápio (cardapio.json na raiz), a mesma que o bot usa.
const sabores = Object.fromEntries(cardapio.pizzas.map((p) => [p.codigo, p.nome]));

function mapearCodigoParaSabor(codigo) {
  return sabores[codigo] || 'Desconhecido';
}

function itemValido(codigo) {
  return Number.isInteger(codigo) && codigo in sabores;
}

function formatarDadosPedidos(pedidos) {
  return pedidos.map((pedido) => ({
    id: pedido.id,
    chat_id: pedido.chat_id,
    nome_usuario: pedido.nome_usuario,
    item: pedido.item,
    sabor: mapearCodigoParaSabor(pedido.item),
    endereco: pedido.endereco ?? null,
    hora_enviada: pedido.hora_enviada,
    confirmado: Boolean(pedido.confirmado),
  }));
}

module.exports = { formatarDadosPedidos, mapearCodigoParaSabor, itemValido, sabores };
