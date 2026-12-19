-- Day 3: products can have an image.
-- Only the random file name is stored; the file itself lives in static/uploads/products/.
USE checkout_sentinels;

ALTER TABLE products
    ADD COLUMN image_filename VARCHAR(64) NULL AFTER stock;
