# Final research audit - AMLSim - Group 11
This directory is an independent extension of the 76-run AMLSim survey and the earlier synthetic experiments. Do not pool results across experimental cohorts.

## Benchmark design
- PostgreSQL 17.12, Windows, Python 3.13.17, psycopg 3.3.9, four-table full11 schema. Dedicated temporary cluster on localhost port 55484; the separate diagnostics cluster uses 55485.
- AMLSim source: pinned 1Kvertices-100Kedges mirror (dataset.json). Retain source CSV and exact TX_ID, sender, receiver, amount, simulation step. Exclude 3 nonpositive and 118 self-transfer rows; valid 117,412. Amounts converted exactly into integer hundredths of the source unit; no assumed currency. Original IBM Dropbox checksum was not available.
- Funded replay: opening balance per account is max(original balance, sum of valid outgoing transfers across the complete trace). Preserve original values in funding.csv. Full replay V1-V5 at 16 clients, one measured run per strategy; sample benchmark 10,000 unique requests per run at 16/64 clients, 3 repetitions per strategy and client count, total 30 sample measurements. Each sample seed uses identical requests across every strategy and both client counts. Round-robin assignment of step/TX_ID-sorted requests; clients run closed-loop, not paced to the AMLSim timeline. Warm up separately with 256 requests and reset before every measurement. Same retry budget (3 attempts) and jitter; retry 40001 and 40P01 with the same reversible UUID from TX_ID.
- Success is committed transfer, not proof of correctness. TPS = commits / elapsed; P95 includes all final outcomes including retries and exhausted requests. Success/abort/retry rates aggregate counts; report medians and observed min-max across repetitions, not confidence intervals.
- Independent verifier checks every measured request against the original CSV, recomputes counts, P95, throughput, ledger counts and expected balances. Runner checks actual committed payloads and all invariants live.
- Diagnostic experiment: V3 sequential replay of ALL valid requests with unchanged original balances. Each transfer is a separate autocommit SQL transaction, strictly ordered by simulation step and TX_ID. Independent Python reference rejects only insufficient funds, then verifies exact end balances, applied IDs and no phantom ledger entries. Business rejections are not concurrency failures. Lock demos use a real pair of opposing AMLSim requests, capture pg_stat_activity, pg_blocking_pids and pg_locks; 700ms deadlock_timeout applies only to the lock demo to capture snapshots. The benchmark uses 100ms deadlock_timeout. Lock observation is deterministic and not a performance measurement.

## Reproduction (use a copy of this directory)
Install PostgreSQL 17.12 and Python 3.13.17 / psycopg 3.3.9; change PG in run_full.py if installed elsewhere. Ensure ports 55484 and 55485 are unused, and no other work runs during performance measurement. The scripts create fresh local clusters with random passwords, stop them after tests, and do not change your existing server or CSV files.
```powershell
python -m pip install "psycopg[binary]==3.3.9"
python run_amlsim.py --source source --sample 10000 --reps 3 --clients 16 64 --full-variants 1 2 3 4 5 --full-clients 16
python verify_amlsim.py --source source
python run_diagnostics.py
python verify_diagnostics.py
```
Reproduction overwrites result files in the working copy. For integrity verification, read SHA256SUMS.txt and check each relative path/hash. Source data are simulated, not production banking data. A single full replay per strategy, one machine, finite samples and closed-loop load constrain generalization. Original balance replay has deterministic sequential order, not original wall-clock timing.

## Evidence
- source/, dataset.json, funding.csv, excluded.csv, plan.json, environment.json
- run_full.py, schema_full.sql, run_amlsim.py, verify_amlsim.py
- amlsim_summary.csv, amlsim_aggregate.csv, amlsim_verified.json, per-run CSV and balance CSVs, benchmark logs
- run_diagnostics.py, verify_diagnostics.py, diagnostics/ (original requests and balances, lock observations, independent check)
- charts/, KET_QUA_FINAL_AUDIT.md, SHA256SUMS.txt
