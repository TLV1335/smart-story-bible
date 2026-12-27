"""Validator cứng + adapter cho dữ kiện JSONL A/B/C/D.

Đây là module dùng chung duy nhất cho định dạng trích xuất bốn tầng:
endpoint nạp JSONL, script kiểm tra file và test đều đi qua đây để luật
không bị lệch nhau giữa các đường nạp.

Định dạng một dòng (JSON object):
    {"chuong": 1, "client_key": "c1-gia-re", "tang": "C",
     "thao_tac": "new", "chu_the": ["Linh"], "su_kien": "...",
     "truoc": null, "sau": null, "nguon": "nhan_vat_noi",
     "nguoi_cung_cap": "Linh", "xac_thuc": "unknown", "quote": "...",
     "ly_do": "...", "do_tin": "cao", "lien_quan": [],
     "clue_content": "Vì sao ...?"}

``clue_content`` chỉ dành cho tầng C/D và phải là câu hỏi riêng; thiếu
trường này thì dữ kiện không sinh manh mối (không lấy ``su_kien`` thay thế).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

from app.schemas import FactEvidenceInput, FactImportItem, FactImportRequest
from app.text_processing import normalize_for_match

TANG_VALUES = frozenset({"A", "B", "C", "D"})
THAO_TAC_VALUES = frozenset(
    {"new", "extend", "confirm", "contradict", "resolve", "invalidate"}
)
NGUON_VALUES = frozenset({"nguoi_ke", "nhan_vat_noi", "nhan_vat_nghi", "tai_lieu"})
XAC_THUC_VALUES = frozenset({"confirmed", "claimed", "suspected", "disputed", "unknown"})
DO_TIN_VALUES = frozenset({"cao", "thap"})

# Thao tác bắt buộc phải trỏ tới dữ kiện/manh mối đã tồn tại.
LINK_REQUIRED_OPS = frozenset({"extend", "contradict", "resolve", "invalidate"})

KNOWN_FIELDS = frozenset(
    {
        "chuong",
        "client_key",
        "tang",
        "thao_tac",
        "chu_the",
        "su_kien",
        "truoc",
        "sau",
        "nguon",
        "nguoi_cung_cap",
        "xac_thuc",
        "quote",
        "ly_do",
        "do_tin",
        "lien_quan",
        "clue_content",
        "watch_status",
        "ten_ngan",
        "short_title",
        # Trường phụ tùy chọn để adapter xác định đoạn khi không có văn bản truyện.
        "paragraph_position",
        "doan",
    }
)

_REQUIRED_FIELDS = (
    "chuong",
    "client_key",
    "tang",
    "thao_tac",
    "chu_the",
    "su_kien",
    "nguon",
    "xac_thuc",
    "quote",
    "ly_do",
    "do_tin",
    "lien_quan",
)

_QUESTION_PREFIXES = (
    "vì sao",
    "tại sao",
    "do đâu",
    "ai ",
    "ai là",
    "gì ",
    "cái gì",
    "điều gì",
    "nào ",
    "ở đâu",
    "đâu ",
    "khi nào",
    "bao giờ",
    "bao nhiêu",
    "mấy ",
    "thế nào",
    "ra sao",
    "có phải",
    "liệu ",
    "phải chăng",
    "sao ",
    "vì lý do gì",
    "lý do gì",
    "nguyên nhân gì",
    "ý nghĩa gì",
    "liên quan gì",
    "liên hệ gì",
)
_QUESTION_SUFFIXES = (
    "là gì",
    "thế nào",
    "ra sao",
    "ở đâu",
    "khi nào",
    "bao giờ",
    "hay chưa",
    "có ý nghĩa gì",
    "liên quan gì",
    "liên hệ gì",
    "vì sao",
    "tại sao",
)


def is_question_text(text: str | None) -> bool:
    """Nhận diện câu hỏi tiếng Việt: có dấu ? hoặc mở/kết bằng từ để hỏi."""
    clean = " ".join(normalize_for_match(text or "").strip().lower().split())
    if not clean:
        return False
    if "?" in clean:
        return True
    stripped = clean.strip(" .!…\"'“”‘’")
    if any(stripped.startswith(prefix) for prefix in _QUESTION_PREFIXES):
        return True
    return any(stripped.endswith(suffix) for suffix in _QUESTION_SUFFIXES)


def fact_generates_clue(
    tang: str | None,
    do_tin: str | None,
    clue_content: str | None,
    *,
    is_clue: bool = False,
) -> bool:
    """Luật sinh manh mối duy nhất.

    Chỉ C, hoặc D độ tin cao, có ``clue_content`` dạng câu hỏi mới sinh
    manh mối. A/B tuyệt đối không. Dữ kiện cũ chưa có tầng (``tang=''``)
    giữ đường tương thích: phải được đánh dấu ``is_clue`` rõ ràng và vẫn
    bắt buộc có câu hỏi riêng — không fallback sang nội dung khẳng định.
    """
    if not is_question_text(clue_content):
        return False
    clean_tang = (tang or "").strip().upper()
    if clean_tang == "C":
        return True
    if clean_tang == "D":
        return (do_tin or "").strip().lower() == "cao"
    if clean_tang == "":
        return bool(is_clue)
    return False


@dataclass
class JsonlIssue:
    line: int
    client_key: str
    field: str
    severity: str  # "error" | "warning"
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "line": self.line,
            "client_key": self.client_key,
            "field": self.field,
            "severity": self.severity,
            "message": self.message,
        }


@dataclass
class JsonlValidationResult:
    items: list[dict[str, Any]] = field(default_factory=list)
    issues: list[JsonlIssue] = field(default_factory=list)

    @property
    def errors(self) -> list[JsonlIssue]:
        return [issue for issue in self.issues if issue.severity == "error"]

    @property
    def warnings(self) -> list[JsonlIssue]:
        return [issue for issue in self.issues if issue.severity == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    @property
    def lost_fields(self) -> list[str]:
        lost: list[str] = []
        for item in self.items:
            for key in item:
                if key not in KNOWN_FIELDS and key not in lost:
                    lost.append(key)
        return lost


def _clean_str(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def derive_short_title(
    short_title: str | None,
    subject: str,
    relation: str,
    max_len: int = 45,
) -> str:
    """Trả về tên ngắn của dữ kiện; tự rút gọn từ chủ thể + sự kiện nếu trống."""
    explicit = " ".join((short_title or "").strip().split())
    if explicit:
        return explicit
    clean_subject = " ".join((subject or "").strip().split())
    clean_relation = " ".join((relation or "").strip().split())
    if clean_subject and clean_relation:
        if clean_relation.lower().startswith(clean_subject.lower()):
            combined = clean_relation
        else:
            combined = f"{clean_subject} — {clean_relation}"
    else:
        combined = clean_subject or clean_relation
    if len(combined) <= max_len:
        return combined
    cut = combined[: max_len - 1].rstrip()
    if " " in cut and len(cut) > max_len // 2:
        word_cut = cut.rsplit(" ", 1)[0].rstrip(" ,;:-–—")
        if word_cut:
            cut = word_cut
    return f"{cut}…"


def _norm_quote(value: str) -> str:
    return " ".join(normalize_for_match(value).lower().split()).strip(" .")


def validate_jsonl_items(
    raw_items: Sequence[Any],
    *,
    known_ids: Iterable[str] = (),
    line_numbers: Sequence[int] | None = None,
) -> JsonlValidationResult:
    """Kiểm tra cứng danh sách mục JSONL đã parse.

    ``known_ids`` là ID/client_key/clue_key đã có trong sổ (SO); ``lien_quan``
    phải trỏ tới một client_key trong file hoặc một ID trong ``known_ids``.
    """
    result = JsonlValidationResult()
    known = {str(value).strip() for value in known_ids if str(value).strip()}
    lines = list(line_numbers) if line_numbers is not None else list(range(1, len(raw_items) + 1))

    def add(line: int, client_key: str, field_name: str, severity: str, message: str) -> None:
        result.issues.append(
            JsonlIssue(
                line=line,
                client_key=client_key,
                field=field_name,
                severity=severity,
                message=message,
            )
        )

    if not raw_items:
        add(0, "", "", "error", "File JSONL rỗng: không có dữ kiện nào để nạp.")
        return result

    # Lượt 1: gom client_key để kiểm tra duy nhất + đích của lien_quan.
    client_keys: dict[str, int] = {}
    for index, raw in enumerate(raw_items):
        line = lines[index] if index < len(lines) else index + 1
        if not isinstance(raw, Mapping):
            add(line, "", "", "error", "Mỗi dòng JSONL phải là một JSON object.")
            continue
        key = _clean_str(raw.get("client_key"))
        if key:
            if key in client_keys:
                add(
                    line,
                    key,
                    "client_key",
                    "error",
                    f"client_key '{key}' bị trùng với dòng {client_keys[key]}.",
                )
            else:
                client_keys[key] = line

    seed_per_chapter: dict[int, int] = {}
    quote_owners: list[tuple[str, str, set[str], int, str]] = []

    for index, raw in enumerate(raw_items):
        line = lines[index] if index < len(lines) else index + 1
        if not isinstance(raw, Mapping):
            continue
        item = dict(raw)
        result.items.append(item)
        key = _clean_str(item.get("client_key"))

        for unknown in sorted(set(item) - KNOWN_FIELDS):
            add(
                line,
                key,
                unknown,
                "warning",
                f"Trường lạ '{unknown}' sẽ không được lưu khi nạp.",
            )
        for required in _REQUIRED_FIELDS:
            if required not in item:
                add(line, key, required, "error", f"Thiếu trường bắt buộc '{required}'.")

        if not key:
            add(line, key, "client_key", "error", "client_key bắt buộc và không được rỗng.")

        chuong = item.get("chuong")
        if not isinstance(chuong, int) or isinstance(chuong, bool) or chuong < 1:
            add(line, key, "chuong", "error", "chuong phải là số nguyên từ 1 trở lên.")
            chuong = None

        tang = _clean_str(item.get("tang")).upper()
        if tang not in TANG_VALUES:
            add(line, key, "tang", "error", "tang phải là một trong A, B, C, D.")
        thao_tac = _clean_str(item.get("thao_tac")).lower()
        if thao_tac not in THAO_TAC_VALUES:
            add(
                line,
                key,
                "thao_tac",
                "error",
                "thao_tac phải là new, extend, confirm, contradict, resolve hoặc invalidate.",
            )
        nguon = _clean_str(item.get("nguon")).lower()
        if nguon not in NGUON_VALUES:
            add(
                line,
                key,
                "nguon",
                "error",
                "nguon phải là nguoi_ke, nhan_vat_noi, nhan_vat_nghi hoặc tai_lieu.",
            )
        xac_thuc = _clean_str(item.get("xac_thuc")).lower()
        if xac_thuc not in XAC_THUC_VALUES:
            add(
                line,
                key,
                "xac_thuc",
                "error",
                "xac_thuc phải là confirmed, claimed, suspected, disputed hoặc unknown.",
            )
        do_tin = _clean_str(item.get("do_tin")).lower()
        if do_tin not in DO_TIN_VALUES:
            add(line, key, "do_tin", "error", "do_tin phải là cao hoặc thap.")

        chu_the_raw = item.get("chu_the")
        chu_the: list[str] = []
        if not isinstance(chu_the_raw, list) or not chu_the_raw:
            add(line, key, "chu_the", "error", "chu_the phải là danh sách không rỗng.")
        else:
            for name in chu_the_raw:
                if not isinstance(name, str) or not name.strip():
                    add(line, key, "chu_the", "error", "Mỗi phần tử chu_the phải là chuỗi không rỗng.")
                else:
                    chu_the.append(name.strip())

        if not _clean_str(item.get("su_kien")):
            add(line, key, "su_kien", "error", "su_kien không được rỗng.")
        if not _clean_str(item.get("ly_do")):
            add(line, key, "ly_do", "error", "ly_do không được rỗng.")
        quote = _clean_str(item.get("quote"))
        if not quote:
            add(line, key, "quote", "error", "quote không được rỗng.")

        for st_field in ("ten_ngan", "short_title"):
            st_val = item.get(st_field)
            if st_val is not None and not isinstance(st_val, str):
                add(line, key, st_field, "error", f"{st_field} phải là chuỗi hoặc null.")

        nguoi_cung_cap = item.get("nguoi_cung_cap")
        if nguoi_cung_cap is not None and not isinstance(nguoi_cung_cap, str):
            add(line, key, "nguoi_cung_cap", "error", "nguoi_cung_cap phải là chuỗi hoặc null.")
        elif nguon in {"nhan_vat_noi", "nhan_vat_nghi"} and not _clean_str(nguoi_cung_cap):
            add(
                line,
                key,
                "nguoi_cung_cap",
                "warning",
                "Nguồn là nhân vật nhưng chưa ghi nguoi_cung_cap.",
            )

        truoc = item.get("truoc")
        sau = item.get("sau")
        for field_name, value in (("truoc", truoc), ("sau", sau)):
            if value is not None and not isinstance(value, str):
                add(line, key, field_name, "error", f"{field_name} phải là chuỗi hoặc null.")
        if tang == "B":
            if not _clean_str(sau):
                add(line, key, "sau", "error", "Tầng B bắt buộc có sau (trạng thái sau) không rỗng.")
            if _clean_str(truoc) and _clean_str(truoc) == _clean_str(sau):
                add(line, key, "truoc", "error", "Tầng B: truoc và sau không được giống hệt nhau.")
        elif tang in TANG_VALUES:
            if _clean_str(truoc) or _clean_str(sau):
                add(
                    line,
                    key,
                    "truoc/sau",
                    "error",
                    "truoc/sau chỉ dành cho tầng B; tầng khác phải để null.",
                )

        lien_quan_raw = item.get("lien_quan")
        lien_quan: list[str] = []
        if not isinstance(lien_quan_raw, list):
            add(line, key, "lien_quan", "error", "lien_quan phải là danh sách.")
        else:
            for ref in lien_quan_raw:
                if not isinstance(ref, str) or not ref.strip():
                    add(line, key, "lien_quan", "error", "Mỗi phần tử lien_quan phải là chuỗi không rỗng.")
                else:
                    lien_quan.append(ref.strip())
            if len(set(lien_quan)) != len(lien_quan):
                add(line, key, "lien_quan", "warning", "lien_quan có phần tử trùng.")
            if key and key in lien_quan:
                add(line, key, "lien_quan", "error", "lien_quan không được trỏ tới chính dữ kiện này.")
            for ref in lien_quan:
                if ref not in client_keys and ref not in known:
                    add(
                        line,
                        key,
                        "lien_quan",
                        "error",
                        f"lien_quan '{ref}' không tồn tại trong file hoặc trong sổ.",
                    )
        if thao_tac in LINK_REQUIRED_OPS and not lien_quan:
            add(
                line,
                key,
                "lien_quan",
                "error",
                f"thao_tac '{thao_tac}' bắt buộc có lien_quan trỏ tới dữ kiện/manh mối tồn tại.",
            )
        if thao_tac == "confirm" and not lien_quan:
            add(
                line,
                key,
                "lien_quan",
                "warning",
                "thao_tac 'confirm' nên có lien_quan trỏ tới dữ kiện được xác nhận.",
            )

        clue_content = item.get("clue_content")
        if clue_content is not None and not isinstance(clue_content, str):
            add(line, key, "clue_content", "error", "clue_content phải là chuỗi.")
            clue_content = ""
        clue_content = _clean_str(clue_content)
        if tang in {"A", "B"} and clue_content:
            add(
                line,
                key,
                "clue_content",
                "error",
                "Tầng A/B không sinh manh mối nên không được có clue_content.",
            )
        if tang in {"C", "D"}:
            if clue_content and not is_question_text(clue_content):
                add(
                    line,
                    key,
                    "clue_content",
                    "error",
                    "clue_content của tầng C/D phải là câu hỏi riêng.",
                )
            elif not clue_content:
                add(
                    line,
                    key,
                    "clue_content",
                    "warning",
                    "Tầng C/D thiếu clue_content dạng câu hỏi nên sẽ không sinh manh mối.",
                )
            elif tang == "D" and do_tin == "thap":
                add(
                    line,
                    key,
                    "do_tin",
                    "warning",
                    "Seed độ tin thấp chỉ ở trạng thái theo dõi (watching), không vào hàng chờ manh mối.",
                )

        if tang == "D" and chuong is not None:
            seed_per_chapter[chuong] = seed_per_chapter.get(chuong, 0) + 1
            if seed_per_chapter[chuong] > 5:
                add(
                    line,
                    key,
                    "tang",
                    "error",
                    f"Chương {chuong} có quá 5 Seed (tầng D); tối đa 5 Seed/chương.",
                )

        if quote:
            quote_owners.append(
                (_norm_quote(quote), tang, {name.lower() for name in chu_the}, line, key)
            )

    # Trùng quote: cùng tầng là lỗi cứng; khác tầng nhưng chung chủ thể là
    # dấu hiệu một chi tiết bị tạo nhiều thẻ — cảnh báo để tác giả gộp/xác nhận.
    for i in range(len(quote_owners)):
        for j in range(i + 1, len(quote_owners)):
            quote_i, tang_i, subjects_i, line_i, key_i = quote_owners[i]
            quote_j, tang_j, subjects_j, line_j, key_j = quote_owners[j]
            if not quote_i or quote_i != quote_j:
                continue
            if tang_i and tang_i == tang_j:
                add(
                    line_j,
                    key_j,
                    "quote",
                    "error",
                    f"Trùng quote và cùng tầng {tang_j} với dòng {line_i} ({key_i}).",
                )
            elif subjects_i & subjects_j:
                add(
                    line_j,
                    key_j,
                    "quote",
                    "warning",
                    f"Trùng quote và chung chủ thể với dòng {line_i} ({key_i}, tầng {tang_i}); "
                    "kiểm tra một chi tiết có đang bị tạo nhiều thẻ không.",
                )

    return result


def parse_and_validate_jsonl(
    content: str,
    *,
    known_ids: Iterable[str] = (),
) -> JsonlValidationResult:
    """Parse JSONL (mỗi dòng một object) rồi kiểm tra cứng."""
    raw_items: list[Any] = []
    line_numbers: list[int] = []
    parse_issues: list[JsonlIssue] = []
    for line_number, raw_line in enumerate((content or "").splitlines(), start=1):
        if not raw_line.strip():
            continue
        try:
            raw_items.append(json.loads(raw_line))
            line_numbers.append(line_number)
        except json.JSONDecodeError as exc:
            parse_issues.append(
                JsonlIssue(
                    line=line_number,
                    client_key="",
                    field="",
                    severity="error",
                    message=f"Dòng không phải JSON hợp lệ: {exc.msg}.",
                )
            )
    result = validate_jsonl_items(raw_items, known_ids=known_ids, line_numbers=line_numbers)
    result.issues = parse_issues + result.issues
    return result


_EVIDENCE_TYPE_BY_NGUON = {
    "nguoi_ke": "narrator",
    "nhan_vat_noi": "dialogue",
    "nhan_vat_nghi": "dialogue",
    "tai_lieu": "narrator",
}


@dataclass
class JsonlAdapterResult:
    validation: JsonlValidationResult
    request: FactImportRequest | None = None
    extra_issues: list[JsonlIssue] = field(default_factory=list)

    @property
    def errors(self) -> list[JsonlIssue]:
        return self.validation.errors + [i for i in self.extra_issues if i.severity == "error"]

    @property
    def warnings(self) -> list[JsonlIssue]:
        return self.validation.warnings + [i for i in self.extra_issues if i.severity == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors and self.request is not None

    @property
    def lost_fields(self) -> list[str]:
        return self.validation.lost_fields


def adapt_jsonl_to_fact_import(
    content: str,
    *,
    known_ids: Iterable[str] = (),
    known_fact_ids: Mapping[str, str] | None = None,
    paragraphs: Sequence[Mapping[str, Any]] | None = None,
    replace_existing: bool = False,
    only_first_5_chapters: bool = False,
) -> JsonlAdapterResult:
    """Chuyển JSONL A/B/C/D thành ``FactImportRequest`` (dry-run thuần).

    - Không tự nâng ``xac_thuc`` thành confirmed: ``certainty`` giữ nguyên
      ``xac_thuc``; ``review_status='approved'`` chỉ nghĩa là "đã ghi nhận
      đúng như trích xuất" (approved-as-recorded), tách khỏi xác thực.
      Nhờ vậy câu hỏi C ``xac_thuc=unknown`` vẫn sinh manh mối.
    - ``paragraphs`` (nếu có) là các đoạn của truyện
      ``{chapter_number, paragraph_position, content}``; đoạn bằng chứng
      được tìm theo quote trong đúng chương. Không tìm thấy hoặc mơ hồ
      (nhiều đoạn cùng chứa quote) đều là lỗi, không tự chọn đoạn.
    - ``known_fact_ids`` ánh xạ ID/client_key trong sổ -> fact_id thật để
      nối ``lien_quan`` trỏ ra ngoài file thành ``linked_fact_ids``.
      ``lien_quan`` trỏ tới manh mối (clue id/clue_key) được giữ nguyên
      trong cột ``lien_quan`` để đề xuất trả dùng link resolve.
    """
    known_fact_map = dict(known_fact_ids or {})
    all_known = set(known_ids) | set(known_fact_map)
    validation = parse_and_validate_jsonl(content, known_ids=all_known)
    result = JsonlAdapterResult(validation=validation)
    if validation.errors:
        return result

    file_keys = {_clean_str(item.get("client_key")) for item in validation.items}
    paragraphs_by_chapter: dict[int, list[Mapping[str, Any]]] = {}
    if paragraphs is not None:
        for para in paragraphs:
            try:
                chapter_number = int(para.get("chapter_number"))  # type: ignore[arg-type]
            except (TypeError, ValueError):
                continue
            paragraphs_by_chapter.setdefault(chapter_number, []).append(para)

    fact_items: list[FactImportItem] = []
    for index, item in enumerate(validation.items, start=1):
        key = _clean_str(item.get("client_key"))
        chuong = int(item["chuong"])
        quote = _clean_str(item.get("quote"))

        paragraph_position: int | None = None
        explicit_position = item.get("paragraph_position", item.get("doan"))
        if isinstance(explicit_position, int) and not isinstance(explicit_position, bool):
            paragraph_position = explicit_position
        if paragraphs is not None:
            norm_quote = normalize_for_match(quote)
            matches = [
                para
                for para in paragraphs_by_chapter.get(chuong, [])
                if norm_quote in normalize_for_match(str(para.get("content") or ""))
            ]
            if not matches:
                result.extra_issues.append(
                    JsonlIssue(
                        line=index,
                        client_key=key,
                        field="quote",
                        severity="error",
                        message=f"Không tìm thấy quote trong chương {chuong} của truyện.",
                    )
                )
                continue
            if paragraph_position is not None:
                selected = [
                    para for para in matches
                    if int(para.get("paragraph_position") or 0) == paragraph_position
                ]
                if not selected:
                    positions = sorted(int(para.get("paragraph_position") or 0) for para in matches)
                    result.extra_issues.append(
                        JsonlIssue(
                            line=index,
                            client_key=key,
                            field="paragraph_position",
                            severity="error",
                            message=(
                                f"Đoạn khai ({paragraph_position}) không khớp đoạn chứa quote "
                                f"({', '.join(str(p) for p in positions)}) ở chương {chuong}."
                            ),
                        )
                    )
                    continue
                matches = selected
            if len(matches) > 1:
                positions = sorted(
                    int(para.get("paragraph_position") or 0) for para in matches
                )
                result.extra_issues.append(
                    JsonlIssue(
                        line=index,
                        client_key=key,
                        field="quote",
                        severity="error",
                        message=(
                            f"Quote xuất hiện ở nhiều đoạn của chương {chuong} "
                            f"(đoạn {', '.join(str(p) for p in positions)}); "
                            "mơ hồ nên không tự chọn đoạn, hãy mở rộng quote."
                        ),
                    )
                )
                continue
            found_position = int(matches[0].get("paragraph_position") or 0)
            if paragraph_position is not None and paragraph_position != found_position:
                result.extra_issues.append(
                    JsonlIssue(
                        line=index,
                        client_key=key,
                        field="paragraph_position",
                        severity="error",
                        message=(
                            f"Đoạn khai ({paragraph_position}) không khớp đoạn chứa quote "
                            f"({found_position}) ở chương {chuong}."
                        ),
                    )
                )
                continue
            paragraph_position = found_position
        if paragraph_position is None or paragraph_position < 1:
            result.extra_issues.append(
                JsonlIssue(
                    line=index,
                    client_key=key,
                    field="paragraph_position",
                    severity="error",
                    message=(
                        "Chưa xác định được đoạn bằng chứng: cần văn bản truyện để tìm "
                        "theo quote hoặc khai paragraph_position."
                    ),
                )
            )
            continue

        tang = _clean_str(item.get("tang")).upper()
        do_tin = _clean_str(item.get("do_tin")).lower()
        clue_content = _clean_str(item.get("clue_content"))
        generates_clue = fact_generates_clue(tang, do_tin, clue_content)
        declared_watch = _clean_str(item.get("watch_status")).lower()
        if declared_watch in {"watching", "promoted"} and not generates_clue:
            watch_status = declared_watch
        elif tang == "D" and do_tin == "thap":
            watch_status = "watching"
        elif tang in {"C", "D"} and not generates_clue:
            watch_status = "watching"
        else:
            watch_status = "none"

        lien_quan = [
            ref.strip() for ref in item.get("lien_quan", []) if isinstance(ref, str) and ref.strip()
        ]
        linked_client_keys = [ref for ref in lien_quan if ref in file_keys]
        linked_fact_ids = [
            known_fact_map[ref] for ref in lien_quan if ref in known_fact_map
        ]

        chu_the = [name.strip() for name in item.get("chu_the", []) if isinstance(name, str) and name.strip()]
        su_kien = _clean_str(item.get("su_kien"))
        nguon = _clean_str(item.get("nguon")).lower()
        xac_thuc = _clean_str(item.get("xac_thuc")).lower()

        fact_items.append(
            FactImportItem(
                subject=chu_the[0] if chu_the else "",
                relation=su_kien,
                object=", ".join(chu_the[1:]),
                start_chapter=chuong,
                certainty=xac_thuc,
                review_status="approved",
                importance_level="important" if tang in {"A", "B", "C"} or generates_clue else "normal",
                is_clue=generates_clue,
                clue_content=clue_content,
                watch_status=watch_status,
                linked_fact_ids=list(dict.fromkeys(linked_fact_ids)),
                client_key=key,
                linked_client_keys=linked_client_keys,
                link_reason=f"lien_quan:{_clean_str(item.get('thao_tac')).lower()}",
                evidence_type=_EVIDENCE_TYPE_BY_NGUON.get(nguon, "narrator"),
                world_truth=su_kien,
                evidence=FactEvidenceInput(
                    chapter_number=chuong,
                    paragraph_position=paragraph_position,
                    quote_text=quote,
                ),
                tang=tang,
                thao_tac=_clean_str(item.get("thao_tac")).lower(),
                xac_thuc=xac_thuc,
                do_tin=do_tin,
                ly_do=_clean_str(item.get("ly_do")),
                truoc=_clean_str(item.get("truoc")) or None,
                sau=_clean_str(item.get("sau")) or None,
                lien_quan=lien_quan,
                nguon=nguon,
                nguoi_cung_cap=_clean_str(item.get("nguoi_cung_cap")) or None,
                chu_the=chu_the,
                short_title=_clean_str(item.get("ten_ngan")) or _clean_str(item.get("short_title")),
            )
        )

    if result.errors:
        return result
    result.request = FactImportRequest(
        facts=fact_items,
        only_first_5_chapters=only_first_5_chapters,
        replace_existing=replace_existing,
    )
    return result


def validate_fact_import_item_fields(item: FactImportItem) -> list[str]:
    """Kiểm tra trường A/B/C/D trên một ``FactImportItem`` nạp trực tiếp.

    Dữ kiện cũ không có ``tang`` được bỏ qua (đường tương thích); đã khai
    tầng thì phải đúng enum và luật tầng như JSONL.
    """
    errors: list[str] = []
    tang = (item.tang or "").strip().upper()
    if not tang:
        return errors
    if tang not in TANG_VALUES:
        errors.append("tang phải là một trong A, B, C, D.")
        return errors
    thao_tac = (item.thao_tac or "").strip().lower()
    if thao_tac and thao_tac not in THAO_TAC_VALUES:
        errors.append("thao_tac không hợp lệ.")
    if thao_tac in LINK_REQUIRED_OPS and not [ref for ref in item.lien_quan if ref.strip()]:
        errors.append(f"thao_tac '{thao_tac}' bắt buộc có lien_quan.")
    nguon = (item.nguon or "").strip().lower()
    if nguon and nguon not in NGUON_VALUES:
        errors.append("nguon không hợp lệ.")
    xac_thuc = (item.xac_thuc or "").strip().lower()
    if xac_thuc and xac_thuc not in XAC_THUC_VALUES:
        errors.append("xac_thuc không hợp lệ.")
    do_tin = (item.do_tin or "").strip().lower()
    if do_tin and do_tin not in DO_TIN_VALUES:
        errors.append("do_tin phải là cao hoặc thap.")
    if tang == "B":
        if not (item.sau or "").strip():
            errors.append("Tầng B bắt buộc có sau không rỗng.")
        if not do_tin:
            errors.append("Tầng B bắt buộc có do_tin.")
    elif (item.truoc or "").strip() or (item.sau or "").strip():
        errors.append("truoc/sau chỉ dành cho tầng B.")
    clue_content = (item.clue_content or "").strip()
    if tang in {"A", "B"} and clue_content:
        errors.append("Tầng A/B không được có clue_content.")
    if tang in {"C", "D"} and clue_content and not is_question_text(clue_content):
        errors.append("clue_content của tầng C/D phải là câu hỏi riêng.")
    if item.review_status and item.review_status not in {"approved", "pending"}:
        errors.append("review_status phải là approved hoặc pending.")
    return errors


# Giữ regex import để các module khác tái dùng khi cần tách token thô.
_TOKEN_RE = re.compile(r"[^\W\d_]{2,}", flags=re.UNICODE)


def tokenize_text(text: str) -> list[str]:
    """Tách token chữ (từ 2 ký tự) theo thứ tự xuất hiện, đã chuẩn hóa."""
    return _TOKEN_RE.findall(normalize_for_match(text or "").lower())
