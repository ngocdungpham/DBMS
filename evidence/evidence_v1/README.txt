Nhóm 11 · Tái lập thực nghiệm chuyển tiền với pgbench

Kết quả

Tệp summary.csv chứa kết quả của 90 lần đo. Thư mục pgbench chứa mã SQL
gốc, đầu ra chuẩn và nhật ký giao dịch. Nhóm chạy thực nghiệm trên một
cụm PostgreSQL 17.12 riêng tại 127.0.0.1:55481.

Các bước tái lập

1. Tạo một cụm PostgreSQL mới, cơ sở dữ liệu banking_concurrency và
   vai trò thử nghiệm nhom11 có xác thực. Vai trò này cần quyền tạo
   lược đồ và đặt giá trị deadlock_timeout. Tuyệt đối không dùng cơ sở
   dữ liệu đang phục vụ hệ thống thực tế.
2. Sao chép các kịch bản vào một thư mục làm việc riêng (Root). Tạo tệp
   test-auth.txt trong Root để lưu mật khẩu cục bộ của vai trò nhom11.
   Luôn giữ tệp mật khẩu bên ngoài bộ minh chứng chia sẻ.
3. Dùng psql kết nối với banking_concurrency. Chạy 01_setup_lab.sql
   trước, sau đó chạy 02_test_lab.sql.
4. Chạy riêng từng kịch bản runbench.ps1 và concurrency.ps1. Truyền
   tham số -Root cho cả hai. Giữ deadlock_timeout ở mức 100 ms để có
   thể so sánh kết quả với lần đo ban đầu.
5. Mỗi lần chạy tiếp theo, hãy dùng các lược đồ mới và độc lập.
