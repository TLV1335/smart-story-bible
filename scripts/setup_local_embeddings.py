#!/usr/bin/env python3
"""Install and pre-download the local embedding model into private-data/models/."""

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
            "fastembed is not installed. Run: .venv/bin/python -m pip install -r backend/requirements-embeddings.txt",
            file=sys.stderr,
        )
        return 1

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Downloading model {MODEL_NAME} (~220 MB, Apache-2.0) to {CACHE_DIR}...")
    emb = TextEmbedding(model_name=MODEL_NAME, cache_dir=str(CACHE_DIR))
    # Embed one short sentence to verify the ONNX files and tokenizer work offline
    vecs = list(emb.embed(["Check the local Vietnamese embedding model."]))
    print(f"Setup complete ({len(vecs[0])} dimensions). The app can now run fully offline.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
