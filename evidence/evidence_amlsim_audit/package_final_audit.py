from pathlib import Path
import csv,json,hashlib,zipfile,sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
bench=json.loads((ROOT/"amlsim_verified.json").read_text(encoding="utf-8"))
diag=json.loads((ROOT/"diagnostics"/"diagnostics_verified.json").read_text(encoding="utf-8"))
assert bench["complete"] and bench["verified_runs"]==35 and diag["original_verified"] and diag["locks_verified"]
groups=bench["groups"]; full=sorted([g for g in groups if g["kind"]=="full"],key=lambda x:x["v"]); sample=[g for g in groups if g["kind"]=="sample"]
assert len(full)==5 and len(sample)==10
charts=ROOT/"charts";charts.mkdir(exist_ok=True)
plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False})
styles=[("o","-"),("s","--"),("^","-."),("D",":"),("x","-")]
for metric,label in [("tps","Committed transfers / second"),("p95_all","P95 all requests (ms)"),("success_pct","Success rate (%)"),("abort_pct","Abort rate (%)"),("retry_pct","Retry rate (%)")]:
    fig,ax=plt.subplots(figsize=(7.6,4.4))
    for v in range(1,6):
        g=sorted((x for x in sample if x["v"]==v),key=lambda x:x["clients"])
        xs=[x["clients"] for x in g];ys=[x[metric] for x in g]
        line,=ax.plot(xs,ys,marker=styles[v-1][0],linestyle=styles[v-1][1],label=f"V{v}",linewidth=1.7)
        if metric=="tps":ax.vlines(xs,[x["tps_min"] for x in g],[x["tps_max"] for x in g],color=line.get_color(),alpha=.4)
    ax.set_xticks([16,64]);ax.set_xlabel("Concurrent clients");ax.set_ylabel(label)
    ax.set_title("AMLSim funded replay - 10,000 requests/run, 3 repetitions")
    ax.grid(axis="y",alpha=.2);ax.legend(ncol=5,fontsize=9);ax.set_ylim(bottom=0,top=105 if metric=="success_pct" else None)
    fig.tight_layout();fig.savefig(charts/(metric+".png"),dpi=180);plt.close(fig)
fig,ax=plt.subplots(figsize=(7.6,4.4))
ax.bar([f"V{x['v']}" for x in full],[x["tps"] for x in full])
ax.set_ylabel("Committed transfers / second");ax.set_title("Full AMLSim replay - 117,412 requests, 16 clients")
ax.grid(axis="y",alpha=.2);fig.tight_layout();fig.savefig(charts/"full_tps.png",dpi=180);plt.close(fig)
def row(g):return f"| V{g['v']} | {g['clients']} | {g['success_pct']:.4f}% | {g['abort_pct']:.4f}% | {g['retry_pct']:.4f}% | {g['p95_all']:.3f} | {g['tps']:.2f} | {g['drift_runs']}/{g['runs']} | {g['mismatch_max']} |"
lines=["# Final research audit - AMLSim","","Verified: "+str(bench["verified_runs"])+" of 35 benchmark runs; "+str(bench["requests"])+" request outcomes, separately from earlier AMLSim survey.","","| Method | Clients | Success | Abort | Retry | P95 ms | TPS | Drift runs | Mismatched accounts max |","|---|---:|---:|---:|---:|---:|---:|---:|---:|"]+[row(g) for g in full]+["","## 10,000 request sample","","| Method | Clients | Success | Abort | Retry | P95 ms | TPS | Drift runs | Mismatched accounts max |","|---|---:|---:|---:|---:|---:|---:|---:|---:|"]+[row(g) for g in sorted(sample,key=lambda x:(x["clients"],x["v"]))]+["","## Original balance replay","",json.dumps(diag["original"],indent=2),"","## Lock observation","",json.dumps(diag["locks"],indent=2),"","Limits: synthetic AMLSim mirror; adjusted funding for benchmark; one full run per method; no production extrapolation; see README."]
(ROOT/"KET_QUA_FINAL_AUDIT.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
manifest=ROOT/"SHA256SUMS.txt"
files=sorted(p for p in ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.name not in {"SHA256SUMS.txt","amlsim_verified_partial.json"} and p.suffix not in {".zip",".b64"})
assert not any(p.name in {".env","init-password.txt","test-auth.txt"} for p in files)
manifest.write_text("".join(hashlib.sha256(p.read_bytes()).hexdigest()+"  "+p.relative_to(ROOT).as_posix()+"\n" for p in files),encoding="utf-8")
out=ROOT.parent/"Nhom11_AMLSim_FinalAudit.zip"
with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in files+[manifest]:z.write(p,p.relative_to(ROOT).as_posix())
with zipfile.ZipFile(out) as z:
    assert z.testzip() is None
    for line in manifest.read_text(encoding="utf-8").splitlines():
        sha,name=line.split("  ",1)
        assert hashlib.sha256(z.read(name)).hexdigest()==sha,name
print("ARCHIVE VERIFIED",len(files)+1,"files",out.stat().st_size,"bytes",hashlib.sha256(out.read_bytes()).hexdigest())
