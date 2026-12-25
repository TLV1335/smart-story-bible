# Bàn giao triển khai và tiến độ

> Danh sách kiểm tra bàn giao hiện tại, bộ dữ liệu mẫu dùng chung và các hạng mục kiểm thử còn chưa xong.

Mốc đối chiếu ngày **25/12/2026** trên `main` tại `26e04c9`. Toàn bộ nhánh công việc hiện không có PR nào đang mở: **Hạng mục A (#128)** đã gộp xong qua **PR #164**; một phần **Hạng mục B (#165)** đã gộp xong qua **PR #166**.

## 1. Bảng trạng thái hiện tại

| Hạng mục | Hiện trạng trên `main` (`26e04c9`) | Trạng thái | Ghi chú PR / Bước tiếp theo |
| --- | --- | --- | --- |
| A · #128 · Đường truy cập của Muse | Đã kiểm quyền gateway, nhật ký, snapshot và giữ chốt tác giả | **Xong** | Đã gộp PR #164 (`26e04c9`) |
| B · #129 · Dữ kiện đầu vào | `B1`, `B2` (#165) và `B5` đã xong; các luồng nhập lại/thực thể còn dở | **Chưa xong** | PR #166 đã gộp; còn `B3`, `B4`, `B6` |
| C · #130 · Hồ sơ sống | Có nền hồ sơ 3 tầng, snapshot, tóm tắt phiên bản và bảng nhân vật | **Chưa xong** | Còn kiểm UI và cập nhật tăng dần `C2`–`C5` |
| D · #131 · Tri thức và manh mối | Đã chốt quy tắc `D1` (#153) và dọn trùng/câu gợi ý trả | **Chưa xong** | Còn kiểm thực tế 5 mức biết và vòng đời `D2`–`D5` |
| E · #132 · Hỏi đáp và báo cáo | Có `E1`; mới thử API một phần cho `E2`/`E4` trên kho mẫu | **Chưa xong** | Còn kiểm UI mở nguồn, `E3`, `E4` UI và `E5` |
| N · Nghiệm thu liên luồng | Chưa chạy đủ trên trình duyệt | **Chưa xong** | Còn `N1`–`N8` |

Các số `#128`–`#132` là issue gốc để truy vết. Trạng thái dùng chung là **Chưa làm → Đang làm → Chờ kiểm tra → Xong**. Chỉ đánh dấu `- [x]` hoặc **Xong** sau khi có bằng chứng đạt và PR đã gộp vào `main`.

## 2. Cách dùng và chuẩn bị kho kiểm thử (dữ liệu giả lập)

1. Đọc [AGENTS.md](../AGENTS.md), [SRS.md](../SRS.md) và [ISSUES.md](../ISSUES.md) trước khi nhận mục chưa xong.
2. Làm trên nhánh riêng `issue-<số>-<tên-ngắn>`, kiểm thử bằng dữ liệu giả lập trong thư mục tạm, tuyệt đối không dùng truyện thật hay DB cá nhân.
3. Lệnh đối chiếu từ thư mục gốc kho:

```bash
python3 scripts/check_harness.py
(cd backend && ../.venv/bin/python -m pytest -q)
(cd frontend && npm run build)
```

Khi mở giao diện với DB dùng riêng cho buổi thử (không chạm kho `private-data/`):

```bash
story_bible_test_dir="$(mktemp -d)"
STORY_BIBLE_DB_PATH="$story_bible_test_dir/bible.sqlite3" \
  .venv/bin/python -m uvicorn --app-dir backend app.main:app --host 127.0.0.1 --port 8000
```

```bash
cd frontend
VITE_API_BASE_URL=http://127.0.0.1:8000 npm run dev -- --host 127.0.0.1
```

### Bộ dữ liệu giả lập dùng chung

Tạo file Markdown với tiêu đề `# Chương 1: Bến Gió`, mỗi đoạn cách nhau một dòng trống (truyện A 5 chương, truyện B có tên Mai để kiểm tra cách ly):

| Chương | Đoạn mẫu | Mục kiểm tra chính |
| --- | --- | --- |
| 1 | “Mai gặp Thanh tại Bến Gió. Mai giữ chiếc chìa khóa đồng.” Đoạn kế tiếp “Ngày mai, âm thanh của chuông sẽ vang xa.” | Xuất hiện thật, tên riêng và từ thường, địa điểm, trạng thái ban đầu |
| 2 | “Tại Kho Sậy, Mai giao chìa khóa đồng cho Thanh và ký thỏa thuận để Thanh quyết định giờ mở kho.” Đoạn kế tiếp “Mai nhìn dấu trăng khuyết trên cổ tay Thanh rồi im lặng.” | Bước ngoặt quan hệ, trước/sau của vật, dấu hiệu cần theo dõi |
| 3 | “Mai nghi cửa kho do Thanh khóa.” Đoạn kế tiếp “Linh nói mình đã khóa cửa, dù Mai biết Linh đang trực ở Bến Gió lúc đó.” Đoạn tiếp “Vì sao chiếc chìa khóa có khắc dấu trăng khuyết?” | Suy đoán, lời nhân vật, câu hỏi mở |
| 4 | “Mai nhận ra trên chìa khóa có ký hiệu cùng kiểu với dấu trăng khuyết trên cổ tay Thanh.” | Liên kết dấu hiệu, ứng viên hé lộ, chưa xác nhận đã trả |
| 5 | “Cuốn sổ ghi chìa khóa mang dấu trăng khuyết vì nó mở tủ của Hội Trăng Khuyết.” | Câu gốc trả lời manh mối, thao tác tác giả xác nhận |

Giới hạn an toàn: dữ liệu truyện thật, DB thật, bản sao lưu, token và nội dung nhật ký riêng chỉ nằm trên máy được phép, không đưa lên Git.

## 3. Hạng mục B · #129 · Dữ kiện sạch từ khâu trích (Chưa xong)

Mã chính: `backend/app/fact_jsonl.py`, `backend/app/repositories.py`, `backend/app/text_processing.py`, `backend/app/timeline.py`, phần nhập dữ kiện trong `frontend/src/App.tsx`.

| Tầng | Ghi khi | Kiểm tra khi duyệt |
| --- | --- | --- |
| A · Canon | Văn bản xác lập danh tính, quy luật, địa điểm, điều khoản hoặc sự thật ổn định | Giữ lời khai và suy đoán đúng mức xác thực |
| B · Thay đổi | Có trước và sau về trạng thái, quyền lực, tri thức, quan hệ hoặc vật phẩm | Nêu cả hai vế. Bỏ thay đổi bị đảo ngược ngay trong cảnh |
| C · Câu hỏi mở | Văn bản đặt ra điều chưa được trả lời | Muốn vào sổ manh mối thì khai riêng `clue_content` dưới dạng câu hỏi |
| D · Dấu hiệu gieo | Chi tiết cụ thể, bất thường và có tín hiệu đáng theo dõi | Dùng trạng thái theo dõi khi căn cứ còn yếu; nối bằng ID thực khi có dấu hiệu mới |

- [x] **B1 · Xác định đường nhập chuẩn.** `POST /api/stories/{story_id}/facts/import-jsonl` (`dry_run=true` mặc định) và `scripts/validate_fact_jsonl.py`. (**Xong**)
- [x] **B2 · Kiểm định dạng và bằng chứng.** Đã sửa và gộp PR #166 (`#165`): hỗ trợ `paragraph_position` khi câu trích lặp, lỗi vị trí, cảnh báo trường lạ và preview không ghi DB. (**Xong**)
- [ ] **B3 · Kiểm luồng nhập và nhập lại.** (**Chưa xong**) Nhập file hợp lệ, mở hàng chờ và bấm câu gốc kiểm chương/đoạn; nhập lại kiểm trùng; sửa chương mẫu kiểm giữ đoạn/tái neo/cờ kiểm tra; rà riêng `replace_existing` trên dữ liệu mẫu.
- [ ] **B4 · Kiểm thực thể, địa điểm và cách trình bày.** (**Chưa xong**) Soi tên “Mai”, “Thanh” ở chương 1, tên ghép “Mai và Thanh”, nhân vật nhắc nhưng vắng mặt, cảnh thiếu địa điểm, và bốn cách hiển thị nguồn (người kể, lời nhân vật, hành động, suy luận).
- [x] **B5 · Kiểm hàng chờ sau thay đổi dữ liệu.** Hồi quy qua `test_pending_evidence_pruning.py` và `test_fact_pipeline_p0.py` đã đạt. (**Xong**)
- [ ] **B6 · Nghiệm thu toàn hạng mục B.** (**Chưa xong**) B3–B4 có kết quả, CI xanh và PR đã được Muse kiểm tra, gộp.

Công cụ kiểm tra JSONL trước khi nạp:

```bash
.venv/bin/python scripts/validate_fact_jsonl.py /duong/dan/mau.jsonl --paragraphs-json /duong/dan/doan-mau.json
```

## 4. Hạng mục C · #130 · Hồ sơ sống nhân vật và quan hệ (Chưa xong)

Mã chính: `backend/app/network.py`, `backend/app/living_profiles.py`, `backend/app/repositories.py`, `frontend/src/components/CharacterNetworkPanel.tsx`, `frontend/src/components/CharacterDashboardPanel.tsx`.

- [x] **C1 · Xác định phần có sẵn.** Có bộ tính mạng quan hệ, ghi đè vị trí/nhãn, snapshot theo chương, tóm tắt phiên bản và `identity_summary`. (**Xong**)
- [ ] **C2 · Kiểm sơ đồ ba tầng.** (**Chưa xong**) Kiểm cặp Mai–Thanh một cạnh ở tầng tổng quan, mốc đúng thứ tự và câu gốc khi mở chi tiết; nhân vật nền ẩn mặc định và bật được qua bộ lọc.
- [ ] **C3 · Kiểm hồ sơ theo chương và lời tóm tắt.** (**Chưa xong**) Mở Mai ở chương 1 rồi chương 2 đối chiếu Bến Gió/Kho Sậy, kiểm gộp câu lặp và bấm về nguồn; cảnh thiếu bằng chứng giữ nhãn “Chưa rõ ở đâu”.
- [ ] **C4 · Kiểm cập nhật và quyền sửa tay.** (**Chưa xong**) Sửa riêng chương 2 kiểm phạm vi cập nhật; sửa tay nhãn cạnh, vị trí nút và hồ sơ trước khi nạp tiếp chương để xác nhận không bị ghi đè khi đồng bộ/tải lại.
- [ ] **C5 · Nghiệm thu toàn hạng mục C.** (**Chưa xong**) C2–C4 có kết quả, CI xanh và PR đã được Muse kiểm tra, gộp.

## 5. Hạng mục D · #131 · Bí mật, ai biết gì và manh mối (Chưa xong)

Mã chính: `backend/app/repositories.py`, `backend/app/routes.py`, `backend/app/db.py`, màn hình **Manh mối & Dữ kiện** trong `frontend/src/App.tsx`.

| Giá trị lưu | Hiển thị | Điều kiện điền |
| --- | --- | --- |
| `known` | Biết | Có căn cứ nhân vật đã biết |
| `unknown` | Chưa biết | Truyện xác nhận nhân vật chưa biết |
| `suspected` | Nghi ngờ | Nhân vật nghi hoặc, chưa chốt |
| `false_belief` | Hiểu sai | Nhân vật tin một điều sai, có căn cứ đối chiếu |
| `unknown_unspecified` | Chưa xác định | Chưa có căn cứ về mức biết |

- [x] **D1 · Chốt hành vi theo mã hiện tại.** Theo #153, chỉ mục được đánh dấu manh mối rõ ràng mới treo; gợi ý trả chỉ thành đã trả khi tác giả xác nhận. (**Xong**)
- [ ] **D2 · Kiểm bí mật và mức biết.** (**Chưa xong**) Kiểm không trùng thẻ cùng ID/chủ đề, đủ 5 trạng thái biết kèm mốc/câu gốc và lời Linh ở chương 3 hiển thị đúng vai người nói.
- [ ] **D3 · Kiểm vòng đời và bộ đếm.** (**Chưa xong**) Kiểm chi tiết theo dõi, manh mối treo/quá hạn/tạm gác, gợi ý trả không bị kích hoạt nhầm ở chương 4 và xác nhận trả ở chương 5 khớp bộ đếm tổng quan.
- [ ] **D4 · Kiểm dữ liệu cũ và thao tác lặp.** (**Chưa xong**) Kiểm DB giả lập có mục trùng/cũ/thủ công sau cập nhật và nạp lặp.
- [ ] **D5 · Nghiệm thu toàn hạng mục D.** (**Chưa xong**) D2–D4 có kết quả, CI xanh và PR đã được Muse kiểm tra, gộp.

## 6. Hạng mục E · #132 · Hỏi đáp và báo cáo tuyến truyện (Chưa xong)

Mã chính: `backend/app/qa.py`, `backend/app/story_health.py`, `backend/app/routes.py`, phần hỏi đáp trong `frontend/src/App.tsx`.

- [x] **E1 · Xác định phần có sẵn.** Có truy vấn dữ kiện/FTS, truy vấn hồ sơ, danh sách nguồn, báo cáo tuyến/hồi/phe/địa điểm và cấu hình OmniRoute. (**Xong**)
- [ ] **E2 · Kiểm ba loại câu hỏi.** (**Chưa xong hoàn toàn**) API đã trả đúng 2 câu có căn cứ và `found=false` cho câu thiếu căn cứ; còn kiểm mở từng nguồn trên giao diện UI.
- [ ] **E3 · Kiểm báo cáo và nguồn liên quan.** (**Chưa xong**) Tạo tuyến/hồi/phe/địa điểm mẫu, đối chiếu thay đổi gần nhất, đầu mối đang treo và cách ly giữa truyện A/B.
- [ ] **E4 · Kiểm chế độ chạy cục bộ.** (**Chưa xong hoàn toàn**) Đường hỏi đáp API chạy cục bộ khi tắt OmniRoute; còn xác nhận trạng thái cấu hình và mở nguồn trên giao diện.
- [ ] **E5 · Nghiệm thu toàn hạng mục E.** (**Chưa xong**) E2–E4 có kết quả, CI xanh và PR đã được Muse kiểm tra, gộp.

## 7. Nghiệm thu liên luồng (Chưa xong)

Chạy nối tiếp theo thứ tự `B → C/D → E` trên trình duyệt bằng bộ dữ liệu mẫu:

- [ ] **N1 · Nhập, đọc, xem trước.** (**Chưa xong**) Nhập tập mẫu 100 chương (`test_import_chapters.py`) và 5 chương mẫu qua UI, kiểm thứ tự và mở đúng đoạn từ tìm kiếm.
- [ ] **N2 · Sơ đồ sạch.** (**Chưa xong**) Mai–Thanh có một cạnh tổng quan, mở được mốc và câu gốc; từ thường không làm tăng lượt nhắc hay sinh nút ghép.
- [ ] **N3 · Dòng thời gian rõ.** (**Chưa xong**) Nhân vật hiển thị đúng địa điểm theo chương; cảnh thiếu căn cứ giữ “Chưa rõ ở đâu”.
- [ ] **N4 · Bí mật và manh mối đúng.** (**Chưa xong**) Hiển thị đúng nhóm, chương gieo, câu gốc và mức biết theo mốc.
- [ ] **N5 · Câu hỏi trừu tượng có nguồn.** (**Chưa xong**) Mở được nguồn từng ý trên UI và báo thiếu dữ kiện khi không có căn cứ.
- [ ] **N6 · Giữ chỉnh tay và cách ly truyện.** (**Chưa xong**) Nạp thêm chương, sửa chương cũ và tải lại trang không mất chốt tay và không lẫn truyện A/B.
- [ ] **N7 · Kiểm phiên đăng nhập.** (**Chưa xong trên trình duyệt**) Khi bật xác thực, hết phiên/401 hiện màn hình đăng nhập; mất kết nối báo kho đang đóng.
- [ ] **N8 · Nghiệm thu cuối.** (**Chưa xong**) Muse/Waku đối chiếu tổng kết toàn bộ các mục đạt, CI xanh và gộp PR cuối.

## 8. Nhật ký tiến độ hiện tại

Lịch sử trung gian ngày 24/12/2026 đã hoàn tất (các lượt thử `/tmp` và chờ PR #164/#166) được dọn gọn. Khi hoàn tất một ô kiểm tra mới, thêm dòng theo đúng mẫu:

| Ngày | Người thực hiện | Mã mục | Kết quả | Bằng chứng | Bước tiếp theo |
| --- | --- | --- | --- | --- | --- |
| 25/12/2026 | — | A1–A5, B1, B2, B5, C1, D1, E1 | Đã gộp trên `main` (`26e04c9`) | PR #164 (#128) và PR #166 (#165) đã gộp | Tiếp tục từ `B3`, `B4`, `C2`–`C4`, `D2`–`D4`, `E2`–`E4` và kiểm UI `N1`–`N7` |

Mẫu bàn giao khi đổi phiên:

```text
Mốc commit / issue / PR:
Các ô vừa đánh dấu:
Lệnh và kết quả kiểm tra:
Ô đang vướng và cách tái hiện:
Ô tiếp theo có thể làm:
```
