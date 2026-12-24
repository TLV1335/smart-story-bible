from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from app.db import get_connection
from app.main import create_app
from app.gateway_and_goals import create_agent_token, revoke_agent_token, list_agent_logs


@pytest.mark.parametrize('kind', ['chapters', 'chapter', 'facts', 'clue', 'summary', 'snapshot'])
@pytest.mark.parametrize('access', ['allowed', 'legacy', 'narrow', 'scope', 'revoked', 'other_story'])
def test_gateway_access_matrix(tmp_path: Path, kind: str, access: str):
    db = tmp_path / 'matrix.sqlite3'
    with TestClient(create_app(db_path=db)) as client:
        assert client.post('/api/stories/demo-seed').status_code == 200
        story = 'mau-giang-ho'
        conn = get_connection(db)
        try:
            other = conn.execute('SELECT id FROM stories WHERE id != ? LIMIT 1', (story,)).fetchone()['id']
            row = conn.execute('SELECT c.id AS chapter_id,p.id AS paragraph_id,p.content FROM chapters c JOIN paragraphs p ON p.chapter_id=c.id WHERE c.story_id=? AND c.number=1 ORDER BY p.position LIMIT 1', (story,)).fetchone()
            character = conn.execute("SELECT id FROM entities WHERE story_id=? AND kind='character' LIMIT 1", (story,)).fetchone()['id']
            reading = kind in {'chapters', 'chapter'}
            operation = 'read_chapters' if reading else {'facts':'write_facts','clue':'write_clues','summary':'write_profiles','snapshot':'write_profiles'}[kind]
            ops = [] if access == 'legacy' else (['write_facts'] if reading else ['read_chapters']) if access == 'narrow' else [operation]
            token_story = other if access == 'other_story' else story
            tok = create_agent_token(conn, token_story, 'Matrix', not (access == 'scope' and reading), not (access == 'scope' and not reading), ops)
            if access == 'revoked':
                revoke_agent_token(conn, token_story, tok['id'])
        finally:
            conn.close()
        base = f'/api/gateway/stories/{story}'
        headers = {'X-Agent-Token': tok['raw_token']}
        quote = row['content']
        requests = {
            'chapters': ('get', '/chapters', None),
            'chapter': ('get', '/chapters/' + row['chapter_id'], None),
            'facts': ('post', '/facts', {'facts': []}),
            'clue': ('post', '/clues', {'chapter_id': row['chapter_id'], 'paragraph_id': row['paragraph_id'], 'content': 'Chi tiết kiểm thử', 'quote_text': quote}),
            'summary': ('post', '/summaries', {'scope_kind':'story','scope_id':story,'summary_text':'Tóm tắt kiểm thử','quote_texts':[quote]}),
            'snapshot': ('put', f'/characters/{character}/snapshots/1', {'quote_text':quote,'activity_summary':'Kiểm thử'}),
        }
        method, suffix, payload = requests[kind]
        kwargs = {'headers':headers}
        if payload is not None: kwargs['json'] = payload
        response = getattr(client, method)(base + suffix, **kwargs)
        allowed = access in {'allowed', 'legacy'}
        assert response.status_code == (200 if allowed else 403), response.text
        conn = get_connection(db)
        try:
            logs = list_agent_logs(conn, token_story if access == 'other_story' else story)
            assert logs and logs[0]['status'] == ('allowed' if allowed else 'denied')
        finally:
            conn.close()
