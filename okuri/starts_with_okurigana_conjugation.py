"""
Reading a verb's or adjective's okurigana off the kana after its kanji, by its conjugation table.

The kana are walked down the table of the word's part of speech for as long as they go on as a
conjugation in it. What follows the word can be another word, though, with no space to say so,
and then the walk may not end where the okurigana does:

- An ichidan verb joins other words on to its bare stem, which is no conjugation in the table:
  駆けずり回る, 食べすぎる. The stem's own kana are the whole okurigana then.
- The next word may begin like a conjugation: the ま of 駆けまわる is also that of 駆けます, the な
  of 食べながら that of 食べない, and the くな of 高くなる that of 高くない. A walk that stops part-way
  through a conjugation has either met one the table doesn't list or run on into the next word,
  and MeCab is asked which (see end_of_okurigana).
"""

from __future__ import annotations

from ..all_types.main_types import OkuriResults, OkuriType, PartOfSpeech
from ..mecab_controller.basic_types import PartOfSpeech as MecabPartOfSpeech
from ..okuri.okurigana_dict import get_okuri_dict_for_okurigana
from ..utils.logger import package_logger as logger
from .mecab_common import mecab

# The parts of speech whose stem is a form by itself, the one that other words are joined on to
ICHIDAN_PARTS_OF_SPEECH: tuple[PartOfSpeech, ...] = ("v1", "v1-s")


def is_form(node: dict) -> bool:
    """
    Whether the okurigana that leads to a node of the okurigana dict is a whole form.

    That is any conjugation listed, and also what is one with a る after it: the passive, the
    causative and the potential are ichidan verbs of their own, with a stem that stands by itself
    (食べられ of 食べられる).
    """
    return bool(node.get("is_last") or node.get("る", {}).get("is_last"))


def end_of_okurigana(
    prefix: str, kana_text: str, nodes: list[dict], part_of_speech: PartOfSpeech | None
) -> int:
    """
    Where the okurigana ends when the walk stopped part-way through a conjugation.

    That depends on what MeCab has at the place it stopped:

    - The end of a word, or the inside of an auxiliary. The okurigana goes on as a conjugation
      that the table doesn't list (食べなよ, 行きましょ, 行きたくない), and is left as walked.
    - The inside of any other word. That word is not okurigana, and what comes before it is.
    - The inside of a word that the kanji is part of too, or one that starts right after the kanji.
      MeCab may know the compound whole (飛びたつ, 古くさい) or not know the kanji at all (抔いなよ),
      so it doesn't say where the first word ends. An adjective is compounded by its bare stem, so
      it has no okurigana. A verb is by a form of it, so its okurigana is taken to end at the last
      one on the way.

    :param prefix: The kanji, and the part of its okurigana that kana_text doesn't include
    :param kana_text: The kana after the prefix
    :param nodes: The nodes of the okurigana dict that the walk went through, nodes[n] being where
        the first n characters of kana_text lead
    :param part_of_speech: The part of speech the okurigana dict is for
    :return: How much of kana_text is okurigana
    """
    walked = len(nodes) - 1
    text = f"{prefix}{kana_text}"
    walk_end = len(prefix) + walked
    token_start = token_end = 0
    for token in mecab.translate(text):
        token_start, token_end = token_end, token_end + len(token.word)
        if not text.startswith(token.word, token_start):
            # Tokens that don't spell the text say nothing about where in it a word ends
            return walked
        if token_end >= walk_end:
            if token_end == walk_end or token.part_of_speech == MecabPartOfSpeech.bound_auxiliary:
                return walked
            break
    if token_end < walk_end:
        return walked
    if token_start > len(prefix):
        return token_start - len(prefix)
    if part_of_speech == "adj-i":
        return 0
    for length in range(walked - 1, 0, -1):
        if is_form(nodes[length]):
            return length
    # No form on the way, so either the bare stem is one, or the kanji is a word that isn't this
    # verb at all (歌[うた]おしえて), or there's nothing better to go by than the walk
    if part_of_speech in ICHIDAN_PARTS_OF_SPEECH or token_start == len(prefix):
        return 0
    return walked


def starts_with_okurigana_conjugation(
    kana_text: str,
    kanji_okurigana: str,
    kanji: str,
    kanji_reading: str,
    part_of_speech: PartOfSpeech | None = None,
) -> OkuriResults:
    """
    Determine if a kana text starts with okurigana and return that portion and the rest of the text.
    The text should have already been trimmed of the verb or adjective stem.
    :param kana_text: text to check for okurigana.
    :param kanji_okurigana: okurigana of the kanji.
    :param kanji: kanji whose okurigana is being checked in kana_text.
    :param kanji_reading: reading of the kanji.
    :param part_of_speech: Optional override for the part of speech.
    :return: tuple of the okurigana (if any) and the rest of the text. The result is "empty_okuri"
        when the stem trimmed off is all the okurigana there is.
    """
    # Sanity check, we need at least one character, and at least the kanji okurigana
    if not kana_text or not kanji_okurigana:
        return OkuriResults("", kana_text, "no_okuri", None)

    # Get the okurigana dict for the kanji
    okuri_dict, part_of_speech_for_okuri = get_okuri_dict_for_okurigana(
        kanji_okurigana,
        kanji,
        kanji_reading,
        part_of_speech=part_of_speech,
    )

    if not okuri_dict:
        return OkuriResults("", kana_text, "no_okuri", None)

    logger.debug(
        "kana_text: %s, kanji_okurigana: %s, kanji: %s, kanji_reading: %s",
        kana_text,
        kanji_okurigana,
        kanji,
        kanji_reading,
    )

    stem = kanji_okurigana[:-1]
    # An i-adjective's stem stands bare even with no okurigana in it. An ichidan verb's only makes
    # for okurigana when it has some: 見方 is 見 and かた, with nothing of 見る written in kana
    bare_stem_is_okurigana = bool(okuri_dict.get("")) or (
        bool(stem) and part_of_speech_for_okuri in ICHIDAN_PARTS_OF_SPEECH
    )

    # Walk the dict for as long as the text goes on as a conjugation, nodes[n] being where the
    # first n characters lead
    nodes = [okuri_dict]
    for char in kana_text:
        if char not in nodes[-1]:
            break
        nodes.append(nodes[-1][char])
    okuri_len = len(nodes) - 1
    if 0 < okuri_len < len(kana_text) and not is_form(nodes[-1]):
        okuri_len = end_of_okurigana(f"{kanji}{stem}", kana_text, nodes, part_of_speech_for_okuri)
    logger.debug("walked: %s, okurigana: %s", kana_text[: len(nodes) - 1], kana_text[:okuri_len])

    if not okuri_len and not bare_stem_is_okurigana:
        logger.debug("no okurigana found and the stem is not okurigana by itself")
        return OkuriResults("", kana_text, "no_okuri", None)

    okuri_result: OkuriType
    if not okuri_len:
        # Nothing of the text is okurigana, but the word is whole without it: whatever okurigana
        # there is was in the stem that the caller trimmed off
        okuri_result = "empty_okuri"
    elif nodes[okuri_len].get("is_last"):
        okuri_result = "full_okuri"
    else:
        okuri_result = "partial_okuri"
    return OkuriResults(
        kana_text[:okuri_len], kana_text[okuri_len:], okuri_result, part_of_speech_for_okuri
    )
