---
description: Quy trình kiểm tra chất lượng (QC) Pull Request theo tiêu chí đạt, an toàn dữ liệu và luật tiết kiệm token.
---
# Workflow: Kiểm tra Pull Request (QC)

## Skills gắn kèm
- **Bắt buộc:** `pr-qc-review`.
- **Không bắt buộc (khi cần):** `resume-pr` (khi kiểm tra lại vòng 2–3 sau khi đổi phiên).

## Trình tự thực hiện
1. **[KHÔNG BẮT BUỘC] Khôi phục trạng thái PR:** Nếu kiểm tra vòng tiếp theo sau khi đổi phiên, chạy `resume-pr` để đối chiếu commit mốc.
2. **[BẮT BUỘC] Đọc đúng phạm vi (tiết kiệm token):** Chỉ đọc tiêu chí đạt trên thẻ liên kết (`ISSUES.md`), phần diff của PR và kết quả kiểm thử/CI — không đọc lại toàn kho.
3. **[BẮT BUỘC] Chạy kiểm tra kỹ thuật & an toàn:** Chạy `python3 scripts/check_harness.py` và bộ kiểm thử liên quan; kiểm tra không lộ bí mật/truyện thật; rà soát riêng từng dòng nếu có sửa CI, hook hoặc script kiểm thử.
4. **[BẮT BUỘC] Đối chiếu tiêu chí & luật sản phẩm:** Áp dụng `pr-qc-review` kiểm tra từng tiêu chí đạt, ngôn ngữ tiếng Việt trên giao diện, yêu cầu bằng chứng và không tự mở rộng phạm vi.
5. **[KHÔNG BẮT BUỘC] Kiểm thử giao diện thực tế:** Nếu PR có thay đổi giao diện web, mở trình duyệt kiểm tra hiển thị desktop/mobile và luồng tương tác chính.
6. **[BẮT BUỘC] Ghi kết quả QC:** Ghi nhận xét lỗi theo đúng mẫu 5 dòng của `AGENTS.md` (`Chặn gộp / Nên sửa / Góp ý`), hoặc xác nhận đạt để Waku duyệt gộp.
