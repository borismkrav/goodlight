-- `gear.list_mounts`: return every mount, ordered by name.
--
-- `UserService` puts these names in the prompt it sends Claude, so Claude
-- answers with a mount name the catalog already uses and not a spelling of
-- its own.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP lines come first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS gear.list_mounts();

CREATE FUNCTION gear.list_mounts()
RETURNS SETOF gear.mount
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM gear.mount
    ORDER BY lower(gear.mount.mount_name);
$$;
