#!/bin/bash
set -euo pipefail
exec python3 /app/pipeline/run.py "$@"
