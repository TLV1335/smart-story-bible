"""Snapshot do Muse ghi phải có nội dung và câu gốc đúng chương."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import create_app


@pytest.mark.parametrize('case', ['missing_quote', 'secret_no_quote', 'missing_content', 'wrong_chapter', 'wrong_story'])
def test_gateway_snapshot_rejects_missing_content_or_evidence(tmp_path: Path, case: str) -> None:
    db = tmp_path / 'test.sqlite3'
    with TestClient(create_app(db_path=db)) as client:
        assert client.post('/api/stories/demo-seed').status_code == 200
        story = 'mau-giang-ho'
        character = client.get(f'/api/stories/{story}/characters').json()['characters'][0]['id']
        token = client.post(f'/api/stories/{story}/agent-tokens', json={
            'agent_name': 'Mẫu', 'can_read': True, 'can_write': True, 'allowed_ops': ['write_profiles'],
        }).json()['raw_token']
        conn = get_connection(db)
        try:
            quote1 = conn.execute('SELECT p.content FROM paragraphs p JOIN chapters c ON c.id=p.chapter_id WHERE p.story_id=? AND c.number=1 ORDER BY p.position LIMIT 1', (story,)).fetchone()[0]
            quote2 = conn.execute('SELECT p.content FROM paragraphs p JOIN chapters c ON c.id=p.chapter_id WHERE p.story_id=? AND c.number=2 ORDER BY p.position LIMIT 1', (story,)).fetchone()[0]
            other_quote = conn.execute('SELECT content FROM paragraphs WHERE story_id != ? LIMIT 1', (story,)).fetchone()[0]
        finally:
            conn.close()
        payloads = {
            'missing_quote': {'activity_summary': 'Trạng thái mẫu'},
            'secret_no_quote': {'secret_note': 'Bí mật mẫu'},
            'missing_content': {'quote_text': quote1},
            'wrong_chapter': {'activity_summary': 'Mẫu', 'quote_text': quote2},
            'wrong_story': {'activity_summary': 'Mẫu', 'quote_text': other_quote},
        }
        path = f'/api/gateway/stories/{story}/characters/{character}/snapshots/1'
        result = client.put(path, headers={'X-Agent-Token': token}, json=payloads[case])
        assert result.status_code == 400
        logs = client.get(f'/api/stories/{story}/agent-logs').json()['items']
        assert len([log for log in logs if log['resource_type'] == 'snapshot' and log['status'] == 'denied']) == 1
        conn = get_connection(db)
        try:
            assert conn.execute('SELECT count(*) FROM character_chapter_snapshots WHERE story_id=?', (story,)).fetchone()[0] == 0
        finally:
            conn.close()


def test_author_snapshot_can_remain_without_quote_and_lock_is_preserved(tmp_path: Path) -> None:
    db = tmp_path / 'test.sqlite3'
    with TestClient(create_app(db_path=db)) as client:
        assert client.post('/api/stories/demo-seed').status_code == 200
        story = 'mau-giang-ho'
        character = client.get(f'/api/stories/{story}/characters').json()['characters'][0]['id']
        author_path = f'/api/stories/{story}/characters/{character}/snapshots/1'
        assert client.put(author_path, json={'activity_summary': 'Tác giả đã chốt'}).json()['saved'] is True
        token = client.post(f'/api/stories/{story}/agent-tokens', json={
            'agent_name': 'Mẫu', 'can_read': True, 'can_write': True, 'allowed_ops': ['write_profiles'],
        }).json()['raw_token']
        response = client.put(f'/api/gateway/stories/{story}/characters/{character}/snapshots/1',
                              headers={'X-Agent-Token': token}, json={'activity_summary': 'Ghi đè'})
        assert response.status_code == 200 and response.json()['author_locked'] is True


def test_gateway_snapshot_accepts_normalized_quote_with_secret_note(tmp_path: Path) -> None:
    with TestClient(create_app(db_path=tmp_path / 'test.sqlite3')) as client:
        story = client.post('/api/stories', json={'title': 'Truyện mẫu', 'author': 'Mẫu'}).json()['id']
        text = '# Chương 1: Mẫu\n\nMai nói: “Chiếc khóa ở đây.”'
        assert client.post(f'/api/stories/{story}/chapters/import', files=[
            ('files', ('c.md', text.encode(), 'text/markdown'))
        ]).status_code == 200
        character = client.post(f'/api/stories/{story}/characters', json={
            'primary_name': 'Mai', 'aliases': [],
        }).json()['id']
        token = client.post(f'/api/stories/{story}/agent-tokens', json={
            'agent_name': 'Mẫu', 'can_read': True, 'can_write': True, 'allowed_ops': ['write_profiles'],
        }).json()['raw_token']
        response = client.put(f'/api/gateway/stories/{story}/characters/{character}/snapshots/1',
                              headers={'X-Agent-Token': token}, json={
                                  'secret_note': 'Biết vị trí khóa', 'quote_text': 'Mai nói: "Chiếc khóa ở đây."',
                              })
        assert response.status_code == 200 and response.json()['saved'] is True
