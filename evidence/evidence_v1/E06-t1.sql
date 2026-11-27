\set VERBOSITY verbose
BEGIN; SELECT banking_lab.transfer('T1',1,2,100); SELECT pg_sleep(2); COMMIT;
