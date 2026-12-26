"""
Reading a verb's or adjective's okurigana off the kana after its kanji, by its conjugation table.

The kana are walked down the table of the word's part of speech for as long as they go on as a
conjugation in it. Where that stops is not always where the okurigana ends:

- An ichidan verb joins other words on to its bare stem, which is no conjugation in the table:
  駆けずり回る, 食べすぎる. The stem's own kana are the whole okurigana then.
- The next word may begin like a conjugation, there being no space to say that it is another one:
  the ま of 駆けまわる is also that of 駆けます, the な of 食べながら that of 食べない, and the くな of
  高くなる that of 高くない. It may even complete one: 行くな is a form of 行く, but not in 行くなら.
- The table lists each ending once and not the endings that go on it in turn, of which there is no
  end: 行きたい but not 行きたくない, 行かれる but not 行かれなかった.

MeCab knows a word from an ending, so it is asked what the walk stopped in (see end_of_okurigana).
"""

from __future__ import annotations

from typing import NamedTuple

from ..all_types.main_types import OkuriResults, OkuriType, PartOfSpeech
from ..mecab_controller.basic_types import Inflection, MecabParsedToken
from ..mecab_controller.basic_types import PartOfSpeech as MecabPartOfSpeech
from ..okuri.okurigana_dict import KURU_KANJI, get_okuri_dict_for_okurigana
from ..utils.logger import package_logger as logger
from .mecab_common import mecab

# The parts of speech whose stem is a form by itself, the one that other words are joined on to: the
# ichidan verbs, and 来る with its 来[き]
BARE_STEM_PARTS_OF_SPEECH: tuple[PartOfSpeech, ...] = ("v1", "v1-s", "vk")


# What MeCab makes of a conjugation's endings, by headword: the words that can go on a verb or an
# adjective and still be its okurigana. らしい, だ and です are auxiliaries to MeCab as well, but words
# of their own here. ない is also an adjective to it, and ないで a noun.
ENDING_HEADWORDS = {
    MecabPartOfSpeech.bound_auxiliary: ("た", "たい", "ない", "ぬ", "ん", "ます", "う", "まい"),
    MecabPartOfSpeech.verb: ("れる", "られる", "せる", "させる"),
    MecabPartOfSpeech.particle: ("て", "ば", "たり", "ど", "ども"),
    MecabPartOfSpeech.i_adjective: ("ない",),
    MecabPartOfSpeech.noun: ("ないで",),
}

# The endings of the verbs that voice a た or て after them: 泳いだ, 死んで, 飛んだり, 読んだら
VOICING_VERB_ENDINGS = ("ぐ", "ぬ", "ぶ", "む")

# The inflections that only exist to have an ending put on them: 聞い, 聞け(ば), 聞か, 聞こ
UNFINISHED_INFLECTIONS = (
    Inflection.continuative_ta,
    Inflection.hypothetical,
    Inflection.irrealis,
    Inflection.irrealis_u,
    Inflection.irrealis_nu,
    Inflection.irrealis_reru,
    Inflection.irrealis_special,
)

# What is no past tense though MeCab has it as one, by what comes after the た: 食べたかったら is 食べた,
# か and the ったら of お前ったら to it, and 食べられたいもの is 食べられた, いも (potato) and の. The number is how
# much of that is of the conjugation.
MISTAKEN_PAST_TENSES = {"かったら": len("かったら"), "いもの": len("い")}


class Conjugation(NamedTuple):
    """
    A verb's or adjective's conjugation as MeCab has it at the start of a text.

    :param length: The length of it after the stem
    :param is_whole: Whether it could be left at that, unlike the 聞い of 聞いた
    :param next_word_end: Where the word after it ends, as a length after the stem too
    """

    length: int
    is_whole: bool
    next_word_end: int


def is_form(node: dict) -> bool:
    """
    Whether the okurigana that leads to a node of the okurigana dict is a whole form.

    That is any conjugation listed, and also what is one with a る after it: the passive, the
    causative and the potential are ichidan verbs of their own, with a stem that stands by itself
    (食べられ of 食べられる).
    """
    return bool(node.get("is_last") or node.get("る", {}).get("is_last"))


def voices_te(token: MecabParsedToken) -> bool:
    """
    Whether a token is a verb form that takes で and だ for the て and た of others: 泳い, 飛ん.
    """
    return token.inflection_type == Inflection.continuative_ta and token.headword.endswith(
        VOICING_VERB_ENDINGS
    )


def is_ending(token: MecabParsedToken, previous: MecabParsedToken) -> bool:
    """
    Whether a token is an ending of the conjugation before it rather than another word.

    :param token: The token
    :param previous: The token before it: the verb or adjective, or an ending of it
    """
    if previous.part_of_speech == MecabPartOfSpeech.particle:
        # A particle closes the conjugation
        return False
    if token.word == "で" and previous.headword == "ない":
        return True
    if token.word == "でし" and previous.word == "ん":
        # The only です in a conjugation is the one of ませんでした
        return True
    if previous.word in ("た", "だ", "たら", "だら"):
        # Nothing goes on the past tense and only ば on the conditional of it: the て after a た is
        # the たて of 起きたて, and the ない of 言ったらない is another word
        return token.word == "ば"
    headword = token.headword
    if voices_te(previous):
        # MeCab takes 泳いた for a past tense as well as 泳いだ, but only the latter is one
        headword = {"だ": "た", "で": "て", "だり": "たり"}.get(headword, "")
    return headword in ENDING_HEADWORDS.get(token.part_of_speech, ())


def conjugation_by_mecab(stem: str, kana_text: str, okuri_dict: dict) -> Conjugation | None:
    """
    How much of the kana after a verb's or adjective's stem is the conjugation of it, by MeCab.

    :param stem: The part of the word that all of its conjugations have in common
    :param kana_text: The kana after the stem
    :param okuri_dict: The okurigana dict that has the word's conjugations
    :return: The conjugation, None when MeCab doesn't have the text start with the word
    """
    text = f"{stem}{kana_text}"
    tokens = mecab.translate(text)
    if "".join(token.word for token in tokens) != text:
        return None
    headword = tokens[0].headword
    if headword == "来す" and text.startswith("来させ") and "る" in okuri_dict:
        # MeCab has 来させる as the causative of 来す. That is right for 来[きた]させる, but this is 来[こ]させる
        headword = "来る"
    if not headword.startswith(stem):
        return None
    # MeCab gives a potential verb as a word of its own, so 行けれ is one of 行く too for having the
    # headword 行ける among its conjugations
    node = okuri_dict
    for char in headword[len(stem) :]:
        node = node.get(char, {})
    if not node.get("is_last"):
        return None
    last = tokens[0]
    end = next_word_end = len(last.word) - len(stem)
    for token in tokens[1:]:
        next_word_end = end + len(token.word)
        if last.word == "た":
            for following, ending_length in MISTAKEN_PAST_TENSES.items():
                if kana_text.startswith(following, end):
                    return Conjugation(end + ending_length, True, next_word_end)
        if (
            token.headword == "なる"
            and last.part_of_speech
            in (MecabPartOfSpeech.verb, MecabPartOfSpeech.adnominal_adjective)
            and last.word == last.headword
        ):
            # 行くなって is what somebody said, 行くな and って, though MeCab has the て-form of なる there.
            # That can't be, なる doesn't go on the dictionary form of a verb. It has the same for
            # 高いなって and 行ったなって, but the な in those is no ending, only a verb is forbidden. 来る
            # is an adnominal to it there
            return Conjugation(end + len("な"), True, next_word_end)
        if token.headword == ("でる" if voices_te(last) else "てる"):
            # いる on a て, which is where the okurigana ends as it does in 食べている
            return Conjugation(end + 1, True, next_word_end)
        if not is_ending(token, last):
            break
        last = token
        end = next_word_end
    # たら has the inflection that ば goes on, but is whole without it
    is_whole = last.word in ("たら", "だら") or last.inflection_type not in UNFINISHED_INFLECTIONS
    return Conjugation(end, is_whole, next_word_end)


def end_of_okurigana(
    kana_text: str,
    nodes: list[dict],
    kanji: str,
    kanji_okurigana: str,
    kanji_reading: str,
    part_of_speech: PartOfSpeech | None,
) -> tuple[int, bool]:
    """
    Where the okurigana ends, for a walk that left some of the text or stopped short of a form.

    That depends on what MeCab has at the place it stopped:

    - The conjugation, or the end of it. It goes on to where MeCab has it end (行きた|くない,
      行かれな|かった, 食べ|りゃ), which may be right there (食べられ|そう).
    - The end of some other word. The walk is left at that (食べな|よ).
    - The inside of another word. The walk has run on into it, and what comes before it is okurigana.
      That is so even when the walk was through with a conjugation: 行くな is one, but 行くなら is 行く
      and なら, and 行ったらしい is 行った and らしい.
    - The inside of a word that the kanji is part of too, or one that starts right after the kanji.
      MeCab may know the compound whole (飛びたつ, 古くさい) or not know the word at all (抔いなよ),
      so it doesn't say where the first word ends. An adjective is compounded by its bare stem, so
      it has no okurigana. A verb is by a form of it, so its okurigana is taken to end at the last
      one on the way.

    :param kana_text: The kana after the kanji and the stem of its okurigana
    :param nodes: The nodes of the okurigana dict that the walk went through, nodes[n] being where
        the first n characters of kana_text lead
    :param kanji: The kanji
    :param kanji_okurigana: The okurigana of the word's dictionary form
    :param kanji_reading: The reading of the kanji
    :param part_of_speech: The part of speech the okurigana dict is for
    :return: How much of kana_text is okurigana, which can be more than was walked, and whether
        that is a whole conjugation by MeCab
    """
    walked = len(nodes) - 1
    if part_of_speech == "vk":
        # The old kanji for 来る are unknown to MeCab, and it can't be found by its reading as other
        # verbs are, for the stem of that not being the one of the dictionary form
        kanji = KURU_KANJI[0]
    okuri_stem = kanji_okurigana[:-1]
    # MeCab may not know the word by its kanji (淹れる), but it does by its reading then
    conjugation = conjugation_by_mecab(
        f"{kanji}{okuri_stem}", kana_text, nodes[0]
    ) or conjugation_by_mecab(f"{kanji_reading.split('.')[0]}{okuri_stem}", kana_text, nodes[0])
    if conjugation and conjugation.length >= walked:
        return conjugation.length, conjugation.is_whole
    if (
        conjugation
        and conjugation.is_whole
        and conjugation.next_word_end > walked
        and (conjugation.length or part_of_speech in BARE_STEM_PARTS_OF_SPEECH)
    ):
        return conjugation.length, True
    if nodes[-1].get("is_last"):
        return walked, True

    prefix = f"{kanji}{okuri_stem}"
    text = f"{prefix}{kana_text}"
    walk_end = len(prefix) + walked
    tokens = mecab.translate(text)
    if "".join(token.word for token in tokens) != text:
        # Tokens that don't spell the text say nothing about where in it a word ends
        return walked, False
    # The token that the walk stopped in or at the end of
    token_start = token_end = 0
    for token in tokens:
        token_start, token_end = token_end, token_end + len(token.word)
        if token_end >= walk_end:
            break
    if token_end == walk_end:
        return walked, False
    if token_start > len(prefix):
        return token_start - len(prefix), False
    if part_of_speech == "adj-i":
        return 0, False
    for length in range(walked - 1, 0, -1):
        if is_form(nodes[length]):
            return length, False
    # No form on the way, so either the bare stem is one, or the kanji is a word that isn't this
    # verb at all (歌[うた]おしえて), or there's nothing better to go by than the walk
    if part_of_speech in BARE_STEM_PARTS_OF_SPEECH or token_start == len(prefix):
        return 0, False
    return walked, False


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

    # An i-adjective's stem stands bare even with no okurigana in it. An ichidan verb's only makes
    # for okurigana when it has some: 見方 is 見 and かた, with nothing of 見る written in kana
    bare_stem_is_okurigana = bool(okuri_dict.get("")) or (
        len(kanji_okurigana) > 1 and part_of_speech_for_okuri in BARE_STEM_PARTS_OF_SPEECH
    )

    # Walk the dict for as long as the text goes on as a conjugation, nodes[n] being where the
    # first n characters lead
    nodes = [okuri_dict]
    for char in kana_text:
        if char not in nodes[-1]:
            break
        nodes.append(nodes[-1][char])
    okuri_len = len(nodes) - 1
    is_whole = bool(nodes[-1].get("is_last"))
    # An ichidan verb is on its stem before the walk begins, any other word has yet to get to a form
    if (okuri_len < len(kana_text) or not is_whole) and (
        okuri_len or part_of_speech_for_okuri in BARE_STEM_PARTS_OF_SPEECH
    ):
        okuri_len, is_whole = end_of_okurigana(
            kana_text, nodes, kanji, kanji_okurigana, kanji_reading, part_of_speech_for_okuri
        )
        is_whole = is_whole or bool(okuri_len < len(nodes) and nodes[okuri_len].get("is_last"))
    logger.debug("walked: %s, okurigana: %s", kana_text[: len(nodes) - 1], kana_text[:okuri_len])

    if not okuri_len and not bare_stem_is_okurigana:
        logger.debug("no okurigana found and the stem is not okurigana by itself")
        return OkuriResults("", kana_text, "no_okuri", None)

    okuri_result: OkuriType
    if not okuri_len:
        # Nothing of the text is okurigana, but the word is whole without it: whatever okurigana
        # there is was in the stem that the caller trimmed off
        okuri_result = "empty_okuri"
    elif is_whole:
        okuri_result = "full_okuri"
    else:
        okuri_result = "partial_okuri"
    return OkuriResults(
        kana_text[:okuri_len], kana_text[okuri_len:], okuri_result, part_of_speech_for_okuri
    )
