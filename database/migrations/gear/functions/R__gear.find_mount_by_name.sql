-- `gear.find_mount_by_name`: return the mount with this name, if any.
--
-- It checks whether a mount name is already in the catalog, ignoring case.
-- No application service calls it. It returns zero rows when the name is
-- unknown and does not add anything.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP lines come first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS gear.find_mount_by_name(text);

CREATE FUNCTION gear.find_mount_by_name(
    _mount_name text
)
RETURNS SETOF gear.mount
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM gear.mount
    WHERE lower(gear.mount.mount_name) = lower(trim(_mount_name));
$$;
