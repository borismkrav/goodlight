-- Create `gear.camera`, the details of each camera body.
--
-- `item_id` is the id of the matching `gear.item` row. `maker` and `model`
-- are the names shown to a person, such as `Canon` and `EOS R5`.
-- `model_aliases` lists other names for the same body, such as the name
-- printed on the box in another country, so a search for any of them finds
-- this row. `mount_id` is the mount the body accepts lenses on. `crop_factor`
-- is the sensor size relative to a full-frame sensor: 1 for full frame, about
-- 1.5 for APS-C, 2 for Micro Four Thirds. A longer lens looks more
-- zoomed-in on a body with a higher crop factor. `record_status` and
-- `record_source` mean the same as on `gear.mount`. The primary key, the
-- unique name, the checks, and the foreign keys are in
-- `R__gear.camera.sql`, `R__gear.item.sql`, and `R__gear.mount.sql`.

CREATE TABLE IF NOT EXISTS gear.camera (
    item_id         UUID           NOT NULL,
    maker           TEXT           NOT NULL,
    model           TEXT           NOT NULL,
    model_aliases   TEXT[]         NOT NULL DEFAULT '{}',
    mount_id        UUID           NOT NULL,
    crop_factor     NUMERIC(6, 3)  NOT NULL,
    record_status   VARCHAR(16)    NOT NULL DEFAULT 'pending',
    record_source   VARCHAR(16)    NOT NULL
);
