# Final research audit - AMLSim

Verified: 35 of 35 benchmark runs; 887060 request outcomes, separately from earlier AMLSim survey.

| Method | Clients | Success | Abort | Retry | P95 ms | TPS | Drift runs | Mismatched accounts max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| V1 | 16 | 100.0000% | 0.0000% | 0.0000% | 9.273 | 2609.69 | 1/1 | 526 |
| V2 | 16 | 100.0000% | 0.0000% | 0.0000% | 9.997 | 2491.49 | 0/1 | 0 |
| V3 | 16 | 100.0000% | 0.0000% | 0.0000% | 9.660 | 2531.16 | 0/1 | 0 |
| V4 | 16 | 100.0000% | 0.0017% | 0.0017% | 9.166 | 2629.02 | 0/1 | 0 |
| V5 | 16 | 99.6908% | 5.4577% | 4.7568% | 12.005 | 2362.80 | 0/1 | 0 |

## 10,000 request sample

| Method | Clients | Success | Abort | Retry | P95 ms | TPS | Drift runs | Mismatched accounts max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| V1 | 16 | 100.0000% | 0.0000% | 0.0000% | 8.776 | 2837.01 | 3/3 | 131 |
| V2 | 16 | 100.0000% | 0.0033% | 0.0033% | 8.742 | 2834.32 | 0/3 | 0 |
| V3 | 16 | 100.0000% | 0.0000% | 0.0000% | 8.740 | 2810.68 | 0/3 | 0 |
| V4 | 16 | 100.0000% | 0.0000% | 0.0000% | 8.329 | 2890.13 | 0/3 | 0 |
| V5 | 16 | 99.5000% | 14.4479% | 13.8733% | 14.925 | 2315.60 | 0/3 | 0 |
| V1 | 64 | 100.0000% | 0.0100% | 0.0100% | 32.702 | 2809.75 | 3/3 | 268 |
| V2 | 64 | 100.0000% | 0.0033% | 0.0033% | 32.757 | 2837.11 | 0/3 | 0 |
| V3 | 64 | 100.0000% | 0.0000% | 0.0000% | 33.661 | 2743.47 | 0/3 | 0 |
| V4 | 64 | 100.0000% | 0.0033% | 0.0033% | 36.596 | 2644.08 | 0/3 | 0 |
| V5 | 64 | 89.8867% | 45.1297% | 43.2333% | 90.941 | 1312.90 | 0/3 | 0 |

## Original balance replay

{
  "requests": 117412,
  "applied": 9977,
  "insufficient_funds": 107435,
  "elapsed_s": 24.837,
  "business_rejection_pct": 91.5026,
  "order": "strict TIMESTAMP then TX_ID, one client; no timestamp pacing; no funding changes",
  "strategy": "V3 READ COMMITTED, autocommit per SELECT",
  "s0": 27930657,
  "s1": 27930657,
  "drift": 0,
  "negative": 0,
  "mismatch": 0,
  "bad_keys": 0,
  "bad_ledger": 0,
  "keys": 9977,
  "commits": 9977,
  "entries": 19954
}

## Lock observation

[
  {
    "v": 2,
    "source_pair": [
      [
        42,
        50,
        908,
        56064,
        0
      ],
      [
        74,
        908,
        50,
        1038,
        0
      ]
    ],
    "account_ids": [
      50,
      908
    ],
    "observer_samples": 32,
    "blocked_observations": 62,
    "two_way_blocking_snapshots": 31,
    "outcomes": [
      {
        "session": 1,
        "tx_id": 42,
        "pid": 14032,
        "status": "aborted",
        "sqlstate": "40P01"
      },
      {
        "session": 2,
        "tx_id": 74,
        "pid": 22120,
        "status": "applied",
        "sqlstate": ""
      }
    ],
    "audit": {
      "s0": 314204,
      "s1": 314204,
      "drift": 0,
      "negative": 0,
      "mismatch": 0,
      "bad_keys": 0,
      "bad_ledger": 0,
      "keys": 1,
      "commits": 1,
      "entries": 2
    },
    "deadlock_timeout_ms": 700,
    "example_activity": [
      {
        "pid": 14032,
        "application_name": "amlsim_lock_V2_T1",
        "state": "active",
        "wait_event_type": "Lock",
        "wait_event": "transactionid",
        "blocking_pids": [
          22120
        ]
      },
      {
        "pid": 22120,
        "application_name": "amlsim_lock_V2_T2",
        "state": "active",
        "wait_event_type": "Lock",
        "wait_event": "transactionid",
        "blocking_pids": [
          14032
        ]
      }
    ],
    "example_ungranted_locks": [
      {
        "pid": 14032,
        "locktype": "transactionid",
        "mode": "ShareLock",
        "granted": false,
        "relation": null,
        "page": null,
        "tuple": null,
        "transactionid": "743"
      },
      {
        "pid": 22120,
        "locktype": "transactionid",
        "mode": "ShareLock",
        "granted": false,
        "relation": null,
        "page": null,
        "tuple": null,
        "transactionid": "742"
      }
    ]
  },
  {
    "v": 3,
    "source_pair": [
      [
        42,
        50,
        908,
        56064,
        0
      ],
      [
        74,
        908,
        50,
        1038,
        0
      ]
    ],
    "account_ids": [
      50,
      908
    ],
    "observer_samples": 2,
    "blocked_observations": 1,
    "two_way_blocking_snapshots": 0,
    "outcomes": [
      {
        "session": 1,
        "tx_id": 42,
        "pid": 24904,
        "status": "applied",
        "sqlstate": ""
      },
      {
        "session": 2,
        "tx_id": 74,
        "pid": 6012,
        "status": "applied",
        "sqlstate": ""
      }
    ],
    "audit": {
      "s0": 314204,
      "s1": 314204,
      "drift": 0,
      "negative": 0,
      "mismatch": 0,
      "bad_keys": 0,
      "bad_ledger": 0,
      "keys": 2,
      "commits": 2,
      "entries": 4
    },
    "deadlock_timeout_ms": 700,
    "example_activity": [
      {
        "pid": 6012,
        "application_name": "amlsim_lock_V3_T2",
        "state": "active",
        "wait_event_type": "Lock",
        "wait_event": "transactionid",
        "blocking_pids": [
          24904
        ]
      },
      {
        "pid": 24904,
        "application_name": "amlsim_lock_V3_T1",
        "state": "idle in transaction",
        "wait_event_type": "Client",
        "wait_event": "ClientRead",
        "blocking_pids": []
      }
    ],
    "example_ungranted_locks": [
      {
        "pid": 6012,
        "locktype": "transactionid",
        "mode": "ShareLock",
        "granted": false,
        "relation": null,
        "page": null,
        "tuple": null,
        "transactionid": "745"
      }
    ]
  }
]

Limits: synthetic AMLSim mirror; adjusted funding for benchmark; one full run per method; no production extrapolation; see README.
