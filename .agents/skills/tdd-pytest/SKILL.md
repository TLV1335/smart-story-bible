---
name: tdd-pytest
description: Dùng khi viết kiểm thử tự động hoặc phát triển tính năng theo chu trình Red-Green-Refactor cho Smart Story Bible.
---
# Kiểm thử tự động & TDD gọn nhẹ

## Chu trình Red → Green → Refactor
1. **Red (Viết test trước):** Viết test cho đúng tiêu chí đạt trên thẻ `ISSUES.md` (gồm cả ca bình thường và ca biên/lỗi). Chạy test để xác nhận lỗi đúng lý do trước khi viết mã.
2. **Green (Làm xanh tối thiểu):** Viết lượng mã nhỏ nhất đủ để test xanh. Không mở rộng phạm vi ngoài thẻ.
3. **Refactor (Dọn sạch):** Chỉnh mã gọn hơn nếu cần rồi chạy lại toàn bộ bộ test để chắc chắn không hồi quy.

## Quy tắc viết test trong dự án
- Chỉ dùng dữ liệu mẫu giả lập (trong `tests/fixtures/` hoặc tạo động trong test). Tuyệt đối không đọc truyện thật hay dữ liệu riêng tư.
- Cô lập hoàn toàn giữa các test: mỗi test dùng SQLite `:memory:` hoặc `tmp_path` riêng, không phụ thuộc thứ tự chạy.
- Đặt tên test mô tả rõ hành vi kiểm chứng (ví dụ `test_reimport_keeps_unchanged_paragraph_uuids`).
- Với kiểm chứng bằng chứng: luôn có ít nhất 1 ca khớp sau chuẩn hóa Unicode/dấu câu và 1 ca không khớp bị loại kèm báo lỗi rõ.
- Chạy lệnh kiểm thử tự động và ghi lại lệnh + kết quả ngắn vào mục `## Bàn giao` của PR.
