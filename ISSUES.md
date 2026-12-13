# Danh sách thẻ việc khởi đầu — Smart Story Bible

Mỗi mục dưới đây là một thẻ việc (issue) trên GitHub.
Thứ tự làm từ trên xuống. Mỗi thẻ ghi tiêu chí đạt để Muse kiểm tra.

## Giai đoạn 1 — Không cần API

### 1. Khung dự án và trang chủ
- Mục tiêu: dựng khung Frontend (React + Vite, TypeScript) và Backend
  (Python + FastAPI + SQLite), hỗ trợ nhiều truyện (`story_id`), giao diện
  tiếng Việt.
- Đạt khi: dự án chạy được trên máy; mở trang thấy tên dự án, bộ chọn truyện
  gọn ở thanh đầu trang, số chương, số nhân vật, số manh mối chờ của truyện
  đang chọn.

### 2. Nhập truyện và tách chương
- Mục tiêu: tải lên file txt/docx/md, tách chương và đoạn; mỗi đoạn có UUID
  và mã băm (hash) nội dung.
- Đạt khi: nhập truyện mẫu 100 chương tách đúng 100 chương; báo cáo chương nào
  nghi ngờ tách sai; nhập lại không tạo trùng; khi nhập lại chương đã sửa, giữ
  nguyên đoạn không đổi và tự tái neo bằng chứng theo câu gốc (không khớp thì
  gắn cờ "cần tác giả kiểm tra lại", không xóa âm thầm).

### 3. Xem chương và tìm kiếm toàn truyện
- Mục tiêu: đọc chương gốc, tìm theo chữ bằng SQLite FTS5, nhảy tới đoạn chứa
  kết quả.
- Đạt khi: tìm một cụm từ thấy đúng các chương chứa nó, bấm vào tới đúng đoạn.

### 4. Nhân vật và tên gọi khác
- Mục tiêu: khai nhân vật, tên gọi khác; code tìm mọi lần nhân vật được nhắc
  tên.
- Đạt khi: trang nhân vật hiện chương đầu, chương gần nhất, số lần được nhắc,
  nhân vật hay xuất hiện cùng trong cùng đoạn/chương.

### 5. Manh mối thủ công
- Mục tiêu: đánh dấu manh mối từ đoạn văn, xem danh sách chưa trả.
- Đạt khi: tạo manh mối từ một đoạn, đánh dấu đã trả ở chương khác,
  danh sách chờ cập nhật đúng.

### 6. Nạp dữ kiện do Muse rút
- Mục tiêu: định dạng file JSON chuẩn hóa kèm bằng chứng, nạp vào hệ thống qua
  giao diện web hoặc CLI.
- Đạt khi: kiểm chứng câu bằng chứng sau khi chuẩn hóa văn bản (Unicode NFC,
  thống nhất dấu câu/khoảng trắng) và khớp chính xác đoạn trích
  (`exact substring`); dữ kiện hợp lệ được lưu và hiện trên trang nhân vật;
  dữ kiện không khớp bị loại và báo rõ.

## Giai đoạn 2 — Sổ truyện có bằng chứng

### 7. Hàng chờ duyệt dữ kiện mơ hồ
- Đạt khi: dữ kiện chưa chắc nằm trong hàng chờ; duyệt hoặc bỏ đều ghi lại
  quyết định của tác giả.

### 8. Tri thức của nhân vật
- Đạt khi: xem được nhân vật biết điều gì, từ chương nào, kèm bằng chứng.

### 9. Kiểm tra mâu thuẫn bằng luật cứng
- Đạt khi: chỉ chạy trên dữ kiện có cấu trúc (phân biệt "có mặt thực sự" với
  "được nhắc tên"); bắt được nhân vật đã chết lại có mặt, biết bí mật sớm,
  vật phẩm ở hai nơi; mỗi cảnh báo kèm hai bằng chứng đối nhau; tôn trọng nhãn
  hồi tưởng/ngoại truyện và cho phép tác giả bấm "Bỏ qua (hợp lý)" kèm lý do
  để không báo lại.

### 10. Cảnh báo manh mối bị quên
- Đạt khi: manh mối gieo quá số chương quy định mà chưa trả thì hiện cảnh báo.

### 11. Hỏi đáp trên dữ kiện
- Đạt khi: mặc định chạy không cần AI bằng truy vấn cấu trúc + SQLite FTS5
  kèm gợi ý mẫu câu hỏi tiếng Việt (0% bịa); câu trả lời kèm số chương và câu
  gốc; không có dữ kiện thì trả lời không có dữ liệu.

## Giai đoạn 3 — Tìm kiếm theo ý nghĩa và phân tích

### 12. Vector hoá đoạn truyện trên máy
- Đạt khi: tìm theo ý nghĩa ra đoạn liên quan dù không trùng chữ;
  chạy hoàn toàn trên máy, không gọi dịch vụ ngoài.

### 13. Phân tích mạng quan hệ nhân vật
- Đạt khi: hiện nhân vật trung tâm, cặp quan hệ thay đổi nhiều nhất,
  biểu đồ dễ hiểu bằng tiếng Việt.

### 14. Đo chất lượng rút dữ kiện
- Đạt khi: có tập chương mẫu duyệt tay và báo cáo tỉ lệ đúng, bỏ sót,
  bằng chứng hợp lệ.

## Giai đoạn 4 — Mở từ xa an toàn

### 15. Đăng nhập một tài khoản
- Đạt khi: xác thực tại máy chủ FastAPI trên máy nhà (cấu hình mật khẩu băm
  qua biến môi trường + phiên cookie HttpOnly/token có hạn), giới hạn CORS đúng
  tên miền `.vercel.app`; chưa đăng nhập không xem được dữ liệu truyện.

### 16. Đường hầm bảo mật và Vercel
- Đạt khi: mở địa chỉ .vercel.app từ điện thoại, đăng nhập,
  đọc được kho truyện trên máy nhà; tắt máy nhà thì báo rõ kho đang đóng.

### 17. Sao lưu và khôi phục
- Đạt khi: sao lưu tự động theo lịch, xuất được dữ kiện ra định dạng mở (JSON),
  khôi phục thử thành công trên bản sao dữ liệu.
