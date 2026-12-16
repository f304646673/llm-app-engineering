#!/usr/bin/env bash
set -euo pipefail

LESSON_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$LESSON_DIR/../.." && pwd)"
VENV_DIR="$LESSON_DIR/.venv"
PYTHON="$VENV_DIR/bin/python"
SYSTEM_PYTHON="$(command -v python3 || command -v python || true)"

if [[ -z "$SYSTEM_PYTHON" ]]; then
    printf 'Python 3 was not found. Install Python 3 and retry.\n' >&2
    exit 2
fi

HAS_REQUIREMENTS=false
if [[ -f "$LESSON_DIR/requirements.txt" ]] && grep -Eq '^[[:space:]]*[^#[:space:]]' "$LESSON_DIR/requirements.txt"; then
    HAS_REQUIREMENTS=true
fi

if [[ ! -x "$PYTHON" ]] || ! "$PYTHON" -c 'import socket' >/dev/null 2>&1; then
    if [[ -e "$VENV_DIR" ]]; then
        if [[ "$HAS_REQUIREMENTS" == true ]]; then
            printf 'The existing virtual environment is not usable. Recreate .venv with Python venv support.\n' >&2
            exit 2
        fi
        PYTHON="$SYSTEM_PYTHON"
        printf 'Warning: .venv is unavailable; using system Python because this lesson has no third-party dependencies.\n' >&2
    elif "$SYSTEM_PYTHON" -m venv "$VENV_DIR" >/dev/null 2>&1; then
        PYTHON="$VENV_DIR/bin/python"
        if [[ "$HAS_REQUIREMENTS" == true ]]; then
            "$PYTHON" -m pip install -r "$LESSON_DIR/requirements.txt"
        fi
    else
        if [[ "$HAS_REQUIREMENTS" == true ]]; then
            printf 'Could not create .venv. Install Python venv support, then run ./run.sh again.\n' >&2
            exit 2
        fi
        PYTHON="$SYSTEM_PYTHON"
        printf 'Warning: Python venv support is unavailable; using system Python because this lesson has no third-party dependencies.\n' >&2
    fi
fi

if [[ "${1:-}" != "--demo-governance" ]]; then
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
fi

cd "$LESSON_DIR"
exec "$PYTHON" main.py "$@"