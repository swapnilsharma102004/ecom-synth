-- 1) Full order details (columns: order_id, order_date, customer_id, name, product_id,
--    title, quantity, unit_price, line_total)
SELECT
    o.order_id,
    o.order_date,
    c.customer_id,
    c.name,
    p.product_id,
    p.title,
    oi.quantity,
    oi.unit_price,
    (oi.quantity * oi.unit_price) AS line_total
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
JOIN order_items oi ON o.order_id = oi.order_id
JOIN products p ON oi.product_id = p.product_id
ORDER BY o.order_date DESC
LIMIT 100;

-- 2) Top 10 customers by total spend (columns: customer_id, name, total_spend)
SELECT
    c.customer_id,
    c.name,
    SUM(oi.quantity * oi.unit_price) AS total_spend
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
JOIN order_items oi ON o.order_id = oi.order_id
GROUP BY c.customer_id, c.name
ORDER BY total_spend DESC
LIMIT 10;

-- 3) Product rating & sales (columns: product_id, title, avg_rating,
--    total_units_sold, revenue)
SELECT
    p.product_id,
    p.title,
    AVG(r.rating) AS avg_rating,
    SUM(oi.quantity) AS total_units_sold,
    SUM(oi.quantity * oi.unit_price) AS revenue
FROM products p
LEFT JOIN reviews r ON p.product_id = r.product_id
LEFT JOIN order_items oi ON p.product_id = oi.product_id
GROUP BY p.product_id, p.title
ORDER BY revenue DESC
LIMIT 20;

