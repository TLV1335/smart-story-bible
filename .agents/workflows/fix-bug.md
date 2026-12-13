---
description: Quy trình chẩn đoán lỗi, viết test tái hiện và sửa lỗi theo nhận xét QC trên PR (tối đa 3 vòng sửa).
---
# Workflow: Sửa lỗi & phản hồi nhận xét PR

## Skills gắn kèm
- **Bắt buộc:** `systematic-debugging`, `tdd-pytest`.
- **Không bắt buộc (khi cần):** `resume-pr` (khi nhận bàn giao PR từ phiên trước), `fastapi-sqlite` / `react-vite-ui` (tùy vùng mã cần sửa).

## Trình tự thực hiện
1. **[BẮT BUỘC] Kiểm tra giới hạn vòng sửa:** Xác nhận vòng sửa hiện tại trên PR (`≤ 3` theo `AGENTS.md`). Nếu đã quá 3 vòng chưa đạt, dừng ngay và báo Waku quyết định.
2. **[KHÔNG BẮT BUỘC] Lấy lại ngữ cảnh PR:** Nếu đổi phiên, chạy `resume-pr` để đọc mục `## Bàn giao`, commit mốc và danh sách nhận xét còn mở của Muse.
3. **[BẮT BUỘC] Tái hiện & tìm nguyên nhân gốc:** Áp dụng `systematic-debugging` tái hiện lỗi ổn định và xác định đúng nguyên nhân gốc.
4. **[BẮT BUỘC] Khóa lỗi bằng test:** Dùng `tdd-pytest` viết ca kiểm thử tái hiện lỗi và xác nhận nó đỏ trước khi sửa.
5. **[BẮT BUỘC] Sửa tối thiểu & giữ lịch sử sạch:** Sửa đúng chỗ lỗi (kết hợp `fastapi-sqlite` / `react-vite-ui` nếu cần), tạo commit mới thay vì ghi đè lịch sử commit vòng trước đã đạt kiểm thử.
6. **[BẮT BUỘC] Xác minh & cập nhật bàn giao:** Chạy `python3 scripts/check_harness.py` cùng bộ kiểm thử dự án; cập nhật mục `## Bàn giao` trên cùng PR với commit mới và số vòng sửa.
