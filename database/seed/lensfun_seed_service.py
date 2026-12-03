"""Turn the Lensfun database into a Flyway repeatable migration.

Lensfun (https://github.com/lensfun/lensfun) is an open database of camera
bodies and lenses with their mounts, published as XML files. This module
reads those files and writes `R__gear.seed_lensfun.sql`, a migration that
calls `gear.insert_mount`, `gear.insert_camera`, and `gear.insert_lens` for
every row. Generating a migration keeps the catalog in version control and
lets `make dbrefresh` build a complete database with no runtime download.
The stored functions are find-or-create, so re-running the migration never
creates a duplicate.

A lens that Lensfun lists for several mounts becomes one row per mount,
because a lens in a different mount is a different product. Fixed-lens
cameras, such as a Ricoh GR or a Fujifilm X100, are seeded, because people
shoot with them, but their built-in lenses are left out: Lensfun lists a
built-in lens on a mount of its own, and nobody owns it apart from the camera.
A row for a lens with a teleconverter attached, or for a converter on its
own, is left out too, because it is not a product a person owns and the bare
lens has its own row. A lens whose focal length or widest aperture cannot be
read is also left out, because `gear.lens` requires both.
"""

import io
import re
import tarfile
from pathlib import Path
from xml.etree import ElementTree

import httpx
from pydantic import BaseModel, Field

LENSFUN_ARCHIVE_URL = "https://codeload.github.com/lensfun/lensfun/tar.gz/refs/heads/master"
LENSFUN_DATABASE_ARCHIVE_PATH = "data/db/"
SEED_FILE_NAME = "R__gear.seed_lensfun.sql"
RECORD_SOURCE = "lensfun"
DOWNLOAD_TIMEOUT_SECONDS = 120.0

# "35mm" or "24-70mm" inside a lens model name.
FOCAL_LENGTH_IN_NAME = re.compile(
    r"(\d+(?:\.\d+)?)(?:\s*-\s*(\d+(?:\.\d+)?))?\s*mm", flags=re.IGNORECASE
)
# "f/1.4", "F1.4", "f/4-5.6", "1:2.8", "16-55mmF2.8", or the cine "T1.5"
# inside a lens model name. The first number is the widest aperture, which is
# the smallest f-number. A T-stop is the measured light a lens lets through
# and is a little higher than its f-number, so it is close enough to stand in
# for a cine lens that is only named by its T-stop.
APERTURE_IN_NAME = re.compile(
    r"(?:(?:\b|(?<=mm))f\s?/?\s?|\b1:|\bt(?=\d))(\d+(?:\.\d+)?)",
    flags=re.IGNORECASE,
)
# Zeiss and other makers write "2.8/18" (aperture/focal length) or Viltrox
# "56/1.4" (focal length/aperture). The side that equals the focal length
# says which side is the aperture.
APERTURE_FOCAL_PAIR_IN_NAME = re.compile(
    r"(?<![\d.])(\d+(?:\.\d+)?)\s?/\s?(\d+(?:\.\d+)?)(?![\d.])"
)
# "+ 1.4x converter", "+ 1.4× conv.", "+ TC14B teleconverter", or "ultra wide
# converter" inside a lens model name. Such a row describes a lens with a
# converter attached, or a converter on its own, not a lens a person buys.
CONVERTER_IN_NAME = re.compile(
    r"\+\s*\d+(?:\.\d+)?\s*[x×]|converter", flags=re.IGNORECASE
)
PLAUSIBLE_FOCAL_LENGTH_MM = (1.0, 2000.0)
PLAUSIBLE_MAX_APERTURE = (0.7, 64.0)


class SeedCamera(BaseModel):
    """One camera row to seed.

    Attributes:
        maker: Manufacturer.
        model: Model name with the maker prefix removed.
        model_aliases: Other spellings Lensfun lists for the model.
        mount_name: The mount of the body.
        crop_factor: Sensor crop factor.
    """

    maker: str
    model: str
    model_aliases: list[str] = Field(default_factory=list)
    mount_name: str
    crop_factor: float


class SeedLens(BaseModel):
    """One lens-in-one-mount row to seed.

    Attributes:
        maker: Manufacturer.
        model: Model name with the maker prefix removed.
        model_aliases: Other spellings Lensfun lists for the model.
        mount_name: The one mount this row is for.
        crop_factor: Crop factor Lensfun lists for the lens, or null.
        focal_length_min_mm: Shortest focal length.
        focal_length_max_mm: Longest focal length.
        max_aperture: Smallest f-number.
    """

    maker: str
    model: str
    model_aliases: list[str] = Field(default_factory=list)
    mount_name: str
    crop_factor: float | None = None
    focal_length_min_mm: float
    focal_length_max_mm: float
    max_aperture: float


class LensfunCatalog(BaseModel):
    """Everything read from the Lensfun XML files.

    Attributes:
        mount_names: Every mount name, sorted.
        cameras: Camera rows, de-duplicated by maker, model, and mount.
        lenses: Lens rows, de-duplicated by maker, model, and mount.
    """

    mount_names: list[str]
    cameras: list[SeedCamera]
    lenses: list[SeedLens]


class LensfunSeedService:
    """Download, parse, and render the Lensfun catalog as SQL."""

    def download_database_files(self, *, destination_directory: Path) -> list[Path]:
        """Download the Lensfun repository archive and extract its XML files.

        Args:
            destination_directory: Where the XML files are written.

        Returns:
            The extracted XML files, sorted by name.
        """
        response = httpx.get(
            url=LENSFUN_ARCHIVE_URL,
            follow_redirects=True,
            timeout=DOWNLOAD_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        destination_directory.mkdir(parents=True, exist_ok=True)
        extracted_files: list[Path] = []
        with tarfile.open(fileobj=io.BytesIO(response.content), mode="r:gz") as archive:
            for member in archive.getmembers():
                _, _, path_inside_repository = member.name.partition("/")
                is_database_file = (
                    path_inside_repository.startswith(LENSFUN_DATABASE_ARCHIVE_PATH)
                    and path_inside_repository.endswith(".xml")
                )
                if not is_database_file:
                    continue
                extracted_file = destination_directory / Path(path_inside_repository).name
                extracted_file.write_bytes(archive.extractfile(member=member).read())
                extracted_files.append(extracted_file)
        return sorted(extracted_files)

    def parse_database_files(self, *, xml_files: list[Path]) -> LensfunCatalog:
        """Read mounts, cameras, and lenses out of the XML files.

        Args:
            xml_files: The Lensfun database files.

        Returns:
            The catalog with duplicates removed.
        """
        mount_names: set[str] = set()
        cameras_by_key: dict[tuple[str, str, str], SeedCamera] = {}
        lenses_by_key: dict[tuple[str, str, str], SeedLens] = {}
        for xml_file in xml_files:
            root = ElementTree.parse(source=xml_file).getroot()
            for mount_element in root.findall(path="mount"):
                mount_names.add(self._text_of(parent=mount_element, tag="name"))
            for camera_element in root.findall(path="camera"):
                camera = self._parse_camera(camera_element=camera_element)
                if camera is None:
                    continue
                mount_names.add(camera.mount_name)
                camera_key = (
                    camera.maker.lower(),
                    camera.model.lower(),
                    camera.mount_name.lower(),
                )
                cameras_by_key.setdefault(camera_key, camera)
            for lens_element in root.findall(path="lens"):
                for lens in self._parse_lens_in_each_mount(lens_element=lens_element):
                    mount_names.add(lens.mount_name)
                    lens_key = (
                        lens.maker.lower(),
                        lens.model.lower(),
                        lens.mount_name.lower(),
                    )
                    lenses_by_key.setdefault(lens_key, lens)
        return LensfunCatalog(
            mount_names=sorted(mount_names),
            cameras=sorted(
                cameras_by_key.values(),
                key=lambda camera: (camera.maker, camera.model, camera.mount_name),
            ),
            lenses=sorted(
                lenses_by_key.values(),
                key=lambda lens: (lens.maker, lens.model, lens.mount_name),
            ),
        )

    def render_seed_sql(self, *, catalog: LensfunCatalog) -> str:
        """Render the catalog as the text of the repeatable migration.

        Args:
            catalog: The parsed catalog.

        Returns:
            SQL that calls the find-or-create functions once per row.
        """
        mount_rows = ",\n    ".join(
            f"({self._sql_text(text=mount_name)})" for mount_name in catalog.mount_names
        )
        camera_rows = ",\n    ".join(
            f"({self._sql_text(text=camera.maker)}, {self._sql_text(text=camera.model)}, {self._sql_text_array(texts=camera.model_aliases)}, {self._sql_text(text=camera.mount_name)}, {camera.crop_factor}::numeric)"
            for camera in catalog.cameras
        )
        lens_rows = ",\n    ".join(
            f"({self._sql_text(text=lens.maker)}, {self._sql_text(text=lens.model)}, {self._sql_text_array(texts=lens.model_aliases)}, {self._sql_text(text=lens.mount_name)}, {self._sql_number(number=lens.crop_factor)}, {self._sql_number(number=lens.focal_length_min_mm)}, {self._sql_number(number=lens.focal_length_max_mm)}, {self._sql_number(number=lens.max_aperture)})"
            for lens in catalog.lenses
        )
        return f"""-- Generated by database/seed/generate_lensfun_seed.py from the Lensfun database
-- (https://github.com/lensfun/lensfun, data licensed CC BY-SA 3.0). Do not edit by hand.
-- Repeatable migration: `gear.insert_*` are find-or-create, so a rerun adds nothing twice.
-- Sorts after every `gear.*` constraint and function script, so the functions exist when this runs.

SELECT gear.insert_mount(seed_mount.mount_name, '{RECORD_SOURCE}')
FROM (VALUES
    {mount_rows}
) AS seed_mount (mount_name);

SELECT gear.insert_camera(
    seed_camera.maker,
    seed_camera.model,
    seed_camera.model_aliases,
    seed_camera.mount_name,
    seed_camera.crop_factor,
    '{RECORD_SOURCE}'
)
FROM (VALUES
    {camera_rows}
) AS seed_camera (maker, model, model_aliases, mount_name, crop_factor);

SELECT gear.insert_lens(
    seed_lens.maker,
    seed_lens.model,
    seed_lens.model_aliases,
    seed_lens.mount_name,
    seed_lens.crop_factor,
    seed_lens.focal_length_min_mm,
    seed_lens.focal_length_max_mm,
    seed_lens.max_aperture,
    '{RECORD_SOURCE}'
)
FROM (VALUES
    {lens_rows}
) AS seed_lens (
    maker, model, model_aliases, mount_name, crop_factor,
    focal_length_min_mm, focal_length_max_mm, max_aperture
);
"""

    def _parse_camera(self, *, camera_element: ElementTree.Element) -> SeedCamera | None:
        """Read one `<camera>` element, or None when it lacks a required child.

        A fixed-lens camera is kept. Its mount is the one Lensfun gives its
        built-in lens, such as `canonG7X`, so no catalog lens fits it.

        Args:
            camera_element: The XML element.
        """
        maker = self._text_of(parent=camera_element, tag="maker")
        mount_name = self._text_of(parent=camera_element, tag="mount")
        crop_text = self._text_of(parent=camera_element, tag="cropfactor")
        model_texts = self._all_texts_of(parent=camera_element, tag="model")
        if not (maker and mount_name and crop_text and model_texts):
            return None
        model, aliases = self._split_model_and_aliases(
            maker=maker, model_texts=model_texts
        )
        return SeedCamera(
            maker=maker,
            model=model,
            model_aliases=aliases,
            mount_name=mount_name,
            crop_factor=float(crop_text),
        )

    def _parse_lens_in_each_mount(
        self, *, lens_element: ElementTree.Element
    ) -> list[SeedLens]:
        """Read one `<lens>` element into one row per interchangeable mount it lists.

        A fixed-lens mount is dropped (see `_is_fixed_lens_mount`). The whole
        lens is dropped when a name describes a converter (see
        `CONVERTER_IN_NAME`), or when its focal range or its widest aperture
        cannot be read, because `gear.lens` requires both and a catalog row
        with a guessed value would show the person a wrong spec.

        Args:
            lens_element: The XML element.
        """
        maker = self._text_of(parent=lens_element, tag="maker")
        model_texts = self._all_texts_of(parent=lens_element, tag="model")
        all_mount_names = self._all_texts_of(parent=lens_element, tag="mount")
        interchangeable_mount_names = [
            mount_name
            for mount_name in all_mount_names
            if not self._is_fixed_lens_mount(mount_name=mount_name)
        ]
        if not (maker and model_texts and interchangeable_mount_names):
            return []
        names_describing_a_converter = [
            model_text
            for model_text in model_texts
            if CONVERTER_IN_NAME.search(string=model_text) is not None
        ]
        if names_describing_a_converter:
            return []
        focal_length_min_mm, focal_length_max_mm = self._read_focal_range(
            lens_element=lens_element, model_text=model_texts[0]
        )
        if focal_length_min_mm is None or focal_length_max_mm is None:
            return []
        max_aperture = self._read_max_aperture(
            lens_element=lens_element,
            model_texts=model_texts,
            focal_length_min_mm=focal_length_min_mm,
            focal_length_max_mm=focal_length_max_mm,
        )
        if max_aperture is None:
            return []
        model, aliases = self._split_model_and_aliases(
            maker=maker, model_texts=model_texts
        )
        crop_text = self._text_of(parent=lens_element, tag="cropfactor")
        return [
            SeedLens(
                maker=maker,
                model=model,
                model_aliases=aliases,
                mount_name=mount_name,
                crop_factor=float(crop_text) if crop_text else None,
                focal_length_min_mm=focal_length_min_mm,
                focal_length_max_mm=focal_length_max_mm,
                max_aperture=max_aperture,
            )
            for mount_name in interchangeable_mount_names
        ]

    def _is_fixed_lens_mount(self, *, mount_name: str) -> bool:
        """Return True when `mount_name` is the built-in lens of a fixed-lens camera.

        The Lensfun manual says that mount names of fixed-lens cameras, and
        only those, start with a lowercase letter, such as `canonIxus400` or
        `goProHero4`. Interchangeable mounts start with a capital letter, such
        as `Sony E`.

        Args:
            mount_name: The mount name as Lensfun lists it.
        """
        return mount_name[:1].islower()

    def _read_focal_range(
        self, *, lens_element: ElementTree.Element, model_text: str
    ) -> tuple[float | None, float | None]:
        """Find the focal range of a lens, trying three sources in order.

        Most Lensfun lenses have no `<focal>` element, so the range is read
        from, in order: the `<focal>` element, the model name (`24-70mm`),
        and the `focal` values of the calibration rows. A lens with none of
        these gets null, and the caller leaves it out of the seed.

        Args:
            lens_element: The lens XML element.
            model_text: The model name as Lensfun lists it.
        """
        focal_element = lens_element.find(path="focal")
        if focal_element is not None:
            if "value" in focal_element.attrib:
                focal_value = float(focal_element.attrib["value"])
                return focal_value, focal_value
            if "min" in focal_element.attrib and "max" in focal_element.attrib:
                return (
                    float(focal_element.attrib["min"]),
                    float(focal_element.attrib["max"]),
                )
        name_match = FOCAL_LENGTH_IN_NAME.search(string=model_text)
        if name_match is not None:
            shortest = float(name_match.group(1))
            longest = float(name_match.group(2) or name_match.group(1))
            if self._is_plausible(value=shortest, bounds=PLAUSIBLE_FOCAL_LENGTH_MM):
                return min(shortest, longest), max(shortest, longest)
        calibration_focals = [
            float(element.attrib["focal"])
            for element in lens_element.iter()
            if "focal" in element.attrib
        ]
        if calibration_focals:
            return min(calibration_focals), max(calibration_focals)
        return None, None

    def _read_max_aperture(
        self,
        *,
        lens_element: ElementTree.Element,
        model_texts: list[str],
        focal_length_min_mm: float,
        focal_length_max_mm: float,
    ) -> float | None:
        """Find the smallest f-number of a lens, trying three sources in order.

        The sources are the `<aperture>` element, the lens names, and the
        smallest `aperture` value in the calibration rows. Every name is
        tried, not only the first, because Lensfun often lists the
        manufacturer's spelling (`XF16-55mmF2.8`) first and a plainer one
        (`XF 16-55mm f/2.8`) as an alias.

        Args:
            lens_element: The lens XML element.
            model_texts: Every model name Lensfun lists for the lens.
            focal_length_min_mm: The shortest focal length already read.
            focal_length_max_mm: The longest focal length already read.

        Returns:
            The smallest f-number, or None when no source states it.
        """
        aperture_element = lens_element.find(path="aperture")
        if aperture_element is not None:
            if "min" in aperture_element.attrib:
                return float(aperture_element.attrib["min"])
            if "value" in aperture_element.attrib:
                return float(aperture_element.attrib["value"])
        for model_text in model_texts:
            named_aperture = self._read_aperture_from_name(
                model_text=model_text,
                focal_length_min_mm=focal_length_min_mm,
                focal_length_max_mm=focal_length_max_mm,
            )
            if named_aperture is not None:
                return named_aperture
        calibration_apertures = [
            float(element.attrib["aperture"])
            for element in lens_element.iter()
            if "aperture" in element.attrib
        ]
        if calibration_apertures:
            return min(calibration_apertures)
        return None

    def _read_aperture_from_name(
        self,
        *,
        model_text: str,
        focal_length_min_mm: float,
        focal_length_max_mm: float,
    ) -> float | None:
        """Read the widest aperture written in one lens name, or None.

        The f-number forms (`f/1.4`, `F2.8`, `1:2.8`, `T1.5`) are tried first.
        Then an "aperture/focal length" pair such as `2.8/18` or `56/1.4` is
        tried. In a pair, the side equal to the focal length is the focal
        length, so the other side is the aperture. A pair where neither side
        is the focal length, such as a part number, is ignored.

        Args:
            model_text: One model name of the lens.
            focal_length_min_mm: The shortest focal length of the lens.
            focal_length_max_mm: The longest focal length of the lens.
        """
        f_number_match = APERTURE_IN_NAME.search(string=model_text)
        if f_number_match is not None:
            named_aperture = float(f_number_match.group(1))
            if self._is_plausible(value=named_aperture, bounds=PLAUSIBLE_MAX_APERTURE):
                return named_aperture
        lens_focal_lengths = {focal_length_min_mm, focal_length_max_mm}
        for pair_match in APERTURE_FOCAL_PAIR_IN_NAME.finditer(string=model_text):
            first_number = float(pair_match.group(1))
            second_number = float(pair_match.group(2))
            if second_number in lens_focal_lengths:
                candidate_aperture = first_number
            elif first_number in lens_focal_lengths:
                candidate_aperture = second_number
            else:
                continue
            if self._is_plausible(value=candidate_aperture, bounds=PLAUSIBLE_MAX_APERTURE):
                return candidate_aperture
        return None

    def _is_plausible(self, *, value: float, bounds: tuple[float, float]) -> bool:
        """Return True when `value` lies within `bounds`, inclusive.

        A model name can hold a number that is not a focal length or an
        aperture, such as a part number.

        Args:
            value: The number read from text.
            bounds: The smallest and largest accepted values.
        """
        return bounds[0] <= value <= bounds[1]

    def _split_model_and_aliases(
        self, *, maker: str, model_texts: list[str]
    ) -> tuple[str, list[str]]:
        """Choose the model name and list the other spellings as aliases.

        The first `<model>` is the model. The maker prefix is removed from
        every spelling, because the catalog stores the maker in its own
        column and a search joins the two.

        Args:
            maker: The manufacturer.
            model_texts: Every `<model>` text in file order.
        """
        stripped_texts = [
            self._strip_maker_prefix(maker=maker, model_text=model_text)
            for model_text in model_texts
        ]
        model = stripped_texts[0]
        aliases: list[str] = []
        for alias in stripped_texts[1:]:
            if alias.lower() != model.lower() and alias not in aliases:
                aliases.append(alias)
        return model, aliases

    def _strip_maker_prefix(self, *, maker: str, model_text: str) -> str:
        """Remove a leading maker name from a model name.

        Args:
            maker: The manufacturer.
            model_text: The model name as Lensfun lists it.
        """
        prefix = maker + " "
        if model_text.lower().startswith(prefix.lower()):
            return model_text[len(prefix):].strip()
        return model_text.strip()

    def _text_of(self, *, parent: ElementTree.Element, tag: str) -> str:
        """Return the stripped text of the first child `tag`, or an empty string.

        Args:
            parent: The element to look in.
            tag: The child tag name.
        """
        child = parent.find(path=tag)
        if child is None or child.text is None:
            return ""
        return child.text.strip()

    def _all_texts_of(self, *, parent: ElementTree.Element, tag: str) -> list[str]:
        """Return the stripped, non-empty text of every child `tag`.

        Args:
            parent: The element to look in.
            tag: The child tag name.
        """
        return [
            child.text.strip()
            for child in parent.findall(path=tag)
            if child.text and child.text.strip()
        ]

    def _sql_text(self, *, text: str) -> str:
        """Return `text` as a single-quoted SQL literal.

        Args:
            text: The value to quote.
        """
        return "'" + text.replace("'", "''") + "'"

    def _sql_text_array(self, *, texts: list[str]) -> str:
        """Return `texts` as a `text[]` expression.

        Args:
            texts: The values to put in the array.
        """
        if not texts:
            return "ARRAY[]::text[]"
        quoted_texts = ", ".join(self._sql_text(text=text) for text in texts)
        return f"ARRAY[{quoted_texts}]::text[]"

    def _sql_number(self, *, number: float | None) -> str:
        """Return `number` as a numeric SQL expression, or a typed NULL.

        Args:
            number: The value, or None.
        """
        if number is None:
            return "NULL::numeric"
        return f"{number}::numeric"
