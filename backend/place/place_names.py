"""The one rule for deciding whether two place names are the same name.

People type place names without their accents, and Claude copies what they
typed: "Belem" for Belém, "Sao Paulo" for São Paulo. Geocoders answer with the
accents. A plain case-insensitive comparison treats those as different names,
which once made the place lookup throw away every Belém in Brazil and Lisbon
and keep a village called Belem in Guinea-Bissau. Every comparison of place
names in the application goes through these functions, so the rule is the same
everywhere. The same module holds the rule that decides whether a search result
shares a word with what the person typed. They remember nothing between calls,
so they are plain functions.
"""

import re
import unicodedata


def normalize_place_name(*, place_name: str) -> str:
    """Return a place name with case, accents, and surrounding spaces removed.

    The name is split into base letters and accent marks (Unicode
    decomposition, NFKD), and the accent marks are dropped, so "Belém"
    becomes "belem". Use the result only to compare names, never to show or
    store one.

    Args:
        place_name: The name as the user or a geocoder wrote it.

    Returns:
        The comparison form of the name.
    """
    decomposed_name = unicodedata.normalize("NFKD", place_name)
    name_without_accent_marks = "".join(
        character
        for character in decomposed_name
        if not unicodedata.combining(character)
    )
    return name_without_accent_marks.casefold().strip()


def place_names_match(*, first_place_name: str, second_place_name: str) -> bool:
    """Say whether two place names are the same name, ignoring case and accents.

    Args:
        first_place_name: One name.
        second_place_name: The other name.

    Returns:
        True when "Belem" and "Belém", or "LISBON" and "Lisbon", are compared.
    """
    first_comparison_form = normalize_place_name(place_name=first_place_name)
    second_comparison_form = normalize_place_name(place_name=second_place_name)
    return first_comparison_form == second_comparison_form


MINIMUM_MEANINGFUL_WORD_CHARACTERS = 3

# Unicode decomposition (NFKD) leaves these letters whole, so "Tromso" would
# not match "Tromsø". Each is written here as the plain letters people type.
_PLAIN_LETTERS_FOR_UNDECOMPOSABLE_LETTERS = str.maketrans(
    {
        "ø": "o",
        "æ": "ae",
        "œ": "oe",
        "ß": "ss",
        "đ": "d",
        "ð": "d",
        "ł": "l",
        "þ": "th",
        "ı": "i",
    }
)


def place_text_contains_a_meaningful_query_word(*, place_text: str, query: str) -> bool:
    """Say whether a search result's text contains at least one meaningful word the person typed.

    A fuzzy place search always answers with its nearest guesses. Typing
    "Lyngen Alps" returned addresses in Alaska that share no word with the
    query, and offering them lets the person pick a wrong place. A
    meaningful word is a word of `MINIMUM_MEANINGFUL_WORD_CHARACTERS` or more
    characters, and it counts as found when it appears anywhere inside the
    result's text, so the half-typed "mia" still finds "Miami". Case, accents,
    and letters such as "ø" are ignored.

    The rule cannot judge two cases, and keeps the result in both. A query
    with no meaningful word, such as "ny", has nothing to compare. A query
    written in another alphabet, such as "東京タワー", cannot be compared with
    results that the search labels in English.

    Args:
        place_text: The result's name and address, written as one text.
        query: What the person typed.

    Returns:
        False only when the query has meaningful words, all of them in the
        Latin alphabet, and none appears in `place_text`.
    """
    comparison_query = _fold_to_plain_letters(text=query)
    query_words = re.findall(pattern=r"\w+", string=comparison_query)
    if not all(word.isascii() for word in query_words):
        return True
    meaningful_words = [
        word for word in query_words if len(word) >= MINIMUM_MEANINGFUL_WORD_CHARACTERS
    ]
    if not meaningful_words:
        return True
    comparison_place_text = _fold_to_plain_letters(text=place_text)
    return any(word in comparison_place_text for word in meaningful_words)


def _fold_to_plain_letters(*, text: str) -> str:
    """Return `text` in the comparison form of `normalize_place_name`, with "ø" and similar letters made plain."""
    return normalize_place_name(place_name=text).translate(
        _PLAIN_LETTERS_FOR_UNDECOMPOSABLE_LETTERS
    )
