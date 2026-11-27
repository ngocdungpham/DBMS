-- Load schema_full.sql once in a new database before running this file.
BEGIN;
INSERT INTO full11.accounts (id, opening_balance, balance)
VALUES (1, 150000, 150000), (2, 0, 0), (3, 0, 0);

SELECT full11.move(3, '10000000-0000-0000-0000-000000000001', 1, 2, 60000);
SELECT full11.move(3, '10000000-0000-0000-0000-000000000001', 1, 2, 60000);
SELECT full11.move(3, '10000000-0000-0000-0000-000000000002', 1, 3, 30000);
COMMIT;

SELECT * FROM full11.accounts ORDER BY id;
SELECT * FROM full11.transfers ORDER BY request_id;
SELECT * FROM full11.ledger_entries ORDER BY request_id, side;
SELECT * FROM full11.audit;
