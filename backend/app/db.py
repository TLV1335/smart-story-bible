"""Quản lý kết nối SQLite và khởi tạo lược đồ dữ liệu nền."""

from __future__ import annotations

import os
import re
import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "private-data" / "story_bible.sqlite3"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS stories (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT NOT NULL DEFAULT '',
    clue_threshold INTEGER NOT NULL DEFAULT 10,
    series_id TEXT NOT NULL DEFAULT '',
    book_order INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS chapters (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    number INTEGER NOT NULL,
    title TEXT NOT NULL,
    scene_type TEXT NOT NULL DEFAULT 'main',
    raw_text TEXT NOT NULL DEFAULT '',
    content_hash TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    process_count INTEGER NOT NULL DEFAULT 0,
    error_message TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS paragraphs (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    chapter_id TEXT NOT NULL,
    position INTEGER NOT NULL,
    content TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE,
    FOREIGN KEY (chapter_id) REFERENCES chapters(id) ON DELETE CASCADE
);

CREATE VIRTUAL TABLE IF NOT EXISTS paragraphs_fts USING fts5(
    paragraph_id UNINDEXED,
    story_id UNINDEXED,
    content
);

CREATE TABLE IF NOT EXISTS entities (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    primary_name TEXT NOT NULL,
    faction TEXT NOT NULL DEFAULT '',
    life_status TEXT NOT NULL DEFAULT 'alive',
    is_background INTEGER NOT NULL DEFAULT 0,
    avatar_url TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS entity_aliases (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    alias_name TEXT NOT NULL,
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE,
    FOREIGN KEY (entity_id) REFERENCES entities(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS clues (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    content TEXT NOT NULL,
    planted_chapter INTEGER,
    resolved_chapter INTEGER,
    status TEXT NOT NULL DEFAULT 'pending',
    chapter_id TEXT,
    paragraph_id TEXT,
    paragraph_position INTEGER,
    quote_text TEXT NOT NULL DEFAULT '',
    evidence_status TEXT NOT NULL DEFAULT 'valid',
    due_chapter INTEGER,
    postpone_reason TEXT NOT NULL DEFAULT '',
    thread_id TEXT NOT NULL DEFAULT '',
    source_fact_id TEXT,
    is_explicit INTEGER NOT NULL DEFAULT 1,
    origin TEXT NOT NULL DEFAULT '',
    clue_key TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS evidences (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    chapter_id TEXT NOT NULL,
    paragraph_id TEXT,
    quote_text TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'valid',
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE,
    FOREIGN KEY (chapter_id) REFERENCES chapters(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS facts (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    subject_name TEXT NOT NULL,
    predicate TEXT NOT NULL,
    object_name TEXT NOT NULL DEFAULT '',
    start_chapter INTEGER NOT NULL,
    end_chapter INTEGER,
    scene_context TEXT NOT NULL DEFAULT 'main',
    certainty TEXT NOT NULL DEFAULT 'confirmed',
    review_status TEXT NOT NULL DEFAULT 'approved',
    fact_tier TEXT NOT NULL DEFAULT 'core',
    importance_level TEXT NOT NULL DEFAULT 'important',
    is_clue INTEGER NOT NULL DEFAULT 0,
    clue_content TEXT NOT NULL DEFAULT '',
    clue_thread_id TEXT NOT NULL DEFAULT '',
    watch_status TEXT NOT NULL DEFAULT 'none',
    location_name TEXT NOT NULL DEFAULT '',
    is_tier_pinned INTEGER NOT NULL DEFAULT 0,
    evidence_type TEXT NOT NULL DEFAULT 'narrator',
    review_note TEXT NOT NULL DEFAULT '',
    reviewed_at TEXT NOT NULL DEFAULT '',
    world_truth TEXT NOT NULL DEFAULT '',
    character_knowledge_note TEXT NOT NULL DEFAULT '',
    reader_seen_note TEXT NOT NULL DEFAULT '',
    reader_seen_chapter INTEGER,
    tang TEXT NOT NULL DEFAULT '',
    thao_tac TEXT NOT NULL DEFAULT '',
    xac_thuc TEXT NOT NULL DEFAULT '',
    do_tin TEXT NOT NULL DEFAULT '',
    ly_do TEXT NOT NULL DEFAULT '',
    truoc TEXT,
    sau TEXT,
    lien_quan TEXT NOT NULL DEFAULT '[]',
    client_key TEXT NOT NULL DEFAULT '',
    nguon TEXT NOT NULL DEFAULT '',
    nguoi_cung_cap TEXT,
    chu_the TEXT NOT NULL DEFAULT '[]',
    short_title TEXT NOT NULL DEFAULT '',
    evidence_id TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE,
    FOREIGN KEY (evidence_id) REFERENCES evidences(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS fact_links (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    fact_id TEXT NOT NULL,
    linked_fact_id TEXT NOT NULL,
    link_reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(story_id, fact_id, linked_fact_id),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE,
    FOREIGN KEY (fact_id) REFERENCES facts(id) ON DELETE CASCADE,
    FOREIGN KEY (linked_fact_id) REFERENCES facts(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS character_knowledge (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    character_id TEXT NOT NULL,
    knowledge_content TEXT NOT NULL,
    known_from_chapter INTEGER NOT NULL,
    evidence_id TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE,
    FOREIGN KEY (character_id) REFERENCES entities(id) ON DELETE CASCADE,
    FOREIGN KEY (evidence_id) REFERENCES evidences(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS contradiction_alerts (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    rule_type TEXT NOT NULL,
    title TEXT NOT NULL,
    evidence_a_id TEXT NOT NULL,
    evidence_b_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    dismiss_reason TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(story_id, fingerprint),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE,
    FOREIGN KEY (evidence_a_id) REFERENCES evidences(id) ON DELETE CASCADE,
    FOREIGN KEY (evidence_b_id) REFERENCES evidences(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS story_arcs (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    name TEXT NOT NULL,
    arc_order INTEGER NOT NULL DEFAULT 1,
    start_chapter INTEGER NOT NULL,
    end_chapter INTEGER,
    is_current INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS locations (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    name TEXT NOT NULL,
    level TEXT NOT NULL DEFAULT 'place',
    parent_id TEXT,
    map_x REAL NOT NULL DEFAULT 50.0,
    map_y REAL NOT NULL DEFAULT 50.0,
    color TEXT NOT NULL DEFAULT '#38bdf8',
    is_manual INTEGER NOT NULL DEFAULT 0,
    source_key TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS character_locations (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    character_id TEXT NOT NULL,
    location_id TEXT NOT NULL,
    from_chapter INTEGER NOT NULL,
    to_chapter INTEGER,
    certainty TEXT NOT NULL DEFAULT 'confirmed',
    review_status TEXT NOT NULL DEFAULT 'approved',
    evidence_id TEXT,
    is_manual INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE,
    FOREIGN KEY (character_id) REFERENCES entities(id) ON DELETE CASCADE,
    FOREIGN KEY (location_id) REFERENCES locations(id) ON DELETE CASCADE,
    FOREIGN KEY (evidence_id) REFERENCES evidences(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS timeline_manual_locks (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    lock_kind TEXT NOT NULL,
    target_key TEXT NOT NULL,
    chapter_number INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(story_id, lock_kind, target_key, chapter_number),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS timeline_undo_history (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    action_label TEXT NOT NULL DEFAULT '',
    snapshot_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS paragraph_vectors (
    paragraph_id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    chapter_id TEXT NOT NULL DEFAULT '',
    model_name TEXT NOT NULL,
    vector_json TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (paragraph_id) REFERENCES paragraphs(id) ON DELETE CASCADE,
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS network_node_positions (
    story_id TEXT NOT NULL,
    node_name TEXT NOT NULL,
    x REAL NOT NULL,
    y REAL NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (story_id, node_name),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS network_edge_overrides (
    story_id TEXT NOT NULL,
    edge_key TEXT NOT NULL,
    short_label TEXT NOT NULL DEFAULT '',
    is_directed INTEGER NOT NULL DEFAULT 0,
    direction_source TEXT NOT NULL DEFAULT '',
    direction_target TEXT NOT NULL DEFAULT '',
    updated_by TEXT NOT NULL DEFAULT 'author',
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (story_id, edge_key),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS import_batches (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    batch_kind TEXT NOT NULL,
    actor TEXT NOT NULL DEFAULT 'tacgia',
    source_chapter_range TEXT NOT NULL DEFAULT '',
    item_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'committed',
    snapshot_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    rolled_back_at TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS story_threads (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    name TEXT NOT NULL,
    color TEXT NOT NULL DEFAULT '#2563eb',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS thread_entries (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    thread_id TEXT NOT NULL,
    chapter_number INTEGER NOT NULL,
    summary TEXT NOT NULL,
    fact_id TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE,
    FOREIGN KEY (thread_id) REFERENCES story_threads(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS quick_notes (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    chapter_id TEXT,
    paragraph_id TEXT,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS agent_tokens (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    agent_name TEXT NOT NULL,
    token_hash TEXT NOT NULL UNIQUE,
    token_prefix TEXT NOT NULL,
    can_read INTEGER NOT NULL DEFAULT 1,
    can_write INTEGER NOT NULL DEFAULT 0,
    allowed_ops TEXT NOT NULL DEFAULT '',
    revoked INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    last_used_at TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS agent_audit_logs (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    agent_name TEXT NOT NULL,
    token_id TEXT NOT NULL DEFAULT '',
    action TEXT NOT NULL,
    resource_type TEXT NOT NULL DEFAULT '',
    resource_id TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'allowed',
    summary TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS series (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS series_entities (
    id TEXT PRIMARY KEY,
    series_id TEXT NOT NULL,
    canonical_name TEXT NOT NULL,
    entity_type TEXT NOT NULL DEFAULT 'character',
    shared_summary TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (series_id) REFERENCES series(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS series_entity_states (
    id TEXT PRIMARY KEY,
    series_entity_id TEXT NOT NULL,
    story_id TEXT NOT NULL,
    status_label TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (series_entity_id) REFERENCES series_entities(id) ON DELETE CASCADE,
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE,
    UNIQUE(series_entity_id, story_id)
);

CREATE TABLE IF NOT EXISTS custom_field_definitions (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    target_type TEXT NOT NULL DEFAULT 'character',
    field_key TEXT NOT NULL,
    field_label TEXT NOT NULL,
    field_type TEXT NOT NULL DEFAULT 'text',
    options_json TEXT NOT NULL DEFAULT '[]',
    template_name TEXT NOT NULL DEFAULT '',
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE,
    UNIQUE(story_id, target_type, field_key)
);

CREATE TABLE IF NOT EXISTS custom_field_values (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    definition_id TEXT NOT NULL,
    target_type TEXT NOT NULL DEFAULT 'character',
    target_id TEXT NOT NULL,
    value_text TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE,
    FOREIGN KEY (definition_id) REFERENCES custom_field_definitions(id) ON DELETE CASCADE,
    UNIQUE(definition_id, target_id)
);

CREATE TABLE IF NOT EXISTS character_relationships (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    target_id TEXT NOT NULL,
    relation_category TEXT NOT NULL DEFAULT 'alliance',
    relation_label TEXT NOT NULL DEFAULT '',
    evidence_quote TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS character_candidates (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    candidate_name TEXT NOT NULL,
    chapter_number INTEGER NOT NULL DEFAULT 1,
    paragraph_id TEXT,
    quote_text TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    merged_into_character_id TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS story_timeline_events (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    chapter_number INTEGER NOT NULL,
    story_day INTEGER NOT NULL,
    time_label TEXT NOT NULL DEFAULT '',
    character_name TEXT NOT NULL,
    location_name TEXT NOT NULL DEFAULT '',
    is_flashback INTEGER NOT NULL DEFAULT 0,
    birth_day INTEGER,
    quote_text TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS world_calendars (
    story_id TEXT PRIMARY KEY,
    era_name TEXT NOT NULL DEFAULT 'Kỷ Nguyên Mới',
    months_json TEXT NOT NULL DEFAULT '[]',
    days_per_month INTEGER NOT NULL DEFAULT 30,
    seasons_json TEXT NOT NULL DEFAULT '[]',
    moon_cycle_days INTEGER NOT NULL DEFAULT 28,
    moon_phase_names_json TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS writing_goals (
    story_id TEXT PRIMARY KEY,
    daily_word_target INTEGER NOT NULL DEFAULT 1000,
    arc_word_target INTEGER NOT NULL DEFAULT 30000,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS calendar_events (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    title TEXT NOT NULL,
    event_type TEXT NOT NULL DEFAULT 'festival',
    month_index INTEGER NOT NULL DEFAULT 1,
    day_of_month INTEGER NOT NULL DEFAULT 1,
    year_number INTEGER NOT NULL DEFAULT 1,
    character_id TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    recurring INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS story_snapshots (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    label TEXT NOT NULL DEFAULT '',
    snapshot_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS writing_logs (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    log_date TEXT NOT NULL,
    words_written INTEGER NOT NULL DEFAULT 0,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE,
    UNIQUE(story_id, log_date)
);

CREATE INDEX IF NOT EXISTS idx_chapters_story ON chapters(story_id, number);
CREATE INDEX IF NOT EXISTS idx_paragraphs_chapter ON paragraphs(chapter_id, position);
CREATE INDEX IF NOT EXISTS idx_entities_story_kind ON entities(story_id, kind);
CREATE INDEX IF NOT EXISTS idx_entity_aliases_entity ON entity_aliases(entity_id);
CREATE INDEX IF NOT EXISTS idx_clues_story_status ON clues(story_id, status);
CREATE INDEX IF NOT EXISTS idx_evidences_chapter ON evidences(chapter_id, status);
CREATE INDEX IF NOT EXISTS idx_facts_story_subject ON facts(story_id, subject_name);
CREATE INDEX IF NOT EXISTS idx_knowledge_char ON character_knowledge(story_id, character_id);
CREATE INDEX IF NOT EXISTS idx_contradictions_story ON contradiction_alerts(story_id, status);
CREATE INDEX IF NOT EXISTS idx_arcs_story ON story_arcs(story_id, arc_order);
CREATE INDEX IF NOT EXISTS idx_locations_story ON locations(story_id, level);
CREATE INDEX IF NOT EXISTS idx_char_locations_story ON character_locations(story_id, character_id, from_chapter);
CREATE INDEX IF NOT EXISTS idx_vectors_story ON paragraph_vectors(story_id);

CREATE TABLE IF NOT EXISTS character_chapter_snapshots (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    character_id TEXT NOT NULL,
    chapter_number INTEGER NOT NULL,
    location_name TEXT NOT NULL DEFAULT '',
    activity_summary TEXT NOT NULL DEFAULT '',
    relationship_status TEXT NOT NULL DEFAULT '',
    secret_note TEXT NOT NULL DEFAULT '',
    evidence_id TEXT,
    updated_by TEXT NOT NULL DEFAULT 'author',
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(story_id, character_id, chapter_number),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE,
    FOREIGN KEY (character_id) REFERENCES entities(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS story_summaries (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    scope_kind TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    summary_text TEXT NOT NULL,
    key_points_json TEXT NOT NULL DEFAULT '[]',
    source_fact_ids_json TEXT NOT NULL DEFAULT '[]',
    generated_by TEXT NOT NULL DEFAULT 'author',
    is_author_locked INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_snapshots_story_char_ch ON character_chapter_snapshots(story_id, character_id, chapter_number);
CREATE INDEX IF NOT EXISTS idx_summaries_story_scope ON story_summaries(story_id, scope_kind, scope_id, version);

CREATE TABLE IF NOT EXISTS secret_knowledge_states (
    id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    fact_id TEXT NOT NULL,
    character_name TEXT NOT NULL,
    knowledge_state TEXT NOT NULL DEFAULT 'unknown_unspecified',
    since_chapter INTEGER,
    note TEXT NOT NULL DEFAULT '',
    quote_text TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(story_id, fact_id, character_name),
    FOREIGN KEY (story_id) REFERENCES stories(id) ON DELETE CASCADE,
    FOREIGN KEY (fact_id) REFERENCES facts(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_secret_know_story_fact ON secret_knowledge_states(story_id, fact_id);
"""


def resolve_db_path(db_path: Path | str | None = None) -> Path:
    if db_path is not None:
        return Path(db_path)
    env_path = os.environ.get("STORY_BIBLE_DB_PATH")
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH


def get_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    target = resolve_db_path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


def _ensure_chapter_columns(conn: sqlite3.Connection) -> None:
    existing = {
        row["name"] for row in conn.execute("PRAGMA table_info(chapters)").fetchall()
    }
    migrations = (
        ("content_hash", "ALTER TABLE chapters ADD COLUMN content_hash TEXT NOT NULL DEFAULT ''"),
        ("process_count", "ALTER TABLE chapters ADD COLUMN process_count INTEGER NOT NULL DEFAULT 0"),
        ("error_message", "ALTER TABLE chapters ADD COLUMN error_message TEXT NOT NULL DEFAULT ''"),
    )
    for col, sql in migrations:
        if col not in existing:
            conn.execute(sql)


def _ensure_clue_columns(conn: sqlite3.Connection) -> None:
    existing = {
        row["name"] for row in conn.execute("PRAGMA table_info(clues)").fetchall()
    }
    migrations = (
        ("chapter_id", "ALTER TABLE clues ADD COLUMN chapter_id TEXT"),
        ("paragraph_id", "ALTER TABLE clues ADD COLUMN paragraph_id TEXT"),
        ("paragraph_position", "ALTER TABLE clues ADD COLUMN paragraph_position INTEGER"),
        ("quote_text", "ALTER TABLE clues ADD COLUMN quote_text TEXT NOT NULL DEFAULT ''"),
        ("evidence_status", "ALTER TABLE clues ADD COLUMN evidence_status TEXT NOT NULL DEFAULT 'valid'"),
        ("due_chapter", "ALTER TABLE clues ADD COLUMN due_chapter INTEGER"),
        ("postpone_reason", "ALTER TABLE clues ADD COLUMN postpone_reason TEXT NOT NULL DEFAULT ''"),
        ("thread_id", "ALTER TABLE clues ADD COLUMN thread_id TEXT NOT NULL DEFAULT ''"),
        ("created_at", "ALTER TABLE clues ADD COLUMN created_at TEXT NOT NULL DEFAULT ''"),
        ("source_fact_id", "ALTER TABLE clues ADD COLUMN source_fact_id TEXT"),
        ("is_explicit", "ALTER TABLE clues ADD COLUMN is_explicit INTEGER NOT NULL DEFAULT 1"),
        ("origin", "ALTER TABLE clues ADD COLUMN origin TEXT NOT NULL DEFAULT ''"),
        ("clue_key", "ALTER TABLE clues ADD COLUMN clue_key TEXT NOT NULL DEFAULT ''"),
    )
    for col, sql in migrations:
        if col not in existing:
            conn.execute(sql)


def _ensure_fact_columns(conn: sqlite3.Connection) -> None:
    existing = {
        row["name"] for row in conn.execute("PRAGMA table_info(facts)").fetchall()
    }
    migrations = (
        ("review_status", "ALTER TABLE facts ADD COLUMN review_status TEXT NOT NULL DEFAULT 'approved'"),
        ("fact_tier", "ALTER TABLE facts ADD COLUMN fact_tier TEXT NOT NULL DEFAULT 'core'"),
        ("is_tier_pinned", "ALTER TABLE facts ADD COLUMN is_tier_pinned INTEGER NOT NULL DEFAULT 0"),
        ("evidence_type", "ALTER TABLE facts ADD COLUMN evidence_type TEXT NOT NULL DEFAULT 'narrator'"),
        ("review_note", "ALTER TABLE facts ADD COLUMN review_note TEXT NOT NULL DEFAULT ''"),
        ("reviewed_at", "ALTER TABLE facts ADD COLUMN reviewed_at TEXT NOT NULL DEFAULT ''"),
        ("world_truth", "ALTER TABLE facts ADD COLUMN world_truth TEXT NOT NULL DEFAULT ''"),
        ("character_knowledge_note", "ALTER TABLE facts ADD COLUMN character_knowledge_note TEXT NOT NULL DEFAULT ''"),
        ("reader_seen_note", "ALTER TABLE facts ADD COLUMN reader_seen_note TEXT NOT NULL DEFAULT ''"),
        ("reader_seen_chapter", "ALTER TABLE facts ADD COLUMN reader_seen_chapter INTEGER"),
        ("importance_level", "ALTER TABLE facts ADD COLUMN importance_level TEXT NOT NULL DEFAULT 'important'"),
        ("is_clue", "ALTER TABLE facts ADD COLUMN is_clue INTEGER NOT NULL DEFAULT 0"),
        ("clue_content", "ALTER TABLE facts ADD COLUMN clue_content TEXT NOT NULL DEFAULT ''"),
        ("clue_thread_id", "ALTER TABLE facts ADD COLUMN clue_thread_id TEXT NOT NULL DEFAULT ''"),
        ("watch_status", "ALTER TABLE facts ADD COLUMN watch_status TEXT NOT NULL DEFAULT 'none'"),
        ("location_name", "ALTER TABLE facts ADD COLUMN location_name TEXT NOT NULL DEFAULT ''"),
        ("tang", "ALTER TABLE facts ADD COLUMN tang TEXT NOT NULL DEFAULT ''"),
        ("thao_tac", "ALTER TABLE facts ADD COLUMN thao_tac TEXT NOT NULL DEFAULT ''"),
        ("xac_thuc", "ALTER TABLE facts ADD COLUMN xac_thuc TEXT NOT NULL DEFAULT ''"),
        ("do_tin", "ALTER TABLE facts ADD COLUMN do_tin TEXT NOT NULL DEFAULT ''"),
        ("ly_do", "ALTER TABLE facts ADD COLUMN ly_do TEXT NOT NULL DEFAULT ''"),
        ("truoc", "ALTER TABLE facts ADD COLUMN truoc TEXT"),
        ("sau", "ALTER TABLE facts ADD COLUMN sau TEXT"),
        ("lien_quan", "ALTER TABLE facts ADD COLUMN lien_quan TEXT NOT NULL DEFAULT '[]'"),
        ("client_key", "ALTER TABLE facts ADD COLUMN client_key TEXT NOT NULL DEFAULT ''"),
        ("nguon", "ALTER TABLE facts ADD COLUMN nguon TEXT NOT NULL DEFAULT ''"),
        ("nguoi_cung_cap", "ALTER TABLE facts ADD COLUMN nguoi_cung_cap TEXT"),
        ("chu_the", "ALTER TABLE facts ADD COLUMN chu_the TEXT NOT NULL DEFAULT '[]'"),
        ("short_title", "ALTER TABLE facts ADD COLUMN short_title TEXT NOT NULL DEFAULT ''"),
    )
    for col, sql in migrations:
        if col not in existing:
            conn.execute(sql)


def _ensure_story_columns(conn: sqlite3.Connection) -> None:
    existing = {
        row["name"] for row in conn.execute("PRAGMA table_info(stories)").fetchall()
    }
    if "clue_threshold" not in existing:
        conn.execute("ALTER TABLE stories ADD COLUMN clue_threshold INTEGER NOT NULL DEFAULT 10")
    if "series_id" not in existing:
        conn.execute("ALTER TABLE stories ADD COLUMN series_id TEXT NOT NULL DEFAULT ''")
    if "book_order" not in existing:
        conn.execute("ALTER TABLE stories ADD COLUMN book_order INTEGER NOT NULL DEFAULT 1")


def _ensure_entity_columns(conn: sqlite3.Connection) -> None:
    existing = {
        row["name"] for row in conn.execute("PRAGMA table_info(entities)").fetchall()
    }
    migrations = (
        ("faction", "ALTER TABLE entities ADD COLUMN faction TEXT NOT NULL DEFAULT ''"),
        ("life_status", "ALTER TABLE entities ADD COLUMN life_status TEXT NOT NULL DEFAULT 'alive'"),
        ("is_background", "ALTER TABLE entities ADD COLUMN is_background INTEGER NOT NULL DEFAULT 0"),
        ("avatar_url", "ALTER TABLE entities ADD COLUMN avatar_url TEXT NOT NULL DEFAULT ''"),
    )
    for col, sql in migrations:
        if col not in existing:
            conn.execute(sql)


def _ensure_vector_columns(conn: sqlite3.Connection) -> None:
    existing = {
        row["name"] for row in conn.execute("PRAGMA table_info(paragraph_vectors)").fetchall()
    }
    if "chapter_id" not in existing:
        conn.execute("ALTER TABLE paragraph_vectors ADD COLUMN chapter_id TEXT NOT NULL DEFAULT ''")


def _ensure_gateway_and_network_columns(conn: sqlite3.Connection) -> None:
    edge_cols = {
        row["name"] for row in conn.execute("PRAGMA table_info(network_edge_overrides)").fetchall()
    }
    if "updated_by" not in edge_cols:
        conn.execute(
            "ALTER TABLE network_edge_overrides ADD COLUMN updated_by TEXT NOT NULL DEFAULT 'author'"
        )
    tok_cols = {
        row["name"] for row in conn.execute("PRAGMA table_info(agent_tokens)").fetchall()
    }
    if "allowed_ops" not in tok_cols:
        conn.execute(
            "ALTER TABLE agent_tokens ADD COLUMN allowed_ops TEXT NOT NULL DEFAULT ''"
        )


def _ensure_timeline_columns(conn: sqlite3.Connection) -> None:
    loc_cols = {
        row["name"] for row in conn.execute("PRAGMA table_info(locations)").fetchall()
    }
    if "is_manual" not in loc_cols:
        conn.execute("ALTER TABLE locations ADD COLUMN is_manual INTEGER NOT NULL DEFAULT 0")
    if "source_key" not in loc_cols:
        conn.execute("ALTER TABLE locations ADD COLUMN source_key TEXT NOT NULL DEFAULT ''")
    cl_cols = {
        row["name"] for row in conn.execute("PRAGMA table_info(character_locations)").fetchall()
    }
    if "is_manual" not in cl_cols:
        conn.execute("ALTER TABLE character_locations ADD COLUMN is_manual INTEGER NOT NULL DEFAULT 0")


_CHAPTER_TITLE_PREFIX_RE = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:Chương|CHƯƠNG|Hồi|HỒI)\s+(\d+)\s*(?:[:.\-–—]\s*)?(.*)$"
)
_TIME_LOCATION_RE = re.compile(
    r"^(?:ngày|tháng|năm|tuần|giờ|phút|buổi|sáng|trưa|chiều|tối|đêm)(?:\s+\d+)?(?:\s+(?:sau|trước|hôm\s+sau|hôm\s+trước))?$"
    r"|^\d+\s*(?:ngày|tháng|năm|tuần|giờ|phút)(?:\s+(?:sau|trước))?$",
    re.IGNORECASE,
)


def _is_invalid_auto_location_name(name: str) -> bool:
    clean = " ".join((name or "").strip().split())
    lower = clean.lower()
    if not clean or _TIME_LOCATION_RE.match(lower):
        return True
    if any(mark in clean for mark in (",", ";", "!", "?")):
        return True
    words = lower.split()
    if len(clean) > 60 or len(words) > 6:
        return True
    sentence_markers = {"muốn", "mệt", "ý", "định", "cảm", "thấy", "vì", "nên", "nhưng", "đang", "sẽ"}
    return len(words) >= 5 and bool(sentence_markers.intersection(words))


def _migrate_issue_153(conn: sqlite3.Connection) -> None:
    """Dọn dữ liệu đã nạp: tiêu đề lặp, manh mối tự sinh, địa điểm tự sinh sai.

    Chỉ xóa manh mối đang treo, không nguồn dữ kiện, không hạn/gác lại, trùng
    nội dung và đoạn bằng chứng/câu gốc của một dữ kiện hiện tại. Manh mối cũ
    có thể có câu gốc/tuyến; manh mối thủ công nội dung riêng được giữ nguyên.
    Địa điểm tác giả tự tạo/chỉnh (is_manual=1) cũng được giữ nguyên.
    """
    with conn:
        for row in conn.execute("SELECT id, number, title FROM chapters").fetchall():
            number = int(row["number"])
            title = str(row["title"] or "").strip()
            subtitle = title
            while True:
                match = _CHAPTER_TITLE_PREFIX_RE.match(subtitle)
                if match is None or int(match.group(1)) != number:
                    break
                subtitle = (match.group(2) or "").strip()
            # Chỉ chuẩn hóa khi tiêu đề vốn đã có tiền tố chương cùng số;
            # tiêu đề riêng không tiền tố (vd tên file) giữ nguyên.
            if _CHAPTER_TITLE_PREFIX_RE.match(title):
                normalized = f"Chương {number}: {subtitle}" if subtitle else f"Chương {number}"
                if normalized != title:
                    conn.execute("UPDATE chapters SET title = ? WHERE id = ?", (normalized, row["id"]))

        conn.execute(
            """
            UPDATE facts
            SET importance_level = CASE
                WHEN COALESCE(fact_tier, 'core') = 'detail' THEN 'normal'
                ELSE 'important'
            END
            WHERE COALESCE(importance_level, '') IN ('', 'auto')
               OR importance_level != CASE
                    WHEN COALESCE(fact_tier, 'core') = 'detail' THEN 'normal'
                    ELSE 'important'
                  END
            """
        )
        conn.execute(
            "UPDATE facts SET watch_status = 'none' WHERE COALESCE(watch_status, '') IN ('', 'auto')"
        )

        conn.execute(
            """
            DELETE FROM clues
            WHERE status = 'pending'
              AND source_fact_id IS NULL
              AND due_chapter IS NULL
              AND COALESCE(postpone_reason, '') = ''
              AND EXISTS (
                  SELECT 1
                  FROM facts f
                  JOIN evidences e ON e.id = f.evidence_id
                  WHERE f.story_id = clues.story_id
                    AND (
                        (clues.paragraph_id IS NOT NULL AND e.paragraph_id = clues.paragraph_id)
                        OR (
                            COALESCE(clues.quote_text, '') != ''
                            AND LOWER(TRIM(clues.quote_text, ' .')) =
                                LOWER(TRIM(COALESCE(e.quote_text, ''), ' .'))
                        )
                    )
                    AND LOWER(TRIM(clues.content, ' .')) IN (
                        LOWER(TRIM(COALESCE(f.world_truth, ''), ' .')),
                        LOWER(TRIM(COALESCE(f.clue_content, ''), ' .')),
                        LOWER(TRIM(f.subject_name || ' ' || f.predicate || ' ' || f.object_name, ' .'))
                    )
              )
            """
        )

        invalid_location_ids = [
            str(row["id"])
            for row in conn.execute(
                "SELECT id, name FROM locations WHERE COALESCE(is_manual, 0) = 0"
            ).fetchall()
            if _is_invalid_auto_location_name(str(row["name"] or ""))
        ]
        for location_id in invalid_location_ids:
            conn.execute("DELETE FROM character_locations WHERE location_id = ?", (location_id,))
            conn.execute(
                "UPDATE locations SET parent_id = NULL WHERE parent_id = ?", (location_id,)
            )
            conn.execute("DELETE FROM locations WHERE id = ?", (location_id,))


def _backfill_clue_origin_and_indexes(conn: sqlite3.Connection) -> None:
    """Gán origin/clue_key cho manh mối cũ và tạo khóa duy nhất cho pending.

    Manh mối có source_fact_id là explicit_fact. Manh mối không nguồn mà nội
    dung sao chép nguyên văn một dữ kiện hiện tại (kèm trùng đoạn/câu gốc)
    là legacy_auto; còn lại coi là manual để không xóa nhầm manh mối tác giả
    tự tạo trước khi có cột origin. Sau bước này, đồng bộ manh mối giữ bất
    biến pending = dữ kiện C/D đủ điều kiện + manual.
    """
    clue_cols = {row["name"] for row in conn.execute("PRAGMA table_info(clues)").fetchall()}
    fact_cols = {row["name"] for row in conn.execute("PRAGMA table_info(facts)").fetchall()}
    if not {"origin", "clue_key", "source_fact_id"}.issubset(clue_cols):
        return
    with conn:
        conn.execute(
            "UPDATE clues SET origin = 'explicit_fact' "
            "WHERE source_fact_id IS NOT NULL AND COALESCE(origin, '') IN ('', 'legacy_auto')"
        )
        if "client_key" in fact_cols:
            conn.execute(
                """
                UPDATE clues
                SET clue_key = COALESCE(
                    NULLIF((SELECT NULLIF(f.client_key, '') FROM facts f WHERE f.id = clues.source_fact_id), ''),
                    'fact:' || clues.source_fact_id
                )
                WHERE source_fact_id IS NOT NULL AND COALESCE(clue_key, '') = ''
                """
            )
        conn.execute(
            """
            UPDATE clues SET origin = 'legacy_auto'
            WHERE source_fact_id IS NULL AND COALESCE(origin, '') = ''
              AND EXISTS (
                  SELECT 1 FROM facts f JOIN evidences e ON e.id = f.evidence_id
                  WHERE f.story_id = clues.story_id
                    AND (
                        (clues.paragraph_id IS NOT NULL AND e.paragraph_id = clues.paragraph_id)
                        OR (
                            COALESCE(clues.quote_text, '') != ''
                            AND LOWER(TRIM(clues.quote_text, ' .')) =
                                LOWER(TRIM(COALESCE(e.quote_text, ''), ' .'))
                        )
                    )
                    AND LOWER(TRIM(clues.content, ' .')) IN (
                        LOWER(TRIM(COALESCE(f.world_truth, ''), ' .')),
                        LOWER(TRIM(COALESCE(f.clue_content, ''), ' .')),
                        LOWER(TRIM(f.subject_name || ' ' || f.predicate || ' ' || f.object_name, ' .'))
                    )
              )
            """
        )
        conn.execute(
            "UPDATE clues SET origin = 'manual' "
            "WHERE source_fact_id IS NULL AND COALESCE(origin, '') = ''"
        )
        conn.execute(
            "UPDATE clues SET clue_key = 'manual:' || id "
            "WHERE origin = 'manual' AND COALESCE(clue_key, '') = ''"
        )
        # Khử trùng pending trước khi tạo unique index: giữ bản sớm nhất,
        # ưu tiên bản có hạn/gác lại/tuyến để không mất metadata tác giả.
        for key_column, condition in (
            ("source_fact_id", "source_fact_id IS NOT NULL"),
            ("clue_key", "COALESCE(clue_key, '') != ''"),
        ):
            duplicate_groups = conn.execute(
                f"""
                SELECT story_id, {key_column} AS dup_key, COUNT(*) AS cnt
                FROM clues
                WHERE status = 'pending' AND {condition}
                GROUP BY story_id, {key_column}
                HAVING cnt > 1
                """
            ).fetchall()
            for group in duplicate_groups:
                rows = conn.execute(
                    f"""
                    SELECT id FROM clues
                    WHERE story_id = ? AND status = 'pending' AND {key_column} = ?
                    ORDER BY (due_chapter IS NOT NULL) DESC,
                             (COALESCE(postpone_reason, '') != '') DESC,
                             (COALESCE(thread_id, '') != '') DESC,
                             created_at ASC, id ASC
                    """,
                    (group["story_id"], group["dup_key"]),
                ).fetchall()
                for extra in rows[1:]:
                    conn.execute("DELETE FROM clues WHERE id = ?", (extra["id"],))
        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_clues_pending_source_fact
            ON clues(story_id, source_fact_id)
            WHERE status = 'pending' AND source_fact_id IS NOT NULL
            """
        )
        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_clues_pending_clue_key
            ON clues(story_id, clue_key)
            WHERE status = 'pending' AND COALESCE(clue_key, '') != ''
            """
        )


def init_db(db_path: Path | str | None = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        _ensure_story_columns(conn)
        _ensure_chapter_columns(conn)
        _ensure_clue_columns(conn)
        _ensure_fact_columns(conn)
        _ensure_entity_columns(conn)
        _ensure_vector_columns(conn)
        _ensure_gateway_and_network_columns(conn)
        _ensure_timeline_columns(conn)
        _backfill_clue_origin_and_indexes(conn)
        _migrate_issue_153(conn)
    finally:
        conn.close()
