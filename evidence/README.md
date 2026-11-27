# Nhom 11 - PostgreSQL concurrent banking transfers

## Evidence
- evidence_v1: original pgbench SQL scripts, 90 runs, raw transaction logs, stdout, audit CSV, functional and concurrency logs, AMLSim import report.
- evidence_v2: schema_full.sql, run_full.py, 15 measured runs on four tables, 30 functional checks, per-request CSV, original_audit.json and full_verified.json.
- SHA256SUMS.txt records file integrity. The original data are unchanged.

## Reproduce
Use Windows with PostgreSQL Server 17 (17.12 for the reported experiments), Python 3.13.17 and psycopg 3.3.9. Do NOT run on the existing production or personal database. The Python script creates a new password-protected SCRAM localhost cluster on port 55482 in a temporary folder, and stops it in finally. Check that port is free before execution. It generates a new random password on each launch; no password is included in evidence. The tool's account must be allowed to create and run the cluster. If PostgreSQL is installed elsewhere, change PG in run_full.py. Do not run other workloads during measurement. Reproduction is performed on a COPY to preserve original evidence.

PowerShell:
  python -m pip install "psycopg[binary]==3.3.9"
  Copy-Item evidence_v2 evidence_replay -Recurse
  Set-Location evidence_replay
  python run_full.py --seconds 5 --warmup 2 --reps 3 --clients 16 --workloads 2
  python verify_full.py

The measured workload is synthetic and controlled. Every measured run resets all four tables; W2 targets 10 hot accounts with 80% probability. The runner uses closed-loop clients, stable UUID per request, at most 3 attempts, retry for 40001/40P01, and jitter backoff. Timing includes retries and final failures. Assertions compare all committed rows and both ledger entries. The original benchmark uses pgbench and bench11; it is NOT the same schema or client and must not be pooled with the new results. To replay it follow evidence_v1/README.txt on a fresh cluster at 55481. The old scripts expect a locally provided test-auth.txt (not distributed); never put credentials in the archive.

## Verify recorded evidence without running PostgreSQL
From evidence_v2, run:
  python verify_full.py
  python verify_original.py --old ../evidence_v1
The second command recalculates performance metrics and request counts from raw pgbench logs. Original integrity audit fields are recorded by the original script; they are not independently reconstructable from latency logs. To also compare local AMLSim file hashes, pass --data with the directory containing accounts.csv, transactions.csv, alerts.csv. The mirror commit is pinned in import_report.json. Source: https://github.com/IBM/AMLSim and https://huggingface.co/dingyiz/AMLSim/tree/27951866ae479ea394d9e348c2823401402564f7/sample_data/1Kvertices-100Kedges. The original Dropbox checksum was not available for comparison. AMLSim was prepared but not used for performance measurements.

## Submission
Submit the report PDF and this evidence archive together. The archive has not been published to GitHub/SharePoint; upload it to the course folder and verify the teacher has access. Never upload passwords or the temporary cluster data.
