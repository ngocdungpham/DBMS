# Nhóm 11 · Minh chứng thực nghiệm phát lại giao dịch AMLSim

Đợt thực nghiệm này độc lập với các đợt đo tải tự sinh bằng pgbench và Python trước đó. Khi phân tích, hãy tách riêng các chỉ số của từng đợt.

## Dữ liệu đầu vào và quy trình thực nghiệm

### Chọn giao dịch và cấp vốn

Nhóm dùng bộ dữ liệu mẫu `1Kvertices-100Kedges` của IBM AMLSim từ một phiên bản cố định trên Hugging Face. Tệp [dataset.json](dataset.json) ghi thông tin nguồn. Thư mục [source/](source/) chứa ba tệp CSV nguyên bản. Nhóm chưa xác minh được mã băm của bản gốc trên Dropbox của IBM.

Chỉ giữ các dòng `TRANSFER` có số tiền lớn hơn 0 và tài khoản gửi khác tài khoản nhận. Giữ nguyên mã giao dịch, mã các tài khoản, số tiền và bước mô phỏng của dữ liệu nguồn. Số tiền được lưu dưới dạng số nguyên, với mỗi đơn vị lưu trữ bằng 1/100 đơn vị của dữ liệu gốc. Nhóm không giả định loại tiền tệ.

Với mỗi tài khoản, nhóm chọn giá trị lớn hơn giữa số dư đầu kỳ gốc và tổng số tiền chuyển đi hợp lệ trong toàn bộ chuỗi giao dịch. Cách cấp vốn này bảo đảm tài khoản có đủ tiền cho tải đã chọn với mọi thứ tự thực thi nếu chiến lược chuyển tiền hoạt động đúng. Số dư gốc được lưu riêng trong `funding.csv`. Thực nghiệm có điều chỉnh vốn và không tái hiện chính xác số dư hay thời điểm giao dịch của AMLSim.

### Phát lại toàn bộ và so sánh trên mẫu

- **Phát lại toàn bộ.** Chạy V3 với 16 máy khách đồng thời. Mỗi yêu cầu hợp lệ được đưa vào đợt đo một lần.
- **So sánh trên mẫu.** Với mỗi giá trị trong 3 giá trị khởi tạo bộ sinh số ngẫu nhiên, lấy mẫu đều 1.000 yêu cầu không hoàn lại. Dùng cùng một mẫu cho cả 5 chiến lược V1–V5 ở các mức 1, 8, 16, 32 và 64 máy khách.
- **Phân phối yêu cầu.** Sắp xếp yêu cầu theo bước mô phỏng rồi theo mã giao dịch trước khi phân phối luân phiên cho các tiến trình xử lý. Mỗi máy khách chờ nhận kết quả rồi mới gửi yêu cầu tiếp theo. Thứ tự thực thi trên toàn hệ thống có thể thay đổi. Chương trình không căn thời điểm gửi theo dấu thời gian gốc.

Mọi chiến lược dùng chung lược đồ bốn bảng `full11` và cùng chương trình gửi yêu cầu. Mỗi yêu cầu được thực hiện tối đa 3 lần, kể cả lần đầu. Khi gặp lỗi `40001` hoặc `40P01`, chương trình chờ một khoảng thời gian có độ trễ ngẫu nhiên rồi thực hiện lại toàn bộ giao dịch. UUID được tạo bằng `UUID(int=TX_ID)`, giữ nguyên qua các lần thử và cho phép khôi phục mã giao dịch gốc.

Chương trình dùng 256 yêu cầu lấy mẫu để khởi động và đặt lại trạng thái trước mỗi lần đo. Thời gian đo bao gồm thời gian thử lại, loại trừ thời gian thiết lập kết nối, đặt lại trạng thái và đối soát cuối đợt. Cỡ mẫu nhỏ, cố định trong mỗi lần chạy làm hạn chế độ chính xác của ước lượng. Thực nghiệm này chưa đánh giá thông lượng duy trì trong thời gian dài.

### Kiểm tra tính đúng đắn và tính các chỉ số

Một yêu cầu được tính là thành công khi giao dịch đã được xác nhận (`COMMIT`). Vẫn cần đối soát để biết trạng thái nghiệp vụ có đúng hay không. Chương trình kiểm tra nội dung thực tế của các giao dịch đã ghi nhận, cả hai bút toán, các khóa, tổng số dư, điều kiện số dư không âm và số dư của từng tài khoản. Nhóm chủ ý thiết kế V1 để minh họa rủi ro khi chuyển tiền đồng thời.

| Chỉ số | Cách tính |
| --- | --- |
| P95 | Sắp xếp độ trễ của tất cả yêu cầu đã kết thúc theo thứ tự tăng dần, kể cả yêu cầu thất bại sau khi hết lượt thử. Với `N` yêu cầu, lấy giá trị ở vị trí `ceil(0,95 × N)`, tính từ 1. |
| Thông lượng (TPS) | Số giao dịch chuyển tiền đã xác nhận chia cho thời gian đo tính bằng giây. |
| Tỷ lệ thành công | Số giao dịch đã xác nhận chia cho tổng số yêu cầu. |
| Tỷ lệ hủy | Số lần thực hiện bị hủy chia cho tổng số lần thực hiện. |
| Tỷ lệ thử lại | Số yêu cầu được thực hiện hơn một lần chia cho tổng số yêu cầu. |

Trong mỗi nhóm, cộng số đếm ở tử số và mẫu số qua các lần đo rồi mới tính từng tỷ lệ. Với TPS và P95, lấy trung vị của các giá trị theo từng lần đo. Báo cáo thêm TPS nhỏ nhất và lớn nhất quan sát được.

## Tái lập thực nghiệm

**Hãy sao chép thư mục minh chứng và chạy trên bản sao để tránh ghi đè kết quả gốc. Tuyệt đối không chạy trên cơ sở dữ liệu chính.**

Dùng Windows, PostgreSQL 17.12, Python 3.13.17 và psycopg 3.3.9. Nếu PostgreSQL được cài ở vị trí khác, sửa đường dẫn `PG` trong `run_full.py`. Kiểm tra cổng `55483` còn trống. Chương trình tạo một cụm PostgreSQL mới chỉ nhận kết nối từ `localhost`, dùng xác thực SCRAM với mật khẩu tạm ngẫu nhiên và dừng cụm sau khi chạy xong.

Mở PowerShell tại thư mục vừa sao chép. Lệnh đầu tiên dùng để cài psycopg nếu cần.

```powershell
python -m pip install "psycopg[binary]==3.3.9"
python run_amlsim.py --source source --sample 1000 --reps 3 --clients 1 8 16 32 64 --full-variants 3 --full-clients 16
python verify_amlsim.py --source source
```

Để tăng độ tin cậy của kết quả, có thể tăng cỡ mẫu lên 10.000 yêu cầu trở lên và lặp lại phép đo. Các tệp nguồn chứa dữ liệu mô phỏng và chỉ đại diện cho phiên bản đã chọn trên Hugging Face.

## Danh mục minh chứng

| Tệp hoặc thư mục | Nội dung |
| --- | --- |
| `dataset.json`, `funding.csv`, `excluded.csv`, `source/` | Nguồn dữ liệu và các bước tiền xử lý. |
| `plan.json`, `environment.json`, `schema_full.sql`, `run_full.py`, `run_amlsim.py` | Cấu hình và mã thực hiện thí nghiệm. |
| `amlsim_summary.csv`, các tệp CSV kết quả và số dư của từng lần chạy | Số liệu đo thô và kết quả đối soát. |
| `verify_amlsim.py`, `amlsim_verified.json`, `amlsim_aggregate.csv` | Kiểm chứng độc lập dữ liệu đã lưu, chỉ số và số dư tài khoản. Chương trình chạy thực nghiệm kiểm tra trực tiếp các bút toán và khóa trong lúc chạy. |
| `run_amlsim.stdout.log`, `run_amlsim.stderr.log` | Nhật ký đầu ra chuẩn và lỗi trong quá trình chạy. |
