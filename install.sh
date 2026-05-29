#!/usr/bin/env bash
# macOS / Linux(Rocky, Ubuntu 등) 실행용 런처.
# python3 가 있으면 우선 사용하고, 없으면 python 으로 폴백한다.
set -e
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if command -v python3 >/dev/null 2>&1; then
    PY=python3
elif command -v python >/dev/null 2>&1; then
    PY=python
else
    echo "Python 3 가 필요합니다. 먼저 Python 을 설치하세요." >&2
    exit 1
fi

exec "$PY" "$DIR/install.py" "$@"
