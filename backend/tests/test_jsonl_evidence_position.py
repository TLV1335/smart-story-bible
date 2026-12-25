"""Định vị bằng chứng JSONL khi câu xuất hiện ở nhiều đoạn."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import create_app


@pytest.mark.parametrize(
    ("quote", "position", "ok", "field"),
    [
        ('Mai nói: "Xin chào."', None, False, 'quote'),
        ('Mai nói: "Xin chào."', 2, True, None),
        ('Mai nói: "Xin chào."', 3, False, 'paragraph_position'),
        ('Câu riêng của chương hai.', 2, False, 'quote'),
    ],
)
def test_jsonl_preview_selects_explicit_evidence_paragraph(tmp_path: Path, quote, position, ok, field):
    db = tmp_path / 'bible.sqlite3'
    with TestClient(create_app(db_path=db)) as client:
        story = client.post('/api/stories', json={'title':'Truyện giả lập', 'author':'Mẫu'}).json()['id']
        text = ('# Chương 1: Đầu\n\nMai nói: “Xin chào.”\n\nMai nói: “Xin chào.”'
                '\n\nKhông có câu cần tìm.\n\n# Chương 2: Sau\n\nCâu riêng của chương hai.')
        response = client.post(f'/api/stories/{story}/chapters/import', files=[('files', ('mau.md', text.encode(), 'text/markdown'))])
        assert response.status_code == 200
        item = {'chuong':1, 'client_key':'thu', 'tang':'A', 'thao_tac':'new', 'chu_the':['Mai'],
                'su_kien':'Mai chào', 'nguon':'nguoi_ke', 'xac_thuc':'confirmed', 'quote':quote,
                'ly_do':'Kiểm thử', 'do_tin':'cao', 'lien_quan':[]}
        if position is not None:
            item['paragraph_position'] = position
        response = client.post(f'/api/stories/{story}/facts/import-jsonl', json={'content':json.dumps(item, ensure_ascii=False), 'dry_run':True})
        assert response.status_code == 200
        result = response.json()
        assert result['ok'] is ok
        if ok:
            assert result['request']['facts'][0]['evidence']['paragraph_position'] == position
        else:
            assert any(error['field'] == field for error in result['errors'])
        conn = get_connection(db)
        try:
            assert conn.execute('SELECT count(*) FROM facts WHERE story_id=?', (story,)).fetchone()[0] == 0
        finally:
            conn.close()
