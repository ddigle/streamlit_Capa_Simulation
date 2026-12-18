# Purpose: 개선 카드 읽기 창구 — 개선 지도(FAB · 층) · 카드 목록 · 3D 핀 · 개선 보고 · 두 엑셀.

"""개선 카드 읽기 보기(`/api/v1` 아래 R15 ~ R21).

- **판정 · 수는 서비스만.** 범위 · 그날 상태는 `services/improve_range`, 수 · 층별은
  `services/improve_tally`, 보고 덩이 · 메일 글 · 층 작은 그림은 `services/improve_report`, 엑셀은
  `services/improve_xlsx` 가 짓는다. 이 모듈은 질의를 읽고 저장소에서 요약 · 분류 · 카드 판을 읽어
  넘기고 답 꼴(`frontend/src/improve/types.ts`)로 옮길 뿐이다 — 전 · 후 날짜를 스스로 견주지 않는다.
- **차례.** 끄개 off → 404(`improve_gate.closed`). 보기(`/views/…` · 핀)는 자리가 off · unset 이어도
  거절하지 않고 200 에 `store.state` 를 싣는다 — 저장소를 부르지 않아(S3 0) 운영이 아닌 서버에서
  잠긴 빈 지도로 선다.
  엑셀 둘은 실을 칸이 없어 읽기 거절(`read_refusal` — 자리 off 404 · unset 503)이다.
- **저장소는 읽기 칸 안에서만**(`improve_gate.call(gates().read, …)`). 요약 · 분류를 못 읽으면
  (못 읽음 · 저장소 안 됨 · 더 새 꼴) 보기는 200 + `store.error` · 빈 목록 · `ver: null` · 쓰기
  잠금이고, 엑셀은 거절 봉투다. 글이 드는 몫(엑셀 · 보고의 완료 카드)은 카드 판을 읽기 칸으로
  하나씩 차례로 모은다 — 못 읽은 카드는 글이 비고 보고는 `unreadable` 에 싣는다.
- **도면은 공식 문맥**(`improve_plan.official_context` — 요청의 설비 시나리오 쌍을 보지 않는다). 섬
  data 는 Space 보기 그대로이되 호기 정보 창(`sheet`) 칸만 걷는다 — 레이아웃 인쇄(`print`) 칸은
  남아 층 도면 인쇄가 핀 겹을 얹어 쓴다(FAB 에는 섬이 인쇄를 세우지 않는다). 핀 덩이는 따로
  `improve` 칸이다. 3D 핀(`/improve/pins`)만 요청 쌍을 보아 가정 배치면 빈 핀 + 잠금 까닭이고,
  층을 바꿀 때마다 부르므로 요약은 메모리 것을 쓴다(분류 판 확인 HEAD 하나는 남는다 — 저장
  바닥에 메모리만 읽는 분류 길이 없다).
- **판 번호.** 엑셀 둘은 질의 `v` 가 지금 요약 `ver` 와 다르면 409 `stale` 이다(본 목록과 받는
  파일이 같은 판).
- **개선 지도 수.** 층 답은 도면 안 핀만으로 센 밀도 칸 · 구역 수를 보기 종류와 상관없이 늘
  싣는다(칸 합 = 핀 수 = 구역 합 + 구역 밖). FAB 답은 층 블록 셋째 줄 「개선 n」 을 섬 `linkStats`
  에 덧쓴다(n ≥ 1 인 활성 층만 — 블록 열쇠는 `fab_layout.floor_label`, n 은 `improve.floors`
  그대로).
"""

from __future__ import annotations

import dataclasses
import re
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timezone
from functools import partial
from typing import Any, Final, Literal, TypeVar

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from capa_simulation.api import improve_gate, improve_plan
from capa_simulation.io import improve_store
from capa_simulation.io.improve_store import (
    Category,
    CategoryBook,
    ImproveError,
    ImproveStore,
    Index,
    IndexRow,
)
from capa_simulation.services import (
    improve_around,
    improve_range,
    improve_report,
    improve_tally,
    improve_xlsx,
)
from capa_simulation.services.improve_around import FloorFrame, FloorPlan, PlanBox
from capa_simulation.services.improve_range import State

T = TypeVar("T")

FAB_PATH: Final = "/views/improve_map/fab"
FLOOR_PATH: Final = "/views/improve_map/floors/{floor}"
CARDS_PATH: Final = "/views/improve_cards"
CARDS_XLSX_PATH: Final = "/improve/cards.xlsx"
PINS_PATH: Final = "/improve/pins"
REPORT_PATH: Final = "/views/improve_report"
REPORT_XLSX_PATH: Final = "/improve/report.xlsx"

LOCKED_TEXT: Final = "가정 배치에서는 개선 카드를 보이지 않습니다"
QUERY_MAX: Final = improve_store.TITLE_MAX
XLSX_TYPE: Final = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
NO_CATEGORY: Final = "none"
ALL_RANGE: Final = "all"
# FAB 층 블록 셋째 줄(섬 `linkStats` 의 `short` 칸 — 블록 글자 · 풍선이 함께 읽는다).
FAB_LINE: Final = "개선 {n:,}"
STATES: Final[tuple[State, ...]] = ("doing", "done")
# 섬 data 에서 걷는 칸 — 호기 정보 창(개선 지도에는 없다).
ISLAND_DROPS: Final = frozenset({"sheet"})
_DAY: Final = re.compile(r"\d{4}-\d{2}-\d{2}")
# 찾기 「#<번호>」 — 그 번호 카드만(자리 · 제목 글은 보지 않음). 개선 지도 가장자리 → 카드
# 목록 링크가 쓴다.
_NUMBER_ONLY: Final = re.compile(r"#(\d+)")


# --------------------------------------------------------------------------- 질의
def _day(request: Request, name: str) -> date | None:
    """질의 날짜(`YYYY-MM-DD`). 없거나 빈 값은 None, 꼴 어긋남 · 없는 날은 422 `bad_query`."""
    raw = request.query_params.get(name)
    if raw is None or raw == "":
        return None
    if not _DAY.fullmatch(raw):
        raise improve_gate.bad_query()
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise improve_gate.bad_query() from None


def _span(request: Request, day: date) -> tuple[date, date]:
    """질의 `from` · `to` — 빈 쪽은 `default_range(day)` 의 그 끝. 시작이 끝보다 뒤면 422."""
    default_start, default_end = improve_range.default_range(day)
    start = _day(request, "from") or default_start
    end = _day(request, "to") or default_end
    if start > end:
        raise improve_gate.bad_query()
    return start, end


def _cats(request: Request) -> tuple[int | None, ...]:
    """질의 `cats`(여럿) — 분류 id 또는 `none`(분류 없음). 겹침은 한 번."""
    picked: dict[int | None, None] = {}
    for raw in request.query_params.getlist("cats"):
        if raw == NO_CATEGORY:
            picked[None] = None
        elif raw.isascii() and raw.isdigit() and 1 <= int(raw) <= improve_store.NUMBER_MAX:
            picked[int(raw)] = None
        else:
            raise improve_gate.bad_query()
    return tuple(picked)


def _state(request: Request) -> State | None:
    raw = request.query_params.get("state")
    if raw is None or raw == "":
        return None
    for word in STATES:
        if raw == word:
            return word
    raise improve_gate.bad_query()


def _floor_word(raw: str | None) -> str:
    """층 낱말(「C1-2F」) — FAB 층이 아니면 422."""
    if raw is None or raw not in improve_plan.floor_words():
        raise improve_gate.bad_query()
    return raw


def _floors(request: Request) -> tuple[str, ...]:
    """질의 `floor`(여럿). 겹침은 한 번."""
    return tuple(dict.fromkeys(_floor_word(raw) for raw in request.query_params.getlist("floor")))


def _version(request: Request) -> int:
    raw = request.query_params.get("v")
    if raw is None or not (raw.isascii() and raw.isdigit()):
        raise improve_gate.bad_query()
    return int(raw)


def _theme(request: Request) -> Literal["light", "dark"]:
    return "dark" if request.query_params.get("theme") == "dark" else "light"


# --------------------------------------------------------------------------- 저장소 읽기
@dataclass(frozen=True)
class Shelf:
    """한 요청이 저장소에서 읽은 요약 줄 · 판 · 분류(자리가 ready 가 아니거나 못 읽었으면 빔)."""

    store: ImproveStore | None
    rows: tuple[IndexRow, ...] = ()
    ver: int | None = None
    categories: tuple[Category, ...] = ()
    error: ImproveError | None = None


async def _held(work: Callable[[], T]) -> T:
    """저장소 부르기 하나 — 읽기 칸 안 · 스레드 풀(칸 마감이 지나면 `improve_gate.Busy`)."""
    return await improve_gate.call(improve_gate.gates().read, improve_gate.READ_WAIT, work)


async def _shelf(*, fresh: bool = True) -> Shelf:
    """요약 · 분류. 자리가 off · unset 이면 저장소를 부르지 않는다(S3 0)."""
    store = improve_store.store()
    if store is None:
        return Shelf(None)

    def work() -> tuple[Index, CategoryBook]:
        index = store.read_index(fresh=fresh)
        if index.read_only:
            raise improve_store.ReadOnly()
        book = improve_gate.read_categories(store)
        if book.seeded:
            # 씨앗 첫 판이 요약의 `cats_rev` 를 올려 `ver` 가 바뀌었다 — 화면이 받는 `ver` 를 그
            # 뒤의 요약으로 잡아야 이어 받는 엑셀이 `stale` 이 되지 않는다.
            index = store.read_index(fresh=False)
        return index, book

    try:
        index, book = await _held(work)
    except ImproveError as error:
        return Shelf(store, error=error)
    return Shelf(store, index.rows, index.ver, book.items)


async def _texts(store: ImproveStore, rows: Iterable[IndexRow]) -> tuple[dict[int, str], list[int]]:
    """카드 판의 글 — 읽기 칸으로 하나씩 차례로(한 요청이 칸을 하나만 쥔다). 못 읽은 카드 번호는
    따로 돌려준다. 칸 마감(`Busy`)은 올린다 — 카드마다 마감을 다시 기다리지 않고 503 이다."""
    texts: dict[int, str] = {}
    missed: list[int] = []
    for row in rows:
        try:
            card = await _held(partial(store.read_card, row.no, rev=row.rev))
        except ImproveError:
            missed.append(row.no)
            continue
        texts[row.no] = card.text
    return texts, missed


# --------------------------------------------------------------------------- 고르기(판정은 서비스)
def _chosen(
    rows: Iterable[IndexRow],
    *,
    day: date,
    floors: Sequence[str] = (),
    cats: Sequence[int | None] = (),
    state: State | None = None,
) -> list[IndexRow]:
    """층 · 분류 · 그날 상태로 거른 줄(받은 차례) — 범위는 부르는 쪽이 서비스로 본다."""
    floor_set, cat_set = set(floors), set(cats)
    return [
        row
        for row in rows
        if (not floor_set or row.floor in floor_set)
        and (not cat_set or row.cat in cat_set)
        and (state is None or improve_range.state_on(row, day) == state)
    ]


def _shown(row: IndexRow) -> IndexRow:
    """숨긴 카드를 숨기지 않은 꼴로 — 관리자 「숨긴 카드」 목록이 같은 범위 판정을 쓰게."""
    return dataclasses.replace(row, hidden_at=None)


def _matches(row: IndexRow, words: str) -> bool:
    """찾기 — 제목 · 자리 · 쓴 사람에 글이 드는가(대소문자 무시), 또는 카드 번호 그대로.
    「#<번호>」 는 그 번호 카드만이다(번호가 든 자리 이름 · 제목은 걸리지 않음)."""
    if not words:
        return True
    number = _NUMBER_ONLY.fullmatch(words)
    if number:
        return row.no == int(number.group(1))
    folded = words.casefold()
    texts = (row.title, row.place, row.author)
    return words == str(row.no) or any(folded in text.casefold() for text in texts)


# --------------------------------------------------------------------------- 답 조각
def _meta() -> dict[str, Any]:
    from capa_simulation.api.app import served_meta

    return {**served_meta(), "period": None, "revision": None, "source": None}


def _who() -> str | None:
    """이 요청의 쓴 사람 열쇠(없으면 None) — 「내 카드」 표지."""
    who = improve_gate.writer()
    return None if who is None else who.key


def _thumb(no: int, pid: int | None) -> str | None:
    return None if pid is None else improve_gate.photo_url(no, pid, "t")


def _can(shelf: Shelf) -> improve_gate.Can:
    """화면 단추 판정(`improve_gate.can`) — 요약 · 분류를 못 읽었으면 쓰기 셋을 모두 잠근다
    (풍선 글은 그 거절 글)."""
    can = improve_gate.can()
    if shelf.error is None:
        return can
    _status, parts = improve_gate.error_parts(shelf.error)
    why = can["why"] if not can["write"] else str(parts["message"])
    return improve_gate.Can(write=False, manage=False, categories=False, why=why)


def _categories(shelf: Shelf) -> list[improve_gate.CategoryJson]:
    return [improve_gate.category_json(item) for item in shelf.categories]


def _shared(shelf: Shelf) -> dict[str, Any]:
    """보기마다 같은 칸 — 분류 · 저장 상태 · 단추 판정 · 판."""
    return {
        "categories": _categories(shelf),
        "store": improve_gate.store_json(shelf.error),
        "can": _can(shelf),
        "ver": shelf.ver,
    }


def _names(items: Iterable[Category]) -> dict[int, str]:
    return {item.id: item.name for item in items}


def _tally_short(rows: Sequence[IndexRow], start: date, end: date, day: date) -> dict[str, int]:
    counted = improve_tally.tally(rows, start, end, day)
    return {"total": counted.total, "done": counted.done, "doing": counted.doing}


def _iso(day: date | None) -> str | None:
    return None if day is None else day.isoformat()


def _pin(row: IndexRow, day: date, who: str | None) -> dict[str, Any]:
    return {
        "no": row.no,
        "x": row.x,
        "y": row.y,
        "state": improve_range.state_on(row, day),
        "cat": row.cat,
        "title": row.title,
        "place": row.place,
        "before": row.before.isoformat(),
        "after": _iso(row.after),
        "cover": {
            "before": _thumb(row.no, row.cover_before),
            "after": _thumb(row.no, row.cover_after),
        },
        "mine": who is not None and row.owner == who,
    }


def _echo(day: date, start: date, end: date) -> dict[str, str]:
    return {"asof": day.isoformat(), "from": start.isoformat(), "to": end.isoformat()}


def _floor_count(word: str, count: int) -> dict[str, Any]:
    return {"floor": word, "label": improve_gate.floor_label(word), "count": count}


def _floor_list() -> list[dict[str, str]]:
    """개선 지도가 열 수 있는 층(R16 이 받는 낱말 전부 · FAB 차례) — 사이드바 「층」 고르기 판."""
    return [
        {"floor": word, "label": improve_gate.floor_label(word)}
        for word in improve_plan.floor_words()
    ]


# --------------------------------------------------------------------------- 도면(스레드 풀)
def _island(payload: dict[str, Any]) -> dict[str, Any]:
    """Space 보기 섬 data 에서 호기 정보 창 칸(`ISLAND_DROPS`)을 걷는다 — 인쇄 칸은 남긴다."""
    data = {key: value for key, value in payload["data"].items() if key not in ISLAND_DROPS}
    return {**payload, "data": data}


def _fab_island(asof: date | None, theme: Literal["light", "dark"]) -> tuple[dict[str, Any], date]:
    """FAB 보기 섬(공식 문맥)과 문맥이 죈 보는 날."""
    from capa_simulation.api import space_editor
    from capa_simulation.design.theme import pinned_mode

    space_editor._warm_imports()
    with pinned_mode(theme):
        context = improve_plan.official_context(asof)
        call = space_editor.fab_view(context)
    return _island(call.payload()), context.as_of


def _floor_island(
    floor: str, asof: date | None, theme: Literal["light", "dark"]
) -> tuple[dict[str, Any], date, FloorFrame | None]:
    """층 보기 섬(공식 문맥) · 보는 날 · 그 층의 도면 밖 판정 틀."""
    from capa_simulation.api import space_editor
    from capa_simulation.design.theme import pinned_mode

    space_editor._warm_imports()
    with pinned_mode(theme):
        context = improve_plan.official_context(asof)
        call = space_editor.floor_view(context, space_editor.parse_floor(floor))
    return _island(call.payload()), context.as_of, improve_plan.floor_frames().get(floor)


def _assumed() -> bool:
    """요청이 실은 설비 시나리오 쌍이 가정 배치인가(3D 장면과 같은 세션)."""
    from capa_simulation.api import space_editor

    return bool(space_editor.open_session(space_editor.equipment_database()).is_assumption)


def _plans(day: date, floors: Sequence[str]) -> dict[str, FloorPlan]:
    from capa_simulation.api import space_editor

    space_editor._warm_imports()
    return improve_plan.floor_plans(day, floors)


def _floor_zones(day: date, floor: str) -> tuple[PlanBox, ...] | None:
    """그날 공식 도면 한 층의 영역(도면 차례). 캔버스를 저장하지 않은 층 · 모르는 층은 None."""
    plan = _plans(day, (floor,)).get(floor)
    return None if plan is None else plan.zones


def _fab_lines(editor: dict[str, Any], floors: Mapping[str, int]) -> dict[str, Any]:
    """FAB 섬 `linkStats` 에 층마다 셋째 줄 「개선 n」(`short`)을 덧쓴 새 섬 — n ≥ 1 인 활성
    층만(비활성 층 칸은 그대로). 받은 섬은 건드리지 않는다."""
    from capa_simulation.services.fab_layout import floor_from_param, floor_label

    data = editor["data"]
    given = data.get("linkStats")
    stats = {label: dict(cell) for label, cell in (given or {}).items()}
    for word, count in floors.items():
        key = floor_from_param(word)
        cell = None if key is None else stats.get(floor_label(key))
        if cell is None or count < 1 or "inactive" in cell:
            continue
        cell["short"] = FAB_LINE.format(n=count)
    return {**editor, "data": {**data, "linkStats": stats}}


def _cells_json(
    rows: Sequence[IndexRow],
    floor: str,
    span: tuple[date, date],
    day: date,
    frame: FloorFrame | None = None,
) -> list[dict[str, int]]:
    """밀도 칸 — 도면 안 핀 줄만 센다(합 = 핀 수). 칸 번호는 그 층 도면 안 칸으로 죈다(테 위 핀)."""
    canvas = None if frame is None else (frame.canvas_w, frame.canvas_h)
    cells = improve_tally.cell_counts(rows, floor, span[0], span[1], day, canvas=canvas)
    return [{"col": cell.col, "row": cell.row, "count": cell.count} for cell in cells]


def _zones_json(
    rows: Sequence[IndexRow],
    floor: str,
    zones: Sequence[PlanBox] | None,
    span: tuple[date, date],
    day: date,
) -> dict[str, Any]:
    """구역 수 — 그날 공식 영역마다 한 줄(도면 차례 · 0 도 싣고, 자리는 그 영역 상자) + 구역 밖.
    도면 안 핀 줄만 센다(합 + 구역 밖 = 핀 수). 도면이 없으면 영역 없이 모두 구역 밖이다."""
    boxes = tuple(zones or ())
    counted = improve_tally.zone_counts(rows, floor, boxes, span[0], span[1], day)
    return {
        "zones": [
            {"name": box.name, "count": item.count, "x": box.x, "y": box.y, "w": box.w, "h": box.h}
            for box, item in zip(boxes, counted.zones, strict=True)
        ],
        "outside": counted.outside,
    }


# --------------------------------------------------------------------------- 처리기 꼴
class _Answered(Exception):
    """처리기 안에서 이미 지은 거절 봉투 — 그대로 낸다."""

    def __init__(self, response: JSONResponse) -> None:
        super().__init__("answered")
        self.response = response


def _caught(error: Exception) -> JSONResponse | None:
    """보기 · 엑셀 공통 거절 — 질의 422 · 도면 창구 · DB 폴더 · 칸 마감 · 저장소. 모르는 예외는
    None(부르는 쪽이 다시 올린다)."""
    from capa_simulation.api import calc_entry, space_editor
    from capa_simulation.api.app import refusal

    if isinstance(error, _Answered):
        return error.response
    if isinstance(error, (space_editor.SpaceRequestError, calc_entry.SourceError)):
        return refusal(error.status, error.code, error.message)
    if isinstance(error, (improve_gate.BodyRefused, improve_gate.Busy, ImproveError)):
        return improve_gate.refusal_for(error)
    return None


async def _view(build: Callable[[], Awaitable[dict[str, Any]]]) -> JSONResponse:
    """보기 — 끄개 off 404 뒤(자리는 보지 않는다) 봉투."""
    from capa_simulation.api.app import envelope

    shut = improve_gate.closed()
    if shut is not None:
        return shut
    try:
        return envelope(await build())
    except Exception as error:
        answered = _caught(error)
        if answered is None:
            raise
        return answered


async def _file(build: Callable[[], Awaitable[Response]]) -> Response:
    """엑셀 — 끄개 · 자리(읽기 거절) 뒤 바이트, 거절은 봉투."""
    refused = improve_gate.read_refusal()
    if refused is not None:
        return refused
    try:
        return await build()
    except Exception as error:
        answered = _caught(error)
        if answered is None:
            raise
        return answered


def _stale() -> JSONResponse:
    text = improve_gate.STALE_TEXT
    notices = [improve_gate.notice("IM-07", text)]
    return improve_gate.respond(
        409, {"error": improve_gate.STALE, "message": text, "notices": notices}
    )


def _manager_only() -> None:
    """숨긴 카드 목록은 관리자 몫 — 막히면 감사 한 줄(`read_gate`)과 403 `grade`."""
    from capa_simulation.api import read_gate, write_gate
    from capa_simulation.auth import grades

    if not read_gate.refused("improve.manage"):
        return
    text = grades.refusal_text("improve.manage")
    notices = [write_gate.notice("warning", text)]
    raise _Answered(
        improve_gate.respond(403, {"error": "grade", "message": text, "notices": notices})
    )


def _xlsx(body: bytes, filename: str) -> Response:
    return Response(
        body,
        media_type=XLSX_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


async def _current(request: Request) -> tuple[ImproveStore, Index, CategoryBook]:
    """엑셀 앞 — 질의 `v` 와 지금 요약 판을 읽기 칸에서 맞댄다(다르면 409 `stale`)."""
    wanted = _version(request)
    store = improve_gate.the_store()
    index = await _held(partial(store.read_index, fresh=True))
    if index.read_only:
        raise improve_store.ReadOnly()
    if index.ver != wanted:
        raise _Answered(_stale())
    book = await _held(partial(improve_gate.read_categories, store))
    return store, index, book


# --------------------------------------------------------------------------- R15 · R16 개선 지도
async def fab_route(request: Request) -> JSONResponse:
    """GET /views/improve_map/fab — FAB 섬(층 블록 셋째 줄 「개선 n」) · 층마다 범위 안 카드 수."""

    async def build() -> dict[str, Any]:
        asof = _day(request, "asof")
        cats, state = _cats(request), _state(request)
        _span(request, asof or improve_gate.today())
        editor, day = await run_in_threadpool(_fab_island, asof, _theme(request))
        start, end = _span(request, day)
        shelf = await _shelf()
        rows = _chosen(shelf.rows, day=day, cats=cats, state=state)
        floors = improve_tally.floor_counts(rows, start, end, day)
        return {
            "editor": _fab_lines(editor, floors),
            "improve": {
                **_echo(day, start, end),
                "floors": [_floor_count(word, count) for word, count in floors.items()],
                "tally": _tally_short(rows, start, end, day),
            },
            "floor_list": _floor_list(),
            **_shared(shelf),
            "notices": improve_gate.photo_notices(),
            "limits": improve_gate.limits_json(),
            "meta": _meta(),
        }

    return await _view(build)


async def floor_route(request: Request) -> JSONResponse:
    """GET /views/improve_map/floors/{floor} — 층 섬 · 핀 덩이 · 도면 밖 카드 · 밀도 칸 · 구역
    수."""

    async def build() -> dict[str, Any]:
        floor = _floor_word(str(request.path_params["floor"]))
        asof = _day(request, "asof")
        cats, state = _cats(request), _state(request)
        _span(request, asof or improve_gate.today())
        theme = _theme(request)
        editor, day, frame = await run_in_threadpool(_floor_island, floor, asof, theme)
        start, end = _span(request, day)
        shelf = await _shelf()
        rows = _chosen(shelf.rows, day=day, floors=(floor,), cats=cats, state=state)
        zones = await run_in_threadpool(_floor_zones, day, floor)
        who = _who()
        drawn: list[IndexRow] = []
        off: list[dict[str, Any]] = []
        for row in improve_tally.in_view(rows, start, end, day):
            reason = improve_around.off_plan(frame, row.x, row.y)
            if reason is None:
                drawn.append(row)
            else:
                off.append(
                    {"no": row.no, "x": row.x, "y": row.y, "title": row.title, "reason": reason}
                )
        return {
            "editor": editor,
            "improve": {
                **_echo(day, start, end),
                "floor": floor,
                "label": improve_gate.floor_label(floor),
                "pins": [_pin(row, day, who) for row in drawn],
                "off_plan": off,
                "cells": _cells_json(drawn, floor, (start, end), day, frame),
                "cell_size": improve_tally.DENSITY_CELL,
                "zones": _zones_json(drawn, floor, zones, (start, end), day),
                "tally": _tally_short(rows, start, end, day),
            },
            "floor_list": _floor_list(),
            **_shared(shelf),
            "notices": improve_gate.photo_notices(),
            "limits": improve_gate.limits_json(),
            "meta": _meta(),
        }

    return await _view(build)


# --------------------------------------------------------------------------- R17 · R18 카드 목록
@dataclass(frozen=True)
class CardsQuery:
    """카드 목록 질의 — 범위(`None` 은 전체) · 층 · 분류 · 상태 · 찾기 · 숨긴 카드."""

    span: tuple[date, date] | None
    floors: tuple[str, ...]
    cats: tuple[int | None, ...]
    state: State | None
    words: str
    hidden: bool


def _cards_query(request: Request, today: date) -> CardsQuery:
    """R17 질의. `hidden=1` 은 관리자가 아니면 403(감사 한 줄)."""
    params = request.query_params
    span = None if params.get("range") == ALL_RANGE else _span(request, today)
    words = (params.get("q") or "").strip()
    if len(words) > QUERY_MAX:
        raise improve_gate.bad_query()
    query = CardsQuery(
        span=span,
        floors=_floors(request),
        cats=_cats(request),
        state=_state(request),
        words=words,
        hidden=params.get("hidden") == "1",
    )
    if query.hidden:
        _manager_only()
    return query


def _listed(rows: Iterable[IndexRow], query: CardsQuery, today: date) -> list[IndexRow]:
    """목록 줄(번호 차례) — 숨긴 카드 목록이면 숨긴 카드만, 아니면 숨기지 않은 카드만."""
    pool = [row for row in rows if row.hidden is query.hidden and _matches(row, query.words)]
    pool = _chosen(pool, day=today, floors=query.floors, cats=query.cats, state=query.state)
    if query.span is not None:
        start, end = query.span
        kept = {row.no for row in improve_tally.in_view(map(_shown, pool), start, end, today)}
        pool = [row for row in pool if row.no in kept]
    return sorted(pool, key=lambda row: row.no)


def _list_row(
    row: IndexRow, today: date, frames: Mapping[str, FloorFrame], who: str | None
) -> dict[str, Any]:
    return {
        "no": row.no,
        "title": row.title,
        "floor": row.floor,
        "floor_label": improve_gate.floor_label(row.floor),
        "place": row.place,
        "cat": row.cat,
        "state": improve_range.state_on(row, today),
        "before": row.before.isoformat(),
        "after": _iso(row.after),
        "author": row.author,
        "thumb": _thumb(row.no, row.cover_before or row.cover_after),
        "off_plan": improve_around.off_plan(frames.get(row.floor), row.x, row.y),
        "hidden": row.hidden,
        "mine": who is not None and row.owner == who,
    }


async def cards_route(request: Request) -> JSONResponse:
    """GET /views/improve_cards — 카드 목록(오늘 상태). `hidden=1` 은 관리자에게 숨긴 카드만."""

    async def build() -> dict[str, Any]:
        today = improve_gate.today()
        query = _cards_query(request, today)
        shelf = await _shelf()
        rows = _listed(shelf.rows, query, today)
        frames = await run_in_threadpool(improve_plan.floor_frames) if rows else {}
        who = _who()
        span = query.span
        return {
            "filter": {
                "from": None if span is None else span[0].isoformat(),
                "to": None if span is None else span[1].isoformat(),
                "floors": list(query.floors),
                "cats": list(query.cats),
                "state": query.state,
                "q": query.words,
                "hidden": query.hidden,
            },
            "rows": [_list_row(row, today, frames, who) for row in rows],
            **_shared(shelf),
            "meta": _meta(),
        }

    return await _view(build)


async def cards_xlsx_route(request: Request) -> Response:
    """GET /improve/cards.xlsx — 목록 질의 + `v` 그대로의 엑셀(글은 카드 판에서)."""

    async def build() -> Response:
        today = improve_gate.today()
        query = _cards_query(request, today)
        store, index, book = await _current(request)
        rows = _listed(index.rows, query, today)
        texts, _missed = await _texts(store, rows)
        made = partial(
            improve_xlsx.cards_workbook,
            rows,
            day=today,
            texts=texts,
            cat_names=_names(book.items),
            created=datetime.now(timezone.utc),
        )
        return _xlsx(await run_in_threadpool(made), f"improve_cards_{today:%Y%m%d}.xlsx")

    return await _file(build)


# --------------------------------------------------------------------------- R19 3D 핀
async def pins_route(request: Request) -> JSONResponse:
    """GET /improve/pins — 한 층의 핀(메모리 요약). 요청 쌍이 가정 배치면 빈 핀 + 잠금 까닭."""

    async def build() -> dict[str, Any]:
        floor = _floor_word(request.query_params.get("floor"))
        day = _day(request, "asof") or improve_gate.today()
        start, end = _span(request, day)
        locked = await run_in_threadpool(_assumed)
        shelf = await _shelf(fresh=False)
        pins: list[dict[str, Any]] = []
        if not locked:
            rows = _chosen(shelf.rows, day=day, floors=(floor,))
            seen = improve_tally.in_view(rows, start, end, day)
            frames = await run_in_threadpool(improve_plan.floor_frames) if seen else {}
            who = _who()
            pins = [
                _pin(row, day, who)
                for row in seen
                if improve_around.off_plan(frames.get(floor), row.x, row.y) is None
            ]
        return {
            "floor": floor,
            **_echo(day, start, end),
            "locked": {"why": LOCKED_TEXT} if locked else None,
            "pins": pins,
            "categories": _categories(shelf),
            "store": improve_gate.store_json(shelf.error),
            "ver": shelf.ver,
        }

    return await _view(build)


# --------------------------------------------------------------------------- R20 · R21 개선 보고
@dataclass(frozen=True)
class ReportQuery:
    start: date
    end: date
    floors: tuple[str, ...]
    cats: tuple[int | None, ...]


def _report_query(request: Request, today: date) -> ReportQuery:
    """보고 질의 — 끝이 없으면 오늘, 시작이 없으면 보는 날(`report_view_day`)의 기본 범위 시작."""
    end = _day(request, "to") or today
    view_day = improve_range.report_view_day(end, today)
    start = _day(request, "from") or improve_range.default_range(view_day)[0]
    if start > end:
        raise improve_gate.bad_query()
    return ReportQuery(start, end, _floors(request), _cats(request))


def _report(
    rows: Sequence[IndexRow],
    query: ReportQuery,
    today: date,
    names: Mapping[int, str],
    texts: Mapping[int, str] | None = None,
) -> improve_report.Report:
    return improve_report.build_report(
        rows,
        start=query.start,
        end=query.end,
        today=today,
        floors=query.floors,
        cats=query.cats,
        texts=texts,
        cat_names=names,
    )


def _by_no(rows: Iterable[IndexRow], lines: Iterable[improve_report.ReportLine]) -> list[IndexRow]:
    wanted = {line.no for line in lines}
    return [row for row in rows if row.no in wanted]


def _report_line(line: improve_report.ReportLine) -> dict[str, Any]:
    return {
        "no": line.no,
        "title": line.title,
        "floor": line.floor,
        "floor_label": improve_gate.floor_label(line.floor),
        "place": line.place,
        "cat": line.cat,
        "state": line.state,
        "before": line.before.isoformat(),
        "after": _iso(line.after),
        "author": line.author,
    }


def _report_card(line: improve_report.ReportLine) -> dict[str, Any]:
    return {
        **_report_line(line),
        "text": line.text,
        "cover": {
            "before": _thumb(line.no, line.cover_before),
            "after": _thumb(line.no, line.cover_after),
        },
    }


def _box(box: PlanBox) -> dict[str, float]:
    return {"x": box.x, "y": box.y, "w": box.w, "h": box.h}


def _sketch(sketch: improve_report.Sketch) -> dict[str, Any]:
    return {
        "floor": sketch.floor,
        "label": improve_gate.floor_label(sketch.floor),
        "w": sketch.w,
        "h": sketch.h,
        "units": [_box(box) for box in sketch.units],
        "columns": [_box(box) for box in sketch.columns],
        "pins": [
            {"no": pin.no, "x": pin.x, "y": pin.y, "state": pin.state, "cat": pin.cat}
            for pin in sketch.pins
        ],
    }


async def report_route(request: Request) -> JSONResponse:
    """GET /views/improve_report — 보고 덩이(보는 날 = min(끝, 오늘)) · 완료 카드 글 · 층 그림."""

    async def build() -> dict[str, Any]:
        today = improve_gate.today()
        query = _report_query(request, today)
        shelf = await _shelf()
        names = _names(shelf.categories)
        report = _report(shelf.rows, query, today, names)
        missed: list[int] = []
        if shelf.store is not None and report.done:
            texts, missed = await _texts(shelf.store, _by_no(shelf.rows, report.done))
            report = _report(shelf.rows, query, today, names, texts)
        floors = improve_report.sketch_floors(report)
        plans = await run_in_threadpool(_plans, report.view_day, floors) if floors else {}
        counted = report.tally
        return {
            "range": {
                "from": report.start.isoformat(),
                "to": report.end.isoformat(),
                "view_day": report.view_day.isoformat(),
                "made": report.made.isoformat(),
            },
            "filter": {
                "floors": list(report.floors),
                "cats": list(report.cats),
                "head": report.head,
            },
            "tally": {
                "total": counted.total,
                "done": counted.done,
                "doing": counted.doing,
                "started": counted.started,
                "by_floor": [_floor_count(word, count) for word, count in counted.by_floor],
                "by_cat": [{"cat": cat, "count": count} for cat, count in counted.by_cat],
            },
            "sketches": [
                _sketch(sketch) for sketch in improve_report.sketches(report, shelf.rows, plans)
            ],
            "done": [_report_card(line) for line in report.done],
            "doing": [_report_line(line) for line in report.doing],
            "listed": [_report_line(line) for line in report.listed],
            "unreadable": sorted(missed),
            "floor_list": _floor_list(),
            "mail": report.mail,
            "categories": _categories(shelf),
            "store": improve_gate.store_json(shelf.error),
            "ver": shelf.ver,
            "meta": _meta(),
        }

    return await _view(build)


async def report_xlsx_route(request: Request) -> Response:
    """GET /improve/report.xlsx — 보고 질의 + `v` 그대로의 엑셀(기간에 든 카드 모두의 글)."""

    async def build() -> Response:
        today = improve_gate.today()
        query = _report_query(request, today)
        store, index, book = await _current(request)
        names = _names(book.items)
        first = _report(index.rows, query, today, names)
        texts, _missed = await _texts(store, _by_no(index.rows, first.listed))
        report = _report(index.rows, query, today, names, texts)
        made = partial(
            improve_xlsx.report_workbook,
            report,
            cat_names=names,
            created=datetime.now(timezone.utc),
        )
        name = f"improve_report_{query.start:%Y%m%d}_{query.end:%Y%m%d}.xlsx"
        return _xlsx(await run_in_threadpool(made), name)

    return await _file(build)


ROUTES: Final = [
    Route(FAB_PATH, fab_route, methods=["GET"]),
    Route(FLOOR_PATH, floor_route, methods=["GET"]),
    Route(CARDS_PATH, cards_route, methods=["GET"]),
    Route(CARDS_XLSX_PATH, cards_xlsx_route, methods=["GET"]),
    Route(PINS_PATH, pins_route, methods=["GET"]),
    Route(REPORT_PATH, report_route, methods=["GET"]),
    Route(REPORT_XLSX_PATH, report_xlsx_route, methods=["GET"]),
]
