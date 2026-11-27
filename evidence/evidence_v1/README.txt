RESULTS: summary.csv contains 90 measurements; pgbench contains raw SQL, stdout and transaction logs.
The test ran on a dedicated PostgreSQL 17.12 cluster on 127.0.0.1:55481.
To repeat it, use a fresh instance and create database banking_concurrency and an authenticated test role nhom11.
Copy the scripts to a dedicated working directory (Root). The scripts expect test-auth.txt in Root with the local test-role password.
The test role needs permissions to create schemas and set deadlock_timeout. Never use a production database.
Run 01_setup_lab.sql then 02_test_lab.sql with psql in banking_concurrency.
Run runbench.ps1 and concurrency.ps1 separately, each with the -Root argument. Keep 100 ms deadlock_timeout for comparison.
Use independent fresh schemas on subsequent runs. Keep the password file outside shared evidence.
