-- Run the statements for each session separately in three connected consoles.

-- T1: hold an account row lock. Leave the transaction open for the observation.
BEGIN;
SELECT pg_backend_pid() AS t1_pid;
SELECT id FROM full11.accounts WHERE id = 1 FOR UPDATE;

-- T2: run this separately in autocommit. It waits for T1 to release account 1.
SELECT full11.move(3, '10000000-0000-0000-0000-000000000003', 1, 2, 1000);

-- Observer: run while T2 is waiting.
SELECT pid, state, wait_event_type, wait_event, pg_blocking_pids(pid) AS blockers
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
  AND cardinality(pg_blocking_pids(pid)) > 0;

SELECT pid, locktype, mode, granted
FROM pg_locks
WHERE pid IN (SELECT pid FROM pg_stat_activity WHERE datname = current_database())
  AND NOT granted;

-- T1: release the lock. T2 then returns applied.
COMMIT;

-- Observer: confirm that the third transfer has exactly two entries.
SELECT * FROM full11.audit;
