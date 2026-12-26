const fs = require('fs');
const path = require('path');

// Lê o .env da raiz do repositório (sem sobrescrever o ambiente).
function carregarEnv() {
  const caminho = path.join(__dirname, '..', '.env');
  let conteudo;
  try {
    conteudo = fs.readFileSync(caminho, 'utf-8');
  } catch {
    return;
  }
  for (const linhaBruta of conteudo.split(/\r?\n/)) {
    const linha = linhaBruta.trim();
    if (!linha || linha.startsWith('#') || !linha.includes('=')) continue;
    const indice = linha.indexOf('=');
    const chave = linha.slice(0, indice).trim();
    const valor = linha.slice(indice + 1).trim().replace(/^["']|["']$/g, '');
    if (!(chave in process.env)) process.env[chave] = valor;
  }
}

module.exports = { carregarEnv };
