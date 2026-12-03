"""The Postgres schema as SQL files, plus the connection settings Python needs.

`migrations/` has one folder per Postgres schema, `agent/` and `caches/`.
Each folder has `schemas/` and `functions/`. `schemas/` holds the schema
create script as `0001`, the versioned column scripts after it, and one
repeatable constraint script per table. Agent versions are `V1.<sequence>`. Cache versions are
`V2.<sequence>`. `functions/` holds one repeatable script per stored
function (`R__<schema>.<function>.sql`). Flyway re-applies a repeatable
script whenever its text changes.
`flyway.conf` holds Flyway's non-secret settings. Flyway runs from the
container defined in `compose.yaml`, never from this package.
`database_settings` is the only Python here; `DbService` reads the
`POSTGRES_*` variables through it to call the functions those scripts create.
"""
