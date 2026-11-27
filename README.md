# Nhóm 11 · Toàn vẹn dữ liệu chuyển tiền đồng thời với PostgreSQL

Đề tài kiểm chứng tính đúng đắn và hiệu năng của năm chiến lược chuyển tiền trên PostgreSQL 17. Mỗi lần ghi nhận chuyển tiền được đối chiếu với số dư từng tài khoản, mã yêu cầu UUID và hai bút toán ghi nợ, ghi có. Báo cáo PDF được nộp riêng trên SharePoint của môn học.

## Kết quả chính

- V1 đọc số dư rồi ghi giá trị tuyệt đối. Trong lần phát lại toàn bộ AMLSim có cấp đủ vốn, cả 117.412 giao dịch đều commit nhưng 526 tài khoản có số dư sai.
- V3 khóa theo thứ tự ID. Trong lần phát lại toàn bộ thuộc đợt mở rộng, V3 đạt 2.531,16 TPS, P95 9,66 ms và không phát hiện sai lệch. Quan sát hai yêu cầu ngược chiều ghi nhận vòng chờ ở V2 và chờ một chiều ở V3.
- Khi phát lại tuần tự bằng V3 với số dư AMLSim nguyên trạng, 9.977 yêu cầu được ghi nhận, 107.435 bị từ chối vì thiếu tiền và số dư cuối khớp mô hình đối chiếu độc lập.
- E12 dùng cùng đường cập nhật để đối chiếu snapshot ở ba mức cô lập. E13 minh họa ghi lệch ở `REPEATABLE READ` với quy tắc quỹ dự phòng nhiều hàng.

Các đợt đo dùng thiết kế khác nhau. Xem [kết quả Final Audit](evidence/evidence_amlsim_audit/KET_QUA_FINAL_AUDIT.md) và [khảo sát AMLSim](evidence/evidence_amlsim/KET_QUA_AMLSIM.md) để đọc đúng phạm vi của từng số liệu.

## Mã nguồn, dữ liệu và minh chứng

| Hạng mục | Mã và hồ sơ | Gói ZIP |
| --- | --- | --- |
| Tải tự sinh | [pgbench và SQL hai phiên](evidence/evidence_v1/) · [schema bốn bảng, runner Python, 30 ca kiểm thử](evidence/evidence_v2/) | [Nhom11_MinhChung_Final.zip](evidence/Nhom11_MinhChung_Final.zip) |
| AMLSim khảo sát | [Dữ liệu, mã, 76 lần đo và biểu đồ](evidence/evidence_amlsim/) | [Nhom11_AMLSim_MinhChung.zip](evidence/Nhom11_AMLSim_MinhChung.zip) |
| AMLSim mở rộng | [35 lần đo và mã kiểm chứng](evidence/evidence_amlsim_audit/) · [CSV nguồn](evidence/evidence_amlsim_audit/source/) · [chẩn đoán số dư gốc và khóa](evidence/evidence_amlsim_audit/diagnostics/) | [Nhom11_AMLSim_FinalAudit.zip](evidence/Nhom11_AMLSim_FinalAudit.zip) |
| Xác minh ngày 26/11/2026 | [Log, kết quả JSON, ảnh terminal và kịch bản E12/E13](evidence/evidence_live_rr/) | [Nhom11_MinhChung_XacMinh_20261126.zip](evidence/Nhom11_MinhChung_XacMinh_20261126.zip) |
| Demo PostgreSQL Chương 2 | [Kịch bản psql, backup/restore và ảnh từ báo cáo](demo/postgresql/) | [Nhom11_TaiLieuBoSung.zip](evidence/Nhom11_TaiLieuBoSung.zip) |
| Demo DataGrip | [Kịch bản thiết lập, đối soát và quan sát khóa](demo/datagrip/) | [Nhom11_DataGripDemo_MinhChung.zip](evidence/Nhom11_DataGripDemo_MinhChung.zip) |

Danh mục [SHA-256 cho sáu gói ZIP](evidence/SHA256_ARCHIVES.txt) xác định các tệp được nộp. Ba gói benchmark giữ nguyên từ bộ minh chứng của nhóm. Ba gói còn lại tập hợp lại log và ảnh đã có, kèm kịch bản tái lập được ghi rõ trong từng README.

## Kiểm chứng ngoại tuyến

Các trình kiểm chứng đọc CSV và log đã lưu bằng thư viện chuẩn Python. Chúng ghi lại tệp tổng hợp, nên chạy trên bản sao của repo nếu cần giữ nguyên SHA-256 của minh chứng.

```powershell
Set-Location evidence/evidence_v2
python verify_original.py --old ../evidence_v1 --data ../evidence_amlsim_audit/source
python verify_full.py
Set-Location ../evidence_amlsim
python verify_amlsim.py --source source
Set-Location ../evidence_amlsim_audit
python verify_amlsim.py --source source
python verify_diagnostics.py
```

## Tái lập demo và thực nghiệm

Môi trường đo được ghi nhận là Windows, PostgreSQL 17.12, Python 3.13.17 và psycopg 3.3.9. Chạy các benchmark trên bản sao. Các runner sử dụng cụm PostgreSQL tạm trên localhost. Nếu cài PostgreSQL ở đường dẫn khác, cập nhật biến `PG` trong bản sao của `run_full.py`.

1. Làm quen với [cài đặt, CRUD, phân quyền, hoàn tác và sao lưu](demo/postgresql/README.md).
2. Chạy [demo chuyển tiền V3 và quan sát phiên chờ qua DataGrip](demo/datagrip/README.md), hoặc dùng các [kịch bản psql hai phiên](evidence/evidence_v1/README.txt).
3. Xem [hướng dẫn thực nghiệm tải tự sinh](evidence/README.md) và [hướng dẫn AMLSim mở rộng](evidence/evidence_amlsim_audit/README.md). Từ bản sao của thư mục `evidence/evidence_amlsim_audit`, chạy:

   ```powershell
   python -m pip install "psycopg[binary]==3.3.9"
   python run_amlsim.py --source source --sample 10000 --reps 3 --clients 16 64 --full-variants 1 2 3 4 5 --full-clients 16
   python verify_amlsim.py --source source
   python run_diagnostics.py
   python verify_diagnostics.py
   ```

4. Từ bản sao của `evidence/evidence_live_rr`, chạy `python run_live_rr.py` để tái lập E12/E13. Sau khi hoàn tất, đối chiếu `rr_results.json` với hồ sơ đã lưu.

AMLSim là dữ liệu ngân hàng mô phỏng. Nguồn mirror, commit cố định, checksum và các điều chỉnh số dư được ghi trong [dataset.json](evidence/evidence_amlsim_audit/dataset.json).
