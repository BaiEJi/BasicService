#!/bin/bash
set -euo pipefail

check_port() {
    local port=$1
    local name=$2
    if ss -tlnp 2>/dev/null | grep -q ":$port "; then
        echo "$name: RUNNING (port $port)"
    else
        echo "$name: STOPPED (port $port)"
    fi
}

check_port 60661 "Backend"
check_port 60662 "Frontend"
