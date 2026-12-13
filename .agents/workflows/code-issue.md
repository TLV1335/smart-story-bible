---
description: Quy trình chuẩn để nhận một thẻ việc trong ISSUES.md, viết code, kiểm thử và nộp Pull Request.
---
# Workflow: Làm thẻ tính năng (Code)

## Skills gắn kèm
- **Bắt buộc:** `tdd-pytest`; và `fastapi-sqlite` (nếu sửa backend) / `react-vite-ui` (nếu sửa frontend).
- **Không bắt buộc (khi cần):** `resume-pr` (nếu tiếp tục PR từ phiên khác), `systematic-debugging` (nếu gặp lỗi/test đỏ), `pr-qc-review` (tự rà soát trước khi nộp).

## Trình tự thực hiện
1. **[BẮT BUỘC] Khóa phạm vi & nhánh:** Đọc `AGENTS.md`, tiêu chí đạt của đúng thẻ trong `ISSUES.md` và mục liên quan trong `SRS.md`. Tạo/chuyển nhánh riêng `issue-<số>-<tên-ngắn>` (không làm trên `main`).
2. **[KHÔNG BẮT BUỘC] Lấy lại ngữ cảnh phiên cũ:** Nếu đang tiếp tục một PR đã mở, chạy skill `resume-pr` trước khi sửa mã.
3. **[BẮT BUỘC] Viết kiểm thử trước (TDD):** Dùng skill `tdd-pytest` viết test cho tiêu chí đạt bằng dữ liệu mẫu giả lập (tuyệt đối không đọc truyện thật).
4. **[BẮT BUỘC] Cài đặt mã đúng phạm vi:** Dùng `fastapi-sqlite` cho backend và/hoặc `react-vite-ui` cho frontend. Giữ giao diện tiếng Việt dễ hiểu, không tự thêm tính năng ngoài thẻ.
5. **[KHÔNG BẮT BUỘC] Gỡ lỗi có hệ thống:** Nếu kiểm thử đỏ hoặc chạy lỗi, áp dụng skill `systematic-debugging` (không vượt quá 3 vòng sửa).
6. **[BẮT BUỘC] Kiểm tra tự động toàn bộ:** Chạy `python3 scripts/check_harness.py` và bộ kiểm thử của dự án; đảm bảo mọi lệnh đều xanh (`exit 0`).
7. **[KHÔNG BẮT BUỘC] Tự rà soát nhanh:** Lướt lại diff theo danh mục của `pr-qc-review` để tránh lỗi mức `Chặn gộp`.
8. **[BẮT BUỘC] Bàn giao PR:** Điền đầy đủ mục `## Bàn giao` theo `.github/pull_request_template.md`, mở/cập nhật PR và dừng chờ Muse kiểm tra.
