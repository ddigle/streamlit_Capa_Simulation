# Purpose: 커뮤니티 허브 순수 규칙(아이디 · 예약어 · 겹침 · 걷는 글자 · 4KiB · 말 · 토큰 통)을 본다.

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from typing import Any

import pytest

from capa_simulation.api import community_rules as rules


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("감자", "감자"),
        ("  감자밭_1  ", "감자밭_1"),
        ("Farmer-Kim", "Farmer-Kim"),
        ("ab", "ab"),
        ("가나다라마바사아자차카타", "가나다라마바사아자차카타"),
        ("12", "12"),
        # 풀어 쓴 한글(NFD)도 모아서(NFC) 받는다.
        ("감자", "감자"),
    ],
)
def test_names_that_follow_the_rule_are_kept_trimmed(raw: str, expected: str) -> None:
    assert rules.check_name(raw) == rules.NameCheck(expected, None)


@pytest.mark.parametrize(
    "raw",
    [
        "a",
        "가",
        "가나다라마바사아자차카타파",
        "감자 밭",
        "감자!",
        "<b>",
        "a<b",
        "감\n자",
        "감​자",
        "ㄱㄴ",
        "１２",
        "café",
        "",
        "   ",
        None,
        12,
        ["감자"],
    ],
)
def test_names_out_of_form_are_refused(raw: object) -> None:
    assert rules.check_name(raw) == rules.NameCheck(None, rules.NAME_FORMAT)


@pytest.mark.parametrize(
    "raw",
    [
        "운영",
        "관리자",
        "시스템",
        "admin",
        "ADMIN",
        "System",
        "개발자",
        "Developer",
        "관리자님",
        "my_admin",
    ],
)
def test_reserved_words_are_refused_even_inside_a_name(raw: str) -> None:
    assert rules.check_name(raw) == rules.NameCheck(None, rules.NAME_RESERVED)


def test_names_clash_regardless_of_case() -> None:
    assert rules.name_fold("Farmer") == rules.name_fold("fARMER")
    assert rules.name_fold("감자") != rules.name_fold("고구마")


def test_device_keys_take_the_dev_prefix_either_way() -> None:
    key = "abcDEF0123456789_-"
    assert rules.device_key(key) == f"dev:{key}"
    assert rules.device_key(f"dev:{key}") == f"dev:{key}"
    for bad in ("short", "x" * 65, "abc def 0123456789", "가" * 20, None, 7, "dev:"):
        assert rules.device_key(bad) is None, bad


def test_text_loses_control_invisible_and_markup_characters_but_keeps_emoji_joins() -> None:
    raw = "a\x00b\x1fc‮d​e<f>g h i\ud800j"
    assert rules.clean_text(raw) == "abcdefghij"
    family = "\U0001f468‍\U0001f469‍\U0001f467"
    assert rules.clean_text(family) == family
    assert rules.clean_text("하트️") == "하트️"


def test_values_keep_identifier_keys_finite_numbers_and_bounded_depth() -> None:
    value = {
        "ok": 1,
        "bad key": 2,
        "__proto__": {"x": 1},
        "constructor": 1,
        "f": 1.5,
        "n": math.nan,
        "i": math.inf,
        "list": ["a<b", 1, math.inf, {"deep": True}],
        "s": "x\x07y",
    }
    assert rules.clean_value(value) == {
        "ok": 1,
        "f": 1.5,
        "list": ["ab", 1, {"deep": True}],
        "s": "xy",
    }
    nested: object = 1
    for _ in range(12):
        nested = [nested]
    cleaned = rules.clean_value(nested)
    depth = 0
    while isinstance(cleaned, list):
        depth += 1
        cleaned = cleaned[0] if cleaned else None
    assert depth < rules.MAX_DEPTH


def test_numbers_outside_the_safe_range_are_dropped_not_raised() -> None:
    huge = rules.parse_json("1" + "0" * 400)
    assert rules.clean_value({"x": huge, "y": 2**53 - 1, "z": -(2**53)}) == {"y": 2**53 - 1}
    gate = rules.SayGate()
    kept, _ = gate.admit([{"i": huge, "m": "큰 번호"}, {"i": 1, "m": "말", "t": huge}], 100.0)
    assert kept == [{"i": 1, "m": "말", "t": 0}]
    assert _patch({}, {"sy": [{"i": huge, "m": "x"}], "n": huge}).presence == {"sy": []}


def test_json_constants_are_refused() -> None:
    for text in ('{"x": NaN}', '{"x": Infinity}', '{"x": -Infinity}'):
        with pytest.raises(ValueError):
            rules.parse_json(text)
    assert rules.parse_json('{"x": 1}') == {"x": 1}


def _patch(
    current: Mapping[str, Any], patch: object, gate: rules.SayGate | None = None
) -> rules.Patched:
    return rules.apply_patch(current, patch, sid=3, says=gate or rules.SayGate(), now=100.0)


def test_patch_merges_top_level_and_null_removes_a_field() -> None:
    result = _patch({"x": 1, "y": 2}, {"y": None, "z": "새"})
    assert result.presence == {"x": 1, "z": "새"}
    assert result.changed and result.problem is None
    same = _patch({"x": 1}, {"x": 1})
    assert same.presence == {"x": 1} and not same.changed


def test_patch_drops_the_name_field_and_stamps_the_hub_farm_number() -> None:
    result = _patch({}, {"nm": "사칭", "sid": 15, "x": 4})
    assert result.presence == {"sid": 3, "x": 4}


def test_patch_that_would_exceed_four_kib_is_dropped_whole() -> None:
    current = {"a": "x" * 4000}
    fits = _patch(current, {"b": "y" * 40})
    assert fits.presence is not None and rules.presence_bytes(fits.presence) <= 4096
    over = _patch(current, {"b": "y" * 100})
    assert over.presence is None and over.problem == rules.PATCH_SIZE
    # 바이트로 센다 — 한글은 글자마다 3바이트.
    korean = _patch({}, {"k": "가" * 1400})
    assert korean.presence is None and korean.problem == rules.PATCH_SIZE
    compact = json.dumps({"k": "가"}, ensure_ascii=False, separators=(",", ":"))
    assert rules.presence_bytes({"k": "가"}) == len(compact.encode("utf-8"))


def test_patch_that_is_not_an_object_is_refused() -> None:
    for patch in ([1], "x", 3, None):
        result = _patch({"x": 1}, patch)
        assert result.presence is None and result.problem == rules.PATCH_SHAPE


def test_say_lines_are_cut_to_eighty_and_only_the_last_three_stay() -> None:
    gate = rules.SayGate()
    long = "가" * 120
    items = [{"i": n, "m": f"말{n}", "t": 1} for n in range(1, 5)]
    items[-1]["m"] = long
    kept, dropped = gate.admit(items, 100.0)
    assert [item["i"] for item in kept] == [2, 3, 4]
    assert len(kept[-1]["m"]) == rules.SAY_CHARS
    assert dropped == 0


def test_new_say_lines_spend_a_token_bucket_of_three_refilled_every_seven_tenths() -> None:
    gate = rules.SayGate()
    now = 100.0
    accepted: list[float] = []
    for number in range(1, 6):
        kept, _ = gate.admit([{"i": number, "m": "안녕", "t": 0}], now)
        accepted += [item["i"] for item in kept]
    assert accepted == [1, 2, 3]
    kept, dropped = gate.admit([{"i": 6, "m": "또", "t": 0}], now + 0.69)
    assert kept == [] and dropped == 1
    kept, _ = gate.admit([{"i": 7, "m": "또", "t": 0}], now + 0.71)
    assert [item["i"] for item in kept] == [7]


def test_lines_already_taken_stay_without_spending_and_forged_old_numbers_do_not() -> None:
    gate = rules.SayGate()
    first, _ = gate.admit([{"i": 10, "m": "하나", "t": 0}], 100.0)
    again, dropped = gate.admit(
        [
            {"i": 10, "m": "하나", "t": 0},
            {"i": 5, "m": "옛 번호", "t": 0},
            {"i": 11, "m": "둘", "t": 0},
        ],
        100.0,
    )
    assert [item["i"] for item in again] == [10, 11]
    assert dropped == 0
    assert [item["m"] for item in first] == ["하나"]


def test_say_items_are_cleaned_and_bad_items_are_skipped() -> None:
    gate = rules.SayGate()
    kept, _ = gate.admit(
        [
            {"i": 1, "m": "<script>안녕</script>", "t": 5, "extra": "x"},
            {"i": "2", "m": "번호가 글"},
            {"i": 3, "m": 7},
            {"i": 4, "m": "   "},
            {"i": math.inf, "m": "끝없음"},
            "글",
        ],
        100.0,
    )
    assert kept == [{"i": 1, "m": "script안녕/script", "t": 5}]
    assert gate.admit("목록 아님", 100.0) == ([], 0)


def test_the_patch_bucket_allows_twelve_a_second() -> None:
    bucket = rules.patch_bucket()
    assert sum(bucket.take(100.0) for _ in range(20)) == rules.PATCH_RATE
    assert not bucket.take(100.0)
    assert bucket.take(100.0 + 1 / rules.PATCH_RATE + 1e-6)
