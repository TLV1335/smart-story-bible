"""Kiểm thử cấu hình bảo mật CORS và khóa phiên bản phụ thuộc (Thẻ #26)."""

from __future__ import annotations

from pathlib import Path

from fastapi.middleware.cors import CORSMiddleware

from app.main import app


def test_cors_does_not_allow_wildcard_methods_or_headers():
    cors_middlewares = [m for m in app.user_middleware if m.cls is CORSMiddleware]
    assert len(cors_middlewares) == 1
    kwargs = cors_middlewares[0].kwargs
    assert "*" not in kwargs.get("allow_methods", [])
    assert "*" not in kwargs.get("allow_headers", [])


def test_requirements_files_pin_exact_versions():
    backend_dir = Path(__file__).resolve().parents[1]
    for filename in ("requirements.txt", "requirements-dev.txt"):
        req_file = backend_dir / filename
        assert req_file.is_file(), f"Thiếu {filename}"
        lines = [
            line.strip()
            for line in req_file.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        assert lines, f"{filename} không được rỗng"
        for line in lines:
            assert "==" in line, f"Phụ thuộc chưa khóa phiên bản '==': {line}"
