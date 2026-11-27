from pathlib import Path
from collections import Counter
import csv, math, json, statistics, uuid
ROOT=Path(__file__).resolve().parent
summary=list(csv.DictReader((ROOT/"full_summary.csv").open(encoding="utf-8")))
assert len(summary)==15 and len({(x["w"],x["v"],x["clients"],x["rep"]) for x in summary})==15
tests=json.loads((ROOT/"functional_full.json").read_text(encoding="utf-8"))
assert len(tests)==30 and all(t["status"]=="PASS" for t in tests)
for t in tests:
    assert all(t[k]==0 for k in ("drift","negative","mismatch","bad_keys","bad_ledger"))
    if t["test"]=="E02":
        assert (t["keys"],t["commits"],t["entries"])==(0,0,0)
    if t["test"]=="E08":
        assert (t["keys"],t["commits"],t["entries"])==(1,1,2)
        assert sorted(r[4] for r in t["requests"])==["already_processed","applied"]
        assert len({r[0] for r in t["requests"]})==1
def p95(values):
    vals=sorted(values)
    return vals[math.ceil(.95*len(vals))-1]
def near(a,b,tol=.0011):
    assert abs(float(a)-float(b))<tol,(a,b)
groups={}
ns=uuid.UUID("6fb52172-90cd-4015-8c7a-ec1ea34a1a11")
for x in summary:
    v,w,c,rep=map(int,(x["v"],x["w"],x["clients"],x["rep"]))
    tag=f"w{w}_v{v}_c{c}_r{rep}"
    rows=list(csv.DictReader((ROOT/(tag+".csv")).open(encoding="utf-8")))
    requests=len(rows)
    assert requests==int(x["requests"]) and len({r["request_id"] for r in rows})==requests,tag
    applied=sum(r["status"]=="applied" for r in rows)
    failed=sum(r["status"]=="retry_exhausted" for r in rows)
    assert applied+failed==requests
    attempts=sum(int(r["attempts"]) for r in rows)
    aborts=Counter(code for r in rows for code in r["abort_sqlstates"].split(";") if code)
    retried=sum(int(r["attempts"])>1 for r in rows)
    for r in rows:
        a=int(r["attempts"])
        assert 1<=a<=3 and len([s for s in r["abort_sqlstates"].split(";") if s])==a-(r["status"]=="applied")
        assert int(r["sender"])!=int(r["receiver"]) and 100<=int(r["amount"])<=1000
    for k,val in {"requests":requests,"success":applied,"failed":failed,"attempts":attempts,"aborts":sum(aborts.values()),"deadlocks":aborts["40P01"],"serializations":aborts["40001"],"retried":retried,"retries":attempts-requests,"keys":applied,"commits":applied,"entries":2*applied}.items():
        assert int(x[k])==val,(tag,k,x[k],val)
    near(x["p95_all"],p95([float(r["latency_ms"]) for r in rows]))
    near(x["p95_success"],p95([float(r["latency_ms"]) for r in rows if r["status"]=="applied"]))
    near(x["tps"],applied/float(x["elapsed"]),.002)
    for k,val in {"success_pct":100*applied/requests,"abort_pct":100*sum(aborts.values())/attempts,"retry_pct":100*retried/requests}.items():near(x[k],val)
    assert int(x["s1"])-int(x["s0"])==int(x["drift"])
    assert all(int(x[k])==0 for k in ("negative","bad_keys","bad_ledger"))
    if v!=1:assert int(x["drift"])==int(x["mismatch"])==0
    groups.setdefault(v,[]).append(x)
out=[]
for v,g in sorted(groups.items()):
    def total(k):return sum(int(x[k]) for x in g)
    def med(k):return statistics.median(float(x[k]) for x in g)
    def mi(k):return min(float(x[k]) for x in g)
    def ma(k):return max(float(x[k]) for x in g)
    out.append(dict(v=v,runs=len(g),requests=total("requests"),success=total("success"),failed=total("failed"),success_pct=100*total("success")/total("requests"),abort_pct=100*total("aborts")/total("attempts"),retry_pct=100*total("retried")/total("requests"),tps=med("tps"),tps_min=mi("tps"),tps_max=ma("tps"),p95_all=med("p95_all"),p95_success=med("p95_success"),deadlocks=total("deadlocks"),serializations=total("serializations"),drift_runs=sum(int(x["drift"])!=0 for x in g),drift_max=max(abs(int(x["drift"])) for x in g),mismatch_max=max(int(x["mismatch"]) for x in g),bad_keys=total("bad_keys"),bad_ledger=total("bad_ledger"),negative=total("negative")))
result=dict(runs=len(summary),functional_pass=len(tests),requests=sum(x["requests"] for x in out),groups=out)
(ROOT/"full_verified.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
print(json.dumps(result,indent=2))
