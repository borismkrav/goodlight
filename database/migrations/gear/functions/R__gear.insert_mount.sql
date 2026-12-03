-- `gear.insert_mount`: return the mount with this name, adding it when new.
--
-- `gear.insert_camera`, `gear.insert_lens`, and `gear.insert_mount_adapter`
-- call this for each mount name they receive, and the seed script calls it
-- once per Lensfun mount. The name is compared ignoring case, so "sony e"
-- returns the existing "Sony E" row instead of adding a second mount. A name
-- that is not a mount but is in `gear.mount_alias`, such as Lensfun's typo
-- "Pentak K", returns the mount the alias means, so the seed never stores a
-- duplicate of a mount under another name. A new mount from
-- Lensfun is stored as `accepted`. A new mount from any other source is
-- stored as `pending` until it is reviewed. The caller does not pass an id.
--
-- This function is `plpgsql` because it reads first and inserts only when
-- the read finds nothing.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP lines come first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS gear.insert_mount(text, text);

CREATE FUNCTION gear.insert_mount(
    _mount_name     text,
    _record_source  text
)
RETURNS SETOF gear.mount
LANGUAGE plpgsql
AS $$
DECLARE
    stored_mount gear.mount;
BEGIN
    SELECT *
    INTO stored_mount
    FROM gear.mount
    WHERE lower(gear.mount.mount_name) = lower(trim(_mount_name));

    IF NOT FOUND THEN
        SELECT gear.mount.*
        INTO stored_mount
        FROM gear.mount_alias
        JOIN gear.mount ON gear.mount.mount_id = gear.mount_alias.mount_id
        WHERE lower(gear.mount_alias.alias_name) = lower(trim(_mount_name));
    END IF;

    IF NOT FOUND THEN
        INSERT INTO gear.mount (mount_name, record_status, record_source)
        VALUES (
            trim(_mount_name),
            CASE WHEN _record_source = 'lensfun' THEN 'accepted' ELSE 'pending' END,
            _record_source
        )
        RETURNING * INTO stored_mount;
    END IF;

    RETURN NEXT stored_mount;
END;
$$;
