# Purpose: 텃밭마을 차림 규칙(꾸밈 글자 lx · 옷 표 · 산 것 · 모자 밑 머리 · 사람 상자)을 본다.

"""게임 문서의 차림 규칙(`frontend/village/rules/look.js` — DOM · 캔버스 · 다리 0)을 node 에서
그대로 들여 벡터(`tests/fixtures/community/village_wear.json`)와 견준다. 기대값은 정한 꼴을 손으로
적은 것이다.

- **표**: 자리 열의 차례 · 자리마다 줄의 차례(번호가 곧 부호 — 끝에만 덧붙인다) · 앞 여섯 자리와
  줄 0 만 공짜. 다섯 자리 모습 글자(`lk`)의 규칙은 그대로다(옛 화면은 모르는 번호 하나에 모습을
  통째로 기본으로 바꾸므로 늘리지 않는다).
- **글자 lx**: 왕복 · 틀린 글자 · 표 밖 번호는 그 자리만 0 · 모두 0 이면 빈 글 · 긴 글은 받지 않음.
- **내 저장의 차림**: 안 가진 것 · 모르는 번호는 보내고 그릴 때만 벗고(`fixWear`), 한 자리를 바꿀 때
  (`setWear`) 다른 자리의 모르는 글자와 열째 뒤 글자를 지킨다 — 뒤 판이 입힌 것이 남게.
- **산 것 목록**: 줄지 않고, 반려동물 옷(`pet_…`) · 모르는 id 가 남고, 두 번 들지 않는다.
  저장 규칙(`rules/save.js`)을 거친 뒤에도 그렇다.
- **모자 밑 머리**(`hairUnder`): 옛 머리 모양 「챙 모자」 와 올림 머리가 모자마다 어떻게 바뀌나.
- **사람 상자**(`personBox`): 모자 · 머리 모양이 넓히는 만큼과 머리 위 글을 올릴 만큼. 그림과
  맞는지는 `test_village_wear_art.py` 가 본다.
"""

from __future__ import annotations

import json
import re
from itertools import product
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RULES = PROJECT_ROOT / "frontend" / "village" / "rules"
VECTORS = Path(__file__).resolve().parent / "fixtures" / "community" / "village_wear.json"

_RUNNER = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
async function main() {
  const L = await import(input.look), S = await import(input.save);
  const V = input.vectors, frozen = JSON.stringify(V);
  const out = {
    lk: {
      skin: L.SKIN.length, hairs: L.HAIRS, hairc: L.HAIRC.length,
      shirt: L.SHIRT.length, pants: L.PANTS.length,
      valid: V.lk.valid.map(([raw]) => [raw, L.validLook(raw)]),
    },
    lx: L.LX, wear: L.WEAR,
    read: V.read.map((c) => L.readLx(c.raw)),
    write: V.write.map((c) => L.writeLx(c.list)),
    fix: V.fix.map((c) => L.fixWear(c.wear, c.own)),
    set: V.set.map((c) => L.setWear(c.wear, c.slot, c.n)),
    has: V.has.map((c) => L.hasWear(c.own, c.slot, c.n)),
    own: V.own.map((c) => L.addOwn(c.own, c.id)),
    own_is_new: V.own.map((c) => L.addOwn(c.own, c.id) !== c.own),
    hair: V.hair.map((c) => L.hairUnder(c.lk, c.lx)),
    box: V.box.map((c) => L.personBox(c.lk, c.lx, c.pose)),
    // 자리마다 줄 하나씩 — 글로 갔다가 같은 번호로 돌아오나
    round: L.LX.flatMap((slot, i) => L.WEAR[slot].map((_, n) => {
      const list = L.LX.map((_s, j) => (j === i ? n : 0)), text = L.writeLx(list);
      return [slot, n, text, L.readLx(text).every((v, j) => v === list[j])];
    })),
    hairs: input.looks.map((lk) => (
      L.WEAR.hat.map((_, n) => L.hairUnder(lk, L.setWear('', 'hat', n)))
    )),
  };
  // 산 것을 더한 저장을 두 번 다시 맞춘다 — 저장은 차림을 고치지 않고, 벗기는 것은 보낼 때만
  const raw = { ...S.fixSave(null), wear: input.kept.wear };
  raw.own = input.kept.own.reduce(L.addOwn, []);
  const once = S.fixSave(raw), twice = S.fixSave(JSON.parse(JSON.stringify(once)));
  out.saved = [once, twice].map(({ own, wear }) => ({ own, wear, sent: L.fixWear(wear, own) }));
  // 받은 벡터(산 것 목록 · 줄 번호 열)를 고치지 않나
  out.untouched = JSON.stringify(V) === frozen;
  process.stdout.write(JSON.stringify(out));
}
main().catch((error) => { process.stderr.write(String(error && error.stack)); process.exit(1); });
"""


def _load() -> dict[str, Any]:
    data = json.loads(VECTORS.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


WEAR = _load()
LOOKS = [f"0{hair}000" for hair in range(4)]
# 왕관(산 것) · 안 산 목도리 · 이 판이 모르는 열한째 글자를 입은 저장
KEPT = {"own": ["hat_crown", "pet_h_ribbon", "zz_later"], "wear": "AAAAAAGDAAB"}


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    payload = {
        "look": (RULES / "look.js").as_uri(),
        "save": (RULES / "save.js").as_uri(),
        "vectors": WEAR,
        "looks": LOOKS,
        "kept": KEPT,
    }
    result = run_js_json(_RUNNER, what="텃밭마을 차림 규칙", stdin=json.dumps(payload))
    assert isinstance(result, dict)
    return result


def _wrong(name: str, got: list[Any]) -> str:
    cases = WEAR[name]
    assert len(got) == len(cases)
    return "\n".join(
        f"{case.get('why', case)}\n  기대 {case['want']!r}\n  나온 값 {value!r}"
        for case, value in zip(cases, got, strict=True)
        if value != case["want"]
    )


def test_the_five_digit_look_is_frozen(ran: dict[str, Any]) -> None:
    """다섯 자리 모습 글자는 칸마다의 가짓수까지 그대로 — 새로 고르는 것은 모두 `lx` 에 있다."""
    assert ran["lk"] == WEAR["lk"]


def test_no_hair_is_called_a_hat(ran: dict[str, Any]) -> None:
    """머리 모양을 고르는 줄의 이름이 모자 자리나 거기 걸친 것과 겹치지 않는다."""
    hairs = [*ran["lk"]["hairs"], *(row["n"] for row in ran["wear"]["hair"][1:])]
    assert len(hairs) == len(set(hairs)) == 7
    assert not {"모자", *(row["n"] for row in ran["wear"]["hat"])} & set(hairs)


def test_the_wear_table_order_is_pinned(ran: dict[str, Any]) -> None:
    """자리의 차례와 줄의 차례가 곧 부호다 — 끝에 덧붙일 때만 이 표를 함께 늘린다."""
    assert ran["lx"] == WEAR["slots"] == list(WEAR["table"])
    assert list(ran["wear"]) == WEAR["slots"]
    got = {slot: [row["id"] for row in rows[1:]] for slot, rows in ran["wear"].items()}
    assert got == WEAR["table"]
    ids = [row_id for rows in got.values() for row_id in rows]
    assert len(ids) == len(set(ids)) and all(re.fullmatch(r"[a-z][a-z0-9_]{0,31}", i) for i in ids)
    # 반려동물 옷과 같은 목록(own)에 드니 그 앞글자를 쓰지 않는다
    assert not [i for i in ids if i.startswith("pet_")]


def test_every_row_has_a_name_and_only_hats_know_the_bun(ran: dict[str, Any]) -> None:
    for slot, rows in ran["wear"].items():
        names = [row["n"] for row in rows]
        assert all(names) and len(names) == len(set(names)), slot
        assert (rows[0]["id"], rows[0]["free"]) == ("", True), slot
        assert [row.get("free", False) for row in rows[1:]] == [slot in WEAR["free"]] * len(
            rows[1:]
        )
        assert {row["id"]: row["hair"] for row in rows if "hair" in row} == (
            WEAR["bun"] if slot == "hat" else {}
        )


def test_the_code_goes_and_comes_back(ran: dict[str, Any]) -> None:
    """줄마다 글로 갔다가 같은 번호로 — 줄 0 은 빈 글, 나머지는 열 글자."""
    assert len(ran["round"]) == sum(len(rows) + 1 for rows in WEAR["table"].values())
    assert [row for row in ran["round"] if not row[3]] == []
    assert {len(text) for _, n, text, _ in ran["round"] if n} == {10}
    assert {text for _, n, text, _ in ran["round"] if not n} == {""}


def test_a_received_code_loses_only_the_wrong_slot(ran: dict[str, Any]) -> None:
    assert not (wrong := _wrong("read", ran["read"])), wrong
    assert not (wrong := _wrong("write", ran["write"])), wrong


def test_only_owned_things_are_worn(ran: dict[str, Any]) -> None:
    assert not (wrong := _wrong("fix", ran["fix"])), wrong
    assert not (wrong := _wrong("has", ran["has"])), wrong


def test_changing_one_slot_keeps_what_this_build_does_not_know(ran: dict[str, Any]) -> None:
    assert not (wrong := _wrong("set", ran["set"])), wrong


def test_owned_things_never_shrink(ran: dict[str, Any]) -> None:
    assert not (wrong := _wrong("own", ran["own"])), wrong
    assert all(ran["own_is_new"]) and ran["untouched"]
    for case, got in zip(WEAR["own"], ran["own"], strict=True):
        if isinstance(case["own"], list):
            assert got[: len(case["own"])] == case["own"], case["why"]


def test_the_save_keeps_bought_things_it_does_not_know(ran: dict[str, Any]) -> None:
    """저장 규칙(`rules/save.js`)을 거쳐도 반려동물 옷 · 모르는 id 와 입은 글자가 그대로다."""
    assert ran["saved"] == [{**KEPT, "sent": "AAAAAAGAAA"}] * 2


def test_hair_under_a_hat(ran: dict[str, Any]) -> None:
    assert not (wrong := _wrong("hair", ran["hair"])), wrong
    # 머리 모양 넷 × 모자(안 씀 + 여섯) — 짧은 · 긴 머리는 어느 모자 밑에서도 그대로
    hats: list[str | None] = [None, *(WEAR["bun"][hat] for hat in WEAR["table"]["hat"])]
    want = [[hair] * len(hats) for hair in range(4)]
    for hair, (n, bun) in product((2, 3), enumerate(hats)):
        if bun and (hair == 3 or bun == "hide"):
            want[hair][n] = 0
    assert ran["hairs"] == want


def test_the_person_box_grows_with_hats_and_hair(ran: dict[str, Any]) -> None:
    assert not (wrong := _wrong("box", ran["box"])), wrong
