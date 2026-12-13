# Harness làm việc cho agent

Giao việc bằng một trong các câu `Đọc setup.md và làm thẻ #1`, `Đọc setup.md và tiếp tục PR #N`
hoặc `Đọc setup.md và kiểm tra dự án`. Nếu chỉ được yêu cầu đọc file, chạy bước **Nạp ngữ cảnh** ở chế độ kiểm tra rồi báo cáo.

## 1. Nạp ngữ cảnh

- **Nhận thẻ mới.** Đọc [AGENTS.md](AGENTS.md), [SRS.md](SRS.md) và
  [HARNESS.md](HARNESS.md) mục 0, 7, 8. Thẻ GitHub chứa phạm vi và tiêu chí
  hiện hành. Đọc đúng mục trong [ISSUES.md](ISSUES.md) khi cần đối chiếu
  hoặc khi thiếu quyền đọc GitHub. Nếu các nguồn khác nhau về kết quả cần
  giao, nhờ Muse làm rõ phần đó và tiếp tục phần độc lập. Waku duyệt thay đổi thiết kế.
- **Tiếp tục PR.** Đọc ghi chú bàn giao và chạy `git status --short --branch`.
  Đối chiếu commit với lần kiểm thử đã ghi. Đọc phần thay đổi từ mốc đó,
  nhận xét chưa xử lý và kết quả CI mới nhất. Nạp lại tài liệu bắt buộc nếu
  chúng vắng trong ngữ cảnh hiện tại hoặc đã thay đổi.
- **Chỉ kiểm tra.** Xem trạng thái Git, file được theo dõi và phần dự án được
  yêu cầu kiểm tra. Chỉ kiểm tra phiên bản công cụ, SQLite FTS5 hoặc thiết lập
  GitHub khi liên quan đến yêu cầu. Dùng `git ls-files` để xem file,
  `gh workflow list --all` để xem CI và hướng dẫn trong kho để kiểm tra
  môi trường. Nếu chưa có ứng dụng hoặc CI, ghi rõ phần chưa thể kiểm thử.
  Giữ nguyên kho và thẻ.

## 2. Làm một việc tại một thời điểm

1. Dùng nhánh và PR hiện có của thẻ hoặc tạo nhánh `issue-<số>-<tên-ngắn>`
   từ nhánh chính đã xác minh. Giữ nguyên thay đổi có sẵn.
2. Chọn một tiêu chí chưa có bằng chứng kiểm tra. Tìm điểm bắt đầu bằng
   `rg -l` rồi đọc đúng hàm, đoạn mã và kiểm thử liên quan. Mở rộng phạm vi
   đọc khi tìm được phụ thuộc hoặc khi kết quả kiểm tra chỉ ra vấn đề.
3. Ghép tiêu chí với lệnh kiểm thử hoặc thao tác xác minh. Chạy bài kiểm thử
   nhỏ nhất có thể phát hiện sai khác, sửa trong phạm vi thẻ rồi chạy lại.
   Khi lỗi, giữ tên bài kiểm thử và đoạn lỗi liên quan. Chỉ mở nhật ký đầy
   đủ khi phần trích chưa đủ để xác định nguyên nhân.
4. Chuyển sang tiêu chí tiếp theo. Trước khi bàn giao, chạy các kiểm tra
   hồi quy liên quan và lệnh dựng ứng dụng nếu có. Với giao diện, thử luồng
   thật ở kích thước máy tính và điện thoại. Với tài liệu, kiểm tra liên kết
   và lệnh mẫu. Ghi rõ kiểm tra đạt, lỗi hoặc chưa chạy.

Dùng dữ liệu giả lập và quyền tối thiểu. Giữ truyện thật và bí mật ngoài kho.
Theo HARNESS mục 7, Muse rà soát
thay đổi ở script cài đặt, script kiểm thử, hook, cấu hình agent và CI trước
khi chạy. Dùng công cụ đã được giao. Nếu hết hạn mức, ghi điểm dừng để Waku quyết.

## 3. Gửi duyệt và nối tiếp phiên sau

Soát phần thay đổi, cả file mới, rồi nộp đúng một PR cho thẻ khi được giao.
Đính kèm kết quả kiểm tra để Muse đối chiếu. Khi CI đỏ, đọc tác vụ lỗi,
sửa nguyên nhân rồi chạy lại phần liên quan. Sửa trên cùng PR và giữ các
commit đã qua kiểm tra. Tối đa 3 vòng sửa trên cả PR. Hết vòng còn lỗi,
báo Waku. Muse kiểm tra, Waku duyệt gộp theo AGENTS.md.

Khi sắp đổi phiên, khi bị chặn hoặc khi gửi duyệt, cập nhật một ghi chú
trong thẻ hoặc PR nếu có quyền. Nếu chỉ kiểm tra hoặc chưa có quyền ghi,
trả ghi chú trong chat. Dẫn đến kết quả kiểm thử thay vì dán lại nhật ký.

```text
Thẻ / nhánh / PR / commit đã kiểm tra
Agent / mô hình nếu biết / vòng sửa trên 3
Tiêu chí → lệnh hoặc thao tác → đạt, lỗi hoặc chưa chạy
Điểm vướng / bước tiếp theo / người cần quyết định
```

Quy trình dựa trên HARNESS mục 8, cách nạp ngữ cảnh theo nhu cầu của
[OpenAI](https://openai.com/index/harness-engineering/) và cách bàn giao
giữa các phiên của [Anthropic](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents).
