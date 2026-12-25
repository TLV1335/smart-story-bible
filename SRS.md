# Smart Story Bible — Tài liệu yêu cầu dự án (SRS)

> Đặc tả yêu cầu sản phẩm, nguyên tắc bằng chứng, kiến trúc máy nhà và mô hình dữ liệu cốt lõi.

Phiên bản: 0.2 — 2026-12-13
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
   Mỗi dữ kiện phải kèm chương, đoạn và câu gốc. Trước khi so khớp, hệ thống
   chuẩn hóa văn bản (Unicode NFC, thống nhất dấu ngoặc kép/gạch ngang/ba chấm,
   gộp khoảng trắng thừa) rồi yêu cầu câu bằng chứng khớp chính xác trong đoạn
   đã chỉ định (`exact substring`). Không khớp thì dữ kiện bị loại và báo rõ.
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

## 3. Kiến trúc tổng thể và ngăn xếp công nghệ

```text
GitHub (mã nguồn + quản lý việc)
   |
   +--> Vercel: giao diện web tĩnh (React + Vite, TypeScript), .vercel.app miễn phí
   |
   +--> Đường hầm bảo mật (Cloudflare Tunnel hoặc Tailscale)
            |
            +--> Máy của tác giả
                   - Ứng dụng phía máy chủ (Python + FastAPI)
                   - Xác thực 1 tài khoản tác giả + giới hạn CORS theo tên miền Vercel
                   - Kho dữ liệu truyện (SQLite + FTS5 + file gốc)
                   - Vector tìm kiếm theo ý nghĩa (mô hình nhúng chạy tại máy)
                   - Hàng chờ xử lý chương
```

Lý do chọn ngăn xếp này: Python + FastAPI + SQLite tối ưu cho xử lý văn bản
tiếng Việt (`.docx`, `.txt`, `.md`) và các bài toán Data Science ở Giai đoạn 3
(nhúng vector trên máy, phân tích mạng quan hệ, đo chất lượng rút dữ kiện);
React + Vite tạo giao diện web tĩnh gọn nhẹ, dễ đặt trên Vercel mà không tốn
chi phí máy chủ.

Khi máy của tác giả tắt, giao diện vẫn mở được nhưng không đọc được kho
truyện. Đây là đánh đổi đã chấp nhận để dữ liệu ở nhà và chi phí bằng không.

## 4. Luồng nhập 100 chương

1. Tác giả tải lên một file truyện hoặc nhiều file chương
   (txt, docx, md ở giai đoạn đầu).
2. Code tách thành từng chương theo tiêu đề, rồi tách đoạn và câu.
   Mỗi đoạn có mã định danh duy nhất (UUID) và mã băm (hash) nội dung kèm
   thứ tự trong chương. Khi tác giả sửa chương cũ rồi nhập lại: giữ nguyên các
   đoạn không đổi; với bằng chứng trỏ vào đoạn bị sửa hoặc xóa, hệ thống tự
   tìm khớp lại theo câu gốc trong chương — nếu không còn khớp thì gắn cờ
   "cần tác giả kiểm tra lại", không xóa âm thầm.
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

Hệ thống hỗ trợ nhiều truyện ngay từ đầu (mọi bảng dữ liệu đều gắn mã truyện
`story_id`) để tác giả dễ tách biệt truyện mẫu kiểm thử với các bộ truyện thật.

- **Truyện**: mã truyện, tên, tác giả, ngày tạo.
- **Chương**: mã truyện, số thứ tự, tiêu đề, loại cảnh/chương (chính truyện /
  hồi tưởng / ngoại truyện), văn bản gốc, trạng thái xử lý.
- **Đoạn**: mã đoạn (UUID), thuộc chương nào, thứ tự, nội dung, mã băm nội dung.
- **Thực thể**: mã truyện, loại (nhân vật, địa điểm, vật phẩm, phe phái,
  khái niệm), tên chính và danh sách tên gọi khác.
- **Dữ kiện**: mã truyện, chủ thể, quan hệ, đối tượng, chương bắt đầu, chương
  kết thúc (nếu có), nhãn ngữ cảnh (chính truyện / hồi tưởng), mức chắc chắn
  (khẳng định / suy luận / chưa chắc), trạng thái bằng chứng (hợp lệ / cần
  kiểm tra lại), bằng chứng.
- **Tri thức của nhân vật**: nhân vật, điều đã biết, biết từ chương nào,
  bằng chứng.
- **Manh mối**: nội dung, chương gieo, chương trả (nếu đã trả), trạng thái,
  bằng chứng.
- **Cảnh báo mâu thuẫn**: loại mâu thuẫn, hai bằng chứng đối nhau, trạng thái
  (chờ xem / đã xử lý / bỏ qua có lý do kèm ghi chú của tác giả).
- **Tóm tắt**: theo chương, theo hồi, toàn truyện. Cập nhật phần bị ảnh
  hưởng khi có chương mới, không viết lại toàn bộ.

## 6. Chức năng theo giai đoạn

### Giai đoạn 1 — Không cần API, dùng được ngay

- Nhập truyện, tách chương và đoạn, báo cáo kết quả tách.
- Khai danh sách nhân vật và tên gọi khác.
- Code tự tìm mọi lần nhân vật được nhắc tên: chương đầu, chương gần nhất,
  số lần được nhắc, nhân vật hay xuất hiện cùng trong cùng đoạn/chương.
- Tìm kiếm toàn truyện theo chữ (SQLite FTS5).
- Xem chương gốc, nhảy tới đoạn chứa kết quả tìm kiếm.
- Đánh dấu manh mối thủ công, xem danh sách manh mối chưa trả.
- Muse rút dữ kiện từ chương được giao và nạp vào hệ thống bằng file JSON
  chuẩn hóa (qua giao diện web hoặc CLI) theo định dạng dữ kiện ở mục 5.

Tiêu chí xong giai đoạn 1: nhập được truyện mẫu 100 chương, tách đúng số
chương, tìm được nhân vật và xem được các chương nhân vật xuất hiện.

### Giai đoạn 2 — Sổ truyện có bằng chứng

- Hàng chờ duyệt dữ kiện mơ hồ.
- Trang nhân vật: tên gọi khác, dòng thời gian xuất hiện, quan hệ,
  điều nhân vật đã biết.
- Kiểm tra mâu thuẫn bằng luật cứng (chỉ chạy trên dữ kiện có cấu trúc — phân
  biệt rõ "có mặt thực sự" với "được nhắc tên" ở Giai đoạn 1): nhân vật đã chết
  lại có mặt, nhân vật biết bí mật trước chương được tiết lộ, vật phẩm ở hai nơi.
  Tôn trọng nhãn hồi tưởng/ngoại truyện và cho phép tác giả bấm "Bỏ qua (hợp lý)"
  kèm lý do để cảnh báo không lặp lại.
- Cảnh báo manh mối gieo lâu chưa trả.
- Hỏi đáp trên dữ kiện đã lưu: mặc định chạy không cần AI bằng truy vấn cấu
  trúc + tìm kiếm toàn văn (SQLite FTS5) kèm gợi ý mẫu câu hỏi tiếng Việt
  (0% bịa, chạy mượt trên CPU). Câu trả lời kèm số chương và câu gốc; không có
  dữ kiện thì báo không có dữ liệu. Tầng LLM tổng hợp câu trả lời tự nhiên
  (cục bộ hoặc API) là tùy chọn cắm thêm về sau.

### Giai đoạn 3 — Tìm kiếm theo ý nghĩa và phân tích

- Vector hoá từng đoạn bằng mô hình nhúng chạy trên máy, tìm theo ý nghĩa.
- Phân tích Data Science: nhân vật trung tâm của mạng quan hệ, quan hệ
  thay đổi nhanh nhất, nhịp cảm xúc theo chương, manh mối bị quên lâu nhất.
- Đo chất lượng rút dữ kiện trên tập chương mẫu đã duyệt tay:
  tỉ lệ dữ kiện đúng, tỉ lệ bỏ sót, tỉ lệ bằng chứng hợp lệ.

### Giai đoạn 4 — Mở từ xa an toàn

- Đăng nhập chỉ một tài khoản tác giả: xác thực ngay tại máy chủ trên máy nhà
  (cấu hình bằng biến môi trường với mật khẩu băm + phiên đăng nhập cookie
  HttpOnly/token có hạn), giới hạn CORS đúng tên miền `.vercel.app`, không cần
  dịch vụ đăng nhập bên thứ 3.
- Đường hầm bảo mật (Cloudflare Tunnel hoặc Tailscale) từ Vercel về máy nhà
  (có thể bật thêm lớp bảo vệ Cloudflare Access / Tailscale ở tầng đường hầm).
- Sao lưu kho dữ liệu tự động, xuất dữ kiện ra định dạng mở (JSON) và khôi phục
  được.

## 7. Yêu cầu giao diện

- Tiếng Việt dễ hiểu, không dùng thuật ngữ chuyên môn trên giao diện.
- Có bộ chọn truyện gọn ở thanh đầu trang (để chuyển nhanh giữa truyện mẫu và
  các bộ truyện thật). Màn hình chính trả lời ngay ba câu cho truyện đang chọn:
  truyện có bao nhiêu chương, nhân vật chính là ai, manh mối nào đang chờ.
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
