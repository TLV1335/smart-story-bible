---
description: Quy trình cập nhật yêu cầu trong SRS.md và đồng bộ tiêu chí đạt sang ISSUES.md.
---
# Workflow: Cập nhật đặc tả & đồng bộ thẻ việc

## Skills & luật gắn kèm
- **Bắt buộc:** Luật `.agents/rules/story-docs.md`.
- **Không bắt buộc (khi cần):** `pr-qc-review` (rà soát trước khi gửi duyệt).

## Trình tự thực hiện
1. **[BẮT BUỘC] Xác nhận phê duyệt thiết kế:** Mọi thay đổi thiết kế trong `SRS.md` phải được Waku duyệt trước khi áp dụng.
2. **[BẮT BUỘC] Đối chiếu SRS và thẻ việc:** Theo luật `.agents/rules/story-docs.md`, liệt kê mọi mục `SRS.md` và thẻ trong `ISSUES.md` chịu ảnh hưởng (mục tiêu, phạm vi, tiêu chí đạt, ngoài phạm vi).
3. **[BẮT BUỘC] Cập nhật đồng bộ:** Sửa `SRS.md` (tăng phiên bản nếu cần) và cập nhật các tiêu chí tương ứng trong `ISSUES.md` để không lệch yêu cầu.
4. **[KHÔNG BẮT BUỘC] Cập nhật hướng dẫn liên quan:** Nếu thay đổi làm đổi ngăn xếp công nghệ hoặc quy trình kiểm tra, cập nhật bổ sung `README.md`, `scripts/check_harness.py` hoặc skill tương ứng.
5. **[BẮT BUỘC] Kiểm tra tài liệu:** Chạy `python3 scripts/check_harness.py` xác nhận mọi liên kết Markdown, luật và tài liệu đều hợp lệ (`exit 0`).
