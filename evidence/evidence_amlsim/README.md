# AMLSim replay evidence - Group 11
This experiment is separate from the previous synthetic pgbench and Python measurements. Do not pool their metrics.

## Input and protocol
- Source: IBM AMLSim example data 1Kvertices-100Kedges, pinned Hugging Face mirror (see dataset.json). Three CSV files are included under source/; no source changes. Original IBM Dropbox checksum remains unverified.
- Use TRANSFER rows only, exclude nonpositive amounts and self-transfers. Retain exact source transaction ID, account IDs, amount and simulation step. Amount is stored as integer hundredths of the dataset unit (no claim about currency).
- Funding: max(original opening balance, sum of all valid outgoing amounts of the account across the entire trace). This ensures funds are sufficient for the chosen workload regardless of scheduling in correct implementations. Original balances are preserved separately in funding.csv. This is a controlled funded replay, not exact reconstruction of original AMLSim balances or timing.
- Full replay: V3, 16 concurrent closed-loop clients, one run of every valid request. Sample comparison: 1,000 distinct requests drawn uniformly without replacement for each of three seeds; each sample is identical across V1-V5 and 1,8,16,32,64 clients. Sorted by simulation step and transaction ID before distributing round-robin to workers; no global execution order guarantee or timestamp pacing.
- All variants use full11 four-table schema, same client, three total attempts, full transaction retry on 40001/40P01 with jitter; stable reversible UUID(int=TX_ID). Warm-up uses 256 sampled requests; state reset before each measured run. Client connection setup, reset and final audit excluded from elapsed; requests include retry time. Small fixed sample per run limits precision; not a sustained throughput test.
- Successful means the transaction committed, not automatically correct business state. Audit checks actual committed payloads, both ledger entries, keys, total balance, nonnegative balances and reconciliation per account. V1 is intentionally unsafe.
- P95 uses nearest rank across all completed requests including final retry failures. TPS = committed transfers / measured elapsed. Success rate = committed / requests; abort rate = aborted attempts / attempts; retry rate = requests attempted > once / requests. Aggregate rates are pooled by group; TPS and P95 are medians of run metrics, with min-max TPS.

## Reproduce
On Windows PostgreSQL 17.12 and Python 3.13.17 / psycopg 3.3.9. Copy the evidence directory first to avoid overwriting results. Install psycopg if necessary. The runner creates a fresh SCRAM-password-protected, localhost-only cluster on port 55483, uses a temporary random password and stops the cluster after completion. Ensure port is unused. Never run against the main database. 
```powershell
python -m pip install "psycopg[binary]==3.3.9"
python run_amlsim.py --source source --sample 1000 --reps 3 --clients 1 8 16 32 64 --full-variants 3 --full-clients 16
python verify_amlsim.py --source source
```
If PostgreSQL is installed in another location, change PG in run_full.py. For more robust results increase sample size (e.g. 10,000 or more) and repeat. Source files are synthetic, and represent the pinned mirror only.

## Evidence
- dataset.json, funding.csv, excluded.csv, source/: input provenance and preprocessing.
- plan.json, environment.json, schema_full.sql, run_full.py, run_amlsim.py: experimental configuration and implementation.
- amlsim_summary.csv, per-run CSVs, per-run balances: raw measured metrics and reconciliation.
- verify_amlsim.py, amlsim_verified.json, amlsim_aggregate.csv: independent verification of recorded data, metrics and account balances. Ledger/key checks performed live by runner.
- run_amlsim.stdout.log, run_amlsim.stderr.log: execution evidence.
