"""Checks `clean_reference_tags`, the one rule that turns typed tags into stored tags.

The tag filter on the Moodboard tab compares tags with plain equality, so every
spelling the person might type for one idea has to become one stored string. A
wrong rule here would show "Golden Hour" and "golden hour" as two filters, or
let a picture carry more tags than its tile can show.
"""

import pytest

from backend.schemas.plan_reference_models import (
    MAXIMUM_TAGS_PER_REFERENCE,
    ORIGINAL_FILE_NAME_MAX_LENGTH,
    TAG_MAX_LENGTH,
    clean_original_file_name,
    clean_reference_tags,
)


def test_tags_are_trimmed_and_lowercased() -> None:
    """Capital letters and spaces around a tag do not make a new tag."""
    cleaned_tags = clean_reference_tags(typed_tags=["  Golden Hour ", "POSE"])

    assert cleaned_tags == ["golden hour", "pose"]


def test_a_leading_hash_is_removed() -> None:
    """People type "#pose" out of habit, and it is the same tag as "pose"."""
    assert clean_reference_tags(typed_tags=["#pose", "##light"]) == ["pose", "light"]


def test_spaces_inside_a_tag_collapse_to_one() -> None:
    """"golden  hour" and "golden hour" are the same tag."""
    assert clean_reference_tags(typed_tags=["golden   hour"]) == ["golden hour"]


def test_empty_and_repeated_tags_are_dropped_in_first_seen_order() -> None:
    """A blank tag is nothing, and a repeat keeps the place of its first appearance."""
    cleaned_tags = clean_reference_tags(typed_tags=["pose", "", "#", "light", "Pose"])

    assert cleaned_tags == ["pose", "light"]


def test_a_tag_longer_than_the_limit_is_refused() -> None:
    """A long tag would not fit its chip."""
    with pytest.raises(ValueError, match="at most 24"):
        clean_reference_tags(typed_tags=["x" * (TAG_MAX_LENGTH + 1)])


def test_a_tag_exactly_at_the_limit_is_kept() -> None:
    """The length limit is inclusive."""
    long_tag = "x" * TAG_MAX_LENGTH

    assert clean_reference_tags(typed_tags=[long_tag]) == [long_tag]


def test_more_tags_than_the_limit_are_refused() -> None:
    """The database allows 8 tags per picture."""
    typed_tags = [f"tag {tag_number}" for tag_number in range(MAXIMUM_TAGS_PER_REFERENCE + 1)]

    with pytest.raises(ValueError, match="at most 8"):
        clean_reference_tags(typed_tags=typed_tags)


def test_repeats_do_not_count_toward_the_limit() -> None:
    """Nine typed tags that are really eight distinct ones are accepted."""
    typed_tags = [f"tag {tag_number}" for tag_number in range(MAXIMUM_TAGS_PER_REFERENCE)]
    typed_tags.append("TAG 0")

    assert len(clean_reference_tags(typed_tags=typed_tags)) == MAXIMUM_TAGS_PER_REFERENCE


def test_a_file_name_loses_the_folder_path_a_browser_may_send() -> None:
    """Only the last part is the file's own name, which later picks are compared with."""
    assert clean_original_file_name(uploaded_file_name="Shoot day/IMG_4021.jpg") == "IMG_4021.jpg"
    assert clean_original_file_name(uploaded_file_name="C:\\Photos\\IMG_4021.jpg") == "IMG_4021.jpg"


def test_a_missing_file_name_is_an_empty_string() -> None:
    """A request with no name stores an empty name, which never matches a picked file."""
    assert clean_original_file_name(uploaded_file_name=None) == ""


def test_a_file_name_is_trimmed_and_cut_to_the_column_length() -> None:
    """A name longer than the column allows is cut instead of failing the upload."""
    long_name = "a" * (ORIGINAL_FILE_NAME_MAX_LENGTH + 10)

    assert clean_original_file_name(uploaded_file_name="  look.png ") == "look.png"
    assert len(clean_original_file_name(uploaded_file_name=long_name)) == ORIGINAL_FILE_NAME_MAX_LENGTH
