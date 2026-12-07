# Purpose: 「적용 전」 서랍 카드 — 동작 한 번이 카드 하나 · 되돌리기 · 상한 「앞 고침」 을 지킨다.
"""grid-16 — 붙여넣기 · 채우기 · 지우기 · 칸 고침 op 가 남긴 이력 걸음마다 카드 하나(최근이
위)를 초안 덩이(`draft.cards` — 열기 · 다시 받기 · full) · ops 답(`cards`)으로 싣는다. 걸음
꼴(eg.Step)은 그대로이고 이름은 GridDraft 곁 목록(kinds)에 남는다. 되돌린 동작의 카드는
빠지고 다시 실행하면 돌아오며, 이력 상한으로 잘린 걸음의 칸은 「앞 고침」 카드 하나로
모인다."""

from __future__ import annotations

import json
from typing import Any

import pytest
from asgi_driver import http
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.routing import Mount

from capa_simulation import settings
from capa_simulation.api import calc_entry, grid_drafts
from capa_simulation.api.identity_gate import RequestIdentityGate
from capa_simulation.services import edit_grid as eg


@pytest.fixture(scope="module")
def app(tmp_path_factory: pytest.TempPathFactory) -> Any:
    from capa_simulation.api.host import use_data_dir
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("cardsdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    grid_drafts.BOOK.clear()
    use_data_dir(folder)
    inner = Starlette(routes=grid_drafts.routes())
    yield Starlette(
        routes=[Mount("/api/v1", app=inner)], middleware=[Middleware(RequestIdentityGate)]
    )
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()
    grid_drafts.BOOK.clear()


def _call(app: Any, path: str, body: Any, tab: str) -> dict[str, Any]:
    raw = json.dumps(body).encode("utf-8")
    headers = {"content-type": "application/json", "x-capa-tab": tab}
    response = http(app, "POST", "/api/v1" + path, headers=headers, body=raw)
    assert response.status in (200, 201), response.body
    data: dict[str, Any] = json.loads(response.body)["data"]
    return data


class Grid:
    def __init__(self, app: Any, tab: str) -> None:
        self.app, self.tab = app, tab
        opened = _call(app, "/grid-drafts", {"table": "RQ_UPEH"}, tab)
        self.id, self.gen, self.rev = opened["draft_id"], opened["gen"], opened["rev"]
        self.keys, self.months = opened["shell"]["keys"], opened["shell"]["valueCols"]
        self.seq = 0
        assert opened["draft"]["cards"] == []

    def send(self, op: str, **fields: Any) -> dict[str, Any]:
        self.seq += 1
        body = {"seq": self.seq, "at": self.seq, "gen": self.gen, "op": op, **fields}
        data = _call(
            self.app,
            f"/grid-drafts/{self.id}/ops",
            {"mount": "m", "known_rev": self.rev, "ops": [body]},
            self.tab,
        )
        self.rev = data["rev"]
        return data


def _shape(cards: list[dict[str, Any]]) -> list[tuple[str, int]]:
    return [(card["kind"], len(card["cells"])) for card in cards]


def test_each_action_is_one_card_newest_first(app: Any) -> None:
    grid = Grid(app, "cards1")
    k, m = grid.keys, grid.months
    pasted = grid.send("write", rows=k[:2], cols=m[:3], values=[["1", "2", "3"], ["4", "5", "6"]])
    assert _shape(pasted["cards"]) == [("paste", 6)]
    assert sorted(map(tuple, pasted["cards"][0]["cells"])) == [
        (r, c) for r in range(2) for c in range(3)
    ]
    filled = grid.send(
        "fill", rows=k[2:4], cols=m[:2], src={"rows": k[1:2], "cols": m[:2]}, dir="down"
    )
    assert _shape(filled["cards"]) == [("fill", 4), ("paste", 6)]
    cleared = grid.send("clear", rows=k[4:5], cols=m[:3])
    assert cleared["cards"][0]["kind"] == "clear"
    written = grid.send("write", rows=[k[0]], cols=[m[0]], values=[["9"]])
    # 같은 칸을 두 동작이 고쳤으면 그 칸은 나중 카드에 — 붙여넣기 카드는 5칸.
    assert _shape(written["cards"])[0] == ("write", 1)
    assert ("paste", 5) in _shape(written["cards"])


def test_undo_drops_the_card_and_redo_brings_it_back(app: Any) -> None:
    grid = Grid(app, "cards2")
    k, m = grid.keys, grid.months
    grid.send("write", rows=k[:2], cols=m[:3], values=[["1", "2", "3"], ["4", "5", "6"]])
    grid.send("clear", rows=[k[3]], cols=m[:1])
    one = grid.send("write", rows=[k[5]], cols=[m[0]], values=[["7"]])
    assert [kind for kind, _ in _shape(one["cards"])][0] == "write"
    undone = grid.send("undo")
    assert "write" not in [kind for kind, _ in _shape(undone["cards"])]
    redone = grid.send("redo")
    assert _shape(redone["cards"])[0] == ("write", 1)
    # 칸 하나 revert — 그 칸만 빠져 붙여넣기 카드는 5칸.
    reverted = grid.send("revert", rows=[k[0]], cols=[m[0]])
    assert ("paste", 5) in _shape(reverted["cards"])


def test_steps_trimmed_by_the_history_limit_gather_in_one_earlier_card(app: Any) -> None:
    grid = Grid(app, "cards3")
    k, m = grid.keys, grid.months
    spots = [(r, c) for r in range(len(k)) for c in range(len(m))][: eg.UNDO_LIMIT + 2]
    last: dict[str, Any] = {}
    for r, c in spots:
        last = grid.send("write", rows=[k[r]], cols=[m[c]], values=[[str(r + c + 1)]])
    shape = _shape(last["cards"])
    assert shape[-1] == ("earlier", 2)
    assert len(shape) == eg.UNDO_LIMIT + 1


def test_the_state_payload_carries_the_cards(app: Any) -> None:
    grid = Grid(app, "cards4")
    grid.send("write", rows=grid.keys[:1], cols=grid.months[:2], values=[["1", "2"]])
    again = _call(app, "/grid-drafts", {"table": "RQ_UPEH"}, "cards4")
    assert _shape(again["draft"]["cards"]) == [("paste", 2)]
