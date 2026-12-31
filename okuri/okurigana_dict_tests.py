"""Cases for `get_part_of_speech`, run with pytest from `anki_shared/`:

    python -m pytest jp_text_processing/okuri/okurigana_dict_tests.py

A case's id is the verb, `kanji[kanji_reading]okurigana`, and the expected value the part of speech
that its okurigana is looked up by.
"""

import json
from pathlib import Path

import pytest

from .okurigana_dict import (
    GODAN_WRITTEN_AS_ICHIDAN,
    ICHIDAN_WRITTEN_AS_GODAN,
    get_part_of_speech,
)

KANJI_DATA_PATH = Path(__file__).parent.parent / "kanji" / "all_kanji_data.json"

# (kanji, kanji_reading, okurigana, part of speech)
VERBS = [
    # The okurigana tells: an ichidan verb has the kana before the る in it, a godan verb hasn't
    ("落", "お", "ちる", "v1"),
    ("食", "た", "べる", "v1"),
    ("走", "はし", "る", "v5r"),
    ("取", "と", "る", "v5r"),
    # It can't when the kanji has no more than that one kana
    ("寝", "ね", "る", "v1"),
    ("練", "ね", "る", "v5r"),
    ("出", "で", "る", "v1"),
    ("診", "み", "る", "v1"),
    ("着", "き", "る", "v1"),
    ("切", "き", "る", "v5r"),
    ("経", "へ", "る", "v1"),
    ("減", "へ", "る", "v5r"),
    # Two verbs with the same kanji and okurigana
    ("居", "い", "る", "v1"),
    ("居", "お", "る", "v5r"),
    ("得", "え", "る", "v1"),
    ("得", "う", "る", "v5r"),
    # 来る is irregular, 来[きた]る isn't
    ("来", "く", "る", "vk"),
    ("来", "き", "る", "vk"),
    ("来", "こ", "る", "vk"),
    ("來", "こ", "る", "vk"),
    ("来", "きた", "る", "v5r"),
    # Written against the rule
    ("混", "ま", "じる", "v5r"),
    ("混", "ま", "ぜる", "v1"),
    ("詫", "わび", "る", "v1"),
    ("耽", "ふ", "ける", "v5r"),
    ("老", "ふ", "ける", "v1"),
    ("臥", "ふ", "せる", "v5r"),
    ("伏", "ふ", "せる", "v1"),
    ("捥", "も", "ぎる", "v5r"),
    ("躾", "しつけ", "る", "v1"),
    ("盲", "めしい", "る", "v1"),
    ("媚", "こび", "る", "v1"),
    ("惟", "おもんみ", "る", "v1"),
    ("蘇", "よみが", "える", "v5r"),
    ("嘲", "あざ", "ける", "v5r"),
]


@pytest.mark.parametrize(
    "kanji, kanji_reading, okurigana, expected",
    [pytest.param(*verb, id=f"{verb[0]}[{verb[1]}]{verb[2]}") for verb in VERBS],
)
def test_get_part_of_speech(kanji: str, kanji_reading: str, okurigana: str, expected: str):
    assert get_part_of_speech(okurigana, kanji, kanji_reading) == expected
    # The kanji data's way of giving the reading makes no difference
    assert get_part_of_speech(okurigana, kanji, f"{kanji_reading}.{okurigana}") == expected


@pytest.mark.parametrize(
    "exceptions",
    [
        pytest.param(GODAN_WRITTEN_AS_ICHIDAN, id="godan written as ichidan"),
        pytest.param(ICHIDAN_WRITTEN_AS_GODAN, id="ichidan written as godan"),
    ],
)
def test_exceptions_are_in_the_kanji_data(exceptions: dict[str, str]):
    """An exception that no kanji has is a misspelling, and does nothing."""
    kanji_data = json.loads(KANJI_DATA_PATH.read_text(encoding="utf-8"))
    kanji_by_reading: dict[str, set[str]] = {}
    for kanji, data in kanji_data.items():
        for reading in data["kunyomi"].split("、"):
            kanji_by_reading.setdefault(reading, set()).add(kanji)
    not_in_data = {
        reading: only_for_kanji
        for reading, only_for_kanji in exceptions.items()
        if reading not in kanji_by_reading
        or not kanji_by_reading[reading].issuperset(only_for_kanji)
    }
    assert not not_in_data


if __name__ == "__main__":
    # Habit, and the `-m` form the other suites still use, keeps working.
    raise SystemExit(pytest.main([__file__]))
