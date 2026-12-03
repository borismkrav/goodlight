-- Insert the other names of catalog mounts into `gear.mount_alias`.
--
-- Each row maps a name people or Lensfun use to the catalog mount it means.
-- The mount is created first with `gear.insert_mount`, which is
-- find-or-create, because this script runs before the Lensfun seed: Flyway
-- runs repeatable scripts in the order of their descriptions, and
-- "gear.mount alias seed" sorts before "gear.seed lensfun". Running first is
-- the point, because the Lensfun seed then sends "Pentak K", "Micro 4/3", and
-- "Sigma" through `gear.insert_mount`, which finds these aliases and stores
-- those lenses on `Pentax K`, `Micro 4/3 System`, and `Sigma SA`.
--
-- Only names that the normalizing rule in `GearReviewService` cannot match
-- belong here. That rule already ignores case, punctuation, and the words
-- "mount" and "system", so "Sony E-mount" and "Nikon Z mount" need no row.
--
-- To add an alias, add a row to the VALUES list with the alias and the exact
-- catalog name of the mount. `ON CONFLICT DO NOTHING` keeps a re-run from
-- adding a row twice.

WITH seed_alias (alias_name, mount_name) AS (
    VALUES
        ('E', 'Sony E'),
        ('FE', 'Sony E'),
        ('Sony FE', 'Sony E'),
        ('NEX', 'Sony E'),
        ('A', 'Sony Alpha'),
        ('Sony A', 'Sony Alpha'),
        ('RF', 'Canon RF'),
        ('RF-S', 'Canon RF'),
        ('Canon RF-S', 'Canon RF'),
        ('EF', 'Canon EF'),
        ('EF-S', 'Canon EF-S'),
        ('EF-M', 'Canon EF-M'),
        ('Z', 'Nikon Z'),
        ('Nikon 1', 'Nikon CX'),
        ('X', 'Fujifilm X'),
        ('Fuji X', 'Fujifilm X'),
        ('GFX', 'Fujifilm G'),
        ('Fuji G', 'Fujifilm G'),
        ('Fujifilm GF', 'Fujifilm G'),
        ('Micro 4/3', 'Micro 4/3 System'),
        ('M4/3', 'Micro 4/3 System'),
        ('Micro Four Thirds', 'Micro 4/3 System'),
        ('MFT', 'Micro 4/3 System'),
        ('M43', 'Micro 4/3 System'),
        ('Four Thirds', '4/3 System'),
        ('L', 'Leica L'),
        ('Panasonic L', 'Leica L'),
        ('Sigma L', 'Leica L'),
        ('Leica SL', 'Leica L'),
        ('Leica T', 'Leica L'),
        ('Leica TL', 'Leica L'),
        ('Pentak K', 'Pentax K'),
        ('PK', 'Pentax K'),
        ('Sigma', 'Sigma SA'),
        ('Hasselblad XCD', 'Hasselblad X'),
        ('Samsung NX-M', 'Samsung NX mini')
)
INSERT INTO gear.mount_alias (alias_name, mount_id)
SELECT seed_alias.alias_name, target_mount.mount_id
FROM seed_alias
CROSS JOIN LATERAL gear.insert_mount(seed_alias.mount_name, 'lensfun') AS target_mount
ON CONFLICT DO NOTHING;
