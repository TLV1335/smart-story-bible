"""Phân biệt ghi chú tác giả với câu gốc có thể kiểm chứng."""
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_abstract_answer_does_not_claim_unsourced_manual_relationship(tmp_path: Path) -> None:
    with TestClient(create_app(db_path=tmp_path / 'bible.sqlite3')) as client:
        story = client.post('/api/stories', json={'title': 'Truyện mẫu', 'author': 'Mẫu'}).json()['id']
        for name in ('Mai', 'Thanh'):
            assert client.post(f'/api/stories/{story}/characters', json={'primary_name': name, 'aliases': []}).status_code == 200
        response = client.put(f'/api/stories/{story}/network/edge-override', json={
            'source_name': 'Mai', 'target_name': 'Thanh', 'short_label': 'người chỉ huy',
            'is_directed': True, 'direction_source': 'Mai', 'direction_target': 'Thanh',
        })
        assert response.status_code == 200
        answer = client.post(f'/api/stories/{story}/qa', json={'question': 'Ai đang nắm quyền trong quan hệ này?'}).json()
        assert answer['found'] is False
        assert answer['citations'] == [] and answer['source_manifest'] == []
        assert answer['missing_data'] and 'chưa' in answer['conclusion'].lower()
        assert any('ghi chú' in note.lower() for note in answer['inferences'])


def test_abstract_answer_does_not_present_thread_summary_as_quote(tmp_path: Path) -> None:
    with TestClient(create_app(db_path=tmp_path / 'bible.sqlite3')) as client:
        story = client.post('/api/stories', json={'title': 'Truyện mẫu', 'author': 'Mẫu'}).json()['id']
        thread = client.post(f'/api/stories/{story}/threads', json={'name': 'Tuyến giao ước', 'color': '#2563eb'}).json()['id']
        assert client.post(f'/api/stories/{story}/threads/{thread}/entries', json={
            'chapter_number': 1, 'summary': 'Mai nắm quyền kiểm soát tuyến truyện.',
        }).status_code == 200
        answer = client.post(f'/api/stories/{story}/qa', json={'question': 'Tuyến truyện diễn biến thế nào?'}).json()
        assert answer['found'] is False
        assert answer['citations'] == [] and answer['source_manifest'] == []
        assert answer['missing_data'] and any('ghi chú' in note.lower() for note in answer['inferences'])
