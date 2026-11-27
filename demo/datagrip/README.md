# Demo DataGrip · Chuyển tiền và quan sát khóa

Các ảnh Hình 2.7 và 5.9–5.10 được trích từ báo cáo của nhóm. SQL trong thư mục này là kịch bản tái lập.

1. Kết nối ba console độc lập của DataGrip với cùng một database mới, dành riêng cho demo trên PostgreSQL cục bộ.
2. Chạy [schema bốn bảng của nhóm](../../evidence/evidence_v2/schema_full.sql) một lần. Bản sao của schema được đặt cạnh các kịch bản khi tải gói ZIP.
3. Chạy [02_demo_full11.sql](02_demo_full11.sql). Ba lần gọi lần lượt trả `applied`, `already_processed`, `applied`. Kết quả kiểm toán là 2 giao dịch, 4 bút toán, tổng tiền 150.000 và chênh lệch bằng 0.
4. Trong [03_quan_sat_khoa.sql](03_quan_sat_khoa.sql), chạy từng đoạn theo nhãn T1, T2 và Observer. Giữ giao dịch T1 mở sau khi khóa hàng và chạy truy vấn của Observer trong lúc T2 chờ. Sau khi T1 commit, T2 hoàn tất. Kiểm toán cuối có 3 giao dịch, 6 bút toán và chênh lệch bằng 0.
