# Purpose: 공정을 안 고른 화면의 모두의 기본 저장은 공정 몫을 쓰지 않음을 지킨다(L21 D7).

"""리드 L21 D7 — 「모두의 기본으로 저장」(`shortening_writes.save_default`)은 화면 값 질의에
공정(`processes`)이 실렸을 때만 공정 몫을 쓴다.

- 고르지 않은 화면(질의에 공정 없음)의 카드 공정은 공용 프로필에서 읽은 값이다 — 그 공정이 이
  시나리오에서 모두 고를 수 없어 판이 빈 채 누르면, 빈 판 저장으로 공용 설정 공정이 지워지지
  않는다(기간은 쓴다). 결과 글의 공정 몫은 공용 설정에 남은 공정이다.
- 판을 비워 「적용」 한 화면(질의 `processes=[]`)은 고른 것이라 지금처럼 빈 목록을 쓴다(「미선택 =
  목표 미달 공정 전체」).

표본 · 도우미는 기존 창구 시험(`test_web_required_shortening` · `test_web_shortening_reform`)
그대로다(합성 DEMO fleet).
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote

from test_web_required_shortening import _blocks, _equipment
from test_web_required_shortening import host as shortening_host  # noqa: F401 — 준비(host)
from test_web_shortening_reform import (
    _profile,
    _put,
    host,  # noqa: F401 — 준비(기존 창구 시험 표본)
)

from capa_simulation.persistence.equipment_cache import clear_shortening_filter_cache


def _absent_only(app: Any) -> dict[str, Any]:
    """공용 설정 공정을 이 시나리오에 없는 이름 하나로 두고 다시 연 카드(판이 빈 채)."""
    first = _blocks(app)["required_shortening/card.values"]
    ordered = [item["value"] for item in first["processes"]]
    _equipment().save_shortening_filter_processes(["DEMO_GONE"], visible=ordered, source="test")
    clear_shortening_filter_cache()
    seeded = dict(_blocks(app)["required_shortening/card.values"])
    assert seeded["selected"] == [] and seeded["absent"] is not None
    return seeded


def test_an_unpicked_screen_keeps_the_shared_processes_and_says_what_is_left(host: Any) -> None:  # noqa: F811
    seeded = _absent_only(host)
    status, body = _put(host, {"start": seeded["start"], "end": seeded["end"], "processes": []})
    assert status == 200 and body["data"]["result"] == "saved", body
    saved = _profile()
    assert saved.processes == ("DEMO_GONE",)
    assert (saved.start_month, saved.end_month) == (seeded["start"], seeded["end"])
    # 공정 몫은 쓰지 않았다 — 결과 글은 공용 설정에 남은 공정(1개)을 말한다(「공정 전체」 아님).
    assert body["data"]["message"].endswith(" · 공정 1개."), body["data"]["message"]
    # 같은 누름을 다시 하면 기간도 그대로라 쓰지 않는다.
    status, again = _put(host, {"start": seeded["start"], "end": seeded["end"], "processes": []})
    assert status == 200 and again["data"]["result"] == "unchanged", again
    assert _profile().processes == ("DEMO_GONE",)


def test_an_emptied_and_applied_board_still_clears_the_shared_processes(host: Any) -> None:  # noqa: F811
    seeded = _absent_only(host)
    picked = f"processes={quote(json.dumps([]))}"
    status, body = _put(
        host, {"start": seeded["start"], "end": seeded["end"], "processes": []}, picked
    )
    assert status == 200 and body["data"]["result"] == "saved", body
    assert _profile().processes == ()
    assert body["data"]["message"].endswith(" · 공정 전체."), body["data"]["message"]


def test_a_picked_process_is_written_as_before(host: Any) -> None:  # noqa: F811
    first = _blocks(host)["required_shortening/card.values"]
    ordered = [item["value"] for item in first["processes"]]
    picked = f"processes={quote(json.dumps(ordered[:1]))}"
    status, body = _put(
        host, {"start": first["start"], "end": first["end"], "processes": ordered[:1]}, picked
    )
    assert status == 200 and body["data"]["result"] == "saved", body
    assert _profile().processes == (ordered[0],)
    assert body["data"]["message"].endswith(" · 공정 1개.")
