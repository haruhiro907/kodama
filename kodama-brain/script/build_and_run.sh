#!/usr/bin/env bash
set -euo pipefail
KCE_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
KCE_PY="$KCE_ROOT/../.venv/bin/python"
if [[ ! -x "$KCE_PY" ]]; then
  python3.12 -m venv "$KCE_ROOT/../.venv"
fi
if ! "$KCE_PY" -c 'import kodama, kodama_lab, PySide6' >/dev/null 2>&1; then
  "$KCE_PY" -m pip install -e "$KCE_ROOT" -e "$KCE_ROOT/lab"
fi
case "${1:-}" in
  --verify)
    shift
    export QT_QPA_PLATFORM=offscreen
    cd "$KCE_ROOT"
    exec "$KCE_PY" -m pytest lab/tests -q "$@"
    ;;
  --debug)
    shift
    export PYTHONFAULTHANDLER=1
    ;;
  --logs|--telemetry)
    # 統計JSONLは本人のprivate保存内。原文・画面の収集は行わない。
    shift
    ;;
esac
# Hostの保存ロックが二重起動を拒否する。既存個体をkillせず、安全終了を促す。
exec "$KCE_PY" -m kodama_lab.app "$@"
