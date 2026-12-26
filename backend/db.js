const mysql = require('mysql2/promise');
const { carregarEnv } = require('./env');

carregarEnv();

// Pool de conexões; credenciais somente por variáveis de ambiente.
const pool = mysql.createPool({
  host: process.env.DB_HOST || '127.0.0.1',
  port: Number(process.env.DB_PORT || 3306),
  user: process.env.DB_USER || '',
  password: process.env.DB_PASSWORD || '',
  database: process.env.DB_NAME || 'bot',
  waitForConnections: true,
  connectionLimit: 10,
  connectTimeout: 10000,
});

module.exports = pool;
