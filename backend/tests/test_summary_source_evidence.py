"""Tóm tắt tự động chỉ tham chiếu dữ kiện còn bằng chứng hợp lệ."""
from pathlib import Path

from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import create_app


def test_gateway_summary_rejects_stale_fact_and_accepts_restored_evidence(tmp_path: Path) -> None:
    db = tmp_path / 'bible.sqlite3'
    with TestClient(create_app(db_path=db)) as client:
        story = client.post('/api/stories', json={'title': 'Truyện mẫu A', 'author': 'Mẫu'}).json()['id']
        other = client.post('/api/stories', json={'title': 'Truyện mẫu B', 'author': 'Mẫu'}).json()['id']
        quote = 'Mai giữ chiếc chìa khóa đồng.'
        def upload(story_id: str, text: str):
            return client.post(f'/api/stories/{story_id}/chapters/import', files=[
                ('files', ('c.md', ('# Chương 1: Mẫu\n\n' + text).encode(), 'text/markdown'))
            ])
        def fact(story_id: str, certainty: str):
            response = client.post(f'/api/stories/{story_id}/facts/import', json={'facts': [{
                'subject': 'Mai', 'relation': 'nghi giữ' if certainty == 'uncertain' else 'giữ', 'object': 'chìa khóa đồng',
                'start_chapter': 1, 'certainty': certainty,
                'evidence': {'chapter_number': 1, 'paragraph_position': 1, 'quote_text': quote},
            }]})
            assert response.status_code == 200 and response.json()['accepted_count'] == 1
            return response.json()['accepted'][0]['id']
        assert upload(story, quote).status_code == 200
        assert upload(other, quote).status_code == 200
        valid_fact = fact(story, 'confirmed')
        other_fact = fact(other, 'confirmed')
        uncertain_fact = fact(story, 'uncertain')
        token = client.post(f'/api/stories/{story}/agent-tokens', json={
            'agent_name': 'Mẫu', 'can_read': True, 'can_write': True, 'allowed_ops': ['write_profiles'],
        }).json()['raw_token']
        def save(fact_id: str):
            return client.post(f'/api/gateway/stories/{story}/summaries', headers={'X-Agent-Token': token}, json={
                'scope_kind': 'story', 'scope_id': story, 'summary_text': 'Mai giữ chìa khóa.', 'source_fact_ids': [fact_id],
            })
        assert save(valid_fact).status_code == 200
        assert save(other_fact).status_code == 400
        mixed = client.post(f'/api/gateway/stories/{story}/summaries', headers={'X-Agent-Token': token}, json={
            'scope_kind': 'story', 'scope_id': story, 'summary_text': 'Tóm tắt mẫu.',
            'source_fact_ids': [valid_fact, other_fact],
        })
        assert mixed.status_code == 400
        assert save(uncertain_fact).status_code == 400
        assert upload(story, 'Mai nhìn qua cửa sổ.').json()['needs_review_count'] >= 1
        assert save(valid_fact).status_code == 400
        conn = get_connection(db)
        try:
            assert conn.execute('SELECT COUNT(*) FROM story_summaries WHERE story_id=?', (story,)).fetchone()[0] == 1
            assert conn.execute(
                "SELECT COUNT(*) FROM agent_audit_logs WHERE story_id=? AND resource_type='summary' AND status='denied'",
                (story,),
            ).fetchone()[0] >= 4
        finally:
            conn.close()
        assert upload(story, quote).status_code == 200
        restored = save(valid_fact)
        assert restored.status_code == 200 and restored.json()['summary']['version'] == 2
        conn = get_connection(db)
        try:
            with conn:
                conn.execute("UPDATE paragraphs SET content = 'Nội dung đã thay đổi.' WHERE story_id = ?", (story,))
        finally:
            conn.close()
        assert save(valid_fact).status_code == 400
