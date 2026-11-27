"""Check original-balance replay against exact CSV independently; inspect recorded lock snapshots."""
from pathlib import Path
from decimal import Decimal
import csv,json,hashlib
ROOT=Path(__file__).resolve().parent
D=ROOT/"diagnostics"
def read(p):
    with p.open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
def minor(x):
    d=Decimal(x)*100
    assert d.is_finite() and d==d.to_integral_value()
    return int(d)
meta=json.loads((ROOT/"dataset.json").read_text())
for name,sha in meta["sha256"].items():assert hashlib.sha256((ROOT/"source"/name).read_bytes()).hexdigest()==sha
initial={int(x["ACCOUNT_ID"]):minor(x["INIT_BALANCE"]) for x in read(ROOT/"source"/"accounts.csv")}
expected=dict(initial);trace=[]
for x in read(ROOT/"source"/"transactions.csv"):
    row=(int(x["TX_ID"]),int(x["SENDER_ACCOUNT_ID"]),int(x["RECEIVER_ACCOUNT_ID"]),minor(x["TX_AMOUNT"]),int(x["TIMESTAMP"]))
    if row[1]!=row[2] and row[3]>0 and x["TX_TYPE"]=="TRANSFER":trace.append(row)
trace.sort(key=lambda x:(x[4],x[0]))
rows=read(D/"original_requests.csv")
assert len(rows)==len(trace)==117412
ok=no=0
for r,x in zip(rows,trace):
    assert tuple(int(r[k]) for k in ("tx_id","sender","receiver","amount_minor","step"))==x
    tid,s,t,a,step=x
    if expected[s]>=a:
        assert r["status"]=="applied" and not r["sqlstate"],r
        expected[s]-=a;expected[t]+=a;ok+=1
    else:
        assert r["status"]=="insufficient_funds" and r["sqlstate"]=="P0001",r
        no+=1
actual={int(x["account_id"]):(int(x["initial_minor"]),int(x["expected_minor"]),int(x["actual_minor"])) for x in read(D/"original_balances.csv")}
assert actual=={i:(b,expected[i],expected[i]) for i,b in initial.items()}
r=json.loads((D/"original_replay.json").read_text())
assert r["requests"]==len(trace) and r["applied"]==ok and r["insufficient_funds"]==no
assert r["s0"]==r["s1"]==sum(initial.values())==sum(expected.values())
assert r["keys"]==r["commits"]==ok and r["entries"]==2*ok
assert all(r[k]==0 for k in ("drift","negative","mismatch","bad_keys","bad_ledger"))
locks=[]
for v in (2,3):
    j=json.loads((D/f"lock_v{v}.json").read_text())
    edges=[];cycles=0
    for snap in j["snapshots"]:
        acts=snap["activity"]
        graph={a["pid"]:set(a["blocking_pids"]) for a in acts}
        if len(graph)==2:
            x,y=list(graph)
            cycles+=y in graph[x] and x in graph[y]
        edges.extend((snap["t_ms"],x["pid"],x["blocking_pids"],x["wait_event_type"],x["wait_event"]) for x in acts if x["blocking_pids"])
    assert edges and any(not l["granted"] for s in j["snapshots"] for l in s["locks"])
    assert len(edges)==j["blocked_observations"] and cycles==j["two_way_blocking_snapshots"]
    assert all(j["audit"][k]==0 for k in ("drift","negative","mismatch","bad_keys","bad_ledger"))
    if v==2:
        assert cycles>0 and sorted(x["sqlstate"] for x in j["outcomes"])==["","40P01"] and j["audit"]["commits"]==1
    else:
        assert cycles==0 and all(x["status"]=="applied" for x in j["outcomes"]) and j["audit"]["commits"]==2
    result={k:j[k] for k in ("v","source_pair","account_ids","observer_samples","blocked_observations","two_way_blocking_snapshots","outcomes","audit","deadlock_timeout_ms")}
    s=next(s for s in j["snapshots"] if (len([a for a in s["activity"] if a["blocking_pids"]])==2 if v==2 else any(a["blocking_pids"] for a in s["activity"])))
    result["example_activity"]=s["activity"]
    result["example_ungranted_locks"]=[l for l in s["locks"] if not l["granted"]]
    locks.append(result)
out={"original_verified":True,"original":r,"locks_verified":True,"locks":locks}
(D/"diagnostics_verified.json").write_text(json.dumps(out,indent=2),encoding="utf-8")
print(json.dumps(out,ensure_ascii=True,separators=(",",":")))
