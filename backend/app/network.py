"""Phân tích mạng quan hệ nhân vật từ dữ kiện đã duyệt (không suy ra từ lượt nhắc)."""

from __future__ import annotations

import sqlite3
from typing import Any

from .repositories import is_background_character_name, is_compound_character_name
from .schemas import (
    CharacterNetworkResponse,
    NetworkEdgeItem,
    NetworkNodeItem,
    NetworkStepItem,
)

CENTRALITY_METHOD = (
    "Đếm số nhân vật khác kết nối trực tiếp qua dữ kiện quan hệ đã duyệt; "
    "nếu bằng nhau thì xét tổng số dữ kiện quan hệ của nhân vật đó."
)
CHANGE_METHOD = (
    "Sắp xếp các dữ kiện quan hệ của cùng một cặp nhân vật theo chương tăng dần và đếm số lần "
    "loại quan hệ thay đổi giữa hai mốc liên tiếp."
)


RELATION_ROLE_KEYWORDS: tuple[str, ...] = (
    "nô lệ",
    "bạn gái",
    "bạn trai",
    "chủ nhân",
    "sư phụ",
    "đồ đệ",
    "đồng minh",
    "bạn đồng hành",
    "kẻ thù",
    "đối thủ",
    "phu thê",
    "vợ",
    "chồng",
    "cha",
    "mẹ",
    "con",
    "huynh đệ",
    "tỷ muội",
    "anh em",
    "người yêu",
    "thích",
    "ghét",
    "nghi ngờ",
    "bảo vệ",
    "phản bội",
)

ACTION_PREFIXES: tuple[str, ...] = (
    "đặt luật gọi tới ",
    "đặt luật gọi ",
    "đặt luật ",
    "gọi tới ",
    "trở thành ",
    "xem như ",
    "xem là ",
    "coi như ",
    "coi là ",
    "nhận làm ",
)


def _shorten_relation_label(predicate: str, quote_text: str = "") -> str:
    """Rút gọn nhãn quan hệ, tránh lấy cụm hành động dài hoặc mệnh đề cắt dở làm nhãn đường nối."""
    raw = predicate.strip()
    lowered = raw.lower()
    if any(lowered.startswith(verb) for verb in ("đặt ", "gọi ", "nói ", "bước ", "ra lệnh")):
        combined = f"{raw} {quote_text}".lower()
        hits = [kw for kw in RELATION_ROLE_KEYWORDS if kw in combined]
        if hits:
            return " / ".join(hits[:2])
    for prefix in ACTION_PREFIXES:
        if lowered.startswith(prefix):
            stripped = raw[len(prefix) :].strip()
            if stripped and stripped.lower() not in {"tới", "với", "cho", "lên", "xuống"}:
                raw = stripped
                lowered = raw.lower()
                break
    if len(raw) > 22 or len(raw.split()) > 4:
        combined = f"{raw} {quote_text}".lower()
        hits = [kw for kw in RELATION_ROLE_KEYWORDS if kw in combined]
        if hits:
            return " / ".join(hits[:2])
        for sep in (",", ";", "(", " khi ", " để ", " vì ", " nhưng "):
            if sep in raw:
                head = raw.split(sep, 1)[0].strip()
                if 2 <= len(head) <= 24:
                    return head
        words = raw.split()
        if len(words) > 4:
            return " ".join(words[:4]) + "…"
    return raw


def _canonical_edge_key(a: str, b: str) -> str:
    first, second = (a, b) if a < b else (b, a)
    return f"{first}|||{second}"


def save_network_positions(
    conn: sqlite3.Connection,
    story_id: str,
    positions: list[tuple[str, float, float]],
) -> int:
    if conn.execute("SELECT 1 FROM stories WHERE id = ?", (story_id,)).fetchone() is None:
        raise ValueError("Không tìm thấy truyện được chọn.")
    with conn:
        for node_name, x, y in positions:
            clean_name = node_name.strip()
            if not clean_name:
                continue
            conn.execute(
                """
                INSERT INTO network_node_positions (story_id, node_name, x, y, updated_at)
                VALUES (?, ?, ?, ?, datetime('now'))
                ON CONFLICT(story_id, node_name) DO UPDATE SET
                    x = excluded.x,
                    y = excluded.y,
                    updated_at = datetime('now')
                """,
                (story_id, clean_name, float(x), float(y)),
            )
    return len(positions)


def save_network_edge_override(
    conn: sqlite3.Connection,
    story_id: str,
    source_name: str,
    target_name: str,
    short_label: str,
    is_directed: bool,
    direction_source: str | None,
    direction_target: str | None,
    actor: str = "author",
) -> dict[str, Any]:
    if conn.execute("SELECT 1 FROM stories WHERE id = ?", (story_id,)).fetchone() is None:
        raise ValueError("Không tìm thấy truyện được chọn.")
    clean_label = short_label.strip()
    if not clean_label:
        raise ValueError("Nhãn quan hệ không được để trống.")
    edge_key = _canonical_edge_key(source_name.strip(), target_name.strip())
    dir_src = (direction_source or "").strip() if is_directed else ""
    dir_tgt = (direction_target or "").strip() if is_directed else ""
    clean_actor = actor.strip() or "author"
    if clean_actor != "author":
        existing = conn.execute(
            "SELECT updated_by, short_label FROM network_edge_overrides WHERE story_id = ? AND edge_key = ?",
            (story_id, edge_key),
        ).fetchone()
        if existing is not None and str(existing["updated_by"]) == "author":
            return {
                "edge_key": edge_key,
                "short_label": str(existing["short_label"]),
                "saved": False,
                "author_locked": True,
                "message": "Nhãn này đã được tác giả sửa tay nên không ghi đè.",
            }
    with conn:
        conn.execute(
            """
            INSERT INTO network_edge_overrides (
                story_id, edge_key, short_label, is_directed, direction_source, direction_target, updated_by, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(story_id, edge_key) DO UPDATE SET
                short_label = excluded.short_label,
                is_directed = excluded.is_directed,
                direction_source = excluded.direction_source,
                direction_target = excluded.direction_target,
                updated_by = excluded.updated_by,
                updated_at = datetime('now')
            """,
            (story_id, edge_key, clean_label, 1 if is_directed else 0, dir_src, dir_tgt, clean_actor),
        )
    return {
        "edge_key": edge_key,
        "short_label": clean_label,
        "is_directed": is_directed,
        "direction_source": dir_src or None,
        "direction_target": dir_tgt or None,
        "saved": True,
        "author_locked": False,
    }


def analyze_character_network(
    conn: sqlite3.Connection,
    story_id: str,
    at_chapter: int | None = None,
    include_background: bool = False,
) -> CharacterNetworkResponse:
    story_row = conn.execute("SELECT id FROM stories WHERE id = ?", (story_id,)).fetchone()
    if story_row is None:
        raise ValueError("Không tìm thấy truyện được chọn.")

    char_rows = conn.execute(
        "SELECT id, primary_name, is_background FROM entities WHERE story_id = ? AND kind = 'character' ORDER BY primary_name ASC",
        (story_id,),
    ).fetchall()

    name_to_canonical: dict[str, tuple[str, str]] = {}
    canonical_chars: dict[str, str] = {}
    bg_by_name: dict[str, bool] = {}
    for row in char_rows:
        cdata: dict[str, Any] = dict(row)
        cid = str(cdata["id"])
        pname = str(cdata["primary_name"])
        if is_compound_character_name(pname):
            continue
        is_bg = bool(cdata.get("is_background")) or is_background_character_name(pname)
        bg_by_name[pname] = is_bg
        if is_bg and not include_background:
            continue
        canonical_chars[cid] = pname
        name_to_canonical[pname.strip().lower()] = (cid, pname)

    alias_rows = conn.execute(
        "SELECT entity_id, alias_name FROM entity_aliases WHERE story_id = ?",
        (story_id,),
    ).fetchall()
    for row in alias_rows:
        adata: dict[str, Any] = dict(row)
        eid = str(adata["entity_id"])
        if eid in canonical_chars:
            name_to_canonical[str(adata["alias_name"]).strip().lower()] = (eid, canonical_chars[eid])

    chapter_clause = ""
    params: list[Any] = [story_id]
    if at_chapter is not None:
        chapter_clause = " AND f.start_chapter <= ? AND (f.end_chapter IS NULL OR f.end_chapter >= ?)"
        params.extend([at_chapter, at_chapter])

    fact_rows = conn.execute(
        f"SELECT f.subject_name, f.predicate, f.object_name, f.start_chapter, COALESCE(f.fact_tier, 'core') AS fact_tier, e.quote_text "
        f"FROM facts f JOIN evidences e ON e.id = f.evidence_id "
        f"WHERE f.story_id = ? AND f.review_status = 'approved' AND f.scene_context = 'main'{chapter_clause} "
        f"ORDER BY f.start_chapter ASC, f.created_at ASC",
        tuple(params),
    ).fetchall()

    pair_steps: dict[tuple[str, str], list[NetworkStepItem]] = {}
    neighbors: dict[str, set[str]] = {pname: set() for pname in canonical_chars.values()}
    fact_counts: dict[str, int] = {pname: 0 for pname in canonical_chars.values()}

    for row in fact_rows:
        fdata: dict[str, Any] = dict(row)
        if str(fdata.get("fact_tier") or "core") == "detail":
            continue
        subj_key = str(fdata["subject_name"]).strip().lower()
        obj_key = str(fdata["object_name"]).strip().lower()
        if not obj_key or subj_key not in name_to_canonical or obj_key not in name_to_canonical:
            continue
        _, subj_name = name_to_canonical[subj_key]
        _, obj_name = name_to_canonical[obj_key]
        if subj_name == obj_name:
            continue

        pair_key = (subj_name, obj_name) if subj_name < obj_name else (obj_name, subj_name)
        relation = str(fdata["predicate"]).strip()
        step = NetworkStepItem(
            start_chapter=int(fdata["start_chapter"]),
            relation=relation,
            quote_text=str(fdata["quote_text"]),
            subject_name=subj_name,
            object_name=obj_name,
        )
        pair_steps.setdefault(pair_key, []).append(step)
        neighbors.setdefault(subj_name, set()).add(obj_name)
        neighbors.setdefault(obj_name, set()).add(subj_name)
        fact_counts[subj_name] = fact_counts.get(subj_name, 0) + 1
        fact_counts[obj_name] = fact_counts.get(obj_name, 0) + 1

    # Xác định nhân vật trung tâm
    ranked_chars = sorted(
        canonical_chars.items(),
        key=lambda item: (-len(neighbors.get(item[1], set())), -fact_counts.get(item[1], 0), item[1]),
    )
    central_name: str | None = None
    if ranked_chars and len(neighbors.get(ranked_chars[0][1], set())) > 0:
        central_name = ranked_chars[0][1]

    pos_rows = conn.execute(
        "SELECT node_name, x, y FROM network_node_positions WHERE story_id = ?",
        (story_id,),
    ).fetchall()
    saved_positions = {str(r["node_name"]): (float(r["x"]), float(r["y"])) for r in pos_rows}

    override_rows = conn.execute(
        """
        SELECT edge_key, short_label, is_directed, direction_source, direction_target
        FROM network_edge_overrides
        WHERE story_id = ?
        """,
        (story_id,),
    ).fetchall()
    saved_overrides = {str(r["edge_key"]): dict(r) for r in override_rows}

    nodes = [
        NetworkNodeItem(
            character_id=cid,
            name=pname,
            neighbors_count=len(neighbors.get(pname, set())),
            fact_count=fact_counts.get(pname, 0),
            is_central=(pname == central_name),
            is_background=bg_by_name.get(pname, False),
            x=saved_positions[pname][0] if pname in saved_positions else None,
            y=saved_positions[pname][1] if pname in saved_positions else None,
        )
        for cid, pname in ranked_chars
    ]

    # Tính số lần thay đổi quan hệ cho từng cặp
    edges_raw: list[tuple[tuple[str, str], str, int, list[NetworkStepItem]]] = []
    for pair_key, steps in pair_steps.items():
        changes = 0
        for idx in range(1, len(steps)):
            if steps[idx].relation.lower() != steps[idx - 1].relation.lower():
                changes += 1
        edges_raw.append((pair_key, steps[-1].relation, changes, steps))

    edges_raw.sort(key=lambda e: (-e[2], -len(e[3]), e[0][0], e[0][1]))
    most_changed_pair: str | None = None
    if edges_raw and edges_raw[0][2] > 0:
        most_changed_pair = f"{edges_raw[0][0][0]} — {edges_raw[0][0][1]}"

    edges = []
    for pair_key, latest_rel, changes, steps in edges_raw:
        a_to_b = [s for s in steps if s.subject_name == pair_key[0]]
        b_to_a = [s for s in steps if s.subject_name == pair_key[1]]
        is_directed = False
        direction_source: str | None = None
        direction_target: str | None = None
        short_label = _shorten_relation_label(latest_rel, steps[-1].quote_text)
        if a_to_b and not b_to_a:
            is_directed = True
            direction_source, direction_target = pair_key[0], pair_key[1]
        elif b_to_a and not a_to_b:
            is_directed = True
            direction_source, direction_target = pair_key[1], pair_key[0]
        elif a_to_b and b_to_a:
            rel_ab = _shorten_relation_label(a_to_b[-1].relation, a_to_b[-1].quote_text)
            rel_ba = _shorten_relation_label(b_to_a[-1].relation, b_to_a[-1].quote_text)
            if rel_ab.lower() != rel_ba.lower():
                short_label = f"{rel_ab}/{rel_ba}"

        edge_key = _canonical_edge_key(pair_key[0], pair_key[1])
        if edge_key in saved_overrides:
            ov = saved_overrides[edge_key]
            short_label = str(ov["short_label"]) or short_label
            is_directed = bool(ov["is_directed"])
            direction_source = (str(ov["direction_source"]) or None) if is_directed else None
            direction_target = (str(ov["direction_target"]) or None) if is_directed else None

        edges.append(
            NetworkEdgeItem(
                source_name=pair_key[0],
                target_name=pair_key[1],
                latest_relation=latest_rel,
                short_label=short_label,
                is_directed=is_directed,
                direction_source=direction_source,
                direction_target=direction_target,
                change_count=changes,
                fact_count=len(steps),
                is_most_changed=(most_changed_pair == f"{pair_key[0]} — {pair_key[1]}"),
                steps=steps,
            )
        )

    return CharacterNetworkResponse(
        story_id=story_id,
        centrality_method=CENTRALITY_METHOD,
        change_method=CHANGE_METHOD,
        central_character=central_name,
        most_changed_pair=most_changed_pair,
        nodes=nodes,
        edges=edges,
    )
