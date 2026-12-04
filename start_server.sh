#!/usr/bin/env bash
cd "$(dirname "$0")"

if [ -x "venv/bin/python" ]; then
  PY="venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PY=python3
else
  PY=python
fi

echo ""
echo "Service is starting. Open one of these URLs after startup:"
echo "  Local:  http://127.0.0.1:8000"
echo "  Remote: http://SERVER_PUBLIC_IP:8000"
echo ""
"$PY" -m uvicorn app.main:app --host 0.0.0.0 --port 8000
