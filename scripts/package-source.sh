#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OUT_DIR="${1:-/root}"
NAME="linuxdo-reader-source-$(date +%Y%m%d-%H%M%S).tar.gz"

mkdir -p "$OUT_DIR"
cd "$APP_DIR"

tar -czf "$OUT_DIR/$NAME" \
  .gitignore \
  .env.example \
  LICENSE \
  README.md \
  pyproject.toml \
  deploy \
  docs \
  scripts \
  src

echo "$OUT_DIR/$NAME"
