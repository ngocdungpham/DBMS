"""Independent evidence verification: original CSV -> chosen requests -> log -> balances."""
import argparse,csv,hashlib,json,math,random,statistics
from collections import Counter,defaultdict
from decimal import Decimal
from pathlib import Path

ROOT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser()
ap.add_argument("--source",type=Path,default=ROOT/"source")
ap.add_argument("--partial",action="store_true",help="Verify only completed runs while the benchmark is executing")
args=ap.parse_args()
def read(p):
    with p.open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
def minor(s):
    x=Decimal(s)*100
    assert x.is_finite() and x==x.to_integral_value()
    return int(x)
meta=json.loads((ROOT/"dataset.json").read_text(encoding="utf-8"))
plan=json.loads((ROOT/"plan.json").read_text(encoding="utf-8"))
for n,h in meta["sha256"].items():assert hashlib.sha256((args.source/n).read_bytes()).hexdigest()==h,n
original={int(r["ACCOUNT_ID"]):minor(r["INIT_BALANCE"]) for r in read(args.source/"accounts.csv")}
data={}
invalid={}
for r in read(args.source/"transactions.csv"):
    tid=int(r["TX_ID"]);src=int(r["SENDER_ACCOUNT_ID"]);dst=int(r["RECEIVER_ACCOUNT_ID"]);amt=minor(r["TX_AMOUNT"]);step=int(r["TIMESTAMP"])
    assert tid not in data and tid not in invalid and src in original and dst in original
    reason="non_positive_amount" if amt<=0 else "self_transfer" if src==dst else "other_type" if r["TX_TYPE"]!="TRANSFER" else None
    if reason:invalid[tid]=(src,dst,amt,step,reason)
    else:data[tid]=(src,dst,amt,step)
assert len(data)==meta["valid_requests"] and len(invalid)+len(data)==meta["raw_requests"]
assert Counter(v[-1] for v in invalid.values())==meta["rejected"]
excluded={int(r["tx_id"]):(int(r["sender"]),int(r["receiver"]),int(r["amount_minor"]),int(r["step"]),r["reason"]) for r in read(ROOT/"excluded.csv")}
assert excluded==invalid
outgoing=Counter()
for src,dst,amt,step in data.values():outgoing[src]+=amt
funded={i:max(b,outgoing[i]) for i,b in original.items()}
assert sum(funded.values())==meta["funded_opening_total_minor"]
assert {int(r["account_id"]):(int(r["original_minor"]),int(r["total_valid_outgoing_minor"]),int(r["funded_minor"])) for r in read(ROOT/"funding.csv")}=={i:(b,outgoing[i],funded[i]) for i,b in original.items()}
rows=read(ROOT/"amlsim_summary.csv")
keys=[(r["kind"],int(r["v"]),int(r["clients"]),int(r["rep"])) for r in rows]
expected_keys={("sample",v,c,r) for v in plan["variants"] for c in plan["clients"] for r in range(1,plan["repetitions"]+1)}
expected_keys|={("full",v,plan["full_clients"],1) for v in plan["full_variants"]}
assert len(keys)==len(set(keys)) and set(keys)<=expected_keys
if not args.partial:assert set(keys)==expected_keys,(len(keys),len(expected_keys))
sorted_ids=sorted(data,key=lambda t:(data[t][3],t))
samples={s:set(random.Random(s).sample(sorted_ids,min(plan["sample_size"],len(sorted_ids)))) for s in plan["seed_by_rep"]}
def q95(seq):
    seq=sorted(seq)
    return seq[math.ceil(.95*len(seq))-1] if seq else None
def near(a,b,tol=.002):
    assert abs(float(a)-float(b))<tol,(a,b)
groups=defaultdict(list)
for r in rows:
    tag=r["tag"];v=int(r["v"]);seed=int(r["seed"]);kind=r["kind"]
    logs=read(ROOT/(tag+".csv"))
    wanted=set(data) if kind=="full" else samples[seed]
    assert len(logs)==len(wanted)==int(r["requests"]) and {int(x["tx_id"]) for x in logs}==wanted,tag
    net=dict(funded); success=failed=attempts=retried=0
    errors=Counter(); lat=[]; lat_ok=[]
    for x in logs:
        tid=int(x["tx_id"]);src,dst,amt,step=(int(x[k]) for k in ("sender","receiver","amount_minor","step"))
        assert (src,dst,amt,step)==data[tid],(tag,tid)
        a=int(x["attempts"]);e=[s for s in x["abort_sqlstates"].split(";") if s];ms=float(x["latency_ms"])
        assert 1<=a<=plan["max_attempts"] and set(e)<={"40001","40P01"} and ms>=0
        lat.append(ms);attempts+=a;retried+=a>1;errors.update(e)
        if x["status"]=="applied":
            assert len(e)==a-1
            success+=1;net[src]-=amt;net[dst]+=amt;lat_ok.append(ms)
        else:
            assert x["status"]=="retry_exhausted" and a==plan["max_attempts"] and len(e)==a
            failed+=1
    balances=read(ROOT/(tag+"_balances.csv"))
    assert len(balances)==len(funded) and {int(x["account_id"]) for x in balances}==set(funded)
    actual={}
    for b in balances:
        i=int(b["account_id"]);actual[i]=int(b["actual_minor"])
        assert int(b["funded_minor"])==funded[i] and int(b["expected_minor"])==net[i]
    drift=sum(actual.values())-sum(funded.values());mismatch=sum(actual[i]!=net[i] for i in actual);neg=sum(b<0 for b in actual)
    for k,val in dict(success=success,failed=failed,attempts=attempts,aborts=sum(errors.values()),retried=retried,retries=attempts-len(logs),deadlocks=errors["40P01"],serializations=errors["40001"],s0=sum(funded.values()),s1=sum(actual.values()),drift=drift,mismatch=mismatch,negative=neg,bad_keys=0,bad_ledger=0,keys=success,commits=success,entries=2*success).items():
        assert int(r[k])==val,(tag,k,r[k],val)
    near(r["p95_all"],q95(lat));near(r["p95_success"],q95(lat_ok))
    near(r["success_pct"],100*success/len(logs));near(r["abort_pct"],100*sum(errors.values())/attempts);near(r["retry_pct"],100*retried/len(logs))
    near(r["tps"],success/float(r["elapsed"]),.005)
    assert v==1 or (not drift and not mismatch and not neg)
    groups[(kind,v,int(r["clients"]))].append(r)
out=[]
for (kind,v,c),g in sorted(groups.items()):
    def total(k):return sum(int(x[k]) for x in g)
    def med(k):return statistics.median(float(x[k]) for x in g)
    def mi(k):return min(float(x[k]) for x in g)
    def ma(k):return max(float(x[k]) for x in g)
    n=total("requests");s=total("success")
    out.append(dict(kind=kind,v=v,clients=c,runs=len(g),requests=n,success=s,failed=total("failed"),success_pct=round(100*s/n,4),abort_pct=round(100*total("aborts")/total("attempts"),4),retry_pct=round(100*total("retried")/n,4),p95_all=round(med("p95_all"),3),p95_success=round(med("p95_success"),3),tps=round(med("tps"),4),tps_min=round(mi("tps"),4),tps_max=round(ma("tps"),4),deadlocks=total("deadlocks"),serializations=total("serializations"),drift_runs=sum(int(x["drift"])!=0 for x in g),mismatch_runs=sum(int(x["mismatch"])!=0 for x in g),drift_max_minor=max(abs(int(x["drift"])) for x in g),mismatch_max=max(int(x["mismatch"]) for x in g),negative=total("negative")))
result=dict(complete=set(keys)==expected_keys,verified_runs=len(keys),planned_runs=len(expected_keys),requests=sum(x["requests"] for x in out),source_hashes_verified=True,groups=out,scope="Source and logs, IDs/payloads, funding, performance, and recorded account balances independently verified; ledger/key checks were performed live in the runner.")
target=ROOT/("amlsim_verified_partial.json" if args.partial else "amlsim_verified.json")
target.write_text(json.dumps(result,indent=2),encoding="utf-8")
if not args.partial:
    with (ROOT/"amlsim_aggregate.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=out[0].keys());w.writeheader();w.writerows(out)
print(json.dumps(dict(complete=result["complete"],verified_runs=len(keys),planned_runs=len(expected_keys),requests=result["requests"],full=[x for x in out if x["kind"]=="full"],sample_16=[x for x in out if x["kind"]=="sample" and x["clients"]==16],sample_64=[x for x in out if x["kind"]=="sample" and x["clients"]==64]),indent=2))
