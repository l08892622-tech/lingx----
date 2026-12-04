#!/usr/bin/env bash
cd "$(dirname "$0")"

if [ -x "venv/bin/python" ]; then
  PY="venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PY=python3
else
  PY=python
fi

echo "Rebuilding demo data..."
"$PY" scripts/build_dataset.py
echo "Training models..."
"$PY" scripts/train_models.py
echo "Done."
