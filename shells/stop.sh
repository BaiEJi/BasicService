#!/bin/bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PID_DIR="$PROJECT_ROOT/logs"

for service in backend frontend; do
    PID_FILE="$PID_DIR/$service.pid"
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if kill -0 "$PID" 2>/dev/null; then
            # kill the entire process group (setsid created a new group)
            kill -- -"$PID" 2>/dev/null || kill "$PID"
            echo "$service stopped (PID: $PID)"
        else
            echo "$service PID $PID not running (stale pid file)"
        fi
        rm -f "$PID_FILE"
    else
        echo "$service: no PID file found"
    fi
done
