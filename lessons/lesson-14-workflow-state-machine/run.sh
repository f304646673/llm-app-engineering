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

missing_config=()
[[ -n "${LLM_API_KEY:-}" ]] || missing_config+=("LLM_API_KEY")
[[ -n "${LLM_MODEL:-}" ]] || missing_config+=("LLM_MODEL")
if (( ${#missing_config[@]} > 0 )); then
    printf 'Missing required LLM configuration: %s\n' "${missing_config[*]}" >&2
    printf 'Set these variables in %s/.local/.env or export them in your shell.\n' "$REPO_ROOT" >&2
    printf 'Create the local file with: (cd "%s" && mkdir -p .local && cp -n .env.example .local/.env)\n' "$REPO_ROOT" >&2
    printf 'Replace the placeholders before running the lesson.\n' >&2
    exit 2
fi

cd "$LESSON_DIR"
exec "$PYTHON" main.py "$@"