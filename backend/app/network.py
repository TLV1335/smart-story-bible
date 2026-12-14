"""Phân tích mạng quan hệ nhân vật từ dữ kiện đã duyệt (không suy ra từ lượt nhắc)."""

from __future__ import annotations

import sqlite3
from typing import Any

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


def analyze_character_network(
    conn: sqlite3.Connection,
    story_id: str,
    at_chapter: int | None = None,
) -> CharacterNetworkResponse:
    story_row = conn.execute("SELECT id FROM stories WHERE id = ?", (story_id,)).fetchone()
    if story_row is None:
        raise ValueError("Không tìm thấy truyện được chọn.")

    char_rows = conn.execute(
        "SELECT id, primary_name FROM entities WHERE story_id = ? AND kind = 'character' ORDER BY primary_name ASC",
        (story_id,),
    ).fetchall()

    name_to_canonical: dict[str, tuple[str, str]] = {}
    canonical_chars: dict[str, str] = {}
    for row in char_rows:
        cdata: dict[str, Any] = dict(row)
        cid = str(cdata["id"])
        pname = str(cdata["primary_name"])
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
        f"SELECT f.subject_name, f.predicate, f.object_name, f.start_chapter, e.quote_text "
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

    nodes = [
        NetworkNodeItem(
            character_id=cid,
            name=pname,
            neighbors_count=len(neighbors.get(pname, set())),
            fact_count=fact_counts.get(pname, 0),
            is_central=(pname == central_name),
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
        short_label = latest_rel
        if a_to_b and not b_to_a:
            is_directed = True
            direction_source, direction_target = pair_key[0], pair_key[1]
        elif b_to_a and not a_to_b:
            is_directed = True
            direction_source, direction_target = pair_key[1], pair_key[0]
        elif a_to_b and b_to_a:
            rel_ab = a_to_b[-1].relation
            rel_ba = b_to_a[-1].relation
            if rel_ab.lower() != rel_ba.lower():
                short_label = f"{rel_ab}/{rel_ba}"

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
