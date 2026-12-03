"""Checks `place_names_match`, the one rule for comparing place names.

People type names without accents and in any case, and geocoders answer with
the accents. A wrong rule made "Belem" miss every Belém and store a village
in Guinea-Bissau. The same file checks the rule that drops a search result
sharing no word with what was typed.
"""

from backend.place.place_names import (
    normalize_place_name,
    place_names_match,
    place_text_contains_a_meaningful_query_word,
)


def test_a_name_typed_without_its_accents_matches_the_accented_name() -> None:
    """"Belem" and "Sao Paulo" are the places the geocoder calls Belém and São Paulo."""
    assert place_names_match(first_place_name="Belem", second_place_name="Belém")
    assert place_names_match(first_place_name="sao paulo", second_place_name="São Paulo")


def test_different_names_do_not_match() -> None:
    """Ignoring accents does not make two different names equal."""
    assert not place_names_match(first_place_name="Belem", second_place_name="Bethlehem")


def test_the_comparison_form_drops_case_accents_and_surrounding_spaces() -> None:
    """The comparison form is only for comparing, so it may lose the accents."""
    assert normalize_place_name(place_name="  Belém ") == "belem"


def test_a_result_with_no_word_from_the_query_is_dropped() -> None:
    """"Lyngen Alps" returned Alaska addresses that share nothing with the query."""
    assert not place_text_contains_a_meaningful_query_word(
        place_text="Kodiak Road, Kodiak, Alaska, United States", query="Lyngen Alps"
    )


def test_a_half_typed_word_finds_the_full_word_ignoring_case_and_accents() -> None:
    """"mia" is the start of Miami, and "tromso" is Tromsø, which has no accent mark to strip."""
    assert place_text_contains_a_meaningful_query_word(
        place_text="3251 South Miami Avenue, Miami, Florida", query="3251 s mia"
    )
    assert place_text_contains_a_meaningful_query_word(
        place_text="Tromsø, Troms, Norway", query="TROMSO"
    )


def test_one_shared_word_is_enough() -> None:
    """A landmark found by one of two typed words is still the place the person means."""
    assert place_text_contains_a_meaningful_query_word(
        place_text="Lyngen Alps, Troms, Norway", query="Lyngen Alps viewpoint"
    )


def test_a_query_with_nothing_to_compare_keeps_every_result() -> None:
    """"ny" is too short to judge, and Japanese cannot be compared with English labels."""
    assert place_text_contains_a_meaningful_query_word(place_text="Albany, New York", query="ny")
    assert place_text_contains_a_meaningful_query_word(
        place_text="Tokyo Tower, Tokyo, Japan", query="東京タワー"
    )
