# Kết quả thực nghiệm AMLSim

Đây là thực nghiệm bổ sung độc lập với 90 phép đo pgbench và 15 phép đo Python dùng tải tự sinh. Không gộp các kết quả giữa ba thiết kế thực nghiệm.

## Toàn bộ tập dữ liệu

V3, 16 clients: 117,412/117,412 yêu cầu commit; 2428.24 TPS; P95 toàn bộ 9.848 ms; 0 deadlock; 0 serialization failure; 0 lần sai lệch tổng tiền; tối đa 0 tài khoản sai lệch.

## So sánh mẫu AMLSim

Hoàn thành và xác minh 76/76 phép đo, tổng 192,412 yêu cầu đo (bao gồm full replay và các mẫu lặp).
Mỗi cấu hình mẫu chạy 1.000 yêu cầu, 3 lần lặp. Mỗi lần lặp dùng cùng tập TX_ID giữa các phương pháp và mức đồng thời. TPS/P95 là trung vị các lần chạy; tỷ lệ thành công/abort/retry tính trên tổng số yêu cầu/lần thử. Cột sai tổng tiền biểu thị số lần chạy bị vi phạm; sai TK là số tài khoản sai lệch lớn nhất trong ba lần.

### 16 clients

| Chiến lược | Success | Abort | Retry | P95 (ms) | TPS | Sai tổng tiền | Sai TK |
|---|---:|---:|---:|---:|---:|---:|---:|
| V1 | 100.00% | 0.00% | 0.00% | 9.786 | 2667.86 | 3/3 | 16 |
| V2 | 100.00% | 0.00% | 0.00% | 9.636 | 2588.47 | 0/3 | 0 |
| V3 | 100.00% | 0.00% | 0.00% | 9.423 | 2667.12 | 0/3 | 0 |
| V4 | 100.00% | 0.00% | 0.00% | 10.295 | 2475.06 | 0/3 | 0 |
| V5 | 97.87% | 24.04% | 22.30% | 21.356 | 1877.04 | 0/3 | 0 |

### 64 clients

| Chiến lược | Success | Abort | Retry | P95 (ms) | TPS | Sai tổng tiền | Sai TK |
|---|---:|---:|---:|---:|---:|---:|---:|
| V1 | 100.00% | 0.03% | 0.03% | 42.004 | 2439.90 | 3/3 | 48 |
| V2 | 100.00% | 0.00% | 0.00% | 56.288 | 1843.41 | 0/3 | 0 |
| V3 | 100.00% | 0.00% | 0.00% | 44.229 | 2348.14 | 0/3 | 0 |
| V4 | 100.00% | 0.00% | 0.00% | 41.069 | 2472.50 | 0/3 | 0 |
| V5 | 80.87% | 57.42% | 56.93% | 88.053 | 1000.34 | 0/3 | 0 |

## Giới hạn

AMLSim là dữ liệu mô phỏng, không phải dữ liệu ngân hàng thực tế. Dữ liệu được lấy từ bản sao có commit cố định; checksum khớp bản đã tải nhưng chưa đối chiếu bản Dropbox gốc. 121 bản ghi không hợp lệ được loại theo nghiệp vụ. Số dư khởi tạo được điều chỉnh theo tổng tiền gửi đi; mã giao dịch, số tiền, tài khoản gửi/nhận và bước thời gian giữ nguyên. Các giao dịch được phân phối đồng thời không đảm bảo tái tạo chính xác thứ tự hoặc tốc độ thời gian AMLSim. So sánh mẫu 1.000 yêu cầu là phép đo ngắn; full replay mới chỉ chạy V3 một lần, nên không suy rộng rằng V3 luôn nhanh nhất. Các lần chạy V1 commit thành công không đồng nghĩa đúng nghiệp vụ. Xem toàn bộ ma trận trong amlsim_aggregate.csv và các biểu đồ trong charts/.
