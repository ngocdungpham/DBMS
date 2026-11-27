-- Run in banking_concurrency only. Refuses to overwrite an existing lab.
BEGIN;
DO $$
BEGIN
    IF current_database() <> 'banking_concurrency' THEN
        RAISE EXCEPTION 'Open a query console for banking_concurrency';
    END IF;
END $$;

CREATE SCHEMA banking_lab;

CREATE TABLE banking_lab.accounts (
    account_id bigint PRIMARY KEY,
    account_name text NOT NULL,
    initial_balance numeric(20,2) NOT NULL CHECK (initial_balance >= 0),
    balance numeric(20,2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO banking_lab.accounts VALUES
    (1, 'Alice', 1000.00, 1000.00),
    (2, 'Bob',    500.00,  500.00),
    (3, 'Carol',  500.00,  500.00);

CREATE TABLE banking_lab.transfers (
    request_id text PRIMARY KEY CHECK (btrim(request_id) <> ''),
    sender_id bigint NOT NULL REFERENCES banking_lab.accounts(account_id),
    receiver_id bigint NOT NULL REFERENCES banking_lab.accounts(account_id),
    amount numeric(20,2) NOT NULL CHECK (amount > 0 AND amount <> 'NaN'::numeric),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (sender_id <> receiver_id)
);

CREATE FUNCTION banking_lab.transfer(
    p_request_id text, p_sender bigint, p_receiver bigint, p_amount numeric
) RETURNS text LANGUAGE plpgsql VOLATILE AS $$
DECLARE
    v_locked integer;
    v_inserted text;
    v_existing banking_lab.transfers%ROWTYPE;
    v_balance numeric;
BEGIN
    IF p_request_id IS NULL OR btrim(p_request_id) = ''
       OR p_sender IS NULL OR p_receiver IS NULL OR p_sender = p_receiver
       OR p_amount IS NULL OR p_amount::text IN ('NaN','Infinity','-Infinity')
       OR p_amount <= 0 OR p_amount <> round(p_amount,2) THEN
        RAISE EXCEPTION 'Invalid transfer request' USING ERRCODE='22023';
    END IF;

    -- Acquire both row locks in ascending ID order to avoid inverted lock order.
    PERFORM account_id
    FROM banking_lab.accounts
    WHERE account_id IN (p_sender, p_receiver)
    ORDER BY account_id
    FOR NO KEY UPDATE;
    GET DIAGNOSTICS v_locked = ROW_COUNT;

    IF v_locked <> 2 THEN
        RAISE EXCEPTION 'Account not found' USING ERRCODE='22023';
    END IF;

    -- A unique request ID is the idempotency guard.
    INSERT INTO banking_lab.transfers(request_id,sender_id,receiver_id,amount)
    VALUES (p_request_id,p_sender,p_receiver,p_amount)
    ON CONFLICT (request_id) DO NOTHING
    RETURNING request_id INTO v_inserted;

    IF v_inserted IS NULL THEN
        SELECT * INTO STRICT v_existing
        FROM banking_lab.transfers WHERE request_id=p_request_id;
        IF (v_existing.sender_id,v_existing.receiver_id,v_existing.amount)
           IS DISTINCT FROM (p_sender,p_receiver,p_amount) THEN
            RAISE EXCEPTION 'Request ID reused with different payload'
                USING ERRCODE='22023';
        END IF;
        RETURN 'already_processed';
    END IF;

    SELECT balance INTO STRICT v_balance
    FROM banking_lab.accounts WHERE account_id=p_sender;
    IF v_balance < p_amount THEN
        -- The exception rolls back this function call, including the ledger insert.
        RAISE EXCEPTION 'Insufficient funds' USING ERRCODE='P0001';
    END IF;

    UPDATE banking_lab.accounts SET balance=balance-p_amount
    WHERE account_id=p_sender;
    UPDATE banking_lab.accounts SET balance=balance+p_amount
    WHERE account_id=p_receiver;
    RETURN 'applied';
END $$;

COMMENT ON FUNCTION banking_lab.transfer(text,bigint,bigint,numeric) IS
'Apply debit, credit, and unique ledger entry atomically in caller transaction. Commit is controlled by caller.';
COMMIT;

SELECT * FROM banking_lab.accounts ORDER BY account_id;

