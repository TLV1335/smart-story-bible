# Bàn giao kiểm tra và hoàn thiện Smart Story Bible

Mốc đối chiếu ngày **24/12/2026** trên `main` tại `4492819`. Phạm vi gồm luồng đưa chương vào kho, trích dữ kiện có bằng chứng, tạo hồ sơ sống, quản lý manh mối và hỏi đáp. Kế hoạch đối chiếu năm hạng mục #128–#132 với mã hiện tại và những thay đổi sau đó về phân tầng dữ kiện, hàng chờ, bảng nhân vật và đăng nhập.

## 1. Cách dùng tài liệu này

1. Đọc [AGENTS.md](../AGENTS.md), [SRS.md](../SRS.md) và issue được giao. Dùng mã hiện tại và tiêu chí issue để xác định những gì đã có. Khi đề xuất cũ, issue và SRS có điểm xung đột, ghi rõ điểm lệch để Muse/Waku chốt trước khi đổi hành vi.
2. Chọn một mục chưa đánh dấu trong phạm vi issue. Ghi người nhận và trạng thái vào bảng dưới, làm trên nhánh `issue-<số>-<tên-ngắn>`. Nếu phát hiện lỗi ngoài issue, ghi cách tái hiện để Muse mở hoặc gán issue riêng.
3. Chạy bài thử của mục đó trước khi sửa. Nếu tính năng đã đạt, ghi bằng chứng và đánh dấu mục kiểm tra. Nếu lỗi tái hiện được, thêm kiểm thử hồi quy theo workflow của repo, sửa tại lớp đang chịu trách nhiệm và chạy lại.
4. Đổi `- [ ]` thành `- [x]` ngay khi mục đó có bằng chứng đạt, rồi thêm một dòng vào nhật ký. Nếu lần chạy sau thất bại, mở lại ô và ghi tình trạng mới. Ô nghiệm thu của cả issue chỉ được đánh dấu sau khi CI xanh, Muse xác nhận hết lỗi chặn gộp và PR đã được gộp.
5. Bàn giao từng issue bằng một PR, kèm lệnh đã chạy, kết quả mong đợi/thực tế và ô đang vướng. Muse kiểm tra và gộp theo [AGENTS.md](../AGENTS.md). Sau ba vòng sửa chưa đạt, báo Waku quyết định.

| Hạng mục | Hiện trạng đọc từ mốc đối chiếu | Trạng thái bàn giao | Người nhận / issue xử lý hoặc PR |
| --- | --- | --- | --- |
| A · #128 · Đường truy cập của Muse | Quyền, nhật ký và ghi qua API đã kiểm; bản sửa đã gộp. Issue gốc #128 vẫn mở | Đang làm | PR #164 |
| B · #129 · Dữ kiện đầu vào | B2 và B5 đã kiểm; còn luồng nhập lại, thực thể và trình bày trên UI | Đang làm | PR #166, #169 |
| C · #130 · Hồ sơ sống | Có hồ sơ quan hệ ba tầng, snapshot, tóm tắt có phiên bản và bảng nhân vật; còn kiểm liên luồng | Đang làm | — |
| D · #131 · Tri thức và manh mối | Có năm mức biết, theo dõi chi tiết, gợi ý trả; đã sửa bảo toàn manh mối thủ công | Đang làm | PR #171 |
| E · #132 · Hỏi đáp và báo cáo | Đã sửa không dùng bằng chứng mất và tách ghi chú khỏi câu gốc; còn kiểm UI và báo cáo | Đang làm | PR #173, #175 |
| N · Nghiệm thu liên luồng | Cần chạy trên kho mẫu và lưu bằng chứng từng bài | Chưa làm | — |

Các số ở bảng là issue gốc để truy vết. Khi issue gốc đã đóng, Muse dùng issue mới cho lỗi hoặc phần việc còn thiếu và ghi số vào bảng. Trạng thái dùng chung là **Chưa làm → Đang làm → Chờ kiểm tra → Xong**. Các ô tra cứu mã ghi nhận hiện trạng. Chúng có thể được đánh dấu trước khi các ô chạy thử và nghiệm thu đạt.

## 2. Chuẩn bị kho kiểm thử

- [x] **K1 · Chốt mốc và tài liệu nguồn.** Đã đọc quy trình dự án và SRS, đối chiếu lịch sử #128–#132 với `4492819`. Đã chạy `python3 scripts/check_harness.py` thành công.
- [x] **K2 · Kiểm tra bản đóng gói.** Đã chạy `npm run build` thành công trên Node 22. Vite báo một gói JavaScript sau rút gọn lớn hơn 500 kB.
- [ ] **K3 · Chạy kho rỗng cục bộ.** Đặt đường dẫn SQLite riêng trong thư mục tạm trước khi bật backend. Dùng `127.0.0.1:8000` và giao diện Vite cục bộ. Kiểm tra tên truyện mẫu trước mỗi lần ghi.
- [x] **K4 · Nhập dữ liệu mẫu chuẩn.** Tạo hai truyện mẫu độc lập. Truyện A có năm chương bên dưới. Truyện B có tên Mai và một câu trùng với A để thử cách ly. Kiểm tra số chương, số thứ tự đoạn và vị trí câu thật sau khi tách.
- [x] **K5 · Chạy bộ kiểm thử phía máy chủ.** Lưu số test đạt/trượt và phiên bản Python vào nhật ký.

Lệnh đối chiếu từ thư mục gốc của repo. Dùng phiên bản Python 3.12 và Node 22 theo CI. Nếu môi trường thiếu phụ thuộc, xem [README.md](../README.md) và [.github/workflows/ci.yml](../.github/workflows/ci.yml).

```bash
python3 scripts/check_harness.py
(cd backend && ../.venv/bin/python -m pytest -q)
(cd frontend && npm run build)
```

Khi cần mở giao diện với DB dùng riêng cho buổi thử, dùng hai terminal. Lưu thư mục thử nếu cần bàn giao dữ liệu giả lập cho lần chạy sau.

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

Tạo file Markdown với tiêu đề dạng `# Chương 1: Bến Gió`. Mỗi đoạn cách nhau một dòng trống. Bảng sau mô tả các đoạn tối thiểu. Các dấu ngoặc kép ngoài câu trong bảng chỉ dùng để trình bày.

| Chương | Đoạn mẫu | Mục kiểm tra chính |
| --- | --- | --- |
| 1 | “Mai gặp Thanh tại Bến Gió. Mai giữ chiếc chìa khóa đồng.” Đoạn kế tiếp “Ngày mai, âm thanh của chuông sẽ vang xa.” | Xuất hiện thật, tên riêng và từ thường, địa điểm, trạng thái ban đầu |
| 2 | “Tại Kho Sậy, Mai giao chìa khóa đồng cho Thanh và ký thỏa thuận để Thanh quyết định giờ mở kho.” Đoạn kế tiếp “Mai nhìn dấu trăng khuyết trên cổ tay Thanh rồi im lặng.” | Bước ngoặt quan hệ, trước/sau của vật, dấu hiệu cần theo dõi |
| 3 | “Mai nghi cửa kho do Thanh khóa.” Đoạn kế tiếp “Linh nói mình đã khóa cửa, dù Mai biết Linh đang trực ở Bến Gió lúc đó.” Đoạn tiếp “Vì sao chiếc chìa khóa có khắc dấu trăng khuyết?” | Suy đoán, lời nhân vật, câu hỏi mở |
| 4 | “Mai nhận ra trên chìa khóa có ký hiệu cùng kiểu với dấu trăng khuyết trên cổ tay Thanh.” | Liên kết dấu hiệu, ứng viên hé lộ, chưa xác nhận đã trả |
| 5 | “Cuốn sổ ghi chìa khóa mang dấu trăng khuyết vì nó mở tủ của Hội Trăng Khuyết.” | Câu gốc trả lời manh mối, thao tác tác giả xác nhận |

Giữ ID truyện, ID chương và số đoạn của **dữ liệu giả lập** để các bài thử sau dùng chung. Khi cần đối chiếu kho thật, Waku/Muse chạy tại máy nhà theo quyền đã được cấp và chỉ ghi kết quả đạt/trượt vào tài liệu. Dữ liệu truyện thật, DB, bản sao lưu, token và nội dung nhật ký riêng nằm trên máy được phép.

## 3. Hạng mục A · #128 · Muse đọc và ghi đúng phạm vi

**Đầu vào** gồm truyện đã nhập và token riêng cho truyện được cấp. **Đầu ra** gồm chương/đoạn Muse được phép đọc, phản hồi ghi dữ kiện có kiểm chứng và nhật ký thao tác. Vị trí đọc mã là `backend/app/routes.py`, `backend/app/gateway_and_goals.py`, `backend/app/living_profiles.py` và `backend/tests/test_p2_b_gateway_and_goals.py`.

- [x] **A1 · Xác định các đường đang có.** Các đường dưới `/api/gateway/stories/{story_id}` có đọc chương, ghi dữ kiện/manh mối, ghi tóm tắt và snapshot. Các handler của dữ kiện và manh mối dùng quyền thao tác riêng.
- [x] **A2 · Xác nhận phạm vi token và nhật ký.** Dùng TestClient với hai truyện mẫu. Kiểm bảng quyền cho danh sách chương, chi tiết chương, dữ kiện, manh mối, tóm tắt và snapshot. Đối chiếu token đúng truyện, sai truyện, hết quyền sau thu hồi và quyền đọc/ghi riêng. Kết quả mong đợi là chỉ thao tác được cấp thành công, cả thành công lẫn từ chối có nhật ký phù hợp.
- [x] **A3 · Xử lý khoảng trống quyền ghi hồ sơ nếu A2 xác nhận.** Đối chiếu hai handler `gateway_post_versioned_summary_route` và `gateway_put_character_snapshot_route` với quy tắc của `verify_agent_access` và quyền `write_profiles` đang dùng trong mã/tests. Giữ quy tắc hiện có của verify_agent_access cho token cũ có allowed_ops rỗng. Token có danh sách thao tác cụ thể phải có write_profiles. Bổ sung kiểm thử quyền và nhật ký riêng cho hai thao tác.
- [x] **A4 · Kiểm chứng ghi và chạy lại.** Gửi một dữ kiện có câu gốc đúng và một dữ kiện có câu sai. Kiểm số dòng chấp nhận/từ chối và trạng thái DB. Gửi lại cùng dữ kiện, kiểm không tăng bản ghi trùng. Với hồ sơ có chốt tác giả, xác nhận ghi tự động giữ được chốt.
- [x] **A5 · Kiểm tra hạng mục A.** A2–A4 đã có bằng chứng; các lỗi #178, #180 và #181 được sửa theo từng PR và kiểm thử. Chủ dự án cho phép Codex tự kiểm và gộp; issue gốc #128 vẫn mở để đối chiếu phạm vi còn lại.

Phạm vi của A là cổng truy cập hiện có. Việc kết nối dịch vụ ngoài hoặc thay đổi mô hình cấp quyền vượt ngoài issue cần Waku duyệt.

## 4. Hạng mục B · #129 · Dữ kiện sạch từ khâu trích

**Đầu vào** là đoạn gốc và các mục đã ghi của đúng truyện. **Đầu ra** là dữ kiện có chương/đoạn/câu gốc, phân tầng đúng và thông báo lỗi theo dòng. Mã chính ở `backend/app/fact_jsonl.py`, `backend/app/repositories.py`, `backend/app/text_processing.py`, `backend/app/timeline.py` và phần nhập dữ kiện trong `frontend/src/App.tsx`.

| Tầng | Ghi khi | Kiểm tra khi duyệt |
| --- | --- | --- |
| A · Canon | Văn bản xác lập danh tính, quy luật, địa điểm, điều khoản hoặc sự thật ổn định | Giữ lời khai và suy đoán đúng mức xác thực |
| B · Thay đổi | Có trước và sau về trạng thái, quyền lực, tri thức, quan hệ hoặc vật phẩm | Nêu cả hai vế. Bỏ thay đổi bị đảo ngược ngay trong cảnh theo tiêu chí trích |
| C · Câu hỏi mở | Văn bản đặt ra điều chưa được trả lời | Muốn vào sổ manh mối thì khai riêng `clue_content` dưới dạng câu hỏi |
| D · Dấu hiệu gieo | Chi tiết cụ thể, bất thường và có tín hiệu đáng theo dõi | Dùng trạng thái theo dõi khi căn cứ còn yếu. Khi có dấu hiệu mới, liên kết bằng ID thực |

- [x] **B1 · Xác định đường nhập chuẩn.** `POST /api/stories/{story_id}/facts/import-jsonl` nhận `content` và mặc định `dry_run=true`. Công cụ `scripts/validate_fact_jsonl.py` dùng chung trình kiểm tra với backend.
- [x] **B2 · Kiểm định dạng và bằng chứng.** Chạy một file hợp lệ, một file có JSON lỗi, một mục có quote chỉ nằm ở chương khác và một quote lặp ở hai đoạn cùng chương. Dùng `paragraph_position` khi cần phân biệt. Kiểm lỗi vị trí, cảnh báo và `lost_fields`; kiểm số bản ghi trước/sau xem trước để xác nhận chưa ghi.
- [ ] **B3 · Kiểm luồng nhập và nhập lại.** Nhập file hợp lệ, mở hàng chờ và bấm câu gốc để kiểm chương/đoạn. Nhập lại cùng file và kiểm trùng. Thử sửa chương mẫu rồi nhập lại chương đó để kiểm đoạn giữ nguyên, tái neo và cờ cần kiểm tra nếu câu biến mất. Soát riêng `replace_existing` trên dữ liệu mẫu trước khi dùng với dữ liệu của tác giả.
- [ ] **B4 · Kiểm thực thể, địa điểm và cách trình bày.** Soi tên “Mai”, “Thanh” ở chương 1, tên ghép “Mai và Thanh”, một nhân vật được nhắc nhưng vắng mặt và một cảnh thiếu địa điểm. Kiểm khác biệt giữa sự kiện nhất thời và quan hệ bền vững. Dùng bốn cách hiển thị nguồn được thiết kế cho người kể, lời nhân vật, hành động và suy luận.
- [x] **B5 · Kiểm hàng chờ sau thay đổi dữ liệu.** Chuẩn bị dữ kiện chưa duyệt có quote đúng và quote thiếu trong chương, kèm một mục tác giả đã chốt. Kiểm hồi quy theo `test_pending_evidence_pruning.py` và `test_fact_pipeline_p0.py`. Ghi rõ kết quả của từng nhóm.
- [ ] **B6 · Nghiệm thu toàn hạng mục B.** B2–B5 có kết quả, CI xanh và PR đã được Muse kiểm tra, gộp.

Để kiểm file trước khi nạp, dùng `--known-id` cho ID cũ tham chiếu trong `lien_quan` và `--paragraphs-json` cho bản xuất đoạn của kho kiểm thử. Chạy từ gốc repo bằng `.venv/bin/python scripts/validate_fact_jsonl.py /đường/dẫn/mau.jsonl --paragraphs-json /đường/dẫn/doan-mau.json`. Bản xuất đoạn là danh sách các mục có `chapter_number`, `paragraph_position` và `content`. Giữ file log có trích đoạn ở máy cục bộ khi làm với kho thật.

Dòng sau dùng được để bắt đầu B2 với bộ mẫu ở mục 2. Đặt mỗi mục trên một dòng trong file UTF-8. Mục này lấy trạng thái trước từ chương 1 và quote của thay đổi từ chương 2. Khi nạp với đoạn mẫu khớp, kết quả mong đợi là `ok: true` và `fact_count: 1`. Để thử từ chối, tạo bản sao rồi thay quote bằng một câu không nằm trong chương 2.

```jsonl
{"chuong":2,"client_key":"mau-c2-giao-chia-khoa","tang":"B","thao_tac":"new","chu_the":["Mai","Thanh"],"su_kien":"Mai giao chìa khóa đồng cho Thanh","truoc":"Mai giữ chìa khóa đồng","sau":"Thanh giữ chìa khóa đồng","nguon":"nguoi_ke","xac_thuc":"confirmed","quote":"Mai giao chìa khóa đồng cho Thanh","ly_do":"Đổi người giữ vật phẩm","do_tin":"cao","lien_quan":[],"paragraph_position":1}
```

## 5. Hạng mục C · #130 · Hồ sơ sống nhân vật và quan hệ

**Đầu vào** là dữ kiện đã kiểm chứng theo nhân vật, cặp quan hệ và mốc chương. **Đầu ra** là nhãn ngắn trên sơ đồ, các mốc quan hệ và hồ sơ có thể xem ngược theo chương. Bắt đầu tại `backend/app/network.py`, `backend/app/living_profiles.py`, `backend/app/repositories.py`, `frontend/src/components/CharacterNetworkPanel.tsx` và `frontend/src/components/CharacterDashboardPanel.tsx`.

- [x] **C1 · Xác định phần có sẵn.** Có bộ tính mạng quan hệ, ghi đè vị trí/nhãn của tác giả, snapshot theo chương, tóm tắt phiên bản và `identity_summary` cho bảng nhân vật.
- [ ] **C2 · Kiểm sơ đồ ba tầng.** Nhập mốc gặp ở chương 1 và thỏa thuận ở chương 2. Kiểm cặp Mai–Thanh chỉ có một cạnh nhìn thấy, bấm cạnh thấy mốc đúng thứ tự, mở tầng chi tiết thấy câu gốc. Kiểm nhân vật nền ẩn mặc định và hiện được khi bật bộ lọc.
- [ ] **C3 · Kiểm hồ sơ theo chương và lời tóm tắt.** Mở Mai ở chương 1 rồi ở chương 2 để đối chiếu Bến Gió/Kho Sậy. Kiểm nội dung giới thiệu lấy dữ kiện có ý nghĩa, gộp câu lặp và bấm được về nguồn qua mục chi tiết. Cảnh thiếu bằng chứng vị trí giữ “Chưa rõ ở đâu”.
- [ ] **C4 · Kiểm cập nhật và quyền sửa tay.** Lưu tóm tắt các phạm vi mẫu rồi sửa riêng chương 2. Đối chiếu phạm vi được cập nhật với chương/hồi/truyện và lịch sử phiên bản. Sửa tay nhãn cạnh, vị trí nút và một hồ sơ trước khi nạp tiếp chương hoặc gửi lại từ Muse. Các chốt tác giả được giữ qua cả đồng bộ và tải lại. Nếu việc cập nhật tăng dần chưa có đường chạy chứng minh, ghi phần thiếu vào issue thay vì đánh dấu đạt.
- [ ] **C5 · Nghiệm thu toàn hạng mục C.** C2–C4 có kết quả, CI xanh và PR đã được Muse kiểm tra, gộp.

Các bài liên quan là `test_living_profiles.py`, `test_network.py`, `test_characters.py` và `test_timeline_manual_edit.py`. Với dữ liệu có hồi tưởng, kiểm riêng mốc truyện đang xem và chương đính bằng chứng.

## 6. Hạng mục D · #131 · Bí mật, ai biết gì và manh mối

Đọc phần tri thức/manh mối trong `backend/app/repositories.py`, `backend/app/routes.py`, `backend/app/db.py` và màn hình **Manh mối & Dữ kiện** trong `frontend/src/App.tsx`.

| Giá trị lưu | Hiển thị | Điều kiện điền |
| --- | --- | --- |
| `known` | Biết | Có căn cứ nhân vật đã biết |
| `unknown` | Chưa biết | Truyện xác nhận nhân vật chưa biết |
| `suspected` | Nghi ngờ | Nhân vật nghi hoặc, chưa chốt |
| `false_belief` | Hiểu sai | Nhân vật tin một điều sai, có căn cứ đối chiếu |
| `unknown_unspecified` | Chưa xác định | Chưa có căn cứ về mức biết |

- [x] **D1 · Chốt hành vi đối chiếu từ mã đã pull.** #153 và các bản sửa sau đó yêu cầu có đánh dấu manh mối rõ ràng. Bí mật, lời hứa và món nợ thông thường vẫn là dữ kiện. Gợi ý trả chỉ đổi thành đã trả khi tác giả xác nhận.
- [ ] **D2 · Kiểm bí mật và mức biết.** Dùng cùng một bí mật ở nhiều chương, xác nhận bảng không trùng thẻ khi cùng ID/chủ đề đã được xác định. Tạo một trường hợp cho mỗi giá trị trạng thái. Kiểm mốc và câu gốc chứng minh. Kiểm lời Linh ở chương 3 xuất hiện như lời nhân vật; ghi nhận mức biết của Mai tại từng mốc mà dữ liệu hỗ trợ.
- [ ] **D3 · Kiểm vòng đời và bộ đếm.** Tạo một chi tiết theo dõi và một manh mối rõ. Nạp chương 4 để thấy bằng chứng liên quan/ứng viên hé lộ. Kiểm một câu chỉ lặp lại vật phẩm không tạo gợi ý trả sai. Nạp chương 5 rồi xác nhận trả trên UI. Kiểm số tổng quan bằng tổng treo + quá hạn + tạm gác, mục đã trả nằm ở nhóm riêng. Kiểm thêm mốc dự kiến trả cho trường hợp quá hạn.
- [ ] **D4 · Kiểm dữ liệu cũ và thao tác lặp.** Dùng DB giả lập có mục trùng, mục tự sinh cũ và mục thủ công. Đối chiếu bản được giữ sau cập nhật. Thử lặp lại thao tác nhập để xác nhận bộ đếm ổn định và quyết định tác giả vẫn có hiệu lực.
- [ ] **D5 · Nghiệm thu toàn hạng mục D.** D2–D4 có kết quả, CI xanh và PR đã được Muse kiểm tra, gộp.

Các bài liên quan là `test_knowledge.py`, `test_clues.py`, `test_duplicate_clues.py`, `test_forgotten_clues.py` và `test_issue_153_clue_tier_fixes.py`. Đề xuất cũ từng yêu cầu tự đưa bí mật/lời hứa/món nợ vào sổ. Dùng hành vi D1 làm mốc kiểm thử cho đợt bàn giao này. Nếu Waku muốn thay chính sách đó, ghi thành thay đổi riêng.

## 7. Hạng mục E · #132 · Hỏi đáp và báo cáo tuyến truyện

**Đầu vào** là câu hỏi trong một truyện được chọn và các dữ kiện, đoạn gốc, hồ sơ đã lưu. **Đầu ra** là câu trả lời tiếng Việt có nguồn và báo cáo về diễn biến gần nhất, các đầu mối còn treo. Mã chính ở `backend/app/qa.py`, `backend/app/story_health.py`, `backend/app/routes.py` và phần hỏi đáp trong `frontend/src/App.tsx`.

- [x] **E1 · Xác định phần có sẵn.** Có truy vấn dữ kiện/FTS, truy vấn hồ sơ cho câu hỏi trừu tượng, danh sách nguồn và báo cáo theo tuyến/hồi/phe/địa điểm. Cấu hình OmniRoute nằm ở mô-đun cài đặt.
- [ ] **E2 · Kiểm ba loại câu hỏi.** Hỏi “Ai giữ chìa khóa ở chương 1?”, “Ai quyết định giờ mở kho sau thỏa thuận?” và một câu không có căn cứ trong truyện A. Đối chiếu kết luận, căn cứ, suy luận và dữ kiện còn thiếu. Ở trường hợp thiếu căn cứ, kiểm thông báo thiếu dữ kiện. Mở từng nguồn để kiểm đúng truyện, chương, đoạn và câu.
- [ ] **E3 · Kiểm báo cáo và nguồn liên quan.** Tạo tuyến, hồi, phe, địa điểm trong truyện mẫu. Sau khi nạp chương mới, đối chiếu mục thay đổi gần nhất và đầu mối đang treo với nguồn. Dùng truyện B có từ khóa giống để kiểm cách ly. Nếu câu hỏi lịch sử chưa được truy hồi theo đúng chương, ghi bài tái hiện và điểm thiếu vào issue.
- [ ] **E4 · Kiểm chế độ chạy cục bộ.** Chạy hỏi đáp mặc định với OmniRoute tắt và không đặt khóa API, kiểm nguồn vẫn mở được. Phần thử này xác nhận luồng cục bộ. Việc bật nhà cung cấp ngoài hoặc truyền dữ liệu truyện cần Waku duyệt.
- [ ] **E5 · Nghiệm thu toàn hạng mục E.** E2–E4 có kết quả, CI xanh và PR đã được Muse kiểm tra, gộp.

Các bài liên quan là `test_qa.py`, `test_p1_a_health_and_plot.py` và `test_system_settings.py`. Khi câu trả lời mở rộng từ nhiều dữ kiện, đối chiếu từng ý với danh sách nguồn, kể cả khi câu kết luận có vẻ đúng.

## 8. Nghiệm thu liên luồng

Chạy theo thứ tự K → B → C/D → E. Kiểm quyền của A trước khi dùng cổng Muse. Nếu bước trước lỗi, ghi bước sau là **Vướng** trong nhật ký cho đến khi có lại đầu vào hợp lệ. Giữ ô nghiệm thu tổng chưa đánh dấu trong lúc còn kết quả chưa xác minh.

- [ ] **N1 · Nhập, đọc, xem trước.** Nhập tập truyện mẫu 100 chương hoặc chạy lại bài tương đương trong `test_import_chapters.py`. Nhập năm chương trong mục 2 qua UI, xác nhận thứ tự và mở đúng đoạn từ kết quả tìm kiếm.
- [ ] **N2 · Sơ đồ sạch.** Qua B4 và C2. Mai–Thanh có một cạnh, xem được mốc và câu gốc. Từ thường không làm tăng lượt nhắc và không sinh nút nhân vật ghép.
- [ ] **N3 · Dòng thời gian rõ.** Qua C3. Nhân vật có mặt đúng địa điểm của chương đang xem. Cảnh thiếu căn cứ có nhãn “Chưa rõ ở đâu”.
- [ ] **N4 · Bí mật và manh mối đúng.** Qua D2–D4. Manh mối được đánh dấu xuất hiện đúng nhóm, có chương gieo, câu gốc và mức biết của nhân vật khi có căn cứ.
- [ ] **N5 · Câu hỏi trừu tượng có nguồn.** Qua E2–E4. Người thử mở được nguồn của từng ý và kiểm được trường hợp thiếu căn cứ.
- [ ] **N6 · Giữ chỉnh tay và cách ly truyện.** Qua A2–A4 và C4. Thử nạp thêm chương, sửa chương cũ và tải lại giao diện. Đối chiếu các chốt của tác giả và truyện đang chọn.
- [ ] **N7 · Kiểm phiên đăng nhập.** Trong môi trường mẫu đã bật xác thực, thử phiên hết hạn hoặc đăng xuất. Giao diện phải hiện đăng nhập khi API trả 401. Tình huống API không kết nối được hiển thị thông báo kho không mở hoặc mất kết nối theo luồng hiện tại. Xem `test_auth.py` và `test_frontend_login_closed_banner.py`.
- [ ] **N8 · Nghiệm thu cuối.** Muse đối chiếu các mục đã đạt với issue, xác nhận CI xanh và gộp PR. Nếu chạy trên kho thật là tiêu chí của đợt, Muse/Waku ghi kết quả tại máy nhà trước khi đóng mục này.

## 9. Nhật ký tiến độ và điểm tiếp tục

Cập nhật một dòng cho mỗi nhóm ô vừa làm. Điền **mã ô**, **ngày**, **người làm**, **kết quả**, **bằng chứng** và **bước tiếp theo**. Bằng chứng có thể là số issue/PR, commit, tên bài kiểm thử hoặc mô tả thao tác và kết quả bằng dữ liệu mẫu.

| Ngày | Người thực hiện | Mã mục | Kết quả | Bằng chứng | Bước tiếp theo |
| --- | --- | --- | --- | --- | --- |
| 24/12/2026 | Codex | K1, K2, A1, B1, C1, D1, E1 | Đã đối chiếu mốc, mã nguồn, harness và build | `4492819`, `check_harness.py` exit 0, `npm run build` exit 0, các file nêu trong từng hạng mục | Chạy K3–K5 và nhận mục theo issue được giao |
| 24/12/2026 | Codex | K5, B2 | Đạt một phần | Hai bài kiểm định dạng đầu tiên xanh. CLI nhận một mục mẫu hợp lệ và từ chối bản quote sai. Lần chạy pytest cục bộ hết thời gian tại `test_adapter_dry_run_and_import_layers` khi TestClient đang khởi tạo dữ liệu mẫu | Chạy lại K5 trong môi trường CI hoặc môi trường cục bộ sạch. Hoàn tất các trường hợp còn lại của B2 qua API/UI |
| 24/12/2026 | Codex | A3, một phần A2/A4 | 14 ca kiểm tra handler đạt | test_gateway_profile_permissions.py kiểm quyền hẹp, token cũ, token bị thu hồi, khác truyện, chỉ đọc, nhật ký, bằng chứng sai và giữ chốt tác giả. Harness xanh. Nhánh issue-128-profile-gateway-permissions trong bản làm việc riêng | Chạy bộ test đầy đủ và API/UI, rồi nộp PR cho Muse. GitHub chưa kết nối được; .git của workspace gốc chỉ đọc |
| 24/12/2026 | Codex | K5, một phần A2/A4 | 135 đạt, 1 bỏ qua; chưa nghiệm thu A2/A4 | Python 3.12.3; bản sao mốc `4492819` trong `/tmp/ssb-issue128-verify` áp dụng phần backend của patch `docs/issue-128-profile-gateway-permissions.patch`; `(cd backend && ../.venv/bin/python -m pytest -q)` chạy ngoài sandbox, 135 passed, 1 skipped; 14 ca quyền hồ sơ đạt riêng; `python3 scripts/check_harness.py` đạt | Hoàn tất bảng quyền và kiểm thử API/UI A2–A4. GitHub qua ứng dụng đọc được issue #128 đang mở; CLI bị chặn mạng. Bản sao `/tmp` là tạm, patch vẫn là nguồn bàn giao; chưa có PR mới |
| 24/12/2026 | Codex | K4, A4; một phần K3/A2 | Đạt K4 và A4; K3/A2 chưa đủ | Kho giả lập `/tmp/ssb-issue128-sample/bible.sqlite3`: A `truyen-mau-a-kiem-thu` 5 chương, B `truyen-mau-b-kiem-thu` 1 chương; số đoạn A theo chương 2/2/3/1/1, nội dung và vị trí khớp; đoạn đầu có 2 câu. API ghi nhận 1 đúng/1 sai, nhập lại bỏ qua 1 và DB giữ 1 dữ kiện; 14 ca quyền/chốt hồ sơ và 3 ca gateway qua HTTP đạt (`17 passed`). K3: backend và Vite trả 200 trên cổng riêng, kho rỗng trả danh sách rỗng, CORS đúng; cổng 8000 đã được sử dụng | Kiểm K3 trên trình duyệt (môi trường hiện không có browser host); hoàn tất ma trận A2, UI, CI và PR. Log dữ liệu mẫu/ID tại `/tmp/ssb-issue128-sample-result.json`, script tại `/tmp/ssb-issue128-verify/sample_check.py`; `/tmp` có thể bị xóa |
| 24/12/2026 | Codex | A2 | Ma trận API và nhật ký đạt | `test_gateway_access_matrix.py`: 36 ca trên 6 đường và 6 trường hợp quyền, có token cũ, sai truyện, bị thu hồi, thiếu quyền đọc/ghi hoặc thao tác; đối chiếu mã HTTP và nhật ký, 36 passed | Kiểm CI và chuyển Muse duyệt PR; K3 còn kiểm trực quan trên trình duyệt |
| 24/12/2026 | Codex | K5, A2–A4 | Bộ test trên nhánh PR đạt | Python 3.12.3, `cd backend && ../.venv/bin/python -m pytest -q`: 171 passed, 1 skipped (mô hình nhúng cục bộ chưa tải) | Chờ CI và Muse kiểm tra; không đánh dấu A5 trước khi gộp |

| 25/12/2026 | Codex | A2–A4, A5 | PR #164 đã gộp; phát hiện thêm issue #178 về nguồn dữ kiện của tóm tắt, #128 còn mở | CI và kiểm thử ma trận 36 ca quyền; 171 passed, 1 skipped trên nhánh PR. Chủ dự án sau đó cho phép Codex tự kiểm và gộp | Đối chiếu toàn bộ issue #128; kiểm UI khi có trình duyệt |
| 25/12/2026 | Codex | B2, B5 | Đã kiểm các ca JSONL và hồi quy hàng chờ | PR #166 xử lý câu trích trùng đoạn; PR #169 giữ dữ kiện pending khi câu gốc mất sau nhập lại và ngăn duyệt bằng chứng chưa hợp lệ | B3–B4 vẫn còn kiểm UI và các tình huống cụ thể |
| 25/12/2026 | Codex | D3–D4, N6 một phần | Đã sửa bảo toàn manh mối thủ công | PR #171; tái neo, câu mất/khôi phục, trùng câu, cách ly truyện, đã trả và nâng cấp kho cũ; 179 passed, 1 skipped | Kiểm đủ vòng đời, bộ đếm và UI; chưa đánh dấu D3/D4 |
| 25/12/2026 | Codex | E2–E4 một phần | Đã sửa nguồn hỏi đáp và phân biệt ghi chú với câu gốc | PR #173 lọc bằng chứng mất; PR #175 không kết luận chắc chắn từ ghi chú không có câu gốc; 184 passed, 1 skipped; CI/Sonar xanh | Kiểm mở nguồn, báo cáo, UI và luồng cục bộ không khóa; chưa đánh dấu E2–E4 |
| 25/12/2026 | Codex | A5, C4 | Mở lại A5 do lỗi mới cần sửa | Issue #178: API tóm tắt Muse nhận `source_fact_ids` của dữ kiện `needs_review`; tái hiện HTTP 200 trên kho giả lập | Sửa và kiểm thử issue #178 trước khi nghiệm thu A5 |
| 25/12/2026 | Codex | A5, C4 một phần | PR #179 sửa kiểm chứng nguồn tóm tắt của issue #178 | Kiểm nguồn đúng, chưa duyệt, sai truyện, nguồn lẫn sai, câu mất/khôi phục, trạng thái sai và nhật ký từ chối; 185 passed, 1 skipped trên nhánh PR | Kiểm CI và trạng thái gộp PR #179; C4 còn kiểm cập nhật tăng dần và giao diện |
| 25/12/2026 | Codex | A5, C4 một phần | PR #179 đã gộp; phát hiện tiếp lỗi snapshot #180 và #181 | Snapshot sai câu gốc từng trả 400 nhưng thiếu nhật ký; snapshot có nội dung và câu gốc rỗng từng được lưu. Kiểm trên kho giả lập | Hoàn tất #180/#181, CI và kiểm quyền trước khi nghiệm thu A5 |
| 25/12/2026 | Codex | A5, C4 một phần | Đã sửa snapshot Muse thiếu bằng chứng theo issue #181 | Snapshot cần nội dung và câu gốc đúng chương; kiểm thiếu nội dung/câu gốc, khác chương/truyện, chuẩn hóa dấu câu, nhật ký từ chối và chốt tác giả; 193 passed, 1 skipped trên nhánh issue | Kiểm CI và gộp PR #181; C4 còn kiểm cập nhật tăng dần và giao diện |
| 25/12/2026 | Codex | K3, N1–N8 | Chưa nghiệm thu liên luồng | Browser host không khả dụng trong phiên; backend và frontend build/API có kiểm, không thay thế được chạy giao diện. Một bài kiểm thử mô hình nhúng bỏ qua vì môi trường chưa tải mô hình | Chạy bằng trình duyệt và dữ liệu giả lập; nếu nghiệm thu kho thật được yêu cầu, thực hiện tại máy nhà theo quyền đã cấp |

Khi đổi phiên hoặc bàn giao người khác, điền dòng mới nhất theo mẫu dưới. Dùng đúng mã ô để người sau có thể đi thẳng đến bước cần làm.

```text
Mốc commit / issue / PR:
Các ô vừa đánh dấu:
Lệnh và kết quả kiểm tra:
Ô đang vướng và cách tái hiện:
Ô tiếp theo có thể làm:
```
