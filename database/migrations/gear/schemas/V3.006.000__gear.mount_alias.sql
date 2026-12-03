-- Create `gear.mount_alias`, one row per other name of a catalog mount.
--
-- People and Lensfun do not always spell a mount the way the catalog does:
-- "Micro Four Thirds" and "MFT" mean `Micro 4/3 System`, "FE" means `Sony E`,
-- and Lensfun itself has the typo "Pentak K" for `Pentax K`. Each row maps one
-- such name to the mount it means. `gear.insert_mount` reads this table, so a
-- seeded lens listed under "Pentak K" lands on `Pentax K` instead of on a
-- second mount, and `GearReviewService` reads it to match the mount a person
-- names in a session. Spellings that differ only in case, punctuation, or the
-- words "mount" and "system", such as "Sony E-mount", are matched without an
-- alias, so this table holds only names that need one. `alias_name` is the
-- other name and `mount_id` is the mount it means. The primary key, the
-- unique name, and the foreign key are in `R__gear.mount_alias.sql` and
-- `R__gear.mount.sql`. The rows are in `R__gear.mount_alias_seed.sql`.

CREATE TABLE IF NOT EXISTS gear.mount_alias (
    alias_name  TEXT                     NOT NULL,
    mount_id    UUID                     NOT NULL,
    created_at  TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
