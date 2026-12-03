#!/bin/sh
exec docker exec -i goodlight_scratch_pg psql -U scratch -d scratch -P pager=off "$@"
