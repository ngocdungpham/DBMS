"""Replay the pinned AMLSim mirror in an isolated PostgreSQL 17 cluster.
Fixed request sets, identical across variants within each repetition.
No source CSV is modified. Run on a copy of this evidence directory.
"""
import argparse, csv, hashlib, json, math, random, statistics, time, uuid
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from threading import Barrier
import run_full as base

ROOT=Path(__file__).resolve().parent
base.PORT=55483
SOURCE_DEFAULT=Path(r"D:\Downloads\AMLSim\1Kvertices-100Kedges")
def minor(value):
    x=Decimal(value)*100
    assert x.is_finite() and x==x.to_integral_value(),value
    return int(x)
def load(source):
    a=list(csv.DictReader((source/"accounts.csv").open(encoding="utf-8-sig",newline="")))
    t=list(csv.DictReader((source/"transactions.csv").open(encoding="utf-8-sig",newline="")))
    opening={int(r["ACCOUNT_ID"]):minor(r["INIT_BALANCE"]) for r in a}
    assert len(opening)==len(a) and all(x>=0 for x in opening.values())
    seen=set(); reasons=Counter(); trace=[]; invalid=[]
    for r in t:
        tid,src,dst,amt,step=int(r["TX_ID"]),int(r["SENDER_ACCOUNT_ID"]),int(r["RECEIVER_ACCOUNT_ID"]),minor(r["TX_AMOUNT"]),int(r["TIMESTAMP"])
        assert tid not in seen and src in opening and dst in opening
        seen.add(tid)
        reason="non_positive_amount" if amt<=0 else "self_transfer" if src==dst else "other_type" if r["TX_TYPE"]!="TRANSFER" else None
        if reason: reasons[reason]+=1; invalid.append((tid,src,dst,amt,step,reason));continue
        trace.append((tid,src,dst,amt,step))
    trace.sort(key=lambda r:(r[4],r[0]))
    outgoing=Counter()
    for _,src,_,amt,_ in trace:outgoing[src]+=amt
    funded={i:max(b,outgoing[i]) for i,b in opening.items()}
    meta=dict(source="IBM AMLSim 1Kvertices-100Kedges mirror",source_url="https://huggingface.co/dingyiz/AMLSim/tree/27951866ae479ea394d9e348c2823401402564f7/sample_data/1Kvertices-100Kedges",original_dropbox_checksum_verified=False,sha256={n:hashlib.sha256((source/n).read_bytes()).hexdigest() for n in ["accounts.csv","transactions.csv","alerts.csv"]},accounts=len(opening),raw_requests=len(t),valid_requests=len(trace),rejected=dict(reasons),unit="1/100 of original dataset monetary unit; exact integer conversion; currency unspecified",original_opening_total_minor=sum(opening.values()),funded_opening_total_minor=sum(funded.values()),accounts_adjusted=sum(opening[i]!=funded[i] for i in opening),funding_rule="max(original opening, sum of valid outgoing amounts across full trace)",id_rule="UUID(int=TX_ID), reversible; original integer TX_ID retained in every log",order_rule="sort by simulation step then TX_ID; round-robin partition among clients; no enforced global order or simulated time pacing",original_exceeds_opening=sum(x[3]>opening[x[1]] for x in trace))
    (ROOT/"dataset.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
    with (ROOT/"funding.csv").open("w",newline="",encoding="utf-8") as f:
        wr=csv.writer(f);wr.writerow(["account_id","original_minor","total_valid_outgoing_minor","funded_minor"]);wr.writerows((i,opening[i],outgoing[i],funded[i]) for i in sorted(opening))
    with (ROOT/"excluded.csv").open("w",newline="",encoding="utf-8") as f:
        wr=csv.writer(f);wr.writerow(["tx_id","sender","receiver","amount_minor","step","reason"]);wr.writerows(invalid)
    print("DATASET",json.dumps(meta),flush=True)
    return trace,funded,meta
def reset(funded):
    with base.connect() as c,c.transaction():
        c.execute("TRUNCATE full11.ledger_entries, full11.transfers, full11.request_keys, full11.accounts")
        with c.cursor().copy("COPY full11.accounts(id,opening_balance,balance) FROM STDIN") as cp:
            for i,b in sorted(funded.items()):cp.write_row((i,b,b))
def q95(v):return round(sorted(v)[math.ceil(.95*len(v))-1],3) if v else None
def execute(v,clients,trace,seed,tag,funded,record=True):
    reset(funded)
    state={}
    gate=Barrier(clients+1,action=lambda:state.update(start=time.perf_counter()),timeout=90)
    def worker(i):
        rng=random.Random(seed*1000+i)
        out=[]
        with base.connect() as c:
            gate.wait()
            for tid,src,dst,amt,step in trace[i::clients]:
                rid=uuid.UUID(int=tid)
                _,_,_,_,status,attempt,errors,ms=base.run_one(c,v,rid,src,dst,amt,rng)
                out.append((tid,src,dst,amt,step,status,attempt,errors,ms))
        return out
    with ThreadPoolExecutor(max_workers=clients) as ex:
        fs=[ex.submit(worker,i) for i in range(clients)]
        gate.wait()
        rows=[r for f in fs for r in f.result()]
    elapsed=time.perf_counter()-state["start"]
    counts=Counter(r[5] for r in rows)
    errs=Counter(e for r in rows for e in r[7].split(";") if e)
    attempts=sum(r[6] for r in rows)
    ok=counts["applied"]; failed=counts["retry_exhausted"]
    assert len(rows)==len(trace) and len({r[0] for r in rows})==len(trace)
    assert ok+failed==len(rows),(tag,dict(counts))
    expected=dict(funded); expected_transfers={}
    for tid,src,dst,amt,step,status,_,_,_ in rows:
        if status=="applied":
            expected[src]-=amt;expected[dst]+=amt;expected_transfers[tid]=(src,dst,amt)
    z=base.audit()
    with base.connect() as c:
        actual={i:b for i,b in c.execute("SELECT id,balance FROM full11.accounts")}
        db_transfers={rid.int:(src,dst,amt) for rid,src,dst,amt in c.execute("SELECT request_id,from_id,to_id,amount FROM full11.transfers")}
    mismatch=sum(actual[i]!=b for i,b in expected.items())
    assert set(actual)==set(expected) and db_transfers==expected_transfers,(tag,"committed payload mismatch")
    assert z["commits"]==z["keys"]==ok and z["entries"]==2*ok and z["bad_keys"]==z["bad_ledger"]==z["negative"]==0
    assert mismatch==z["mismatch"] and sum(actual.values())-sum(funded.values())==z["drift"]
    assert v==1 or (mismatch==0 and z["drift"]==0),(tag,z)
    assert sum(errs.values())==attempts-ok and set(errs)<=base.RETRY
    n=len(rows);retried=sum(r[6]>1 for r in rows)
    result=dict(tag=tag,v=v,clients=clients,seed=seed,requests=n,success=ok,failed=failed,attempts=attempts,aborts=sum(errs.values()),deadlocks=errs["40P01"],serializations=errs["40001"],retried=retried,retries=attempts-n,success_pct=round(100*ok/n,4),abort_pct=round(100*sum(errs.values())/attempts,4),retry_pct=round(100*retried/n,4),elapsed=round(elapsed,6),tps=round(ok/elapsed,4),p95_all=q95([r[8] for r in rows]),p95_success=q95([r[8] for r in rows if r[5]=="applied"]),**z)
    if record:
        with (ROOT/(tag+".csv")).open("w",newline="",encoding="utf-8") as f:
            wr=csv.writer(f);wr.writerow(["tx_id","sender","receiver","amount_minor","step","status","attempts","abort_sqlstates","latency_ms"]);wr.writerows(sorted(rows,key=lambda x:(x[4],x[0])))
        with (ROOT/(tag+"_balances.csv")).open("w",newline="",encoding="utf-8") as f:
            wr=csv.writer(f);wr.writerow(["account_id","funded_minor","expected_minor","actual_minor"]);wr.writerows((i,funded[i],expected[i],actual[i]) for i in sorted(actual))
        print("RUN",json.dumps(result),flush=True)
    return result
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--source",type=Path,default=SOURCE_DEFAULT)
    ap.add_argument("--sample",type=int,default=1000)
    ap.add_argument("--reps",type=int,default=3)
    ap.add_argument("--clients",type=int,nargs="+",default=[1,8,16,32,64])
    ap.add_argument("--full-clients",type=int,default=16)
    ap.add_argument("--full-variants",type=int,nargs="+",default=[3])
    ap.add_argument("--skip-full",action="store_true")
    args=ap.parse_args()
    trace,funded,meta=load(args.source)
    seeds=[20261126+r for r in range(1,args.reps+1)]
    plan={"sample_size":args.sample,"repetitions":args.reps,"clients":args.clients,"variants":[1,2,3,4,5],"warmup_requests":min(256,args.sample),"seed_by_rep":seeds,"full_variants":args.full_variants if not args.skip_full else [],"full_clients":args.full_clients,"max_attempts":3,"phase_order":"full trace first, then sampled matrix; warmup separate reset","sampling":"uniform sample without replacement for each repetition, sorted by simulation step and TX_ID; identical request set across all variants and client counts in a repetition"}
    (ROOT/"plan.json").write_text(json.dumps(plan,indent=2),encoding="utf-8")
    try:
        base.start()
        e=json.loads((ROOT/"environment.json").read_text())
        e.pop("opening_balance",None); e.update(accounts=len(funded),opening_balance_total_minor=sum(funded.values()),dataset="AMLSim",port=base.PORT)
        (ROOT/"environment.json").write_text(json.dumps(e,indent=2),encoding="utf-8")
        with (ROOT/"amlsim_summary.csv").open("w",newline="",encoding="utf-8") as f:
            writer=None
            def do(v,c,rep,selected,kind):
                nonlocal writer
                seed=20261126+rep
                warm=random.Random(seed+1000).sample(trace,min(256,len(trace)))
                execute(v,c,warm,seed,"warmup",funded,False)
                row=execute(v,c,selected,seed,f"{kind}_v{v}_c{c}_r{rep}",funded)
                row.update(kind=kind,rep=rep)
                if writer is None:writer=csv.DictWriter(f,fieldnames=row.keys());writer.writeheader()
                writer.writerow(row);f.flush()
            if not args.skip_full:
                for v in args.full_variants:do(v,args.full_clients,1,trace,"full")
            for rep,seed in enumerate(seeds,1):
                selected=sorted(random.Random(seed).sample(trace,min(args.sample,len(trace))),key=lambda x:(x[4],x[0]))
                for c in args.clients:
                    for k in range(5):do(1+(k+rep-1)%5,c,rep,selected,"sample")
    finally:
        if (base.CLUSTER/"data"/"postmaster.pid").exists():base.pg("pg_ctl","-D",base.CLUSTER/"data","-m","fast","-w","stop")
        print("ISOLATED CLUSTER STOPPED",base.CLUSTER,flush=True)
if __name__=="__main__":main()
