#!/usr/bin/env bash
set -euo pipefail

LESSON_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$LESSON_DIR/../.." && pwd)"
PYTHON="$LESSON_DIR/.venv/bin/python"

if [[ ! -x "$PYTHON" ]]; then
    printf 'Virtual environment not found. Create it with: python -m venv .venv\n' >&2
    exit 2
fi

if [[ -f "$REPO_ROOT/.local/.env" ]]; then
    set -a
    source "$REPO_ROOT/.local/.env"
    set +a
fi

cd "$LESSON_DIR"
exec "$PYTHON" main.py "$@"