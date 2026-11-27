-- Run the entire script in banking_concurrency on a single console.
-- Assumes freshly initialized banking_lab. All test changes are rolled back.
BEGIN;
DO $$
DECLARE
    v_status text;
BEGIN
    IF current_database() <> 'banking_concurrency' THEN
        RAISE EXCEPTION 'Wrong database';
    END IF;
    IF (SELECT count(*) FROM banking_lab.transfers) <> 0
       OR (SELECT count(*) FROM banking_lab.accounts) <> 3
       OR (SELECT sum(balance) FROM banking_lab.accounts) <> 2000
       OR EXISTS (SELECT 1 FROM banking_lab.accounts WHERE balance<>initial_balance) THEN
        RAISE EXCEPTION 'Tests require a fresh baseline';
    END IF;

    v_status := banking_lab.transfer('TEST-001',1,2,100.00);
    IF v_status <> 'applied'
       OR (SELECT balance FROM banking_lab.accounts WHERE account_id=1) <> 900
       OR (SELECT balance FROM banking_lab.accounts WHERE account_id=2) <> 600 THEN
        RAISE EXCEPTION 'FAIL: basic transfer';
    END IF;
    RAISE NOTICE 'PASS 1: basic transfer';

    v_status := banking_lab.transfer('TEST-001',1,2,100.00);
    IF v_status <> 'already_processed'
       OR (SELECT balance FROM banking_lab.accounts WHERE account_id=1) <> 900
       OR (SELECT balance FROM banking_lab.accounts WHERE account_id=2) <> 600
       OR (SELECT count(*) FROM banking_lab.transfers) <> 1 THEN
        RAISE EXCEPTION 'FAIL: idempotent duplicate';
    END IF;
    RAISE NOTICE 'PASS 2: duplicate request did not move money';

    BEGIN
        PERFORM banking_lab.transfer('TEST-001',1,2,101.00);
        RAISE EXCEPTION 'FAIL: conflicting payload accepted';
    EXCEPTION WHEN invalid_parameter_value THEN
        IF SQLERRM <> 'Request ID reused with different payload' THEN RAISE; END IF;
    END;
    RAISE NOTICE 'PASS 3: reused request ID with different payload rejected';

    BEGIN
        PERFORM banking_lab.transfer('TEST-002',2,3,1000.00);
        RAISE EXCEPTION 'FAIL: overdraft accepted' USING ERRCODE='P0002';
    EXCEPTION WHEN SQLSTATE 'P0001' THEN
        IF SQLERRM <> 'Insufficient funds' THEN RAISE; END IF;
    END;
    IF EXISTS (SELECT 1 FROM banking_lab.transfers WHERE request_id='TEST-002')
       OR (SELECT balance FROM banking_lab.accounts WHERE account_id=2) <> 600
       OR (SELECT balance FROM banking_lab.accounts WHERE account_id=3) <> 500 THEN
        RAISE EXCEPTION 'FAIL: rejected request changed state';
    END IF;
    RAISE NOTICE 'PASS 4: insufficient funds rejected; no partial ledger entry';

    BEGIN
        PERFORM banking_lab.transfer('TEST-003',1,1,10.00);
        RAISE EXCEPTION 'FAIL: self-transfer accepted';
    EXCEPTION WHEN invalid_parameter_value THEN
        IF SQLERRM <> 'Invalid transfer request' THEN RAISE; END IF;
    END;
    RAISE NOTICE 'PASS 5: self-transfer rejected';

    BEGIN
        UPDATE banking_lab.accounts SET balance=-1 WHERE account_id=1;
        RAISE EXCEPTION 'FAIL: negative balance accepted';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;
    RAISE NOTICE 'PASS 6: CHECK blocks negative balance';

    IF (SELECT sum(balance) FROM banking_lab.accounts) <> 2000
       OR EXISTS (SELECT 1 FROM banking_lab.accounts WHERE balance<0)
       OR (SELECT count(*) FROM banking_lab.transfers) <> 1
       OR (SELECT balance FROM banking_lab.accounts WHERE account_id=1) <> 900
       OR (SELECT balance FROM banking_lab.accounts WHERE account_id=2) <> 600
       OR (SELECT balance FROM banking_lab.accounts WHERE account_id=3) <> 500 THEN
        RAISE EXCEPTION 'FAIL: invariant validation';
    END IF;
    RAISE NOTICE 'PASS 7: conservation, nonnegative balances, exact ledger count';
END $$;

SELECT * FROM banking_lab.accounts ORDER BY account_id;
SELECT * FROM banking_lab.transfers ORDER BY request_id;
ROLLBACK;

-- Verify rollback restored the original lab state.
SELECT account_id,initial_balance,balance FROM banking_lab.accounts ORDER BY account_id;
SELECT count(*) AS ledger_after_rollback FROM banking_lab.transfers;

