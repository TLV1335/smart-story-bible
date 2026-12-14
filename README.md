# Smart Story Bible

Sổ truyện thông minh cho tiểu thuyết dài kỳ tiếng Việt: nhập truyện đã viết,
tách chương, rút dữ kiện kèm bằng chứng, theo dõi nhân vật, tri thức của
nhân vật và manh mối chưa được trả.

## Đọc trước khi làm

1. `SRS.md` — ý tưởng, kiến trúc và yêu cầu dự án.
2. `AGENTS.md` — luật quản lý việc, kiểm tra và tiết kiệm token.
3. `ISSUES.md` — danh sách thẻ việc theo giai đoạn.
4. `KICKOFF.md` — lệnh giao việc đầu tiên cho agent viết code.

## Chạy trên máy (Giai đoạn 1)

1. **Máy chủ backend (FastAPI + SQLite):**

   ```bash
   cd backend && ../.venv/bin/uvicorn app.main:app --reload --port 8000
   ```

2. **Giao diện web (React + Vite):**

   ```bash
   cd frontend && npm install && npm run dev
   ```

Mở `http://localhost:5173` trên trình duyệt. Khi kho đang trống, bấm **"Nạp 2 truyện mẫu để xem thử"** để kiểm tra chuyển đổi truyện trên bộ chọn đầu trang.

## Kiểm tra harness và tiếp tục PR

- Quy trình thiết lập và chấm điểm harness: [setup.md](setup.md).
- Lệnh kiểm tra chung trên máy (tài liệu, luật, kỹ năng, `.gitignore`, mẫu PR):

  ```bash
  python3 scripts/check_harness.py
  ```

- Mẫu bàn giao PR: [.github/pull_request_template.md](.github/pull_request_template.md).
  Khi đổi phiên hoặc nhận bàn giao, cập nhật mục `## Bàn giao` với commit đã
  kiểm tra, vòng sửa và liên kết kết quả đã loại dữ liệu riêng tư; sau đó gọi
  kỹ năng `resume-pr` (ví dụ: *"Dùng resume-pr tiếp tục PR #19"*).

### Quy trình (Workflows) và Kỹ năng (Skills)

| Việc | Workflow | Skill bắt buộc | Skill khi cần |
|---|---|---|---|
| Làm thẻ tính năng (Code) | [code-issue.md](.agents/workflows/code-issue.md) | `tdd-pytest`, `fastapi-sqlite` / `react-vite-ui` | `resume-pr`, `systematic-debugging`, `pr-qc-review` |
| Kiểm tra PR (QC) | [verify-pr.md](.agents/workflows/verify-pr.md) | `pr-qc-review` | `resume-pr` |
| Sửa lỗi / phản hồi QC | [fix-bug.md](.agents/workflows/fix-bug.md) | `systematic-debugging`, `tdd-pytest` | `resume-pr`, `fastapi-sqlite` / `react-vite-ui` |
| Cập nhật SRS & thẻ | [spec-sync.md](.agents/workflows/spec-sync.md) | Luật [story-docs.md](.agents/rules/story-docs.md) | `pr-qc-review` |

## Bản đồ mã nguồn cho agent (Graphify)

- **Gói & nguồn chính thức:** `graphifyy==0.9.130` (từ `Graphify-Labs/graphify`, khóa trong [backend/requirements-tools.txt](backend/requirements-tools.txt)), tách riêng khỏi `backend/requirements.txt` để không làm nặng runtime ứng dụng.
- **Chạy cục bộ một lệnh (không cần API key, chỉ quét mã nguồn & tài liệu công khai):**

  ```bash
  .venv/bin/python scripts/run_graphify.py
  ```

- **Truy vấn nhanh:**
  - Tìm vị trí hàm/điểm vào: `.venv/bin/graphify def import_chapters --graph graphify-out/graph.json`
  - Tìm tệp liên quan tính năng: `.venv/bin/graphify query "import chapters" --graph graphify-out/graph.json --budget 400`
  - Xem quan hệ trích trực tiếp (`EXTRACTED`) hay suy ra (`INFERRED`): `.venv/bin/graphify explain import_chapters --graph graphify-out/graph.json`
- **Quy ước Git & an toàn dữ liệu:** Thư mục `graphify-out/` nằm trong `.gitignore` để tránh file đồ thị lớn gây xung đột; `.graphifyignore` và `scripts/run_graphify.py` chặn tuyệt đối `private-data/`, `backups/`, `.env` và dữ liệu truyện thật. Không bật phân tích tài liệu/ảnh qua LLM ngoài khi chưa được Waku duyệt.
- **Khi nào dùng Graphify vs đọc mã gốc:** Dùng Graphify để định vị nhanh điểm vào và dấu vết liên kết chéo file. Trước khi sửa code hoặc kết luận hành vi, agent **vẫn bắt buộc đọc trực tiếp đoạn mã liên quan và chạy `pytest`, `npm run build`, `python3 scripts/check_harness.py`**.

## Tìm kiếm theo ý nghĩa trên máy (mô hình nhúng cục bộ)

- **Mô hình:** `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` qua thư viện `fastembed==0.9.1` ([backend/requirements-embeddings.txt](backend/requirements-embeddings.txt)), chạy hoàn toàn trên CPU, không cần khóa API và không gửi văn bản truyện ra ngoài.
- **Kích thước & giấy phép:** ~220 MB (ONNX 384 chiều), giấy phép `Apache-2.0`, lưu cục bộ trong `private-data/models/` (ngoài kho công khai).
- **Cài đặt một lần:**

  ```bash
  .venv/bin/python -m pip install -r backend/requirements-embeddings.txt
  .venv/bin/python scripts/setup_local_embeddings.py
  ```

- **Khi chưa cài mô hình:** Ứng dụng vẫn khởi động và dùng mọi tính năng khác bình thường; phần tìm kiếm theo ý nghĩa sẽ hiển thị thông báo tiếng Việt hướng dẫn chạy lệnh cài một lần ở trên.

## Mở từ xa an toàn (Đường hầm bảo mật & Vercel)

- **Nguyên tắc:** Giao diện tĩnh trên Vercel (`frontend/vercel.json`) chỉ chứa mã giao diện; toàn bộ văn bản truyện, SQLite (`private-data/`) và mật khẩu băm nằm hoàn toàn trên máy tác giả.
- **1. Chuẩn bị máy chủ trên máy tác giả:**
  - Tạo giá trị băm mật khẩu: `.venv/bin/python scripts/hash_password.py`
  - Thiết lập biến môi trường cục bộ (không đưa lên Git): `STORY_BIBLE_USERNAME`, `STORY_BIBLE_PASSWORD_HASH`, `STORY_BIBLE_AUTH_SECRET`, `STORY_BIBLE_COOKIE_SECURE=1`, và `CORS_ALLOW_ORIGINS=https://<ten-du-an>.vercel.app`.
  - Khởi động FastAPI: `cd backend && ../.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000`
  - Mở đường hầm HTTPS trỏ về `http://127.0.0.1:8000` (dùng **Cloudflare Tunnel**: `cloudflared tunnel --url http://127.0.0.1:8000` hoặc **Tailscale Funnel**: `tailscale funnel 8000`).
- **2. Triển khai giao diện lên Vercel (Waku tự bấm trên Vercel với Root Directory = `frontend`):**
  - Đặt biến môi trường `VITE_API_BASE_URL` trên Vercel bằng địa chỉ HTTPS của đường hầm.
  - Khi máy nhà tắt, giao diện vẫn mở và báo rõ **"Kho truyện trên máy nhà đang đóng"** cùng nút thử kết nối lại.

## Sao lưu, xuất dữ kiện và khôi phục

- **Sao lưu định kỳ trên máy tác giả:** Đặt `STORY_BIBLE_BACKUP_INTERVAL_MINUTES=60` khi chạy máy chủ hoặc chạy lệnh `.venv/bin/python scripts/backup_story_bible.py` (lưu vào `backups/`, nằm ngoài kho Git).
- **Xuất dữ kiện JSON theo truyện:** `GET /api/stories/{story_id}/export-facts` xuất dữ kiện kèm chương, đoạn và câu gốc bằng chứng, cô lập chặt theo `story_id`.
- **Khôi phục thử vào thư mục riêng (không ghi đè kho đang chạy):** `.venv/bin/python scripts/restore_story_bible.py backups/<thu-muc-sao-luu> <thu-muc-thu-nghiem>`.

Chủ dự án: Waku. Quản lý và kiểm tra: Muse.
