-- Password spraying rule: a new security alert type, and an index for counting failed logins per IP.
-- Run this once if your database was created before this update.
USE checkout_sentinels;

ALTER TABLE security_alerts
    MODIFY alert_type ENUM('brute_force', 'password_spray', 'large_order', 'order_burst', 'access_denied', 'manual') NOT NULL;

ALTER TABLE login_attempts
    ADD INDEX idx_attempts_ip_time (ip_address, created_at);
