# Purpose: 새 서버 시나리오 관리 「설비 시나리오」 탭 창구 — 두 표와 불러오기 확인을 낸다.

"""시나리오 관리 › 설비 시나리오 창구(React 판 시험 빌드).

지금 탭(`components/equipment_scenario_management.py`)은 세션의 설비 시나리오 쌍
(`equipment_scenario_selection_v1`)으로 표를 그린다. 새 서버는 **고른 쌍을 브라우저가
든다**(결정 7 — 쌍은 id 둘) — 요청 질의 `eq=<설비 시나리오 id>:<일정 리비전 id>` 가 그
쌍이고, 비우면 새 세션
기본값(최신 공식 발행 → 공식으로 볼 시나리오 최신)이다(`space_editor.open_session` 과 같은 쌍).

- 표 줄은 지금 함수 그대로다(`scenario_rows` · `revision_rows` · `revision_count_line`) —
  덩이 이름은 지문 등록표 id(`scenario_management@설비 시나리오/…`).
- 「이 리비전 불러오기」 는 쓰기가 아니다 — 고른 쌍이 지금 공통 대장과 합쳐지는지만 보고(지금
  `select_equipment_scenario` 의 검증), 통과하면 브라우저가 쌍을 바꾼다. 성공 글은 이 창구가 짓는다.
- 설비 시나리오 쓰기 여섯(되돌리기 · 여기서 새 시나리오 · 이름 · 리비전명 · 배치 차이 지우기 · 공식
  지정)은 다음 웨이브 몫이다(가정 — 설비 저장소의 「본 토큰」 대조를 옮기는 일).
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from contextvars import ContextVar
from typing import TYPE_CHECKING, Any, Final
from urllib.parse import parse_qs

from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route
from starlette.types import ASGIApp, Message, Receive, Scope, Send

if TYPE_CHECKING:
    from capa_simulation.equipment_scenario_activation import EquipmentSession

VIEW: Final = "scenario_management@설비 시나리오"
# 두 표 도구 막대 내려받기 등급(지금 `grade_ui.toolbar_scope("equipment.export", …)`).
EXPORT: Final = "equipment.export"
TAB: Final = "설비 시나리오"
_PAIR: Final = re.compile(
    r"^(?P<scenario>[A-Za-z0-9_-]{1,64})(?::(?P<schedule>[A-Za-z0-9_-]{0,64}))?$"
)


class Refused(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def _database() -> str:
    """설비 DB — 부를 때의 `settings.EQUIPMENT_DUCKDB_PATH`(`host.use_data_dir` 가 사본으로 돌린다).
    DB 폴더 없이 뜬 서버면 시뮬레이션 DB 와 같은 503 거절."""
    from capa_simulation import settings
    from capa_simulation.api import app

    app.database()
    return str(settings.EQUIPMENT_DUCKDB_PATH.resolve())


def parse_pair(raw: str | None) -> tuple[str, str | None] | None:
    """질의 `eq` — 「설비 시나리오 id:일정 리비전 id」(리비전을 비우면 그 시나리오 최신)."""
    value = (raw or "").strip()
    if not value:
        return None
    matched = _PAIR.fullmatch(value)
    if matched is None:
        raise Refused(422, "bad_pair", "설비 시나리오 꼴이 아닙니다(<시나리오>:<리비전>).")
    return matched.group("scenario"), matched.group("schedule") or None


# 요청 하나의 고른 쌍(질의 `eq`) — `EquipmentPairGate` 가 담고 설비 창구 모두가 읽는다
# (`space_editor.open_session`). 비면 새 세션 기본값이다.
_CURRENT_PAIR: ContextVar[tuple[str, str | None] | None] = ContextVar(
    "capa_equipment_pair", default=None
)


def requested_pair() -> tuple[str, str | None] | None:
    """지금 요청이 실은 설비 시나리오 쌍(없으면 None — 새 세션 기본값)."""
    return _CURRENT_PAIR.get()


PAIR_HEADER: Final = b"x-capa-eq"
# 머리를 싣지 못하는 내려받기 주소(`<a download>`)의 질의 이름. `eq` 는 공정 Capa 상세 들어오는 길의
# 카드 값(`process_detail_state.EQUIPMENT_PARAM`)이 먼저 쓰는 이름이라 겹치지 않게 따로 둔다.
PAIR_QUERY: Final = "eq_pair"


class EquipmentPairGate:
    """모든 창구 요청의 머리 `X-Capa-Eq`(화면이 모든 요청에 싣는다 — 없으면 내려받기 주소의 질의
    `eq_pair`)를 읽어 요청 문맥 칸에 담는다(순수 ASGI). 지금 앱은 사이드바가 고른 쌍을 세션이
    들고 모든 설비 화면 · Capa 계산 · 저장이 그 쌍을 따른다 — 새 판은 브라우저가 쌍을 들고(결정 7)
    요청마다 싣는다. 꼴이 틀리면 422."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        raw = next(
            (
                bytes(value).decode("latin-1")
                for key, value in scope.get("headers", [])
                if bytes(key).lower() == PAIR_HEADER
            ),
            "",
        )
        if not raw:
            query = parse_qs(bytes(scope.get("query_string", b"")).decode("latin-1"))
            raw = query.get(PAIR_QUERY, [""])[0]
        try:
            pair = parse_pair(raw)
        except Refused as error:
            body = json.dumps(
                {
                    "data": None,
                    "alerts": [],
                    "versions": {},
                    "error": error.code,
                    "message": error.message,
                },
                ensure_ascii=False,
            ).encode("utf-8")
            await send(
                {
                    "type": "http.response.start",
                    "status": error.status,
                    "headers": [(b"content-type", b"application/json; charset=utf-8")],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return
        token = _CURRENT_PAIR.set(pair)
        try:
            await self.app(scope, receive, _moved_sender(send, pair))
        finally:
            _CURRENT_PAIR.reset(token)


def _moved_sender(send: Send, pair: tuple[str, str | None] | None) -> Send:
    """응답 머리에 옮긴 쌍을 단다 — 이 요청 탭이 실은 쌍에서 옮겼으면(`pair_move` — 고른 쌍이 지금
    공통 대장과 합쳐지지 않음 · 고치던 일정을 들고 앞당김) `X-Capa-Eq-Moved` ·
    `X-Capa-Eq-Moved-Note`(앞당긴 때는 없음). 화면이 그 쌍을 든다."""
    if pair is None:
        return send

    async def sender(message: Message) -> None:
        if message["type"] == "http.response.start":
            from capa_simulation.api import pair_move

            moved = pair_move.moved_from(pair)
            if moved is not None:
                headers = [*message.get("headers", []), *moved.header_values()]
                message = {**message, "headers": headers}
        await send(message)

    return sender


def open_session(
    database: str, pair: tuple[str, str | None] | None, *, advance: bool = True
) -> EquipmentSession:
    """고른 쌍(없으면 새 세션 기본값)의 설비 세션 — 세션 칸을 읽지도 쓰지도 않는다. 고른
    시나리오가 목록에 없으면(보관 · 영구 삭제) 공식으로 옮겨 연다(`pair_move.leave_missing`).

    이 탭이 그 쌍 위에서 일정을 고치고 있는데 그 뒤로 다른 시나리오의 「함께 넣기」 만 들어왔으면 그
    시나리오 최신으로 앞당겨 연다(`pair_move.advance` — 편집은 남는다). 껍데기 상태 같은 곁 요청은
    `advance` 를 끈다.

    옛 배포 흔적(경계 뒤 계약 v3 공통)이 옮길 곳(그 시나리오 최신 → 공식)과도 합쳐지지 않으면
    멈추지 않고 공통만 읽어 **일정 없이** 연다(`unmerged` — 지금 `resolve_equipment_session` 의 그
    갈래, 고른 쌍은 그대로). 갈래와 알림 글은 **마지막으로 막힌 예외**로 가른다(지금
    `except EquipmentScenarioIncompatible as last` — 고른 리비전이 없어(KeyError) 옮길 곳이 합쳐지지
    않아도 일정 없이 엶). 흔적이 없거나 마지막 예외가 합치기 예외가 아니면 그 예외를 낸다(지금 화면
    「준비하지 못했습니다」)."""
    from capa_simulation import equipment_scenario_activation as activation
    from capa_simulation.api import pair_move
    from capa_simulation.persistence.equipment_cache import (
        latest_equipment_revision_id,
        load_equipment_scenario_catalog,
        load_merged_equipment_snapshot,
    )
    from capa_simulation.persistence.equipment_repository import EquipmentScenarioIncompatible

    catalog = load_equipment_scenario_catalog(database)
    selection = pair
    if selection is not None:
        scenario = catalog.scenario(selection[0])
        if scenario is None:
            # 남이 그 시나리오를 보관하거나 지웠다 — 공식으로 옮기고 그 탭에 알린다.
            selection = pair_move.leave_missing(catalog, selection)
        elif selection[1] is None:
            selection = (scenario.equipment_scenario_id, scenario.latest_schedule_revision_id)
    if selection is None:
        selection = activation._default_selection(catalog)
    if selection is None:
        return activation.EquipmentSession(catalog=catalog)
    common_id = latest_equipment_revision_id(database)
    snapshot = None
    advanced = None
    if common_id is not None and pair is not None:
        advanced = pair_move.advance(database, catalog, common_id, selection, take=advance)
    if advanced is not None:
        selection, snapshot = advanced
    elif common_id is not None:
        try:
            snapshot = load_merged_equipment_snapshot(database, common_id, selection[1])
        except (EquipmentScenarioIncompatible, KeyError) as error:
            # 고른 쌍이 남의 저장 뒤 지금 공통 대장과 합쳐지지 않는다 — 지금 앱처럼 그 시나리오
            # 최신 → 공식으로 옮겨 연다(그 탭 편집본 버림 · 화면에 알림 — `pair_move`). 공식도
            # 막히면 옛 배포 흔적일 때만 일정 없이 열고, 아니면 그대로.
            moved = None
            failures: list[Exception] = []
            if pair is not None:
                moved = pair_move.resolve(
                    database, catalog, common_id, selection, error, failures=failures
                )
            if moved is None:
                last = failures[-1] if failures else error
                if not catalog.legacy_trace_count or not isinstance(
                    last, EquipmentScenarioIncompatible
                ):
                    if last is error:
                        raise
                    raise last from error
                return activation.EquipmentSession(
                    catalog=catalog,
                    scenario=catalog.scenario(selection[0]),
                    schedule_revision_id=selection[1],
                    snapshot=load_merged_equipment_snapshot(database, common_id, None),
                    notice=activation.unmerged_trace_notice(last),
                    unmerged=True,
                )
            selection, snapshot = moved
        else:
            if pair is not None:
                # 다시 합쳐진 쌍 — 이 탭이 그 쌍에서 옮긴 기록을 걷는다.
                pair_move.settled(selection)
    return activation.EquipmentSession(
        catalog=catalog,
        scenario=catalog.scenario(selection[0]),
        schedule_revision_id=selection[1],
        snapshot=snapshot,
    )


def _cell(value: Any, text: str | None = None) -> dict[str, Any]:
    import pandas as pd

    if value is None or (not isinstance(value, str) and bool(pd.isna(value))):
        return {"value": None, "text": ""}
    if isinstance(value, pd.Timestamp) or hasattr(value, "isoformat"):
        return {"value": value.isoformat(), "text": text or value.strftime("%Y-%m-%d %H:%M")}
    if hasattr(value, "item"):
        value = value.item()
    if text is None and isinstance(value, float):
        from capa_simulation.api.cell_text import dataframe_default_number

        # 칸 설정 없는 `st.dataframe` 실수 칸 글(소수 넷째 자리 · 끝 0 뗌).
        text = dataframe_default_number(value)
    return {"value": value, "text": text if text is not None else str(value)}


# 칸 폭을 정하지 않은 칸의 글 폭 어림(px) — 지금 `st.dataframe`(glide)은 그런 칸을 머리 · 칸 글 폭 +
# 칸 안
# 여백(좌우 0.5rem = 7)으로 잡고 최소 3.125rem(44) · 자동 최대 31.25rem(438)에 가둔다. 새 표
# (`DataTable` — 공용 표 글꼴 토큰 R1: 12.25px 「Source Sans」 · 한글은 sans-serif)에서 잰 글자
# 폭(머리 없는
# Chrome): 한글 11.27, 그 밖 넓은 글자(— · ① 등) 12.25 이하, 숫자 6.09 · 소문자 6 안팎, 대문자 7.5
# 안팎,
# 빈칸 2.45, 그 밖 문장 부호 3.8 이하. 여백은 glide 와 같은 칸 안 여백 14(칸 선은 그 안). 4차 판
# 12.5px
# 「Noto Sans KR」 값 그대로면 11칸 리비전 표가 93px 밀렸다 — 지금 표는 같은 표가 꼭 맞는다(자동 칸
# 합 791 +
# 출처 112 + 배치 200 = 1103, 합성 표본).
_HANGUL_PX: Final = 11.3
_WIDE_CHAR_PX: Final = 12.25
_DIGIT_PX: Final = 6.1
_UPPER_PX: Final = 7.6
_SPACE_PX: Final = 2.45
_MARK_PX: Final = 3.8
_DRAWN_RATIO: Final = 1.0
_CELL_PAD_PX: Final = 14
_AUTO_PX: Final = (44, 438)


def _char_px(char: str) -> float:
    code = ord(char)
    if 0xAC00 <= code <= 0xD7A3 or 0x1100 <= code <= 0x11FF or 0x3130 <= code <= 0x318F:
        return _HANGUL_PX
    if code >= 0x1100:
        return _WIDE_CHAR_PX
    if char == " ":
        return _SPACE_PX
    if char.isupper():
        return _UPPER_PX
    if char.isalnum():
        return _DIGIT_PX
    return _MARK_PX


def _text_px(text: str) -> float:
    return sum(_char_px(char) for char in text) * _DRAWN_RATIO


def frame_table(frame: Any, *, widths: Mapping[str, str | int] | None = None) -> dict[str, Any]:
    """`st.dataframe` 그대로의 표 — 칸 이름은 머리 글 그대로(지문 대조가 같은 이름으로 견준다).
    칸 폭은 지금 칸 설정(`widths` — small · medium · large 또는 px 수)이 있으면 그것, 없으면 머리 ·
    칸 글 길이에 맞춘 px 어림이다(지금 표의 자동 폭 — 모든 칸을 medium 으로 두면 11칸 표가 가로로
    밀린다, B4)."""
    names = [str(column) for column in frame.columns]
    numeric = {
        name
        for name in names
        if str(frame[name].dtype).startswith(("int", "float", "Int", "Float"))
    }
    rows = [[_cell(value) for value in row] for row in frame.itertuples(index=False, name=None)]
    columns: list[dict[str, Any]] = []
    for position, name in enumerate(names):
        column: dict[str, Any] = {
            "name": name,
            "label": name,
            "kind": "number" if name in numeric else "text",
            "align": "right" if name in numeric else "left",
        }
        chosen = (widths or {}).get(name)
        if isinstance(chosen, int):
            column["px"] = chosen
        elif isinstance(chosen, str):
            column["width"] = chosen
        else:
            longest = max([_text_px(name), *(_text_px(str(row[position]["text"])) for row in rows)])
            low, high = _AUTO_PX
            column["px"] = math.ceil(min(high, max(low, longest + _CELL_PAD_PX)))
            # 화면은 그려진 표 글꼴로 다시 잰다(지금 glide 자동 폭) — px 는 재기 전 어림이다.
            column["auto"] = True
        columns.append(column)
    return {"columns": columns, "rows": rows, "height": "content"}


def tab_alerts(database: str, session: EquipmentSession) -> list[dict[str, Any]]:
    """탭 상태 알림 — 일정 없이 엶(`SB-20` — `report_session_notices`) · 옛 판 흔적(`SC-03` —
    `report_layout_traces`)을 지금 탭과 같은 차례 · 같은 인자로 표지만 짓는다(그리지 않는다).
    사건 알림 `SB-14` 는 쌍을 옮긴 회차뿐이라 쌍을 옮기지 않는 새 서버에는 없다. 지문 대조가 지금
    탭의 표지와 맞댄다."""
    from capa_simulation import alerts
    from capa_simulation.components import equipment_scenario_management as em
    from capa_simulation.components.scenario_management_tabs import EQUIPMENT_SCENARIO_TAB_NAME

    traced = [item for item in session.catalog.scenarios if item.layout_trace_count]
    notes = [
        alerts.state_note(
            "SB-20",
            scope=session.scenario_id or "",
            content=session.notice if session.unmerged else None,
            active=session.unmerged and bool(session.notice),
            text="옛 배포 공통 대장이 일정과 합쳐지지 않아 일정 없이 열었습니다 — 백업 복원 필요",
            full=session.notice if session.unmerged else None,
            tab=EQUIPMENT_SCENARIO_TAB_NAME,
            goto=em.LEGACY_TRACE_GOTO,
        ),
        alerts.state_note(
            "SC-03",
            scope=None,
            content=[(item.equipment_scenario_id, item.layout_trace_count) for item in traced],
            active=bool(traced),
            text=(
                f"옛 판 저장으로 가정 배치가 빠진 설비 시나리오 {len(traced)}개 — "
                "시나리오 관리 › 설비 시나리오"
            ),
            full=em._layout_traces_full(database, traced) if traced else None,
            tab=EQUIPMENT_SCENARIO_TAB_NAME,
        ),
    ]
    held = [dict(note) for note in notes]
    for note in held:
        note["page"], note["href"] = "시나리오 관리", "scenario_management"
    return held


def view(database: str, session: EquipmentSession, picked: str | None) -> dict[str, Any]:
    """탭 본문 값 — 시나리오 표 · 고른 시나리오의 리비전 표 · 수 줄 · 고르기 상자 값."""
    from capa_simulation.api.table_csv import offer
    from capa_simulation.auth import request_context
    from capa_simulation.components import equipment_scenario_management as em
    from capa_simulation.components.equipment_data_workspace import revision_count_line
    from capa_simulation.persistence.equipment_cache import (
        latest_equipment_revision_id,
        load_equipment_revision_summaries,
        load_equipment_schedule_revision_counts,
        load_equipment_schedule_revisions,
    )

    scenarios = {item.equipment_scenario_id: item for item in session.catalog.scenarios}
    blocks: dict[str, Any] = {f"{VIEW}/alerts": {"items": tab_alerts(database, session)}}
    if not scenarios:
        return {"blocks": blocks, "empty": "설비 시나리오가 없습니다.", "scenarios": []}
    previews = em._latest_layout_previews(database, session)
    scenario_frame = em.scenario_rows(
        session,
        official_revision_no=em.official_release_revision_no(session),
        layout_previews=previews,
    )
    # 표 도구 막대 내려받기는 설비 화면 내려받기 등급부터(지금 `grade_ui.toolbar_scope`).
    blocks[f"{VIEW}/scenarios"] = offer(frame_table(scenario_frame), scenario_frame, action=EXPORT)
    default = session.scenario_id if session.scenario_id in scenarios else next(iter(scenarios))
    chosen = picked if picked in scenarios else default
    scenario = scenarios[chosen]
    revisions = load_equipment_schedule_revisions(database, chosen)
    origins = load_equipment_schedule_revision_counts(database, chosen)
    latest_common = latest_equipment_revision_id(database)
    common_numbers = {
        item.revision_id: item.revision_no
        for item in load_equipment_revision_summaries(database, latest_common)
    }
    release = session.catalog.latest_release
    official_id = release.schedule_revision_id if release is not None else None
    official_no = release.release_no if release is not None else None
    revision_items: list[dict[str, Any]] = []
    count_line = ""
    if revisions:
        revision_frame = em.revision_rows(
            revisions,
            common_numbers=common_numbers,
            official_id=official_id,
            official_no=official_no,
            layout_previews=(
                {scenario.latest_schedule_revision_id: previews[chosen]}
                if scenario.latest_schedule_revision_id is not None and chosen in previews
                else None
            ),
        )
        blocks[f"{VIEW}/revisions"] = offer(
            frame_table(
                revision_frame,
                widths={"출처": em.REVISION_ORIGIN_COLUMN_WIDTH, "배치": "medium"},
            ),
            revision_frame,
            action=EXPORT,
        )
        count_line = revision_count_line(len(revisions), origins, unit="줄")
        revision_items = [
            {
                "id": item.schedule_revision_id,
                "label": em._revision_label(item, official_id=official_id, official_no=official_no),
                "no": item.revision_no,
            }
            for item in revisions
        ]
    default_revision = (
        scenario.latest_schedule_revision_id
        if scenario.latest_schedule_revision_id in {item["id"] for item in revision_items}
        else (revision_items[0]["id"] if revision_items else None)
    )
    if chosen == session.scenario_id and session.schedule_revision_id in {
        item["id"] for item in revision_items
    }:
        default_revision = session.schedule_revision_id
    return {
        "blocks": blocks,
        "scenarios": [
            {"id": item_id, "name": item.scenario_name} for item_id, item in scenarios.items()
        ],
        "picked": chosen,
        "revisions": revision_items,
        "revision_default": default_revision,
        "count_line": count_line,
        "empty_revisions": None if revisions else "이 설비 시나리오에 저장된 리비전이 없습니다.",
        "loaded": {
            "scenario_id": session.scenario_id,
            "schedule_revision_id": session.schedule_revision_id,
        },
        # 두 표 도구 막대의 CSV 내려받기를 세우나(화면 등급 — 「이 등급으로 보기」 를 따른다).
        "export": request_context.screen_allowed(EXPORT),
        "texts": {
            "scenario": "설비 시나리오",
            "revision": "리비전",
            "load": "이 리비전 불러오기",
            "load_button": "불러오기",
        },
    }


def _handled(handler: Any) -> Any:
    def run(request: Request) -> Response:
        from capa_simulation.api import app, calc_entry
        from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message

        try:
            result: Response = handler(request)
            return result
        except Refused as error:
            return app.refusal(error.status, error.code, error.message)
        except calc_entry.SourceError as error:
            return app.refusal(error.status, error.code, error.message)
        except BOOTSTRAP_ERRORS as error:
            return app.refusal(503, "store_unavailable", bootstrap_error_message(error))

    run.__name__ = getattr(handler, "__name__", "handler")
    return run


@_handled
def view_route(request: Request) -> Response:
    """설비 시나리오 탭 화면 값(`GET /views/scenario-management/equipment?eq=&scenario=`)."""
    from capa_simulation.api import app

    database = _database()
    session = open_session(database, parse_pair(request.query_params.get("eq")))
    data = view(database, session, request.query_params.get("scenario") or None)
    data["meta"] = app.served_meta()
    return app.envelope(data)


@_handled
def activation_route(request: Request) -> Response:
    """「불러오기」 전 확인 — 고른 쌍이 지금 공통 대장과 합쳐지는가(`select_equipment_scenario` 의
    검증 차례). 통과하면 쌍과 성공 글을 돌려준다(쓰기 없음)."""
    from capa_simulation.alerts import plain_text
    from capa_simulation.api import app, pair_move
    from capa_simulation.components.literal_markdown import quoted
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import (
        latest_equipment_revision_id,
        load_equipment_scenario_catalog,
        load_merged_equipment_snapshot,
    )
    from capa_simulation.persistence.equipment_repository import EquipmentScenarioIncompatible
    from capa_simulation.services.korean_particle import with_object_particle

    database = _database()
    scenario_id = request.query_params.get("scenario") or ""
    revision_id = request.query_params.get("revision") or None
    catalog = load_equipment_scenario_catalog(database)
    target = catalog.scenario(scenario_id)
    if target is None:
        raise Refused(
            404, "no_scenario", "그 설비 시나리오를 찾을 수 없습니다 — 목록을 다시 보세요."
        )
    common_id = latest_equipment_revision_id(database)
    no: int | None = None
    if common_id is not None:
        try:
            snapshot = load_merged_equipment_snapshot(database, common_id, revision_id)
        except EquipmentScenarioIncompatible as error:
            raise Refused(409, "incompatible", bootstrap_error_message(error)) from error
        except KeyError as error:
            raise Refused(
                404, "no_revision", "그 리비전을 찾을 수 없습니다 — 목록을 다시 보세요."
            ) from error
        no = snapshot.schedule.revision_no if snapshot.schedule is not None else None
    # 사람이 다시 고른 쌍 — 이 탭이 그 쌍에서 옮긴 · 편집을 들고 앞당긴 기록으로 다시 옮기지 않는다.
    pair_move.settled((scenario_id, revision_id), picked=True)
    title = f"r{no}" if no is not None else ""
    # 알림창은 평문이다 — 이름의 물결표 · 별표를 막은 역빗금을 푼다(지금 알림창도 평문).
    message = plain_text(
        f"설비 시나리오 {quoted(target.scenario_name)} {with_object_particle(title)} 불러왔습니다."
    )
    return app.envelope(
        {
            "scenario_id": target.equipment_scenario_id,
            "schedule_revision_id": revision_id,
            "label": f"{target.scenario_name} · {title}" if title else target.scenario_name,
            "notices": [{"kind": "success", "text": message}],
        }
    )


def _equipment_edits(user: str, tab: str, session: Any = None) -> int:
    """그 탭의 저장하지 않은 설비 편집 수 — 그 탭 설비 편집본 하나(`space_draft.unsaved_state` —
    설비 마스터 칸 고침 · 다른 두 표 · 못 읽은 칸 · Space 배치 · 층 값 대기, 지금 한 버퍼). 변경 칩
    (`shell_changes._equipment_facts`)과 같은 판정이다 — FAB 전체 배치 대기분은 설비 리비전과 무관해
    세지 않는다(지금 `has_unsaved_equipment_edits`). `session` 을 주면 남의 저장으로 버려질 편집은
    세지 않는다."""
    from capa_simulation.api import space_draft

    count, _fab = space_draft.unsaved_state(user, tab, session)
    return count


def manual_edits(user: str, tab: str) -> bool:
    """그 탭의 저장하지 않은 입력 비가동(Preference — 설비 시나리오마다 따로)이 있나. 시나리오를
    바꾸는 불러오기는 설비 편집처럼 먼저 묻는다."""
    from capa_simulation.api.available_equipment_view import manual_draft_source

    return manual_draft_source(user, tab) is not None


@_handled
def edits_route(request: Request) -> Response:
    """그 탭의 저장하지 않은 설비 편집이나 입력 비가동이 있나 — 「이 리비전 불러오기」 의 「변경을
    버리고 불러오기」 확인(지금 `equipment_scenario_management` DISCARD_KEY)."""
    from capa_simulation.api import app, space_draft
    from capa_simulation.components.equipment_scenario_management import LOAD_DISCARD_HELP

    user, tab = space_draft.who()
    # 요청 쌍의 저장본으로 본다 — 남의 저장으로 다음 요청에 버려질 편집은 묻지 않는다(배지와 같은
    # 셈).
    session = None
    if space_draft.peek(user, tab) is not None:
        session = open_session(_database(), requested_pair())
    count = _equipment_edits(user, tab, session)
    return app.envelope(
        {
            "unsaved": count > 0 or manual_edits(user, tab),
            "discard": "변경을 버리고 불러오기",
            "discard_help": LOAD_DISCARD_HELP,
        }
    )


@_handled
def edits_discard_route(request: Request) -> Response:
    """그 탭의 설비 편집본(설비 마스터 · Space 배치 — 한 벌)을 버린다 — 확인한 불러오기가 쌍을
    바꾸기 전에. 옮길 설비 시나리오(질의 `scenario`)가 입력 비가동 초안이 선 시나리오와 다르면 그
    초안도 버린다 — 같은 시나리오의 다른 리비전이면 남긴다(값이 같으면 이어 쓰고, 다르면 Preference
    가 버린 칸 수를 알린다). 저장 안 한 FAB 전체 배치는 설비 시나리오와 무관한 현행값이라
    남긴다(지금 `select_equipment_scenario` 의 `reset_equipment_drafts(keep_fab=True)` — 새 쌍의
    편집본으로 옮는다)."""
    from capa_simulation.api import app, equipment_drafts, space_draft
    from capa_simulation.api.available_equipment_view import drop_manual_draft, manual_draft_source

    user, tab = space_draft.who()
    item = equipment_drafts.BOOK.previous(user, tab)
    if item is not None:
        equipment_drafts.BOOK.close(item.handle.draft_id, user)
    dropped = space_draft.reset(user, tab, keep_fab=True)
    target = request.query_params.get("scenario")
    source = manual_draft_source(user, tab)
    if target and source is not None and source[0] != target:
        dropped = drop_manual_draft(user, tab) or dropped
    return app.envelope({"discarded": item is not None or dropped})


def routes() -> list[Route]:
    return [
        Route("/views/scenario-management/equipment", view_route, methods=["GET"]),
        Route("/equipment-scenarios/activation", activation_route, methods=["GET"]),
        Route("/equipment-scenarios/edits", edits_route, methods=["GET"]),
        Route("/equipment-scenarios/edits/discard", edits_discard_route, methods=["POST"]),
    ]
