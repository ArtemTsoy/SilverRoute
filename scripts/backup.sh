#!/bin/sh
# Ежедневная резервная копия базы SilverRoute (ТЗ, п. 4.2).
# Запуск по расписанию (cron), например каждый день в 03:00:
#   0 3 * * * /path/to/SilverRoute/scripts/backup.sh
set -e
cd "$(dirname "$0")/.."
[ -f .env ] && . ./.env
DIR="${BACKUP_DIR:-backups}"
mkdir -p "$DIR"
FILE="$DIR/silverroute_$(date +%Y-%m-%d_%H%M%S).dump"
pg_dump -h "${DB_HOST:-localhost}" -p "${DB_PORT:-5432}" -U "${DB_USER:-silverroute}" -Fc -f "$FILE" "${DB_NAME:-silverroute}"
shasum -a 256 "$FILE" > "$FILE.sha256"
echo "Резервная копия: $FILE"
