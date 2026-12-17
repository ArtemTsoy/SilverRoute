#!/bin/sh
# Испытание 9: восстановить копию на отдельном стенде (отдельной базе) и сверить записи.
# Использование: scripts/restore_check.sh backups/silverroute_....dump [имя_базы_стенда]
set -e
cd "$(dirname "$0")/.."
[ -f .env ] && . ./.env
FILE="$1"; TARGET="${2:-silverroute_restore}"
H="-h ${DB_HOST:-localhost} -p ${DB_PORT:-5432} -U ${DB_USER:-silverroute}"
shasum -a 256 -c "$FILE.sha256"
START=$(date +%s)
dropdb $H --if-exists "$TARGET"
createdb $H "$TARGET"
pg_restore $H -d "$TARGET" "$FILE"
END=$(date +%s)
echo "Время восстановления: $((END - START)) с (предел 2 ч)"
Q="SELECT 'записи', count(*), md5(string_agg(id||':'||participant_id||':'||group_id||':'||status, ',' ORDER BY id)) FROM core_enrollment
   UNION ALL SELECT 'группы', count(*), md5(string_agg(id||':'||seats_free, ',' ORDER BY id)) FROM core_group
   UNION ALL SELECT 'участники', count(*), md5(string_agg(id||':'||age, ',' ORDER BY id)) FROM core_participant;"
echo "Восстановленная база $TARGET:"; psql $H -d "$TARGET" -At -c "$Q"
echo "Исходная база ${DB_NAME:-silverroute} (сравнивать, если после копирования изменений не было):"; psql $H -d "${DB_NAME:-silverroute}" -At -c "$Q"
