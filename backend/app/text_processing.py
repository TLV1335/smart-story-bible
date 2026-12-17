"""Xử lý văn bản tiếng Việt: đọc tệp, chuẩn hóa, tách chương/đoạn/câu và cảnh báo tách sai."""

from __future__ import annotations

import hashlib
import io
import re
import unicodedata
from dataclasses import dataclass

import docx

CHAPTER_HEADER_RE = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:Chương|CHƯƠNG|Hồi|HỒI)\s+(\d+)(?:\s*[:.\-–—]\s*(.*))?$"
)
_CHAPTER_PREFIX_RE = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:Chương|CHƯƠNG|Hồi|HỒI)\s+(\d+)\s*(?:[:.\-–—]\s*)?(.*)$"
)


def chapter_subtitle(number: int, title: str) -> str:
    """Bỏ mọi tiền tố Chương/Hồi cùng số bị lặp, chỉ giữ phần tên riêng."""
    subtitle = _strip_markdown_emphasis(title or "")
    while True:
        match = _CHAPTER_PREFIX_RE.match(subtitle)
        if match is None or int(match.group(1)) != int(number):
            return subtitle
        rest = _strip_markdown_emphasis(match.group(2) or "")
        if rest == subtitle:
            return ""
        subtitle = rest


def normalize_chapter_title(number: int, title: str) -> str:
    """Chuẩn hóa tiêu đề lưu kho thành đúng một tiền tố Chương N."""
    subtitle = chapter_subtitle(number, title)
    return f"Chương {int(number)}: {subtitle}" if subtitle else f"Chương {int(number)}"


def format_chapter_title(number: int, title: str) -> str:
    return normalize_chapter_title(number, title)


def _strip_markdown_emphasis(text: str) -> str:
    cleaned = text.strip()
    cleaned = re.sub(r"^#{1,6}\s*", "", cleaned)
    for marker in ("**", "__", "*", "_"):
        if cleaned.startswith(marker) and cleaned.endswith(marker) and len(cleaned) > len(marker) * 2:
            cleaned = cleaned[len(marker) : -len(marker)].strip()
    cleaned = cleaned.replace("**", "").replace("__", "").strip()
    return cleaned
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?…])\s+")
MIN_SUSPECT_CHARS = 30


@dataclass
class ParsedChapter:
    number: int
    title: str
    raw_text: str
    paragraphs: list[str]
    sentence_count: int


@dataclass
class SuspectChapter:
    number: int
    title: str
    reason: str


def normalize_for_match(text: str) -> str:
    """Chuẩn hóa văn bản tiếng Việt để so khớp ổn định giữa các định dạng."""
    normalized = unicodedata.normalize("NFC", text)
    replacements = {
        "“": '"',
        "”": '"',
        "‘": "'",
        "’": "'",
        "–": "-",
        "—": "-",
        "…": "...",
    }
    for src, dst in replacements.items():
        normalized = normalized.replace(src, dst)
    return re.sub(r"\s+", " ", normalized).strip()


def hash_text(text: str) -> str:
    return hashlib.sha256(normalize_for_match(text).encode("utf-8")).hexdigest()


def extract_text_from_upload(filename: str, content: bytes) -> str:
    lower = filename.lower()
    if lower.endswith((".txt", ".md")):
        try:
            return content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError(f"Tệp '{filename}' không phải bảng mã UTF-8 hợp lệ.") from exc

    if lower.endswith(".docx"):
        try:
            document = docx.Document(io.BytesIO(content))
        except Exception as exc:
            raise ValueError(f"Không đọc được tệp Word '{filename}'.") from exc
        return "\n\n".join(p.text for p in document.paragraphs if p.text.strip())

    raise ValueError(f"Chưa hỗ trợ định dạng tệp '{filename}'. Chỉ nhận .txt, .md, .docx.")


def split_paragraphs(body_text: str) -> list[str]:
    """Tách đoạn văn, giữ nguyên câu chữ gốc của từng đoạn."""
    blocks = re.split(r"\r?\n\s*\r?\n", body_text.strip())
    paragraphs: list[str] = []
    for block in blocks:
        cleaned = block.strip()
        if cleaned:
            paragraphs.append(cleaned)
    return paragraphs


def count_sentences(paragraphs: list[str]) -> int:
    total = 0
    for para in paragraphs:
        parts = [p for p in SENTENCE_SPLIT_RE.split(para.strip()) if p.strip()]
        total += len(parts) if parts else 1
    return total


def parse_chapters_from_texts(file_texts: list[tuple[str, str]]) -> list[ParsedChapter]:
    """Tách danh sách chương từ một hoặc nhiều tệp văn bản."""
    parsed: list[ParsedChapter] = []
    fallback_number = 1

    for filename, raw in file_texts:
        lines = raw.splitlines()
        current_num: int | None = None
        current_title = ""
        current_lines: list[str] = []

        def flush_current() -> None:
            nonlocal fallback_number
            if current_num is None and not any(line.strip() for line in current_lines):
                return
            num = current_num if current_num is not None else fallback_number
            raw_title = current_title or f"Chương {num}"
            title = (
                normalize_chapter_title(num, raw_title)
                if current_num is not None or _CHAPTER_PREFIX_RE.match(raw_title)
                else raw_title
            )
            body = "\n".join(current_lines).strip()
            paras = split_paragraphs(body)
            raw_chapter = f"{title}\n\n{body}".strip() if body else title
            parsed.append(
                ParsedChapter(
                    number=num,
                    title=title,
                    raw_text=raw_chapter,
                    paragraphs=paras,
                    sentence_count=count_sentences(paras),
                )
            )
            fallback_number = max(fallback_number + 1, num + 1)

        for line in lines:
            candidate = _strip_markdown_emphasis(line)
            match = CHAPTER_HEADER_RE.match(candidate)
            if match:
                flush_current()
                current_num = int(match.group(1))
                subtitle = _strip_markdown_emphasis(match.group(2) or "")
                current_title = normalize_chapter_title(current_num, subtitle)
                current_lines = []
            else:
                current_lines.append(line)

        if current_num is None and any(line.strip() for line in current_lines):
            # Tệp đơn lẻ không có tiêu đề chương rõ ràng -> lấy tên tệp làm tiêu đề
            current_title = filename.rsplit(".", 1)[0]
        flush_current()

    return parsed


def detect_suspect_chapters(chapters: list[ParsedChapter]) -> list[SuspectChapter]:
    """Phát hiện các chương có dấu hiệu tách sai để tác giả kiểm tra trước."""
    suspects: list[SuspectChapter] = []
    seen_numbers: set[int] = set()
    prev_number: int | None = None

    for chap in chapters:
        body_len = sum(len(p) for p in chap.paragraphs)
        if not chap.paragraphs or body_len < MIN_SUSPECT_CHARS:
            suspects.append(
                SuspectChapter(
                    number=chap.number,
                    title=chap.title,
                    reason="Nội dung chương quá ngắn hoặc trống, nghi tách nhầm tiêu đề.",
                )
            )
        if chap.number in seen_numbers:
            suspects.append(
                SuspectChapter(
                    number=chap.number,
                    title=chap.title,
                    reason=f"Trùng số thứ tự chương {chap.number}.",
                )
            )
        elif prev_number is not None and chap.number != prev_number + 1:
            suspects.append(
                SuspectChapter(
                    number=chap.number,
                    title=chap.title,
                    reason=f"Nhảy số chương từ {prev_number} sang {chap.number}.",
                )
            )
        seen_numbers.add(chap.number)
        prev_number = chap.number

    return suspects
