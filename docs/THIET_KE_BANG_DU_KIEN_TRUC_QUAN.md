# Thiết kế Bảng Dữ Kiện Trực Quan & Dây Liên Kết Thám Tử

> Tài liệu phân tích và đặc tả giao diện hiển thị dữ kiện dạng thẻ tên ngắn + dây liên kết động kiểu bảng thám tử, ma trận "Ai biết gì" và tìm nhanh cho Smart Story Bible (trạng thái: **Đề xuất chờ triển khai**).

## 1. Bối cảnh & Mục tiêu

- Hiện tại dữ kiện truyện hiển thị dạng danh sách nhiều chữ → dễ ngán khi số lượng tăng lên hàng chục/hàng trăm dữ kiện, tác giả ngại mở sổ khi đang viết cảnh mới.
- Mục tiêu: biến sổ dữ kiện thành **bảng quét nhanh trong 2 giây**, giữ nguyên luật sản phẩm: **không mất bằng chứng câu gốc**, không tự bịa, chạy mượt cả chế độ sáng/tối và màn hình hẹp.

## 2. Đánh giá kỹ ý tưởng (Điểm mạnh & 4 bẫy cần chặn)

### Điểm mạnh cốt lõi
1. **Thẻ chỉ hiện tên ngắn (`short_title`, 4–8 chữ do AI đặt lúc rút dữ kiện) + bấm để xem chi tiết**: loại bỏ 70–80% chữ thừa trên mặt bảng, tăng tốc độ quét mắt.
2. **Dây nối kiểu bảng thám tử (SVG curved string + animation)**: giúp tác giả nhìn thấy ngay mạch manh mối xuyên chương (VD: *Chìa khóa đồng Ch.1 → Dấu trăng khuyết Ch.2 → Kho cũ Ch.3*) mà bảng chữ phẳng không truyền tải được.
3. **Drawer chi tiết tại chỗ**: bấm thẻ mở bảng chi tiết ở cạnh phải (hoặc modal nhỏ) gồm mệnh đề đầy đủ, `Trước → Sau` (tầng B), `Ai biết gì`, trích dẫn nguyên văn `quote` và nút nhảy thẳng tới đoạn gốc — không làm mất vị trí đang nhìn trên bảng.

### 4 rủi ro kỹ thuật / trải nghiệm & cách chặn bắt buộc
1. **Rủi ro “bát mì rối” (Spaghetti strings) khi bảng có > 20 thẻ**:
   - *Chặn*: **Mặc định KHÔNG vẽ dây trên toàn bảng**; mỗi thẻ chỉ hiện huy hiệu nhỏ `🔗 N`. Chỉ khi **hover hoặc click vào 1 thẻ**, mới chạy hiệu ứng vẽ dây SVG mượt (`250ms`, `stroke-dashoffset`) nối tới các thẻ liên quan (qua `fact_links`, `clue_thread_id`, hoặc `lien_quan`), đồng thời làm mờ nhẹ (`opacity: 0.35`) các thẻ không liên quan.
2. **Rủi ro tên ngắn quá mơ hồ khi nhiều chương nhắc cùng vật/người**:
   - *Chặn*: Ngoài `short_title`, mỗi thẻ luôn mang đúng **3 tín hiệu siêu gọn**: (a) viền màu + icon tầng `A/B/C/D`, (b) nhãn chương `Ch.X`, (c) huy hiệu `🔗 N` (và cảnh báo `⚠` nếu là hố mở tầng C im lặng ≥ 20 chương).
3. **Rủi ro lag hoặc rối trên mobile & người nhạy chuyển động**:
   - *Chặn*: Tôn trọng `@media (prefers-reduced-motion: reduce)` (vẽ dây tĩnh ngay). Trên màn hình hẹp (`< 768px`), tự động chuyển sang dạng danh sách thẻ gọn + nút *“Xem N liên kết”* thay vì canvas 2D.
4. **Rủi ro dữ kiện cũ chưa có `short_title`**:
   - *Chặn*: Bổ sung trường tùy chọn `ten_ngan` / `short_title` trong JSONL (do skill `/extract-chapter-facts` sinh sẵn khi rút chương mới). Dữ kiện cũ tự fallback từ `subject + relation` rút gọn (~45 ký tự) — tương thích ngược 100%, không cần gọi AI lại.

## 3. Thiết kế tổng thể (Kết hợp 3 lớp)

### Lớp A — Thẻ tên ngắn & Bảng dây thám tử (Chế độ xem mặc định mới)
- **Mã màu & biểu tượng theo 4 tầng**:
  - `A` (Nền / Canon) — Xanh dương `📌`
  - `B` (Biến động `Trước → Sau`) — Vàng cam `⇄`
  - `C` (Câu hỏi mở / Hố) — Tím `❓` (đổi viền đỏ nếu im lặng ≥ 20 chương)
  - `D` (Hạt giống theo dõi) — Xám xanh `🌱`
- **Bố cục bảng**: chia cột theo **Chương** (hoặc gom theo **Tuyến / Nhân vật** bằng nút chuyển góc nhìn).
- **Tương tác**:
  - *Hover 1 thẻ*: vẽ dây SVG nối tới các thẻ liên kết + làm nổi cụm liên quan.
  - *Click 1 thẻ*: khóa trạng thái dây nối + mở Drawer chi tiết bên phải (hiện đủ mệnh đề, `Trước → Sau`, trích dẫn nguyên văn, nút *Xem câu gốc*, nút *Sửa tại chỗ*, nút **Bỏ qua** làm cổng chốt cuối của tác giả).
- **Chip lọc 1 chạm ngay đầu bảng**: `[Tất cả]` `[📌 Nền A]` `[⇄ Biến động B]` `[❓ Hố mở C]` `[🌱 Hạt giống D]` `[🔗 Có liên kết]` `[⚠ Quá hạn]`.

### Lớp D — Cổng kiểm duyệt cuối & Hàng chờ sạch (Lỗi cần sửa & cải thiện bắt buộc)
1. **Biến mất ngay khỏi hàng chờ khi Duyệt / Bỏ qua** *(lỗi hiện tại cần sửa)*:
   - Khi tác giả bấm **Duyệt** hoặc **Bỏ qua** trên bất kỳ **dữ kiện** hoặc **manh mối** nào trong hàng chờ, mục đó phải **rời khỏi danh sách hàng chờ ngay lập tức** (cập nhật optimistic UI + đồng bộ DB, chuyển sang tab *Đã duyệt* / *Đã bỏ* / *Đã trả*).
   - Hiện thanh thông báo ngắn (*toast*) kèm nút **Hoàn tác** trong vài giây để cứu ngay nếu bấm nhầm (ngoài ra vẫn khôi phục được trong tab *Đã bỏ* / *Đã duyệt*).
2. **Nút “Bỏ qua” như cổng cuối cùng (Final Gate) trên mọi dữ kiện**:
   - Không chỉ trong hàng chờ, mọi thẻ dữ kiện (trong Drawer chi tiết, trong tab dữ kiện theo chương và trên bảng trực quan) đều có nút **Bỏ qua** để tác giả trực tiếp loại bỏ dữ kiện rác/sai mà AI lỡ rút vào sổ chính.
   - Dữ kiện bị bỏ qua được chuyển trạng thái `rejected` (ẩn khỏi sổ chính & không làm nhiễu bảng/dây nối), không xóa cứng để vẫn khôi phục được khi cần.

### Lớp B — Ma trận “Ai biết gì” (Knowledge Matrix)
- Tab con chuyên biệt cho dữ kiện tri thức (hạng #1 trong báo cáo 10 góc):
  - **Hàng**: Bí mật / sự thật quan trọng.
  - **Cột**: Các nhân vật chính + cột **Độc giả**.
  - **Ô trạng thái**: `🟢 Biết chắc (Ch.X)` · `🟡 Nghi ngờ (Ch.X)` · `🔴 Tin sai` · `⚪ Chưa biết`.
- Bấm vào từng ô mở ngay câu gốc chứng minh nhân vật biết/nghi ở chương nào.

### Lớp C — Tìm nhanh `Ctrl+K` (Spotlight cục bộ)
- Bấm `Ctrl+K` (hoặc nút kính lúp trên thanh trên) ở bất kỳ màn hình nào để tìm tức thì xuyên qua **Tên ngắn dữ kiện + Nhân vật + Manh mối + Câu gốc (FTS5)**, dùng mũi tên + `Enter` nhảy thẳng tới thẻ hoặc đoạn truyện.

## 4. Lộ trình triển khai đề xuất (tách từng PR nhỏ)

| Giai đoạn | Phạm vi | Rủi ro | Trạng thái |
| --- | --- | --- | --- |
| **GĐ 0 (Ưu tiên sửa ngay)** | Hàng chờ sạch (Duyệt/Bỏ qua biến mất ngay khỏi hàng chờ + toast Hoàn tác) & nút **Bỏ qua** (Final Gate) trên mọi dữ kiện | Thấp | Xong (PR #191) |
| **GĐ 1** | Thêm `short_title` (tùy chọn + fallback) vào schema/JSONL skill + thẻ tên ngắn có màu/icon + Drawer chi tiết + chip lọc | Thấp | Xong (PR #191) |
| **GĐ 2** | Lớp dây nối SVG animation kiểu bảng thám tử (hover/click focus, `prefers-reduced-motion`, fallback mobile) | Trung bình | Xong (PR #191) |
| **GĐ 3** | Ma trận “Ai biết gì” (Bí mật × Nhân vật/Độc giả) + cảnh báo kịch tính | Trung bình | Xong |
| **GĐ 4** | Tìm nhanh `Ctrl+K` chia 2 cột có xem trước tức thì | Thấp | Xong |
