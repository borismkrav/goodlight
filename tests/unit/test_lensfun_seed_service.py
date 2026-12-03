"""Checks that `LensfunSeedService` reads Lensfun XML into one row per lens mount.

The seed is the catalog every person picks gear from, and `gear.lens`
requires a focal range and a widest aperture, so these tests also check
which Lensfun rows are left out and which name formats the aperture is read
from.
"""

from pathlib import Path

from database.seed.lensfun_seed_service import LensfunCatalog, LensfunSeedService

LENSFUN_XML = """<lensdatabase version="2">
    <mount><name>Canon RF</name></mount>
    <camera>
        <maker>Canon</maker>
        <model>Canon EOS R5</model>
        <model lang="en">EOS R5</model>
        <mount>Canon RF</mount>
        <cropfactor>1</cropfactor>
    </camera>
    <lens>
        <maker>Sigma</maker>
        <model>Sigma 35mm f/1.4 DG HSM | Art 012</model>
        <mount>Canon EF</mount>
        <mount>Nikon F AF</mount>
        <cropfactor>1</cropfactor>
    </lens>
    <lens>
        <maker>Canon</maker>
        <model>Canon RF 24-70mm</model>
        <mount>Canon RF</mount>
        <aperture min="2.8" max="22"/>
        <cropfactor>1</cropfactor>
    </lens>
</lensdatabase>
"""


def _parse(*, tmp_path: Path):
    """Write the sample XML and parse it."""
    xml_file = tmp_path / "sample.xml"
    xml_file.write_text(data=LENSFUN_XML, encoding="utf-8")
    return LensfunSeedService().parse_database_files(xml_files=[xml_file])


def test_camera_model_drops_the_maker_prefix(tmp_path: Path) -> None:
    """The maker has its own column, so `Canon EOS R5` is stored as `EOS R5`."""
    catalog = _parse(tmp_path=tmp_path)

    assert catalog.cameras[0].model == "EOS R5"
    assert catalog.cameras[0].model_aliases == []


def test_lens_listed_for_two_mounts_becomes_two_rows(tmp_path: Path) -> None:
    """The same Sigma lens in Canon EF and Nikon F AF is two different products."""
    catalog = _parse(tmp_path=tmp_path)

    sigma_rows = [lens for lens in catalog.lenses if lens.maker == "Sigma"]
    assert sorted(lens.mount_name for lens in sigma_rows) == ["Canon EF", "Nikon F AF"]


def test_focal_length_and_aperture_come_from_the_name_or_the_xml(tmp_path: Path) -> None:
    """A lens with no `<focal>` reads it from the name; `<aperture min>` wins when present."""
    catalog = _parse(tmp_path=tmp_path)

    sigma = next(lens for lens in catalog.lenses if lens.maker == "Sigma")
    zoom = next(lens for lens in catalog.lenses if lens.maker == "Canon")
    assert (sigma.focal_length_min_mm, sigma.focal_length_max_mm, sigma.max_aperture) == (35.0, 35.0, 1.4)
    assert (zoom.focal_length_min_mm, zoom.focal_length_max_mm, zoom.max_aperture) == (24.0, 70.0, 2.8)


def test_rendered_sql_quotes_single_quotes(tmp_path: Path) -> None:
    """A name with an apostrophe must not end the SQL string early."""
    service = LensfunSeedService()

    assert service._sql_text(text="O'Neil") == "'O''Neil'"


FILTERED_LENSFUN_XML = """<lensdatabase version="2">
    <camera>
        <maker>Canon</maker>
        <model>Canon PowerShot G7 X</model>
        <mount>canonG7X</mount>
        <cropfactor>2.7</cropfactor>
    </camera>
    <lens>
        <maker>Canon</maker>
        <model>fixed lens</model>
        <mount>canonG7X</mount>
        <cropfactor>2.7</cropfactor>
    </lens>
    <lens>
        <maker>Fujifilm</maker>
        <model>XF16-55mmF2.8 R LM WR</model>
        <mount>Fujifilm X</mount>
        <cropfactor>1.53</cropfactor>
    </lens>
    <lens>
        <maker>Zeiss</maker>
        <model>Batis 2.8/18</model>
        <mount>Sony E</mount>
        <focal value="18"/>
        <cropfactor>1</cropfactor>
    </lens>
    <lens>
        <maker>Viltrox</maker>
        <model>AF 56/1.4 XF</model>
        <mount>Fujifilm X</mount>
        <focal value="56"/>
        <cropfactor>1.53</cropfactor>
    </lens>
    <lens>
        <maker>Canon</maker>
        <model>Canon EF 300mm f/4L IS USM + 1.4x extender</model>
        <mount>Canon EF</mount>
        <cropfactor>1</cropfactor>
    </lens>
    <lens>
        <maker>Olympus</maker>
        <model>Olympus 9mm Body Cap Lens Fisheye</model>
        <mount>Micro 4/3 System</mount>
        <cropfactor>2</cropfactor>
    </lens>
</lensdatabase>
"""


def _parse_filtered_sample(*, tmp_path: Path) -> LensfunCatalog:
    """Write the sample with rows the seed must skip, and parse it."""
    xml_file = tmp_path / "filtered.xml"
    xml_file.write_text(data=FILTERED_LENSFUN_XML, encoding="utf-8")
    return LensfunSeedService().parse_database_files(xml_files=[xml_file])


def test_fixed_lens_camera_is_kept_without_its_built_in_lens(tmp_path: Path) -> None:
    """A lowercase mount such as `canonG7X` is a compact camera: the body is seeded, its lens is not."""
    catalog = _parse_filtered_sample(tmp_path=tmp_path)

    assert [camera.model for camera in catalog.cameras] == ["PowerShot G7 X"]
    assert all(lens.mount_name != "canonG7X" for lens in catalog.lenses)


def test_aperture_is_read_from_maker_and_zeiss_style_names(tmp_path: Path) -> None:
    """`16-55mmF2.8`, `2.8/18`, and `56/1.4` all give the widest aperture."""
    catalog = _parse_filtered_sample(tmp_path=tmp_path)

    apertures_by_maker = {lens.maker: lens.max_aperture for lens in catalog.lenses}
    assert apertures_by_maker == {"Fujifilm": 2.8, "Zeiss": 2.8, "Viltrox": 1.4}


def test_converter_rows_and_lenses_without_an_aperture_are_left_out(tmp_path: Path) -> None:
    """A lens with an extender attached, and a body cap with no f-number, are not seeded."""
    catalog = _parse_filtered_sample(tmp_path=tmp_path)

    seeded_makers = {lens.maker for lens in catalog.lenses}
    assert "Canon" not in seeded_makers
    assert "Olympus" not in seeded_makers
