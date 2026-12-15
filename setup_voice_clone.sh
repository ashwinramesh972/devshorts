#!/usr/bin/env bash
# One-time setup for the voice clone (Chatterbox, CPU). Run from the devshorts folder:  bash setup_voice_clone.sh
# Separate env (.venv-voice) because Chatterbox pins numpy<2 / torch 2.6 - keeps the main pipeline untouched.
# Needs ~2 GB for packages; the model (~1-2 GB) downloads on the first clone run.
set -e
cd "$(dirname "$0")"

getent hosts pypi.org >/dev/null || { echo "! offline / DNS broken - fix internet first"; exit 1; }

PYV=$(python3 -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')
echo "==> Python $PYV"
python3 -m venv .venv-voice || { echo "! run: sudo apt install python3-venv"; exit 1; }
.venv-voice/bin/pip install -q --upgrade pip

echo "==> 1/2 PyTorch (CPU build - small, no NVIDIA needed)"
if python3 -c 'import sys; sys.exit(0 if sys.version_info < (3,14) else 1)'; then
  .venv-voice/bin/pip install -q torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cpu
else
  .venv-voice/bin/pip install -q torch torchaudio --index-url https://download.pytorch.org/whl/cpu
fi

echo "==> 2/2 Chatterbox"
.venv-voice/bin/pip install -q chatterbox-tts
.venv-voice/bin/python -c "import chatterbox, torch; print('    ok - torch', torch.__version__)"

cat <<'MSG'

Done. Test it (first run downloads the model, then takes a few minutes on CPU):
  source .venv/bin/activate
  python -m src.voice_clone --sample "It's one in the morning, and production just went down."
  -> listen to jobs/_voice_test/clone_sample.mp3
MSG
