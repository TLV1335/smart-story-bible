import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def test_vercel_and_frontend_env_example_contain_no_secrets_or_story_data() -> None:
    vercel_cfg = json.loads((ROOT / "frontend" / "vercel.json").read_text(encoding="utf-8"))
    assert vercel_cfg["outputDirectory"] == "dist"
    assert vercel_cfg["buildCommand"] == "npm run build"

    fe_env = (ROOT / "frontend" / ".env.example").read_text(encoding="utf-8")
    assert "VITE_API_BASE_URL=" in fe_env
    assert "pbkdf2_sha256$" not in fe_env
    assert "private-data" not in fe_env
