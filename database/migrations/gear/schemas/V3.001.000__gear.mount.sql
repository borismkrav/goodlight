-- Create `gear.mount`, one row per lens mount.
--
-- A mount is the physical connection between a lens and a camera body, such
-- as `Canon RF` or `Sony E`. A lens fits a body when both name the same
-- mount, so the mount is what links the two tables. `mount_id` is generated
-- by the database. `record_status` is `accepted` for catalog rows and
-- `pending` for a mount a person typed in that the catalog did not have.
-- `record_source` is `lensfun` for the seeded catalog and `user_submitted`
-- for a row added through the gear session. The unique name and the checks are
-- in `R__gear.mount.sql`.

CREATE TABLE IF NOT EXISTS gear.mount (
    mount_id       UUID                     NOT NULL DEFAULT gen_random_uuid(),
    mount_name     TEXT                     NOT NULL,
    record_status  VARCHAR(16)              NOT NULL DEFAULT 'pending',
    record_source  VARCHAR(16)              NOT NULL,
    created_at     TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
