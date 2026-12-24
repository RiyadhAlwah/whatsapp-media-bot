#!/usr/bin/env bash
set -e
mkdir -p "${DATA_DIR:-/data}/sessions" "${DATA_DIR:-/data}/database" downloads temp logs
find "${DATA_DIR:-/data}/sessions" -name "SingletonLock" -o -name "SingletonCookie" -o -name "SingletonSocket" 2>/dev/null | xargs -r rm -f
python3 app.py &
PY_PID=$!
node bridge.js &
NODE_PID=$!
trap 'kill $PY_PID $NODE_PID 2>/dev/null || true' TERM INT
wait -n $PY_PID $NODE_PID
kill $PY_PID $NODE_PID 2>/dev/null || true
