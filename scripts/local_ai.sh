#!/bin/sh
set -eu
project_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
ai_binary="$project_dir/.local/ollama/ollama"
if [ ! -x "$ai_binary" ]; then
  ai_binary=$(command -v ollama || true)
fi
if [ -z "$ai_binary" ]; then
  echo 'Install Ollama from https://ollama.com/download first.' >&2
  exit 1
fi
export OLLAMA_HOST=127.0.0.1:11434
export OLLAMA_MODELS="$project_dir/.local/models"
export OLLAMA_NO_CLOUD=1
case "${1:-serve}" in
  serve) exec "$ai_binary" serve ;;
  pull) exec "$ai_binary" pull "${LOAN_HELPER_MODEL:-qwen3:4b-instruct}" ;;
  *) echo 'Usage: sh scripts/local_ai.sh [serve|pull]' >&2; exit 1 ;;
esac
