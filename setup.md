# Kiểm tra môi trường và an toàn dữ liệu — Smart Story Bible

> Hướng dẫn kiểm tra môi trường phát triển, xác minh quy tắc loại trừ dữ liệu nhạy cảm và đối chiếu cấu hình harness hiện có.

**Trạng thái thiết lập ban đầu:** Xong (luật [`.agents/rules/story-docs.md`](.agents/rules/story-docs.md), kỹ năng [`resume-pr`](.agents/skills/resume-pr/SKILL.md), các workflow trong `.agents/workflows/`, mẫu PR [`.github/pull_request_template.md`](.github/pull_request_template.md), `.gitignore`, `scripts/check_harness.py` và CI `.github/workflows/` đều đã có sẵn trong kho).

## 1. Lệnh kiểm tra trên máy

Chạy tại thư mục gốc kho trước khi mở hoặc cập nhật Pull Request:

```bash
python3 scripts/check_harness.py
(cd backend && ../.venv/bin/python -m pytest -q)
(cd frontend && npm run build)
```

Kiểm tra nhanh SQLite FTS5 nếu dựng môi trường Python mới:

```bash
.venv/bin/python -c "import sqlite3; db = sqlite3.connect(':memory:'); db.execute('CREATE VIRTUAL TABLE s USING fts5(body)'); print(sqlite3.sqlite_version, 'FTS5 OK'); db.close()"
```

## 2. Giới hạn dữ liệu nhạy cảm và quyền truy cập

Các đường dẫn nhạy cảm phải luôn nằm ngoài Git:

```gitignore
.env
.env.*
!.env.example
*.sqlite
*.sqlite3
*.db
*.sqlite-*
*.sqlite3-*
*.db-*
/private-data/
/backups/
```

Xác minh nhanh bằng Git rằng dữ liệu thật không bị theo dõi:

```bash
git check-ignore -q --no-index -- .env private-data/demo.txt backups/demo.json demo.sqlite3
git ls-files -- .env private-data backups '*.sqlite*' '*.db'
```

- Tuyệt đối không đưa văn bản truyện thật, cơ sở dữ liệu, bản sao lưu, mật khẩu hay khóa bí mật lên kho mã.
- Trong cấu hình quyền công cụ (Permissions), chỉ cấp quyền ghi trong workspace và vùng tạm `/tmp/`; chặn truy cập kho truyện thật và bí mật.
- Khi sửa CI, hook, script kiểm thử hoặc cấu hình agent, rà soát kỹ thay đổi và thử lại trên bản sao sạch của kho:

```bash
trial_dir=$(mktemp -d /tmp/smart-story-bible-trial.XXXXXXXX) &&
  git clone --quiet --no-local --single-branch . "$trial_dir/repo" &&
  (cd "$trial_dir/repo" && python3 scripts/check_harness.py)
```

## 3. Tiếp tục một PR đang mở

Khi đổi phiên hoặc nhận bàn giao, dùng kỹ năng [`resume-pr`](.agents/skills/resume-pr/SKILL.md) và lệnh sau để lấy mục `## Bàn giao` và trạng thái CI:

```bash
repo=TLV1335/smart-story-bible
gh pr view "${pr:?Cần số PR}" --repo "$repo" \
  --json state,headRefName,headRefOid,closingIssuesReferences,body \
  --jq '{state, headRefName, headRefOid, issues: [.closingIssuesReferences[].number],
    handoff: ((.body | split("## Bàn giao"))[1] // "Thiếu mục Bàn giao") | split("\n## ")[0]}'
gh pr checks "${pr:?Cần số PR}" --repo "$repo"
```

## 4. Tài liệu liên quan

- [AGENTS.md](AGENTS.md) — luật làm việc, vòng kiểm tra và gộp PR.
- [SRS.md](SRS.md) — thiết kế và yêu cầu sản phẩm.
- [ISSUES.md](ISSUES.md) — trạng thái các đợt thẻ việc.
- [README.md](README.md) — hướng dẫn cài đặt và vận hành cho tác giả.
