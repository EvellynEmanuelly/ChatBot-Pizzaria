CREATE DATABASE IF NOT EXISTS bot CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE bot;

-- Pedido completo (v2.1.0): sabor, tamanho, quantidade, bebida opcional,
-- endereço, pagamento (pix/cartao/dinheiro + troco), frete (taxa_entrega),
-- total, tempo de entrega estimado (min) e status.
-- Preços e taxa vêm do cardapio.json; o total é calculado no servidor/bot.
CREATE TABLE IF NOT EXISTS pedidos (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  chat_id BIGINT NOT NULL,
  nome_usuario VARCHAR(100) NOT NULL,
  item INT NOT NULL,
  itens JSON NULL,
  tamanho ENUM('P', 'M', 'G') NOT NULL DEFAULT 'M',
  quantidade INT UNSIGNED NOT NULL DEFAULT 1,
  bebida INT NULL,
  endereco VARCHAR(255) NULL,
  pagamento ENUM('pix', 'cartao', 'dinheiro') NOT NULL DEFAULT 'pix',
  troco_para DECIMAL(10, 2) NULL,
  taxa_entrega DECIMAL(10, 2) NOT NULL DEFAULT 7.00,
  total DECIMAL(10, 2) NULL,
  tempo_entrega_min INT UNSIGNED NOT NULL DEFAULT 45,
  status ENUM('recebido', 'preparando', 'saiu_para_entrega', 'entregue')
    NOT NULL DEFAULT 'recebido',
  hora_enviada DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  confirmado TINYINT(1) NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  INDEX idx_pedidos_chat_id (chat_id),
  INDEX idx_pedidos_status (status)
) ENGINE=InnoDB;

-- Migração de uma tabela v1.x já existente (rode uma vez, se for o seu caso):
-- ALTER TABLE pedidos
--   ADD COLUMN itens JSON NULL AFTER item,
--   ADD COLUMN tamanho ENUM('P','M','G') NOT NULL DEFAULT 'M' AFTER item,
--   ADD COLUMN quantidade INT UNSIGNED NOT NULL DEFAULT 1 AFTER tamanho,
--   ADD COLUMN bebida INT NULL AFTER quantidade,
--   ADD COLUMN pagamento ENUM('pix','cartao','dinheiro') NOT NULL DEFAULT 'pix' AFTER endereco,
--   ADD COLUMN troco_para DECIMAL(10,2) NULL AFTER pagamento,
--   ADD COLUMN taxa_entrega DECIMAL(10,2) NOT NULL DEFAULT 7.00 AFTER troco_para,
--   ADD COLUMN total DECIMAL(10,2) NULL AFTER taxa_entrega,
--   ADD COLUMN tempo_entrega_min INT UNSIGNED NOT NULL DEFAULT 45 AFTER total,
--   ADD COLUMN status ENUM('recebido','preparando','saiu_para_entrega','entregue')
--     NOT NULL DEFAULT 'recebido' AFTER total,
--   ADD INDEX idx_pedidos_status (status);
