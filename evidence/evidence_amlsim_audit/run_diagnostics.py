"""AMLSim original-balance business replay and deterministic PostgreSQL lock observations.
Separate isolated cluster, run AFTER the benchmark to avoid performance interference.
"""
import csv,json,uuid,time,shutil,hashlib,threading
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import psycopg
import run_full as base

ROOT=Path(__file__).resolve().parent
OUT=ROOT/"diagnostics"
OUT.mkdir(exist_ok=True)
shutil.copy2(ROOT/"schema_full.sql",OUT/"schema_full.sql")
base.ROOT=OUT
base.PORT=55485
SOURCE=ROOT/"source"
def minor(s):
    x=Decimal(s)*100
    assert x.is_finite() and x==x.to_integral_value()
    return int(x)
def load():
    original={int(x["ACCOUNT_ID"]):minor(x["INIT_BALANCE"]) for x in csv.DictReader((SOURCE/"accounts.csv").open(encoding="utf-8-sig"))}
    trace=[]
    for x in csv.DictReader((SOURCE/"transactions.csv").open(encoding="utf-8-sig")):
        tid,src,dst,amt,step=int(x["TX_ID"]),int(x["SENDER_ACCOUNT_ID"]),int(x["RECEIVER_ACCOUNT_ID"]),minor(x["TX_AMOUNT"]),int(x["TIMESTAMP"])
        if amt>0 and src!=dst and x["TX_TYPE"]=="TRANSFER":trace.append((tid,src,dst,amt,step))
    trace.sort(key=lambda x:(x[4],x[0]))
    assert len(original)==1000 and len(trace)==117412 and len({x[0] for x in trace})==len(trace)
    return original,trace
def reset(balances):
    with base.connect() as c,c.transaction():
        c.execute("TRUNCATE full11.ledger_entries,full11.transfers,full11.request_keys,full11.accounts")
        with c.cursor().copy("COPY full11.accounts(id,opening_balance,balance) FROM STDIN") as cp:
            for i,b in sorted(balances.items()):cp.write_row((i,b,b))
def original_replay(original,trace):
    reset(original)
    expected=dict(original); committed={}; rejected=0; started=time.perf_counter()
    with (OUT/"original_requests.csv").open("w",newline="",encoding="utf-8") as f,base.connect() as c:
        w=csv.writer(f);w.writerow(["tx_id","sender","receiver","amount_minor","step","status","sqlstate"])
        # Autocommit: each SELECT call is its own real READ COMMITTED transaction.
        assert c.execute("SHOW default_transaction_isolation").fetchone()[0]=="read committed"
        for n,(tid,src,dst,amt,step) in enumerate(trace,1):
            should_apply=expected[src]>=amt
            try:
                s=c.execute("SELECT full11.move(3,%s,%s,%s,%s,false)",(uuid.UUID(int=tid),src,dst,amt)).fetchone()[0]
                assert s=="applied" and should_apply,(tid,s,should_apply)
                expected[src]-=amt;expected[dst]+=amt;committed[tid]=(src,dst,amt);code=""
            except psycopg.Error as e:
                assert e.sqlstate=="P0001" and not should_apply and "insufficient funds" in str(e),(tid,e.sqlstate,str(e),should_apply)
                s="insufficient_funds";code=e.sqlstate;rejected+=1
            w.writerow([tid,src,dst,amt,step,s,code])
            if n%20000==0:
                f.flush();print("ORIGINAL PROGRESS",n,"/",len(trace),flush=True)
        actual={i:b for i,b in c.execute("SELECT id,balance FROM full11.accounts")}
        saved={rid.int:(src,dst,amt) for rid,src,dst,amt in c.execute("SELECT request_id,from_id,to_id,amount FROM full11.transfers")}
    z=base.audit()
    assert actual==expected and saved==committed and len(committed)+rejected==len(trace)
    assert all(z[k]==0 for k in ["drift","negative","mismatch","bad_keys","bad_ledger"])
    assert z["keys"]==z["commits"]==len(committed) and z["entries"]==2*len(committed)
    with (OUT/"original_balances.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f);w.writerow(["account_id","initial_minor","expected_minor","actual_minor"]);w.writerows((i,original[i],expected[i],actual[i]) for i in sorted(original))
    result=dict(requests=len(trace),applied=len(committed),insufficient_funds=rejected,elapsed_s=round(time.perf_counter()-started,3),business_rejection_pct=round(100*rejected/len(trace),4),order="strict TIMESTAMP then TX_ID, one client; no timestamp pacing; no funding changes",strategy="V3 READ COMMITTED, autocommit per SELECT",**z)
    (OUT/"original_replay.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print("ORIGINAL DONE",json.dumps(result),flush=True)
def lock_demos(trace):
    seen={};pair=None
    for row in trace:
        tid,src,dst,amt,step=row
        if (dst,src) in seen:
            pair=(seen[(dst,src)],row);break
        seen[(src,dst)]=row
    assert pair is not None
    a,b=sorted((pair[0][1],pair[0][2]))
    balances={a:sum(x[3] for x in pair)+100000,b:sum(x[3] for x in pair)+100000}
    for v in (2,3):
        reset(balances)
        stop=threading.Event();ready=threading.Barrier(3,timeout=15)
        lock_gate=threading.Barrier(2,timeout=15)
        held=threading.Event();release=threading.Event()
        pids={}; snapshots=[]; outcomes=[]; start=time.perf_counter()
        def worker(i):
            tid,src,dst,amt,step=pair[i]
            try:
                with base.connect() as c:
                    c.execute("SELECT set_config('application_name',%s,false)",(f"amlsim_lock_V{v}_T{i+1}",))
                    c.execute("SET deadlock_timeout = '700ms'")
                    pids[i]=c.execute("SELECT pg_backend_pid()").fetchone()[0]
                    ready.wait()
                    with c.transaction():
                        if v==2:
                            c.execute("SELECT id FROM full11.accounts WHERE id=%s FOR UPDATE",(src,))
                            lock_gate.wait()
                        elif i==0:
                            c.execute("SELECT id FROM full11.accounts WHERE id=%s FOR UPDATE",(a,))
                            held.set()
                            assert release.wait(8)
                        else:
                            assert held.wait(8)
                        s=c.execute("SELECT full11.move(%s,%s,%s,%s,%s,false)",(v,uuid.UUID(int=tid),src,dst,amt)).fetchone()[0]
                    outcomes.append(dict(session=i+1,tx_id=tid,pid=pids[i],status=s,sqlstate=""))
            except psycopg.Error as e:
                outcomes.append(dict(session=i+1,tx_id=tid,pid=pids.get(i),status="aborted",sqlstate=e.sqlstate))
        def observer():
            with base.connect() as c:
                ready.wait()
                wanted=list(pids.values())
                deadline=time.perf_counter()+10
                while not stop.is_set() and time.perf_counter()<deadline:
                    acts=c.execute("SELECT pid,application_name,state,wait_event_type,wait_event,pg_blocking_pids(pid) FROM pg_stat_activity WHERE pid=ANY(%s) ORDER BY pid",(wanted,)).fetchall()
                    locks=c.execute("SELECT pid,locktype,mode,granted,relation::regclass::text,page,tuple,transactionid::text FROM pg_locks WHERE pid=ANY(%s) ORDER BY pid,granted,locktype,mode",(wanted,)).fetchall()
                    snap=dict(t_ms=round((time.perf_counter()-start)*1000,3),activity=[dict(zip(["pid","application_name","state","wait_event_type","wait_event","blocking_pids"],r)) for r in acts],locks=[dict(zip(["pid","locktype","mode","granted","relation","page","tuple","transactionid"],r)) for r in locks])
                    snapshots.append(snap)
                    if v==3 and any(x["blocking_pids"] for x in snap["activity"]):release.set()
                    time.sleep(.02)
                release.set()
        with ThreadPoolExecutor(3) as ex:
            obs=ex.submit(observer);fs=[ex.submit(worker,i) for i in (0,1)]
            try:
                for f in fs:f.result(timeout=25)
            finally:stop.set();release.set()
            obs.result(timeout=15)
        outcomes.sort(key=lambda x:x["session"])
        assert len(outcomes)==2,outcomes
        z=base.audit()
        assert all(z[k]==0 for k in ["drift","negative","mismatch","bad_keys","bad_ledger"])
        edges=[(s["t_ms"],x["pid"],x["blocking_pids"],x["wait_event_type"],x["wait_event"]) for s in snapshots for x in s["activity"] if x["blocking_pids"]]
        cycles=sum(len([x for x in s["activity"] if x["blocking_pids"]])==2 for s in snapshots)
        assert edges and any(not l["granted"] for s in snapshots for l in s["locks"]),("no lock wait observed",v)
        if v==2:
            assert sorted(x["status"] for x in outcomes)==["aborted","applied"] and any(x["sqlstate"]=="40P01" for x in outcomes)
            assert cycles>0 and z["commits"]==1
        else:
            assert all(x["status"]=="applied" for x in outcomes) and cycles==0 and z["commits"]==2
        result=dict(v=v,source_pair=[list(r) for r in pair],account_ids=[a,b],deadlock_timeout_ms=700,sample_interval_ms_approx=20,observer_samples=len(snapshots),blocked_observations=len(edges),two_way_blocking_snapshots=cycles,outcomes=outcomes,audit=z,wait_edges=edges,snapshots=snapshots)
        (OUT/f"lock_v{v}.json").write_text(json.dumps(result,indent=2,default=str),encoding="utf-8")
        print("LOCK DONE",json.dumps({k:x for k,x in result.items() if k not in ["wait_edges","snapshots"]}),flush=True)
def main():
    original,trace=load()
    try:
        base.start()
        lock_demos(trace)
        original_replay(original,trace)
    finally:
        if (base.CLUSTER/"data"/"postmaster.pid").exists():base.pg("pg_ctl","-D",base.CLUSTER/"data","-m","fast","-w","stop")
        print("DIAGNOSTIC CLUSTER STOPPED",base.CLUSTER,flush=True)
if __name__=="__main__":main()
