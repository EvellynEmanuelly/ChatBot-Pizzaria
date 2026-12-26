const crypto = require('crypto');
const express = require('express');
const cors = require('cors');
const { carregarEnv } = require('./env');
const pool = require('./db');
const { formatarDadosPedidos, itemValido } = require('./utils/PedidoUtils');

carregarEnv();

const app = express();
const port = Number(process.env.PORT || 3000);

// CORS restrito à origem configurada (padrão: apenas localhost).
app.use(cors({ origin: process.env.CORS_ORIGIN || 'http://localhost:3000' }));
app.use(express.json({ limit: '16kb' }));

// Autenticação básica por chave: header x-api-key igual a API_KEY do .env.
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

function validarPedido(corpo, { parcial = false } = {}) {
  const erros = [];
  const dados = {};
  const tem = (campo) => corpo && Object.prototype.hasOwnProperty.call(corpo, campo);

  if (!parcial || tem('nome_usuario')) {
    const nome = typeof corpo?.nome_usuario === 'string' ? corpo.nome_usuario.trim() : '';
    if (!nome || nome.length > 100) erros.push('nome_usuario é obrigatório (até 100 caracteres)');
    else dados.nome_usuario = nome;
  }
  if (!parcial || tem('item')) {
    const item = Number(corpo?.item);
    if (!itemValido(item)) erros.push('item deve ser um código válido do cardápio');
    else dados.item = item;
  }
  if (tem('endereco')) {
    if (corpo.endereco !== null && typeof corpo.endereco !== 'string') {
      erros.push('endereco deve ser texto');
    } else if (typeof corpo.endereco === 'string' && corpo.endereco.length > 255) {
      erros.push('endereco deve ter até 255 caracteres');
    } else {
      dados.endereco = corpo.endereco?.trim() || null;
    }
  }
  if (tem('confirmado')) {
    if (typeof corpo.confirmado !== 'boolean' && ![0, 1].includes(corpo.confirmado)) {
      erros.push('confirmado deve ser verdadeiro ou falso');
    } else {
      dados.confirmado = corpo.confirmado ? 1 : 0;
    }
  }
  return { dados, erros };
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
  try {
    const [resultado] = await pool.query(
      'INSERT INTO pedidos (chat_id, nome_usuario, item, endereco, confirmado) VALUES (?, ?, ?, ?, ?)',
      [chatId, dados.nome_usuario, dados.item, dados.endereco ?? null, dados.confirmado ?? 1],
    );
    return res.status(201).json({ id: resultado.insertId, mensagem: 'Pedido adicionado com sucesso' });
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
  const campos = Object.keys(dados);
  const sql = `UPDATE pedidos SET ${campos.map((c) => `${c} = ?`).join(', ')} WHERE id = ?`;
  try {
    const [resultado] = await pool.query(sql, [...campos.map((c) => dados[c]), id]);
    if (!resultado.affectedRows) return res.status(404).json({ erro: 'Pedido não encontrado' });
    return res.json({ mensagem: 'Pedido editado com sucesso' });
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
