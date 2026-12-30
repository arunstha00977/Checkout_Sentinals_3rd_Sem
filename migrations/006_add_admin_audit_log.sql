-- Day 22: audit log that records every change an admin makes (who, what, when, from which IP).
-- The admin's username is copied into each row so the record survives the account being deleted.
USE checkout_sentinels;

CREATE TABLE IF NOT EXISTS admin_audit_log (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    admin_id       INT NULL,
    admin_username VARCHAR(30) NOT NULL,
    action         VARCHAR(30) NOT NULL,
    target_type    VARCHAR(20) NOT NULL,
    target_id      INT NULL,
    details        VARCHAR(255) NOT NULL DEFAULT '',
    ip_address     VARCHAR(45),
    created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (admin_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_audit_time (created_at)
);
