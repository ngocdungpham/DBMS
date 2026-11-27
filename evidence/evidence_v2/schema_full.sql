-- Isolated research schema. Never run on a production database.
CREATE SCHEMA full11;
CREATE TABLE full11.accounts(id bigint PRIMARY KEY, opening_balance bigint NOT NULL CHECK(opening_balance>=0), balance bigint NOT NULL CHECK(balance>=0));
CREATE TABLE full11.request_keys(request_id uuid PRIMARY KEY, from_id bigint NOT NULL, to_id bigint NOT NULL, amount bigint NOT NULL CHECK(amount>0), CHECK(from_id<>to_id));
CREATE TABLE full11.transfers(request_id uuid PRIMARY KEY REFERENCES full11.request_keys, from_id bigint NOT NULL REFERENCES full11.accounts, to_id bigint NOT NULL REFERENCES full11.accounts, amount bigint NOT NULL CHECK(amount>0), CHECK(from_id<>to_id));
CREATE TABLE full11.ledger_entries(request_id uuid REFERENCES full11.transfers, side text NOT NULL CHECK(side IN ('debit','credit')), account_id bigint NOT NULL REFERENCES full11.accounts, delta bigint NOT NULL, PRIMARY KEY(request_id,side), CHECK((side='debit' AND delta<0) OR (side='credit' AND delta>0)));
CREATE FUNCTION full11.move(v int, rid uuid, src bigint, dst bigint, amt bigint, inject_failure boolean DEFAULT false) RETURNS text LANGUAGE plpgsql AS $$
DECLARE b bigint; got uuid; n int; r full11.request_keys%ROWTYPE;
BEGIN
 IF v NOT BETWEEN 1 AND 5 OR rid IS NULL OR src IS NULL OR dst IS NULL OR src=dst OR amt IS NULL OR amt<=0 THEN RAISE EXCEPTION 'invalid transfer' USING ERRCODE='22023'; END IF;
 INSERT INTO full11.request_keys VALUES(rid,src,dst,amt) ON CONFLICT DO NOTHING RETURNING request_id INTO got;
 IF got IS NULL THEN
   SELECT * INTO STRICT r FROM full11.request_keys WHERE request_id=rid;
   IF (r.from_id,r.to_id,r.amount) IS DISTINCT FROM (src,dst,amt) THEN RAISE EXCEPTION 'payload conflict' USING ERRCODE='22023'; END IF;
   IF NOT EXISTS(SELECT FROM full11.transfers WHERE request_id=rid) THEN RAISE EXCEPTION 'missing committed transfer'; END IF;
   RETURN 'already_processed';
 END IF;
 IF v=2 THEN
   PERFORM id FROM full11.accounts WHERE id=src FOR UPDATE;
   PERFORM id FROM full11.accounts WHERE id=dst FOR UPDATE;
 ELSIF v=3 THEN
   PERFORM id FROM full11.accounts WHERE id=least(src,dst) FOR UPDATE;
   PERFORM id FROM full11.accounts WHERE id=greatest(src,dst) FOR UPDATE;
 END IF;
 IF v=4 THEN
   UPDATE full11.accounts SET balance=balance-amt WHERE id=src AND balance>=amt;
   IF NOT FOUND THEN RAISE EXCEPTION 'insufficient funds or source missing' USING ERRCODE='P0001'; END IF;
 ELSE
   SELECT balance INTO STRICT b FROM full11.accounts WHERE id=src;
   IF b<amt THEN RAISE EXCEPTION 'insufficient funds' USING ERRCODE='P0001'; END IF;
   IF v IN (1,5) THEN
     UPDATE full11.accounts SET balance=b-amt WHERE id=src;
   ELSE
     UPDATE full11.accounts SET balance=balance-amt WHERE id=src AND balance>=amt;
   END IF;
   IF NOT FOUND THEN RAISE EXCEPTION 'debit failed' USING ERRCODE='P0001'; END IF;
 END IF;
 IF inject_failure THEN RAISE EXCEPTION 'injected failure after debit' USING ERRCODE='P0002'; END IF;
 UPDATE full11.accounts SET balance=balance+amt WHERE id=dst;
 IF NOT FOUND THEN RAISE EXCEPTION 'receiver missing' USING ERRCODE='22023'; END IF;
 INSERT INTO full11.transfers VALUES(rid,src,dst,amt);
 INSERT INTO full11.ledger_entries VALUES(rid,'debit',src,-amt),(rid,'credit',dst,amt);
 RETURN 'applied';
END $$;
CREATE VIEW full11.audit AS
WITH net AS (SELECT account_id,sum(delta) AS d FROM full11.ledger_entries GROUP BY account_id),
bad_ledger AS (
 SELECT t.request_id FROM full11.transfers t LEFT JOIN full11.ledger_entries l USING(request_id)
 GROUP BY t.request_id,t.from_id,t.to_id,t.amount HAVING count(l.request_id)<>2
 OR count(*) FILTER(WHERE l.side='debit' AND l.account_id=t.from_id AND l.delta=-t.amount)<>1
 OR count(*) FILTER(WHERE l.side='credit' AND l.account_id=t.to_id AND l.delta=t.amount)<>1
), bad_key AS (
 SELECT r.request_id FROM full11.request_keys r LEFT JOIN full11.transfers t USING(request_id)
 WHERE t.request_id IS NULL OR (r.from_id,r.to_id,r.amount) IS DISTINCT FROM (t.from_id,t.to_id,t.amount)
)
SELECT sum(a.opening_balance) AS s0,sum(a.balance) AS s1,sum(a.balance)-sum(a.opening_balance) AS drift,
count(*) FILTER(WHERE a.balance<0) AS negative,
count(*) FILTER(WHERE a.balance<>a.opening_balance+coalesce(net.d,0)) AS mismatch,
(SELECT count(*) FROM bad_key) AS bad_keys,(SELECT count(*) FROM bad_ledger) AS bad_ledger,
(SELECT count(*) FROM full11.request_keys) AS keys,(SELECT count(*) FROM full11.transfers) AS commits,
(SELECT count(*) FROM full11.ledger_entries) AS entries
FROM full11.accounts a LEFT JOIN net ON net.account_id=a.id;
