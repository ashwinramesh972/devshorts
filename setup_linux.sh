#!/usr/bin/env bash
# One-time Linux setup for DevShorts. Run from this folder:  bash setup_linux.sh
set -e
cd "$(dirname "$0")"

echo "==> 1/3 Python venv + requirements"
PY=python3
$PY -c 'import sys; assert sys.version_info >= (3,10), sys.version' \
  || { echo "    ! need Python 3.10+"; exit 1; }
$PY -m venv .venv || { echo "    ! venv failed - run: sudo apt install python3-venv"; exit 1; }
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt
echo "    ok ($(.venv/bin/python --version))"

echo "==> 2/3 Dashboard frontend (npm install + build)"
[ -s "$HOME/.nvm/nvm.sh" ] && . "$HOME/.nvm/nvm.sh"
if command -v npm >/dev/null; then
  (cd dashboard/web && npm install --silent && npm run build --silent)
  echo "    ok (node $(node -v))"
else
  echo "    ! npm not found - install Node (nvm install --lts) and re-run"
fi

echo "==> 3/3 Sanity check"
.venv/bin/python run.py list

cat <<'EOF'

Done. Daily use:
  source .venv/bin/activate
  python -m dashboard.api        # http://localhost:5000
  python run.py next             # or render from the CLI
EOF
