# Smart Story Bible — Tài liệu yêu cầu dự án (SRS)

Phiên bản: 0.1 — 2026-12-13
Chủ dự án: Waku
Người quản lý và kiểm tra: Muse
Người viết code: Codex / Antigravity / agent được giao việc

## 1. Ý tưởng

Smart Story Bible là sổ truyện thông minh cho tiểu thuyết dài kỳ tiếng Việt.

Tác giả nhập truyện đã viết, kể cả một lần 100 chương. Hệ thống tách chương,
lưu văn bản gốc, rút dữ kiện có bằng chứng và giúp tác giả tra cứu:

- Nhân vật nào xuất hiện ở chương nào, còn gọi bằng tên nào khác.
- Ai gặp ai, quan hệ thay đổi ra sao theo thời gian.
- Ai biết bí mật gì, biết từ chương nào.
- Manh mối nào đã gieo, manh mối nào lâu chưa được trả.
- Chỗ nào trong truyện có dấu hiệu mâu thuẫn.

Đây là dự án Data Science thật, không phải bản trình diễn AI. Giá trị nằm ở
dữ liệu tích lũy và khả năng kiểm chứng, không nằm ở việc sinh thêm văn bản.

## 2. Nguyên tắc cốt lõi

1. **Code làm khung, AI làm phần đọc hiểu.**
   Code tách chương, lưu trữ, tìm kiếm, kiểm tra bằng luật cứng và kiểm chứng
   bằng chứng. AI đọc chương và rút dữ kiện, tóm tắt, xử lý chỗ mơ hồ.
2. **Không dữ kiện nào không có bằng chứng.**
   Mỗi dữ kiện phải kèm chương, đoạn và câu gốc. Câu bằng chứng không tồn tại
   trong văn bản gốc thì dữ kiện bị loại.
3. **Đọc một lần, dùng nhiều lần.**
   Mỗi chương chỉ xử lý một lần khi nhập. Câu hỏi sau đó chỉ lấy dữ kiện
   liên quan, không đọc lại toàn bộ truyện.
4. **Tác giả là người quyết cuối.**
   Dữ kiện mơ hồ đi vào hàng chờ duyệt. Hệ thống không tự ý sửa truyện.
5. **Dữ liệu ở nhà tác giả.**
   Kho truyện nằm trên máy của tác giả. Giao diện có thể đặt trên Vercel,
   dữ liệu đọc qua đường hầm bảo mật về máy nhà.
6. **Không khóa vào một nhà cung cấp AI.**
   Giai đoạn đầu không cần API: Muse rút dữ kiện và nạp vào hệ thống.
   Sau này có thể nối API đám mây hoặc mô hình chạy trên máy.

## 3. Kiến trúc tổng thể

```text
GitHub (mã nguồn + quản lý việc)
   |
   +--> Vercel: giao diện web, đăng nhập, địa chỉ .vercel.app miễn phí
   |
   +--> Đường hầm bảo mật (Cloudflare Tunnel hoặc Tailscale)
            |
            +--> Máy của tác giả
                   - Ứng dụng phía máy chủ
                   - Kho dữ liệu truyện (SQLite + file gốc)
                   - Vector tìm kiếm theo ý nghĩa (mô hình nhúng chạy tại máy)
                   - Hàng chờ xử lý chương
```

Khi máy của tác giả tắt, giao diện vẫn mở được nhưng không đọc được kho
truyện. Đây là đánh đổi đã chấp nhận để dữ liệu ở nhà và chi phí bằng không.

## 4. Luồng nhập 100 chương

1. Tác giả tải lên một file truyện hoặc nhiều file chương
   (txt, docx, md ở giai đoạn đầu).
2. Code tách thành từng chương theo tiêu đề, rồi tách đoạn và câu.
   Mỗi đoạn có mã định danh ổn định: chương, thứ tự đoạn.
3. Hệ thống báo trước: tách được bao nhiêu chương, chương nào nghi ngờ
   tách sai để tác giả kiểm tra.
4. Các chương vào hàng chờ, xử lý lần lượt. Chương nào lỗi thì chạy lại
   đúng chương đó, không chạy lại toàn bộ.
5. Trước khi xử lý toàn bộ, chạy thử 5 chương đầu để tác giả duyệt chất
   lượng rút dữ kiện.
6. Dữ kiện rút ra được kiểm chứng bằng chứng bằng code, rồi mới lưu.
7. Dữ kiện mơ hồ (trùng tên, tên gọi khác, quan hệ chưa rõ) vào hàng chờ
   duyệt của tác giả.

## 5. Mô hình dữ liệu tối thiểu

- **Truyện**: tên, tác giả, ngày tạo.
- **Chương**: số thứ tự, tiêu đề, văn bản gốc, trạng thái xử lý.
- **Đoạn**: thuộc chương nào, thứ tự, nội dung.
- **Thực thể**: nhân vật, địa điểm, vật phẩm, phe phái, khái niệm.
  Mỗi thực thể có tên chính và danh sách tên gọi khác.
- **Dữ kiện**: chủ thể, quan hệ, đối tượng, chương bắt đầu, chương kết thúc
  (nếu có), mức chắc chắn (khẳng định / suy luận / chưa chắc), bằng chứng.
- **Tri thức của nhân vật**: nhân vật, điều đã biết, biết từ chương nào,
  bằng chứng.
- **Manh mối**: nội dung, chương gieo, chương trả (nếu đã trả), trạng thái.
- **Tóm tắt**: theo chương, theo hồi, toàn truyện. Cập nhật phần bị ảnh
  hưởng khi có chương mới, không viết lại toàn bộ.

## 6. Chức năng theo giai đoạn

### Giai đoạn 1 — Không cần API, dùng được ngay

- Nhập truyện, tách chương và đoạn, báo cáo kết quả tách.
- Khai danh sách nhân vật và tên gọi khác.
- Code tự tìm mọi lần nhân vật xuất hiện: chương đầu, chương gần nhất,
  số lần xuất hiện, nhân vật hay xuất hiện cùng.
- Tìm kiếm toàn truyện theo chữ.
- Xem chương gốc, nhảy tới đoạn chứa kết quả tìm kiếm.
- Đánh dấu manh mối thủ công, xem danh sách manh mối chưa trả.
- Muse rút dữ kiện từ chương được giao và nạp vào hệ thống theo định dạng
  dữ kiện ở mục 5.

Tiêu chí xong giai đoạn 1: nhập được truyện mẫu 100 chương, tách đúng số
chương, tìm được nhân vật và xem được các chương nhân vật xuất hiện.

### Giai đoạn 2 — Sổ truyện có bằng chứng

- Hàng chờ duyệt dữ kiện mơ hồ.
- Trang nhân vật: tên gọi khác, dòng thời gian xuất hiện, quan hệ,
  điều nhân vật đã biết.
- Kiểm tra mâu thuẫn bằng luật cứng: nhân vật đã chết lại xuất hiện,
  nhân vật biết bí mật trước chương được tiết lộ, vật phẩm ở hai nơi.
- Cảnh báo manh mối gieo lâu chưa trả.
- Hỏi đáp trên dữ kiện đã lưu, câu trả lời kèm số chương bằng chứng.
  Không có dữ kiện thì trả lời không có dữ liệu, không bịa.

### Giai đoạn 3 — Tìm kiếm theo ý nghĩa và phân tích

- Vector hoá từng đoạn bằng mô hình nhúng chạy trên máy, tìm theo ý nghĩa.
- Phân tích Data Science: nhân vật trung tâm của mạng quan hệ, quan hệ
  thay đổi nhanh nhất, nhịp cảm xúc theo chương, manh mối bị quên lâu nhất.
- Đo chất lượng rút dữ kiện trên tập chương mẫu đã duyệt tay:
  tỉ lệ dữ kiện đúng, tỉ lệ bỏ sót, tỉ lệ bằng chứng hợp lệ.

### Giai đoạn 4 — Mở từ xa an toàn

- Đăng nhập chỉ một tài khoản tác giả.
- Đường hầm bảo mật từ Vercel về máy nhà.
- Sao lưu kho dữ liệu tự động, khôi phục được.

## 7. Yêu cầu giao diện

- Tiếng Việt dễ hiểu, không dùng thuật ngữ chuyên môn trên giao diện.
- Màn hình chính trả lời ngay ba câu: truyện có bao nhiêu chương,
  nhân vật chính là ai, manh mối nào đang chờ.
- Mọi dữ kiện bấm vào xem được câu gốc và chương gốc.
- Dùng tốt trên điện thoại và máy tính.

## 8. Ngoài phạm vi

- Không sinh văn bản truyện thay tác giả.
- Không tự sửa truyện.
- Không nhiều người dùng, không mạng xã hội.
- Không thuê máy chủ ở giai đoạn đầu.

## 9. Rủi ro và cách giảm

- **AI bịa dữ kiện** → bắt buộc bằng chứng, code kiểm chứng câu gốc,
  hàng chờ duyệt, đo chất lượng trên chương mẫu.
- **Tách chương sai** → báo cáo kết quả tách trước khi xử lý,
  cho tác giả sửa cách tách.
- **Trùng nhân vật do nhiều tên gọi** → danh sách tên gọi khác,
  gợi ý nối tên phải qua duyệt.
- **Hao token khi nhiều agent làm việc** → xem luật quản lý trong AGENTS.md.
- **Mất dữ liệu** → kho dữ liệu sao lưu, mã nguồn trên GitHub,
  dữ kiện xuất ra được thành file mở.
