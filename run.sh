#!/usr/bin/env bash
# Run once (Linux/macOS). For cron: 17 */6 * * * /path/to/ev-incident-monitor/run.sh >> /tmp/evmon.log 2>&1
cd "$(dirname "$0")" && python3 -m pip install --quiet -r requirements.txt && python3 -m evmon run "$@"
