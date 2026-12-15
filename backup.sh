#!/usr/bin/env bash
# Daily backup of data/ keeping the last 14. Cron: 0 3 * * * /path/to/backup.sh
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p backups
tar czf "backups/data-$(date +%F).tar.gz" data
ls -1t backups/data-*.tar.gz | tail -n +15 | xargs -r rm --
