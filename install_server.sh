#!/usr/bin/env bash
cd "$(dirname "$0")"

if command -v python3 >/dev/null 2>&1; then
  BASE_PY=python3
else
  BASE_PY=python
fi

echo "Creating virtual environment..."
"$BASE_PY" -m venv venv
if [ ! -x "venv/bin/python" ]; then
  echo "Virtual environment creation failed."
  echo "Try: sudo apt install -y python3-venv python3-pip"
  exit 1
fi

source venv/bin/activate
echo "Upgrading pip..."
python -m pip install --upgrade pip

echo "Installing CPU PyTorch (no CUDA, smaller download)..."
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu

echo "Installing other dependencies..."
python -m pip install -r requirements.txt

echo ""
echo "Install finished. Start with:"
echo "  bash start_server.sh"
