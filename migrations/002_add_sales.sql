-- Sale events: a sales table, a sale price on products, and pictures for the sample products.
-- Run this once if your database was created before this update.
USE checkout_sentinels;

ALTER TABLE products
    ADD COLUMN sale_price DECIMAL(10,2) NULL AFTER price;

CREATE TABLE IF NOT EXISTS sales (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    title      VARCHAR(60)  NOT NULL,
    tagline    VARCHAR(160) NOT NULL DEFAULT '',
    starts_at  DATETIME NOT NULL,
    ends_at    DATETIME NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CHECK (ends_at > starts_at)
);

INSERT INTO sales (title, tagline, starts_at, ends_at) VALUES
('Year-End Sale', 'Security keys, locked drives and privacy gear at their sale prices until the timer runs out.',
 NOW(), NOW() + INTERVAL 10 DAY);

-- Only the five sample products are touched, and only if they have no picture of their own
UPDATE products SET sale_price = 3600.00 WHERE name = 'USB Security Key' AND price = 4500.00;
UPDATE products SET sale_price = 1650.00 WHERE name = 'Privacy Screen Filter' AND price = 2200.00;
UPDATE products SET sale_price = 245.00  WHERE name = 'Webcam Cover (3 pack)' AND price = 350.00;
UPDATE products SET sale_price = 7350.00 WHERE name = 'Encrypted USB Drive 32GB' AND price = 9800.00;
UPDATE products SET sale_price = 900.00  WHERE name = 'Faraday Phone Pouch' AND price = 1500.00;

UPDATE products SET image_filename = 'sample/usb-security-key.webp' WHERE name = 'USB Security Key' AND image_filename IS NULL;
UPDATE products SET image_filename = 'sample/privacy-screen-filter.webp' WHERE name = 'Privacy Screen Filter' AND image_filename IS NULL;
UPDATE products SET image_filename = 'sample/webcam-cover.webp' WHERE name = 'Webcam Cover (3 pack)' AND image_filename IS NULL;
UPDATE products SET image_filename = 'sample/encrypted-usb-drive.webp' WHERE name = 'Encrypted USB Drive 32GB' AND image_filename IS NULL;
UPDATE products SET image_filename = 'sample/faraday-phone-pouch.webp' WHERE name = 'Faraday Phone Pouch' AND image_filename IS NULL;
