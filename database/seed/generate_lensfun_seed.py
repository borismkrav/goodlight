"""Command that regenerates `R__gear.seed_lensfun.sql` from the Lensfun database.

Run `uv run python -m database.seed.generate_lensfun_seed` from the repository
root. It downloads the Lensfun XML files, parses them with
`LensfunSeedService`, and overwrites the migration. Review the diff and
commit it; Flyway applies it on the next migrate.
"""

import tempfile
from pathlib import Path

from database.seed.lensfun_seed_service import SEED_FILE_NAME, LensfunSeedService

SEED_MIGRATION_PATH = (
    Path(__file__).resolve().parents[1] / "migrations" / "gear" / "schemas" / SEED_FILE_NAME
)


def main() -> None:
    """Download, parse, and write the seed migration, then print row counts."""
    seed_service = LensfunSeedService()
    with tempfile.TemporaryDirectory() as temporary_directory:
        xml_files = seed_service.download_database_files(
            destination_directory=Path(temporary_directory)
        )
        catalog = seed_service.parse_database_files(xml_files=xml_files)
    SEED_MIGRATION_PATH.write_text(
        data=seed_service.render_seed_sql(catalog=catalog), encoding="utf-8"
    )
    print(
        f"Wrote {SEED_MIGRATION_PATH}: {len(catalog.mount_names)} mounts, "
        f"{len(catalog.cameras)} cameras, {len(catalog.lenses)} lenses."
    )


if __name__ == "__main__":
    main()
