"""Nhật ký cổng Muse khi bằng chứng snapshot không hợp lệ."""
from pathlib import Path

from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import create_app


def test_bad_snapshot_evidence_is_audited_without_quote_or_token(tmp_path: Path) -> None:
    db = tmp_path / 'test.sqlite3'
    with TestClient(create_app(db_path=db)) as client:
        assert client.post('/api/stories/demo-seed').status_code == 200
        story = 'mau-giang-ho'
        character = client.get(f'/api/stories/{story}/characters').json()['characters'][0]['id']
        token = client.post(f'/api/stories/{story}/agent-tokens', json={
            'agent_name': 'Muse mẫu', 'can_read': True, 'can_write': True, 'allowed_ops': ['write_profiles'],
        }).json()
        bad_quote = 'Câu gốc không có trong truyện mẫu.'
        path = f'/api/gateway/stories/{story}/characters/{character}/snapshots/1'
        response = client.put(path, headers={'X-Agent-Token': token['raw_token']}, json={
            'activity_summary': 'Trạng thái mẫu', 'quote_text': bad_quote,
        })
        assert response.status_code == 400
        logs = client.get(f'/api/stories/{story}/agent-logs').json()['items']
        denied = [log for log in logs if log['resource_type'] == 'snapshot' and log['status'] == 'denied']
        assert len(denied) == 1 and denied[0]['token_id'] == token['id']
        assert bad_quote not in str(denied[0]) and token['raw_token'] not in str(denied[0])
        missing_path = f'/api/gateway/stories/{story}/characters/nhan-vat-khong-co/snapshots/1'
        missing = client.put(missing_path, headers={'X-Agent-Token': token['raw_token']}, json={
            'activity_summary': 'Trạng thái mẫu', 'quote_text': bad_quote,
        })
        assert missing.status_code == 404
        logs = client.get(f'/api/stories/{story}/agent-logs').json()['items']
        assert len([log for log in logs if log['resource_type'] == 'snapshot' and log['status'] == 'denied']) == 2
        conn = get_connection(db)
        try:
            assert conn.execute('SELECT count(*) FROM character_chapter_snapshots WHERE story_id=?', (story,)).fetchone()[0] == 0
        finally:
            conn.close()
        assert client.post(f'/api/stories/{story}/agent-tokens/{token["id"]}/revoke').status_code == 200
        assert client.put(path, headers={'X-Agent-Token': token['raw_token']}, json={
            'activity_summary': 'Trạng thái mẫu', 'quote_text': bad_quote,
        }).status_code == 403
        logs = client.get(f'/api/stories/{story}/agent-logs').json()['items']
        assert len([log for log in logs if log['status'] == 'denied']) == 3
