-- Create `gear.lens`, the details of each lens.
--
-- One row is one lens in one mount. The same Sigma lens sold for Canon EF
-- and for Sony E is two rows, because the two products are not
-- interchangeable. `item_id`, `maker`, `model`, `model_aliases`, `mount_id`,
-- `record_status`, and `record_source` mean the same as on `gear.camera`.
-- `crop_factor` is the sensor size the lens was designed or measured for,
-- and can be null for a lens a person added without saying it.
-- `focal_length_min_mm` and `focal_length_max_mm` are the shortest and
-- longest focal length in millimetres, equal for a prime lens.
-- `max_aperture` is the smallest f-number, the widest opening. The focal
-- lengths and the aperture are required: the seed leaves out a Lensfun lens
-- whose specs it cannot read, and `GearService` refuses to store a new lens
-- a person names until they are known. `filter_thread_mm` is the diameter
-- of the thread at the front of the lens that a screw-in filter attaches to,
-- such as 82 for an 82 mm filter, and is null when it is not known. The
-- primary key, the unique name, the checks, and the foreign keys are in
-- `R__gear.lens.sql`, `R__gear.item.sql`, and `R__gear.mount.sql`.

CREATE TABLE IF NOT EXISTS gear.lens (
    item_id              UUID           NOT NULL,
    maker                TEXT           NOT NULL,
    model                TEXT           NOT NULL,
    model_aliases        TEXT[]         NOT NULL DEFAULT '{}',
    mount_id             UUID           NOT NULL,
    crop_factor          NUMERIC(6, 3),
    focal_length_min_mm  NUMERIC(7, 2)  NOT NULL,
    focal_length_max_mm  NUMERIC(7, 2)  NOT NULL,
    max_aperture         NUMERIC(5, 2)  NOT NULL,
    filter_thread_mm     NUMERIC(5, 2)  NULL,
    record_status        VARCHAR(16)    NOT NULL DEFAULT 'pending',
    record_source        VARCHAR(16)    NOT NULL
);
