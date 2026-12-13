# Nhóm 11 · Chuyển tiền đồng thời trên PostgreSQL

## Nội dung bộ minh chứng

- [evidence_v1](evidence_v1/) gồm các kịch bản SQL gốc dùng với pgbench, kết quả 90 lần đo, nhật ký giao dịch thô, đầu ra chuẩn, tệp CSV đối soát, nhật ký kiểm thử chức năng và xử lý đồng thời, cùng báo cáo nhập dữ liệu AMLSim.
- [evidence_v2](evidence_v2/) gồm `schema_full.sql`, `run_full.py`, kết quả 15 lần đo trên lược đồ bốn bảng, 30 ca kiểm thử chức năng, dữ liệu CSV chi tiết theo từng yêu cầu, `original_audit.json` và `full_verified.json`.
- [SHA256SUMS.txt](SHA256SUMS.txt) lưu mã băm để kiểm tra tính toàn vẹn của các tệp. Dữ liệu gốc được giữ nguyên.

## Tái lập thực nghiệm

**Chỉ chạy trên bản sao của bộ minh chứng. Tuyệt đối không dùng cơ sở dữ liệu cá nhân hoặc cơ sở dữ liệu đang phục vụ hệ thống thực tế.**

Sử dụng Windows, PostgreSQL Server 17 (nhóm dùng phiên bản 17.12), Python 3.13.17 và psycopg 3.3.9. Nếu PostgreSQL được cài ở vị trí khác, hãy sửa đường dẫn `PG` trong bản sao của `run_full.py`. Tài khoản chạy chương trình cần có quyền tạo và khởi động cụm PostgreSQL.

Kiểm tra cổng `55482` còn trống trước khi chạy. Chương trình Python tạo một cụm PostgreSQL mới trong thư mục tạm, chỉ nhận kết nối từ `localhost` và dùng cơ chế xác thực SCRAM. Mỗi lần chạy, chương trình tạo một mật khẩu ngẫu nhiên mới và dừng cụm trong khối `finally`. Bộ minh chứng không chứa mật khẩu. Trong lúc đo, tránh chạy các tác vụ khác.

Mở PowerShell tại thư mục chứa `evidence_v2` và chạy các lệnh sau.

```powershell
python -m pip install "psycopg[binary]==3.3.9"
Copy-Item evidence_v2 evidence_replay -Recurse
Set-Location evidence_replay
python run_full.py --seconds 5 --warmup 2 --reps 3 --clients 16 --workloads 2
python verify_full.py
```

### Cách tạo tải và đo hiệu năng

Nhóm dùng tải tự sinh có kiểm soát. Trước mỗi lần đo, chương trình đặt lại cả bốn bảng. Với kịch bản W2, xác suất chọn một tài khoản trong nhóm 10 tài khoản có tần suất truy cập cao là 80%.

Mỗi máy khách chờ yêu cầu trước hoàn tất rồi mới gửi yêu cầu tiếp theo. Mỗi yêu cầu giữ nguyên UUID qua tối đa 3 lần thực hiện, kể cả lần đầu. Khi gặp lỗi `40001` hoặc `40P01`, chương trình chờ một khoảng thời gian có độ trễ ngẫu nhiên rồi thử lại. Thời gian đo bao gồm cả các lần thử lại và những yêu cầu cuối cùng vẫn thất bại. Chương trình đối chiếu tất cả các hàng đã ghi nhận và cả hai bút toán của từng giao dịch.

Đợt đo ban đầu dùng pgbench và lược đồ `bench11`. Hai đợt đo khác nhau về lược đồ và chương trình gửi yêu cầu, vì vậy cần báo cáo kết quả riêng. Để tái lập đợt đầu, hãy làm theo [hướng dẫn của đợt đo ban đầu](evidence_v1/README.txt) trên một cụm mới dùng cổng `55481`. Các kịch bản này cần tệp `test-auth.txt` do người chạy tự tạo trên máy. Không đưa tệp này hoặc bất kỳ thông tin đăng nhập nào vào gói minh chứng.

## Kiểm chứng kết quả đã lưu khi không chạy PostgreSQL

Từ thư mục `evidence_v2`, chạy hai lệnh sau.

```powershell
python verify_full.py
python verify_original.py --old ../evidence_v1
```

Lệnh thứ hai tính lại các chỉ số hiệu năng và số lượng yêu cầu từ nhật ký thô của pgbench. Kịch bản ban đầu đã ghi lại các trường kiểm tra tính toàn vẹn. Chỉ dựa vào nhật ký độ trễ thì không thể tái dựng độc lập các trường này.

Để đối chiếu thêm mã băm của dữ liệu AMLSim trên máy, truyền cho tùy chọn `--data` đường dẫn đến thư mục chứa `accounts.csv`, `transactions.csv` và `alerts.csv`. Tệp `import_report.json` ghi mã phiên bản cố định của [bản sao trên Hugging Face](https://huggingface.co/dingyiz/AMLSim/tree/27951866ae479ea394d9e348c2823401402564f7/sample_data/1Kvertices-100Kedges). Dữ liệu có nguồn từ [IBM AMLSim](https://github.com/IBM/AMLSim). Nhóm không có mã băm của bản gốc trên Dropbox để đối chiếu. Trong hai đợt đo tải tự sinh này, nhóm đã chuẩn bị dữ liệu AMLSim nhưng chưa dùng để đo hiệu năng.

## Nộp bài

Nộp báo cáo PDF cùng gói minh chứng. Tại thời điểm lập hướng dẫn gốc, nhóm chưa đăng gói này lên GitHub hoặc SharePoint. Khi nộp bài, hãy tải gói lên thư mục của môn học và kiểm tra quyền truy cập của giảng viên. Không tải lên mật khẩu hoặc dữ liệu của cụm PostgreSQL tạm.
