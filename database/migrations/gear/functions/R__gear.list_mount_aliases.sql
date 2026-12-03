-- `gear.list_mount_aliases`: return every other name of a catalog mount,
-- with the catalog name it means.
--
-- `GearReviewService` reads these rows, together with `gear.list_mounts`,
-- to turn the mount a person names in a session, such as "MFT", into the
-- catalog's name, `Micro 4/3 System`, before it searches the catalog.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS gear.list_mount_aliases();

CREATE FUNCTION gear.list_mount_aliases()
RETURNS TABLE (
    alias_name  text,
    mount_name  text
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        gear.mount_alias.alias_name,
        gear.mount.mount_name
    FROM gear.mount_alias
    JOIN gear.mount ON gear.mount.mount_id = gear.mount_alias.mount_id
    ORDER BY lower(gear.mount_alias.alias_name);
$$;
