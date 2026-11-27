\set ON_ERROR_STOP on

-- Run as cluster administrator in a new database named dbengineering_demo.
DO $$
BEGIN
    IF current_database() <> 'dbengineering_demo' THEN
        RAISE EXCEPTION 'Connect to the dedicated dbengineering_demo database';
    END IF;
END $$;

CREATE SCHEMA ch2_demo;
CREATE ROLE nhom11_demo_reader NOLOGIN;
CREATE TABLE ch2_demo.demo_account (
    id bigint PRIMARY KEY,
    balance bigint NOT NULL CHECK (balance >= 0)
);

INSERT INTO ch2_demo.demo_account VALUES (1, 150000), (2, 0), (3, 1000);
UPDATE ch2_demo.demo_account SET balance = 1500 WHERE id = 3 RETURNING *;
DELETE FROM ch2_demo.demo_account WHERE id = 3 RETURNING *;
SELECT * FROM ch2_demo.demo_account ORDER BY id;

BEGIN;
UPDATE ch2_demo.demo_account SET balance = 100000 WHERE id = 1;
UPDATE ch2_demo.demo_account SET balance = 50000 WHERE id = 2;
SELECT * FROM ch2_demo.demo_account ORDER BY id;
ROLLBACK;
SELECT * FROM ch2_demo.demo_account ORDER BY id;

GRANT USAGE ON SCHEMA ch2_demo TO nhom11_demo_reader;
GRANT SELECT ON ch2_demo.demo_account TO nhom11_demo_reader;
SET ROLE nhom11_demo_reader;
SELECT * FROM ch2_demo.demo_account ORDER BY id;
DO $$
BEGIN
    BEGIN
        UPDATE ch2_demo.demo_account SET balance = 0 WHERE id = 1;
        RAISE EXCEPTION 'Expected UPDATE to be rejected';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'Expected SQLSTATE 42501: UPDATE denied to read-only role';
    END;
END $$;
RESET ROLE;

SELECT COUNT(*) AS accounts, SUM(balance) AS total
FROM ch2_demo.demo_account;
