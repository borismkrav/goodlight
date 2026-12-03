#!/bin/sh
# Usage: session_cost.sh <person_id>  -> prints the person's total AI session cost in USD so far.
exec docker exec -i goodlight_scratch_pg psql -U scratch -d scratch -At -c "select coalesce(round(sum(u.cost_usd),4),0) from planner.session c cross join lateral planner.get_session_token_usage(c.session_id) u where c.person_id = '$1'"
