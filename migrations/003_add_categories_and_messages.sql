-- Product categories, messages from the contact page, and three more sample products.
-- Run this once if your database was created before this update (after 002_add_sales.sql).
USE checkout_sentinels;

CREATE TABLE IF NOT EXISTS categories (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(40)  NOT NULL UNIQUE,
    description VARCHAR(120) NOT NULL DEFAULT ''
);

ALTER TABLE products
    ADD COLUMN category_id INT NULL AFTER description,
    ADD CONSTRAINT fk_products_category FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL;

CREATE TABLE IF NOT EXISTS contact_messages (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    name       VARCHAR(100) NOT NULL,
    email      VARCHAR(120) NOT NULL,
    message    TEXT NOT NULL,
    status     ENUM('new', 'done') NOT NULL DEFAULT 'new',
    ip_address VARCHAR(45),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO categories (name, description) VALUES
('Laptop', 'Keep your screen, camera and laptop to yourself.'),
('Phone and wallet', 'Block signals, skimmers and risky chargers.'),
('Logins and files', 'Lock accounts and drives with real hardware.');

INSERT INTO products (name, description, price, sale_price, stock, image_filename)
SELECT 'Laptop Cable Lock', 'Four-digit combination lock with a coated steel cable.', 2800.00, 2100.00, 30, 'sample/laptop-cable-lock.webp'
FROM DUAL WHERE NOT EXISTS (SELECT 1 FROM products WHERE name = 'Laptop Cable Lock');
INSERT INTO products (name, description, price, sale_price, stock, image_filename)
SELECT 'RFID Card Holder', 'Slim metal holder that blocks contactless card readers.', 1200.00, NULL, 50, 'sample/rfid-card-holder.webp'
FROM DUAL WHERE NOT EXISTS (SELECT 1 FROM products WHERE name = 'RFID Card Holder');
INSERT INTO products (name, description, price, sale_price, stock, image_filename)
SELECT 'USB Data Blocker (2 pack)', 'Charge from any public USB port without sharing data.', 950.00, NULL, 80, 'sample/usb-data-blocker.webp'
FROM DUAL WHERE NOT EXISTS (SELECT 1 FROM products WHERE name = 'USB Data Blocker (2 pack)');

UPDATE products SET category_id = (SELECT id FROM categories WHERE name = 'Laptop')
WHERE name IN ('Privacy Screen Filter', 'Webcam Cover (3 pack)', 'Laptop Cable Lock');
UPDATE products SET category_id = (SELECT id FROM categories WHERE name = 'Phone and wallet')
WHERE name IN ('Faraday Phone Pouch', 'RFID Card Holder', 'USB Data Blocker (2 pack)');
UPDATE products SET category_id = (SELECT id FROM categories WHERE name = 'Logins and files')
WHERE name IN ('USB Security Key', 'Encrypted USB Drive 32GB');
