-- Day 20: limit how many accounts one IP address can create in a short time.
-- Only the IP address and the time are stored, not which account was created.
USE checkout_sentinels;

CREATE TABLE IF NOT EXISTS registrations (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    ip_address VARCHAR(45) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_registrations_ip_time (ip_address, created_at)
);
