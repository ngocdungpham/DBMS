"""Generate reproducible figures and verified evidence ZIP after all planned runs."""
from pathlib import Path
import csv,json,hashlib,zipfile,subprocess,sys,statistics
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
subprocess.run([sys.executable,str(ROOT/"verify_amlsim.py"),"--source",str(ROOT/"source")],check=True)
verified=json.loads((ROOT/"amlsim_verified.json").read_text(encoding="utf-8"))
assert verified["complete"]
groups=verified["groups"];sample=[g for g in groups if g["kind"]=="sample"];full=[g for g in groups if g["kind"]=="full"]
names={1:"V1 Unsafe read-modify-write",2:"V2 Source-first locking",3:"V3 Ordered locking",4:"V4 Conditional UPDATE",5:"V5 Serializable + retry"}
charts=ROOT/"charts";charts.mkdir(exist_ok=True)
plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,"figure.dpi":150})
for metric,label in [("tps","Committed transfers / second"),("p95_all","P95 all requests (ms)"),("success_pct","Success rate (%)"),("abort_pct","Abort rate (%)"),("retry_pct","Retry rate (%)")]:
    fig,ax=plt.subplots(figsize=(7.8,4.6))
    for v in sorted(names):
        rows=sorted([g for g in sample if g["v"]==v],key=lambda x:x["clients"])
        xs=[g["clients"] for g in rows];ys=[g[metric] for g in rows]
        line,=ax.plot(xs,ys,marker="o",label=names[v],linewidth=1.6)
        if metric=="tps":
            ax.fill_between(xs,[g["tps_min"] for g in rows],[g["tps_max"] for g in rows],alpha=.08,color=line.get_color())
    ax.set_xticks(sorted({g["clients"] for g in sample}));ax.set_xlabel("Concurrent clients")
    ax.set_ylabel(label);ax.set_title("AMLSim funded replay - 1,000 requests/run, 3 repetitions")
    ax.grid(axis="y",alpha=.2);ax.legend(fontsize=8,loc="best")
    if metric.endswith("pct"):ax.set_ylim(bottom=0,top=105 if metric=="success_pct" else None)
    else:ax.set_ylim(bottom=0)
    fig.tight_layout();fig.savefig(charts/(metric+".png"),dpi=200);plt.close(fig)
r16=[g for g in sample if g["clients"]==16];r64=[g for g in sample if g["clients"]==64]
def row(g):
    return f"| V{g['v']} | {g['success_pct']:.2f}% | {g['abort_pct']:.2f}% | {g['retry_pct']:.2f}% | {g['p95_all']:.3f} | {g['tps']:.2f} | {g['drift_runs']}/{g['runs']} | {g['mismatch_max']} |"
lines=["# Kết quả thực nghiệm AMLSim","",
"Đây là thực nghiệm bổ sung độc lập với 90 phép đo pgbench và 15 phép đo Python dùng tải tự sinh. Không gộp các kết quả giữa ba thiết kế thực nghiệm.",
"","## Toàn bộ tập dữ liệu",""]
for g in full:
    lines.append(f"V{g['v']}, {g['clients']} clients: {g['success']:,}/{g['requests']:,} yêu cầu commit; {g['tps']:.2f} TPS; P95 toàn bộ {g['p95_all']:.3f} ms; {g['deadlocks']} deadlock; {g['serializations']} serialization failure; {g['drift_runs']} lần sai lệch tổng tiền; tối đa {g['mismatch_max']} tài khoản sai lệch.")
lines += ["","## So sánh mẫu AMLSim","",
f"Hoàn thành và xác minh {verified['verified_runs']}/{verified['planned_runs']} phép đo, tổng {verified['requests']:,} yêu cầu đo (bao gồm full replay và các mẫu lặp).",
"Mỗi cấu hình mẫu chạy 1.000 yêu cầu, 3 lần lặp. Mỗi lần lặp dùng cùng tập TX_ID giữa các phương pháp và mức đồng thời. TPS/P95 là trung vị các lần chạy; tỷ lệ thành công/abort/retry tính trên tổng số yêu cầu/lần thử. Cột sai tổng tiền biểu thị số lần chạy bị vi phạm; sai TK là số tài khoản sai lệch lớn nhất trong ba lần.",""]
for c,g in [(16,r16),(64,r64)]:
    lines += [f"### {c} clients","","| Chiến lược | Success | Abort | Retry | P95 (ms) | TPS | Sai tổng tiền | Sai TK |","|---|---:|---:|---:|---:|---:|---:|---:|"]+[row(x) for x in g]+[""]
lines += ["## Giới hạn","",
"AMLSim là dữ liệu mô phỏng, không phải dữ liệu ngân hàng thực tế. Dữ liệu được lấy từ bản sao có commit cố định; checksum khớp bản đã tải nhưng chưa đối chiếu bản Dropbox gốc. 121 bản ghi không hợp lệ được loại theo nghiệp vụ. Số dư khởi tạo được điều chỉnh theo tổng tiền gửi đi; mã giao dịch, số tiền, tài khoản gửi/nhận và bước thời gian giữ nguyên. Các giao dịch được phân phối đồng thời không đảm bảo tái tạo chính xác thứ tự hoặc tốc độ thời gian AMLSim. So sánh mẫu 1.000 yêu cầu là phép đo ngắn; full replay mới chỉ chạy V3 một lần, nên không suy rộng rằng V3 luôn nhanh nhất. Các lần chạy V1 commit thành công không đồng nghĩa đúng nghiệp vụ. Xem toàn bộ ma trận trong amlsim_aggregate.csv và các biểu đồ trong charts/."]
(ROOT/"KET_QUA_AMLSIM.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
files=sorted(p for p in ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.name not in {"SHA256SUMS.txt","amlsim_verified_partial.json"} and p.suffix!=".zip")
manifest=ROOT/"SHA256SUMS.txt"
manifest.write_text("".join(hashlib.sha256(p.read_bytes()).hexdigest()+"  "+p.relative_to(ROOT).as_posix()+"\n" for p in files),encoding="utf-8")
out=ROOT.parent/"Nhom11_AMLSim_MinhChung.zip"
with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in files+[manifest]:z.write(p,p.relative_to(ROOT).as_posix())
with zipfile.ZipFile(out) as z:
    assert z.testzip() is None
    for line in manifest.read_text(encoding="utf-8").splitlines():
        sha,name=line.split("  ",1)
        assert hashlib.sha256(z.read(name)).hexdigest()==sha,name
print("ARCHIVE VERIFIED",len(files)+1,"files",out.stat().st_size,"bytes",hashlib.sha256(out.read_bytes()).hexdigest())
