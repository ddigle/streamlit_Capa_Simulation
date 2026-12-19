# Purpose: 개선 카드 읽기 창구(R15 ~ R21)의 답 꼴 · 차례 · 범위 · 판 번호 · 엑셀을 본다.

"""`api/improve_views` — 메모리 저장소(자리 ready 흉내) 위에서 창구를 부른다.

도면 섬 · 공식 도면은 대역으로 갈음하고(값은 합성), 한 시험만 합성 데모 fleet DB 로 진짜 섬을
짓는다. 답 칸 이름은 `frontend/src/improve/types.ts` 의 타입을 읽어 열쇠 집합으로 맞댄다.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import AsgiResponse, http
from improve_fakes import MemoryDrive, draft, jpeg_bytes, writer
from improve_shapes import API_TYPES, Shapes, improve_shapes, type_table
from starlette.applications import Starlette
from starlette.routing import Mount, Route

from capa_simulation import settings
from capa_simulation.api import heavy_gate, improve_gate, improve_plan, improve_views, space_editor
from capa_simulation.api.app import ApiHeaders
from capa_simulation.auth import grades, request_context
from capa_simulation.io import bucket_place
from capa_simulation.io import improve_store as S
from capa_simulation.io.bucket_place import PlaceInfo
from capa_simulation.io.s3_small import S3Target
from capa_simulation.services import improve_range, improve_report, improve_tally
from capa_simulation.services.improve_around import FloorFrame, FloorPlan, PlanBox

TODAY = date(2026, 12, 18)
FLOOR = "C1-2F"
TARGET = S3Target("http://127.0.0.1:9", "demo-bucket", "us-east-1", "demo-key", "demo-secret")
A = writer("A")
B = writer("B")
VIEW = jpeg_bytes(1600, 900)
THUMB = jpeg_bytes(400, 225)
TEXT = "합성 글"
VIEW_PATHS = (
    "/views/improve_map/fab",
    f"/views/improve_map/floors/{FLOOR}",
    "/views/improve_cards",
    f"/improve/pins?floor={FLOOR}",
    "/views/improve_report",
)
XLSX_PATHS = ("/improve/cards.xlsx?v=1", "/improve/report.xlsx?v=1")


def _other() -> str:
    """두 번째 층 낱말 — FAB 층 가운데 `FLOOR` 가 아닌 첫 층."""
    return next(word for word in improve_plan.floor_words() if word != FLOOR)


@pytest.fixture(scope="module")
def shapes() -> Shapes:
    return improve_shapes()


# --------------------------------------------------------------------------- 자리 · 대역
@dataclass
class Lab:
    drive: MemoryDrive
    store: S.ImproveStore
    app: Any
    frames: dict[str, FloorFrame]
    plans: list[tuple[date, tuple[str, ...]]] = field(default_factory=list)
    assumed: bool = False
    built: list[str] = field(default_factory=list)

    def get(self, target: str) -> AsgiResponse:
        return http(self.app, "GET", f"/api/v1{target}")

    def data(self, target: str) -> dict[str, Any]:
        answer = self.get(target)
        assert answer.status == 200, (target, answer.text)
        body: dict[str, Any] = json.loads(answer.body)["data"]
        return body

    def refusal(self, target: str) -> tuple[int, str]:
        answer = self.get(target)
        return answer.status, json.loads(answer.body)["error"]


def _app() -> Any:
    return ApiHeaders(Starlette(routes=[Mount("/api/v1", routes=list(improve_views.ROUTES))]))


def _island(scope: str) -> dict[str, Any]:
    return {"key": f"demo-{scope}", "data": {"scope": scope, "items": []}, "events": []}


def _plan(word: str, day: date, frame: FloorFrame) -> FloorPlan:
    unit = PlanBox(name="DEMO-EQP-01", x=10.0, y=35.0, w=5.0, h=5.0)
    column = PlanBox(name="A-3", x=0.0, y=0.0, w=1.0, h=1.0)
    return FloorPlan(
        floor=word,
        day=day,
        canvas_w=frame.canvas_w,
        canvas_h=frame.canvas_h,
        active=frame.active,
        zones=(),
        bays=(),
        units=(unit,),
        columns=(column,),
    )


@pytest.fixture(autouse=True)
def _fresh(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """끄개 기본(on) · 제한 없는 사람 · 업무 오늘은 합성 날."""
    monkeypatch.delenv(S.SWITCH_ENV, raising=False)
    monkeypatch.setattr(grades, "_SOURCE", None)
    monkeypatch.setattr(request_context, "_SCREEN_SOURCE", None)
    monkeypatch.setattr(improve_gate, "today", lambda: TODAY)
    S.reset()
    yield
    S.reset()


def _ready(monkeypatch: pytest.MonkeyPatch, store: S.ImproveStore) -> None:
    monkeypatch.setattr(bucket_place, "place", lambda: PlaceInfo("ready", TARGET, True))
    monkeypatch.setattr(S, "store", lambda: store)


@pytest.fixture
def lab(monkeypatch: pytest.MonkeyPatch) -> Lab:
    """자리 ready · 메모리 저장소 · 도면 대역(층 둘 — 첫 층 캔버스는 카드 초안보다 좁다)."""
    drive = MemoryDrive()
    store = S.ImproveStore(drive, conditional_put=True, clock=lambda: drive.now)
    frames = {
        FLOOR: FloorFrame(floor=FLOOR, canvas_w=100.0, canvas_h=60.0, active=True),
        _other(): FloorFrame(floor=_other(), canvas_w=120.0, canvas_h=60.0, active=True),
    }
    made = Lab(drive, store, _app(), frames)
    _ready(monkeypatch, store)

    def fab(asof: date | None, theme: str) -> tuple[dict[str, Any], date]:
        made.built.append("fab")
        return _island("fab"), asof or TODAY

    def floor(word: str, asof: date | None, theme: str) -> tuple[Any, ...]:
        made.built.append(word)
        return _island("floor"), asof or TODAY, made.frames.get(word)

    def plans(day: date, floors: Any) -> dict[str, FloorPlan]:
        made.plans.append((day, tuple(floors)))
        return {word: _plan(word, day, made.frames[word]) for word in floors if word in made.frames}

    monkeypatch.setattr(improve_views, "_fab_island", fab)
    monkeypatch.setattr(improve_views, "_floor_island", floor)
    monkeypatch.setattr(improve_views, "_assumed", lambda: made.assumed)
    monkeypatch.setattr(improve_views, "_plans", plans)
    monkeypatch.setattr(improve_plan, "floor_frames", lambda: dict(made.frames))
    return made


def _card(
    store: S.ImproveStore,
    *,
    who: S.Writer = A,
    done_on: date | None = None,
    hidden: bool = False,
    **changes: Any,
) -> int:
    """합성 카드 하나 — 완료면 후 사진 한 장 + 후 날짜, 숨김이면 숨긴다."""
    no = store.create_card(draft(text=TEXT, **{"cat": 2, **changes}), who=who).no
    if done_on is not None:
        card = store.add_photo(no, "after", view=VIEW, thumb=THUMB, who=who, today=TODAY)
        change = S.CardChange(set_after=True, after=done_on)
        store.edit_card(no, base_rev=card.rev, change=change, who=who)
    if hidden:
        store.hide_card(no, who=who)
    return no


@pytest.fixture
def stocked(lab: Lab) -> Lab:
    """카드 여섯 — 1 진행 · 2 완료(B) · 3 오래전 완료 · 4 숨김 · 5 도면 밖 · 6 다른 층(분류 1).
    분류가 있으면 카드는 분류를 고른다 — 나머지는 분류 2."""
    items = [
        S.CategoryInput(None, "DEMO 분류 1", "A", False),
        S.CategoryInput(None, "DEMO 분류 2", "B", False),
    ]
    lab.store.write_categories(base_rev=0, items=items, who=A)
    assert _card(lab.store) == 1
    assert (
        _card(
            lab.store,
            who=B,
            title="DEMO 배관 정리",
            before=date(2026, 12, 1),
            done_on=date(2026, 12, 5),
        )
        == 2
    )
    assert _card(lab.store, before=date(2026, 10, 1), done_on=date(2026, 10, 10)) == 3
    assert _card(lab.store, before=date(2026, 12, 12), hidden=True) == 4
    assert _card(lab.store, x=110.0) == 5
    assert _card(lab.store, floor=_other(), cat=1, before=date(2026, 12, 15)) == 6
    return lab


def _nos(rows: list[dict[str, Any]]) -> list[int]:
    return [row["no"] for row in rows]


# --------------------------------------------------------------------------- 답 꼴
def test_every_answer_matches_the_types_file(stocked: Lab, shapes: Shapes) -> None:
    answers = {
        "ImproveMapFab": stocked.data("/views/improve_map/fab"),
        "ImproveMapFloor": stocked.data(f"/views/improve_map/floors/{FLOOR}"),
        "ImproveCardsView": stocked.data("/views/improve_cards?range=all"),
        "ImprovePins": stocked.data(f"/improve/pins?floor={FLOOR}"),
        "ImproveReportView": stocked.data("/views/improve_report"),
    }
    meta = set(shapes.fields(Shapes(type_table(API_TYPES)).table["Meta"]) or ())
    for name, data in answers.items():
        shapes.check(data, name, name)
        if "meta" in data:
            assert meta <= set(data["meta"]), name
    floor = answers["ImproveMapFloor"]["improve"]
    assert floor["pins"] and floor["off_plan"], "빈 목록이면 줄 꼴을 맞대지 못한다"
    report = answers["ImproveReportView"]
    assert report["done"] and report["doing"] and report["sketches"]


def test_island_data_keeps_print_but_has_no_sheet_and_the_view_routes_are_heavy() -> None:
    payload = {"key": "k", "data": {"scope": "floor", "print": {}, "sheet": None}, "events": []}
    assert improve_views._island(payload) == {**payload, "data": {"scope": "floor", "print": {}}}
    for path in (*VIEW_PATHS, "/improve/cards.xlsx", "/improve/report.xlsx"):
        route = path.partition("?")[0]
        scope = {"type": "http", "method": "GET", "path": f"/api/v1{route}", "root_path": "/api/v1"}
        assert heavy_gate.is_heavy(scope) is route.startswith("/views/"), route


def test_routes_are_plugged_into_the_api_app() -> None:
    from capa_simulation.api.app import api_app

    node: Any = api_app()
    while not hasattr(node, "routes"):
        node = node.app
    paths = {route.path for route in node.routes if isinstance(route, Route)}
    assert {route.path for route in improve_views.ROUTES} <= paths


# --------------------------------------------------------------------------- 차례 · 거절
def test_switch_off_closes_every_route(lab: Lab, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(S.SWITCH_ENV, "off")
    for path in (*VIEW_PATHS, *XLSX_PATHS):
        assert lab.refusal(path) == (404, improve_gate.OFF), path
    assert lab.drive.calls == [] and lab.built == []


@pytest.mark.parametrize("grade", [grades.VIEWER, grades.EDITOR, grades.MANAGER])
def test_every_grade_reads_the_opened_views(
    stocked: Lab, monkeypatch: pytest.MonkeyPatch, grade: str
) -> None:
    """「구현 중」 을 걷은 판 — 열람부터 모든 보기 · 엑셀이 열린다(멈춤 글 없음)."""
    monkeypatch.setattr(grades, "_SOURCE", lambda: grades.Caller(grade))
    ver = stocked.data("/views/improve_cards")["ver"]
    for path in (*VIEW_PATHS, f"/improve/cards.xlsx?v={ver}", f"/improve/report.xlsx?v={ver}"):
        assert stocked.get(path).status == 200, path


@pytest.mark.parametrize(
    ("state", "status", "code"), [("off", 404, "improve_off"), ("unset", 503, "improve_unset")]
)
def test_place_off_or_unset_draws_locked_views_without_the_store(
    monkeypatch: pytest.MonkeyPatch, state: str, status: int, code: str
) -> None:
    """자리가 ready 가 아니면 보기는 200 + `store.state` · 빈 목록이고 저장소를 짓지 않는다."""
    monkeypatch.setattr(bucket_place, "place", lambda: PlaceInfo(state, None, False))  # type: ignore[arg-type]

    def no_drive(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("자리가 ready 가 아닌데 S3 를 지었다")

    monkeypatch.setattr(S, "S3Drive", no_drive)
    monkeypatch.setattr(improve_views, "_fab_island", lambda asof, theme: (_island("fab"), TODAY))
    monkeypatch.setattr(improve_views, "_assumed", lambda: False)
    lab = Lab(MemoryDrive(), S.ImproveStore(MemoryDrive(), conditional_put=True), _app(), {})
    fab = lab.data("/views/improve_map/fab")
    assert fab["store"]["state"] == state and fab["store"]["error"] is None
    assert fab["improve"]["floors"] == [] and fab["ver"] is None and fab["categories"] == []
    assert fab["can"]["write"] is False
    cards = lab.data("/views/improve_cards")
    assert cards["rows"] == [] and cards["store"]["state"] == state
    assert lab.data(f"/improve/pins?floor={FLOOR}")["pins"] == []
    assert lab.data("/views/improve_report")["mail"]
    for path in XLSX_PATHS:
        assert lab.refusal(path) == (status, code), path
    assert S.current() is None


def test_an_unreadable_index_answers_200_with_the_data_error_mark(
    lab: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    lab.drive.objects[S.INDEX_KEY] = b"{"
    lab.store = S.ImproveStore(lab.drive, conditional_put=True)
    _ready(monkeypatch, lab.store)
    allowed = improve_gate.Can(write=True, manage=True, categories=True, why=None)
    monkeypatch.setattr(improve_gate, "can", lambda: allowed)
    for path in VIEW_PATHS:
        data = lab.data(path)
        assert data["store"]["error"]["code"] == "unreadable", path
        assert data["ver"] is None and data["categories"] == [], path
        if "can" in data:
            assert data["can"] == {
                "write": False,
                "manage": False,
                "categories": False,
                "why": improve_gate.UNREADABLE_TEXT,
            }
    assert lab.data("/views/improve_cards")["rows"] == []
    assert lab.data(f"/views/improve_map/floors/{FLOOR}")["improve"]["pins"] == []
    for path in XLSX_PATHS:
        assert lab.refusal(path) == (503, "unreadable"), path


def test_a_full_read_gate_answers_503_busy(stocked: Lab, monkeypatch: pytest.MonkeyPatch) -> None:
    """저장소 부르기는 모두 읽기 칸을 지난다 — 마감이 지나면 503 `busy` · `Retry-After`."""

    async def busy(*_args: object) -> None:
        raise improve_gate.Busy()

    monkeypatch.setattr(improve_gate, "call", busy)
    for path in (*VIEW_PATHS, "/improve/cards.xlsx?v=1", "/improve/report.xlsx?v=1"):
        answer = stocked.get(path)
        assert (answer.status, json.loads(answer.body)["error"]) == (503, improve_gate.BUSY), path
        assert answer.header("retry-after") == str(improve_gate.BUSY_RETRY_SECONDS), path


def test_a_newer_index_format_is_read_as_unreadable(
    stocked: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    """더 새 꼴 요약(`format` 2)은 보기에 「못 읽음」 과 같다 — `too_new` 표지 · 빈 목록 ·
    `ver: null`, 엑셀은 409 `too_new`."""
    document = json.loads(stocked.drive.objects[S.INDEX_KEY])
    document["format"] = S.FORMAT + 1
    stocked.drive.objects[S.INDEX_KEY] = json.dumps(document).encode("utf-8")
    newer = S.ImproveStore(stocked.drive, conditional_put=True)
    _ready(monkeypatch, newer)
    assert newer.read_index().read_only and newer.read_index().rows
    for path in VIEW_PATHS:
        data = stocked.data(path)
        assert data["store"]["error"]["code"] == "too_new", path
        assert data["ver"] is None, path
    assert stocked.data("/views/improve_cards?range=all")["rows"] == []
    for path in XLSX_PATHS:
        assert stocked.refusal(path) == (409, "too_new"), path


@pytest.mark.parametrize(
    "path",
    [
        "/views/improve_map/fab?from=2026-12-10&to=2026-12-01",
        "/views/improve_map/fab?asof=2026-13-01",
        "/views/improve_map/fab?state=late",
        "/views/improve_map/fab?cats=x",
        "/views/improve_map/floors/X9-9F",
        "/views/improve_cards?floor=C1",
        "/views/improve_cards?q=" + "x" * (improve_views.QUERY_MAX + 1),
        "/improve/pins",
        "/views/improve_report?from=2026-12-18&to=2026-12-01",
        "/improve/cards.xlsx",
        "/improve/report.xlsx?v=x",
    ],
)
def test_bad_queries_are_422(lab: Lab, path: str) -> None:
    assert lab.refusal(path) == (422, improve_gate.BAD_QUERY)
    assert lab.built == []


# --------------------------------------------------------------------------- 개선 지도
def test_the_fab_map_counts_floors_over_the_default_range(stocked: Lab) -> None:
    fab = stocked.data("/views/improve_map/fab")
    improve = fab["improve"]
    # 도면에 없는 층의 카드를 FAB 위에서 열어도 사진 준비 상한 · 알림 꼴이 있다(층 답과 같은 칸).
    assert set(fab["notices"]) == set(improve_gate.photo_notices())
    assert fab["limits"] == improve_gate.limits_json()
    start, end = improve_range.default_range(TODAY)
    assert (improve["asof"], improve["from"], improve["to"]) == (
        TODAY.isoformat(),
        start.isoformat(),
        end.isoformat(),
    )
    counts = {item["floor"]: item["count"] for item in improve["floors"]}
    assert counts == {FLOOR: 3, _other(): 1}
    assert improve["tally"] == {"total": 4, "done": 1, "doing": 3}
    assert stocked.data("/views/improve_map/fab?cats=1")["improve"]["tally"]["total"] == 1
    assert stocked.data("/views/improve_map/fab?cats=2&state=done")["improve"]["tally"] == {
        "total": 1,
        "done": 1,
        "doing": 0,
    }
    october = stocked.data("/views/improve_map/fab?from=2026-10-01&to=2026-10-31")["improve"]
    assert october["floors"] == [{"floor": FLOOR, "label": "C1 2F", "count": 1}]
    # 사이드바 「층」 고르기 판 — R16 이 받는 층 낱말 전부(카드가 없는 층도), 층 답에도 같은 목록.
    listed = [item["floor"] for item in fab["floor_list"]]
    assert listed == list(improve_plan.floor_words())
    assert {"floor": FLOOR, "label": "C1 2F"} in fab["floor_list"]
    assert stocked.data(f"/views/improve_map/floors/{_other()}")["floor_list"] == fab["floor_list"]


def test_the_floor_map_splits_pins_from_cards_off_the_plan(
    stocked: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(improve_gate, "writer", lambda: A)
    data = stocked.data(f"/views/improve_map/floors/{FLOOR}")
    improve = data["improve"]
    assert _nos(improve["pins"]) == [1, 2]
    assert [pin["mine"] for pin in improve["pins"]] == [True, False]
    assert [pin["state"] for pin in improve["pins"]] == ["doing", "done"]
    assert improve["pins"][1]["cover"]["after"] == "/improve/photos/2/1.t.jpg"
    assert improve["off_plan"] == [
        {"no": 5, "x": 110.0, "y": 40.0, "title": "DEMO-EQP-01 곁 바닥 정리", "reason": "canvas"}
    ]
    # 밀도 칸 · 구역 수는 도면 안 핀만 센다(도면 밖 카드 5 는 빠진다) — 대역 도면은 영역이 없다.
    assert improve["cells"] == [{"col": 1, "row": 4, "count": 2}]
    assert improve["cell_size"] == improve_tally.DENSITY_CELL
    assert improve["zones"] == {"zones": [], "outside": 2}
    assert improve["tally"] == {"total": 3, "done": 1, "doing": 2}
    assert data["editor"] == _island("floor")
    assert set(data["notices"]) == set(improve_gate.photo_notices())
    assert data["limits"] == improve_gate.limits_json()


ZONES = (
    PlanBox(name="DEMO-Z1", x=0.0, y=0.0, w=60.0, h=60.0),
    PlanBox(name="DEMO-Z2", x=30.0, y=0.0, w=10.0, h=10.0),
    PlanBox(name="", x=0.0, y=0.0, w=5.0, h=5.0),
    PlanBox(name="DEMO-Z1", x=80.0, y=0.0, w=10.0, h=10.0),
)


def test_density_cells_and_zone_counts_add_up_to_the_pins(
    stocked: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    """칸 합 = 핀 수 = 구역 합 + 구역 밖(같은 질의) — 도면 밖 카드(5)는 어느 수에도 들지 않는다.
    핀 하나는 품은 영역 가운데 가장 작은 하나에만 들고, 영역은 도면 차례 그대로 0 · 빈 이름 · 겹친
    이름도 한 줄씩 자리 상자와 함께 선다. 도면은 섬과 같은 보는 날의 것이다."""
    assert _card(stocked.store, x=35.0, y=5.0) == 7
    assert _card(stocked.store, x=70.0, y=50.0) == 8
    seen: list[tuple[date, tuple[str, ...]]] = []

    def plans(day: date, floors: Any) -> dict[str, FloorPlan]:
        seen.append((day, tuple(floors)))
        plan = _plan(FLOOR, day, stocked.frames[FLOOR])
        return {FLOOR: replace(plan, zones=ZONES)}

    monkeypatch.setattr(improve_views, "_plans", plans)
    improve = stocked.data(f"/views/improve_map/floors/{FLOOR}?asof=2026-12-17")["improve"]
    assert seen == [(date(2026, 12, 17), (FLOOR,))]
    assert _nos(improve["pins"]) == [1, 2, 7, 8] and _nos(improve["off_plan"]) == [5]
    assert improve["cells"] == [
        {"col": 1, "row": 4, "count": 2},
        {"col": 3, "row": 0, "count": 1},
        {"col": 7, "row": 5, "count": 1},
    ]
    zones = improve["zones"]
    assert zones == {
        "zones": [
            {"name": "DEMO-Z1", "count": 2, "x": 0.0, "y": 0.0, "w": 60.0, "h": 60.0},
            {"name": "DEMO-Z2", "count": 1, "x": 30.0, "y": 0.0, "w": 10.0, "h": 10.0},
            {"name": "", "count": 0, "x": 0.0, "y": 0.0, "w": 5.0, "h": 5.0},
            {"name": "DEMO-Z1", "count": 0, "x": 80.0, "y": 0.0, "w": 10.0, "h": 10.0},
        ],
        "outside": 1,
    }
    pins = len(improve["pins"])
    assert sum(cell["count"] for cell in improve["cells"]) == pins
    assert sum(zone["count"] for zone in zones["zones"]) + zones["outside"] == pins
    # 분류 · 상태로 거른 질의도 같은 줄로 센다.
    done = stocked.data(f"/views/improve_map/floors/{FLOOR}?state=done")["improve"]
    assert _nos(done["pins"]) == [2]
    assert done["cells"] == [{"col": 1, "row": 4, "count": 1}]
    assert done["zones"]["zones"][0]["count"] == 1 and done["zones"]["outside"] == 0


def test_a_pin_on_the_canvas_edge_is_counted_in_a_drawn_density_cell(stocked: Lab) -> None:
    """도면(100 × 60칸)의 오른 · 위 테 위 핀은 도면 안 핀이고, 밀도 칸도 섬이 그리는 마지막
    칸(9, 5)에 센다 — 칸 열 10 · 줄 6 은 도면 밖 너비 0 칸이라 섬이 그리지 않아 수가
    사라진다."""
    assert _card(stocked.store, x=100.0, y=60.0) == 7
    improve = stocked.data(f"/views/improve_map/floors/{FLOOR}")["improve"]
    assert 7 in _nos(improve["pins"]) and 7 not in _nos(improve["off_plan"])
    assert {"col": 9, "row": 5, "count": 1} in improve["cells"]
    assert sum(cell["count"] for cell in improve["cells"]) == len(improve["pins"])
    assert all(cell["col"] * improve["cell_size"] < 100.0 for cell in improve["cells"])


def test_a_floor_without_a_plan_counts_every_pin_outside_the_zones(
    stocked: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(improve_views, "_plans", lambda day, floors: {})
    improve = stocked.data(f"/views/improve_map/floors/{FLOOR}")["improve"]
    assert improve["zones"] == {"zones": [], "outside": len(improve["pins"])} and improve["pins"]


def test_the_fab_blocks_get_a_third_line_of_cards_on_active_floors(
    stocked: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    """FAB 섬 `linkStats` 의 층 칸에 「개선 n」(`short`) — n 은 `improve.floors` 그대로, 비활성 층 ·
    카드 없는 층 칸은 그대로다. 받은 섬은 바뀌지 않는다(Space 현황과 같은 섬 짓기)."""
    other_label = improve_gate.floor_label(_other())
    stats = {
        "C1 2F": {"placed": "배치 3대", "unplaced": None, "occupancy": "점유율 1.0%"},
        other_label: {
            "placed": "배치 1대",
            "unplaced": None,
            "occupancy": None,
            "inactive": "DEMO",
        },
        "C3 9F": {"placed": "배치 2대", "unplaced": None, "occupancy": None},
    }
    island = {"key": "demo-fab", "data": {"scope": "fab", "linkStats": stats}, "events": []}
    before = json.dumps(island, sort_keys=True)
    monkeypatch.setattr(improve_views, "_fab_island", lambda asof, theme: (island, TODAY))
    fab = stocked.data("/views/improve_map/fab")
    counts = {item["floor"]: item["count"] for item in fab["improve"]["floors"]}
    assert counts == {FLOOR: 3, _other(): 1}
    lines = fab["editor"]["data"]["linkStats"]
    assert lines["C1 2F"] == {**stats["C1 2F"], "short": improve_views.FAB_LINE.format(n=3)}
    assert lines["C1 2F"]["short"] == "개선 3"
    assert lines[other_label] == stats[other_label]
    assert lines["C3 9F"] == stats["C3 9F"]
    assert json.dumps(island, sort_keys=True) == before
    assert improve_views.FAB_LINE.format(n=1234) == "개선 1,234"


# --------------------------------------------------------------------------- 카드 목록
def test_the_card_list_filters_with_the_range_services(stocked: Lab) -> None:
    def listed(query: str = "") -> list[int]:
        return _nos(stocked.data(f"/views/improve_cards{query}")["rows"])

    assert listed() == [1, 2, 5, 6]
    assert listed("?range=all") == [1, 2, 3, 5, 6]
    assert listed("?range=all&state=done") == [2, 3]
    assert listed(f"?floor={_other()}") == [6]
    assert listed("?cats=2") == [1, 2, 5]
    assert listed("?cats=none") == []
    assert listed("?q=%EB%B0%B0%EA%B4%80") == [2]
    rows = {row["no"]: row for row in stocked.data("/views/improve_cards")["rows"]}
    assert listed("?q=1") == [1, 2, 5, 6]  # 번호 1 + 「1」 이 든 제목 · 자리 · 쓴 사람
    assert listed("?q=%231") == [1]  # 「#1」 은 그 번호 카드만(가장자리 → 목록 링크)
    assert listed("?q=%2399") == [] and listed("?q=%23") == []
    assert rows[5]["off_plan"] == "canvas" and rows[1]["off_plan"] is None
    assert rows[2]["state"] == "done" and rows[2]["after"] == "2026-12-05"
    assert rows[2]["thumb"] == "/improve/photos/2/1.t.jpg" and rows[1]["thumb"] is None
    assert rows[6]["floor_label"] != rows[6]["floor"]


def test_hidden_cards_are_listed_for_managers_only(
    stocked: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(grades, "_SOURCE", lambda: grades.Caller(grades.MANAGER))
    hidden = stocked.data("/views/improve_cards?hidden=1&range=all")
    assert _nos(hidden["rows"]) == [4] and hidden["rows"][0]["hidden"] is True
    assert hidden["filter"]["hidden"] is True
    assert _nos(stocked.data("/views/improve_cards?hidden=1")["rows"]) == [4]

    monkeypatch.setattr(grades, "_SOURCE", lambda: grades.Caller(grades.EDITOR))
    answer = stocked.get("/views/improve_cards?hidden=1")
    body = json.loads(answer.body)
    assert (answer.status, body["error"]) == (403, "grade")
    assert body["message"] == grades.refusal_text("improve.manage")
    assert stocked.refusal("/improve/cards.xlsx?v=1&hidden=1") == (403, "grade")
    assert _nos(stocked.data("/views/improve_cards")["rows"]) == [1, 2, 5, 6]


# --------------------------------------------------------------------------- 엑셀
def _workbook_parts(body: bytes) -> dict[str, str]:
    with zipfile.ZipFile(io.BytesIO(body)) as book:
        return {name: book.read(name).decode("utf-8") for name in book.namelist()}


def test_the_two_workbooks_carry_the_shown_version(stocked: Lab) -> None:
    ver = stocked.data("/views/improve_cards")["ver"]
    assert isinstance(ver, int)
    stale = stocked.get(f"/improve/cards.xlsx?v={ver + 1}")
    body = json.loads(stale.body)
    assert (stale.status, body["error"]) == (409, improve_gate.STALE)
    assert body["message"] == improve_gate.STALE_TEXT
    assert body["data"]["notices"][0]["code"] == "IM-07"
    assert stocked.refusal(f"/improve/report.xlsx?v={ver - 1}") == (409, improve_gate.STALE)

    start = (TODAY - timedelta(days=improve_range.DEFAULT_DAYS)).strftime("%Y%m%d")
    for path, name, needle in (
        (f"/improve/cards.xlsx?v={ver}", "improve_cards_20261218.xlsx", "DEMO 배관 정리"),
        (
            f"/improve/report.xlsx?v={ver}",
            f"improve_report_{start}_20261218.xlsx",
            "DEMO 배관 정리",
        ),
    ):
        answer = stocked.get(path)
        assert answer.status == 200, answer.text
        assert answer.header("content-type") == improve_views.XLSX_TYPE
        assert answer.header("content-disposition") == f'attachment; filename="{name}"'
        parts = _workbook_parts(answer.body)
        xml = "".join(text for part, text in parts.items() if part.endswith(".xml"))
        assert "<f>" not in xml and "<f " not in xml
        assert TEXT in xml and needle in xml


def test_the_first_seed_does_not_make_the_shown_version_stale(
    lab: Lab, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """분류를 처음 읽는 화면이 씨앗 첫 판을 쓰면 요약 `ver` 가 오른다 — 화면이 받은 `ver` 로 곧바로
    받는 엑셀이 바뀐 카드 없이 `stale` 이 되지 않는다."""
    path = tmp_path / "seed-items.json"
    items = [{"name": "분류 1", "letter": "1"}, {"name": "분류 2", "letter": "2"}]
    path.write_text(json.dumps({"format": 1, "items": items}, ensure_ascii=False), "utf-8")
    store = S.ImproveStore(
        lab.drive, conditional_put=True, clock=lambda: lab.drive.now, seed_path=path
    )
    _ready(monkeypatch, store)
    shown = lab.data("/views/improve_cards")
    assert [item["name"] for item in shown["categories"]] == ["분류 1", "분류 2"]
    answer = lab.get(f"/improve/cards.xlsx?v={shown['ver']}")
    assert answer.status == 200, answer.text
    again = lab.data("/views/improve_cards")
    assert again["ver"] == shown["ver"]


# --------------------------------------------------------------------------- 3D 핀
def test_pins_answer_from_the_memory_index_and_lock_for_an_assumption(stocked: Lab) -> None:
    before = len(stocked.drive.calls)
    pins = stocked.data(f"/improve/pins?floor={FLOOR}&asof=2026-12-18")
    added = stocked.drive.calls[before:]
    assert [call.method for call in added] == ["HEAD"], "요약은 메모리 · 분류 판 확인 HEAD 하나"
    assert added[0].key.startswith(S.CATEGORIES_PREFIX)
    assert _nos(pins["pins"]) == [1, 2] and pins["locked"] is None
    assert (pins["floor"], pins["asof"]) == (FLOOR, "2026-12-18")
    assert pins["ver"] == stocked.store.memory_index().ver  # type: ignore[union-attr]

    stocked.assumed = True
    locked = stocked.data(f"/improve/pins?floor={FLOOR}")
    assert locked["locked"] == {"why": improve_views.LOCKED_TEXT} and locked["pins"] == []


# --------------------------------------------------------------------------- 개선 보고
def test_the_report_mail_is_the_report_service_mail_and_sketches_follow_card_floors(
    stocked: Lab,
) -> None:
    data = stocked.data("/views/improve_report?to=2026-12-31")
    index = stocked.store.read_index()
    expected = improve_report.build_report(
        index.rows,
        start=improve_range.default_range(TODAY)[0],
        end=date(2026, 12, 31),
        today=TODAY,
        cat_names={1: "DEMO 분류 1", 2: "DEMO 분류 2"},
    )
    assert data["mail"] == expected.mail
    assert data["range"]["view_day"] == TODAY.isoformat()
    assert data["range"]["to"] == "2026-12-31"
    floors = list(improve_report.sketch_floors(expected))
    assert sorted(floors) == sorted([FLOOR, _other()])
    assert stocked.plans == [(TODAY, tuple(floors))]
    assert [sketch["floor"] for sketch in data["sketches"]] == floors
    assert _nos(data["done"]) == [2] and data["done"][0]["text"] == TEXT
    assert data["done"][0]["cover"] == {"before": None, "after": "/improve/photos/2/1.t.jpg"}
    assert data["unreadable"] == []
    first = next(sketch for sketch in data["sketches"] if sketch["floor"] == FLOOR)
    assert _nos(first["pins"]) == [1, 2]


def test_report_texts_that_cannot_be_read_are_listed(
    stocked: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    fresh = S.ImproveStore(stocked.drive, conditional_put=True)
    _ready(monkeypatch, fresh)
    row = stocked.store.read_index().row(2)
    assert row is not None
    stocked.drive.fail("GET", S.card_key(2, row.rev))
    data = stocked.data("/views/improve_report")
    assert data["unreadable"] == [2]
    assert data["done"][0]["text"] is None


def test_an_empty_store_reports_without_opening_plans(lab: Lab) -> None:
    data = lab.data("/views/improve_report")
    assert data["sketches"] == [] and data["done"] == [] and lab.plans == []
    assert data["tally"]["total"] == 0 and data["mail"]


# --------------------------------------------------------------------------- 진짜 섬
def test_the_real_islands_use_the_official_context(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """합성 데모 fleet DB 로 FAB · 층 섬을 짓는다 — 공식 문맥(`official=True`)이고 인쇄 · 호기 정보
    창 칸이 없다. 자리는 off 라 저장소는 부르지 않는다."""
    from test_web_space_editor import _floors_with_units, _saved_fleet

    from capa_simulation.api import app as app_module
    from capa_simulation.services.equipment_samples import sample_equipment_master

    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", settings.EQUIPMENT_DUCKDB_PATH)
    monkeypatch.setattr(settings, "DUCKDB_PATH", settings.DUCKDB_PATH)
    monkeypatch.setitem(app_module._SERVED, "data_dir", str(tmp_path))
    monkeypatch.setattr(bucket_place, "place", lambda: PlaceInfo("off", None, False))
    fleet = _saved_fleet(
        tmp_path / "improve_island.duckdb", sample_equipment_master(anchor_date=date.today())
    )
    floor = next(word for word in _floors_with_units(fleet) if word in improve_plan.floor_words())
    seen: list[bool] = []
    real: Callable[..., Any] = space_editor.open_context

    def spy(*args: Any, **kwargs: Any) -> Any:
        seen.append(bool(kwargs.get("official")))
        return real(*args, **kwargs)

    monkeypatch.setattr(space_editor, "open_context", spy)
    monkeypatch.setattr(improve_gate, "today", date.today)
    app = _app()
    for path, scope in (
        ("/views/improve_map/fab", "fab"),
        (f"/views/improve_map/floors/{floor}", "floor"),
    ):
        answer = http(app, "GET", f"/api/v1{path}")
        assert answer.status == 200, answer.text
        editor = json.loads(answer.body)["data"]["editor"]
        assert editor["data"]["scope"] == scope
        assert not set(editor["data"]) & improve_views.ISLAND_DROPS
    assert seen and all(seen)
    pins = json.loads(http(app, "GET", f"/api/v1/improve/pins?floor={floor}").body)["data"]
    assert pins["locked"] is None and pins["store"]["state"] == "off"


def test_the_floor_view_print_flag_and_the_pins_lock_read_the_same_pair(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """3D 「개선 카드」 단추는 켜기 전 잠김을 Space 층 보기 data 의 인쇄 가정 표지
    (`print.assumption`)로 정한다 — 같은 요청 쌍에서 핀 잠김(`locked`)과 같은 판정이다
    (가정 쌍은 둘 다, 공식은 둘 다 아님)."""
    from test_space_layout_overlay_page import _overlay

    from capa_simulation.api import app as app_module
    from capa_simulation.api.equipment_scenarios import EquipmentPairGate
    from capa_simulation.api.space_draft import STORE
    from capa_simulation.persistence.equipment_cache import clear_equipment_repository

    monkeypatch.setitem(app_module._SERVED, "data_dir", str(tmp_path))
    monkeypatch.setattr(bucket_place, "place", lambda: PlaceInfo("off", None, False))
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", tmp_path / "equipment.duckdb")
    monkeypatch.setattr(settings, "DUCKDB_PATH", tmp_path / "equipment_simulation.duckdb")
    STORE.clear()
    clear_equipment_repository()
    _, setup = _overlay(tmp_path)
    routes = [*improve_views.ROUTES, *space_editor.routes()]
    app = ApiHeaders(EquipmentPairGate(Starlette(routes=[Mount("/api/v1", routes=routes)])))
    seen: dict[str, tuple[bool, bool]] = {}
    for name, headers in (("가정", {"x-capa-eq": f"{setup}:"}), ("공식", {})):
        view = http(app, "GET", "/api/v1/space/floors/C1-1F/view", headers=headers)
        assert view.status == 200, view.text
        printed = json.loads(view.body)["data"]["editor"]["data"]["print"]
        pins = http(app, "GET", "/api/v1/improve/pins?floor=C1-1F", headers=headers)
        assert pins.status == 200, pins.text
        seen[name] = (printed["assumption"], json.loads(pins.body)["data"]["locked"] is not None)
    STORE.clear()
    clear_equipment_repository()
    assert seen == {"가정": (True, True), "공식": (False, False)}


def _ts_texts(source: str, name: str) -> dict[str, str]:
    """TS `export const <name> = { 열쇠: '글', … }` 의 글 칸."""
    block = source.split(f"export const {name} = {{", 1)[1].split("}", 1)[0]
    return dict(re.findall(r"(\w+): '([^']*)'", block))


def test_card_window_refusal_texts_are_the_server_texts() -> None:
    """카드 창이 미리 막는 날짜 · 사진 수 · 도면 밖 · 고르지 않은 분류 거부 글은 서버 글과 같다."""
    source = (Path(__file__).resolve().parents[1] / "frontend/src/improve/cardText.ts").read_text(
        encoding="utf-8"
    )
    today = date(2026, 12, 18)
    cases = {
        "before_missing": improve_range.check_dates(None, None, today, has_after_photo=False),
        "before_future": improve_range.check_dates(
            today + timedelta(days=1), None, today, has_after_photo=False
        ),
        "after_no_photo": improve_range.check_dates(today, today, today, has_after_photo=False),
        "after_early": improve_range.check_dates(
            today, today - timedelta(days=1), today, has_after_photo=True
        ),
    }
    server = {code: problem.text for code, problem in cases.items() if problem is not None}
    assert _ts_texts(source, "DATE_TEXTS") == server
    shown = _ts_texts(source, "REFUSED_TEXTS")
    assert shown == {code: improve_gate.REFUSED_TEXTS[code] for code in shown}
    assert set(shown) == {"photos_full", "off_plan", "cat_unknown"}
