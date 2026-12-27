---
name: extract-chapter-facts
description: Lọc và trích xuất dữ kiện nguyên tử từ các chương truyện ra định dạng JSONL bốn tầng A/B/C/D chuẩn cho Smart Story Bible, kèm kiểm chứng trích dẫn nguyên văn và chấm điểm ràng buộc tương lai. Kích hoạt khi người dùng yêu cầu rút dữ kiện chương truyện, lọc dữ kiện vào sổ truyện, trích xuất canon/biến động/câu hỏi mở/hạt giống, hoặc gõ /extract-chapter-facts.
---

# Extract Chapter Facts (/extract-chapter-facts)

Trích xuất dữ kiện cốt lõi từ từng chương truyện theo nguyên tắc: **sổ truyện không ghi mọi thứ đã xảy ra — chỉ ghi những điều đã cam kết với độc giả và có thể ràng buộc chương sau**, ưu tiên **dữ kiện thay đổi theo chương** hơn hồ sơ tĩnh, và luôn bám **bằng chứng nguyên văn**.

Chi tiết bảng tiêu chí 10 góc phân tích (Tầng 1/2/3, danh sách loại bỏ, bảng chấm điểm 4 trục) nằm ở [references/scoring-and-tiers.md](references/scoring-and-tiers.md).

## Workflow

### Step 1: Đọc chương & nạp bối cảnh sổ hiện có
1. Đọc nguyên văn chương cần rút (tuyệt đối không sửa văn bản gốc của tác giả).
2. Nếu đã có danh sách `client_key` / manh mối / nhân vật đang tồn tại trong sổ truyện, đọc trước để:
   - Không tạo bản ghi trùng ngữ nghĩa (cùng sự thật đã có thì bỏ qua hoặc dùng `thao_tac: "confirm"` / `"extend"` trỏ vào `lien_quan`).
   - Giữ nhất quán tên nhân vật chính (`chu_the`) thay vì sinh nhầm biệt danh/đại từ.

### Step 2: Lọc qua 3 cổng bắt buộc & bài test 3 câu hỏi
Mỗi ứng viên dữ kiện phải vượt qua **cả 3 cổng cứng** trước khi chấm điểm:
1. **Bằng chứng nguyên văn (`quote`)**: chép chính xác nguyên văn 1–2 câu từ chương, chứng minh đúng mệnh đề (không tự chế, không tóm lược làm lệch nghĩa).
2. **Chủ thể xác định (`chu_the`)**: tên riêng rõ ràng (không dùng đại từ mơ hồ như "hắn", "cô ấy", không gộp cụm nhiều người vào một tên).
3. **Nguyên tử**: mỗi dòng JSONL chỉ chứa **đúng 1 mệnh đề** rõ ràng.

Sau đó áp dụng **bài test 3 câu hỏi** + **chấm 4 trục (mỗi trục 0–2, tổng 0–8)** (xem [references/scoring-and-tiers.md](references/scoring-and-tiers.md)):
- *Nếu chương sau viết ngược lại điều này, độc giả có khựng lại không?*
- *Nó có làm thay đổi điều nhân vật biết / làm được / muốn không?*
- *Tác giả có mở sổ tra nó khi đang viết cảnh không?*
- **Ngưỡng quyết định**: Tổng **≥ 5** → vào sổ chính (`A`/`B`/`C`); **3–4** → cân nhắc tầng theo dõi (`D`); **≤ 2** → **bỏ thẳng**.

### Step 3: Phân tầng A / B / C / D
- **`A` (Canon / Dữ kiện nền)**: Luật thế giới (giới hạn, cái giá, ngoại lệ), danh tính & cách gọi tên, cặp **xưng hô tiếng Việt** theo quan hệ, động cơ thể hiện qua hành vi, ngoại hình/kỹ năng/thoại mẫu đã lên trang, mốc timeline cố định, địa điểm/phe phái/kinh tế đã công bố.
- **`B` (Delta / Biến động trạng thái — ƯU TIÊN CAO NHẤT)**: Mọi thay đổi **trước → sau** kèm chương: **ai biết gì / tin sai điều gì / độc giả biết tới đâu**, sống/chết/thương tích, vị trí hiện tại, vật phẩm chuyển tay, quan hệ/quyền lực/xưng hô đổi chiều, tiền/nợ/cấp bậc, cam kết mới phát sinh. **Bắt buộc** có `sau` khác rỗng và khác `truoc`.
- **`C` (Open Question / Câu hỏi mở & Lời hứa)**: Hố đã đào, câu hỏi gieo cho độc giả, lời thề, hạn chót, mối đe dọa chưa thực hiện, bí mật đang treo. **Bắt buộc** có `clue_content` là một câu hỏi tiếng Việt rõ ràng (kết thúc bằng `?`).
- **`D` (Seed / Hạt giống theo dõi có hạn)**: Chi tiết bất thường đơn lẻ **chỉ được chọn khi có ≥ 2 dấu hiệu mạnh** (bất thường + nhân vật phản ứng; lặp lại chưa giải thích; nhấn mạnh cuối chương; gợi câu hỏi "vì sao?" gắn bí mật). **Tối đa 5 mục `D` mỗi chương**; đặt `do_tin: "thap"` nếu chỉ theo dõi (`watching`), `"cao"` + `clue_content` dạng câu hỏi nếu đủ lực thành manh mối.

**Bỏ thẳng (không xuất dòng JSONL)**: sinh hoạt lặp lại không đổi trạng thái, tả cảnh dùng một lần, tính từ tính cách không kèm hành vi, backstory chưa lên trang, kế hoạch chưa viết, suy luận tự nối nhân quả của AI.

### Step 4: Xuất JSONL đúng chuẩn Smart Story Bible
Mỗi dòng là **1 JSON object hợp lệ** (UTF-8, không bọc markdown fence khi lưu file `.jsonl`) gồm đầy đủ 12 trường bắt buộc theo `backend/app/fact_jsonl.py`:

| Trường | Kiểu / Giá trị hợp lệ | Quy tắc cứng |
| --- | --- | --- |
| `chuong` | `int` (≥ 1) | Số chương nguồn |
| `client_key` | `str` (kebab-case, duy nhất) | VD: `c1-lan-giu-chia-khoa` |
| `tang` | `"A" \| "B" \| "C" \| "D"` | Đúng 4 tầng |
| `thao_tac` | `"new" \| "extend" \| "confirm" \| "contradict" \| "resolve" \| "invalidate"` | `extend`/`contradict`/`resolve`/`invalidate` **bắt buộc** có `lien_quan` |
| `chu_the` | `list[str]` (≥ 1 phần tử) | Tên thực thể chính, không rỗng |
| `su_kien` | `str` | 1 mệnh đề nguyên tử, rõ ràng, khách quan |
| `truoc` | `str \| null` | **Chỉ khác `null` ở tầng `B`** (trạng thái cũ nếu có) |
| `sau` | `str \| null` | **Bắt buộc khác rỗng ở tầng `B`**; các tầng khác **phải là `null`** |
| `nguon` | `"nguoi_ke" \| "nhan_vat_noi" \| "nhan_vat_nghi" \| "tai_lieu"` | Phân biệt rõ người kể vs lời/suy nghĩ nhân vật |
| `nguoi_cung_cap` | `str \| null` | Ghi rõ tên nhân vật khi `nguon` là `nhan_vat_noi`/`nhan_vat_nghi` |
| `xac_thuc` | `"confirmed" \| "claimed" \| "suspected" \| "disputed" \| "unknown"` | Lời nhân vật nói chưa kiểm chứng dùng `claimed` |
| `quote` | `str` | Trích dẫn **nguyên văn** từ chương, không trùng lặp nguyên xi trong cùng file |
| `ly_do` | `str` | Giải thích ngắn vì sao ràng buộc chương sau |
| `do_tin` | `"cao" \| "thap"` | Mức độ tin cậy |
| `lien_quan` | `list[str]` | Danh sách `client_key` tồn tại trong file hoặc trong sổ (không tự trỏ chính mình) |
| `clue_content` | `str` *(chỉ dùng cho C/D)* | **Cấm ở A/B**. Ở C/D phải là **câu hỏi tiếng Việt** kết thúc bằng `?` |

### Step 5: Tự kiểm bằng validator trước khi bàn giao
Chạy validator chính thức của dự án trên file `.jsonl` vừa xuất (đảm bảo `0` lỗi `error`, kiểm tra mọi `warning`):

```bash
PYTHONPATH=backend .venv/bin/python -c "
from pathlib import Path
from app.fact_jsonl import parse_and_validate_jsonl
res = parse_and_validate_jsonl(Path('<duong-dan-file.jsonl>').read_text(encoding='utf-8'))
print('ok:', res.ok, 'items:', len(res.items), 'errors:', len(res.errors), 'warnings:', len(res.warnings))
for issue in res.issues:
    print(f'L{issue.line} [{issue.severity}] {issue.field}: {issue.message}')
"
```

Nếu có lỗi (`error`), sửa sạch trước khi trả kết quả hoặc nạp vào ứng dụng.

## Examples

```json
{"chuong": 1, "client_key": "c1-xung-ho-lan-minh", "tang": "A", "thao_tac": "new", "chu_the": ["Lan", "Minh"], "su_kien": "Lan gọi Minh là 'anh' và xưng 'em', giữ khoảng cách lịch sự.", "truoc": null, "sau": null, "nguon": "nhan_vat_noi", "nguoi_cung_cap": "Lan", "xac_thuc": "confirmed", "quote": "“Anh Minh cứ để tôi tự lo, em không dám phiền.”", "ly_do": "Cặp xưng hô cốt lõi định hình mốc quan hệ ban đầu.", "do_tin": "cao", "lien_quan": []}
{"chuong": 2, "client_key": "c2-minh-biet-chia-khoa", "tang": "B", "thao_tac": "new", "chu_the": ["Minh", "Lan"], "su_kien": "Minh phát hiện Lan đang giữ chiếc chìa khóa đồng khắc dấu trăng khuyết.", "truoc": "Minh chưa biết ai giữ chiếc chìa khóa đồng.", "sau": "Minh biết Lan giữ chiếc chìa khóa đồng khắc dấu trăng khuyết; Lan chưa biết Minh đã thấy.", "nguon": "nguoi_ke", "nguoi_cung_cap": null, "xac_thuc": "confirmed", "quote": "Minh thoáng thấy chiếc chìa khóa đồng khắc dấu trăng khuyết trượt ra khỏi túi áo Lan.", "ly_do": "Thay đổi tri thức nhân vật (ai biết gì) — ràng buộc trực tiếp hành vi chương sau.", "do_tin": "cao", "lien_quan": []}
{"chuong": 2, "client_key": "c2-cau-hoi-dau-trang-khuyet", "tang": "C", "thao_tac": "new", "chu_the": ["Chìa khóa đồng"], "su_kien": "Dấu trăng khuyết trên chiếc chìa khóa đồng chưa rõ thuộc về gia tộc hay tổ chức nào.", "truoc": null, "sau": null, "nguon": "nguoi_ke", "nguoi_cung_cap": null, "xac_thuc": "unknown", "quote": "Trên thân khóa có khắc một dấu trăng khuyết mờ mà chưa ai giải thích nổi.", "ly_do": "Câu hỏi mở gieo trực tiếp cho độc giả cần được trả lời về sau.", "do_tin": "cao", "lien_quan": ["c2-minh-biet-chia-khoa"], "clue_content": "Dấu trăng khuyết trên chiếc chìa khóa đồng thuộc về ai và mở được thứ gì?"}
{"chuong": 2, "client_key": "c2-seed-vet-seo-co-tay", "tang": "D", "thao_tac": "new", "chu_the": ["Minh"], "su_kien": "Minh vội kéo tay áo che vết sẹo hình lưỡi liềm khi nghe nhắc tới bến tàu cũ.", "truoc": null, "sau": null, "nguon": "nguoi_ke", "nguoi_cung_cap": null, "xac_thuc": "confirmed", "quote": "Nghe đến hai chữ bến tàu cũ, Minh khựng lại rồi kéo vội ống tay áo che vết sẹo mảnh ở cổ tay trái.", "ly_do": "Đạt 2 dấu hiệu mạnh: chi tiết bất thường + phản ứng né tránh rõ rệt của nhân vật.", "do_tin": "thap", "lien_quan": [], "clue_content": "Vết sẹo ở cổ tay trái của Minh có liên quan gì tới bến tàu cũ?"}
```

## Hard Rules

- **Không tự bịa hoặc tự suy luận nhân quả** ngoài văn bản chương. Không biến lời nhân vật nói thành `confirmed` nếu chưa có bằng chứng kiểm chứng.
- **Không tự sửa văn bản truyện** của tác giả; mọi `quote` phải khớp nguyên văn.
- **Không đưa dữ liệu truyện thật lên git** — file `.jsonl` rút ra từ truyện thật chỉ lưu trong vùng riêng tư (`private-data/` hoặc thư mục ngoài kho mã).
- **Không vượt quá 5 mục tầng `D` mỗi chương**; không đặt `truoc`/`sau` ở tầng `A`/`C`/`D`; không đặt `clue_content` ở tầng `A`/`B`.
- **Luôn ưu tiên biến động (`B`) và ai biết gì** hơn mô tả tĩnh. Nếu một chi tiết có thể tra lại bằng tìm kiếm toàn văn nhanh hơn tra sổ, **đừng ghi**.
