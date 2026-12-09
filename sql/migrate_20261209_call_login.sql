-- login PIN by phone call (09.12.2026): a whitelisted number calls the dus.net bot on heissa
-- (+4980424967 / +4980422835), heissa asks public/call_grant.php for a fresh 4-digit PIN,
-- the bot reads username + PIN to the caller, who logs in with them. The IP is only logged.
CREATE TABLE IF NOT EXISTS call_login_whitelist (
  id INT AUTO_INCREMENT PRIMARY KEY,
  phone VARCHAR(20) NOT NULL UNIQUE,      -- E.164, e.g. +4917600000000
  username VARCHAR(60) NOT NULL,          -- app_user.username the PIN is for
  note VARCHAR(255) NULL,
  active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS call_login_pin (
  id INT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(60) NOT NULL,
  pin_hash VARCHAR(255) NOT NULL,         -- password_hash of the 4-digit PIN
  phone VARCHAR(20) NOT NULL,             -- caller that received it
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  tries TINYINT NOT NULL DEFAULT 0,       -- wrong entries; invalid after 3
  used_at DATETIME NULL,
  used_ip VARCHAR(45) NULL,               -- logged only, not used for authentication
  KEY (username, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

DROP TABLE IF EXISTS call_login_request;   -- first draft (IP-bound grant), replaced by the PIN

-- whitelist entries are added on the server only (phone numbers stay out of the public repo):
-- INSERT INTO call_login_whitelist (phone, username, note) VALUES ('+49...', 'user', '...');
