# Purpose: 텃밭마을 사람 누르기 판정(사람 상자 안 · 겹치면 앞사람 하나)을 손으로 셈한 벡터와 견준다.

"""게임 문서의 사람 누르기 판정(`frontend/village/rules/hit.js` — DOM · 캔버스 · 다리 0)을 node 에서
ES 모듈로 들여 벡터(`tests/fixtures/community/village_hit.json`)와 견준다. 기대값은 사람 상자
벡터(`village_person.json`)의 상자로 손으로 셈해 적은 것이라 판정이 바뀌면 여기서 빨강이 된다
(고친 판정이 맞으면 저장소 밖 하네스 곁 `gen_hit_vectors.py` 의 손 셈 줄을 고쳐 벡터를 다시 적는다).

- **상자 안**(`personHit`): 상자는 `personBox(lk, lx, po)` 를 반올림한 발 점에 놓고(그림과 같은
  자리) 왼쪽 · 위 끝은 안, 오른쪽 · 아래 끝은 밖이다. 머리 모양(올림 머리 · 모자) · 자세(바닥 ·
  자리 앉음 — 모르는 자세는 서 있음) · 틀린 모습 글자(기본 모습 상자) · 발 점 반올림.
- **고르기**(`pickPerson`): 누른 점이 든 사람 가운데 발 점 y(반올림 전)가 큰 사람, 같으면 목록에서
  뒤에 든 사람 — 그리기 차례(y 차례 · 같은 y 는 넣은 차례, 나는 맨 끝)와 같아 앞에 보이는 사람이다.
  아무도 없으면 null.

캔버스에서 실제로 사람을 눌러 사람 카드가 뜨는지는 저장소 밖 하네스(`pcard.py`)가 본다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RULES = PROJECT_ROOT / "frontend" / "village" / "rules"
VECTORS = Path(__file__).resolve().parent / "fixtures" / "community" / "village_hit.json"

_RUNNER = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
async function main() {
  const H = await import(input.url);
  const V = input.vectors;
  return {
    hit: V.hit.map((c) => H.personHit(c.person, ...c.at)),
    pick: V.pick.map((c) => H.pickPerson(c.list, ...c.at)),
  };
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""

HIT = json.loads(VECTORS.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    """node 한 번으로 모든 벡터를 지금 판정에 돌린 값."""
    stdin = {"url": (RULES / "hit.js").as_uri(), "vectors": HIT}
    got = run_js_json(_RUNNER, what="village hit", stdin=json.dumps(stdin, ensure_ascii=False))
    assert isinstance(got, dict)
    return got


def _differ(cases: list[dict[str, Any]], got: list[Any]) -> str:
    """기대와 다른 벡터를 `why` 와 함께 한 줄씩."""
    assert len(got) == len(cases)
    return "\n".join(
        f"{case['why']}: 기대 {case['want']!r} · 실제 {value!r}"
        for case, value in zip(cases, got, strict=True)
        if value != case["want"]
    )


def test_a_point_inside_a_person_box(ran: dict[str, Any]) -> None:
    """상자 안 — 반올림한 발 점에 놓은 personBox, 왼쪽 · 위 끝은 안 · 오른쪽 · 아래 끝은 밖, 머리
    모양 · 자세 · 틀린 모습 글자마다."""
    assert not _differ(HIT["hit"], ran["hit"])


def test_the_front_person_is_picked(ran: dict[str, Any]) -> None:
    """겹치면 발 점 y 가 큰 사람, 같으면 목록 뒤(나는 맨 끝) — 앞에 보이는 사람 하나, 없으면 null"""
    assert not _differ(HIT["pick"], ran["pick"])


def test_the_vectors_cover_both_ways_of_a_tie() -> None:
    """같은 y 갈래는 목록 차례를 바꾼 짝이 함께 있어야 「목록 뒤」 가 우연이 아님을 본다."""
    ties = [
        case
        for case in HIT["pick"]
        if len(case["list"]) == 2 and len({p["y"] for p in case["list"]}) == 1
    ]
    assert len({case["want"] for case in ties}) >= 2
