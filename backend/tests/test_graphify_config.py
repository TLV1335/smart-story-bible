from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def test_graphify_artifacts_are_gitignored() -> None:
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "graphify-out/" in gitignore
    graphifyignore = (ROOT / ".graphifyignore").read_text(encoding="utf-8")
    assert "private-data/" in graphifyignore
    assert "backups/" in graphifyignore


def test_graphify_tool_version_is_pinned() -> None:
    reqs = (ROOT / "backend" / "requirements-tools.txt").read_text(encoding="utf-8")
    assert "graphifyy==0.9.130" in reqs
