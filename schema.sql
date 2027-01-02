-- Checkout Sentinels database schema (MySQL)
-- Run:  mysql -u root -p < schema.sql

CREATE DATABASE IF NOT EXISTS checkout_sentinels
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE checkout_sentinels;

-- Users: passwords are stored only as hashes, never as plain text
CREATE TABLE IF NOT EXISTS users (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    username      VARCHAR(30)  NOT NULL UNIQUE,
    email         VARCHAR(120) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role          ENUM('customer', 'admin') NOT NULL DEFAULT 'customer',
    is_locked     BOOLEAN NOT NULL DEFAULT FALSE,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Product categories (managed in the admin panel)
CREATE TABLE IF NOT EXISTS categories (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(40)  NOT NULL UNIQUE,
    description VARCHAR(120) NOT NULL DEFAULT ''
);

-- Products sold in the shop
CREATE TABLE IF NOT EXISTS products (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100)  NOT NULL,
    description TEXT,
    category_id INT NULL,
    price       DECIMAL(10,2) NOT NULL CHECK (price >= 0),
    sale_price  DECIMAL(10,2) NULL,           -- only charged while a sale is running
    stock       INT NOT NULL DEFAULT 0 CHECK (stock >= 0),
    image_filename VARCHAR(64) NULL,          -- random name of the uploaded image (NULL = placeholder)
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_products_category FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL
);

-- Sale events shown on the homepage. Sale prices apply between starts_at and ends_at
CREATE TABLE IF NOT EXISTS sales (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    title      VARCHAR(60)  NOT NULL,
    tagline    VARCHAR(160) NOT NULL DEFAULT '',
    starts_at  DATETIME NOT NULL,
    ends_at    DATETIME NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CHECK (ends_at > starts_at)
);

-- Coupon codes that admins create. A code takes a percentage or a fixed amount off an order
CREATE TABLE IF NOT EXISTS coupons (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    code           VARCHAR(20) NOT NULL UNIQUE,      -- always saved in capital letters
    discount_type  ENUM('percent', 'fixed') NOT NULL,
    discount_value DECIMAL(10,2) NOT NULL,           -- percent off, or NPR off
    min_order      DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (min_order >= 0),
    expires_at     DATETIME NOT NULL,
    is_active      BOOLEAN NOT NULL DEFAULT TRUE,    -- lets an admin switch a code off without deleting it
    created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CHECK (discount_value > 0 AND (discount_type = 'fixed' OR discount_value <= 90))
);

-- Orders placed at checkout
CREATE TABLE IF NOT EXISTS orders (
    id               INT AUTO_INCREMENT PRIMARY KEY,
    user_id          INT NOT NULL,
    full_name        VARCHAR(100) NOT NULL,
    phone            VARCHAR(15)  NOT NULL,
    shipping_address VARCHAR(255) NOT NULL,
    payment_method   ENUM('cod', 'esewa', 'khalti') NOT NULL,
    total            DECIMAL(10,2) NOT NULL,
    status           ENUM('pending', 'flagged', 'shipped', 'cancelled') NOT NULL DEFAULT 'pending',
    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS order_items (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    order_id   INT NOT NULL,
    product_id INT NULL,
    product_name VARCHAR(100) NOT NULL,
    quantity   INT NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(10,2) NOT NULL,
    FOREIGN KEY (order_id)   REFERENCES orders(id)   ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL
);

-- Every login attempt is recorded so the Sentinel can spot brute-force attacks
CREATE TABLE IF NOT EXISTS login_attempts (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    username   VARCHAR(30) NOT NULL,
    ip_address VARCHAR(45) NOT NULL,
    success    BOOLEAN NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_attempts_user_time (username, created_at),
    INDEX idx_attempts_ip_time (ip_address, created_at)
);

-- Every new account is counted per IP address so bots cannot create lots of accounts.
-- Kept apart from users, so deleting an account does not reset the count
CREATE TABLE IF NOT EXISTS registrations (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    ip_address VARCHAR(45) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_registrations_ip_time (ip_address, created_at)
);

-- Password reset links. Only a hash of each token is stored, never the token itself
CREATE TABLE IF NOT EXISTS password_resets (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    user_id    INT NOT NULL,
    token_hash CHAR(64) NOT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    used_at    DATETIME NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_resets_user_time (user_id, created_at)
);

-- Security alerts raised by the Sentinel (or added by an admin)
CREATE TABLE IF NOT EXISTS security_alerts (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    alert_type  ENUM('brute_force', 'password_spray', 'large_order', 'order_burst', 'access_denied', 'manual') NOT NULL,
    severity    ENUM('low', 'medium', 'high') NOT NULL DEFAULT 'medium',
    description VARCHAR(255) NOT NULL,
    user_id     INT NULL,
    order_id    INT NULL,
    ip_address  VARCHAR(45),
    status      ENUM('open', 'resolved') NOT NULL DEFAULT 'open',
    admin_notes TEXT,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)  REFERENCES users(id)  ON DELETE SET NULL,
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE SET NULL
);

-- Messages sent from the contact page
CREATE TABLE IF NOT EXISTS contact_messages (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    name       VARCHAR(100) NOT NULL,
    email      VARCHAR(120) NOT NULL,
    message    TEXT NOT NULL,
    status     ENUM('new', 'done') NOT NULL DEFAULT 'new',
    ip_address VARCHAR(45),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Audit log: every change an admin makes (who, what, when, from which IP)
CREATE TABLE IF NOT EXISTS admin_audit_log (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    admin_id       INT NULL,
    admin_username VARCHAR(30) NOT NULL,          -- copied so the record survives the account being deleted
    action         VARCHAR(30) NOT NULL,
    target_type    VARCHAR(20) NOT NULL,
    target_id      INT NULL,
    details        VARCHAR(255) NOT NULL DEFAULT '',
    ip_address     VARCHAR(45),
    created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (admin_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_audit_time (created_at)
);

-- Sample categories and products (their pictures are in static/img/products/sample)
INSERT INTO categories (id, name, description) VALUES
(1, 'Laptop', 'Keep your screen, camera and laptop to yourself.'),
(2, 'Phone and wallet', 'Block signals, skimmers and risky chargers.'),
(3, 'Logins and files', 'Lock accounts and drives with real hardware.');

INSERT INTO products (name, description, category_id, price, sale_price, stock, image_filename) VALUES
('USB Security Key', 'Hardware key for two-factor authentication.', 3, 4500.00, 3600.00, 25, 'sample/usb-security-key.webp'),
('Privacy Screen Filter', 'Stops people next to you reading your laptop screen.', 1, 2200.00, 1650.00, 40, 'sample/privacy-screen-filter.webp'),
('Webcam Cover (3 pack)', 'Slide covers for laptop and phone cameras.', 1, 350.00, 245.00, 200, 'sample/webcam-cover.webp'),
('Encrypted USB Drive 32GB', 'AES-256 hardware-encrypted flash drive with keypad.', 3, 9800.00, 7350.00, 10, 'sample/encrypted-usb-drive.webp'),
('Faraday Phone Pouch', 'Blocks signals to your phone and car key.', 2, 1500.00, 900.00, 60, 'sample/faraday-phone-pouch.webp'),
('Laptop Cable Lock', 'Four-digit combination lock with a coated steel cable.', 1, 2800.00, 2100.00, 30, 'sample/laptop-cable-lock.webp'),
('RFID Card Holder', 'Slim metal holder that blocks contactless card readers.', 2, 1200.00, NULL, 50, 'sample/rfid-card-holder.webp'),
('USB Data Blocker (2 pack)', 'Charge from any public USB port without sharing data.', 2, 950.00, NULL, 80, 'sample/usb-data-blocker.webp');

-- A sample sale that runs for 10 days from today
INSERT INTO sales (title, tagline, starts_at, ends_at) VALUES
('Year-End Sale', 'Security keys, locked drives and privacy gear at sale prices until the timer runs out.',
 NOW(), NOW() + INTERVAL 10 DAY);
