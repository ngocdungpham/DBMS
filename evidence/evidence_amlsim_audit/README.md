# Nhóm 11 · Kiểm chứng kết quả thực nghiệm AMLSim mở rộng

Đợt mở rộng này độc lập với đợt khảo sát AMLSim gồm 76 lần đo và các thực nghiệm tải tự sinh trước đó. Cần phân tích riêng kết quả của từng đợt.

## Thiết kế thực nghiệm

### Môi trường và dữ liệu

Nhóm dùng Windows, PostgreSQL 17.12, Python 3.13.17, psycopg 3.3.9 và lược đồ bốn bảng `full11`. Cụm PostgreSQL tạm dành riêng cho phép đo hiệu năng chạy trên `localhost` ở cổng `55484`. Các thử nghiệm chẩn đoán dùng một cụm riêng ở cổng `55485`.

Dữ liệu AMLSim lấy từ bản sao cố định của bộ `1Kvertices-100Kedges`, có thông tin nguồn trong [dataset.json](dataset.json). Nhóm giữ nguyên các tệp CSV nguồn cùng mã giao dịch `TX_ID`, tài khoản gửi, tài khoản nhận, số tiền và bước mô phỏng. Sau khi loại 3 dòng có số tiền không dương và 118 dòng chuyển tiền cho chính mình, còn **117.412 yêu cầu hợp lệ**.

Số tiền được chuyển đổi chính xác sang số nguyên, với mỗi đơn vị lưu trữ bằng 1/100 đơn vị của dữ liệu nguồn. Nhóm không giả định loại tiền tệ và không có mã băm của bản gốc trên Dropbox của IBM để đối chiếu.

### Phát lại giao dịch sau khi cấp đủ vốn

Với mỗi tài khoản, nhóm chọn giá trị lớn hơn giữa số dư gốc và tổng số tiền chuyển đi hợp lệ trong toàn bộ chuỗi giao dịch làm số dư đầu kỳ. Tệp `funding.csv` lưu riêng các giá trị gốc.

| Phạm vi | Số máy khách đồng thời | Số lần đo |
| --- | --- | --- |
| Toàn bộ 117.412 yêu cầu hợp lệ | 16 | Mỗi chiến lược V1–V5 chạy một lần, tổng cộng 5 lần đo. |
| Mẫu 10.000 yêu cầu khác nhau trong mỗi lần đo | 16 và 64 | Mỗi chiến lược chạy 3 lần ở mỗi mức tải, tổng cộng 30 lần đo. |

Với mỗi giá trị khởi tạo bộ sinh số ngẫu nhiên, cả 5 chiến lược và cả hai mức tải đều dùng cùng một mẫu yêu cầu. Chương trình sắp xếp yêu cầu theo bước mô phỏng rồi theo `TX_ID` và phân phối luân phiên cho các máy khách. Mỗi máy khách chờ nhận kết quả rồi mới gửi yêu cầu tiếp theo. Thời điểm gửi không phụ thuộc vào dòng thời gian của AMLSim.

Trước mỗi lần đo, chương trình khởi động riêng với 256 yêu cầu rồi đặt lại trạng thái. Các chiến lược đều giới hạn mỗi yêu cầu ở 3 lần thực hiện, kể cả lần đầu, và dùng cùng cơ chế chờ có độ trễ ngẫu nhiên. Khi gặp lỗi `40001` hoặc `40P01`, chương trình thử lại với cùng UUID. Có thể khôi phục `TX_ID` từ UUID này.

### Chỉ số và cách kiểm chứng

- **Thành công** nghĩa là giao dịch chuyển tiền đã được xác nhận (`COMMIT`). Cần kiểm tra thêm dữ liệu để kết luận giao dịch có đúng về mặt nghiệp vụ hay không.
- **Thông lượng (TPS)** bằng số giao dịch đã xác nhận chia cho thời gian đo tính bằng giây. **P95** tính trên độ trễ đến khi có kết quả cuối cùng của mọi yêu cầu, bao gồm thời gian thử lại và cả những yêu cầu đã hết lượt thử.
- **Tỷ lệ thành công, hủy và thử lại** được tính từ số đếm cộng gộp. Nhóm báo cáo trung vị và khoảng từ giá trị nhỏ nhất đến lớn nhất quan sát được qua các lần lặp. Khoảng này không phải là khoảng tin cậy.
- **Kiểm chứng độc lập.** Chương trình kiểm chứng đối chiếu từng yêu cầu trong phép đo với CSV gốc, tính lại các số đếm, P95, thông lượng, số bút toán và số dư kỳ vọng. Trong khi chạy, chương trình thực nghiệm kiểm tra nội dung thực tế của các giao dịch đã ghi nhận và tất cả các điều kiện bất biến.

## Thử nghiệm chẩn đoán

### Phát lại với số dư gốc

V3 xử lý tuần tự toàn bộ yêu cầu hợp lệ với số dư đầu kỳ giữ nguyên. Mỗi lần chuyển tiền là một giao dịch SQL riêng, tự động xác nhận khi thành công. Thứ tự thực hiện tuân thủ nghiêm ngặt bước mô phỏng rồi đến `TX_ID`.

Mô hình đối chiếu độc lập viết bằng Python chỉ từ chối yêu cầu khi tài khoản không đủ tiền. Nhóm đối chiếu chính xác số dư cuối kỳ và danh sách mã giao dịch đã ghi nhận, đồng thời kiểm tra xem có bút toán nào không gắn với giao dịch đã ghi nhận hay không. Yêu cầu bị từ chối vì thiếu tiền không được tính là lỗi xử lý đồng thời.

### Quan sát khóa

Nhóm chọn một cặp yêu cầu chuyển tiền ngược chiều có trong dữ liệu AMLSim và ghi lại thông tin từ `pg_stat_activity`, `pg_blocking_pids` và `pg_locks`. Riêng phần minh họa khóa đặt `deadlock_timeout` ở mức **700 ms** để kịp ghi lại trạng thái các phiên. Các phép đo hiệu năng dùng **100 ms**. Kịch bản quan sát khóa có trình tự cố định và chỉ dùng để minh họa cơ chế khóa.

## Tái lập thực nghiệm

**Chạy trên bản sao của thư mục này vì chương trình sẽ ghi đè các tệp kết quả trong thư mục làm việc.**

Cài PostgreSQL 17.12, Python 3.13.17 và psycopg 3.3.9. Nếu PostgreSQL được cài ở vị trí khác, sửa đường dẫn `PG` trong `run_full.py`. Kiểm tra hai cổng `55484` và `55485` còn trống. Không chạy tác vụ khác trong lúc đo hiệu năng.

Các kịch bản tạo cụm PostgreSQL mới trên máy cục bộ với mật khẩu ngẫu nhiên và dừng cụm sau khi kiểm thử. Máy chủ hiện có và các tệp CSV nguồn được giữ nguyên.

```powershell
python -m pip install "psycopg[binary]==3.3.9"
python run_amlsim.py --source source --sample 10000 --reps 3 --clients 16 64 --full-variants 1 2 3 4 5 --full-clients 16
python verify_amlsim.py --source source
python run_diagnostics.py
python verify_diagnostics.py
```

Để kiểm tra tính toàn vẹn, đối chiếu mã băm của từng tệp với giá trị ứng với đường dẫn tương đối trong [SHA256SUMS.txt](SHA256SUMS.txt).

## Giới hạn khi diễn giải kết quả

Dữ liệu nguồn là dữ liệu ngân hàng mô phỏng. Mỗi chiến lược chỉ được đo một lần trên toàn bộ dữ liệu. Việc dùng một máy duy nhất, cỡ mẫu hữu hạn và mô hình tải trong đó từng máy khách phải chờ phản hồi làm hạn chế khả năng khái quát hóa kết quả. Đợt phát lại với số dư gốc giữ thứ tự tuần tự cố định nhưng không tái hiện khoảng thời gian thực giữa các giao dịch.

## Danh mục minh chứng

- **Dữ liệu và cấu hình** gồm `source/`, `dataset.json`, `funding.csv`, `excluded.csv`, `plan.json` và `environment.json`.
- **Mã thực nghiệm và kiểm chứng** gồm `run_full.py`, `schema_full.sql`, `run_amlsim.py` và `verify_amlsim.py`.
- **Kết quả đo** gồm `amlsim_summary.csv`, `amlsim_aggregate.csv`, `amlsim_verified.json`, các tệp CSV ghi kết quả và số dư từng lần chạy, cùng nhật ký đo hiệu năng.
- **Thử nghiệm chẩn đoán** gồm `run_diagnostics.py`, `verify_diagnostics.py` và thư mục `diagnostics/` chứa yêu cầu và số dư gốc, kết quả quan sát khóa và kết quả kiểm chứng độc lập.
- **Biểu đồ, báo cáo và mã băm** nằm trong [charts/](charts/), [KET_QUA_FINAL_AUDIT.md](KET_QUA_FINAL_AUDIT.md) và [SHA256SUMS.txt](SHA256SUMS.txt).
