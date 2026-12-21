from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_unauthorized_shows_login_not_closed_banner():
    api = (ROOT / "frontend/src/api/stories.ts").read_text(encoding="utf-8")
    app = (ROOT / "frontend/src/App.tsx").read_text(encoding="utf-8")

    assert "export class ApiError extends Error" in api
    assert "throw new ApiError(detail, response.status)" in api
    assert "err.status === 401" in api
    assert app.count("isUnauthorizedError(err)") >= 2
    assert "setAuthStatus({ auth_enabled: true, authenticated: false, username: null })" in app
