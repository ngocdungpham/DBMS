# Demo PostgreSQL Chương 2

Các ảnh Hình 2.1–2.6 được trích từ báo cáo của nhóm. Kịch bản dưới đây được biên soạn để tái lập các thao tác CRUD, hoàn tác, phân quyền chỉ đọc và phục hồi logic.

1. Cài PostgreSQL Server và Command Line Tools bằng [bộ cài PostgreSQL dành cho Windows](https://www.postgresql.org/download/windows/).
2. Dùng một cụm PostgreSQL cục bộ dành riêng cho demo. Ví dụ dưới đây giả sử cổng `55487` và người quản trị cụm là `postgres`. PostgreSQL sẽ hỏi mật khẩu theo cơ chế xác thực của cụm.
3. Chạy từ thư mục chứa `01_demo_postgresql.sql` trong PowerShell:

   ```powershell
   $connection = @('-h', '127.0.0.1', '-p', '55487', '-U', 'postgres')
   psql --version
   pg_isready -h 127.0.0.1 -p 55487
   psql @connection -d postgres -c "SELECT version(); SHOW data_directory; SHOW deadlock_timeout; SHOW statement_timeout;"
   createdb @connection dbengineering_demo
   psql @connection -d dbengineering_demo -f 01_demo_postgresql.sql
   ```

Sau `ROLLBACK`, số dư của tài khoản 1 và 2 lần lượt là 150.000 và 0. Vai trò chỉ đọc nhận thông báo SQLSTATE 42501 khi thử cập nhật. Truy vấn cuối trả hai tài khoản và tổng số dư 150.000.

## Sao lưu và phục hồi logic

```powershell
pg_dump @connection -Fc -f demo.dump dbengineering_demo
createdb @connection dbengineering_restore
pg_restore @connection --exit-on-error -d dbengineering_restore demo.dump
$query = 'COPY (SELECT id, balance FROM ch2_demo.demo_account ORDER BY id) TO STDOUT WITH (FORMAT CSV)'
$source = psql @connection -X -q -d dbengineering_demo -c $query
$restored = psql @connection -X -q -d dbengineering_restore -c $query
if (@($source).Count -ne 2 -or @($restored).Count -ne 2 -or
    (Compare-Object $source $restored -SyncWindow 0)) {
    throw 'Số dư bản phục hồi khác bản nguồn'
}
'Đối soát từng tài khoản: PASS'
```

Sao lưu và phục hồi trong cùng cụm giúp vai trò `nhom11_demo_reader` đã tồn tại trước khi phục hồi quyền từ bản sao lưu.
