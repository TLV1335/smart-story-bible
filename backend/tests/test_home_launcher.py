import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def test_home_server_launcher_syntax_and_check_mode(tmp_path: Path) -> None:
    script = ROOT / "scripts" / "start_home_server.sh"
    assert script.is_file()
    # The merge route used for this repo does not preserve the executable
    # bit, so the launcher is always invoked through bash (as autostart
    # already does) instead of relying on ./scripts/... being executable.

    syntax = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True, check=False)
    assert syntax.returncode == 0, syntax.stderr

    # Tạo tệp .env giả lập tạm thời có ký tự $ trong chuỗi băm giả để kiểm tra không bị bung $2
    fake_env = tmp_path / "test.env"
    fake_env.write_text(
        "STORY_BIBLE_USERNAME=tacgia\n"
        "STORY_BIBLE_PASSWORD_HASH=pbkdf2_sha256$200000$testsalt00000000$testdigest000000\n"
        "CORS_ALLOW_ORIGINS=https://smart-story-bible.vercel.app\n",
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["STORY_BIBLE_ENV_FILE"] = str(fake_env)
    env["STORY_BIBLE_PORT"] = "18999"

    res = subprocess.run(["bash", str(script), "--check"], env=env, capture_output=True, text=True, check=False)
    assert res.returncode == 0, res.stderr
    assert "Quick check passed" in res.stdout
    assert "are ready" in res.stdout


def test_tailscale_guide_and_env_example_have_no_real_secrets() -> None:
    guide = (ROOT / "docs" / "HUONG_DAN_TAILSCALE_VA_MO_MAY_NHA.md").read_text(encoding="utf-8")
    assert "https://smart-story-bible.vercel.app" in guide
    assert "pbkdf2_sha256$" not in guide

    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "https://smart-story-bible.vercel.app" in env_example
    assert "pbkdf2_sha256$" not in env_example
