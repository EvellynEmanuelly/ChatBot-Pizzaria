CREATE DATABASE IF NOT EXISTS bot CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE bot;

CREATE TABLE IF NOT EXISTS pedidos (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  chat_id BIGINT NOT NULL,
  nome_usuario VARCHAR(100) NOT NULL,
  item INT NOT NULL,
  endereco VARCHAR(255) NULL,
  hora_enviada DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  confirmado TINYINT(1) NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  INDEX idx_pedidos_chat_id (chat_id)
) ENGINE=InnoDB;

-- Se a tabela já existia sem a coluna de endereço:
-- ALTER TABLE pedidos ADD COLUMN endereco VARCHAR(255) NULL AFTER item;
