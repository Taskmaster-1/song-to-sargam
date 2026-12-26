#!/bin/sh
# Downloads the note reader (code and two model files) at fixed versions, and the Python packages.
# Needs git, curl and uv (docs.astral.sh/uv).
set -e
cd "$(dirname "$0")"

checksum() {
  if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1
}

get() { # address, file, checksum
  if [ -f "$2" ] && [ "$(checksum "$2")" = "$3" ]; then return; fi
  mkdir -p "$(dirname "$2")"
  curl -sfL -o "$2" "$1"
  if [ "$(checksum "$2")" != "$3" ]; then echo "$2 is not the expected file"; exit 1; fi
}

SRC=third_party/dettato-src
if [ ! -f "$SRC/LICENSE" ]; then
  git init -q "$SRC"
  git -C "$SRC" fetch -q --depth 1 https://github.com/kobimusic/dettato 097b0bd3061ff367e36d4f9a1b9970aa0a62ae1a
  git -C "$SRC" -c advice.detachedHead=false checkout -q FETCH_HEAD
fi

A=https://huggingface.co/kobimusic/dettato/resolve/a0d1e354d282c4ed458b83b287065587979b053e
B=https://huggingface.co/kobimusic/dettato-evidence/resolve/5633f28ee330a48bc31bdd3f9f98bb1a71206141
W=third_party/weights
get "$A/config.json" "$W/dettato/config.json" d56621d0485d9372c96a5a49279217bed7848b3a6c0290af44caf9f63facb0ff
get "$A/model.safetensors" "$W/dettato/model.safetensors" 696d22c5341c6e3df1bdb5670cb7945b65aa36f06811dfa5dfe73dc06cd53be5
get "$B/config.json" "$W/dettato-evidence/config.json" 5052292c6442556ffc86a849842b227f8a78a31580caa69b63057b2462c769cd
get "$B/model.safetensors" "$W/dettato-evidence/model.safetensors" 25f06767a6ad72a9d409701b11ae500bd54622b3d7ddde8dd51152a148a3833a

if [ ! -d .venv ]; then uv venv -q --python 3.12 .venv; fi
uv pip install -q --torch-backend cpu --python .venv/bin/python -r requirements.txt
echo "Ready. Run ./start.sh"
