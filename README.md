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

Chủ dự án: Waku. Quản lý và kiểm tra: Muse.
