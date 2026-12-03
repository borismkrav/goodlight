"""Photography shoot planning agent.

Top-level package. Subpackages: `bin` (modules that each stand alone,
including `DbService`, the one Postgres connection and its stored function
calls, and `SessionService`, which handles every session), `agent` (`AgentService`, the
prompt, settings, and the tools Claude may call), `plan` (`PlanService` and
the schedule and location steps), `user` (`UserService`, the person and their
gear), `place` (city and landmark resolution and city suggestions),
`schemas` (shared data
models), and `api` (HTTP routers).
The `database` package lives at the project root, next to `backend`. It
holds the Flyway SQL scripts that define the schema and the connection
settings `backend.bin.db_service.DbService` uses to call the functions those
scripts create.
"""
