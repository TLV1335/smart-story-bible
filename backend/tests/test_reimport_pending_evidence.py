"""Bằng chứng hợp lệ bị mất khi sửa chương phải được giữ để tác giả kiểm tra."""
from pathlib import Path

from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import create_app


def test_reimport_preserves_pending_fact_with_lost_evidence(tmp_path: Path) -> None:
    db = tmp_path / 'test.sqlite3'
    with TestClient(create_app(db_path=db)) as client:
        story = client.post('/api/stories', json={'title': 'Truyện mẫu', 'author': 'Tác giả'}).json()['id']
        def import_chapter(body: str):
            return client.post(f'/api/stories/{story}/chapters/import', files=[('files', ('a.md', body.encode(), 'text/markdown'))])

        assert import_chapter('# Chương 1: Mẫu\n\nMai nghi Thanh giữ chìa khóa.').status_code == 200
        result = client.post(f'/api/stories/{story}/facts/import', json={'facts': [{
            'subject': 'Mai', 'relation': 'nghi', 'object': 'Thanh giữ chìa khóa',
            'start_chapter': 1, 'certainty': 'uncertain',
            'evidence': {'chapter_number': 1, 'paragraph_position': 1, 'quote_text': 'Mai nghi Thanh giữ chìa khóa.'},
        }]})
        assert result.status_code == 200 and result.json()['accepted_count'] == 1
        fact_id = result.json()['accepted'][0]['id']
        assert import_chapter('# Chương 1: Mẫu\n\nThanh nhìn ra cửa sổ.').json()['needs_review_count'] == 1
        queue = client.get(f'/api/stories/{story}/facts/review-queue?status=pending')
        assert queue.status_code == 200
        assert [(item['id'], item['evidence_status']) for item in queue.json()['facts']] == [(fact_id, 'needs_review')]
        approval = client.post(f'/api/stories/{story}/facts/{fact_id}/review', json={'decision': 'approved', 'note': ''})
        assert approval.status_code == 400
        assert client.get(f'/api/stories/{story}/clues').status_code == 200
        conn = get_connection(db)
        try:
            row = conn.execute('SELECT e.status FROM facts f JOIN evidences e ON e.id=f.evidence_id WHERE f.id=? AND f.story_id=?', (fact_id, story)).fetchone()
            assert row is not None and row['status'] == 'needs_review'
        finally:
            conn.close()
        assert import_chapter('# Chương 1: Mẫu\n\nMai nghi Thanh giữ chìa khóa.').status_code == 200
        restored = client.get(f'/api/stories/{story}/facts/review-queue?status=pending').json()['facts']
        assert [(item['id'], item['evidence_status']) for item in restored] == [(fact_id, 'valid')]
        approval = client.post(f'/api/stories/{story}/facts/{fact_id}/review', json={'decision': 'approved', 'note': ''})
        assert approval.status_code == 200
