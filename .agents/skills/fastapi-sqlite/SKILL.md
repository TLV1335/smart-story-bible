---
name: fastapi-sqlite
description: Dùng khi viết hoặc sửa mã backend Python, FastAPI, SQLite, FTS5, tách chương hoặc kiểm chứng bằng chứng trong Smart Story Bible.
---
# Backend FastAPI & SQLite cho Smart Story Bible

## Ràng buộc kiến trúc (từ SRS.md v0.2)
- Ngăn xếp: Python 3.12+, FastAPI, SQLite (`sqlite3` chuẩn hoặc lớp truy cập mỏng có bật FTS5).
- Hỗ trợ nhiều truyện ngay từ đầu: mọi bảng dữ liệu nghiệp vụ đều gắn `story_id`.
- Bảo toàn bằng chứng khi nhập lại chương:
  - Mỗi đoạn có `id` (UUID) và `content_hash` kèm thứ tự trong chương.
  - Khi nhập lại chương đã sửa: giữ nguyên đoạn không đổi; tự tái neo bằng chứng theo câu gốc trong chương; không khớp thì gắn trạng thái `cần tác giả kiểm tra lại`, không xóa âm thầm.
- Kiểm chứng bằng chứng bằng code:
  - Chuẩn hóa văn bản trước khi so khớp (Unicode NFC, thống nhất dấu ngoặc kép/gạch ngang/ba chấm, gộp khoảng trắng thừa).
  - Yêu cầu khớp chính xác đoạn trích (`exact substring`) trong đoạn đã chỉ định; không khớp thì loại và báo rõ.
- An toàn dữ liệu: không gửi văn bản truyện gốc ra dịch vụ ngoài; cấu hình nhạy cảm đọc từ biến môi trường.

## Thực hành SQLite & FastAPI
1. Bật `PRAGMA foreign_keys = ON`, `PRAGMA journal_mode = WAL`, và `PRAGMA busy_timeout = 5000` khi mở kết nối SQLite.
2. Tách rõ 3 lớp tối thiểu: `routes` (HTTP/Pydantic) → `services` (nghiệp vụ tách chương, kiểm chứng) → `db/repositories` (SQL/FTS5). Tránh nhét SQL trực tiếp vào route.
3. Mọi câu truy vấn dùng tham số hóa (`?`), không nối chuỗi SQL.
4. Trả thông báo lỗi API rõ ràng bằng tiếng Việt dễ hiểu khi lỗi thuộc thao tác người dùng (ví dụ file không đúng định dạng, thiếu bằng chứng).
5. Khi chạy kiểm thử, luôn dùng SQLite `:memory:` hoặc thư mục tạm `tmp_path`, không chạm file DB thật của tác giả.
