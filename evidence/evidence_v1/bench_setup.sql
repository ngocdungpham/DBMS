CREATE SCHEMA bench11;
CREATE TABLE bench11.accounts(id int PRIMARY KEY, balance bigint NOT NULL CHECK(balance>=0));
CREATE TABLE bench11.transfers(request_id uuid PRIMARY KEY, s int REFERENCES bench11.accounts, d int REFERENCES bench11.accounts, amount int NOT NULL CHECK(amount>0), CHECK(s<>d));
CREATE FUNCTION bench11.move(v int, rid uuid, src int, dst int, amt int) RETURNS boolean LANGUAGE plpgsql AS $$
DECLARE b bigint; inserted uuid;
BEGIN
 INSERT INTO bench11.transfers VALUES(rid,src,dst,amt) ON CONFLICT DO NOTHING RETURNING request_id INTO inserted;
 IF inserted IS NULL THEN
   IF NOT EXISTS(SELECT FROM bench11.transfers WHERE request_id=rid AND (s,d,amount)=(src,dst,amt)) THEN RAISE EXCEPTION 'payload conflict'; END IF;
   RETURN false;
 END IF;
 IF v=2 THEN
   PERFORM id FROM bench11.accounts WHERE id=src FOR NO KEY UPDATE;
   PERFORM id FROM bench11.accounts WHERE id=dst FOR NO KEY UPDATE;
 ELSIF v=3 THEN
   PERFORM id FROM bench11.accounts WHERE id IN (src,dst) ORDER BY id FOR NO KEY UPDATE;
 END IF;
 IF v=4 THEN
   UPDATE bench11.accounts SET balance=balance-amt WHERE id=src AND balance>=amt;
   IF NOT FOUND THEN RAISE EXCEPTION 'insufficient balance'; END IF;
 ELSE
   SELECT balance INTO STRICT b FROM bench11.accounts WHERE id=src;
   IF b<amt THEN RAISE EXCEPTION 'insufficient balance'; END IF;
   IF v IN (1,5) THEN
     UPDATE bench11.accounts SET balance=b-amt WHERE id=src;
   ELSE
     UPDATE bench11.accounts SET balance=balance-amt WHERE id=src;
   END IF;
 END IF;
 UPDATE bench11.accounts SET balance=balance+amt WHERE id=dst;
 RETURN true;
END $$;
CREATE VIEW bench11.audit AS
WITH deltas AS (
 SELECT s AS id,-amount AS delta FROM bench11.transfers
 UNION ALL SELECT d,amount FROM bench11.transfers
), net AS (SELECT id,sum(delta) AS delta FROM deltas GROUP BY id)
SELECT sum(a.balance)-1000000000 AS difference,
 count(*) FILTER (WHERE a.balance<0) AS negatives,
 count(*) FILTER (WHERE a.balance<>1000000+coalesce(n.delta,0)) AS mismatches,
 (SELECT count(*) FROM bench11.transfers) AS commits
FROM bench11.accounts a LEFT JOIN net n USING(id);
