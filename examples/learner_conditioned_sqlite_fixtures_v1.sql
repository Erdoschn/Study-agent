-- SQLite 3 fixtures. Run: sqlite3 :memory: < this_file.sql
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS orders;
CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, customer_name TEXT NOT NULL);
CREATE TABLE orders (
  order_id INTEGER PRIMARY KEY,
  customer_id INTEGER NOT NULL,
  status TEXT NOT NULL,
  FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);
INSERT INTO customers VALUES (1, 'Ada'), (2, 'Grace'), (3, 'Linus');
INSERT INTO orders VALUES (101, 1, 'paid'), (102, 1, 'pending'), (103, 2, 'pending');

-- Q1 INNER JOIN: Ada/101/paid; Ada/102/pending; Grace/103/pending.
SELECT c.customer_name, o.order_id, o.status
FROM customers c INNER JOIN orders o ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;

-- Q2 LEFT JOIN: same three rows plus Linus/NULL/NULL.
SELECT c.customer_name, o.order_id, o.status
FROM customers c LEFT JOIN orders o ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;

-- Q3 WHERE predicate rejects Ada's and Grace's pending matches and Linus's NULL-extended row; result Ada/101/paid only.
SELECT c.customer_name, o.order_id, o.status
FROM customers c LEFT JOIN orders o ON o.customer_id = c.customer_id
WHERE o.status = 'paid'
ORDER BY c.customer_id, o.order_id;

-- Q4 predicate in ON preserves all customers; Grace and Linus are NULL-extended.
SELECT c.customer_name, o.order_id, o.status
FROM customers c LEFT JOIN orders o
  ON o.customer_id = c.customer_id AND o.status = 'paid'
ORDER BY c.customer_id, o.order_id;
