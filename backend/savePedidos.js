// Exporta os pedidos da API para pedidos-export.json (ignorado pelo Git,
// pois pode conter dados pessoais). Uso: node savePedidos.js
const fs = require('fs');
const path = require('path');
const { carregarEnv } = require('./env');

carregarEnv();

async function main() {
  const base = process.env.API_URL || `http://localhost:${process.env.PORT || 3000}`;
  const resposta = await fetch(`${base}/pedidos`, {
    headers: { 'x-api-key': process.env.API_KEY || '' },
    signal: AbortSignal.timeout(10000),
  });
  if (!resposta.ok) throw new Error(`API respondeu ${resposta.status}`);
  const pedidos = await resposta.json();
  const destino = path.join(__dirname, 'pedidos-export.json');
  fs.writeFileSync(destino, JSON.stringify(pedidos, null, 2), 'utf-8');
  console.log(`Pedidos salvos em ${destino} (não commite este arquivo).`);
}

main().catch((erro) => {
  console.error('Erro ao exportar pedidos:', erro.message);
  process.exit(1);
});
