"""Cases for the shape of `all_kanji_data.json`, run with pytest from `anki_shared/`:

    python -m pytest jp_text_processing/kanji/all_kanji_data_tests.py

A reading that is not written as the reading matcher expects is never matched, and nothing says so:
the kanji it is of comes out as a jukujikun.
"""

import re

import pytest

from .all_kanji_data import KanjiData, all_kanji_data

# Hiragana, with a dot where the okurigana begins. 応 and 須 have a reading with nothing before the
# dot, .べし, for what they are read as a second time in kanbun; and many a kanji has no kunyomi.
KUNYOMI_REC = re.compile(r"[ぁ-ゖー]*(?:\.[ぁ-ゖー]+)?")
# Katakana, with the kind of onyomi it is after it when that is known: コウ(漢)
ONYOMI_REC = re.compile(r"[ァ-ヶー]*(?:\([^()]+\))?")


@pytest.mark.parametrize(
    "kind, shape",
    [
        pytest.param("kunyomi", KUNYOMI_REC, id="kunyomi in hiragana"),
        pytest.param("onyomi", ONYOMI_REC, id="onyomi in katakana"),
    ],
)
def test_readings_are_well_formed(kind: str, shape: "re.Pattern[str]"):
    def readings(data: KanjiData) -> list[str]:
        return (data["kunyomi"] if kind == "kunyomi" else data["onyomi"]).split("、")

    malformed = {
        kanji: reading
        for kanji, data in all_kanji_data.items()
        for reading in readings(data)
        # A space at the end is taken off before a reading is matched
        if not shape.fullmatch(reading.strip())
    }
    assert not malformed


if __name__ == "__main__":
    # Habit, and the `-m` form the other suites still use, keeps working.
    raise SystemExit(pytest.main([__file__]))
