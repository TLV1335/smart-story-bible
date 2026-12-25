"""Nghiệp vụ Dòng thời gian: phần truyện, địa điểm 2D và vị trí nhân vật kèm bằng chứng."""

from __future__ import annotations

import json
import re
import sqlite3
import uuid
from pathlib import Path
from typing import Any

from .repositories import _build_name_regex, _sync_explicit_clues_from_facts, is_compound_character_name
from .schemas import (
    ArcMovementItem,
    ArcSummary,
    CharacterLocationCreateRequest,
    CharacterLocationEntry,
    CharacterProfileUpdateRequest,
    ChapterTreeGroup,
    ChapterTreeItem,
    ChapterTreeResponse,
    LocationCreateRequest,
    LocationItem,
    LocationUpdateRequest,
    StoryArcCreateRequest,
    StoryArcItem,
    TimelineCharacterItem,
    TimelineCharacterPlacementRequest,
    TimelineResponse,
)
from .text_processing import normalize_chapter_title, normalize_for_match

ALLOWED_LEVELS = {"realm", "country", "region", "place"}
ALLOWED_LIFE_STATUSES = {"alive", "dead", "missing"}

SCENE_LOCATION_PHRASES: tuple[tuple[str, str], ...] = (
    ("quán massage", "Quán massage"),
    ("tiệm massage", "Tiệm massage"),
    ("căn hộ", "Căn hộ"),
    ("chung cư", "Chung cư"),
    ("văn phòng", "Văn phòng"),
    ("công ty", "Công ty"),
    ("bệnh viện", "Bệnh viện"),
    ("quán cà phê", "Quán cà phê"),
    ("nhà hàng", "Nhà hàng"),
    ("khách sạn", "Khách sạn"),
    ("phòng trọ", "Phòng trọ"),
    ("biệt thự", "Biệt thự"),
    ("nhà riêng", "Nhà riêng"),
    ("trụ sở", "Trụ sở"),
)

LOCATION_PREDICATE_PREFIXES: tuple[str, ...] = (
    "ở ",
    "tại ",
    "đến ",
    "tới ",
    "chuyển về",
    "làm việc tại",
    "gặp tại",
    "bước vào",
    "xuất hiện tại",
)

MENTION_ONLY_LOCATION_HINTS: tuple[str, ...] = (
    "nhắc tới",
    "nhắc đến",
    "nghe nói",
    "từng ở",
    "nghĩ về",
    "kể về",
)


_TIME_LOCATION_RE = re.compile(
    r"^(?:ngày|tháng|năm|tuần|giờ|phút|buổi|sáng|trưa|chiều|tối|đêm)(?:\s+\d+)?"
    r"(?:\s+(?:sau|trước|hôm\s+sau|hôm\s+trước))?$"
    r"|^\d+\s*(?:ngày|tháng|năm|tuần|giờ|phút)(?:\s+(?:sau|trước))?$",
    re.IGNORECASE,
)
_PLACE_NOUN_PREFIXES: tuple[str, ...] = (
    "quán", "tiệm", "nhà", "căn", "phòng", "văn", "công", "bệnh", "trường",
    "chợ", "phố", "đường", "thành", "làng", "đảo", "núi", "sông", "hồ",
    "biển", "rừng", "cung", "điện", "chùa", "tháp", "khu", "tòa", "biệt",
    "khách", "thư", "sân", "ga", "cảng", "xưởng", "trang", "dinh", "lầu",
    "động", "hang", "vực", "đỉnh", "thung", "bãi", "cầu", "cổng", "chung",
    "trụ", "học", "sở", "trại", "vườn", "đồng", "suối", "thác", "bến",
)


def is_valid_auto_location_name(name: str) -> bool:
    """Địa điểm tự nhận diện phải là tên nơi chốn ngắn, không phải mốc ngày/câu dữ kiện."""
    clean = " ".join((name or "").strip().split())
    lower = clean.lower()
    if not (2 <= len(clean) <= 60) or _TIME_LOCATION_RE.match(lower):
        return False
    if any(mark in clean for mark in (",", ";", ":", "!", "?")):
        return False
    words = lower.split()
    if len(words) > 6:
        return False
    sentence_markers = {"muốn", "mệt", "ý", "định", "cảm", "thấy", "vì", "nên", "nhưng", "đang", "sẽ"}
    if len(words) >= 5 and sentence_markers.intersection(words):
        return False
    return True


def _looks_like_place_name(name: str) -> bool:
    if not is_valid_auto_location_name(name):
        return False
    clean = " ".join(name.strip().split())
    lower_words = clean.lower().split()
    if lower_words and lower_words[0] in _PLACE_NOUN_PREFIXES:
        return True
    # Tên riêng ngắn viết hoa từng từ, vd "Vân Sơn", "Thanh Phong".
    return len(lower_words) <= 4 and all(word[:1].isupper() for word in clean.split() if word)


def _cleanup_invalid_auto_locations(conn: sqlite3.Connection, story_id: str) -> None:
    rows = conn.execute(
        "SELECT id, name FROM locations WHERE story_id = ? AND COALESCE(is_manual, 0) = 0",
        (story_id,),
    ).fetchall()
    invalid_ids = [
        str(row["id"]) for row in rows if not is_valid_auto_location_name(str(row["name"] or ""))
    ]
    if not invalid_ids:
        return
    with conn:
        for location_id in invalid_ids:
            conn.execute(
                "DELETE FROM character_locations WHERE story_id = ? AND location_id = ?",
                (story_id, location_id),
            )
            conn.execute(
                "UPDATE locations SET parent_id = NULL WHERE story_id = ? AND parent_id = ?",
                (story_id, location_id),
            )
            conn.execute(
                "DELETE FROM locations WHERE story_id = ? AND id = ?", (story_id, location_id)
            )


MAX_TIMELINE_UNDO_STEPS = 30


def _capture_timeline_snapshot(conn: sqlite3.Connection, story_id: str) -> dict[str, Any]:
    locations = [
        dict(r)
        for r in conn.execute(
            "SELECT id, story_id, name, level, parent_id, map_x, map_y, color, is_manual, source_key "
            "FROM locations WHERE story_id = ?",
            (story_id,),
        ).fetchall()
    ]
    char_locs = [
        dict(r)
        for r in conn.execute(
            "SELECT id, story_id, character_id, location_id, from_chapter, to_chapter, "
            "certainty, review_status, evidence_id, is_manual, created_at "
            "FROM character_locations WHERE story_id = ?",
            (story_id,),
        ).fetchall()
    ]
    ev_ids = sorted({str(row["evidence_id"]) for row in char_locs if row.get("evidence_id")})
    evidences: list[dict[str, Any]] = []
    if ev_ids:
        placeholders = ",".join("?" for _ in ev_ids)
        ev_rows = conn.execute(
            f"SELECT id, story_id, chapter_id, paragraph_id, quote_text, status, updated_at "
            f"FROM evidences WHERE story_id = ? AND id IN ({placeholders})",
            (story_id, *ev_ids),
        ).fetchall()
        evidences = [dict(r) for r in ev_rows]
    locks = [
        dict(r)
        for r in conn.execute(
            "SELECT id, story_id, lock_kind, target_key, chapter_number, created_at "
            "FROM timeline_manual_locks WHERE story_id = ?",
            (story_id,),
        ).fetchall()
    ]
    profiles = [
        dict(r)
        for r in conn.execute(
            "SELECT id, faction, life_status, avatar_url FROM entities WHERE story_id = ? AND kind = 'character'",
            (story_id,),
        ).fetchall()
    ]
    return {
        "locations": locations,
        "character_locations": char_locs,
        "evidences": evidences,
        "timeline_manual_locks": locks,
        "character_profiles": profiles,
    }


def _push_undo_snapshot(conn: sqlite3.Connection, story_id: str, action_label: str) -> None:
    snapshot = _capture_timeline_snapshot(conn, story_id)
    undo_id = f"tundo-{uuid.uuid4().hex[:10]}"
    conn.execute(
        "INSERT INTO timeline_undo_history (id, story_id, action_label, snapshot_json) VALUES (?, ?, ?, ?)",
        (undo_id, story_id, action_label, json.dumps(snapshot, ensure_ascii=False)),
    )
    conn.execute(
        """
        DELETE FROM timeline_undo_history
        WHERE story_id = ?
          AND id NOT IN (
            SELECT id FROM timeline_undo_history
            WHERE story_id = ?
            ORDER BY rowid DESC
            LIMIT ?
          )
        """,
        (story_id, story_id, MAX_TIMELINE_UNDO_STEPS),
    )


def _get_or_create_scene_location(
    conn: sqlite3.Connection,
    story_id: str,
    loc_name: str,
    loc_by_key: dict[str, str],
    deleted_loc_keys: set[str],
) -> str | None:
    clean = " ".join(loc_name.strip().split())
    if not is_valid_auto_location_name(clean):
        return None
    key = clean.lower()
    if key in loc_by_key:
        return loc_by_key[key]
    if key in deleted_loc_keys:
        return None
    idx = len(loc_by_key)
    map_x = _clamp_coord(20.0 + (idx % 4) * 20.0)
    map_y = _clamp_coord(25.0 + ((idx // 4) % 3) * 24.0)
    loc_id = f"loc-{uuid.uuid4().hex[:8]}"
    conn.execute(
        """
        INSERT INTO locations (id, story_id, name, level, parent_id, map_x, map_y, color, is_manual, source_key)
        VALUES (?, ?, ?, 'place', NULL, ?, ?, ?, 0, ?)
        """,
        (loc_id, story_id, clean, map_x, map_y, "#38bdf8", key),
    )
    loc_by_key[key] = loc_id
    return loc_id


def _sync_scene_locations_from_story(conn: sqlite3.Connection, story_id: str) -> None:
    """Tự nhận diện địa điểm cảnh (vd: quán massage, căn hộ) từ dữ kiện & đoạn văn chương có bằng chứng."""
    _cleanup_invalid_auto_locations(conn, story_id)
    char_rows = conn.execute(
        "SELECT id, primary_name FROM entities WHERE story_id = ? AND kind = 'character'",
        (story_id,),
    ).fetchall()
    if not char_rows:
        return

    alias_rows = conn.execute(
        "SELECT entity_id, alias_name FROM entity_aliases WHERE story_id = ?",
        (story_id,),
    ).fetchall()
    aliases_map: dict[str, list[str]] = {}
    for ar in alias_rows:
        aliases_map.setdefault(str(ar["entity_id"]), []).append(str(ar["alias_name"]))

    chars: list[tuple[str, str, list[str]]] = []
    char_by_name_lower: dict[str, str] = {}
    for cr in char_rows:
        cid = str(cr["id"])
        pname = str(cr["primary_name"])
        if is_compound_character_name(pname):
            continue
        als = aliases_map.get(cid, [])
        chars.append((cid, pname, als))
        char_by_name_lower[pname.strip().lower()] = cid
        for a in als:
            char_by_name_lower[a.strip().lower()] = cid

    if not chars:
        return

    existing_locs = conn.execute(
        "SELECT id, name, source_key FROM locations WHERE story_id = ?",
        (story_id,),
    ).fetchall()
    loc_by_key: dict[str, str] = {}
    for r in existing_locs:
        loc_id = str(r["id"])
        loc_by_key[str(r["name"]).strip().lower()] = loc_id
        skey = str(r["source_key"] or "").strip().lower()
        if skey:
            loc_by_key[skey] = loc_id

    lock_rows = conn.execute(
        "SELECT lock_kind, target_key, chapter_number FROM timeline_manual_locks WHERE story_id = ?",
        (story_id,),
    ).fetchall()
    deleted_loc_keys = {
        str(r["target_key"]).strip().lower()
        for r in lock_rows
        if r["lock_kind"] == "location_deleted"
    }
    char_chapter_locks = {
        (str(r["target_key"]), int(r["chapter_number"]))
        for r in lock_rows
        if r["lock_kind"] == "char_chapter_override"
    }

    occupied_char_chap = {
        (str(r["character_id"]), int(r["from_chapter"]))
        for r in conn.execute(
            "SELECT character_id, from_chapter FROM character_locations WHERE story_id = ?",
            (story_id,),
        ).fetchall()
    } | char_chapter_locks

    with conn:
        # 1. Từ dữ kiện đã duyệt có chỉ dẫn địa điểm
        fact_rows = conn.execute(
            """
            SELECT f.subject_name, f.predicate, f.object_name, f.start_chapter,
                   COALESCE(f.location_name, '') AS location_name,
                   f.evidence_id, e.quote_text
            FROM facts f
            JOIN evidences e ON e.id = f.evidence_id
            WHERE f.story_id = ? AND f.review_status = 'approved' AND f.scene_context = 'main'
            ORDER BY f.start_chapter ASC
            """,
            (story_id,),
        ).fetchall()
        for fr in fact_rows:
            subj = str(fr["subject_name"]).strip().lower()
            if subj not in char_by_name_lower:
                continue
            cid = char_by_name_lower[subj]
            chap_num = int(fr["start_chapter"])
            if (cid, chap_num) in occupied_char_chap:
                continue
            pred_l = str(fr["predicate"]).strip().lower()
            obj_raw = str(fr["object_name"]).strip()
            obj_l = obj_raw.lower()
            matched_place: str | None = None
            explicit_location = str(fr["location_name"] or "").strip()
            if explicit_location and _looks_like_place_name(explicit_location):
                matched_place = explicit_location[0].upper() + explicit_location[1:]
            if matched_place is None:
                for phrase, label in SCENE_LOCATION_PHRASES:
                    if phrase in obj_l:
                        matched_place = label
                        break
            if matched_place is None and any(
                pred_l.startswith(p) or pred_l == p.strip() for p in LOCATION_PREDICATE_PREFIXES
            ):
                if obj_l not in char_by_name_lower and _looks_like_place_name(obj_raw):
                    matched_place = obj_raw[0].upper() + obj_raw[1:]
            if matched_place:
                loc_id = _get_or_create_scene_location(
                    conn, story_id, matched_place, loc_by_key, deleted_loc_keys
                )
                if loc_id is None:
                    continue
                conn.execute(
                    """
                    INSERT INTO character_locations (
                        id, story_id, character_id, location_id, from_chapter, to_chapter,
                        certainty, review_status, evidence_id, is_manual
                    ) VALUES (?, ?, ?, ?, ?, NULL, 'confirmed', 'approved', ?, 0)
                    """,
                    (f"cl-{uuid.uuid4().hex[:8]}", story_id, cid, loc_id, chap_num, str(fr["evidence_id"])),
                )
                occupied_char_chap.add((cid, chap_num))

        # 2. Từ đoạn văn gốc chứa địa điểm cảnh rõ ràng cùng nhân vật có mặt
        para_rows = conn.execute(
            """
            SELECT c.id AS chapter_id, c.number AS chapter_number, p.id AS paragraph_id, p.content
            FROM paragraphs p
            JOIN chapters c ON c.id = p.chapter_id
            WHERE p.story_id = ? AND c.story_id = ?
            ORDER BY c.number ASC, p.position ASC
            """,
            (story_id, story_id),
        ).fetchall()

        char_patterns = {
            cid: _build_name_regex([pname, *als])
            for cid, pname, als in chars
        }
        for pr in para_rows:
            content = str(pr["content"])
            norm_content = normalize_for_match(content)
            lowered = norm_content.lower()
            matched_label: str | None = None
            for phrase, label in SCENE_LOCATION_PHRASES:
                match = re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", lowered)
                if match:
                    prefix_window = lowered[max(0, match.start() - 28) : match.start()]
                    if any(hint in prefix_window for hint in MENTION_ONLY_LOCATION_HINTS):
                        continue
                    matched_label = label
                    break
            if matched_label is None:
                continue
            chap_num = int(pr["chapter_number"])
            for cid, pat in char_patterns.items():
                if (cid, chap_num) in occupied_char_chap or pat is None:
                    continue
                if pat.search(norm_content):
                    loc_id = _get_or_create_scene_location(
                        conn, story_id, matched_label, loc_by_key, deleted_loc_keys
                    )
                    if loc_id is None:
                        continue
                    ev_id = f"ev-{uuid.uuid4().hex[:8]}"
                    conn.execute(
                        """
                        INSERT INTO evidences (id, story_id, chapter_id, paragraph_id, quote_text, status)
                        VALUES (?, ?, ?, ?, ?, 'valid')
                        """,
                        (ev_id, story_id, str(pr["chapter_id"]), str(pr["paragraph_id"]), content[:260]),
                    )
                    conn.execute(
                        """
                        INSERT INTO character_locations (
                            id, story_id, character_id, location_id, from_chapter, to_chapter,
                            certainty, review_status, evidence_id, is_manual
                        ) VALUES (?, ?, ?, ?, ?, NULL, 'confirmed', 'approved', ?, 0)
                        """,
                        (f"cl-{uuid.uuid4().hex[:8]}", story_id, cid, loc_id, chap_num, ev_id),
                    )
                    occupied_char_chap.add((cid, chap_num))


def _clamp_coord(value: float) -> float:
    return max(2.0, min(98.0, float(value)))


def _require_story(conn: sqlite3.Connection, story_id: str) -> None:
    row = conn.execute("SELECT id FROM stories WHERE id = ?", (story_id,)).fetchone()
    if row is None:
        raise ValueError("Không tìm thấy truyện.")


def list_arcs(conn: sqlite3.Connection, story_id: str) -> list[StoryArcItem]:
    _require_story(conn, story_id)
    rows = conn.execute(
        "SELECT id, story_id, name, arc_order, start_chapter, end_chapter, is_current "
        "FROM story_arcs WHERE story_id = ? ORDER BY arc_order ASC, start_chapter ASC",
        (story_id,),
    ).fetchall()
    result: list[StoryArcItem] = []
    for row in rows:
        data: dict[str, Any] = dict(row)
        result.append(
            StoryArcItem(
                id=str(data["id"]),
                story_id=str(data["story_id"]),
                name=str(data["name"]),
                arc_order=int(data["arc_order"]),
                start_chapter=int(data["start_chapter"]),
                end_chapter=int(data["end_chapter"]) if data["end_chapter"] is not None else None,
                is_current=bool(data["is_current"]),
            )
        )
    return result


def create_arc(conn: sqlite3.Connection, story_id: str, req: StoryArcCreateRequest) -> StoryArcItem:
    _require_story(conn, story_id)
    name = req.name.strip()
    if not name:
        raise ValueError("Tên phần truyện không được để trống.")
    arc_id = f"arc-{uuid.uuid4().hex[:10]}"
    with conn:
        if req.is_current:
            conn.execute("UPDATE story_arcs SET is_current = 0 WHERE story_id = ?", (story_id,))
        conn.execute(
            "INSERT INTO story_arcs (id, story_id, name, arc_order, start_chapter, end_chapter, is_current) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (arc_id, story_id, name, req.arc_order, req.start_chapter, req.end_chapter, int(req.is_current)),
        )
    return StoryArcItem(
        id=arc_id,
        story_id=story_id,
        name=name,
        arc_order=req.arc_order,
        start_chapter=req.start_chapter,
        end_chapter=req.end_chapter,
        is_current=req.is_current,
    )


def list_locations(conn: sqlite3.Connection, story_id: str) -> list[LocationItem]:
    _require_story(conn, story_id)
    _cleanup_invalid_auto_locations(conn, story_id)
    rows = conn.execute(
        "SELECT id, story_id, name, level, parent_id, map_x, map_y, color, is_manual "
        "FROM locations WHERE story_id = ? ORDER BY level ASC, name ASC",
        (story_id,),
    ).fetchall()
    items: list[LocationItem] = []
    for row in rows:
        data: dict[str, Any] = dict(row)
        items.append(
            LocationItem(
                id=str(data["id"]),
                story_id=str(data["story_id"]),
                name=str(data["name"]),
                level=str(data["level"]),
                parent_id=str(data["parent_id"]) if data["parent_id"] else None,
                map_x=float(data["map_x"]),
                map_y=float(data["map_y"]),
                color=str(data["color"]),
                is_manual=bool(data.get("is_manual", 0)),
            )
        )
    return items


def create_location(conn: sqlite3.Connection, story_id: str, req: LocationCreateRequest) -> LocationItem:
    _require_story(conn, story_id)
    name = req.name.strip()
    if not name:
        raise ValueError("Tên địa điểm không được để trống.")
    if req.level not in ALLOWED_LEVELS:
        raise ValueError("Cấp bậc địa điểm không hợp lệ.")
    if req.parent_id:
        parent = conn.execute(
            "SELECT id FROM locations WHERE id = ? AND story_id = ?",
            (req.parent_id, story_id),
        ).fetchone()
        if parent is None:
            raise ValueError("Địa điểm cha không thuộc truyện này.")

    loc_id = f"loc-{uuid.uuid4().hex[:10]}"
    mx = _clamp_coord(req.map_x)
    my = _clamp_coord(req.map_y)
    source_key = name.lower()
    with conn:
        _push_undo_snapshot(conn, story_id, f"Thêm địa điểm {name}")
        conn.execute(
            "DELETE FROM timeline_manual_locks WHERE story_id = ? AND lock_kind = 'location_deleted' AND target_key = ?",
            (story_id, source_key),
        )
        conn.execute(
            "INSERT INTO locations (id, story_id, name, level, parent_id, map_x, map_y, color, is_manual, source_key) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)",
            (loc_id, story_id, name, req.level, req.parent_id, mx, my, req.color or "#38bdf8", source_key),
        )
    return LocationItem(
        id=loc_id,
        story_id=story_id,
        name=name,
        level=req.level,
        parent_id=req.parent_id,
        map_x=mx,
        map_y=my,
        color=req.color or "#38bdf8",
        is_manual=True,
    )


def update_location(
    conn: sqlite3.Connection, story_id: str, location_id: str, req: LocationUpdateRequest
) -> LocationItem:
    _require_story(conn, story_id)
    row = conn.execute(
        "SELECT id, story_id, name, level, parent_id, map_x, map_y, color, source_key "
        "FROM locations WHERE id = ? AND story_id = ?",
        (location_id, story_id),
    ).fetchone()
    if row is None:
        raise LookupError("Không tìm thấy địa điểm trong truyện này.")
    cur: dict[str, Any] = dict(row)

    name = req.name.strip() if req.name is not None else str(cur["name"])
    if not name:
        raise ValueError("Tên địa điểm không được để trống.")
    level = req.level if req.level is not None else str(cur["level"])
    if level not in ALLOWED_LEVELS:
        raise ValueError("Cấp bậc địa điểm không hợp lệ.")
    if "parent_id" in req.model_fields_set:
        parent_id = req.parent_id or None
    else:
        parent_id = cur["parent_id"]
    if parent_id == location_id:
        raise ValueError("Địa điểm không thể tự làm cha của chính mình.")
    mx = _clamp_coord(req.map_x) if req.map_x is not None else float(cur["map_x"])
    my = _clamp_coord(req.map_y) if req.map_y is not None else float(cur["map_y"])
    color = req.color if req.color is not None else str(cur["color"])
    source_key = str(cur.get("source_key") or "").strip().lower() or str(cur["name"]).strip().lower()

    with conn:
        _push_undo_snapshot(conn, story_id, f"Sửa địa điểm {name}")
        conn.execute(
            "UPDATE locations SET name = ?, level = ?, parent_id = ?, map_x = ?, map_y = ?, color = ?, is_manual = 1, source_key = ? "
            "WHERE id = ? AND story_id = ?",
            (name, level, parent_id, mx, my, color, source_key, location_id, story_id),
        )
    return LocationItem(
        id=location_id,
        story_id=story_id,
        name=name,
        level=level,
        parent_id=str(parent_id) if parent_id else None,
        map_x=mx,
        map_y=my,
        color=color,
        is_manual=True,
    )


def delete_location(conn: sqlite3.Connection, story_id: str, location_id: str) -> None:
    _require_story(conn, story_id)
    row = conn.execute(
        "SELECT id, name, source_key FROM locations WHERE id = ? AND story_id = ?",
        (location_id, story_id),
    ).fetchone()
    if row is None:
        raise LookupError("Không tìm thấy địa điểm trong truyện này.")
    loc_name = str(row["name"]).strip()
    keys_to_lock = {loc_name.lower()}
    skey = str(row["source_key"] or "").strip().lower()
    if skey:
        keys_to_lock.add(skey)

    with conn:
        _push_undo_snapshot(conn, story_id, f"Xóa địa điểm {loc_name}")
        conn.execute(
            "UPDATE locations SET parent_id = NULL WHERE story_id = ? AND parent_id = ?",
            (story_id, location_id),
        )
        for lock_key in keys_to_lock:
            conn.execute(
                """
                INSERT OR IGNORE INTO timeline_manual_locks (id, story_id, lock_kind, target_key, chapter_number)
                VALUES (?, ?, 'location_deleted', ?, 0)
                """,
                (f"tlock-{uuid.uuid4().hex[:10]}", story_id, lock_key),
            )
        conn.execute("DELETE FROM locations WHERE id = ? AND story_id = ?", (location_id, story_id))


def update_character_profile(
    conn: sqlite3.Connection, story_id: str, character_id: str, req: CharacterProfileUpdateRequest
) -> None:
    _require_story(conn, story_id)
    row = conn.execute(
        "SELECT id, primary_name, faction, life_status, avatar_url FROM entities "
        "WHERE id = ? AND story_id = ? AND kind = 'character'",
        (character_id, story_id),
    ).fetchone()
    if row is None:
        raise LookupError("Không tìm thấy nhân vật trong truyện này.")
    cur: dict[str, Any] = dict(row)
    faction = req.faction.strip() if req.faction is not None else str(cur["faction"])
    life_status = req.life_status if req.life_status is not None else str(cur["life_status"])
    if life_status not in ALLOWED_LIFE_STATUSES:
        raise ValueError("Trạng thái nhân vật không hợp lệ.")
    avatar_url = req.avatar_url.strip() if req.avatar_url is not None else str(cur["avatar_url"])
    with conn:
        _push_undo_snapshot(conn, story_id, f"Chỉnh hồ sơ {cur['primary_name']}")
        conn.execute(
            "UPDATE entities SET faction = ?, life_status = ?, avatar_url = ? "
            "WHERE id = ? AND story_id = ?",
            (faction, life_status, avatar_url, character_id, story_id),
        )


def _resolve_manual_evidence_id(
    conn: sqlite3.Connection, story_id: str, chapter_number: int
) -> str | None:
    chap_row = conn.execute(
        "SELECT id FROM chapters WHERE story_id = ? AND number = ? LIMIT 1",
        (story_id, chapter_number),
    ).fetchone()
    if chap_row is None:
        chap_row = conn.execute(
            "SELECT id FROM chapters WHERE story_id = ? ORDER BY number ASC LIMIT 1",
            (story_id,),
        ).fetchone()
    if chap_row is None:
        return None
    ev_id = f"ev-{uuid.uuid4().hex[:10]}"
    conn.execute(
        "INSERT INTO evidences (id, story_id, chapter_id, paragraph_id, quote_text, status) "
        "VALUES (?, ?, ?, NULL, '', 'manual')",
        (ev_id, story_id, str(chap_row["id"])),
    )
    return ev_id


def set_character_placement(
    conn: sqlite3.Connection, story_id: str, req: TimelineCharacterPlacementRequest
) -> TimelineResponse:
    _require_story(conn, story_id)
    if req.chapter_number < 1:
        raise ValueError("Số chương không hợp lệ.")
    char_row = conn.execute(
        "SELECT id, primary_name FROM entities WHERE id = ? AND story_id = ? AND kind = 'character'",
        (req.character_id, story_id),
    ).fetchone()
    if char_row is None:
        raise ValueError("Nhân vật không thuộc truyện này.")

    loc_name = ""
    if req.location_id is not None:
        loc_row = conn.execute(
            "SELECT id, name FROM locations WHERE id = ? AND story_id = ?",
            (req.location_id, story_id),
        ).fetchone()
        if loc_row is None:
            raise ValueError("Địa điểm không thuộc truyện này.")
        loc_name = str(loc_row["name"])

    char_name = str(char_row["primary_name"])
    action_label = (
        f"Đặt {char_name} tại {loc_name} (Ch.{req.chapter_number})"
        if req.location_id
        else f"Đưa {char_name} ra Chưa rõ ở đâu (Ch.{req.chapter_number})"
    )

    with conn:
        _push_undo_snapshot(conn, story_id, action_label)
        conn.execute(
            """
            INSERT OR IGNORE INTO timeline_manual_locks (id, story_id, lock_kind, target_key, chapter_number)
            VALUES (?, ?, 'char_chapter_override', ?, ?)
            """,
            (f"tlock-{uuid.uuid4().hex[:10]}", story_id, req.character_id, req.chapter_number),
        )
        # Chỉ xóa bản ghi thủ công hoặc chưa có bằng chứng; giữ nguyên mốc tự động có evidence_id.
        conn.execute(
            """
            DELETE FROM character_locations
            WHERE story_id = ?
              AND character_id = ?
              AND from_chapter = ?
              AND (COALESCE(is_manual, 0) = 1 OR evidence_id IS NULL OR TRIM(evidence_id) = '')
            """,
            (story_id, req.character_id, req.chapter_number),
        )
        if req.location_id is None:
            conn.execute(
                """
                UPDATE character_locations
                SET to_chapter = ?
                WHERE story_id = ?
                  AND character_id = ?
                  AND from_chapter < ?
                  AND (to_chapter IS NULL OR to_chapter >= ?)
                """,
                (req.chapter_number - 1, story_id, req.character_id, req.chapter_number, req.chapter_number),
            )
        else:
            ev_id = _resolve_manual_evidence_id(conn, story_id, req.chapter_number)
            entry_id = f"cloc-{uuid.uuid4().hex[:10]}"
            conn.execute(
                "INSERT INTO character_locations "
                "(id, story_id, character_id, location_id, from_chapter, to_chapter, certainty, review_status, evidence_id, is_manual) "
                "VALUES (?, ?, ?, ?, ?, NULL, 'confirmed', 'approved', ?, 1)",
                (entry_id, story_id, req.character_id, req.location_id, req.chapter_number, ev_id),
            )
    return get_timeline(conn, story_id, chapter=req.chapter_number)


def undo_timeline_action(
    conn: sqlite3.Connection, story_id: str, chapter: int | None = None
) -> TimelineResponse:
    _require_story(conn, story_id)
    row = conn.execute(
        "SELECT id, snapshot_json FROM timeline_undo_history WHERE story_id = ? ORDER BY rowid DESC LIMIT 1",
        (story_id,),
    ).fetchone()
    if row is None:
        raise ValueError("Không còn thao tác nào để hoàn tác.")

    snap = json.loads(str(row["snapshot_json"]))
    with conn:
        for ev in snap.get("evidences", []):
            conn.execute(
                """
                INSERT OR IGNORE INTO evidences (id, story_id, chapter_id, paragraph_id, quote_text, status, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ev["id"],
                    story_id,
                    ev["chapter_id"],
                    ev.get("paragraph_id"),
                    ev.get("quote_text", ""),
                    ev.get("status", "valid"),
                    ev.get("updated_at", ""),
                ),
            )
        conn.execute("DELETE FROM character_locations WHERE story_id = ?", (story_id,))
        conn.execute("DELETE FROM locations WHERE story_id = ?", (story_id,))
        conn.execute("DELETE FROM timeline_manual_locks WHERE story_id = ?", (story_id,))

        for loc in snap.get("locations", []):
            conn.execute(
                """
                INSERT INTO locations (id, story_id, name, level, parent_id, map_x, map_y, color, is_manual, source_key)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    loc["id"],
                    story_id,
                    loc["name"],
                    loc["level"],
                    loc.get("parent_id"),
                    loc["map_x"],
                    loc["map_y"],
                    loc.get("color", "#38bdf8"),
                    int(loc.get("is_manual", 0)),
                    loc.get("source_key", ""),
                ),
            )
        for cl in snap.get("character_locations", []):
            conn.execute(
                """
                INSERT INTO character_locations (
                    id, story_id, character_id, location_id, from_chapter, to_chapter,
                    certainty, review_status, evidence_id, is_manual, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cl["id"],
                    story_id,
                    cl["character_id"],
                    cl["location_id"],
                    cl["from_chapter"],
                    cl.get("to_chapter"),
                    cl.get("certainty", "confirmed"),
                    cl.get("review_status", "approved"),
                    cl.get("evidence_id"),
                    int(cl.get("is_manual", 0)),
                    cl.get("created_at", ""),
                ),
            )
        for lock in snap.get("timeline_manual_locks", []):
            conn.execute(
                """
                INSERT INTO timeline_manual_locks (id, story_id, lock_kind, target_key, chapter_number, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    lock["id"],
                    story_id,
                    lock["lock_kind"],
                    lock["target_key"],
                    int(lock.get("chapter_number", 0)),
                    lock.get("created_at", ""),
                ),
            )
        for prof in snap.get("character_profiles", []):
            conn.execute(
                "UPDATE entities SET faction = ?, life_status = ?, avatar_url = ? WHERE id = ? AND story_id = ?",
                (prof.get("faction", ""), prof.get("life_status", "alive"), prof.get("avatar_url", ""), prof["id"], story_id),
            )
        conn.execute("DELETE FROM timeline_undo_history WHERE id = ?", (str(row["id"]),))

    return get_timeline(conn, story_id, chapter=chapter)


def create_character_location(
    conn: sqlite3.Connection, story_id: str, req: CharacterLocationCreateRequest
) -> CharacterLocationEntry:
    _require_story(conn, story_id)
    char_row = conn.execute(
        "SELECT id FROM entities WHERE id = ? AND story_id = ? AND kind = 'character'",
        (req.character_id, story_id),
    ).fetchone()
    if char_row is None:
        raise ValueError("Nhân vật không thuộc truyện này.")

    loc_row = conn.execute(
        "SELECT id, name FROM locations WHERE id = ? AND story_id = ?",
        (req.location_id, story_id),
    ).fetchone()
    if loc_row is None:
        raise ValueError("Địa điểm không thuộc truyện này.")
    loc_data: dict[str, Any] = dict(loc_row)

    para_row = conn.execute(
        "SELECT p.id, p.content, c.id AS chapter_id, c.number AS chapter_number "
        "FROM paragraphs p JOIN chapters c ON c.id = p.chapter_id "
        "WHERE p.id = ? AND p.chapter_id = ? AND p.story_id = ? AND c.story_id = ?",
        (req.paragraph_id, req.chapter_id, story_id, story_id),
    ).fetchone()
    if para_row is None:
        raise ValueError("Đoạn văn hoặc chương không thuộc truyện này.")
    para_data: dict[str, Any] = dict(para_row)

    quote = req.quote_text.strip()
    norm_quote = normalize_for_match(quote)
    if not norm_quote or norm_quote not in normalize_for_match(str(para_data["content"])):
        raise ValueError("Câu gốc bằng chứng không khớp với đoạn văn đã chọn.")

    certainty = "uncertain" if req.certainty == "uncertain" else "confirmed"
    review_status = "pending" if certainty == "uncertain" else "approved"
    evidence_id = f"ev-{uuid.uuid4().hex[:10]}"
    entry_id = f"cloc-{uuid.uuid4().hex[:10]}"

    with conn:
        _push_undo_snapshot(conn, story_id, "Ghi vị trí nhân vật")
        conn.execute(
            """
            INSERT OR IGNORE INTO timeline_manual_locks (id, story_id, lock_kind, target_key, chapter_number)
            VALUES (?, ?, 'char_chapter_override', ?, ?)
            """,
            (f"tlock-{uuid.uuid4().hex[:10]}", story_id, req.character_id, req.from_chapter),
        )
        conn.execute(
            "INSERT INTO evidences (id, story_id, chapter_id, paragraph_id, quote_text, status) "
            "VALUES (?, ?, ?, ?, ?, 'valid')",
            (evidence_id, story_id, req.chapter_id, req.paragraph_id, quote),
        )
        conn.execute(
            "INSERT INTO character_locations "
            "(id, story_id, character_id, location_id, from_chapter, to_chapter, certainty, review_status, evidence_id, is_manual) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)",
            (
                entry_id,
                story_id,
                req.character_id,
                req.location_id,
                req.from_chapter,
                req.to_chapter,
                certainty,
                review_status,
                evidence_id,
            ),
        )

    return CharacterLocationEntry(
        id=entry_id,
        story_id=story_id,
        character_id=req.character_id,
        location_id=req.location_id,
        location_name=str(loc_data["name"]),
        from_chapter=req.from_chapter,
        to_chapter=req.to_chapter,
        certainty=certainty,
        review_status=review_status,
        chapter_id=req.chapter_id,
        chapter_number=int(para_data["chapter_number"]),
        paragraph_id=req.paragraph_id,
        quote_text=quote,
    )


def review_character_location(
    conn: sqlite3.Connection, story_id: str, entry_id: str, decision: str
) -> None:
    _require_story(conn, story_id)
    if decision not in {"approved", "rejected"}:
        raise ValueError("Quyết định duyệt không hợp lệ.")
    row = conn.execute(
        "SELECT id FROM character_locations WHERE id = ? AND story_id = ?",
        (entry_id, story_id),
    ).fetchone()
    if row is None:
        raise LookupError("Không tìm thấy mốc vị trí trong truyện này.")
    with conn:
        conn.execute(
            "UPDATE character_locations SET review_status = ? WHERE id = ? AND story_id = ?",
            (decision, entry_id, story_id),
        )


def get_timeline(
    conn: sqlite3.Connection,
    story_id: str,
    chapter: int | None = None,
    arc_id: str | None = None,
    faction: str = "",
    status: str = "",
    q: str = "",
) -> TimelineResponse:
    _require_story(conn, story_id)
    _sync_scene_locations_from_story(conn, story_id)
    arcs = list_arcs(conn, story_id)
    locations = list_locations(conn, story_id)

    chap_bounds = conn.execute(
        "SELECT COALESCE(MIN(number), 1) AS min_c, COALESCE(MAX(number), 1) AS max_c "
        "FROM chapters WHERE story_id = ?",
        (story_id,),
    ).fetchone()
    bounds: dict[str, Any] = dict(chap_bounds) if chap_bounds else {"min_c": 1, "max_c": 1}
    min_chapter = int(bounds["min_c"])
    max_chapter = max(min_chapter, int(bounds["max_c"]))

    selected_arc: StoryArcItem | None = None
    if arc_id:
        selected_arc = next((a for a in arcs if a.id == arc_id), None)
    if selected_arc is None and arcs:
        selected_arc = next((a for a in arcs if a.is_current), arcs[-1])

    if chapter is not None:
        selected_chapter = max(min_chapter, min(max_chapter, int(chapter)))
    elif selected_arc is not None:
        target = selected_arc.end_chapter if selected_arc.end_chapter is not None else max_chapter
        selected_chapter = max(min_chapter, min(max_chapter, int(target)))
    else:
        selected_chapter = max_chapter

    char_rows = conn.execute(
        "SELECT id, primary_name, faction, life_status, avatar_url "
        "FROM entities WHERE story_id = ? AND kind = 'character' ORDER BY primary_name ASC",
        (story_id,),
    ).fetchall()

    factions_set: set[str] = set()
    alias_rows = conn.execute(
        "SELECT entity_id, alias_name FROM entity_aliases WHERE story_id = ?",
        (story_id,),
    ).fetchall()
    aliases_by_char: dict[str, list[str]] = {}
    for row in alias_rows:
        adata: dict[str, Any] = dict(row)
        aliases_by_char.setdefault(str(adata["entity_id"]), []).append(str(adata["alias_name"]))

    clue_rows = conn.execute(
        "SELECT content, status FROM clues WHERE story_id = ?",
        (story_id,),
    ).fetchall()
    clues_list: list[tuple[str, str]] = []
    for row in clue_rows:
        cdata: dict[str, Any] = dict(row)
        clues_list.append((str(cdata["content"]), str(cdata["status"])))

    search_lower = q.strip().lower()
    faction_filter = faction.strip()
    status_filter = status.strip()

    characters: list[TimelineCharacterItem] = []
    for row in char_rows:
        cdata_row: dict[str, Any] = dict(row)
        char_id = str(cdata_row["id"])
        primary_name = str(cdata_row["primary_name"])
        if is_compound_character_name(primary_name):
            continue
        char_faction = str(cdata_row["faction"])
        life_status = str(cdata_row["life_status"]) or "alive"
        avatar_url = str(cdata_row["avatar_url"])
        aliases = aliases_by_char.get(char_id, [])
        if char_faction:
            factions_set.add(char_faction)

        if faction_filter and char_faction != faction_filter:
            continue
        if status_filter and life_status != status_filter:
            continue
        if search_lower:
            haystack = " ".join([primary_name, *aliases]).lower()
            if search_lower not in haystack:
                continue

        loc_rows = conn.execute(
            "SELECT cl.location_id, l.name AS location_name, cl.from_chapter, cl.to_chapter, "
            "cl.certainty, cl.is_manual, e.chapter_id, c.number AS chapter_number, e.paragraph_id, e.quote_text "
            "FROM character_locations cl "
            "JOIN locations l ON l.id = cl.location_id "
            "LEFT JOIN evidences e ON e.id = cl.evidence_id "
            "LEFT JOIN chapters c ON c.id = e.chapter_id "
            "WHERE cl.story_id = ? AND cl.character_id = ? AND cl.review_status = 'approved' "
            "AND cl.from_chapter <= ? AND (cl.to_chapter IS NULL OR cl.to_chapter >= ?) "
            "ORDER BY cl.from_chapter DESC, cl.is_manual DESC, cl.created_at DESC",
            (story_id, char_id, selected_chapter, selected_chapter),
        ).fetchall()

        current_loc: dict[str, Any] | None = dict(loc_rows[0]) if loc_rows else None
        if current_loc is not None and not bool(current_loc.get("is_manual", 0)):
            has_override_lock = conn.execute(
                "SELECT 1 FROM timeline_manual_locks "
                "WHERE story_id = ? AND lock_kind = 'char_chapter_override' "
                "AND target_key = ? AND chapter_number = ?",
                (story_id, char_id, selected_chapter),
            ).fetchone()
            if has_override_lock is not None:
                current_loc = None
        prev_loc: dict[str, Any] | None = None
        if current_loc is not None:
            prev_rows = conn.execute(
                "SELECT cl.location_id, l.name AS location_name "
                "FROM character_locations cl "
                "JOIN locations l ON l.id = cl.location_id "
                "WHERE cl.story_id = ? AND cl.character_id = ? AND cl.review_status = 'approved' "
                "AND cl.from_chapter < ? AND cl.location_id != ? "
                "ORDER BY cl.from_chapter DESC, cl.created_at DESC LIMIT 1",
                (story_id, char_id, int(current_loc["from_chapter"]), str(current_loc["location_id"])),
            ).fetchall()
            if prev_rows:
                prev_loc = dict(prev_rows[0])

        trail_rows = conn.execute(
            "SELECT cl.location_id FROM character_locations cl "
            "WHERE cl.story_id = ? AND cl.character_id = ? AND cl.review_status = 'approved' AND cl.from_chapter <= ? "
            "ORDER BY cl.from_chapter ASC, cl.created_at ASC",
            (story_id, char_id, selected_chapter),
        ).fetchall()
        trail_ids: list[str] = []
        for tr in trail_rows:
            lid = str(dict(tr)["location_id"])
            if not trail_ids or trail_ids[-1] != lid:
                trail_ids.append(lid)

        know_rows = conn.execute(
            "SELECT knowledge_content FROM character_knowledge "
            "WHERE story_id = ? AND character_id = ? AND known_from_chapter <= ? "
            "ORDER BY known_from_chapter ASC",
            (story_id, char_id, selected_chapter),
        ).fetchall()
        known_facts = [str(dict(k)["knowledge_content"]) for k in know_rows]

        name_tokens = [primary_name.lower(), *(a.lower() for a in aliases)]
        related_clues = [
            f"{c_content} ({'đã trả' if c_status == 'resolved' else 'chưa trả'})"
            for c_content, c_status in clues_list
            if any(tok in c_content.lower() for tok in name_tokens)
        ]

        characters.append(
            TimelineCharacterItem(
                character_id=char_id,
                primary_name=primary_name,
                aliases=aliases,
                faction=char_faction,
                life_status=life_status,
                avatar_url=avatar_url,
                current_location_id=str(current_loc["location_id"]) if current_loc else None,
                current_location_name=str(current_loc["location_name"]) if current_loc else None,
                from_chapter=int(current_loc["from_chapter"]) if current_loc else None,
                certainty=str(current_loc["certainty"]) if current_loc else None,
                chapter_id=str(current_loc["chapter_id"]) if current_loc and current_loc.get("chapter_id") else None,
                chapter_number=int(current_loc["chapter_number"]) if current_loc and current_loc.get("chapter_number") is not None else None,
                paragraph_id=str(current_loc["paragraph_id"]) if current_loc and current_loc.get("paragraph_id") else None,
                quote_text=str(current_loc.get("quote_text") or "") if current_loc else "",
                previous_location_id=str(prev_loc["location_id"]) if prev_loc else None,
                previous_location_name=str(prev_loc["location_name"]) if prev_loc else None,
                trail_location_ids=trail_ids,
                known_facts=known_facts,
                related_clues=related_clues,
                is_manual=bool(current_loc.get("is_manual", 0)) if current_loc else False,
            )
        )

    pending_rows = conn.execute(
        "SELECT cl.id, cl.story_id, cl.character_id, cl.location_id, l.name AS location_name, "
        "cl.from_chapter, cl.to_chapter, cl.certainty, cl.review_status, "
        "e.chapter_id, c.number AS chapter_number, e.paragraph_id, e.quote_text "
        "FROM character_locations cl "
        "JOIN locations l ON l.id = cl.location_id "
        "JOIN evidences e ON e.id = cl.evidence_id "
        "JOIN chapters c ON c.id = e.chapter_id "
        "WHERE cl.story_id = ? AND cl.review_status = 'pending' "
        "ORDER BY cl.from_chapter ASC",
        (story_id,),
    ).fetchall()
    pending_locations: list[CharacterLocationEntry] = []
    for row in pending_rows:
        pdata: dict[str, Any] = dict(row)
        pending_locations.append(
            CharacterLocationEntry(
                id=str(pdata["id"]),
                story_id=str(pdata["story_id"]),
                character_id=str(pdata["character_id"]),
                location_id=str(pdata["location_id"]),
                location_name=str(pdata["location_name"]),
                from_chapter=int(pdata["from_chapter"]),
                to_chapter=int(pdata["to_chapter"]) if pdata["to_chapter"] is not None else None,
                certainty=str(pdata["certainty"]),
                review_status=str(pdata["review_status"]),
                chapter_id=str(pdata["chapter_id"]),
                chapter_number=int(pdata["chapter_number"]),
                paragraph_id=str(pdata["paragraph_id"]) if pdata["paragraph_id"] else None,
                quote_text=str(pdata["quote_text"]),
            )
        )

    arc_summary: ArcSummary | None = None
    if selected_arc is not None:
        arc_start = selected_arc.start_chapter
        arc_end = selected_arc.end_chapter if selected_arc.end_chapter is not None else max_chapter
        move_rows = conn.execute(
            "SELECT cl.character_id, e.primary_name AS character_name, l.name AS location_name, "
            "cl.from_chapter, cl.to_chapter "
            "FROM character_locations cl "
            "JOIN entities e ON e.id = cl.character_id "
            "JOIN locations l ON l.id = cl.location_id "
            "WHERE cl.story_id = ? AND cl.review_status = 'approved'",
            (story_id,),
        ).fetchall()
        entered: list[ArcMovementItem] = []
        left: list[ArcMovementItem] = []
        active_char_ids: set[str] = set()
        for mrow in move_rows:
            mdata: dict[str, Any] = dict(mrow)
            cid = str(mdata["character_id"])
            cname = str(mdata["character_name"])
            lname = str(mdata["location_name"])
            fc = int(mdata["from_chapter"])
            tc = int(mdata["to_chapter"]) if mdata["to_chapter"] is not None else None
            if arc_start <= fc <= arc_end:
                entered.append(
                    ArcMovementItem(character_id=cid, character_name=cname, location_name=lname, chapter_number=fc)
                )
            if tc is not None and arc_start <= tc <= arc_end:
                left.append(
                    ArcMovementItem(character_id=cid, character_name=cname, location_name=lname, chapter_number=tc)
                )
            if fc <= arc_end and (tc is None or tc >= arc_start):
                active_char_ids.add(cid)
        absent_characters = [
            c.primary_name for c in characters if c.character_id not in active_char_ids
        ]
        arc_summary = ArcSummary(
            arc_name=selected_arc.name,
            start_chapter=arc_start,
            end_chapter=arc_end,
            entered=entered,
            left=left,
            absent_characters=absent_characters,
        )

    undo_rows = conn.execute(
        "SELECT action_label FROM timeline_undo_history WHERE story_id = ? ORDER BY rowid DESC",
        (story_id,),
    ).fetchall()
    undo_count = len(undo_rows)
    last_undo_label = str(undo_rows[0]["action_label"]) if undo_rows else ""

    return TimelineResponse(
        story_id=story_id,
        arcs=arcs,
        selected_arc_id=selected_arc.id if selected_arc else None,
        selected_chapter=selected_chapter,
        min_chapter=min_chapter,
        max_chapter=max_chapter,
        factions=sorted(factions_set),
        locations=locations,
        characters=characters,
        pending_locations=pending_locations,
        arc_summary=arc_summary,
        can_undo=undo_count > 0,
        undo_count=undo_count,
        last_undo_label=last_undo_label,
    )


ALLOWED_AVATAR_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
MAX_AVATAR_BYTES = 2 * 1024 * 1024
SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


def _avatar_dir(db_path: Path | str | None) -> Path:
    base = Path(db_path).resolve().parent if db_path else Path(__file__).resolve().parents[2] / "private-data"
    return base / "avatars"


def save_character_avatar(
    conn: sqlite3.Connection,
    db_path: Path | str | None,
    story_id: str,
    character_id: str,
    filename: str,
    content: bytes,
) -> str:
    _require_story(conn, story_id)
    if not SAFE_ID_RE.match(story_id) or not SAFE_ID_RE.match(character_id):
        raise ValueError("Mã truyện hoặc nhân vật không hợp lệ.")
    row = conn.execute(
        "SELECT id FROM entities WHERE id = ? AND story_id = ? AND kind = 'character'",
        (character_id, story_id),
    ).fetchone()
    if row is None:
        raise LookupError("Không tìm thấy nhân vật trong truyện này.")
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_AVATAR_EXTS:
        raise ValueError("Chỉ hỗ trợ ảnh PNG, JPG hoặc WEBP.")
    if not content or len(content) > MAX_AVATAR_BYTES:
        raise ValueError("Ảnh phải nhỏ hơn 2 MB và không được rỗng.")

    target_dir = _avatar_dir(db_path) / story_id
    target_dir.mkdir(parents=True, exist_ok=True)
    for old_ext in ALLOWED_AVATAR_EXTS:
        old_file = target_dir / f"{character_id}{old_ext}"
        if old_file.exists():
            old_file.unlink()
    target_file = target_dir / f"{character_id}{ext}"
    target_file.write_bytes(content)

    avatar_url = f"/api/stories/{story_id}/characters/{character_id}/avatar"
    with conn:
        conn.execute(
            "UPDATE entities SET avatar_url = ? WHERE id = ? AND story_id = ?",
            (avatar_url, character_id, story_id),
        )
    return avatar_url


def get_character_avatar_path(
    conn: sqlite3.Connection,
    db_path: Path | str | None,
    story_id: str,
    character_id: str,
) -> Path:
    _require_story(conn, story_id)
    if not SAFE_ID_RE.match(story_id) or not SAFE_ID_RE.match(character_id):
        raise ValueError("Mã truyện hoặc nhân vật không hợp lệ.")
    target_dir = _avatar_dir(db_path) / story_id
    for ext in ALLOWED_AVATAR_EXTS:
        candidate = target_dir / f"{character_id}{ext}"
        if candidate.is_file():
            return candidate
    raise LookupError("Nhân vật chưa có ảnh đại diện.")


def seed_demo_timeline(conn: sqlite3.Connection) -> None:
    """Nạp dữ liệu dòng thời gian mẫu (2 phần truyện, địa điểm phân cấp, bằng chứng)."""
    with conn:
        arcs = [
            ("m1-arc1", "mau-giang-ho", "Phần 1: Đêm mưa giang hồ", 1, 1, 2, 0),
            ("m1-arc2", "mau-giang-ho", "Phần 2: Bí mật mảnh ngọc", 2, 3, 3, 1),
            ("m2-arc1", "mau-pho-co", "Phần 1: Tiếng chuông đêm", 1, 1, 1, 1),
        ]
        for arc_id, sid, name, order, start_c, end_c, is_cur in arcs:
            conn.execute(
                "INSERT OR IGNORE INTO story_arcs "
                "(id, story_id, name, arc_order, start_chapter, end_chapter, is_current) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (arc_id, sid, name, order, start_c, end_c, is_cur),
            )

        locs = [
            ("m1-loc-realm", "mau-giang-ho", "Trung Nguyên", "realm", None, 22.0, 25.0, "#38bdf8"),
            ("m1-loc-inn", "mau-giang-ho", "Quán trọ Thanh Phong", "place", "m1-loc-realm", 36.0, 48.0, "#34d399"),
            ("m1-loc-peak", "mau-giang-ho", "Đỉnh Vân Sơn", "region", "m1-loc-realm", 74.0, 32.0, "#fbbf24"),
            ("m2-loc-old", "mau-pho-co", "Khu Phố Cổ", "region", None, 48.0, 45.0, "#a78bfa"),
        ]
        for loc_id, sid, name, level, parent_id, mx, my, color in locs:
            conn.execute(
                "INSERT OR IGNORE INTO locations (id, story_id, name, level, parent_id, map_x, map_y, color) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (loc_id, sid, name, level, parent_id, mx, my, color),
            )

        conn.execute(
            "UPDATE entities SET faction = 'Thanh Phong', life_status = 'alive' WHERE id = 'm1-e1' AND story_id = 'mau-giang-ho'"
        )
        conn.execute(
            "UPDATE entities SET faction = 'Ẩn Môn', life_status = 'alive' WHERE id = 'm1-e2' AND story_id = 'mau-giang-ho'"
        )

        # Lâm Phong: ch1-2 ở Quán trọ Thanh Phong, ch3 chuyển lên Đỉnh Vân Sơn
        # Tô Mộc: chưa rõ ở ch1, ch2-3 ở Quán trọ Thanh Phong
        demo_moves = [
            ("m1-ev-loc1", "m1-cloc1", "mau-giang-ho", "m1-e1", "m1-loc-inn", 1, 2, "m1-c1", "m1-c1-p1", "Đoạn mở đầu của Chương 1: Đêm mưa."),
            ("m1-ev-loc2", "m1-cloc2", "mau-giang-ho", "m1-e1", "m1-loc-peak", 3, None, "m1-c3", "m1-c3-p1", "Đoạn mở đầu của Chương 3: Mảnh ngọc."),
            ("m1-ev-loc3", "m1-cloc3", "mau-giang-ho", "m1-e2", "m1-loc-inn", 2, None, "m1-c2", "m1-c2-p1", "Đoạn mở đầu của Chương 2: Quán trọ."),
            ("m2-ev-loc1", "m2-cloc1", "mau-pho-co", "m2-e1", "m2-loc-old", 1, None, "m2-c1", "m2-c1-p1", "Đoạn mở đầu của Chương 1: Tiếng chuông đêm."),
        ]
        for ev_id, cloc_id, sid, cid, lid, fc, tc, chap_id, pid, quote in demo_moves:
            conn.execute(
                "INSERT OR IGNORE INTO evidences (id, story_id, chapter_id, paragraph_id, quote_text, status) "
                "VALUES (?, ?, ?, ?, ?, 'valid')",
                (ev_id, sid, chap_id, pid, quote),
            )
            conn.execute(
                "INSERT OR IGNORE INTO character_locations "
                "(id, story_id, character_id, location_id, from_chapter, to_chapter, certainty, review_status, evidence_id) "
                "VALUES (?, ?, ?, ?, ?, ?, 'confirmed', 'approved', ?)",
                (cloc_id, sid, cid, lid, fc, tc, ev_id),
            )


def get_chapter_tree(
    conn: sqlite3.Connection,
    story_id: str,
    q: str = "",
) -> ChapterTreeResponse:
    """Trả về cây chương theo hồi/phần truyện (chương chưa xếp hồi vào nhóm riêng)."""
    _require_story(conn, story_id)
    _sync_explicit_clues_from_facts(conn, story_id)
    arcs = list_arcs(conn, story_id)

    clue_rows = conn.execute(
        "SELECT chapter_id, COUNT(*) AS cnt FROM clues "
        "WHERE story_id = ? AND status = 'pending' AND chapter_id IS NOT NULL GROUP BY chapter_id",
        (story_id,),
    ).fetchall()
    clue_counts = {str(dict(r)["chapter_id"]): int(dict(r)["cnt"]) for r in clue_rows}

    alert_rows = conn.execute(
        "SELECT e.chapter_id, COUNT(DISTINCT ca.id) AS cnt "
        "FROM contradiction_alerts ca JOIN evidences e ON e.id = ca.evidence_a_id "
        "WHERE ca.story_id = ? AND ca.status = 'open' GROUP BY e.chapter_id",
        (story_id,),
    ).fetchall()
    alert_counts = {str(dict(r)["chapter_id"]): int(dict(r)["cnt"]) for r in alert_rows}

    chap_rows = conn.execute(
        "SELECT id, number, title, status FROM chapters WHERE story_id = ? ORDER BY number ASC",
        (story_id,),
    ).fetchall()

    search_lower = q.strip().lower()
    all_items: list[ChapterTreeItem] = []
    for row in chap_rows:
        cdata: dict[str, Any] = dict(row)
        cid = str(cdata["id"])
        num = int(cdata["number"])
        title = normalize_chapter_title(num, str(cdata["title"]))
        if search_lower and search_lower not in title.lower() and search_lower not in str(num):
            continue
        all_items.append(
            ChapterTreeItem(
                id=cid,
                number=num,
                title=title,
                status=str(cdata["status"]),
                pending_clue_count=clue_counts.get(cid, 0),
                alert_count=alert_counts.get(cid, 0),
            )
        )

    groups: list[ChapterTreeGroup] = []
    assigned_ids: set[str] = set()
    for arc in arcs:
        arc_chapters: list[ChapterTreeItem] = []
        for item in all_items:
            if item.id in assigned_ids:
                continue
            in_range = item.number >= arc.start_chapter and (
                arc.end_chapter is None or item.number <= arc.end_chapter
            )
            if in_range:
                arc_chapters.append(item)
                assigned_ids.add(item.id)
        if arc_chapters or not search_lower:
            groups.append(
                ChapterTreeGroup(
                    arc_id=arc.id,
                    name=arc.name,
                    start_chapter=arc.start_chapter,
                    end_chapter=arc.end_chapter,
                    is_current=arc.is_current,
                    chapters=arc_chapters,
                )
            )

    unassigned = [item for item in all_items if item.id not in assigned_ids]
    if unassigned:
        groups.append(
            ChapterTreeGroup(
                arc_id=None,
                name="Chưa xếp hồi",
                start_chapter=unassigned[0].number,
                end_chapter=unassigned[-1].number,
                is_current=False,
                chapters=unassigned,
            )
        )

    return ChapterTreeResponse(
        story_id=story_id,
        total_chapters=len(all_items),
        groups=groups,
    )
