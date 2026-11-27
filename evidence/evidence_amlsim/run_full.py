import argparse, csv, json, math, os, random, secrets, statistics, subprocess, tempfile, time, uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
import psycopg

ROOT=Path(__file__).resolve().parent
PG=Path(r"C:\Program Files\PostgreSQL\17\bin")
PORT=55482
N=1000
BAL=1_000_000_000
MAX_TRIES=3
NAMESPACE=uuid.UUID("6fb52172-90cd-4015-8c7a-ec1ea34a1a11")
RETRY={"40001","40P01"}
PASSWORD=secrets.token_urlsafe(32)
ENV={**os.environ,"PGPASSWORD":PASSWORD}
CLUSTER=Path(tempfile.gettempdir())/("nhom11_full11_"+uuid.uuid4().hex[:12])
CLUSTER.mkdir()
def pg(cmd,*args,**kwargs):
    return subprocess.run([str(PG/(cmd+".exe")),*map(str,args)],env=ENV,check=True,**kwargs)
def connect():
    return psycopg.connect(host="127.0.0.1",port=PORT,dbname="banking_concurrency",user="nhom11",password=PASSWORD,autocommit=True,options="-c deadlock_timeout=100ms -c statement_timeout=10000")
def start():
    pw=CLUSTER/"init-password.txt"
    pw.write_text(PASSWORD+"\n",encoding="ascii")
    try:
        pg("initdb","-D",CLUSTER/"data","-U","nhom11","-A","scram-sha-256","--pwfile",pw,"--encoding=UTF8","--no-locale",stdout=subprocess.DEVNULL)
    finally:
        pw.unlink(missing_ok=True)
    pg("pg_ctl","-D",CLUSTER/"data","-l",CLUSTER/"server.log","-o",f"-p {PORT} -h 127.0.0.1","-w","-t",30,"start")
    pg("createdb","-h","127.0.0.1","-p",PORT,"-U","nhom11","banking_concurrency")
    with connect() as c:
        c.execute((ROOT/"schema_full.sql").read_text(encoding="utf-8"))
        meta={k:c.execute("SHOW "+k).fetchone()[0] for k in ["server_version","max_connections","shared_buffers","fsync","synchronous_commit","deadlock_timeout","statement_timeout"]}
        meta.update(port=PORT,accounts=N,opening_balance=BAL,driver=psycopg.__version__,python=__import__("sys").version,started_at=time.strftime("%Y-%m-%d %H:%M:%S %z"),cluster="disposable, localhost only")
        (ROOT/"environment.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
def reset(n=N,bal=BAL):
    with connect() as c,c.transaction():
        c.execute("TRUNCATE full11.ledger_entries, full11.transfers, full11.request_keys, full11.accounts")
        c.execute("INSERT INTO full11.accounts SELECT i,%s,%s FROM generate_series(1,%s) i",(bal,bal,n))
def audit():
    with connect() as c:
        cur=c.execute("SELECT * FROM full11.audit")
        return dict(zip([d.name for d in cur.description],map(int,cur.fetchone())))
def invoke(c,v,rid,src,dst,amt,inject=False):
    with c.transaction():
        c.execute("SET TRANSACTION ISOLATION LEVEL "+("SERIALIZABLE" if v==5 else "READ COMMITTED"))
        return c.execute("SELECT full11.move(%s,%s,%s,%s,%s,%s)",(v,rid,src,dst,amt,inject)).fetchone()[0]
def run_one(c,v,rid,src,dst,amt,rng):
    begin=time.perf_counter_ns()
    errors=[]
    for attempt in range(1,MAX_TRIES+1):
        try:
            status=invoke(c,v,rid,src,dst,amt)
            break
        except psycopg.Error as e:
            state=e.sqlstate or "unknown"; errors.append(state)
            if state not in RETRY:
                status="rejected" if state in {"P0001","22023"} else "unexpected_error"
                break
            if attempt==MAX_TRIES:
                status="retry_exhausted"; break
            time.sleep(rng.uniform(0.0005,0.002)*2**(attempt-1))
    return (str(rid),src,dst,amt,status,attempt,";".join(errors),(time.perf_counter_ns()-begin)/1e6)
def tests():
    out=[]
    for v in range(1,6):
        reset(3,150000)
        rid=uuid.uuid5(NAMESPACE,f"test-{v}")
        with connect() as c:
            try: invoke(c,v,rid,1,2,100000,True)
            except psycopg.Error as e:
                assert e.sqlstate=="P0002" and "injected failure" in str(e),str(e)
            else: raise AssertionError("E02 did not abort")
        z=audit()
        assert z["drift"]==z["mismatch"]==z["keys"]==z["commits"]==z["entries"]==0,z
        out.append(dict(v=v,test="E02",status="PASS",sqlstate="P0002",**z))
        # Both threads send exactly the same id/payload, starting concurrently.
        gate=Barrier(2)
        def duplicate(i):
            with connect() as c:
                gate.wait(timeout=10)
                return run_one(c,v,rid,1,2,100000,random.Random(i))
        with ThreadPoolExecutor(2) as ex: rows=list(ex.map(duplicate,[0,1]))
        assert sorted(x[4] for x in rows)==["already_processed","applied"],rows
        z=audit()
        assert z["drift"]==z["mismatch"]==z["bad_keys"]==z["bad_ledger"]==z["negative"]==0 and z["keys"]==z["commits"]==1 and z["entries"]==2,z
        out.append(dict(v=v,test="E08",status="PASS",requests=rows,**z))
        with connect() as c:
            for label,code,args in [("payload_conflict","22023",(rid,1,2,99999)),("E09","P0001",(uuid.uuid4(),1,3,60000)),("self_transfer","22023",(uuid.uuid4(),1,1,1)),("zero_amount","22023",(uuid.uuid4(),1,3,0))]:
                try: invoke(c,v,*args)
                except psycopg.Error as e: assert e.sqlstate==code,(label,e.sqlstate,str(e))
                else: raise AssertionError(label)
                assert audit()==z,(label,audit(),z)
                out.append(dict(v=v,test=label,status="PASS",sqlstate=code,**z))
        print(f"PASS functional V{v}: 6 tests",flush=True)
    (ROOT/"functional_full.json").write_text(json.dumps(out,indent=2),encoding="utf-8")
def q95(values):
    if not values: return None
    values=sorted(values)
    return round(values[math.ceil(len(values)*0.95)-1],3)
def trial(v,w,clients,rep,seconds,phase):
    gate=Barrier(clients+1,timeout=30)
    state={}
    seed=20261126+rep
    def worker(i):
        rng=random.Random(seed*1000+i)
        jitter=random.Random(seed*1000+i+12345)
        records=[]
        with connect() as c:
            gate.wait()
            while time.perf_counter()<state["deadline"]:
                n=10 if w==2 and rng.random()<.8 else N
                src=rng.randint(1,n); dst=1+(src-1+rng.randint(1,n-1))%n
                amt=rng.randint(100,1000)
                rid=uuid.uuid5(NAMESPACE,f"{phase}-{w}-{clients}-{rep}-{i}-{len(records)}")
                records.append(run_one(c,v,rid,src,dst,amt,jitter))
        return records
    # Set start/deadline in barrier action to exclude connection setup.
    def clock():
        state["start"]=time.perf_counter(); state["deadline"]=state["start"]+seconds
    gate._action=clock
    with ThreadPoolExecutor(clients) as ex:
        futures=[ex.submit(worker,i) for i in range(clients)]
        gate.wait()
        rows=[r for f in futures for r in f.result()]
    elapsed=time.perf_counter()-state["start"]
    z=audit()
    counts=Counter(r[4] for r in rows)
    attempts=sum(r[5] for r in rows)
    errors=Counter(s for r in rows for s in r[6].split(";") if s)
    applied=counts["applied"]; replay=counts["already_processed"]
    assert z["commits"]==applied and z["keys"]==applied and z["entries"]==2*applied,z
    assert not counts["unexpected_error"] and not counts["rejected"],counts
    assert z["negative"]==z["bad_keys"]==z["bad_ledger"]==0,z
    if v!=1: assert z["drift"]==z["mismatch"]==0,z
    if phase=="measure":
        tag=f"w{w}_v{v}_c{clients}_r{rep}"
        with (ROOT/(tag+".csv")).open("w",newline="",encoding="utf-8") as f:
            wr=csv.writer(f);wr.writerow(["request_id","sender","receiver","amount","status","attempts","abort_sqlstates","latency_ms"]);wr.writerows(rows)
    return dict(w=w,v=v,clients=clients,rep=rep,seed=seed,phase=phase,seconds=seconds,elapsed=round(elapsed,6),requests=len(rows),success=applied+replay,failed=counts["retry_exhausted"],attempts=attempts,aborts=sum(errors.values()),deadlocks=errors["40P01"],serializations=errors["40001"],retried=sum(r[5]>1 for r in rows),retries=attempts-len(rows),success_pct=round(100*(applied+replay)/len(rows),4),abort_pct=round(100*sum(errors.values())/attempts,4),retry_pct=round(100*sum(r[5]>1 for r in rows)/len(rows),4),p95_all=q95([r[7] for r in rows]),p95_success=q95([r[7] for r in rows if r[4] in {"applied","already_processed"}]),tps=round(applied/elapsed,4),**z)
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--seconds",type=int,default=8)
    ap.add_argument("--warmup",type=int,default=2)
    ap.add_argument("--reps",type=int,default=3)
    ap.add_argument("--clients",type=int,nargs="+",default=[16])
    ap.add_argument("--workloads",type=int,nargs="+",default=[2])
    ap.add_argument("--variants",type=int,nargs="+",default=[1,2,3,4,5])
    args=ap.parse_args()
    try:
        start();tests()
        with (ROOT/"full_summary.csv").open("w",newline="",encoding="utf-8") as f:
            writer=None
            for rep in range(1,args.reps+1):
                for c in args.clients:
                    for w in args.workloads:
                        for v in args.variants[rep-1:]+args.variants[:rep-1]:
                            reset();trial(v,w,c,rep,args.warmup,"warmup")
                            reset();row=trial(v,w,c,rep,args.seconds,"measure")
                            if writer is None: writer=csv.DictWriter(f,fieldnames=row.keys());writer.writeheader()
                            writer.writerow(row);f.flush()
                            print(json.dumps(row),flush=True)
    finally:
        if (CLUSTER/"data"/"postmaster.pid").exists():
            pg("pg_ctl","-D",CLUSTER/"data","-m","fast","-w","stop")
        print("Disposable cluster stopped; local data at "+str(CLUSTER),flush=True)
if __name__=="__main__": main()
