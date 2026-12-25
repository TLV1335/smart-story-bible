# Hướng dẫn mở máy nhà một lệnh bằng Tailscale Funnel và kết nối Vercel

> Hướng dẫn cài đặt Tailscale Funnel, cấu hình `.env` và chạy máy chủ tại nhà kết nối an toàn với Vercel.

Hướng dẫn này dành cho tác giả dùng một mình: dữ liệu truyện nằm hoàn toàn trên máy nhà, điện thoại mở trang web `https://smart-story-bible.vercel.app` để đọc và ghi chú an toàn.

## Bước 1 — Cài đặt và đăng nhập Tailscale (chỉ làm 1 lần)

1. Mở cửa sổ lệnh trên Linux và chạy lệnh cài Tailscale chính thức:

   ```bash
   curl -fsSL https://tailscale.com/install.sh | sh
   ```

2. Đăng nhập Tailscale:

   ```bash
   sudo tailscale up
   ```

   Mở đường dẫn hiện trên màn hình bằng trình duyệt và đăng nhập tài khoản Tailscale của bạn.

## Bước 2 — Bật quyền Funnel trên Tailscale (chỉ làm 1 lần)

1. Vào trang quản lý Tailscale (<https://login.tailscale.com/admin/acls>) và bật **Funnel** cho máy của bạn (hoặc làm theo gợi ý khi chạy `tailscale funnel` lần đầu).
2. Lấy tên máy cố định dạng `https://tenmay.tailxxxx.ts.net` (khi chạy script ở Bước 4, địa chỉ này sẽ tự động được in ra).

## Bước 3 — Tạo tệp cấu hình riêng `.env` trên máy nhà (chỉ làm 1 lần)

1. Sao chép tệp mẫu `.env.example` thành `.env` (tệp `.env` nằm trong `.gitignore`, tuyệt đối không đẩy lên GitHub):

   ```bash
   cp .env.example .env
   ```

2. Tạo mật khẩu băm bằng lệnh sau rồi dán vào dòng `STORY_BIBLE_PASSWORD_HASH=` trong `.env`:

   ```bash
   .venv/bin/python scripts/hash_password.py
   ```

3. Tạo chuỗi bí mật ngẫu nhiên cho `STORY_BIBLE_AUTH_SECRET=` (ví dụ chạy `.venv/bin/python -c "import secrets; print(secrets.token_urlsafe(32))"`).
4. Kiểm tra trong `.env` có đúng hai dòng sau để kết nối với Vercel qua HTTPS:

   ```env
   STORY_BIBLE_COOKIE_SECURE=1
   CORS_ALLOW_ORIGINS=https://smart-story-bible.vercel.app
   ```

## Bước 4 — Bật máy chủ và đường hầm bằng một lệnh

Mỗi lần muốn mở kho truyện để dùng từ xa, chỉ cần chạy:

```bash
bash scripts/start_home_server.sh
```

Script sẽ tự động:

- Kiểm tra môi trường Python, nạp `.env` và kiểm tra cổng `8000`.
- Khởi động máy chủ Smart Story Bible tại `http://127.0.0.1:8000`.
- Bật đường hầm cố định Tailscale Funnel và in ra địa chỉ dạng `https://tenmay.tailxxxx.ts.net`.
- Thử mở `https://tenmay.tailxxxx.ts.net/api/health` trên trình duyệt, thấy `{"status":"ok"}` là thông suốt.
- Khi dùng xong, bấm **Ctrl+C** để dừng máy chủ và đóng đường hầm sạch sẽ.

## Bước 5 — Gắn địa chỉ cố định vào Vercel (chỉ làm 1 lần)

1. Mở dự án trên Vercel → **Settings** → **Environment Variables**.
2. Đặt biến `VITE_API_BASE_URL` = `https://tenmay.tailxxxx.ts.net` (không có dấu `/` ở cuối).
3. Bấm **Redeploy** một lần. Từ đó về sau, mỗi lần bạn chạy `bash scripts/start_home_server.sh` trên máy nhà, địa chỉ `https://smart-story-bible.vercel.app` trên điện thoại sẽ tự kết nối đúng vào máy nhà.

## Xử lý lỗi thường gặp

- **Báo "Cổng 8000 đang có chương trình khác sử dụng":** Tắt cửa sổ máy chủ cũ đang chạy, hoặc chạy `STORY_BIBLE_PORT=8001 bash scripts/start_home_server.sh`.
- **Báo "Chưa đăng nhập Tailscale hoặc dịch vụ Tailscale chưa chạy":** Chạy `sudo tailscale up` để đăng nhập lại.
- **Báo "Không bật được Tailscale Funnel":** Mở trang quản lý Tailscale để bật tính năng Funnel và HTTPS Certificates cho tailnet của bạn.
- **Điện thoại báo "Kho truyện trên máy nhà đang đóng":** Kiểm tra máy nhà đang bật và lệnh `bash scripts/start_home_server.sh` đang chạy.
