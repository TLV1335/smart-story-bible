"""Không xóa manh mối thủ công khi tác giả nhập lại chương đã sửa."""
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_manual_clue_reanchors_and_survives_missing_quote(tmp_path: Path) -> None:
    with TestClient(create_app(db_path=tmp_path / 'test.sqlite3')) as client:
        story = client.post('/api/stories', json={'title': 'Truyện mẫu A', 'author': 'Mẫu'}).json()['id']
        other = client.post('/api/stories', json={'title': 'Truyện mẫu B', 'author': 'Mẫu'}).json()['id']
        quote = 'Mai nhìn thấy chìa khóa đồng.'

        def import_chapter(story_id: str, body: str):
            return client.post(f'/api/stories/{story_id}/chapters/import', files=[
                ('files', ('c.md', ('# Chương 1: Mẫu\n\n' + body).encode(), 'text/markdown'))
            ])

        def create_clue(story_id: str):
            chapter = client.get(f'/api/stories/{story_id}/chapters').json()['chapters'][0]['id']
            paragraph = client.get(f'/api/stories/{story_id}/chapters/{chapter}').json()['paragraphs'][0]['id']
            response = client.post(f'/api/stories/{story_id}/clues', json={
                'chapter_id': chapter, 'paragraph_id': paragraph, 'content': 'Chìa khóa mở gì?', 'quote_text': quote,
            })
            assert response.status_code == 200
            return response.json()['id']

        def clues(story_id: str):
            response = client.get(f'/api/stories/{story_id}/clues')
            assert response.status_code == 200
            return response.json()['clues']

        assert import_chapter(story, quote).status_code == 200
        assert import_chapter(other, quote).status_code == 200
        clue = create_clue(story)
        other_clue = create_clue(other)

        assert import_chapter(story, 'Đoạn mới.\n\n' + quote).status_code == 200
        first = clues(story)
        assert len(first) == 1 and first[0]['id'] == clue
        assert first[0]['paragraph_position'] == 2 and first[0]['evidence_status'] == 'valid'

        assert import_chapter(story, 'Mai nhìn qua cửa sổ.').status_code == 200
        missing = clues(story)
        assert len(missing) == 1 and missing[0]['id'] == clue
        assert missing[0]['evidence_status'] == 'needs_review'
        assert missing[0]['content'] == 'Chìa khóa mở gì?'
        assert [item['id'] for item in clues(other)] == [other_clue]
        later = client.post(f'/api/stories/{story}/chapters/import', files=[
            ('files', ('later.md', '# Chương 12: Sau\n\nMột ngày mới.'.encode(), 'text/markdown'))
        ])
        assert later.status_code == 200
        forgotten = client.get(f'/api/stories/{story}/clues/forgotten').json()['forgotten_clues']
        assert len(forgotten) == 1 and forgotten[0]['id'] == clue
        assert forgotten[0]['evidence_status'] == 'needs_review'

        assert import_chapter(story, 'Đoạn mới.\n\n' + quote).status_code == 200
        restored = clues(story)
        assert len(restored) == 1 and restored[0]['id'] == clue
        assert restored[0]['paragraph_position'] == 2 and restored[0]['evidence_status'] == 'valid'

        assert import_chapter(story, 'Trước tiên, ' + quote + '\n\nSau đó, ' + quote).status_code == 200
        ambiguous = clues(story)
        assert len(ambiguous) == 1 and ambiguous[0]['evidence_status'] == 'needs_review'
        assert ambiguous[0]['paragraph_id'] is None


def test_resolved_manual_clue_keeps_decision_when_evidence_is_missing(tmp_path: Path) -> None:
    with TestClient(create_app(db_path=tmp_path / 'test.sqlite3')) as client:
        story = client.post('/api/stories', json={'title': 'Truyện mẫu', 'author': 'Mẫu'}).json()['id']
        def upload(body: str):
            return client.post(f'/api/stories/{story}/chapters/import', files=[
                ('files', ('c.md', ('# Chương 1: Mẫu\n\n' + body).encode(), 'text/markdown'))
            ])
        assert upload('Mai tìm thấy chìa khóa.').status_code == 200
        chapter = client.get(f'/api/stories/{story}/chapters').json()['chapters'][0]['id']
        paragraph = client.get(f'/api/stories/{story}/chapters/{chapter}').json()['paragraphs'][0]['id']
        clue = client.post(f'/api/stories/{story}/clues', json={
            'chapter_id': chapter, 'paragraph_id': paragraph, 'content': 'Chìa khóa ở đâu?',
            'quote_text': 'Mai tìm thấy chìa khóa.',
        }).json()['id']
        assert client.post(f'/api/stories/{story}/clues/{clue}/resolve', json={'resolved_chapter': 2}).status_code == 200
        assert upload('Mai đi qua cửa.').status_code == 200
        result = client.get(f'/api/stories/{story}/clues').json()['clues']
        assert len(result) == 1 and result[0]['id'] == clue
        assert result[0]['status'] == 'resolved' and result[0]['resolved_chapter'] == 2
        assert result[0]['evidence_status'] == 'needs_review'


def test_existing_database_adds_evidence_status_without_losing_manual_clue(tmp_path: Path) -> None:
    from app.db import get_connection, init_db

    db = tmp_path / 'old.sqlite3'
    init_db(db)
    conn = get_connection(db)
    try:
        with conn:
            conn.execute("INSERT INTO stories (id, title, author) VALUES ('old', 'Truyện cũ', 'Mẫu')")
            conn.execute("INSERT INTO clues (id, story_id, content, origin) VALUES ('clue-old', 'old', 'Ghi chú cũ', 'manual')")
            conn.execute('ALTER TABLE clues DROP COLUMN evidence_status')
    finally:
        conn.close()
    init_db(db)
    conn = get_connection(db)
    try:
        row = conn.execute("SELECT content, evidence_status FROM clues WHERE id='clue-old'").fetchone()
        assert row is not None and row['content'] == 'Ghi chú cũ' and row['evidence_status'] == 'valid'
    finally:
        conn.close()
