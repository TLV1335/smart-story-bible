#!/usr/bin/env python3
"""Cài đặt và tải sẵn một lần mô hình nhúng cục bộ vào private-data/models/."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "private-data" / "models"
MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def main() -> int:
    try:
        from fastembed import TextEmbedding
    except ImportError:
        print(
            "Chưa cài fastembed. Hãy chạy: .venv/bin/python -m pip install -r backend/requirements-embeddings.txt",
            file=sys.stderr,
        )
        return 1

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Đang tải mô hình {MODEL_NAME} (~220 MB, Apache-2.0) về {CACHE_DIR}...")
    emb = TextEmbedding(model_name=MODEL_NAME, cache_dir=str(CACHE_DIR))
    # Chạy thử 1 câu ngắn để chắc chắn tệp ONNX và tokenizer hoạt động offline
    vecs = list(emb.embed(["Kiểm tra mô hình nhúng tiếng Việt cục bộ."]))
    print(f"Cài đặt hoàn tất ({len(vecs[0])} chiều). Từ nay ứng dụng chạy hoàn toàn ngoại tuyến.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
