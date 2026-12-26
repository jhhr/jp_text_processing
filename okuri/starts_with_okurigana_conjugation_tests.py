"""Cases for `starts_with_okurigana_conjugation`, run with pytest from `anki_shared/`:

    python -m pytest jp_text_processing/okuri/starts_with_okurigana_conjugation_tests.py

Pass `--log-cli-level=debug` to see what a case logged; pytest captures the package logger on
its own, so nothing here has to turn logging on.

A case's id is `kanji[kanji_reading]kanji_okurigana + kana_text`, the arguments it is called
with. The expected value is the whole `OkuriResults`:
`(okurigana, rest, result, part_of_speech)`.

A case that is known to fail gets `marks=pytest.mark.xfail(reason="...", strict=True)` in its
`pytest.param`: strict so an unexpected pass fails the run and the reason gets dropped. None of
the cases below need it today.
"""

import pytest

from .starts_with_okurigana_conjugation import starts_with_okurigana_conjugation

CASES = [
    # full okuri tests
    pytest.param(
        "かったら",
        "い",
        "無",
        "な",
        ("かったら", "", "full_okuri", "adj-i"),
        id="無[な]い + かったら",
    ),
    pytest.param(
        "ったか",
        "る",
        "去",
        "さ",
        ("った", "か", "full_okuri", "v5r"),
        id="去[さ]る + ったか",
    ),
    pytest.param(
        "ないで",
        "る",
        "在",
        "あ",
        ("ないで", "", "full_okuri", "v5r-i"),
        id="在[あ]る + ないで",
    ),
    pytest.param(
        "んでくれ",
        "ぬ",
        "死",
        "し",
        ("んで", "くれ", "full_okuri", "v5n"),
        id="死[し]ぬ + んでくれ",
    ),
    pytest.param(
        "くない",
        "きい",
        "大",
        "おお",
        ("くない", "", "full_okuri", "adj-i"),
        id="大[おお]きい + くない",
    ),
    pytest.param(
        "くないよ",
        "さい",
        "小",
        "ちい",
        ("くない", "よ", "full_okuri", "adj-i"),
        id="小[ちい]さい + くないよ",
    ),
    pytest.param(
        "している",
        "る",
        "為",
        "す",
        ("して", "いる", "full_okuri", "vs-i"),
        id="為[す]る + している",
    ),
    pytest.param(
        "させられた",
        "る",
        "為",
        "す",
        ("させられた", "", "full_okuri", "vs-i"),
        id="為[す]る + させられた",
    ),
    pytest.param(
        "せずに",
        "る",
        "為",
        "す",
        ("せず", "に", "full_okuri", "vs-i"),
        id="為[す]る + せずに",
    ),
    pytest.param(
        "してた",
        "する",
        "動",
        "どう",
        # suru verbs should be vs-s but that's difficult to detect
        # When actually dealing with suru verbs, part_of_speech should be provided to the function
        # to get the correct okuri progression
        ("してた", "", "full_okuri", "vs-i"),
        id="動[どう]する + してた",
    ),
    pytest.param(
        "いでる",
        "ぐ",
        "泳",
        "およ",
        ("いで", "る", "full_okuri", "v5g"),
        id="泳[およ]ぐ + いでる",
    ),
    pytest.param(
        "いです",
        "い",
        "良",
        "よ",
        ("い", "です", "full_okuri", "adj-i"),
        id="良[よ]い + いです",
    ),
    pytest.param(
        "つ",
        "つ",
        "待",
        "ま",
        ("つ", "", "full_okuri", "v5t"),
        id="待[ま]つ + つ",
    ),
    pytest.param(
        "いてたか",
        "く",
        "聞",
        "き",
        ("いて", "たか", "full_okuri", "v5k"),
        id="聞[き]く + いてたか",
    ),
    pytest.param(
        "たい",
        "る",
        "見",
        "み",
        ("たい", "", "full_okuri", "v1"),
        id="見[み]る + たい",
    ),
    pytest.param(
        "った",
        "る",
        "去",
        "さ",
        ("った", "", "full_okuri", "v5r"),
        id="去[さ]る + った",
    ),
    pytest.param(
        "れど",
        "る",
        "然",
        "さ.る",
        ("れど", "", "full_okuri", "vr"),
        id="然[さ]る + れど",
    ),
    pytest.param(
        "らずんば",
        "る",
        "然",
        "しか.る",
        ("らずんば", "", "full_okuri", "vr"),
        id="然[しか]る + らずんば",
    ),
    # Every conditional has its concessive
    pytest.param(
        "けども",
        "く",
        "行",
        "い",
        ("けども", "", "full_okuri", "v5k-s"),
        id="行[い]く + けども",
    ),
    pytest.param(
        "れどまだ",
        "べる",
        "食",
        "た",
        ("れど", "まだ", "full_okuri", "v1"),
        id="食[た]べる + れどまだ",
    ),
    pytest.param(
        "けれども",
        "い",
        "高",
        "たか",
        ("けれども", "", "full_okuri", "adj-i"),
        id="高[たか]い + けれども",
    ),
    pytest.param(
        # the euphonic す of する goes before the concessive as before the conditional
        "すれど",
        "る",
        "為",
        "す",
        ("すれど", "", "full_okuri", "vs-i"),
        id="為[す]る + すれど",
    ),
    # the next word begins like a conjugation, and the okurigana ends before it
    pytest.param(
        "きながら",
        "く",
        "歩",
        "ある",
        ("き", "ながら", "full_okuri", "v5k"),
        id="歩[ある]く + きながら",
    ),
    pytest.param(
        "くなる",
        "い",
        "高",
        "たか",
        ("く", "なる", "full_okuri", "adj-i"),
        id="高[たか]い + くなる",
    ),
    pytest.param(
        # MeCab knows 飛びたつ as one word, so び being a form of 飛ぶ is what there is to go by
        "びたつ",
        "ぶ",
        "飛",
        "と",
        ("び", "たつ", "full_okuri", "v5b"),
        id="飛[と]ぶ + びたつ",
    ),
    pytest.param(
        # MeCab doesn't know 抔う, and makes 抔 a noun with a word いなよ after it
        "いなよ",
        "う",
        "抔",
        "すく",
        ("い", "なよ", "full_okuri", "v5u"),
        id="抔[すく]う + いなよ",
    ),
    # The table has the start of these conjugations, MeCab the rest
    pytest.param(
        "きたくないと",
        "く",
        "行",
        "い",
        ("きたくない", "と", "full_okuri", "v5k-s"),
        id="行[い]く + きたくないと",
    ),
    pytest.param(
        "かれなかったから",
        "く",
        "行",
        "い",
        ("かれなかった", "から", "full_okuri", "v5k-s"),
        id="行[い]く + かれなかったから",
    ),
    pytest.param(
        # MeCab has this one as 食べた, か and ったら
        "たかったら",
        "べる",
        "食",
        "た",
        ("たかったら", "", "full_okuri", "v1"),
        id="食[た]べる + たかったら",
    ),
    pytest.param(
        # but not this one, which is 食べた and から
        "たから",
        "べる",
        "食",
        "た",
        ("た", "から", "full_okuri", "v1"),
        id="食[た]べる + たから",
    ),
    pytest.param(
        # 行ける is a verb of its own to MeCab, and one of 行く's conjugations here
        "ければいい",
        "く",
        "行",
        "い",
        ("ければ", "いい", "full_okuri", "v5k-s"),
        id="行[い]く + ければいい",
    ),
    pytest.param(
        # the okurigana ends at the て, as it does in 食べられている
        "られてる",
        "べる",
        "食",
        "た",
        ("られて", "る", "full_okuri", "v1"),
        id="食[た]べる + られてる",
    ),
    pytest.param(
        # 食べられる is an ichidan verb, whose bare stem is a form
        "られそう",
        "べる",
        "食",
        "た",
        ("られ", "そう", "full_okuri", "v1"),
        id="食[た]べる + られそう",
    ),
    pytest.param(
        # MeCab doesn't know 淹, but it does know いれる
        "たくない",
        "れる",
        "淹",
        "い",
        ("たくない", "", "full_okuri", "v1"),
        id="淹[い]れる + たくない",
    ),
    pytest.param(
        # ない is an ending on a verb, but nothing goes on たら
        "ったらなかった",
        "う",
        "言",
        "い",
        ("ったら", "なかった", "full_okuri", "v5u"),
        id="言[い]う + ったらなかった",
    ),
    # The table has a longer conjugation here, that is only the start of the next word
    pytest.param(
        "くなら",
        "く",
        "行",
        "い",
        ("く", "なら", "full_okuri", "v5k-s"),
        id="行[い]く + くなら",
    ),
    pytest.param(
        "ったらしい",
        "く",
        "行",
        "い",
        ("った", "らしい", "full_okuri", "v5k-s"),
        id="行[い]く + ったらしい",
    ),
    pytest.param(
        "けどんどん",
        "く",
        "行",
        "い",
        ("け", "どんどん", "full_okuri", "v5k-s"),
        id="行[い]く + けどんどん",
    ),
    pytest.param(
        "たまわる",
        "ける",
        "受",
        "う",
        ("", "たまわる", "empty_okuri", "v1"),
        id="受[う]ける + たまわる",
    ),
    pytest.param(
        # but not here, where MeCab has the なって of なる
        "くなって",
        "く",
        "行",
        "い",
        ("くな", "って", "full_okuri", "v5k-s"),
        id="行[い]く + くなって",
    ),
    pytest.param(
        # な only forbids a verb, on anything else it is a word of its own
        "いなって",
        "い",
        "高",
        "たか",
        ("い", "なって", "full_okuri", "adj-i"),
        id="高[たか]い + いなって",
    ),
    pytest.param(
        "ったなって",
        "く",
        "行",
        "い",
        ("った", "なって", "full_okuri", "v5k-s"),
        id="行[い]く + ったなって",
    ),
    pytest.param(
        # nor here, where it has いも
        "かれたいもの",
        "く",
        "行",
        "い",
        ("かれたい", "もの", "full_okuri", "v5k-s"),
        id="行[い]く + かれたいもの",
    ),
    # 来る, with the stem it has in the form
    pytest.param(
        "なかったら",
        "る",
        "来",
        "こ",
        ("なかったら", "", "full_okuri", "vk"),
        id="来[こ]る + なかったら",
    ),
    pytest.param(
        # 来させる is the causative of a verb 来す to MeCab
        "させたら",
        "る",
        "来",
        "こ",
        ("させたら", "", "full_okuri", "vk"),
        id="来[こ]る + させたら",
    ),
    pytest.param(
        # which is what it is here
        "させたくない",
        "す",
        "来",
        "きた",
        ("させたくない", "", "full_okuri", "v5s"),
        id="来[きた]す + させたくない",
    ),
    pytest.param(
        # 来る is an adnominal to MeCab before the なって it finds here
        "るなって",
        "る",
        "来",
        "く",
        ("るな", "って", "full_okuri", "vk"),
        id="来[く]る + るなって",
    ),
    pytest.param(
        # MeCab doesn't know 來, and is asked about 来
        "ませんか",
        "る",
        "來",
        "き",
        ("ません", "か", "full_okuri", "vk"),
        id="來[き]る + ませんか",
    ),
    # partial okuri tests
    pytest.param(
        # 聞[き]い is only the start of 聞[き]いて/聞[き]いた, the text ends mid-conjugation
        "い",
        "く",
        "聞",
        "き",
        ("い", "", "partial_okuri", "v5k"),
        id="聞[き]く + い",
    ),
    pytest.param(
        # 泳[およ]ぐ takes いで/いだ, so た is not a continuation and 泳[およ]い is left partial
        "いた",
        "ぐ",
        "泳",
        "およ",
        ("い", "た", "partial_okuri", "v5g"),
        id="泳[およ]ぐ + いた",
    ),
    pytest.param(
        # The walk stopped part-way, but in no other word. な is a particle to MeCab
        "なよ",
        "べる",
        "食",
        "た",
        ("な", "よ", "partial_okuri", "v1"),
        id="食[た]べる + なよ",
    ),
    # empty okuri tests
    pytest.param(
        # 恥[は]ずかしげな is an i-adjective, not na-adjective!
        "げな",
        "ずかしい",
        "恥",
        "は",
        ("", "げな", "empty_okuri", "adj-i"),
        id="恥[は]ずかしい + げな",
    ),
    pytest.param(
        # 古くさい is the bare 古 and くさい, not 古く
        "くさい",
        "い",
        "古",
        "ふる",
        ("", "くさい", "empty_okuri", "adj-i"),
        id="古[ふる]い + くさい",
    ),
    pytest.param(
        # 駆けずり回る: an ichidan verb is compounded by its bare stem, the け trimmed off here
        "ずり",
        "ける",
        "駆",
        "か",
        ("", "ずり", "empty_okuri", "v1"),
        id="駆[か]ける + ずり",
    ),
    pytest.param(
        # the same, where the next word begins like 駆けます
        "まわる",
        "ける",
        "駆",
        "か",
        ("", "まわる", "empty_okuri", "v1"),
        id="駆[か]ける + まわる",
    ),
    # no okuri tests
    pytest.param(
        # 来[き] is a bare stem as 見 is
        "ながら",
        "る",
        "来",
        "き",
        ("", "ながら", "no_okuri", None),
        id="来[き]る + ながら",
    ),
    pytest.param(
        # 見る has no okurigana but its conjugation, so its bare stem has none to find; 見方 is
        # the noun 見 plus かた
        "かた",
        "る",
        "見",
        "み",
        ("", "かた", "no_okuri", None),
        id="見[み]る + かた",
    ),
    pytest.param(
        "こむ",
        "む",
        "読",
        "よ",
        ("", "こむ", "no_okuri", None),
        id="読[よ]む + こむ",
    ),
    pytest.param(
        # nor when the next word begins like 見ます
        "まわる",
        "る",
        "見",
        "み",
        ("", "まわる", "no_okuri", None),
        id="見[み]る + まわる",
    ),
    pytest.param(
        # the noun 歌 with おしえて after it, which begins like 歌おう
        "おしえて",
        "う",
        "歌",
        "うた",
        ("", "おしえて", "no_okuri", None),
        id="歌[うた]う + おしえて",
    ),
    pytest.param(
        # さながら is a word of its own, and な would be the start of ない if 然る took it as 有る
        # does
        "ながら",
        "る",
        "然",
        "さ.る",
        ("", "ながら", "no_okuri", None),
        id="然[さ]る + ながら",
    ),
]


@pytest.mark.parametrize("kana_text, kanji_okurigana, kanji, kanji_reading, expected", CASES)
def test_starts_with_okurigana_conjugation(
    kana_text: str,
    kanji_okurigana: str,
    kanji: str,
    kanji_reading: str,
    expected: tuple[str, str, str, str],
):
    result = starts_with_okurigana_conjugation(kana_text, kanji_okurigana, kanji, kanji_reading)
    assert tuple(result) == expected


if __name__ == "__main__":
    # Habit, and the `-m` form the other suites still use, keeps working.
    raise SystemExit(pytest.main([__file__]))
