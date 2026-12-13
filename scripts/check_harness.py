#!/usr/bin/env python3
"""Kiểm tra nhanh cấu hình harness cho Smart Story Bible."""

from __future__ import annotations

import argparse
import fnmatch
import re
import shutil
import sqlite3
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_DOCS = (
    "AGENTS.md",
    "SRS.md",
    "HARNESS.md",
    "ISSUES.md",
    "README.md",
    "KICKOFF.md",
    "setup.md",
)

IGNORED_PATHS = (
    ".env",
    ".env.local",
    "private-data/demo.txt",
    "backups/demo.json",
    "demo.sqlite3",
)

ALLOWED_PATHS = (
    ".env.example",
    "tests/fixtures/demo.md",
)

EXTERNAL_SCHEMES = ("http://", "https://", "mailto:", "tel:", "file://")
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+)\)")


@dataclass
class CheckError:
    path: str
    location: str
    reason: str
    fix: str

    def format(self) -> str:
        loc = f":{self.location}" if self.location else ""
        return f"- {self.path}{loc}: {self.reason} -> Sửa: {self.fix}"


def strip_code(text: str) -> list[tuple[int, str]]:
    """Trả về danh sách (số_dòng, nội_dung) đã bỏ khối mã và mã inline."""
    lines_out: list[tuple[int, str]] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for idx, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.lstrip()
        fence_match = re.match(r"^(`{3,}|~{3,})", stripped)
        if fence_match:
            marker = fence_match.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
                continue
            if marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
                fence_char = ""
                fence_len = 0
                continue
        if in_fence:
            continue
        cleaned = re.sub(r"`[^`]*`", "", raw_line)
        lines_out.append((idx, cleaned))
    return lines_out


def parse_frontmatter(text: str) -> tuple[dict[str, str] | None, str, str | None]:
    """Tách frontmatter YAML đơn giản dạng key: value ở đầu tệp."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text, "Thiếu dòng mở '---' của phần đầu YAML"

    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return None, text, "Thiếu dòng đóng '---' của phần đầu YAML"

    meta: dict[str, str] = {}
    for line in lines[1:end_idx]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if ":" not in stripped:
            return None, text, f"Dòng frontmatter không hợp lệ: {stripped}"
        key, value = stripped.split(":", 1)
        val = value.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            val = val[1:-1]
        meta[key.strip()] = val

    body = "\n".join(lines[end_idx + 1 :]).strip()
    return meta, body, None


def check_docs(errors: list[CheckError]) -> None:
    for rel in REQUIRED_DOCS:
        doc_path = ROOT / rel
        if not doc_path.is_file():
            errors.append(
                CheckError(
                    rel,
                    "",
                    "Thiếu tài liệu bắt buộc",
                    f"Tạo hoặc khôi phục tệp {rel} ở gốc kho",
                )
            )
            continue

        content = doc_path.read_text(encoding="utf-8")
        if not content.strip():
            errors.append(
                CheckError(
                    rel,
                    "1",
                    "Tài liệu rỗng",
                    f"Bổ sung nội dung hợp lệ cho {rel}",
                )
            )
            continue

        for line_no, line in strip_code(content):
            for match in LINK_RE.finditer(line):
                target = match.group(1).strip()
                if not target or target.startswith("#") or target.startswith(EXTERNAL_SCHEMES):
                    continue
                target_no_title = target.split()[0].strip("<>")
                target_path_str = target_no_title.split("#", 1)[0]
                if not target_path_str:
                    continue
                resolved = (doc_path.parent / target_path_str).resolve()
                try:
                    resolved.relative_to(ROOT)
                except ValueError:
                    errors.append(
                        CheckError(
                            rel,
                            str(line_no),
                            f"Liên kết trỏ ra ngoài kho: {target_no_title}",
                            "Chỉ dùng liên kết tương đối tới tệp trong kho",
                        )
                    )
                    continue
                if not resolved.exists():
                    errors.append(
                        CheckError(
                            rel,
                            str(line_no),
                            f"Liên kết hỏng tới '{target_no_title}'",
                            f"Tạo tệp '{target_path_str}' hoặc sửa lại liên kết trong {rel}",
                        )
                    )


def check_rules(errors: list[CheckError]) -> None:
    rule_rel = ".agents/rules/story-docs.md"
    rule_path = ROOT / rule_rel
    if not rule_path.is_file():
        errors.append(
            CheckError(
                rule_rel,
                "",
                "Thiếu tệp luật tài liệu",
                "Tạo .agents/rules/story-docs.md theo setup.md mục 3.2",
            )
        )
        return

    meta, body, err = parse_frontmatter(rule_path.read_text(encoding="utf-8"))
    if err or meta is None:
        errors.append(
            CheckError(
                rule_rel,
                "1",
                err or "Phần đầu YAML không hợp lệ",
                "Đặt khối YAML đóng mở bằng '---' ở đầu tệp",
            )
        )
        return

    if meta.get("trigger") != "glob":
        errors.append(
            CheckError(
                rule_rel,
                "1",
                f"Trường trigger phải là 'glob', hiện tại là '{meta.get('trigger', '')}'",
                "Đặt 'trigger: glob' trong frontmatter",
            )
        )

    globs_raw = meta.get("globs", "")
    patterns = [p.strip() for p in globs_raw.split(",") if p.strip()]
    if not patterns:
        errors.append(
            CheckError(
                rule_rel,
                "1",
                "Thiếu trường 'globs' trong luật",
                'Thêm \'globs: "SRS.md, ISSUES.md"\' vào frontmatter',
            )
        )
        return

    for expected in ("SRS.md", "ISSUES.md"):
        if not any(fnmatch.fnmatch(expected, pat) for pat in patterns):
            errors.append(
                CheckError(
                    rule_rel,
                    "1",
                    f"Mẫu globs không khớp '{expected}'",
                    f"Bổ sung '{expected}' vào trường globs",
                )
            )
    if any(fnmatch.fnmatch("README.md", pat) for pat in patterns):
        errors.append(
            CheckError(
                rule_rel,
                "1",
                "Mẫu globs đang khớp nhầm 'README.md'",
                "Giới hạn globs chỉ khớp SRS.md và ISSUES.md",
            )
        )
    if not body:
        errors.append(
            CheckError(
                rule_rel,
                "",
                "Thiếu nội dung hướng dẫn sau frontmatter",
                "Thêm nội dung luật đối chiếu SRS.md và ISSUES.md",
            )
        )


def check_skills(errors: list[CheckError]) -> None:
    skills_dir = ROOT / ".agents/skills"
    resume_skill = skills_dir / "resume-pr/SKILL.md"
    if not resume_skill.is_file():
        errors.append(
            CheckError(
                ".agents/skills/resume-pr/SKILL.md",
                "",
                "Thiếu kỹ năng resume-pr",
                "Tạo .agents/skills/resume-pr/SKILL.md theo setup.md mục 3.3",
            )
        )
        return

    for skill_dir in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
        skill_file = skill_dir / "SKILL.md"
        rel = skill_file.relative_to(ROOT).as_posix()
        if not skill_file.is_file():
            errors.append(
                CheckError(
                    rel,
                    "",
                    "Thư mục kỹ năng thiếu tệp SKILL.md",
                    f"Tạo {rel} với phần đầu name, description và các bước thao tác",
                )
            )
            continue

        meta, body, err = parse_frontmatter(skill_file.read_text(encoding="utf-8"))
        if err or meta is None:
            errors.append(
                CheckError(
                    rel,
                    "1",
                    err or "Phần đầu YAML không hợp lệ",
                    "Đặt khối YAML đóng mở bằng '---' ở đầu tệp",
                )
            )
            continue

        name = meta.get("name", "")
        if name != skill_dir.name:
            errors.append(
                CheckError(
                    rel,
                    "1",
                    f"Trường name '{name}' không khớp tên thư mục '{skill_dir.name}'",
                    f"Đặt 'name: {skill_dir.name}' trong frontmatter",
                )
            )
        if not meta.get("description", "").strip():
            errors.append(
                CheckError(
                    rel,
                    "1",
                    "Thiếu hoặc rỗng trường 'description'",
                    "Thêm mô tả ngắn gọn khi nào dùng kỹ năng vào trường description",
                )
            )
        if not body:
            errors.append(
                CheckError(
                    rel,
                    "",
                    "Thiếu nội dung thao tác của kỹ năng",
                    "Bổ sung các bước thực hiện sau phần đầu YAML",
                )
            )


def check_workflows(errors: list[CheckError]) -> None:
    workflows_dir = ROOT / ".agents/workflows"
    if not workflows_dir.is_dir():
        errors.append(
            CheckError(
                ".agents/workflows",
                "",
                "Thiếu thư mục workflow .agents/workflows",
                "Tạo thư mục .agents/workflows với các quy trình làm việc",
            )
        )
        return

    workflow_files = sorted(workflows_dir.glob("*.md"))
    if not workflow_files:
        errors.append(
            CheckError(
                ".agents/workflows",
                "",
                "Chưa có tệp workflow nào trong .agents/workflows",
                "Thêm tối thiểu các workflow code-issue.md, verify-pr.md, fix-bug.md",
            )
        )
        return

    known_skills = {
        p.name for p in (ROOT / ".agents/skills").iterdir() if p.is_dir()
    } if (ROOT / ".agents/skills").is_dir() else set()

    for wf in workflow_files:
        rel = wf.relative_to(ROOT).as_posix()
        meta, body, err = parse_frontmatter(wf.read_text(encoding="utf-8"))
        if err or meta is None:
            errors.append(
                CheckError(
                    rel,
                    "1",
                    err or "Phần đầu YAML không hợp lệ",
                    "Đặt khối YAML đóng mở bằng '---' và trường description ở đầu tệp",
                )
            )
            continue
        if not meta.get("description", "").strip():
            errors.append(
                CheckError(
                    rel,
                    "1",
                    "Thiếu hoặc rỗng trường 'description'",
                    "Bổ sung mô tả ngắn gọn mục đích của workflow",
                )
            )
        if "[BẮT BUỘC]" not in body:
            errors.append(
                CheckError(
                    rel,
                    "",
                    "Workflow chưa đánh dấu rõ bước '[BẮT BUỘC]'",
                    "Phân biệt rõ bước '[BẮT BUỘC]' và '[KHÔNG BẮT BUỘC]' trong trình tự",
                )
            )
        for line_no, line in enumerate(body.splitlines(), start=1):
            if "Bắt buộc:" in line or "Không bắt buộc" in line:
                for skill_name in re.findall(r"`([a-z0-9-]+)`", line):
                    if skill_name not in known_skills:
                        errors.append(
                            CheckError(
                                rel,
                                str(line_no),
                                f"Workflow gắn skill không tồn tại: '{skill_name}'",
                                f"Tạo .agents/skills/{skill_name}/SKILL.md hoặc sửa tên skill",
                            )
                        )


def check_data_rules(errors: list[CheckError]) -> int | None:
    """Kiểm tra quy tắc loại trừ .gitignore; trả về 2 nếu thiếu điều kiện git."""
    gitignore = ROOT / ".gitignore"
    if not gitignore.is_file():
        errors.append(
            CheckError(
                ".gitignore",
                "",
                "Thiếu tệp .gitignore",
                "Tạo .gitignore loại dữ liệu cục bộ theo setup.md mục 3.4",
            )
        )
        return None

    git_bin = shutil.which("git")
    if not git_bin:
        print("Thiếu lệnh git để kiểm tra quy tắc loại trừ .gitignore.", file=sys.stderr)
        return 2

    def run_check_ignore(path_str: str) -> int:
        proc = subprocess.run(
            [
                git_bin,
                "-c",
                f"safe.directory={ROOT}",
                "check-ignore",
                "-q",
                "--no-index",
                "--",
                path_str,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        return proc.returncode

    for rel in IGNORED_PATHS:
        rc = run_check_ignore(rel)
        if rc not in (0, 1):
            print(f"Không chạy được git check-ignore cho '{rel}' (mã {rc}).", file=sys.stderr)
            return 2
        if rc != 0:
            errors.append(
                CheckError(
                    ".gitignore",
                    "",
                    f"Chưa loại trừ tệp nhạy cảm/cục bộ '{rel}'",
                    f"Bổ sung quy tắc bỏ qua '{rel}' vào .gitignore",
                )
            )

    for rel in ALLOWED_PATHS:
        rc = run_check_ignore(rel)
        if rc not in (0, 1):
            print(f"Không chạy được git check-ignore cho '{rel}' (mã {rc}).", file=sys.stderr)
            return 2
        if rc != 1:
            errors.append(
                CheckError(
                    ".gitignore",
                    "",
                    f"Đang chặn nhầm tệp mẫu '{rel}'",
                    f"Cho phép '{rel}' được theo dõi trong .gitignore",
                )
            )
    return None


def check_handoff(errors: list[CheckError]) -> None:
    rel = ".github/pull_request_template.md"
    tpl = ROOT / rel
    if not tpl.is_file():
        errors.append(
            CheckError(
                rel,
                "",
                "Thiếu mẫu PR bàn giao",
                "Tạo .github/pull_request_template.md theo setup.md mục 4.3",
            )
        )
        return

    text = tpl.read_text(encoding="utf-8")
    lower = text.lower()
    if "## bàn giao" not in lower:
        errors.append(
            CheckError(
                rel,
                "1",
                "Mẫu PR thiếu tiêu đề '## Bàn giao'",
                "Thêm mục '## Bàn giao' vào mẫu PR",
            )
        )
    for keyword, label in (
        ("commit", "mốc kiểm tra (commit)"),
        ("vòng sửa", "vòng sửa"),
        ("bước tiếp theo", "bước tiếp theo"),
    ):
        if keyword not in lower:
            errors.append(
                CheckError(
                    rel,
                    "",
                    f"Mẫu PR thiếu mục '{label}'",
                    f"Bổ sung dòng ghi '{label}' trong mục Bàn giao",
                )
            )


def check_sqlite_fts5(errors: list[CheckError]) -> None:
    try:
        db = sqlite3.connect(":memory:")
        db.execute("CREATE VIRTUAL TABLE sample USING fts5(body)")
        db.close()
    except sqlite3.Error as exc:
        errors.append(
            CheckError(
                "scripts/check_harness.py",
                "",
                f"SQLite FTS5 không khả dụng: {exc}",
                "Cài bản Python/SQLite có hỗ trợ FTS5",
            )
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Kiểm tra harness Smart Story Bible")
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Hiển thị toàn bộ lỗi thay vì chỉ 10 lỗi đầu",
    )
    args = parser.parse_args()

    errors: list[CheckError] = []
    check_docs(errors)
    check_rules(errors)
    check_skills(errors)
    check_workflows(errors)
    precondition_code = check_data_rules(errors)
    if precondition_code is not None:
        return precondition_code
    check_handoff(errors)
    check_sqlite_fts5(errors)

    if not errors:
        print(
            f"HARNESS OK: {len(REQUIRED_DOCS)} tài liệu, luật, kỹ năng, "
            "workflow, .gitignore, mẫu PR và SQLite FTS5 đều đạt."
        )
        return 0

    limit = len(errors) if args.verbose else 10
    for err in errors[:limit]:
        print(err.format())
    if not args.verbose and len(errors) > 10:
        print(f"... và còn {len(errors) - 10} lỗi khác (chạy với --verbose để xem đủ).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
