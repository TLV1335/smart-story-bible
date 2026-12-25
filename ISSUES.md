# Danh sách việc và trạng thái — Smart Story Bible

> Tổng hợp các đợt thẻ việc đã hoàn thành (Xong) và phần kiểm thử/hoàn thiện còn Chưa xong.

Mọi mục dưới đây đối chiếu theo nhánh `main` hiện tại (`26e04c9`) và bảng kiểm thử chi tiết tại [docs/BAN_GIAO_TRIEN_KHAI_VA_TIEN_DO.md](docs/BAN_GIAO_TRIEN_KHAI_VA_TIEN_DO.md).

## 1. Các đợt việc đã gộp vào `main` (Xong)

| Đợt việc | Phạm vi chính | Trạng thái | PR đã gộp |
| --- | --- | --- | --- |
| #1–#17 · Nền tảng Giai đoạn 1–4 | Khung ứng dụng, nhập/tách chương, FTS5, nhân vật, manh mối, nạp JSON, hàng chờ duyệt, tri thức, mâu thuẫn, hỏi đáp, vector, mạng quan hệ, đo chất lượng, auth, Tailscale/Vercel, sao lưu | **Xong** | PR #25–#49 |
| #50–#120 · Hoàn thiện UI & vận hành | Cây chương theo hồi, trình đọc toàn màn hình, cài đặt hệ thống, đổi mật khẩu, Dropbox backup, sửa dark mode, tương tác sơ đồ quan hệ | **Xong** | PR #52–#121, #138 |
| #139, #140 · Tinh gọn mặt tiền & đọc/hỏi đáp | Phân mức dữ kiện, rút gọn liên kết ngược, hỏi đáp có ngưỡng, popup câu gốc, trang chủ xem nhanh | **Xong** | PR #141, #142 |
| #143, #144 · Xóa truyện & bố cục ba cột | Nút xóa truyện kèm xác nhận tên/số chương; giao diện ba cột phong cách Muse | **Xong** | PR #145, #146 |
| #147, #148, #151 · Rail cố định, timeline & kéo thả file | Rail trái biểu tượng có tooltip, top bar cố định; timeline tự chỉnh/hoàn tác/giữ chỉnh tay; vùng kéo thả file thống nhất | **Xong** | PR #149, #150, #152 |
| #153 & sửa lỗi ổn định sau đó | Phân cấp dữ kiện, chỉ manh mối đánh dấu mới treo, chống trùng/gợi ý trả, dọn pending mất bằng chứng, bảng nhân vật | **Xong** | PR #153–#163 |
| #128 · Đường truy cập của Muse | Kiểm quyền gateway theo truyện/thao tác, nhật ký, snapshot và giữ chốt tác giả | **Xong** | PR #164 |
| #165 · Sửa vị trí bằng chứng JSONL | Hỗ trợ `paragraph_position` khi câu trích lặp trong cùng chương | **Xong** | PR #166 |

## 2. Phần việc hiện tại còn Chưa xong

| Hạng mục / Issue | Trạng thái | Phần còn thiếu cần làm tiếp |
| --- | --- | --- |
| **#129 · Dữ kiện đầu vào** | **Chưa xong** | Đã xong `B1`, `B2` (PR #166) và `B5`; còn `B3` (nhập/nhập lại trên UI, `replace_existing`), `B4` (thực thể ghép, địa điểm, 4 cách hiển thị nguồn) và `B6`. |
| **#130 · Hồ sơ sống nhân vật và quan hệ** | **Chưa xong** | Đã có nền `C1` và PR #160/#161; còn kiểm tra `C2` (sơ đồ 3 tầng), `C3` (hồ sơ theo chương), `C4` (cập nhật tăng dần & giữ chỉnh tay) và `C5`. |
| **#131 · Bí mật, tri thức và manh mối** | **Chưa xong** | Đã chốt quy tắc `D1` (#153) và gộp #158–#160; còn kiểm tra `D2` (5 mức biết), `D3` (vòng đời & bộ đếm), `D4` (dữ liệu cũ/lặp) và `D5`. |
| **#132 · Hỏi đáp và báo cáo tuyến truyện** | **Chưa xong** | Đã có `E1`, mới thử API một phần cho `E2`/`E4`; còn kiểm giao diện mở nguồn, `E3` (báo cáo & cách ly), xác nhận OmniRoute tắt mặc định và `E5`. |
| **Nghiệm thu liên luồng (`N1`–`N8`)** | **Chưa xong** | Chưa kiểm thử đầy đủ 8 luồng nối tiếp trên giao diện trình duyệt bằng kho mẫu và bản tổng kết cuối của Muse/Waku. |

## 3. Quy tắc giữ trạng thái chuẩn

- Chỉ đánh dấu **Xong** sau khi kiểm thử đạt, CI/Sonar xanh và PR tương ứng đã gộp vào `main`.
- Khi thay đổi thiết kế trong [SRS.md](SRS.md), đối chiếu lại mục này theo luật [`.agents/rules/story-docs.md`](.agents/rules/story-docs.md).
