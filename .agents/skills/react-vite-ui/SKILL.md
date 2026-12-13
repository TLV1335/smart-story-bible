---
name: react-vite-ui
description: Dùng khi viết hoặc sửa giao diện React, Vite, TypeScript hoặc kết nối API phía frontend của Smart Story Bible.
---
# Frontend React + Vite cho Smart Story Bible

## Ràng buộc sản phẩm & kiến trúc (từ SRS.md v0.2)
- Ngăn xếp: React + Vite (TypeScript), xây bản tĩnh triển khai trên Vercel.
- Giao diện 100% tiếng Việt dễ hiểu, không dùng thuật ngữ chuyên môn (không hiện từ như "UUID", "FTS5", "schema", "payload" cho tác giả).
- Hỗ trợ nhiều truyện: thanh đầu trang luôn có bộ chọn truyện gọn; mọi màn hình đọc và hiển thị theo `story_id` đang chọn.
- Mọi dữ kiện hiển thị đều bấm vào xem được câu gốc và nhảy tới đúng đoạn trong chương gốc.
- Thiết kế gọn, dùng tốt trên cả điện thoại và máy tính (responsive).

## Thực hành React + Vite
1. Cấu hình proxy `/api` trong `vite.config.ts` trỏ về backend cục bộ khi phát triển, và đọc URL máy chủ từ biến `VITE_API_BASE_URL` khi build cho Vercel.
2. Gom toàn bộ lệnh gọi HTTP vào một lớp `src/api/` có kiểu TypeScript rõ ràng; tách trạng thái `đang tải / trống / lỗi kết nối (kho trên máy nhà đang đóng)`.
3. Giữ component nhỏ, dễ đọc; không cài thêm thư viện UI nặng khi CSS thuần hoặc cấu trúc đơn giản đã đáp ứng tốt.
4. Tránh waterfall khi tải dữ liệu trang chính (gọi song song các nguồn độc lập bằng `Promise.all` nếu cần).
5. Kiểm tra build TypeScript (`tsc --noEmit` / `npm run build`) xanh trước khi bàn giao.
