-- Constraints for `gear.mount_alias`.
--
-- The versioned script creates the columns only. The primary key and the
-- unique name live here. The foreign key to `gear.mount` is in
-- `R__gear.mount.sql`, next to the primary key it depends on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

ALTER TABLE gear.mount_alias DROP CONSTRAINT IF EXISTS pk_mount_alias;
DROP INDEX IF EXISTS gear.ux_mount_alias_name;

ALTER TABLE gear.mount_alias
    ADD CONSTRAINT pk_mount_alias PRIMARY KEY (alias_name);

-- One row per alias, ignoring case, so an alias cannot mean two mounts.
CREATE UNIQUE INDEX ux_mount_alias_name ON gear.mount_alias (lower(alias_name));

COMMENT ON TABLE gear.mount_alias IS
    'Another name of a catalog mount, such as MFT for Micro 4/3 System.';
