#!/usr/bin/env bash
# Start the Smart Story Bible home server and the fixed Tailscale Funnel tunnel with one command.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${STORY_BIBLE_ENV_FILE:-$ROOT_DIR/.env}"
PORT="${STORY_BIBLE_PORT:-8000}"
CHECK_ONLY=0

if [[ "${1:-}" == "--check" ]]; then
  CHECK_ONLY=1
fi

echo "=== Smart Story Bible - Starting home server ==="

UVICORN_BIN="$ROOT_DIR/.venv/bin/uvicorn"
PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
if [[ ! -x "$UVICORN_BIN" ]]; then
  UVICORN_BIN="$(command -v uvicorn || true)"
fi
if [[ ! -x "$PYTHON_BIN" ]]; then
  PYTHON_BIN="$(command -v python3 || command -v python || true)"
fi

if [[ -z "$UVICORN_BIN" || -z "$PYTHON_BIN" ]]; then
  echo "Error: Python/uvicorn environment not found (.venv/bin/uvicorn)." >&2
  echo "Fix: Create .venv and install backend/requirements.txt first." >&2
  exit 1
fi

if [[ ! -f "$ENV_FILE" ]]; then
  echo "Error: Private configuration file not found at $ENV_FILE." >&2
  echo "Fix: Copy .env.example to .env, then set the password hash and secret key on this machine." >&2
  exit 1
fi

# Load local environment variables from .env safely (do not expand $ in hashes or print secrets)
while IFS= read -r line || [[ -n "$line" ]]; do
  [[ -z "$line" || "$line" == \#* ]] && continue
  [[ "$line" != *"="* ]] && continue
  key="${line%%=*}"
  val="${line#*=}"
  key="${key#"${key%%[![:space:]]*}"}"
  key="${key%"${key##*[![:space:]]}"}"
  if [[ "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]]; then
    if [[ "$val" =~ ^\"(.*)\"$ || "$val" =~ ^\'(.*)\'$ ]]; then
      val="${BASH_REMATCH[1]}"
    fi
    export "$key=$val"
  fi
done < "$ENV_FILE"

# Check whether port 8000 is already in use
if "$PYTHON_BIN" -c "import socket, sys; s = socket.socket(); res = s.connect_ex(('127.0.0.1', int(sys.argv[1]))); s.close(); sys.exit(0 if res != 0 else 1)" "$PORT"; then
  :
else
  echo "Error: Port $PORT is already in use by another program." >&2
  echo "Fix: Stop the program using port $PORT (or set STORY_BIBLE_PORT to another port)." >&2
  exit 1
fi

if [[ "$CHECK_ONLY" -eq 1 ]]; then
  echo "Quick check passed: environment, .env file, and port $PORT are ready."
  exit 0
fi

if ! command -v tailscale >/dev/null 2>&1; then
  echo "Error: Tailscale is not installed on this machine." >&2
  echo "Fix: See the Tailscale setup guide in docs/HUONG_DAN_TAILSCALE_VA_MO_MAY_NHA.md." >&2
  exit 1
fi

TAILSCALE_DNS="$("$PYTHON_BIN" -c '
import json, subprocess, sys
out = subprocess.run(["tailscale", "status", "--json"], capture_output=True, text=True)
if out.returncode != 0:
    sys.exit(1)
data = json.loads(out.stdout)
if data.get("BackendState") != "Running":
    sys.exit(2)
dns = str(data.get("Self", {}).get("DNSName", "")).rstrip(".")
print(dns)
' 2>/dev/null || true)"

if [[ -z "$TAILSCALE_DNS" ]]; then
  echo "Error: Tailscale is not signed in or the Tailscale service is not running." >&2
  echo "Fix: Run 'sudo tailscale up' and sign in in your browser." >&2
  exit 1
fi

UVICORN_PID=""
cleanup() {
  echo ""
  echo "Stopping the server and closing the tunnel..."
  if [[ -n "$UVICORN_PID" ]] && kill -0 "$UVICORN_PID" >/dev/null 2>&1; then
    kill "$UVICORN_PID" >/dev/null 2>&1 || true
    wait "$UVICORN_PID" >/dev/null 2>&1 || true
  fi
  tailscale funnel --bg off >/dev/null 2>&1 || true
  echo "Stopped cleanly."
}
trap cleanup INT TERM EXIT

echo "1) Starting the Smart Story Bible server at http://127.0.0.1:$PORT ..."
(
  cd "$ROOT_DIR/backend"
  exec "$UVICORN_BIN" app.main:app --host 127.0.0.1 --port "$PORT"
) &
UVICORN_PID=$!

# Wait for the server to become ready at /api/health
READY=0
for _ in $(seq 1 30); do
  if "$PYTHON_BIN" -c "import urllib.request, sys; urllib.request.urlopen(f'http://127.0.0.1:{sys.argv[1]}/api/health', timeout=2)" "$PORT" >/dev/null 2>&1; then
    READY=1
    break
  fi
  sleep 0.5
done

if [[ "$READY" -ne 1 ]]; then
  echo "Error: The server did not respond at http://127.0.0.1:$PORT/api/health." >&2
  exit 1
fi

echo "2) Starting the fixed Tailscale Funnel tunnel..."
if ! tailscale funnel --bg "$PORT"; then
  echo "Error: Could not start Tailscale Funnel (Funnel may not be enabled for this Tailscale account)." >&2
  echo "Fix: Open Tailscale admin -> Access Controls -> enable Funnel for this device." >&2
  exit 1
fi

TUNNEL_URL="https://$TAILSCALE_DNS"
echo ""
echo "====================================================="
echo "APP IS READY:"
echo "- Local server address          : http://127.0.0.1:$PORT"
echo "- Fixed tunnel address          : $TUNNEL_URL"
echo "- Remote health check           : $TUNNEL_URL/api/health"
echo "- Web app on your phone         : https://smart-story-bible.vercel.app"
echo "Press Ctrl+C to stop the server and close the tunnel safely."
echo "====================================================="

wait "$UVICORN_PID"
