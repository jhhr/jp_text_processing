"""
Reading matcher module for matching kanji readings to mora sequences.

This module handles matching onyomi and kunyomi readings to mora portions,
including special cases like rendaku, small tsu conversion, and vowel changes.
"""

from __future__ import annotations

from functools import lru_cache

from ..all_types.main_types import ReadingMatchInfo, ReadingType
from ..kanji.all_kanji_data import KanjiData, all_kanji_data
from ..mecab_controller.kana_conv import to_hiragana
from ..okuri.check_okurigana_for_inflection import check_okurigana_for_inflection
from ..okuri.get_conjugated_okuri_with_mecab import get_conjugated_okuri_with_mecab
from ..okuri.okurigana_dict import KURU_KANJI, KURU_STEMS, get_verb_noun_form_okuri
from ..regex.rendaku import RENDAKU_CONVERSION_DICT_HIRAGANA
from ..utils.logger import package_logger as logger
from .mora_splitter import long_vowel_variants

# Small tsu conversion possible endings
SMALL_TSU_POSSIBLE_HIRAGANA = ["つ", "ち", "く", "き", "り", "ん", "う"]

# Vowel change dictionary
VOWEL_CHANGE_DICT_HIRAGANA = {
    "お": ["よ", "ょ"],
    "あ": ["や", "ゃ"],
    "う": ["ゆ", "ゅ"],
}

# Yōon contraction mapping (second kana → small yōon)
YOON_SMALL_MAP = {
    "や": "ゃ",
    "ゆ": "ゅ",
    "よ": "ょ",
}

# Kana that can change to 'ん' if a reading ends with it
N_CHANGE_HIRAGANA = {
    "の",  # e.g. もの -> もん
    "に",  # e.g. なに -> なん
}


def check_reading_match(
    reading: str,
    mora_string: str,
    okurigana: str = "",
) -> tuple[str, ReadingType]:
    """
    Core function to check if a reading matches a mora string, trying various phonetic changes.

    Checks in order:
    1. Plain match
    2. Rendaku (濁点) - first kana voiced (k→g, s→z, etc.)
    3. Small tsu (促音) - last kana becomes っ for certain consonants
    4. Vowel change (拗音化) - first kana vowel change (あ→や, お→よ, う→ゆ)
    5. Yōon contraction (e.g., しよ → しょ)
    6. Combined rendaku + small tsu
    7. う dropped before っ okurigana
    8. Kana that can change to 'ん' if a reading ends with it
    :param reading: The dictionary reading to check
    :param mora_string: The joined mora sequence to match against
    :param okurigana: The okurigana following this reading (for う→っ cases)
    :return: Tuple of (matched_reading, reading_type) or ("", "none") if no match
    """
    if not reading:
        return "", "none"

    # Spell out any long vowel mark in the observed mora, so that a reading written out in full
    # can match it (せんせー -> せんせい, とーきょー -> とうきょう). The mark stands for the vowel of the
    # kana before it, which may be spelled more than one way, so every spelling is a candidate.
    long_vowel_spellings = long_vowel_variants(mora_string)

    def matches(candidate: str) -> bool:
        return candidate == mora_string or candidate in long_vowel_spellings

    # 1. Plain match
    if matches(reading):
        return reading, "plain"

    # 2. Rendaku - first kana voiced
    rendaku_readings = []
    if reading[0] in RENDAKU_CONVERSION_DICT_HIRAGANA:
        for kana in RENDAKU_CONVERSION_DICT_HIRAGANA[reading[0]]:
            rendaku_readings.append(f"{kana}{reading[1:]}")

    for rendaku_reading in rendaku_readings:
        if matches(rendaku_reading):
            return rendaku_reading, "rendaku"

    # 3. Small tsu - last kana becomes っ
    small_tsu_readings = []
    for kana in SMALL_TSU_POSSIBLE_HIRAGANA:
        if reading[-1] == kana:
            small_tsu_readings.append(f"{reading[:-1]}っ")

    for small_tsu_reading in small_tsu_readings:
        if matches(small_tsu_reading):
            return small_tsu_reading, "small_tsu"

    # 4. Vowel change
    vowel_change_readings = []
    if reading[0] in VOWEL_CHANGE_DICT_HIRAGANA:
        for kana in VOWEL_CHANGE_DICT_HIRAGANA[reading[0]]:
            vowel_change_readings.append(f"{kana}{reading[1:]}")

    for vowel_change_reading in vowel_change_readings:
        if matches(vowel_change_reading):
            return vowel_change_reading, "vowel_change"

    # 5. Yōon contraction: reading like しよ → しょ, きや → きゃ, etc.
    # Check direct contraction
    if len(reading) >= 2 and reading[1] in YOON_SMALL_MAP:
        yoon_contracted = f"{reading[0]}{YOON_SMALL_MAP[reading[1]]}{reading[2:]}"
        if matches(yoon_contracted):
            return yoon_contracted, "vowel_change"

    # Also try yōon contraction on rendaku variants of the first kana
    for rendaku_reading in rendaku_readings:
        if len(rendaku_reading) >= 2 and rendaku_reading[1] in YOON_SMALL_MAP:
            yoon_rendaku = (
                f"{rendaku_reading[0]}{YOON_SMALL_MAP[rendaku_reading[1]]}{rendaku_reading[2:]}"
            )
            if matches(yoon_rendaku):
                return yoon_rendaku, "vowel_change"

    # 6. Combined rendaku + small tsu
    rendaku_small_tsu_readings = []
    for rendaku_reading in rendaku_readings:
        for kana in SMALL_TSU_POSSIBLE_HIRAGANA:
            if rendaku_reading[-1] == kana:
                rendaku_small_tsu_readings.append(f"{rendaku_reading[:-1]}っ")

    for combined_reading in rendaku_small_tsu_readings:
        if matches(combined_reading):
            return combined_reading, "rendaku_small_tsu"

    # 7. う dropped before っ okurigana (e.g., 言う[いう]って → い + って)
    if okurigana and okurigana[0] == "っ" and reading[-1] == "う":
        u_dropped = reading[:-1]
        if matches(u_dropped):
            return u_dropped, "small_tsu"
        # Also try with rendaku
        for rendaku_reading in rendaku_readings:
            if rendaku_reading[-1] == "う":
                u_dropped_rendaku = rendaku_reading[:-1]
                if matches(u_dropped_rendaku):
                    return u_dropped_rendaku, "rendaku"

    # 8. Kana that can change to 'ん' if a reading ends with it
    if reading[-1] in N_CHANGE_HIRAGANA:
        n_changed = f"{reading[:-1]}ん"
        if matches(n_changed):
            return n_changed, "n_change"

    return "", "none"


# 出来る, also in its old spelling, and the nouns that end in it like 上出来
DEKIRU_WORDS = ("出来", "出來")

# What is 来た with something after it, though 来[き]たる and 来[き]たす have such conjugations: 来たって,
# 来たらすぐ, 来たそうだ. Those two are not used in them
NOT_KITARU_OR_KITASU = ("たっ", "たらす", "たそう")


def match_onyomi_to_mora(
    kanji: str,
    word: str,
    furigana: str,
    mora_sequence: str,
    kanji_data: KanjiData,
    maybe_okuri: str,
    is_last_kanji: bool,
) -> ReadingMatchInfo | None:
    """
    Try to match onyomi readings to a mora sequence.

    :param kanji: The kanji character to match
    :param word: The full word containing the kanji, needed for okurigana extraction with mecab
    :param furigana: The full reading of the word in kana, needed for okurigana extraction with mecab
    :param mora_sequence: Joined mora string to match against
    :param kanji_data: Dictionary containing onyomi/kunyomi data for this kanji
    :param maybe_okuri: The kana following the word (used for last kanji okurigana extraction)
    :param is_last_kanji: Whether this is the last kanji in the word
    :return: ReadingMatchInfo if match found, None otherwise
    """
    onyomi = kanji_data.get("onyomi", "")
    if not onyomi:
        return None

    # Parse onyomi readings
    onyomi_readings = [r.strip() for r in onyomi.split("、")]

    for onyomi_reading in onyomi_readings:
        # Remove parentheses content
        onyomi_reading = onyomi_reading.split("(")[0].strip()
        if not onyomi_reading:
            continue

        # Convert to hiragana for matching
        reading_hiragana = to_hiragana(onyomi_reading)

        # Try to match
        matched_reading, reading_variant = check_reading_match(
            reading_hiragana,
            mora_sequence,
            maybe_okuri if is_last_kanji else "",
        )
        if matched_reading:
            # Get okurigana with mecab since onyomi readings don't have okurigana markers
            okuri_result, is_noun_suru_verb = get_conjugated_okuri_with_mecab(
                word=word,
                reading=furigana,
                maybe_okuri=maybe_okuri,
                okuri_prefix="word",
                strict_inflection=True,
            )
            lexical_suffix_without_inflection = (
                okuri_result.result == "rejected_lexical_suffix" and not is_noun_suru_verb
            )
            return ReadingMatchInfo(
                reading=matched_reading,
                dict_form=onyomi_reading,  # Store original reading
                match_type=("kunyomi" if lexical_suffix_without_inflection else "onyomi"),
                reading_variant=reading_variant,
                matched_mora=mora_sequence,
                kanji=kanji,
                okurigana=okuri_result.okurigana,
                rest_kana=okuri_result.rest_kana,
                is_noun_suru_verb=is_noun_suru_verb,
            )

    return None


def match_kunyomi_to_mora(
    kanji: str,
    word: str,
    mora_sequence: str,
    kanji_data: KanjiData,
    maybe_okuri: str,
    is_last_kanji: bool,
    repeater_mora_sequence: str | None = None,
) -> ReadingMatchInfo | None:
    """
    Try to match kunyomi readings to a mora sequence.

    Also tries noun form variants (e.g., ひ.く → ひき) for compounds.
    The dict_form field preserves the original reading with okurigana marker.

    :param kanji: The kanji character to match
    :param word: The full word containing the kanji, needed to tell 出来る from 来る
    :param mora_sequence: Joined mora string to match against
    :param kanji_data: Dictionary containing onyomi/kunyomi data for this kanji
    :param maybe_okuri: The kana following the word (used for last kanji okurigana extraction)
    :param is_last_kanji: Whether this is the last kanji in the word
    :param repeater_mora_sequence: Optional combined mora sequence for a kanji followed by a
        repeater (々 or duplicated kanji).
    :return: ReadingMatchInfo if match found, None otherwise
    """

    kunyomi = kanji_data.get("kunyomi", "")
    logger.debug(
        "match_kunyomi_to_mora - kanji: %s, mora_sequence: %s, okurigana: %s, is_last_kanji: %s,"
        " kunyomi: %s",
        kanji,
        mora_sequence,
        maybe_okuri,
        is_last_kanji,
        kunyomi,
    )
    if not kunyomi:
        return None

    # Special handling for 為 (する verb) - add conjugated stems し and さ
    # These are conjugated forms of す.る that should match as kunyomi
    if kanji == "為" and mora_sequence in ["し", "さ", "せ"]:
        logger.debug("match_kunyomi_to_mora - special 為 handling for: '%s'", mora_sequence)
        # Treat these as stems of す.る
        match_info = ReadingMatchInfo(
            reading=mora_sequence,
            dict_form="す.る",
            match_type="kunyomi",
            reading_variant="plain",
            matched_mora=mora_sequence,
            kanji=kanji,
            okurigana="",
            rest_kana=maybe_okuri,
        )
        if maybe_okuri:
            # If there's okurigana, check it
            res = check_okurigana_for_inflection(
                reading_okurigana="る",
                reading="す.る",
                maybe_okuri=maybe_okuri,
                kanji_to_match=kanji,
            )
            logger.debug("match_kunyomi_to_mora - special 為 okurigana check result: %s", res)
            match_info["okurigana"] = res.okurigana
            match_info["rest_kana"] = res.rest_kana
        return match_info

    # 出来る is an ichidan verb, not a conjugation of 来る, and has to be looked up as the whole word
    if is_last_kanji and maybe_okuri and mora_sequence == "き" and word.endswith(DEKIRU_WORDS):
        res = check_okurigana_for_inflection(
            reading_okurigana="る",
            reading="でき.る",
            maybe_okuri=maybe_okuri,
            kanji_to_match=word[-2:],
            part_of_speech="v1",
        )
        logger.debug("match_kunyomi_to_mora - 出来る okurigana check result: %s", res)
        # 出来 is a noun as much as it is the verb's stem. The な of 不出来な is the start of ない but
        # no whole form, and 出来たて is a noun with たて
        is_verb = res.result == "full_okuri" and not maybe_okuri.startswith("たて")
        return ReadingMatchInfo(
            reading=mora_sequence,
            dict_form="く.る",
            match_type="kunyomi",
            reading_variant="plain",
            matched_mora=mora_sequence,
            kanji=kanji,
            okurigana=res.okurigana if is_verb else "",
            rest_kana=res.rest_kana if is_verb else maybe_okuri,
        )

    # Parse kunyomi readings
    kunyomi_readings = [r.strip() for r in kunyomi.split("、")]
    if kanji in KURU_KANJI and is_last_kanji and maybe_okuri:
        if maybe_okuri.startswith(NOT_KITARU_OR_KITASU):
            kunyomi_readings = [r for r in kunyomi_readings if r not in ("き.たる", "き.たす")]
        # 来[き]て and 来[こ]ない are of 来[く]る, so what comes after them is okurigana of its. They go
        # last, for 来[き]たる and 来[き]たす to come first where they are as good a match
        kunyomi_readings.extend(f"{stem}.る" for stem in KURU_STEMS)

    # When okurigana is present, prefer readings whose okurigana marker best matches the remaining
    # kana. Collect candidates and pick best.
    best_candidate: ReadingMatchInfo | None = None
    # Higher is better: (result quality, matched okuri length, shorter rest kana)
    best_candidate_score: tuple[int, int, int] = (-1, -1, -1)

    for kunyomi_reading in kunyomi_readings:
        # Remove parentheses content
        kunyomi_reading = kunyomi_reading.split("(")[0].strip()
        if not kunyomi_reading:
            continue

        # Extract stem (portion before "." marker)
        if "." in kunyomi_reading:
            stem = kunyomi_reading.split(".")[0]
            dict_form_okuri = kunyomi_reading.split(".")[1]
            # Also extract full reading (without dot) for cases without okurigana
            full_reading = kunyomi_reading.replace(".", "")
        else:
            stem = kunyomi_reading
            dict_form_okuri = ""
            full_reading = kunyomi_reading

        # Build list of readings to try (in priority order)
        readings_to_try: list[tuple[str, ReadingType, str]] = []

        # 1. Try stem first (e.g., "ひ" from "ひ.く")
        readings_to_try.append((stem, "plain", kunyomi_reading))

        # 2. If the reading has okurigana, try noun form variants
        # (e.g., "ひき" is the noun form of "ひ.く" where く→き)
        # This applies to both middle and last kanji (for compound noun forms like 書留)
        if dict_form_okuri:
            # Get noun form okurigana
            noun_form_okuri = get_verb_noun_form_okuri(dict_form_okuri, kanji, kunyomi_reading)
            if noun_form_okuri:
                noun_form_reading = f"{stem}{noun_form_okuri}"
                if noun_form_reading != full_reading:
                    readings_to_try.append((noun_form_reading, "plain", kunyomi_reading))

            # Also try partial okurigana forms (stem + okuri prefix), e.g.:
            # ふく.らむ -> ふくら
            # This handles compounds where the matched mora includes part of the
            # dictionary-form okurigana but is not the full reading nor noun form.
            if len(dict_form_okuri) > 1:
                for suffix_drop_count in range(1, len(dict_form_okuri)):
                    partial_okuri = dict_form_okuri[:-suffix_drop_count]
                    partial_reading = f"{stem}{partial_okuri}"
                    if partial_reading and partial_reading not in [r[0] for r in readings_to_try]:
                        readings_to_try.append((partial_reading, "plain", kunyomi_reading))

        # 3. Try full reading if not already tried (e.g., "ひく" from "ひ.く")
        if full_reading != stem and full_reading not in [r[0] for r in readings_to_try]:
            readings_to_try.append((full_reading, "plain", kunyomi_reading))

        # Try to match each reading variant
        for reading_to_match, base_variant, original_reading in readings_to_try:
            matched_reading, reading_variant = check_reading_match(
                reading_to_match,
                mora_sequence,
                maybe_okuri if is_last_kanji else "",
            )

            matched_from_repeater = False
            if (
                not matched_reading
                and repeater_mora_sequence
                and repeater_mora_sequence != mora_sequence
            ):
                repeater_matched_reading, repeater_reading_variant = check_reading_match(
                    reading_to_match,
                    repeater_mora_sequence,
                    maybe_okuri if is_last_kanji else "",
                )
                if repeater_matched_reading:
                    # Repeater words like 各々[おのおの] may only have the doubled kunyomi
                    # in kanji data. Treat this as a match for the current kanji and let
                    # the repeater branch in alignment duplicate it for the next position.
                    matched_reading = reading_to_match
                    reading_variant = (
                        repeater_reading_variant
                        if repeater_reading_variant != "none"
                        else base_variant
                    )
                    matched_from_repeater = True

            if matched_reading:
                candidate = ReadingMatchInfo(
                    reading=(mora_sequence if matched_from_repeater else matched_reading),
                    dict_form=original_reading,
                    match_type="kunyomi",
                    reading_variant=reading_variant if reading_variant != "none" else base_variant,
                    matched_mora=mora_sequence,
                    kanji=kanji,
                    # Initially we assume there's no okurigana; will adjust below if needed
                    okurigana="",
                    rest_kana=maybe_okuri,
                )
                if not maybe_okuri:
                    # No okurigana to match, return first found
                    return candidate
                else:
                    # If we were given okurigana to match, score this candidate
                    # If this reading has an okurigana marker, check how well it matches
                    if "." in original_reading:
                        reading_okurigana = original_reading.split(".", 1)[1]
                        res = check_okurigana_for_inflection(
                            reading_okurigana=reading_okurigana,
                            reading=original_reading,
                            maybe_okuri=maybe_okuri,
                            kanji_to_match=kanji,
                        )
                        # Set okurigana/rest_kana in candidate
                        candidate["okurigana"] = res.okurigana
                        candidate["rest_kana"] = res.rest_kana
                        logger.debug(
                            "match_kunyomi_to_mora - scoring candidate: %s, okurigana match"
                            " result: %s",
                            candidate,
                            res,
                        )
                        result_priority = {
                            "no_okuri": 0,
                            "empty_okuri": 1,
                            "partial_okuri": 2,
                            "full_okuri": 3,
                        }
                        score = (
                            result_priority.get(res.result, 0),
                            len(res.okurigana),
                            -len(res.rest_kana),
                        )
                        if score > best_candidate_score:
                            best_candidate = candidate
                            best_candidate_score = score
                        # Continue checking other readings to find a better match
                        continue
                # If not scoring or no okurigana marker, fall back to first matched candidate
                if best_candidate is None:
                    best_candidate = candidate
                    best_candidate_score = max(best_candidate_score, (0, 0, 0))

    return best_candidate


def match_reading_to_mora(
    kanji: str,
    word: str,
    furigana: str,
    mora_sequence: str,
    kanji_data: KanjiData,
    maybe_okuri: str,
    is_last_kanji: bool,
    repeater_mora_sequence: str | None = None,
) -> tuple[ReadingMatchInfo | None, ReadingMatchInfo | None]:
    """
    Try to match any reading (onyomi or kunyomi) to a mora sequence.

    Returns both kunyomi and onyomi matches as a tuple.
    When maybe_okuri is present, both are checked.
    When no maybe_okuri, onyomi is checked first for performance.

    :param kanji: The kanji character to match
    :param word: The full word containing the kanji
    :param furigana: The full reading of the word in kana
    :param mora_sequence: Joined mora string to match against
    :param kanji_data: Dictionary containing onyomi/kunyomi data for this kanji
    :param maybe_okuri: The okurigana following the word (used for last kanji okurigana extraction)
    :param is_last_kanji: Whether this is the last kanji in the word
    :param repeater_mora_sequence: Optional combined mora for kanji+repeater words. Passed through
        to kunyomi matching to support doubled-form readings while preserving per-kanji alignment.
    :return: Tuple of (kunyomi_match, onyomi_match), either can be None
    """
    if maybe_okuri:
        # When okurigana is present, check both
        kunyomi_match = match_kunyomi_to_mora(
            kanji,
            word,
            mora_sequence,
            kanji_data,
            maybe_okuri,
            is_last_kanji,
            repeater_mora_sequence,
        )
        onyomi_match = match_onyomi_to_mora(
            kanji, word, furigana, mora_sequence, kanji_data, maybe_okuri, is_last_kanji
        )
        return (kunyomi_match, onyomi_match)
    else:
        # When no okurigana, prefer onyomi for performance
        onyomi_match = match_onyomi_to_mora(
            kanji, word, furigana, mora_sequence, kanji_data, maybe_okuri, is_last_kanji
        )
        if onyomi_match:
            return (None, onyomi_match)

        kunyomi_match = match_kunyomi_to_mora(
            kanji,
            word,
            mora_sequence,
            kanji_data,
            maybe_okuri,
            is_last_kanji,
            repeater_mora_sequence,
        )
        if kunyomi_match:
            return (kunyomi_match, None)

    return (None, None)


@lru_cache(maxsize=4096)
def _cached_reading_match(
    kanji: str,
    word: str,
    furigana: str,
    mora_sequence: str,
    maybe_okuri: str,
    is_last_kanji: bool,
    repeater_mora_sequence: str | None,
) -> tuple[ReadingMatchInfo | None, ReadingMatchInfo | None]:
    kanji_data = all_kanji_data.get(kanji, None)
    if kanji_data is None:
        logger.error("Kanji data not found for '%s'", kanji)
        kanji_data = KanjiData(onyomi="", kunyomi="")
    return match_reading_to_mora(
        kanji=kanji,
        word=word,
        furigana=furigana,
        mora_sequence=mora_sequence,
        kanji_data=kanji_data,
        maybe_okuri=maybe_okuri,
        is_last_kanji=is_last_kanji,
        repeater_mora_sequence=repeater_mora_sequence,
    )


def cached_reading_match(
    kanji: str,
    word: str,
    furigana: str,
    mora_sequence: str,
    maybe_okuri: str,
    is_last_kanji: bool,
    repeater_mora_sequence: str | None = None,
) -> tuple[ReadingMatchInfo | None, ReadingMatchInfo | None]:
    """
    match_reading_to_mora with its result remembered, for the alignment search.

    A search over the ways to split a reading among a word's kanji asks about the same
    (kanji, chunk) pair once for every split that contains it, and there are combinatorially
    many of those, so the answers are kept: the key is every argument the matchers depend on,
    with the kanji's reading data looked up in here rather than passed in. The cache is only
    warm within one word (the key carries the word and its reading), which is all it is for.

    The caller gets copies, since the alignment writes into the dicts it is handed and the cached
    ones have to stay as the matchers made them. Every value in them is a string or a bool, so a
    shallow copy is a full one.
    """
    kunyomi_match, onyomi_match = _cached_reading_match(
        kanji, word, furigana, mora_sequence, maybe_okuri, is_last_kanji, repeater_mora_sequence
    )
    return (
        kunyomi_match.copy() if kunyomi_match is not None else None,
        onyomi_match.copy() if onyomi_match is not None else None,
    )
