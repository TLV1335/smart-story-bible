# Luật làm việc chung — Smart Story Bible

> Quy ước phối hợp giữa Waku, Muse và agent, quy trình Pull Request, vòng kiểm tra và luật bảo vệ dữ liệu.

Mọi agent (Muse, Codex, Antigravity) đọc file này và SRS.md trước khi làm.
Chủ dự án: Waku. Người quản lý và kiểm tra: Muse.

## Vai trò

- **Waku**: quyết định hướng lớn và các việc vượt phạm vi. Ngày 2026-12-13 Waku uỷ quyền cho Muse vận hành tự động và tự gộp pull request khi đạt điều kiện ở mục Vòng kiểm tra; Waku thu hồi uỷ quyền bất cứ lúc nào.
- **Muse**: chia việc, viết tiêu chí đạt, kiểm tra kết quả, ghi lỗi,
  báo cáo cho Waku, rút dữ kiện từ chương truyện.
- **Agent viết code**: nhận một thẻ việc, viết code, nộp bản đề xuất sửa đổi
  (pull request), sửa theo nhận xét.

## Quản lý việc trên GitHub

- Mỗi việc là một thẻ (issue) riêng. Thẻ ghi rõ: mục tiêu, phạm vi,
  tiêu chí đạt, ngoài phạm vi.
- Bảng việc bốn cột: Chưa làm → Đang làm → Chờ kiểm tra → Xong.
- Mỗi thẻ một nhánh riêng, đặt tên theo số thẻ, ví dụ `issue-12-import`.
- Không đẩy thẳng vào nhánh chính. Mọi thay đổi đi qua pull request.
- Một pull request chỉ giải quyết một thẻ việc.

## Vòng kiểm tra

1. Agent nộp pull request, ghi rõ đã làm gì và cách kiểm tra.
2. Kiểm thử tự động chạy trên GitHub. Đỏ thì agent tự sửa trước.
3. Muse kiểm tra: đọc phần code thay đổi, chạy thử tính năng,
   đối chiếu tiêu chí đạt trên thẻ việc.
4. Lỗi ghi thành nhận xét trên pull request, theo mẫu:

   ```text
   Lỗi: <mô tả ngắn>
   Cách tái hiện: <các bước>
   Kết quả mong đợi: <theo tiêu chí đạt>
   Yêu cầu sửa: <cụ thể>
   Mức độ: Chặn gộp / Nên sửa / Góp ý
   ```

5. Agent đọc nhận xét, sửa, đẩy code mới lên cùng pull request.
6. Tối đa 3 vòng sửa. Quá 3 vòng chưa đạt thì dừng và báo Waku quyết định.
7. Đạt toàn bộ tiêu chí, kiểm thử liên quan xanh và không còn lỗi chặn gộp thì Muse tự gộp theo uỷ quyền của Waku ngày 2026-12-13, rồi báo cáo kết quả. Waku không cần bấm Merge. Uỷ quyền này không bao gồm thêm API/dịch vụ trả phí, đổi thiết kế SRS, đổi quyền kho hay đưa dữ liệu truyện thật lên kho; các việc đó vẫn cần Waku duyệt.

## Luật tiết kiệm token

- Việc nhỏ, tiêu chí rõ. Không giao việc mơ hồ kiểu "làm cho tốt hơn".
- Kiểm thử tự động bắt lỗi cơ bản trước khi AI đọc code.
- Khi kiểm tra, chỉ đọc phần thay đổi và kết quả kiểm thử,
  không đọc lại toàn bộ dự án.
- Nhận xét ngắn, cụ thể, đúng chỗ. Không viết lại lịch sử dự án.
- Agent không tự mở rộng phạm vi. Thấy việc khác cần làm thì tạo thẻ mới,
  không tiện tay làm luôn.

## Luật sản phẩm

- Giao diện tiếng Việt dễ hiểu, không thuật ngữ chuyên môn.
- Mọi dữ kiện truyện phải có bằng chứng: chương, đoạn, câu gốc.
- Không tự sửa văn bản truyện của tác giả.
- Dữ liệu truyện nằm trên máy tác giả, không đưa lên dịch vụ ngoài
  khi chưa được Waku đồng ý.
- Không thêm nhà cung cấp AI hay dịch vụ trả phí khi chưa được Waku đồng ý.
- Thay đổi thiết kế trong SRS.md phải được Waku duyệt trước.

## Định nghĩa "xong"

Một thẻ việc chỉ xong khi:

- Tiêu chí đạt trên thẻ đều thỏa.
- Kiểm thử tự động xanh.
- Muse đã kiểm tra và không còn lỗi mức "Chặn gộp".
- Muse đã kiểm tra đạt và gộp theo uỷ quyền của Waku, hoặc Waku tự duyệt gộp.
