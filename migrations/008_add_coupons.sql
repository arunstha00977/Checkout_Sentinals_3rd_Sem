-- Day 31: coupon codes that admins can add, edit, switch off and delete.
USE checkout_sentinels;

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
