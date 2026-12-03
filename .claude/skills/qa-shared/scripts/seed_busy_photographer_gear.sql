-- Gives the busy photographer's gear locker: 4 camera bodies, 11 lenses (4 need an adapter) and 4 mount adapters.
-- Scratch database only. NEVER run it on the real database.
-- Run it through scripts/psql.sh with the person made by POST /api/people, BEFORE seed_busy_photographer.py:
--   scripts/psql.sh -v ON_ERROR_STOP=1 -v person_id=<uuid> < scripts/seed_busy_photographer_gear.sql
-- The plans are made by seed_busy_photographer.py, which expects exactly this gear.
SET client_min_messages TO warning;
BEGIN;

-- ---------- adapters (the lens catalog ships none) ----------
-- Adapters are shared catalog rows, so an adapter an earlier run already made is reused, not made again.
CREATE TEMP TABLE new_adapter AS
SELECT gen_random_uuid() AS item_id, a.*
FROM (VALUES
  ('Canon',     'EF-EOS R Mount Adapter',       'Canon EF',   'Canon RF', 1.00, TRUE),
  ('Metabones', 'Canon EF to E-mount Smart V',  'Canon EF',   'Sony E',   1.00, TRUE),
  ('Fotodiox',  'Pro Nikon F to Sony E',        'Nikon F AF', 'Sony E',   1.00, FALSE),
  ('Generic',   'M42 to Sony E',                'M42',        'Sony E',   1.00, FALSE)
) AS a(maker, model, from_mount_name, to_mount_name, focal_multiplier, keeps_autofocus)
WHERE NOT EXISTS (
  SELECT 1 FROM gear.mount_adapter existing
  WHERE lower(existing.maker) = lower(a.maker) AND lower(existing.model) = lower(a.model)
);

INSERT INTO gear.item (item_id, gear_type) SELECT item_id, 'mount_adapter' FROM new_adapter;
INSERT INTO gear.mount_adapter (item_id, maker, model, from_mount_id, to_mount_id, focal_multiplier, keeps_autofocus, record_status, record_source)
SELECT na.item_id, na.maker, na.model, fm.mount_id, tm.mount_id, na.focal_multiplier, na.keeps_autofocus, 'accepted', 'user_submitted'
FROM new_adapter na
JOIN gear.mount fm ON fm.mount_name = na.from_mount_name
JOIN gear.mount tm ON tm.mount_name = na.to_mount_name;

-- ---------- owned gear ----------
CREATE TEMP TABLE owned_gear_choice (gear_type text, maker text, model text, is_default boolean);
INSERT INTO owned_gear_choice VALUES
  ('camera','Canon','EOS R5', TRUE),
  ('camera','Sony','ILCE-7RM5', FALSE),
  ('camera','Sony','ILCE-7M4', FALSE),
  ('camera','Fujifilm','GFX100S II', FALSE),
  ('lens','Canon','RF 24-70mm F2.8L IS USM', FALSE),
  ('lens','Canon','RF 70-200mm F2.8L IS USM', FALSE),
  ('lens','Sony','FE 24-70mm f/2.8 GM II', FALSE),
  ('lens','Sony','FE 85mm f/1.4 GM', FALSE),
  ('lens','Sony','FE 35mm f/1.4 GM (SEL35F14GM)', FALSE),
  ('lens','Fujifilm','GF110mmF2 R LM WR', FALSE),
  ('lens','Fujifilm','GF45mmF2.8 R WR', FALSE),
  ('lens','Canon','EF 85mm f/1.2L II USM', FALSE),
  ('lens','Canon','EF 16-35mm f/2.8L III USM', FALSE),
  ('lens','Nikon','AF-S Nikkor 70-200mm f/2.8E FL ED VR 164', FALSE),
  ('lens','KMZ','MC Helios-44M-4 58mm 1:2', FALSE);

INSERT INTO planner.person_gear (person_id, item_id, gear_type, quantity, is_default)
SELECT :'person_id'::uuid, c.item_id, 'camera', 1, ch.is_default
FROM owned_gear_choice ch JOIN gear.camera c ON c.maker = ch.maker AND c.model = ch.model
WHERE ch.gear_type = 'camera';
INSERT INTO planner.person_gear (person_id, item_id, gear_type, quantity, is_default)
SELECT :'person_id'::uuid, l.item_id, 'lens', 1, FALSE
FROM owned_gear_choice ch JOIN gear.lens l ON l.maker = ch.maker AND l.model = ch.model
WHERE ch.gear_type = 'lens';
INSERT INTO planner.person_gear (person_id, item_id, gear_type, quantity, is_default)
SELECT :'person_id'::uuid, adapter.item_id, 'mount_adapter', 1, FALSE
FROM gear.mount_adapter adapter
WHERE (lower(adapter.maker), lower(adapter.model)) IN (
  ('canon', 'ef-eos r mount adapter'), ('metabones', 'canon ef to e-mount smart v'),
  ('fotodiox', 'pro nikon f to sony e'), ('generic', 'm42 to sony e')
);

COMMIT;

SELECT 'owned_cameras' AS what, count(*) FROM planner.person_gear WHERE person_id = :'person_id'::uuid AND gear_type = 'camera'
UNION ALL SELECT 'owned_lenses', count(*) FROM planner.person_gear WHERE person_id = :'person_id'::uuid AND gear_type = 'lens'
UNION ALL SELECT 'owned_adapters', count(*) FROM planner.person_gear WHERE person_id = :'person_id'::uuid AND gear_type = 'mount_adapter';
