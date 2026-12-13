# Lệnh giao việc đầu tiên cho Codex / Antigravity

## Trước khi giao

Kho `smart-story-bible` cần có sẵn ba file: `SRS.md`, `AGENTS.md`,
`ISSUES.md`. Muse sẽ đẩy ba file này lên và tạo sẵn các thẻ việc ngay khi
Waku tạo kho riêng tư và cấp quyền truy cập.

## Câu lệnh dán cho agent

```text
Đọc SRS.md, AGENTS.md và ISSUES.md trong kho này trước khi làm bất cứ việc gì.

Việc của bạn trong lượt này chỉ gồm hai phần:

1. Đối chiếu cách chia 17 thẻ việc trong ISSUES.md với SRS.md.
   Nếu thấy thẻ nào thiếu, trùng hoặc quá lớn, ghi đề xuất ngắn gọn
   thành nhận xét trên thẻ liên quan. Không tự tạo lại toàn bộ danh sách,
   không tự đổi thiết kế trong SRS.md.

2. Nhận thẻ việc số 1 "Khung dự án và trang chủ" và làm đúng thẻ đó.
   - Tạo nhánh riêng theo quy ước trong AGENTS.md.
   - Không đẩy thẳng vào nhánh chính.
   - Giao diện tiếng Việt dễ hiểu, không thuật ngữ chuyên môn.
   - Chưa thêm nhà cung cấp AI, dịch vụ trả phí hay tính năng ngoài thẻ.
   - Làm xong chạy kiểm thử, mở pull request ghi rõ: đã làm gì,
     cách kiểm tra, kết quả kiểm thử, phần nào chưa làm.

Muse sẽ kiểm tra pull request theo tiêu chí đạt của thẻ và ghi lỗi
thành nhận xét nếu chưa đạt. Bạn sửa theo nhận xét trên cùng pull request,
tối đa 3 vòng. Chỉ Waku mới duyệt gộp vào nhánh chính.
```

## Vì sao giao như vậy

- Agent không tốn token chia lại việc từ đầu vì `ISSUES.md` đã chia sẵn.
- Agent vẫn được quyền phản biện cách chia việc, nhưng phải ghi thành
  nhận xét để Waku và Muse nhìn thấy, không âm thầm đổi hướng.
- Lượt đầu chỉ làm thẻ số 1, nhỏ và kiểm tra được ngay, thay vì dựng
  cả hệ thống một lần rồi mới phát hiện lệch ý.
