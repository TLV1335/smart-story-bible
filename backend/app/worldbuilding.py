"""Nghiệp vụ mở rộng thế giới P2-A: bộ nhiều tập, trường tự định nghĩa, gia phả/phe phái và lịch riêng."""

from __future__ import annotations

import json
import sqlite3
import uuid
from typing import Any

GENRE_TEMPLATES: dict[str, dict[str, Any]] = {
    "tien-hiep": {
        "key": "tien-hiep",
        "label": "Tiên hiệp / Huyền huyễn",
        "fields": [
            {"target_type": "character", "field_key": "cultivation_realm", "field_label": "Cảnh giới tu vi", "field_type": "text", "options": []},
            {"target_type": "character", "field_key": "spiritual_root", "field_label": "Linh căn / Thể chất", "field_type": "text", "options": []},
            {"target_type": "item", "field_key": "artifact_grade", "field_label": "Phẩm cấp pháp bảo", "field_type": "select", "options": ["Phàm khí", "Linh khí", "Bảo khí", "Đạo khí", "Tiên khí"]},
            {"target_type": "faction", "field_key": "sect_alignment", "field_label": "Lập trường tông môn", "field_type": "select", "options": ["Chính đạo", "Ma đạo", "Trung lập"]},
        ],
    },
    "trinh-tham": {
        "key": "trinh-tham",
        "label": "Trinh thám / Hình sự",
        "fields": [
            {"target_type": "character", "field_key": "motive", "field_label": "Động cơ tiềm ẩn", "field_type": "text", "options": []},
            {"target_type": "character", "field_key": "alibi", "field_label": "Chứng cứ ngoại phạm", "field_type": "text", "options": []},
            {"target_type": "item", "field_key": "forensic_status", "field_label": "Tình trạng vật chứng", "field_type": "select", "options": ["Chưa giám định", "Đã thu giữ", "Bị hủy hoại"]},
            {"target_type": "location", "field_key": "scene_access", "field_label": "Mức độ tiếp cận hiện trường", "field_type": "text", "options": []},
        ],
    },
    "doi-thuong": {
        "key": "doi-thuong",
        "label": "Đời thường / Hiện đại",
        "fields": [
            {"target_type": "character", "field_key": "occupation", "field_label": "Nghề nghiệp", "field_type": "text", "options": []},
            {"target_type": "character", "field_key": "short_goal", "field_label": "Mục tiêu gần", "field_type": "text", "options": []},
            {"target_type": "location", "field_key": "district", "field_label": "Khu vực / Quận", "field_type": "text", "options": []},
        ],
    },
    "gia-tuong": {
        "key": "gia-tuong",
        "label": "Giả tưởng / Thế giới rộng",
        "fields": [
            {"target_type": "character", "field_key": "species", "field_label": "Chủng tộc", "field_type": "text", "options": []},
            {"target_type": "character", "field_key": "magic_affinity", "field_label": "Hệ phép thuật", "field_type": "text", "options": []},
            {"target_type": "faction", "field_key": "governance", "field_label": "Thể chế cai trị", "field_type": "text", "options": []},
            {"target_type": "location", "field_key": "climate_zone", "field_label": "Vùng khí hậu", "field_type": "text", "options": []},
        ],
    },
}

DEFAULT_MONTHS = [
    "Tháng Giêng", "Tháng Hai", "Tháng Ba", "Tháng Tư",
    "Tháng Năm", "Tháng Sáu", "Tháng Bảy", "Tháng Tám",
    "Tháng Chín", "Tháng Mười", "Tháng Một", "Tháng Chạp",
]
DEFAULT_SEASONS = ["Xuân", "Xuân", "Xuân", "Hạ", "Hạ", "Hạ", "Thu", "Thu", "Thu", "Đông", "Đông", "Đông"]
DEFAULT_MOON_PHASES = ["Trăng non", "Trăng lưỡi liềm đầu", "Trăng bán nguyệt đầu", "Trăng tròn", "Trăng khuyết", "Trăng tàn"]

RELATION_KEYWORDS: dict[str, tuple[str, ...]] = {
    "bloodline": ("cha", "bố", "mẹ", "má", "con", "anh", "chị", "em", "phu thê", "vợ", "chồng", "gia tộc", "họ hàng", "huyết thống", "huynh", "đệ", "tỷ", "muội", "ông", "bà", "cháu"),
    "mentorship": ("sư phụ", "đồ đệ", "thầy", "trò", "truyền nhân", "sư huynh", "sư tỷ", "sư đệ", "sư muội", "bái sư", "nhận đệ tử"),
    "alliance": ("đồng minh", "kết nghĩa", "cùng phe", "bảo hộ", "hợp tác", "bằng hữu", "bạn", "hộ vệ", "trung thành"),
    "rivalry": ("kẻ thù", "đối địch", "phản bội", "truy sát", "cừu nhân", "thù", "giao chiến", "hạ độc", "ám sát"),
}


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def list_series(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, title, description, created_at FROM series ORDER BY created_at DESC, title ASC"
    ).fetchall()
    result: list[dict[str, Any]] = []
    for row in rows:
        books = conn.execute(
            """
            SELECT id, title, author, book_order
            FROM stories
            WHERE series_id = ?
            ORDER BY book_order ASC, created_at ASC
            """,
            (row["id"],),
        ).fetchall()
        result.append(
            {
                "id": row["id"],
                "title": row["title"],
                "description": row["description"],
                "created_at": row["created_at"],
                "books": [dict(b) for b in books],
            }
        )
    return result


def create_series(conn: sqlite3.Connection, title: str, description: str = "") -> dict[str, Any]:
    series_id = _new_id("series")
    conn.execute(
        "INSERT INTO series (id, title, description) VALUES (?, ?, ?)",
        (series_id, title.strip(), description.strip()),
    )
    conn.commit()
    return {"id": series_id, "title": title.strip(), "description": description.strip(), "books": []}


def attach_book_to_series(
    conn: sqlite3.Connection,
    series_id: str,
    story_id: str,
    book_order: int = 1,
) -> dict[str, Any] | None:
    series_row = conn.execute("SELECT id FROM series WHERE id = ?", (series_id,)).fetchone()
    story_row = conn.execute("SELECT id, title FROM stories WHERE id = ?", (story_id,)).fetchone()
    if not series_row or not story_row:
        return None
    conn.execute(
        "UPDATE stories SET series_id = ?, book_order = ? WHERE id = ?",
        (series_id, max(1, int(book_order)), story_id),
    )
    conn.commit()
    return {"series_id": series_id, "story_id": story_id, "book_order": max(1, int(book_order)), "title": story_row["title"]}


def get_series_handbook(
    conn: sqlite3.Connection,
    series_id: str,
    story_id: str | None = None,
) -> dict[str, Any] | None:
    series_row = conn.execute(
        "SELECT id, title, description FROM series WHERE id = ?",
        (series_id,),
    ).fetchone()
    if not series_row:
        return None

    books = [
        dict(b)
        for b in conn.execute(
            "SELECT id, title, author, book_order FROM stories WHERE series_id = ? ORDER BY book_order ASC, created_at ASC",
            (series_id,),
        ).fetchall()
    ]
    current_book_order: int | None = None
    if story_id:
        match = next((b for b in books if b["id"] == story_id), None)
        if match:
            current_book_order = int(match["book_order"])

    entities = conn.execute(
        """
        SELECT id, series_id, canonical_name, entity_type, shared_summary, created_at
        FROM series_entities
        WHERE series_id = ?
        ORDER BY canonical_name ASC
        """,
        (series_id,),
    ).fetchall()

    items: list[dict[str, Any]] = []
    for ent in entities:
        state_rows = conn.execute(
            """
            SELECT s.id, s.series_entity_id, s.story_id, s.status_label, s.notes, s.updated_at, st.book_order, st.title AS story_title
            FROM series_entity_states s
            JOIN stories st ON st.id = s.story_id
            WHERE s.series_entity_id = ?
            ORDER BY st.book_order ASC
            """,
            (ent["id"],),
        ).fetchall()
        visible_states = []
        for st_row in state_rows:
            if story_id and current_book_order is not None and int(st_row["book_order"]) > current_book_order:
                # Spoiler guard: never expose states from later books when viewing an earlier book.
                continue
            if story_id and current_book_order is None and st_row["story_id"] != story_id:
                continue
            visible_states.append(dict(st_row))

        items.append(
            {
                "id": ent["id"],
                "series_id": ent["series_id"],
                "canonical_name": ent["canonical_name"],
                "entity_type": ent["entity_type"],
                "shared_summary": ent["shared_summary"],
                "states": visible_states,
            }
        )

    return {
        "series": dict(series_row),
        "books": books,
        "scoped_story_id": story_id or "",
        "entities": items,
    }


def create_series_entity(
    conn: sqlite3.Connection,
    series_id: str,
    canonical_name: str,
    entity_type: str = "character",
    shared_summary: str = "",
) -> dict[str, Any] | None:
    if not conn.execute("SELECT id FROM series WHERE id = ?", (series_id,)).fetchone():
        return None
    ent_id = _new_id("sent")
    conn.execute(
        """
        INSERT INTO series_entities (id, series_id, canonical_name, entity_type, shared_summary)
        VALUES (?, ?, ?, ?, ?)
        """,
        (ent_id, series_id, canonical_name.strip(), entity_type.strip() or "character", shared_summary.strip()),
    )
    conn.commit()
    return {
        "id": ent_id,
        "series_id": series_id,
        "canonical_name": canonical_name.strip(),
        "entity_type": entity_type.strip() or "character",
        "shared_summary": shared_summary.strip(),
        "states": [],
    }


def upsert_series_entity_state(
    conn: sqlite3.Connection,
    series_id: str,
    entity_id: str,
    story_id: str,
    status_label: str,
    notes: str = "",
) -> dict[str, Any] | None:
    ent = conn.execute(
        "SELECT id FROM series_entities WHERE id = ? AND series_id = ?",
        (entity_id, series_id),
    ).fetchone()
    story = conn.execute("SELECT id, title, book_order FROM stories WHERE id = ?", (story_id,)).fetchone()
    if not ent or not story:
        return None
    existing = conn.execute(
        "SELECT id FROM series_entity_states WHERE series_entity_id = ? AND story_id = ?",
        (entity_id, story_id),
    ).fetchone()
    if existing:
        state_id = existing["id"]
        conn.execute(
            """
            UPDATE series_entity_states
            SET status_label = ?, notes = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (status_label.strip(), notes.strip(), state_id),
        )
    else:
        state_id = _new_id("sstate")
        conn.execute(
            """
            INSERT INTO series_entity_states (id, series_entity_id, story_id, status_label, notes)
            VALUES (?, ?, ?, ?, ?)
            """,
            (state_id, entity_id, story_id, status_label.strip(), notes.strip()),
        )
    conn.commit()
    return {
        "id": state_id,
        "series_entity_id": entity_id,
        "story_id": story_id,
        "story_title": story["title"],
        "book_order": story["book_order"],
        "status_label": status_label.strip(),
        "notes": notes.strip(),
    }


def list_genre_templates() -> list[dict[str, Any]]:
    return [
        {"key": tpl["key"], "label": tpl["label"], "field_count": len(tpl["fields"]), "fields": tpl["fields"]}
        for tpl in GENRE_TEMPLATES.values()
    ]


def apply_genre_template(conn: sqlite3.Connection, story_id: str, template_key: str) -> list[dict[str, Any]]:
    tpl = GENRE_TEMPLATES.get(template_key)
    if not tpl:
        return []
    created: list[dict[str, Any]] = []
    for idx, field in enumerate(tpl["fields"], start=1):
        existing = conn.execute(
            """
            SELECT id FROM custom_field_definitions
            WHERE story_id = ? AND target_type = ? AND field_key = ?
            """,
            (story_id, field["target_type"], field["field_key"]),
        ).fetchone()
        if existing:
            continue
        def_id = _new_id("cfdef")
        conn.execute(
            """
            INSERT INTO custom_field_definitions (
                id, story_id, target_type, field_key, field_label, field_type, options_json, template_name, sort_order
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                def_id,
                story_id,
                field["target_type"],
                field["field_key"],
                field["field_label"],
                field["field_type"],
                json.dumps(field["options"], ensure_ascii=False),
                tpl["label"],
                idx,
            ),
        )
        created.append({"id": def_id, **field, "template_name": tpl["label"]})
    conn.commit()
    return created


def list_custom_fields(
    conn: sqlite3.Connection,
    story_id: str,
    target_type: str | None = None,
) -> dict[str, Any]:
    if target_type:
        defs = conn.execute(
            """
            SELECT id, story_id, target_type, field_key, field_label, field_type, options_json, template_name, sort_order
            FROM custom_field_definitions
            WHERE story_id = ? AND target_type = ?
            ORDER BY sort_order ASC, created_at ASC
            """,
            (story_id, target_type),
        ).fetchall()
        vals = conn.execute(
            """
            SELECT id, definition_id, target_type, target_id, value_text, updated_at
            FROM custom_field_values
            WHERE story_id = ? AND target_type = ?
            """,
            (story_id, target_type),
        ).fetchall()
    else:
        defs = conn.execute(
            """
            SELECT id, story_id, target_type, field_key, field_label, field_type, options_json, template_name, sort_order
            FROM custom_field_definitions
            WHERE story_id = ?
            ORDER BY target_type ASC, sort_order ASC, created_at ASC
            """,
            (story_id,),
        ).fetchall()
        vals = conn.execute(
            """
            SELECT id, definition_id, target_type, target_id, value_text, updated_at
            FROM custom_field_values
            WHERE story_id = ?
            """,
            (story_id,),
        ).fetchall()

    definitions = []
    for d in defs:
        item = dict(d)
        try:
            item["options"] = json.loads(item.pop("options_json", "[]"))
        except json.JSONDecodeError:
            item["options"] = []
        definitions.append(item)

    return {
        "definitions": definitions,
        "values": [dict(v) for v in vals],
    }


def create_custom_field(
    conn: sqlite3.Connection,
    story_id: str,
    target_type: str,
    field_label: str,
    field_type: str = "text",
    options: list[str] | None = None,
) -> dict[str, Any]:
    def_id = _new_id("cfdef")
    raw_key = "".join(ch if ch.isalnum() else "_" for ch in field_label.strip().lower()).strip("_")
    field_key = f"{raw_key or 'truong'}_{uuid.uuid4().hex[:4]}"
    clean_options = [opt.strip() for opt in (options or []) if opt.strip()]
    conn.execute(
        """
        INSERT INTO custom_field_definitions (
            id, story_id, target_type, field_key, field_label, field_type, options_json, template_name, sort_order
        ) VALUES (?, ?, ?, ?, ?, ?, ?, '', 99)
        """,
        (
            def_id,
            story_id,
            target_type.strip() or "character",
            field_key,
            field_label.strip(),
            field_type.strip() or "text",
            json.dumps(clean_options, ensure_ascii=False),
        ),
    )
    conn.commit()
    return {
        "id": def_id,
        "story_id": story_id,
        "target_type": target_type.strip() or "character",
        "field_key": field_key,
        "field_label": field_label.strip(),
        "field_type": field_type.strip() or "text",
        "options": clean_options,
        "template_name": "",
        "sort_order": 99,
    }


def delete_custom_field(conn: sqlite3.Connection, story_id: str, field_id: str) -> bool:
    cur = conn.execute(
        "DELETE FROM custom_field_definitions WHERE id = ? AND story_id = ?",
        (field_id, story_id),
    )
    conn.commit()
    return cur.rowcount > 0


def set_custom_field_value(
    conn: sqlite3.Connection,
    story_id: str,
    definition_id: str,
    target_type: str,
    target_id: str,
    value_text: str,
) -> dict[str, Any] | None:
    definition = conn.execute(
        "SELECT id FROM custom_field_definitions WHERE id = ? AND story_id = ?",
        (definition_id, story_id),
    ).fetchone()
    if not definition:
        return None
    existing = conn.execute(
        "SELECT id FROM custom_field_values WHERE definition_id = ? AND target_id = ?",
        (definition_id, target_id),
    ).fetchone()
    if existing:
        val_id = existing["id"]
        conn.execute(
            "UPDATE custom_field_values SET value_text = ?, updated_at = datetime('now') WHERE id = ?",
            (value_text, val_id),
        )
    else:
        val_id = _new_id("cfval")
        conn.execute(
            """
            INSERT INTO custom_field_values (id, story_id, definition_id, target_type, target_id, value_text)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (val_id, story_id, definition_id, target_type, target_id, value_text),
        )
    conn.commit()
    return {
        "id": val_id,
        "definition_id": definition_id,
        "target_type": target_type,
        "target_id": target_id,
        "value_text": value_text,
    }


def _classify_relation_category(text: str) -> str:
    lowered = text.lower()
    for category, keywords in RELATION_KEYWORDS.items():
        if any(kw in lowered for kw in keywords):
            return category
    return "alliance"


def build_family_faction_graph(
    conn: sqlite3.Connection,
    story_id: str,
    category: str | None = None,
) -> dict[str, Any]:
    entities = conn.execute(
        """
        SELECT id, primary_name, kind, faction, life_status
        FROM entities
        WHERE story_id = ?
        ORDER BY primary_name ASC
        """,
        (story_id,),
    ).fetchall()
    nodes = [
        {
            "id": e["id"],
            "name": e["primary_name"],
            "kind": e["kind"],
            "faction": e["faction"] or "Chưa phân phe",
            "life_status": e["life_status"] or "alive",
        }
        for e in entities
    ]
    by_name = {e["primary_name"].lower(): e["id"] for e in entities}

    edges: list[dict[str, Any]] = []
    seen_pairs: set[tuple[str, str, str, str]] = set()

    explicit_rows = conn.execute(
        """
        SELECT id, source_id, target_id, relation_category, relation_label, evidence_quote
        FROM character_relationships
        WHERE story_id = ?
        ORDER BY created_at DESC
        """,
        (story_id,),
    ).fetchall()
    for row in explicit_rows:
        if category and row["relation_category"] != category:
            continue
        key = (row["source_id"], row["target_id"], row["relation_category"], row["relation_label"])
        seen_pairs.add(key)
        edges.append(
            {
                "id": row["id"],
                "source_id": row["source_id"],
                "target_id": row["target_id"],
                "category": row["relation_category"],
                "label": row["relation_label"],
                "evidence_quote": row["evidence_quote"],
                "origin": "manual",
            }
        )

    fact_rows = conn.execute(
        """
        SELECT f.id, f.subject_name, f.predicate, f.object_name,
               COALESCE(e.quote_text, '') AS quote_text
        FROM facts f
        LEFT JOIN evidences e ON e.id = f.evidence_id
        WHERE f.story_id = ? AND f.review_status != 'rejected'
        """,
        (story_id,),
    ).fetchall()
    for fact in fact_rows:
        src_id = by_name.get((fact["subject_name"] or "").lower(), "")
        tgt_id = by_name.get((fact["object_name"] or "").lower(), "")
        if not src_id or not tgt_id or src_id == tgt_id:
            continue
        combined_text = f"{fact['predicate']} {fact['object_name']}"
        rel_cat = _classify_relation_category(combined_text)
        if category and rel_cat != category:
            continue
        label = (fact["predicate"] or "").strip() or rel_cat
        key = (src_id, tgt_id, rel_cat, label)
        if key in seen_pairs:
            continue
        seen_pairs.add(key)
        edges.append(
            {
                "id": f"fact_{fact['id']}",
                "source_id": src_id,
                "target_id": tgt_id,
                "category": rel_cat,
                "label": label,
                "evidence_quote": fact["quote_text"],
                "origin": "fact",
            }
        )

    factions: dict[str, list[str]] = {}
    for node in nodes:
        factions.setdefault(node["faction"], []).append(node["id"])

    return {
        "nodes": nodes,
        "edges": edges,
        "factions": [{"name": name, "member_ids": ids} for name, ids in factions.items()],
    }


def create_relationship(
    conn: sqlite3.Connection,
    story_id: str,
    source_id: str,
    target_id: str,
    relation_category: str,
    relation_label: str,
    evidence_quote: str = "",
) -> dict[str, Any]:
    rel_id = _new_id("rel")
    conn.execute(
        """
        INSERT INTO character_relationships (
            id, story_id, source_id, target_id, relation_category, relation_label, evidence_quote
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            rel_id,
            story_id,
            source_id,
            target_id,
            relation_category.strip() or "alliance",
            relation_label.strip(),
            evidence_quote.strip(),
        ),
    )
    conn.commit()
    return {
        "id": rel_id,
        "source_id": source_id,
        "target_id": target_id,
        "category": relation_category.strip() or "alliance",
        "label": relation_label.strip(),
        "evidence_quote": evidence_quote.strip(),
        "origin": "manual",
    }


def delete_relationship(conn: sqlite3.Connection, story_id: str, rel_id: str) -> bool:
    cur = conn.execute(
        "DELETE FROM character_relationships WHERE id = ? AND story_id = ?",
        (rel_id, story_id),
    )
    conn.commit()
    return cur.rowcount > 0


def compute_moon_phase(
    year_number: int,
    month_index: int,
    day_of_month: int,
    months_count: int,
    days_per_month: int,
    moon_cycle_days: int,
    moon_phase_names: list[str],
) -> dict[str, Any]:
    cycle = max(1, moon_cycle_days)
    phases = moon_phase_names or DEFAULT_MOON_PHASES
    total_days = ((max(1, year_number) - 1) * max(1, months_count) + (max(1, month_index) - 1)) * max(1, days_per_month) + (max(1, day_of_month) - 1)
    day_in_cycle = total_days % cycle
    phase_idx = min(len(phases) - 1, (day_in_cycle * len(phases)) // cycle)
    return {
        "day_in_cycle": day_in_cycle + 1,
        "cycle_days": cycle,
        "phase_name": phases[phase_idx],
    }


def get_world_calendar(
    conn: sqlite3.Connection,
    story_id: str,
    year_number: int = 1,
    month_index: int = 1,
    day_of_month: int = 1,
) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT story_id, era_name, months_json, days_per_month, seasons_json, moon_cycle_days, moon_phase_names_json
        FROM world_calendars
        WHERE story_id = ?
        """,
        (story_id,),
    ).fetchone()
    if row:
        months = json.loads(row["months_json"] or "[]") or DEFAULT_MONTHS
        seasons = json.loads(row["seasons_json"] or "[]") or DEFAULT_SEASONS
        moon_phases = json.loads(row["moon_phase_names_json"] or "[]") or DEFAULT_MOON_PHASES
        era_name = row["era_name"]
        days_per_month = int(row["days_per_month"])
        moon_cycle_days = int(row["moon_cycle_days"])
    else:
        era_name = "Kỷ Nguyên Mới"
        months = DEFAULT_MONTHS
        seasons = DEFAULT_SEASONS
        days_per_month = 30
        moon_cycle_days = 28
        moon_phases = DEFAULT_MOON_PHASES

    events = [
        dict(e)
        for e in conn.execute(
            """
            SELECT id, story_id, title, event_type, month_index, day_of_month, year_number, character_id, notes, recurring
            FROM calendar_events
            WHERE story_id = ?
            ORDER BY month_index ASC, day_of_month ASC, title ASC
            """,
            (story_id,),
        ).fetchall()
    ]
    moon = compute_moon_phase(
        year_number=year_number,
        month_index=month_index,
        day_of_month=day_of_month,
        months_count=len(months),
        days_per_month=days_per_month,
        moon_cycle_days=moon_cycle_days,
        moon_phase_names=moon_phases,
    )
    season_name = seasons[(max(1, month_index) - 1) % len(seasons)] if seasons else ""
    return {
        "story_id": story_id,
        "era_name": era_name,
        "months": months,
        "days_per_month": days_per_month,
        "seasons": seasons,
        "moon_cycle_days": moon_cycle_days,
        "moon_phase_names": moon_phases,
        "selected_date": {
            "year_number": year_number,
            "month_index": month_index,
            "day_of_month": day_of_month,
            "season": season_name,
            "moon": moon,
        },
        "events": events,
    }


def update_world_calendar(
    conn: sqlite3.Connection,
    story_id: str,
    era_name: str,
    months: list[str],
    days_per_month: int,
    seasons: list[str],
    moon_cycle_days: int,
    moon_phase_names: list[str],
) -> dict[str, Any]:
    clean_months = [m.strip() for m in months if m.strip()] or DEFAULT_MONTHS
    clean_seasons = [s.strip() for s in seasons if s.strip()] or DEFAULT_SEASONS
    clean_phases = [p.strip() for p in moon_phase_names if p.strip()] or DEFAULT_MOON_PHASES
    conn.execute(
        """
        INSERT INTO world_calendars (
            story_id, era_name, months_json, days_per_month, seasons_json, moon_cycle_days, moon_phase_names_json, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
        ON CONFLICT(story_id) DO UPDATE SET
            era_name = excluded.era_name,
            months_json = excluded.months_json,
            days_per_month = excluded.days_per_month,
            seasons_json = excluded.seasons_json,
            moon_cycle_days = excluded.moon_cycle_days,
            moon_phase_names_json = excluded.moon_phase_names_json,
            updated_at = datetime('now')
        """,
        (
            story_id,
            era_name.strip() or "Kỷ Nguyên Mới",
            json.dumps(clean_months, ensure_ascii=False),
            max(1, min(100, int(days_per_month))),
            json.dumps(clean_seasons, ensure_ascii=False),
            max(1, min(120, int(moon_cycle_days))),
            json.dumps(clean_phases, ensure_ascii=False),
        ),
    )
    conn.commit()
    return get_world_calendar(conn, story_id)


def create_calendar_event(
    conn: sqlite3.Connection,
    story_id: str,
    title: str,
    event_type: str,
    month_index: int,
    day_of_month: int,
    year_number: int = 1,
    character_id: str = "",
    notes: str = "",
    recurring: bool = True,
) -> dict[str, Any]:
    event_id = _new_id("calevt")
    conn.execute(
        """
        INSERT INTO calendar_events (
            id, story_id, title, event_type, month_index, day_of_month, year_number, character_id, notes, recurring
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            event_id,
            story_id,
            title.strip(),
            event_type.strip() or "festival",
            max(1, int(month_index)),
            max(1, int(day_of_month)),
            max(1, int(year_number)),
            character_id.strip(),
            notes.strip(),
            1 if recurring else 0,
        ),
    )
    conn.commit()
    return {
        "id": event_id,
        "story_id": story_id,
        "title": title.strip(),
        "event_type": event_type.strip() or "festival",
        "month_index": max(1, int(month_index)),
        "day_of_month": max(1, int(day_of_month)),
        "year_number": max(1, int(year_number)),
        "character_id": character_id.strip(),
        "notes": notes.strip(),
        "recurring": 1 if recurring else 0,
    }


def delete_calendar_event(conn: sqlite3.Connection, story_id: str, event_id: str) -> bool:
    cur = conn.execute(
        "DELETE FROM calendar_events WHERE id = ? AND story_id = ?",
        (event_id, story_id),
    )
    conn.commit()
    return cur.rowcount > 0
