from pathlib import Path
import csv, math, re, json, hashlib, argparse
from collections import Counter
from statistics import median
ROOT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser()
ap.add_argument("--old",type=Path,default=ROOT.parent/"evidence_v1")
ap.add_argument("--data",type=Path,default=None)
args=ap.parse_args()
OLD=args.old.resolve()
DATA=args.data
def read_text(p):
    b=p.read_bytes()
    return b.decode("utf-16") if b.startswith((b"\xff\xfe",b"\xfe\xff")) else b.decode("utf-8-sig")
rows=list(csv.DictReader((OLD/"summary.csv").open(encoding="utf-8-sig")))
assert len(rows)==90 and len({(r["workload"],r["v"],r["clients"],r["rep"]) for r in rows})==90
groups={}
fail=[]
for r in rows:
    w,v,c,rep=(int(r[k]) for k in ["workload","v","clients","rep"])
    tag=f"w{w}_v{v}_c{c}_r{rep}"
    p=OLD/"pgbench"
    fields=[line.split() for f in p.glob(tag+".pglog*") for line in read_text(f).splitlines() if line.strip()]
    times=sorted(int(f[2]) for f in fields if f[2].isdigit())
    count=Counter(f[2] for f in fields if not f[2].isdigit())
    total=len(fields); processed=int(r["processed"]); failed=int(r["failed"])
    retries=sum(int(f[6]) for f in fields if len(f)>6)
    retried=sum(int(f[6])>0 for f in fields if len(f)>6)
    p95=times[math.ceil(.95*len(times))-1]/1000
    raw=read_text(p/(tag+".out"))
    def metric(pattern):
        m=re.search(pattern,raw)
        return float(m.group(1)) if m else 0
    checks={"requests":total==100*c==processed+failed,
      "processed":len(times)==processed==int(r["commits"])==metric(r"actually processed: (\d+)"),
      "failed":sum(count.values())==failed==metric(r"number of failed transactions: (\d+)"),
      "serialization":count["serialization"]==int(r["40001_final"]),
      "deadlock":count["deadlock"]==int(r["40P01_final"]),
      "retry_count":retries==int(r["retries"])==metric(r"total number of retries: (\d+)"),
      "retried":retried==int(r["retried"])==metric(r"number of transactions retried: (\d+)"),
      "p95":abs(p95-float(r["p95"]))<.00051,
      "tps":abs(float(r["tps"])-metric(r"(?m)^tps = ([\d.]+)"))<.000001,
      "schema_script": (p/(tag+".sql")).exists()}
    if not all(checks.values()): fail.append({"run":tag,"checks":checks,"failure_log":dict(count)})
    g=groups.setdefault((w,v,c),[])
    g.append(dict(total=total,processed=processed,failed=failed,retries=retries,retried=retried,tps=float(r["tps"]),p95=p95,drift=int(r["drift"]),negative=int(r["negative"]),mismatch=int(r["mismatch"])))
out=[]
for (w,v,c),g in sorted(groups.items()):
    n=sum(x["total"] for x in g); retries=sum(x["retries"] for x in g); failed=sum(x["failed"] for x in g)
    out.append(dict(w=w,v=v,clients=c,success_pct=100*sum(x["processed"] for x in g)/n,abort_pct=100*(failed+retries)/(n+retries),retry_pct=100*sum(x["retried"] for x in g)/n,tps=median(x["tps"] for x in g),tps_min=min(x["tps"] for x in g),tps_max=max(x["tps"] for x in g),p95=median(x["p95"] for x in g),p95_min=min(x["p95"] for x in g),p95_max=max(x["p95"] for x in g),drift_runs=sum(x["drift"]!=0 for x in g),mismatch_runs=sum(x["mismatch"]!=0 for x in g),negative_runs=sum(x["negative"]!=0 for x in g)))
source=json.loads((OLD/"import_report.json").read_text(encoding="utf-8-sig"))
checksums=[]
for f in source["source_files"]:
    p=DATA/f["filename"] if DATA is not None else None
    sha=hashlib.sha256(p.read_bytes()).hexdigest() if p is not None and p.exists() else None
    checksums.append({"filename":f["filename"],"recorded":f["sha256"],"actual":sha,"match":(sha==f["sha256"]) if sha is not None else None})
result={"runs":len(rows),"raw_log_checks_passed":len(rows)-len(fail),"discrepancies":fail,"source_checksums":checksums,"groups":out,"scope":"Raw logs verify performance metrics and processed counts; drift and mismatch are stored audit results, not independently reconstructed from old logs."}
(ROOT/"original_audit.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
print(json.dumps({"runs":len(rows),"passed":len(rows)-len(fail),"discrepancies":fail[:4],"source_checksums":checksums},indent=2))
