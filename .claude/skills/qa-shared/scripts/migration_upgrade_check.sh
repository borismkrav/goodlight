#!/bin/sh
# Upgrades a database that holds OLD data with the CURRENT migrations, the way the owner's real database is upgraded.
# It uses no AI and costs nothing. It touches only a database called `upgrade_check` inside the scratch container.
#
# Usage (project root as the current folder, scratch container and Docker running, WORK set to the scratchpad folder):
#   migration_upgrade_check.sh <old_commit>
# <old_commit> is the commit the real database was last migrated at (see "Database upgrade" in ../scripted-checks.md).
#
# What it does, and what each result line means:
#   1. FROZEN-SCRIPT: versioned (V) migration files that were modified, deleted or renamed since <old_commit>. A database
#      that already applied the old file refuses to migrate (Flyway compares checksums), so each one is a finding.
#   2. Builds `upgrade_check` from <old_commit>'s own migrations, then loads the gitignored local data
#      (database/local_data/*.sql) when there is any. That data is written for the current schema, so OLD-SEED-FAILED
#      can mean only that it does not fit the old one; seed the old database through its API instead in that case.
#   3. Runs the current migrations on it. MIGRATE-FAILED prints Flyway's reason (a checksum mismatch, a missing file, SQL).
#   4. ROWS-LOST / TABLE-MISSING: tables whose row count fell, or that vanished, during the upgrade.
#   5. Starts the current API on port 8002 against the upgraded data and reads every person's plans through it
#      (upgraded_data_probe.mjs). UPGRADED-READ-FAILED lines are requests that fail on upgraded rows.
set -u
OLD_COMMIT="${1:?usage: migration_upgrade_check.sh <old_commit>}"
WORKDIR="${WORK:?set WORK to the scratchpad folder}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
OLD_FILES="$WORKDIR/upgrade_old"
FLYWAY_IMAGE="$(grep -o 'flyway/flyway:[^ ]*' compose.yaml | head -1)"
DATABASE=upgrade_check
CONTAINER=goodlight_scratch_pg

scratch_psql() { docker exec -i "$CONTAINER" psql -U scratch -P pager=off "$@"; }

run_flyway() { # run_flyway <migrations_folder> <flyway.conf> <flyway arguments...>
  migrations_folder="$1"; flyway_conf="$2"; shift 2
  docker run --rm -v "$migrations_folder:/flyway/sql:ro" -v "$flyway_conf:/flyway/conf/flyway.conf:ro" "$FLYWAY_IMAGE" \
    -url="jdbc:postgresql://host.docker.internal:55432/$DATABASE" -user=scratch -password=scratch "$@"
}

count_rows_per_table() { # prints "<schema>.<table> <rows>", one per line, sorted
  scratch_psql -d "$DATABASE" -At -F ' ' -c "
    select table_schema || '.' || table_name,
           (xpath('/row/c/text()', query_to_xml(format('select count(*) as c from %I.%I', table_schema, table_name), false, true, '')))[1]::text
    from information_schema.tables
    where table_schema in ('planner', 'caches', 'gear') and table_type = 'BASE TABLE'
    order by 1"
}

echo "== 1. Versioned scripts changed since $OLD_COMMIT"
frozen_changes="$(git diff --name-status "$OLD_COMMIT" -- database/migrations | grep -E '^[MDR].*/V[0-9][^/]*\.sql$')"
if [ -n "$frozen_changes" ]; then
  echo "$frozen_changes" | sed 's/^/FROZEN-SCRIPT /'
else
  echo "none"
fi

echo "== 2. Build the old database from $OLD_COMMIT"
rm -rf "$OLD_FILES"; mkdir -p "$OLD_FILES"
git archive "$OLD_COMMIT" database/migrations database/flyway.conf | tar -x -C "$OLD_FILES" || exit 1
scratch_psql -d scratch -q -c "drop database if exists $DATABASE" -c "create database $DATABASE" || exit 1
run_flyway "$OLD_FILES/database/migrations" "$OLD_FILES/database/flyway.conf" migrate > "$WORKDIR/upgrade_old_migrate.log" 2>&1 \
  || { echo "OLD-BUILD-FAILED (see $WORKDIR/upgrade_old_migrate.log)"; exit 1; }
if ls database/local_data/*.sql > /dev/null 2>&1; then
  { printf '%s\n' 'SET client_min_messages TO warning;'; cat database/local_data/*.sql; } \
    | scratch_psql -d "$DATABASE" -q -v ON_ERROR_STOP=1 --single-transaction || { echo "OLD-SEED-FAILED"; exit 1; }
else
  echo "no local data in database/local_data/, so the old database holds only what its migrations insert"
fi
count_rows_per_table > "$WORKDIR/upgrade_rows_before.txt"
echo "old database holds $(awk '{ total += $2 } END { print total }' "$WORKDIR/upgrade_rows_before.txt") rows in $(wc -l < "$WORKDIR/upgrade_rows_before.txt" | tr -d ' ') tables"

echo "== 3. Upgrade with the current migrations"
if ! run_flyway "$PWD/database/migrations" "$PWD/database/flyway.conf" migrate > "$WORKDIR/upgrade_migrate.log" 2>&1; then
  echo "MIGRATE-FAILED (full log: $WORKDIR/upgrade_migrate.log)"
  grep -E 'ERROR|checksum|Detected|Validate failed|Migration .* failed' "$WORKDIR/upgrade_migrate.log" | head -12
  exit 1
fi
grep -E 'Successfully applied|Schema .* is up to date' "$WORKDIR/upgrade_migrate.log"

echo "== 4. Rows before and after"
count_rows_per_table > "$WORKDIR/upgrade_rows_after.txt"
awk 'NR == FNR { after[$1] = $2; next }
     { if (!($1 in after)) print "TABLE-MISSING " $1 " had " $2 " rows";
       else if (after[$1] + 0 < $2 + 0) print "ROWS-LOST " $1 " " $2 " -> " after[$1] }' \
  "$WORKDIR/upgrade_rows_after.txt" "$WORKDIR/upgrade_rows_before.txt" | tee "$WORKDIR/upgrade_rows_lost.txt"
[ -s "$WORKDIR/upgrade_rows_lost.txt" ] || echo "no table lost rows"

echo "== 5. Read the upgraded data through the current API (port 8002)"
POSTGRES_USER=scratch POSTGRES_PASSWORD=scratch POSTGRES_DB=$DATABASE POSTGRES_PORT=55432 \
  nohup .venv/bin/python -m uvicorn backend.main:app --port 8002 >> "$WORKDIR/upgrade_api.log" 2>&1 &
for _ in $(seq 1 40); do curl -s -o /dev/null --max-time 2 localhost:8002/api/people && break; sleep 0.5; done
node "$SCRIPT_DIR/upgraded_data_probe.mjs" http://localhost:8002/api
lsof -tiTCP:8002 -sTCP:LISTEN | xargs -r kill
