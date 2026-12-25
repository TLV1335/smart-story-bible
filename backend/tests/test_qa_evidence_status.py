"""Hỏi đáp không dùng câu gốc đã mất làm bằng chứng."""
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_qa_omits_fact_with_missing_evidence_then_uses_restored_source(tmp_path: Path) -> None:
    with TestClient(create_app(db_path=tmp_path / 'bible.sqlite3')) as client:
        story = client.post('/api/stories', json={'title': 'Truyện mẫu', 'author': 'Mẫu'}).json()['id']
        quote = 'Mai nắm quyền quyết định giờ mở kho.'
        def upload(text: str):
            return client.post(f'/api/stories/{story}/chapters/import', files=[
                ('files', ('c.md', ('# Chương 1: Mẫu\n\n' + text).encode(), 'text/markdown'))
            ])
        assert upload(quote).status_code == 200
        imported = client.post(f'/api/stories/{story}/facts/import', json={'facts': [{
            'subject': 'Mai', 'relation': 'nắm quyền quyết định', 'object': 'giờ mở kho',
            'start_chapter': 1, 'certainty': 'confirmed',
            'evidence': {'chapter_number': 1, 'paragraph_position': 1, 'quote_text': quote},
        }]})
        assert imported.json()['accepted_count'] == 1
        def ask(question: str):
            r = client.post(f'/api/stories/{story}/qa', json={'question': question})
            assert r.status_code == 200
            return r.json()
        assert ask('Ai quyết định giờ mở kho?')['found'] is True
        assert upload('Mai nhìn ra cửa sổ.').json()['needs_review_count'] == 1
        for question in ('Ai quyết định giờ mở kho?', 'Ai đang nắm quyền quyết định giờ mở kho?'):
            result = ask(question)
            assert result['found'] is False
            assert result['citations'] == [] and result['source_manifest'] == []
            assert result['missing_data']
        assert upload(quote).status_code == 200
        restored = ask('Ai quyết định giờ mở kho?')
        assert restored['found'] is True and restored['citations'][0]['quote_text'] == quote


def test_qa_does_not_cite_manual_clue_needing_review(tmp_path: Path) -> None:
    with TestClient(create_app(db_path=tmp_path / 'bible.sqlite3')) as client:
        story = client.post('/api/stories', json={'title': 'Truyện mẫu', 'author': 'Mẫu'}).json()['id']
        def upload(text: str):
            return client.post(f'/api/stories/{story}/chapters/import', files=[
                ('files', ('c.md', ('# Chương 1: Mẫu\n\n' + text).encode(), 'text/markdown'))
            ])
        quote = 'Mai thấy chiếc chìa khóa đồng.'
        assert upload(quote).status_code == 200
        chapter = client.get(f'/api/stories/{story}/chapters').json()['chapters'][0]['id']
        paragraph = client.get(f'/api/stories/{story}/chapters/{chapter}').json()['paragraphs'][0]['id']
        assert client.post(f'/api/stories/{story}/clues', json={
            'chapter_id': chapter, 'paragraph_id': paragraph, 'content': 'Chìa khóa mở gì?', 'quote_text': quote,
        }).status_code == 200
        assert upload('Mai nhìn qua cửa sổ.').status_code == 200
        assert client.get(f'/api/stories/{story}/clues').json()['clues'][0]['evidence_status'] == 'needs_review'
        result = client.post(f'/api/stories/{story}/qa', json={'question': 'Manh mối nào đang chờ?'}).json()
        assert result['found'] is False and result['citations'] == [] and result['missing_data']


def test_qa_omits_character_knowledge_when_quote_disappears(tmp_path: Path) -> None:
    with TestClient(create_app(db_path=tmp_path / 'bible.sqlite3')) as client:
        story = client.post('/api/stories', json={'title': 'Truyện mẫu', 'author': 'Mẫu'}).json()['id']
        quote = 'Mai biết kho báu ở núi Bắc.'
        def upload(text: str):
            return client.post(f'/api/stories/{story}/chapters/import', files=[
                ('files', ('c.md', ('# Chương 1: Mẫu\n\n' + text).encode(), 'text/markdown'))
            ])
        assert upload(quote).status_code == 200
        character = client.post(f'/api/stories/{story}/characters', json={'primary_name': 'Mai', 'aliases': []}).json()['id']
        chapter = client.get(f'/api/stories/{story}/chapters').json()['chapters'][0]['id']
        paragraph = client.get(f'/api/stories/{story}/chapters/{chapter}').json()['paragraphs'][0]['id']
        response = client.post(f'/api/stories/{story}/characters/{character}/knowledge', json={
            'knowledge_content': 'kho báu ở núi Bắc', 'chapter_id': chapter, 'paragraph_id': paragraph, 'quote_text': quote,
        })
        assert response.status_code == 200
        def ask():
            return client.post(f'/api/stories/{story}/qa', json={'question': 'Ai biết kho báu ở núi Bắc?'}).json()
        assert ask()['found'] is True
        assert upload('Mai đi qua cửa.').json()['needs_review_count'] == 1
        assert ask()['found'] is False and ask()['citations'] == []
        assert upload(quote).status_code == 200
        assert ask()['found'] is True
