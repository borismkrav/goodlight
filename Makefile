# Local database tasks. These targets use the Compose services in compose.yaml.
#
# `be` brings the Postgres container up and applies pending migrations.
# `stopbe` stops and removes the containers. The data volume
# `goodlight_postgres_data` is kept, so the rows are still there on the
# next `be`.
# `migrate` runs the Flyway container once against the already running
# Postgres and applies pending migrations, so a new SQL file can be applied
# without restarting the database.
# `testdata` loads every `*.sql` file in `database/local_data/` into the
# running database, in name order, without removing anything. That folder is
# gitignored: it holds each developer's own people, gear, plans, and contacts,
# so a fresh clone has none and `testdata` does nothing; the app then starts
# with its "Create Your Profile" screen. Those files are not Flyway
# migrations, so `migrate` never runs them. They run through `psql` inside the
# Postgres container, in one transaction.
# `psql` is quiet and the session hides notices, so a load does not print each
# insert; an error still stops the run. The files should only add rows that
# are missing, so running them twice is safe, but editing a value in a file
# does not change a row that already exists. Only `dbrefresh` does.
# `dbrefresh` drops every object Flyway manages and applies the migrations
# again, then runs `testdata`, so the local database matches the SQL files and
# holds no old rows. It ERASES ALL DATA. Run it after every change to a
# versioned (`V`) script that was edited after it was applied. A normal change
# adds an update script, and `migrate` applies it.
#
# Flyway disables `clean` unless `-cleanDisabled=false` is passed. `clean`
# only drops schemas named in `-schemas`. `public` holds
# `flyway_schema_history`; `planner` holds the planning tables; `caches` holds
# resolved cities and landmarks; `gear` holds the mount, camera, and lens
# catalog. Leaving a schema off the list would wipe
# the history table and leave the old rows in that schema in place.

.PHONY: be stopbe migrate testdata dbrefresh fe appup appdown chromium eval

be:
	docker compose up -d postgres
	docker compose run --rm flyway migrate

stopbe:
	docker compose down

migrate:
	docker compose run --rm flyway migrate

LOCAL_DATA_FILES := $(sort $(wildcard database/local_data/*.sql))

testdata:
ifeq ($(LOCAL_DATA_FILES),)
	@echo "No files in database/local_data/, so no data was loaded."
else
	{ printf '%s\n' 'SET client_min_messages TO warning;'; cat $(LOCAL_DATA_FILES); } \
		| docker compose exec -T postgres sh -c 'psql -q -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -v ON_ERROR_STOP=1 --single-transaction'
endif

dbrefresh:
	docker compose run --rm flyway -cleanDisabled=false -schemas=public,planner,caches,gear clean migrate
	$(MAKE) testdata

# The Vite dev server. Requests to `/api` are forwarded to the API on
# port 8000, so start the API first with `uv run uvicorn backend.main:app --reload`.
fe:
	cd frontend && npm run dev

# One command for local development: bring Postgres up, apply pending
# migrations, start the API, then run the Vite dev server in the foreground.
# `uv run` starts Uvicorn inside the project's `.venv`, so no shell activation
# is needed. Uvicorn is backgrounded because it does not exit on its own. The
# trap stops that process when the dev server exits, including on Ctrl+C; `uv`
# passes the stop signal on to Uvicorn.
# `make appdown` stops the API, the dev server, and Postgres.
# `make stopbe` only stops the containers.
appup: be
	uv run uvicorn backend.main:app --reload & api_pid=$$!; \
	trap 'kill $$api_pid 2>/dev/null || true' EXIT INT TERM; \
	cd frontend && npm run dev

# Stop the API, the Vite dev server, and the Compose containers.
# `lsof` finds the process listening on each port. For port 8000 the parent
# is also stopped when that parent is Uvicorn, because `uvicorn --reload`
# starts a new worker if only the worker is killed. The parent's command line
# starts with the Python interpreter (`.../.venv/bin/python3 .../uvicorn ...`)
# or with `uv run uvicorn`, so the pattern looks for `uvicorn` anywhere in it.
# The parent is left alone when it is not Uvicorn, so a shell that started
# the API by hand stays open. `stopbe` removes the containers and keeps the Postgres volume.
appdown:
	api_listener_pids=$$(lsof -ti tcp:8000 || true); \
	if [ -n "$$api_listener_pids" ]; then \
		for listener_pid in $$api_listener_pids; do \
			parent_pid=$$(ps -o ppid= -p $$listener_pid | tr -d ' '); \
			parent_command=$$(ps -o command= -p $$parent_pid); \
			case "$$parent_command" in \
				*uvicorn*) kill $$parent_pid $$listener_pid || true ;; \
				*) kill $$listener_pid || true ;; \
			esac; \
		done; \
	fi
	frontend_listener_pids=$$(lsof -ti tcp:5173 || true); \
	if [ -n "$$frontend_listener_pids" ]; then \
		kill $$frontend_listener_pids || true; \
	fi
	$(MAKE) stopbe

# Download the headless Chromium the PDF export prints with. The `playwright`
# package in pyproject.toml is only the driver; the browser is a separate
# download of about 100 MB, stored once per machine in Playwright's cache.
# Run it once after `uv sync`. Without it the export
# route answers 503 with this command in its message.
chromium:
	uv run playwright install chromium

# The session agent eval: sends each case in evals/session_agent_cases.py to
# the real model on Bedrock 3 times and grades the tool calls and replies.
# It costs money, so it is not part of pytest. Run it after changing a system
# prompt, a tool, or BEDROCK_MODEL_ID. Pass options with ARGS, for example
# `make eval ARGS="--save-baseline"` or `make eval ARGS="--case plan_city_change"`.
eval:
	uv run python -m evals.run_session_agent_eval $(ARGS)
