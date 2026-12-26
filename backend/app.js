const crypto = require('crypto');
const express = require('express');
const cors = require('cors');
const { carregarEnv } = require('./env');
const pool = require('./db');
const {
  formatarDadosPedidos, itemValido, bebidaValida, calcularTotal,
  TAMANHOS, PAGAMENTOS, STATUS, TAXA_ENTREGA, TEMPO_ENTREGA_PADRAO, itensValidos, normalizarItens,
} = require('./utils/PedidoUtils');

carregarEnv();

const app = express();
const port = Number(process.env.PORT || 3000);

app.use(cors({ origin: process.env.CORS_ORIGIN || 'http://localhost:3000' }));
app.use(express.json({ limit: '16kb' }));

function exigirChave(req, res, next) {
  const esperada = process.env.API_KEY;
  if (!esperada) {
    return res.status(503).json({ erro: 'API_KEY não configurada no servidor' });
  }
  const recebida = req.get('x-api-key') || '';
  const a = Buffer.from(recebida);
  const b = Buffer.from(esperada);
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) {
    return res.status(401).json({ erro: 'Chave de API inválida ou ausente' });
  }
  return next();
}

// Valida os campos do pedido completo. Em modo parcial (PUT), valida só os
// campos enviados; o total é recalculado depois, sobre o pedido mesclado.
function validarPedido(corpo, { parcial = false } = {}) {
  const erros = [];
  const dados = {};
  const tem = (campo) => corpo && Object.prototype.hasOwnProperty.call(corpo, campo);
  const obrigatorio = (campo) => !parcial || tem(campo);

  if (obrigatorio('nome_usuario')) {
    const nome = typeof corpo?.nome_usuario === 'string' ? corpo.nome_usuario.trim() : '';
    if (!nome || nome.length > 100) erros.push('nome_usuario é obrigatório (até 100 caracteres)');
    else dados.nome_usuario = nome;
  }
  if (obrigatorio('item')) {
    const item = Number(corpo?.item);
    if (!itemValido(item)) erros.push('item deve ser um código válido do cardápio');
    else dados.item = item;
  }
  if (obrigatorio('tamanho')) {
    const tamanho = typeof corpo?.tamanho === 'string' ? corpo.tamanho.toUpperCase() : '';
    if (!TAMANHOS.includes(tamanho)) erros.push(`tamanho deve ser um de: ${TAMANHOS.join(', ')}`);
    else dados.tamanho = tamanho;
  }
  if (obrigatorio('quantidade')) {
    const quantidade = Number(corpo?.quantidade);
    if (!Number.isInteger(quantidade) || quantidade < 1 || quantidade > 10) {
      erros.push('quantidade deve ser um inteiro de 1 a 10');
    } else dados.quantidade = quantidade;
  }
  if (tem('itens')) {
    if (!itensValidos(corpo.itens)) {
      erros.push('itens deve ser uma lista de 1 a 10 pizzas, cada uma com 1 ou 2 sabores válidos e distintos (meio a meio), tamanho P/M/G e quantidade de 1 a 10');
    } else {
      dados.itens = corpo.itens.map((i) => ({
        sabores: i.sabores, tamanho: i.tamanho, quantidade: i.quantidade,
      }));
      // Colunas legadas espelham a primeira pizza do carrinho.
      dados.item = dados.itens[0].sabores[0];
      dados.tamanho = dados.itens[0].tamanho;
      dados.quantidade = dados.itens[0].quantidade;
    }
  } else if (!parcial && dados.item) {
    dados.itens = [{ sabores: [dados.item], tamanho: dados.tamanho, quantidade: dados.quantidade }];
  }
  if (tem('bebida')) {
    const bebida = corpo.bebida === null || corpo.bebida === 0 ? null : Number(corpo.bebida);
    if (!bebidaValida(bebida)) erros.push('bebida deve ser um código válido do cardápio ou nulo');
    else dados.bebida = bebida;
  } else if (!parcial) dados.bebida = null;
  if (obrigatorio('endereco')) {
    const endereco = typeof corpo?.endereco === 'string' ? corpo.endereco.trim() : '';
    if (endereco.length < 5 || endereco.length > 255) {
      erros.push('endereco é obrigatório (de 5 a 255 caracteres)');
    } else dados.endereco = endereco;
  }
  if (obrigatorio('pagamento')) {
    const pagamento = typeof corpo?.pagamento === 'string' ? corpo.pagamento.toLowerCase() : '';
    if (!PAGAMENTOS.includes(pagamento)) {
      erros.push(`pagamento deve ser um de: ${PAGAMENTOS.join(', ')}`);
    } else dados.pagamento = pagamento;
  }
  if (tem('troco_para')) {
    if (corpo.troco_para === null) dados.troco_para = null;
    else {
      const troco = Number(corpo.troco_para);
      if (!Number.isFinite(troco) || troco <= 0 || troco > 1000) {
        erros.push('troco_para deve ser um valor positivo até 1000');
      } else dados.troco_para = Math.round(troco * 100) / 100;
    }
  }
  if (tem('status')) {
    if (!STATUS.includes(corpo.status)) erros.push(`status deve ser um de: ${STATUS.join(', ')}`);
    else dados.status = corpo.status;
  }
  // Frete é definido pela pizzaria (cardapio.json), nunca pelo cliente:
  // se vier no corpo, precisa ser exatamente o frete vigente.
  if (tem('frete')) {
    const frete = Number(corpo.frete);
    if (!Number.isFinite(frete) || Math.round(frete * 100) !== Math.round(TAXA_ENTREGA * 100)) {
      erros.push(`frete é definido pela pizzaria e vale ${TAXA_ENTREGA.toFixed(2)}`);
    }
  }
  if (tem('tempo_entrega_min')) {
    const tempo = Number(corpo.tempo_entrega_min);
    if (!Number.isInteger(tempo) || tempo < 5 || tempo > 240) {
      erros.push('tempo_entrega_min deve ser um inteiro de 5 a 240 (minutos)');
    } else dados.tempo_entrega_min = tempo;
  } else if (!parcial) dados.tempo_entrega_min = TEMPO_ENTREGA_PADRAO;
  if (tem('confirmado')) {
    if (typeof corpo.confirmado !== 'boolean' && ![0, 1].includes(corpo.confirmado)) {
      erros.push('confirmado deve ser verdadeiro ou falso');
    } else {
      dados.confirmado = corpo.confirmado ? 1 : 0;
    }
  }
  return { dados, erros };
}

// Regras que dependem do total: troco só faz sentido em dinheiro e precisa
// cobrir o total. Devolve mensagem de erro ou null.
function validarPagamento(dados, total) {
  if (dados.pagamento !== 'dinheiro') {
    if (dados.troco_para != null) return 'troco_para só se aplica a pagamento em dinheiro';
    return null;
  }
  if (dados.troco_para == null) return 'troco_para é obrigatório para pagamento em dinheiro';
  if (dados.troco_para < total) return 'troco_para deve ser maior ou igual ao total do pedido';
  return null;
}

function idValido(req, res) {
  const id = Number(req.params.id);
  if (!Number.isInteger(id) || id <= 0) {
    res.status(400).json({ erro: 'id inválido' });
    return null;
  }
  return id;
}

app.get('/saude', (req, res) => res.json({ ok: true }));

app.use('/pedidos', exigirChave);

app.get('/pedidos', async (req, res) => {
  try {
    const [rows] = await pool.query('SELECT * FROM pedidos ORDER BY id DESC LIMIT 500');
    res.json(formatarDadosPedidos(rows));
  } catch (erro) {
    console.error('Erro ao buscar pedidos:', erro.message);
    res.status(500).json({ erro: 'Erro ao buscar pedidos' });
  }
});

app.post('/pedidos', async (req, res) => {
  const chatId = Number(req.body?.chat_id);
  if (!Number.isInteger(chatId) || chatId === 0) {
    return res.status(400).json({ erro: 'chat_id inteiro é obrigatório' });
  }
  const { dados, erros } = validarPedido(req.body);
  if (erros.length) return res.status(400).json({ erro: erros.join('; ') });
  const total = calcularTotal(dados);
  const erroPagamento = validarPagamento(dados, total);
  if (erroPagamento) return res.status(400).json({ erro: erroPagamento });
  try {
    const [resultado] = await pool.query(
      `INSERT INTO pedidos
         (chat_id, nome_usuario, item, itens, tamanho, quantidade, bebida, endereco,
          pagamento, troco_para, taxa_entrega, total, tempo_entrega_min, status, confirmado)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      [chatId, dados.nome_usuario, dados.item, JSON.stringify(dados.itens), dados.tamanho, dados.quantidade,
       dados.bebida, dados.endereco, dados.pagamento, dados.troco_para ?? null,
       TAXA_ENTREGA, total, dados.tempo_entrega_min, dados.status || 'recebido', dados.confirmado ?? 1],
    );
    return res.status(201).json({
      id: resultado.insertId,
      numero: resultado.insertId,
      frete: TAXA_ENTREGA,
      total,
      tempo_entrega_min: dados.tempo_entrega_min,
      status: dados.status || 'recebido',
      mensagem: 'Pedido adicionado com sucesso',
    });
  } catch (erro) {
    console.error('Erro ao adicionar pedido:', erro.message);
    return res.status(500).json({ erro: 'Erro ao adicionar pedido' });
  }
});

app.put('/pedidos/:id', async (req, res) => {
  const id = idValido(req, res);
  if (id === null) return;
  const { dados, erros } = validarPedido(req.body, { parcial: true });
  if (erros.length) return res.status(400).json({ erro: erros.join('; ') });
  if (!Object.keys(dados).length) {
    return res.status(400).json({ erro: 'Nenhum campo para atualizar' });
  }
  try {
    const [rows] = await pool.query('SELECT * FROM pedidos WHERE id = ?', [id]);
    if (!rows.length) return res.status(404).json({ erro: 'Pedido não encontrado' });
    const atual = rows[0];
    // Mescla com o pedido atual para recalcular total e validar o pagamento.
    const itensAtuais = typeof atual.itens === 'string'
      ? JSON.parse(atual.itens) : atual.itens;
    const mesclado = {
      itens: dados.itens ?? itensAtuais ?? undefined,
      item: dados.item ?? atual.item,
      tamanho: dados.tamanho ?? atual.tamanho ?? 'M',
      quantidade: dados.quantidade ?? Number(atual.quantidade || 1),
      bebida: 'bebida' in dados ? dados.bebida : atual.bebida,
      pagamento: dados.pagamento ?? atual.pagamento ?? 'pix',
      troco_para: 'troco_para' in dados ? dados.troco_para
        : (atual.troco_para == null ? null : Number(atual.troco_para)),
    };
    if (mesclado.pagamento !== 'dinheiro' && !('troco_para' in dados)) {
      mesclado.troco_para = null;
      dados.troco_para = null;
    }
    const total = calcularTotal(mesclado);
    const erroPagamento = validarPagamento(mesclado, total);
    if (erroPagamento) return res.status(400).json({ erro: erroPagamento });
    if (dados.itens) dados.itens = JSON.stringify(dados.itens);
    dados.taxa_entrega = TAXA_ENTREGA;
    dados.total = total;
    const campos = Object.keys(dados);
    const sql = `UPDATE pedidos SET ${campos.map((c) => `${c} = ?`).join(', ')} WHERE id = ?`;
    const [resultado] = await pool.query(sql, [...campos.map((c) => dados[c]), id]);
    if (!resultado.affectedRows) return res.status(404).json({ erro: 'Pedido não encontrado' });
    return res.json({ mensagem: 'Pedido editado com sucesso', frete: TAXA_ENTREGA, total,
      tempo_entrega_min: dados.tempo_entrega_min ?? Number(atual.tempo_entrega_min ?? TEMPO_ENTREGA_PADRAO),
      status: dados.status ?? atual.status ?? 'recebido' });
  } catch (erro) {
    console.error('Erro ao editar pedido:', erro.message);
    return res.status(500).json({ erro: 'Erro ao editar pedido' });
  }
});

app.delete('/pedidos/:id', async (req, res) => {
  const id = idValido(req, res);
  if (id === null) return;
  try {
    const [resultado] = await pool.query('DELETE FROM pedidos WHERE id = ?', [id]);
    if (!resultado.affectedRows) return res.status(404).json({ erro: 'Pedido não encontrado' });
    return res.json({ mensagem: 'Pedido deletado com sucesso' });
  } catch (erro) {
    console.error('Erro ao deletar pedido:', erro.message);
    return res.status(500).json({ erro: 'Erro ao deletar pedido' });
  }
});

app.use((req, res) => res.status(404).json({ erro: 'Rota não encontrada' }));

if (require.main === module) {
  if (!process.env.API_KEY) {
    console.error('Defina API_KEY no .env antes de iniciar a API.');
    process.exit(1);
  }
  app.listen(port, () => console.log(`Servidor rodando em http://localhost:${port}`));
}

module.exports = app;
module.exports.validarPedido = validarPedido;
module.exports.validarPagamento = validarPagamento;
