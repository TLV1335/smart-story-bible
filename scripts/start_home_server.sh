#!/usr/bin/env bash
# Khởi động một lệnh máy chủ Smart Story Bible và đường hầm cố định Tailscale Funnel.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${STORY_BIBLE_ENV_FILE:-$ROOT_DIR/.env}"
PORT="${STORY_BIBLE_PORT:-8000}"
CHECK_ONLY=0

if [[ "${1:-}" == "--check" ]]; then
  CHECK_ONLY=1
fi

echo "=== Smart Story Bible — Khởi động máy nhà ==="

UVICORN_BIN="$ROOT_DIR/.venv/bin/uvicorn"
PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
if [[ ! -x "$UVICORN_BIN" ]]; then
  UVICORN_BIN="$(command -v uvicorn || true)"
fi
if [[ ! -x "$PYTHON_BIN" ]]; then
  PYTHON_BIN="$(command -v python3 || command -v python || true)"
fi

if [[ -z "$UVICORN_BIN" || -z "$PYTHON_BIN" ]]; then
  echo "Lỗi: Chưa thấy môi trường Python/uvicorn (.venv/bin/uvicorn)." >&2
  echo "Cách sửa: Tạo .venv và cài backend/requirements.txt trước." >&2
  exit 1
fi

if [[ ! -f "$ENV_FILE" ]]; then
  echo "Lỗi: Chưa có tệp cấu hình riêng tư tại $ENV_FILE." >&2
  echo "Cách sửa: Sao chép .env.example thành .env rồi điền mật khẩu băm và khóa bí mật trên máy bạn." >&2
  exit 1
fi

# Nạp biến môi trường cục bộ từ .env an toàn (không bung ký tự $ trong chuỗi băm, không in bí mật)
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

# Kiểm tra cổng 8000 đã bị chiếm chưa
if "$PYTHON_BIN" -c "import socket, sys; s = socket.socket(); res = s.connect_ex(('127.0.0.1', int(sys.argv[1]))); s.close(); sys.exit(0 if res != 0 else 1)" "$PORT"; then
  :
else
  echo "Lỗi: Cổng $PORT đang có chương trình khác sử dụng." >&2
  echo "Cách sửa: Tắt chương trình đang giữ cổng $PORT (hoặc đặt STORY_BIBLE_PORT sang cổng khác)." >&2
  exit 1
fi

if [[ "$CHECK_ONLY" -eq 1 ]]; then
  echo "Kiểm tra nhanh đạt: môi trường, tệp .env và cổng $PORT đều sẵn sàng."
  exit 0
fi

if ! command -v tailscale >/dev/null 2>&1; then
  echo "Lỗi: Máy chưa cài Tailscale." >&2
  echo "Cách sửa: Xem hướng dẫn cài Tailscale trong docs/HUONG_DAN_TAILSCALE_VA_MO_MAY_NHA.md." >&2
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
  echo "Lỗi: Chưa đăng nhập Tailscale hoặc dịch vụ Tailscale chưa chạy." >&2
  echo "Cách sửa: Chạy 'sudo tailscale up' rồi đăng nhập trên trình duyệt." >&2
  exit 1
fi

UVICORN_PID=""
cleanup() {
  echo ""
  echo "Đang dừng máy chủ và đóng đường hầm..."
  if [[ -n "$UVICORN_PID" ]] && kill -0 "$UVICORN_PID" >/dev/null 2>&1; then
    kill "$UVICORN_PID" >/dev/null 2>&1 || true
    wait "$UVICORN_PID" >/dev/null 2>&1 || true
  fi
  tailscale funnel --bg off >/dev/null 2>&1 || true
  echo "Đã dừng sạch."
}
trap cleanup INT TERM EXIT

echo "1) Đang bật máy chủ Smart Story Bible tại http://127.0.0.1:$PORT ..."
(
  cd "$ROOT_DIR/backend"
  exec "$UVICORN_BIN" app.main:app --host 127.0.0.1 --port "$PORT"
) &
UVICORN_PID=$!

# Chờ máy chủ sẵn sàng /api/health
READY=0
for _ in $(seq 1 30); do
  if "$PYTHON_BIN" -c "import urllib.request, sys; urllib.request.urlopen(f'http://127.0.0.1:{sys.argv[1]}/api/health', timeout=2)" "$PORT" >/dev/null 2>&1; then
    READY=1
    break
  fi
  sleep 0.5
done

if [[ "$READY" -ne 1 ]]; then
  echo "Lỗi: Máy chủ không phản hồi tại http://127.0.0.1:$PORT/api/health." >&2
  exit 1
fi

echo "2) Đang bật đường hầm cố định Tailscale Funnel..."
if ! tailscale funnel --bg "$PORT"; then
  echo "Lỗi: Không bật được Tailscale Funnel (có thể chưa bật quyền Funnel trên tài khoản Tailscale)." >&2
  echo "Cách sửa: Mở trang quản lý Tailscale -> Access Controls -> bật Funnel cho thiết bị này." >&2
  exit 1
fi

TUNNEL_URL="https://$TAILSCALE_DNS"
echo ""
echo "====================================================="
echo "ỨNG DỤNG ĐÃ SẴN SÀNG:"
echo "- Địa chỉ máy chủ trên máy bạn : http://127.0.0.1:$PORT"
echo "- Địa chỉ đường hầm cố định    : $TUNNEL_URL"
echo "- Kiểm tra sức khỏe từ xa      : $TUNNEL_URL/api/health"
echo "- Địa chỉ web trên điện thoại  : https://smart-story-bible.vercel.app"
echo "Nhấn Ctrl+C để dừng máy chủ và đóng đường hầm an toàn."
echo "====================================================="

wait "$UVICORN_PID"
