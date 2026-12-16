# Purpose: 필요 단축 일정이 공용 공정을 강조로만 받는 것(선택 · 저장 · 수 · CSV 그대로)을 본다.

"""필요 단축 일정 — 공정 공유 2차(설계 규칙 UI-LAY-02 ③ 「저장 기본값은 건드리지 않는다」).

- 공용 공정 하나로 건 강조(`highlight_from=shared` · `highlight_origin`)는 그 카드를 맨 앞에 배지
  「HOME 에서 고른 공정」 으로 세울 뿐이다 — 공정 선택 · KPI · 보드 차례 · 계획 지문은 그대로다.
- 강조가 질의에 실려도 「모두의 기본으로 저장」 이 쓰는 공용 조회 조건(0019)과 내려받기 파일에 들지
  않는다.
- 새 화면이 공정을 가르는 목록(맞댄 공정 · 글자)을 덩이로 함께 낸다.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote

from asgi_driver import http
from test_web_required_shortening import DAY, VIEW, _blocks, _equipment, _get, _send
from test_web_required_shortening import host as shortening_host  # noqa: F401 — 준비(host)
from test_web_shortening_reform import host  # noqa: F401 — 준비(기존 창구 시험 표본)

SHARED = "highlight_from=shared&highlight_origin=HOME"


def _ordered(app: Any) -> list[str]:
    return [item["value"] for item in _blocks(app)["required_shortening/card.values"]["processes"]]


def _without_highlight(blocks: dict[str, Any]) -> dict[str, Any]:
    """강조가 바꾸는 것(카드 차례 · 배지 · 강조 줄 · 지금 강조 공정)을 뺀 나머지 덩이."""
    kept = dict(blocks)
    cards = kept.pop("required_shortening/cards")
    kept.pop("required_shortening/highlight")
    kept["required_shortening/shared_process"] = {
        key: value
        for key, value in kept["required_shortening/shared_process"].items()
        if key not in ("selected", "value")
    }
    kept["cards"] = sorted(
        json.dumps({**card, "highlight": None}, ensure_ascii=False, sort_keys=True)
        for card in cards["items"]
    )
    return kept


def test_a_shared_process_tops_the_cards_with_its_origin_and_nothing_else(host: Any) -> None:  # noqa: F811
    ordered = _ordered(host)
    assert len(ordered) >= 2
    other = ordered[-1]
    picked = quote(json.dumps(ordered))
    plain = _blocks(host, f"processes={picked}")
    blocks = _blocks(host, f"processes={picked}&highlight={quote(other)}&{SHARED}")
    cards = blocks["required_shortening/cards"]["items"]
    assert cards[0]["process"] == other
    assert cards[0]["highlight"] == "HOME 에서 고른 공정"
    assert all(card["highlight"] is None for card in cards[1:])
    # 거르지 않는다 — 나머지 덩이(공정 선택 · KPI · 보드 · 계획 지문 · 알림)는 모두 같다.
    assert _without_highlight(blocks) == _without_highlight(plain)


def test_the_origin_names_the_screen_and_falls_back_to_a_plain_badge(host: Any) -> None:  # noqa: F811
    other = _ordered(host)[-1]
    for origin, badge in (
        ("산출 결과", "산출 결과 에서 고른 공정"),
        ("", "다른 화면에서 고른 공정"),
    ):
        query = f"highlight={quote(other)}&highlight_from=shared&highlight_origin={quote(origin)}"
        cards = _blocks(host, query)["required_shortening/cards"]["items"]
        assert cards[0]["highlight"] == badge


def test_the_block_lists_the_matched_processes_for_the_marks(host: Any) -> None:  # noqa: F811
    blocks = _blocks(host)
    block = blocks["required_shortening/shared_process"]
    card = blocks["required_shortening/card.values"]["processes"]
    assert [block["screen"], block["mode"]] == ["필요 단축 일정", "single"]
    assert list(zip(block["options"], block["texts"], strict=True)) == [
        (item["value"], item["label"]) for item in card
    ]


def test_a_shared_highlight_never_reaches_the_shared_profile_or_the_files(host: Any) -> None:  # noqa: F811
    ordered = _ordered(host)
    saved, other = ordered[0], ordered[-1]
    seeded = _blocks(host)["required_shortening/card.values"]
    query = f"{DAY}&processes={quote(json.dumps([saved]))}&highlight={quote(other)}&{SHARED}"
    body = {"start": seeded["start"], "end": seeded["end"], "processes": [saved]}
    status, reply = _send(host, "PUT", f"/api/v1/shortening/filter-profile?{query}", body)
    assert status == 200, reply
    assert _equipment().load_shortening_filter_profile().processes == (saved,)
    picked = f"{DAY}&processes={quote(json.dumps([saved]))}"
    keys = [item["key"] for item in _blocks(host)["required_shortening/downloads"]["items"]]
    tables = [key for key in keys if key.endswith("csv")]
    assert tables
    for key in tables:
        plain = http(host, "GET", f"{VIEW}/files/{key}?{picked}")
        marked = http(host, "GET", f"{VIEW}/files/{key}?{query}")
        assert plain.status == marked.status == 200, key
        assert plain.body == marked.body, key
    status, refused = _get(host, f"{VIEW}?{DAY}&highlight=x&highlight_from=nowhere")
    assert (status, refused["error"]) == (422, "bad_highlight_from")
