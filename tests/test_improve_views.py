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
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import AsgiResponse, http
from improve_fakes import MemoryDrive, draft, jpeg_bytes, writer
from starlette.applications import Starlette
from starlette.routing import Mount, Route

from capa_simulation import navigation, settings
from capa_simulation.api import heavy_gate, improve_gate, improve_plan, improve_views, space_editor
from capa_simulation.api.app import ApiHeaders
from capa_simulation.auth import grades, request_context
from capa_simulation.io import bucket_place
from capa_simulation.io import improve_store as S
from capa_simulation.io.bucket_place import PlaceInfo
from capa_simulation.io.s3_small import S3Target
from capa_simulation.services import improve_range, improve_report
from capa_simulation.services.improve_around import FloorFrame, FloorPlan, PlanBox

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TYPES = PROJECT_ROOT / "frontend" / "src" / "improve" / "types.ts"
API_TYPES = PROJECT_ROOT / "frontend" / "src" / "api" / "types.ts"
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


# --------------------------------------------------------------------------- types.ts 읽개
def _top_split(text: str, separator: str) -> list[str]:
    """괄호 깊이 0 에서만 가른다."""
    parts: list[str] = []
    depth, start = 0, 0
    for position, character in enumerate(text):
        if character in "{[(<":
            depth += 1
        elif character in "}])>":
            depth -= 1
        elif depth == 0 and character == separator:
            parts.append(text[start:position])
            start = position + 1
    parts.append(text[start:])
    return [part.strip() for part in parts if part.strip()]


def _type_table(path: Path) -> dict[str, str]:
    """`export type 이름 = …` → 오른쪽 글(주석을 걷는다)."""
    text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
    text = re.sub(r"(?m)^\s*//.*$", "", text)
    found: dict[str, str] = {}
    heads = list(re.finditer(r"export type (\w+)\s*=", text))
    for position, head in enumerate(heads):
        end = heads[position + 1].start() if position + 1 < len(heads) else len(text)
        found[head.group(1)] = text[head.end() : end].strip()
    return found


def _fields(body: str) -> dict[str, str]:
    """`{ a: X; b?: Y }` → {a: X, b: Y}."""
    inner = body.strip()[1:-1]
    fields: dict[str, str] = {}
    for line in _top_split(inner.replace("\n", ";"), ";"):
        match = re.fullmatch(r"(\w+)\??\s*:\s*(.+)", line, flags=re.S)
        assert match is not None, line
        fields[match.group(1)] = match.group(2).strip()
    return fields


class Shapes:
    """types.ts 의 타입을 풀어 답 값과 열쇠 집합으로 맞댄다(모르는 이름 · 원시 꼴은 넘긴다)."""

    def __init__(self, table: dict[str, str]) -> None:
        self.table = table

    def _plain(self, expr: str) -> str:
        expr = expr.strip()
        parts = _top_split(expr, "|")
        kept = [part for part in parts if part != "null"]
        return kept[0] if len(kept) == 1 else expr

    def fields(self, expr: str) -> dict[str, str] | None:
        """객체 꼴이면 칸 → 타입 글, 아니면 None."""
        expr = self._plain(expr)
        if expr in self.table:
            return self.fields(self.table[expr])
        record = re.fullmatch(r"Record<(.+),\s*(\w+)>", expr, flags=re.S)
        if record is not None:
            keys = re.findall(r"'(\w+)'", record.group(1))
            return dict.fromkeys(keys, record.group(2))
        parts = _top_split(expr, "&")
        if len(parts) > 1:
            merged: dict[str, str] = {}
            for part in parts:
                found = self.fields(part)
                assert found is not None, part
                merged.update(found)
            return merged
        if expr.startswith("{"):
            return _fields(expr)
        return None

    def check(self, value: Any, expr: str, where: str) -> None:
        expr = self._plain(expr)
        if value is None:
            return
        if expr.endswith("[]"):
            assert isinstance(value, list), where
            item = expr[:-2].strip()
            if item.startswith("(") and item.endswith(")"):
                item = item[1:-1]
            for position, element in enumerate(value[:3]):
                self.check(element, item, f"{where}[{position}]")
            return
        fields = self.fields(expr)
        if fields is None:
            return
        assert isinstance(value, dict), where
        assert set(value) == set(fields), (where, sorted(set(value) ^ set(fields)))
        for name, inner in fields.items():
            self.check(value[name], inner, f"{where}.{name}")


@pytest.fixture(scope="module")
def shapes() -> Shapes:
    return Shapes(_type_table(TYPES))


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
    meta = set(shapes.fields(Shapes(_type_table(API_TYPES)).table["Meta"]) or ())
    for name, data in answers.items():
        shapes.check(data, name, name)
        if "meta" in data:
            assert meta <= set(data["meta"]), name
    floor = answers["ImproveMapFloor"]["improve"]
    assert floor["pins"] and floor["off_plan"], "빈 목록이면 줄 꼴을 맞대지 못한다"
    report = answers["ImproveReportView"]
    assert report["done"] and report["doing"] and report["sketches"]


def test_island_data_has_no_print_or_sheet_and_the_view_routes_are_heavy() -> None:
    payload = {"key": "k", "data": {"scope": "floor", "print": {}, "sheet": None}, "events": []}
    assert improve_views._island(payload) == {"key": "k", "data": {"scope": "floor"}, "events": []}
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


def test_unfinished_screens_stop_people_below_the_developer(
    lab: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert navigation.IMPROVE_UNFINISHED
    monkeypatch.setattr(grades, "_SOURCE", lambda: grades.Caller(grades.MANAGER))
    for path in (*VIEW_PATHS, *XLSX_PATHS):
        assert lab.refusal(path) == (403, improve_gate.UNFINISHED), path
    assert lab.drive.calls == []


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
    assert fab["store"] == {"state": state, "error": None}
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
    improve = stocked.data("/views/improve_map/fab")["improve"]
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
    assert improve["cells"] is None and improve["zones"] is None
    assert improve["tally"] == {"total": 3, "done": 1, "doing": 2}
    assert data["editor"] == _island("floor")
    assert set(data["notices"]) == set(improve_gate.photo_notices())
    assert data["limits"] == improve_gate.limits_json()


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
    assert rows[5]["off_plan"] == "canvas" and rows[1]["off_plan"] is None
    assert rows[2]["state"] == "done" and rows[2]["after"] == "2026-12-05"
    assert rows[2]["thumb"] == "/improve/photos/2/1.t.jpg" and rows[1]["thumb"] is None
    assert rows[6]["floor_label"] != rows[6]["floor"]


def test_hidden_cards_are_listed_for_managers_only(
    stocked: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(navigation, "IMPROVE_UNFINISHED", False)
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
