#!/usr/bin/env bash
# 命令行启动（等价于双击 stouch-web-flow）
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
cd "$here"
export PYTHONDONTWRITEBYTECODE=1
exec ./stouch-web-flow "$@"
