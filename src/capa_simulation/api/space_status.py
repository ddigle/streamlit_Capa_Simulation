# Purpose: Space 현황 화면 창구 — 화면 묶음 · 층 사용 저장 · 편집본 저장 · 버리기를 낸다.

"""Space 현황 화면 창구(웨이브 D — 편집기 섬 바닥 위의 화면 전체).

지금 화면(`app_pages/space_status.py`)이 회차마다 짓는 값을 **같은 서비스 · 저장소 함수**로 짓는다
(화면 파일은 import 하면 화면을 그려 부르지 않는다 — 짜맞춤만 옮겨 적고 시험이 AppTest 화면과
견준다). 편집기 data(층 · FAB 보기 · 편집)와 적용은 `api.space_editor`, 서버 편집본은
`api.space_draft` 몫이다.

- `GET /views/space-status` — FAB 전체 화면 묶음: 지문 덩이(`blocks` — 등록표
  `scripts/fp_registry.json` 의 `space_status/*`) · 화면 재료(`screen` — 층 목록 두 표 ·
  「설비 찾기」 후보마다 열 층 · 맞춤 · 알림(칸은 FAB 도면 섬 도구 줄 — 후보는 도면 data
  `find`) · 「Space 조건」 카드 · 「Space 도면」 상자 칸 · 반출/이설 한 마디) ·
  `meta`(오늘 · 입력 정체 — 지문 대조).
- `GET /space/floor-states` · `PUT /space/floor-states` — 층 사용 편집표 재료(초안이 있을 때 층을
  여는 확인창 글 `openLost` · 3D 통로 거절 글 `openRefused` 포함)와 저장(버전 대조 · 호기 남은 층
  끄기 확인 · 감사 `data_floor_state_save`).
- `GET /space/draft` · `POST /space/draft/save` · `POST /space/draft/discard` — 저장 안 한 배치
  상자(건수 · 풍선 · 바뀐 호기 · 이름 바꿈)와 「배치 저장」 · 「버리기」.

색 기준 「필요 단축」 을 고른 요청은 화면 묶음에 그 보기 칸(`screen.layer` — 카드 칸 · FAB 요약 ·
추가 호기 표 · 목표 팝업 · 못 칠한 자리)과 층 목록 칸 넷을 싣는다(재료는 `api.space_layer`). 조회
조건 줄(`screen.conditions`)과 상태 알림(`screen.alerts` — 배치 알림 `EQ-13` · `EQ-14` · `EQ-15`,
일정 없는 호기 `EQ-04`, 캔버스 밖 호기 `EQ-18`, 옛 배포 흔적 `SB-19`, 저장 안 한 배치의 겹침
`EQ-17`, 필요 단축 `RS-02` · `EQ-10`)도 지금 화면 머리와 같은 함수로 짓는다. 편집본에 기대는
`EQ-17` 표지는 적용 · 「버리기」 답(`alerts` — `draft_notes`) · 「배치 저장」 답(저장 뒤 범위 —
`saved_notes`)에도 실린다.

**시험 빌드의 가정**(반환 assumptions): 공정 필터 없음 · 샘플 fleet 화면 없음 — 설비 저장본에
호기가 없으면 지금 화면 「샘플 데이터」 끈 모습(카드 값 한 마디 · 본문 「연결 대기」 · FAB 만 저장 ·
버리기 — `api.space_no_fleet`)이고 바닥(`space_editor`)과 같다. 층 사용 편집 초안은 화면이 살아
있어 브라우저가 든다(지금은 위젯 밖 세션 칸).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    import pandas as pd
    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    from capa_simulation.api.space_editor import SpaceContext
    from capa_simulation.services.floor_layout_profile import FloorKey

SCREEN: Final = "space_status"
TITLE: Final = "Space 현황"
# 지금 화면 글(`app_pages/space_status.py` · `components/space_floor_list.py`) — 화면 파일은 import
# 하면 화면을 그려 옮겨 적는다(시험이 AppTest 화면 위젯의 이름 · 풍선과 견준다).
UNIT_SEARCH_LABEL: Final = "설비 찾기"
FAB_BUTTON_LABEL: Final = "FAB 전체"
FAB_BUTTON_HELP: Final = "S.PKG FAB 전체 배치로 돌아갑니다."
BASIS_LABEL: Final = "색 기준"
BASIS_HELP: Final = (
    "도면 상자를 무엇으로 칠할지 고릅니다. 체크한 그룹만 그 색이고 나머지는 "
    "회색입니다. 보관(검정)·지연(빨강)은 체크와 상관없이 칠합니다(필요 단축에서는 "
    "칠하지 않습니다). 「필요 단축」 은 필요 단축 일정과 같은 계산 · 이 화면의 설비 "
    "시나리오 · 오늘 기준으로 Qual 을 당길 호기를 단축 일수 구간 색과 배지로 보입니다 "
    "— "
    "켠 동안 사이드바에 시나리오·조회기간 줄이 섭니다."
)
CAPA_EMPTY: Final = ("투자Capa 값 없음", "숫자로 읽히는 투자Capa 값이 없어 모든 상자가 회색입니다.")
COMPARE_COLUMN: Final = "공식과 다름"
COMPARE_COLUMN_HELP: Final = (
    "이 층에서 나갔거나 들어왔거나 이 층 안에서 옮긴, 공식과 자리가 다른 설비 수입니다(Main 설비로 "
    "묶은 모듈은 합쳐 1대, 이 설비 시나리오에 일정이 없는 호기는 세지 않음)."
)
FLOOR_EDIT_LABEL: Final = "사용 편집"
FLOOR_LIST_LABEL: Final = "층 목록"


# --------------------------------------------------------------------------- 층 목록
def _canvas_text(context: SpaceContext, key: FloorKey) -> str:
    """층 목록 「캔버스」 칸 — 화면 `_canvas_text` 와 같은 꼴."""
    from capa_simulation.services.floor_layout_profile import (
        DEFAULT_CANVAS_HEIGHT,
        DEFAULT_CANVAS_WIDTH,
    )

    width, height = context.floor_canvases.get(key, (DEFAULT_CANVAS_WIDTH, DEFAULT_CANVAS_HEIGHT))
    return f"{width:g} × {height:g}"


def placements(context: SpaceContext) -> tuple[Any, ...]:
    """층마다 배치 · 미배치 · 점유율(`floor_placements` — FAB 블록 · 층 목록이 같은 값)."""
    from capa_simulation.components.space_layout import floor_placements
    from capa_simulation.services.floor_layout_profile import (
        DEFAULT_CANVAS_HEIGHT,
        DEFAULT_CANVAS_WIDTH,
    )

    rows = context.rows

    def canvas_of(key: FloorKey) -> tuple[float, float]:
        return context.floor_canvases.get(key, (DEFAULT_CANVAS_WIDTH, DEFAULT_CANVAS_HEIGHT))

    return floor_placements(rows["counted"], rows["unplaced"], rows["located"], canvas_of)


def floor_tables(
    context: SpaceContext, *, compare: bool, layer_columns: Mapping[FloorKey, Any] | None = None
) -> dict[str, pd.DataFrame]:
    """층 목록 두 표(사용 층 · 비활성 층) — `space_floor_list._table_rows` 와 같은 행 · 칸. 「공식과
    견주기」 를 켜면 두 표에 「공식과 다름」 칸이 붙고, 필요 단축 보기를 그린 동안은 사용 층 표에만
    칸 넷이 그 뒤에 붙는다(`layer_columns` — `layer_table_columns` 의 층 → 칸 → 값)."""
    from capa_simulation.api.space_editor import compare_lock
    from capa_simulation.components.space_floor_layout import floor_unit_differences
    from capa_simulation.components.space_floor_list import (
        FloorListColumn,
        _table_rows,
    )
    from capa_simulation.components.space_floor_list import (
        layer_columns as to_layer_columns,
    )
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN

    placed = placements(context)
    extra: tuple[Any, ...] = ()
    if compare and compare_lock(context, editing=False) is None:
        shown = set(context.rows["space"][EQUIPMENT_ID_COLUMN].dropna().astype(str))
        differences = floor_unit_differences(context.session, shown=shown)
        extra = (
            FloorListColumn(
                COMPARE_COLUMN,
                {placement.key: differences.get(placement.key, 0) for placement in placed},
            ),
        )
    if layer_columns is not None:
        extra = (*extra, *to_layer_columns(layer_columns))

    def text(key: FloorKey) -> str:
        return _canvas_text(context, key)

    return {
        "active": _table_rows(
            placed, text, context.floor_states, inactive=False, extra_columns=extra
        ),
        "inactive": _table_rows(
            placed, text, context.floor_states, inactive=True, extra_columns=extra
        ),
    }


def _column_meta(name: str) -> dict[str, Any]:
    """층 목록 칸 하나의 꼴 · 풍선(`space_floor_list._TABLE_COLUMNS` 과 같은 뜻)."""
    from capa_simulation.api.space_layer import LAYER_COLUMN_HELPS
    from capa_simulation.components import space_floor_list as sfl

    helps = {
        "사용": sfl._USE_HELP,
        "배치대수": sfl._PLACED_HELP,
        "미배치대수": sfl._UNPLACED_HELP,
        "점유율": sfl._OCCUPANCY_HELP,
        COMPARE_COLUMN: COMPARE_COLUMN_HELP,
        **LAYER_COLUMN_HELPS,
    }
    kinds = {
        "사용": "checkbox",
        "배치대수": "number",
        "미배치대수": "number",
        "점유율": "percent",
        COMPARE_COLUMN: "number",
        **dict.fromkeys(LAYER_COLUMN_HELPS, "number"),
    }
    return {"name": name, "kind": kinds.get(name, "text"), "help": helps.get(name)}


def _table_payload(frame: pd.DataFrame) -> dict[str, Any]:
    """표 자료 — 지문 대조 꼴(`{columns: [{name}], rows: [[칸…]]}`)에 화면이 쓰는 칸 꼴 · 층 낱말을
    더한다."""
    from capa_simulation.api.space_draft import plain
    from capa_simulation.services.fab_layout import floor_param

    columns = [str(column) for column in frame.columns]
    return {
        "columns": [_column_meta(name) for name in columns],
        "rows": [[plain(value) for value in row] for row in frame.itertuples(index=False)],
        "floors": [
            floor_param((str(building), str(floor)))
            for building, floor in zip(frame.get("동", []), frame.get("층", []), strict=False)
        ],
    }


# --------------------------------------------------------------------------- 설비 찾기
def search_targets(context: SpaceContext) -> dict[str, Any]:
    """「설비 찾기」 후보(`space_editor.unit_find` — 지금 `_search_targets` 와 같은 표) → 설비명마다
    열 층 · 자리 · 맞출 호기 · 도면에 서지 않은 까닭 한 마디(`_search_miss`). 칸은 FAB 도면 도구 줄
    섬의 것이고(후보는 도면 data `find`), 섬이 고른 이름(`find`)을 화면이 이 표로 연다. 후보의
    자리 · 알림 날은 연 층이 그릴 날이다(`unit_find`)."""
    from capa_simulation.api.space_draft import plain_text
    from capa_simulation.api.space_editor import unit_find
    from capa_simulation.components.literal_markdown import quoted
    from capa_simulation.components.space_layout import (
        SEARCH_EXCLUDED,
        SEARCH_EXITED,
        SEARCH_PLACED,
        SEARCH_UNPLACED,
    )
    from capa_simulation.services.fab_layout import floor_label, floor_param

    search_day, found = unit_find(context)
    day = search_day.isoformat()
    out: dict[str, Any] = {}
    for name, target in found.items():
        message = None
        if target.place != SEARCH_PLACED:
            where = floor_label(target.floor)
            if target.place == SEARCH_UNPLACED:
                why = "미배치(좌표 없음)"
            elif target.place == SEARCH_EXCLUDED:
                why = "레이아웃 제외"
            elif target.place == SEARCH_EXITED:
                why = f"{day}에 반출/이설 마침"
            else:
                why = "도면에 없음"
            tail = (
                f" · 묶음으로 맞춤(Main 설비 {quoted(target.group)})"
                if target.group is not None and target.lead is not None
                else ""
            )
            message = plain_text(f"{quoted(name)} {where} · {why}{tail}")
        out[name] = {
            "floor": floor_param(target.floor),
            "place": target.place,
            "focus": name if target.place == SEARCH_PLACED else target.lead,
            "message": message,
        }
    return out


# --------------------------------------------------------------------------- 조건 카드 · 도면 상자
def card(context: SpaceContext) -> dict[str, Any]:
    """「Space 조건」 카드 — 색 기준 라디오(세 기준) · 그 기준의 그룹 체크(색 견본) · 투자Capa
    값 없음 한 마디 · 새 화면만 세우는 두 기준(`live` — `space_live.card_parts`. 지금 앱과 나누는
    `options` 에는 넣지 않는다). 호기 없는 화면은 값 한 마디 「조회할 호기 없음」 + 풍선만이다
    (`space_no_fleet`)."""
    from capa_simulation.api import space_live, space_no_fleet
    from capa_simulation.services.space_color_basis import (
        COLOR_BASES,
        UNGROUPED_BASES,
        color_basis_groups,
    )

    if context.no_fleet:
        return space_no_fleet.card()
    choice = context.choice
    picked = context.picked_basis or choice.basis
    # 그룹 체크가 없는 기준(배치 편집으로 쉬는 요청의 `choice` 는 공정구분 기본 색이다).
    groups = () if picked in UNGROUPED_BASES else color_basis_groups(choice.basis, choice.capa)
    fills = {style.label: style.fill for style in choice.styles()}
    return {
        "label": BASIS_LABEL,
        "help": BASIS_HELP,
        "options": list(COLOR_BASES),
        "locked": {},
        "value": picked,
        "groups": [
            {"name": group, "on": group in choice.enabled, "fill": fills.get(group)}
            for group in groups
        ],
        "capaEmpty": (
            {"text": CAPA_EMPTY[0], "help": CAPA_EMPTY[1]}
            if picked == "투자Capa" and not groups
            else None
        ),
        "live": space_live.card_parts(context),
    }


def floor_state_lock(context: SpaceContext) -> dict[str, Any]:
    """층 목록 머리 「사용 편집」 토글 — 저장 등급이 아니면 세우지 않고(`visible` 거짓), 공식 설비
    시나리오가 아니면 끈 채 잠근다(풍선이 까닭)."""
    from capa_simulation.api.space_editor import _can_edit_layout, _edit_mode
    from capa_simulation.components import space_floor_list as sfl
    from capa_simulation.equipment_scenario_activation import FLOOR_STATE_LOCK_REASON

    editable = bool(_edit_mode(context).floor_state)
    return {
        "label": FLOOR_EDIT_LABEL,
        "visible": _can_edit_layout(),
        "lock": None if editable else FLOOR_STATE_LOCK_REASON,
        "help": sfl._TOGGLE_HELP,
        # 고칠 수 없게 된 화면(등급 · 가정 설비 시나리오)이 남은 층 사용 초안을 버릴 때의 알림 꼴
        # (지금 `FLOOR_DROPPED_LOCKED` — `{count}` 자리에 버린 층 수).
        "dropped": sfl.FLOOR_DROPPED_LOCKED,
    }


def exited_note(context: SpaceContext) -> dict[str, Any] | None:
    """FAB 아래 「반출/이설 마침 n대 제외」 한 마디(+ 풍선) — 없으면 None."""
    from capa_simulation.components.space_layout import equipment_unit_total
    from capa_simulation.services.equipment_units import format_unit_count

    rows = context.rows
    count = equipment_unit_total(rows["space"].loc[rows["exited"]])
    if count <= 0:
        return None
    return {
        "icon": "logout",
        "text": f"반출/이설 마침 {format_unit_count(count)}대 제외",
        "help": (
            f"기준일 {context.as_of.isoformat()}에 반출/이설(없으면 정지)을 마친 호기는 공간에 "
            "없어 배치·미배치·레이아웃 제외 어디에도 세지 않습니다."
        ),
    }


# --------------------------------------------------------------------------- 지문 덩이
def _widget_row(
    kind: str, label: str, value: object, disabled: bool, help_text: str | None, *options: str
) -> list[str]:
    """위젯 한 줄 — 지문 대조 「widgets」 갈래(`tests/test_fp_screen_capture.py`)와 같은 꼴."""
    return [kind, label, str(value), str(bool(disabled)), help_text or "", *options]


def blocks(
    context: SpaceContext,
    *,
    compare: bool,
    tables: Mapping[str, pd.DataFrame],
    pending: bool,
) -> dict[str, Any]:
    """지문 덩이(등록표 `space_status/*` 의 `api.block`) — 지금 화면이 FAB 전체 첫 회차에 그린 것과
    같은 자리 · 같은 값. 「설비 찾기」 는 「Space 도면」 상자(`box`)가 아니라 FAB 도면 data
    `find`(`fab.viewer`)다(지금 화면이 칸을 도면 도구 줄로 옮김)."""
    from capa_simulation.api import space_editor
    from capa_simulation.services.fab_layout import floor_label
    from capa_simulation.services.floor_state import selectable_floor_keys

    call = space_editor.fab_view(context, compare=compare, pending_save=pending)
    viewer = {k: v for k, v in call.data.items() if k not in {"base", "shell", "gen"}}
    toggles = space_editor._toggles(context, scope="fab", editing=False)
    box: list[list[str]] = [
        _widget_row("button", FAB_BUTTON_LABEL, False, False, FAB_BUTTON_HELP),
        _widget_row(
            "selectbox",
            space_editor.FLOOR_JUMP_LABEL,
            None,
            False,
            None,
            *[floor_label(key) for key in selectable_floor_keys(context.floor_states, keep=None)],
        ),
    ]
    edit = toggles["edit"]
    if edit["visible"]:
        box.append(
            _widget_row(
                "toggle",
                edit["label"],
                False,
                edit["lock"] is not None,
                edit["lock"] or edit["help"],
            )
        )
    for name in ("compare", "arrival"):
        item = toggles[name]
        box.append(
            _widget_row(
                "toggle",
                item["label"],
                False,
                item["lock"] is not None,
                item["lock"] or item["help"],
            )
        )
    made = card(context)
    groups = [
        _widget_row("checkbox", group["name"].replace("~", "\\~"), group["on"], False, None)
        for group in made["groups"]
    ]
    exited = exited_note(context)
    floor_toggle = floor_state_lock(context)
    return {
        "space_status/title": [TITLE],
        "space_status/fab.viewer": viewer,
        "space_status/floors.active": _table_payload(tables["active"]),
        "space_status/floors.inactive": (
            _table_payload(tables["inactive"]) if not tables["inactive"].empty else None
        ),
        "space_status/exited": [f":material/{exited['icon']}: {exited['text']}"] if exited else [],
        "space_status/box": box,
        "space_status/floors.toggle": (
            [
                _widget_row(
                    "toggle",
                    floor_toggle["label"],
                    False,
                    floor_toggle["lock"] is not None,
                    floor_toggle["lock"] or floor_toggle["help"],
                )
            ]
            if floor_toggle["visible"]
            else None
        ),
        # 호기 없는 화면의 카드에는 위젯이 없다(값 한 마디 캡션 — `space_no_fleet.card`).
        "space_status/card": (
            []
            if context.no_fleet
            else [
                _widget_row(
                    "radio", BASIS_LABEL, made["value"], False, BASIS_HELP, *made["options"]
                ),
                *groups,
            ]
        ),
    }


def draft_warnings(context: SpaceContext, draft: Any) -> tuple[Any, tuple[str, ...]]:
    """저장 안 한 배치의 겹침 · 가림과 같은 층을 가리키는 FAB 블록(`EQ-17` 재료) — 화면
    `_pending_layout_warnings` · `duplicate_block_links` 와 같은 규칙. 편집이 없으면 빈 경고,
    편집본을 재지 못하면(설비 마스터 검증 실패 편집) None 이다."""
    from capa_simulation.api.space_no_fleet import fab_only
    from capa_simulation.components.space_floor_layout import effective_floor_layout
    from capa_simulation.services.fab_layout import FLOOR_KEYS, duplicate_block_links
    from capa_simulation.services.simulation_cache import get_space_equipment_status
    from capa_simulation.services.space_layout_edit import LayoutWarnings, layout_warnings

    # 호기 없는 화면은 FAB 대기분만 잰다(지금 `frames=None` — 겹침 없음 · 같은 층 FAB 블록만).
    draft = fab_only(context, draft)
    if draft is None or not draft.has_changes():
        return LayoutWarnings(), ()
    fab = draft.fab
    doubled = tuple(duplicate_block_links(fab.marks)) if fab is not None and fab.marks else ()
    frames = draft.frames
    try:
        status = get_space_equipment_status(frames[1], frames[2], as_of=context.as_of)
    except ValueError:
        return None, doubled
    marks = dict(draft.marks)
    placed = status.loc[status[["X좌표", "Y좌표"]].notna().all(axis=1), ["동", "층"]].dropna()
    floors = {(str(building), str(floor)) for building, floor in placed.itertuples(index=False)}
    stored = {
        key: effective_floor_layout(context.database, key, context.session)[0]
        for key in sorted(floors & set(FLOOR_KEYS))
        if key not in marks
    }
    return layout_warnings(status, {**stored, **marks}), doubled


def state_notes(context: SpaceContext, draft: Any = None) -> list[dict[str, Any]]:
    """지금 화면 머리가 회차마다 내는 상태 알림 — 옛 배포 흔적(`SB-19`) · 일정 없이 엶(`SB-20` —
    지금 화면은 사이드바 설비 시나리오 줄 `render_equipment_scenario_row` 가 낸다) · 배치 알림
    셋(`EQ-13` · `EQ-14` · `EQ-15`) · 일정 없는 호기(`EQ-04`) · 저장된 캔버스 밖 호기(`EQ-18`) ·
    저장 안 한 배치의 겹침(`EQ-17`). 같은 함수를 부르고 표지만 받아 모은다(`alert_capture`). 호기
    없는 화면도 모두 부르되 배치 알림 · 일정 없는 호기 · 캔버스 밖은 빈 재료다(지금
    `using_sample_equipment` 갈래 — 표지 자리 수는 같고 옛 배포 흔적은 그대로 선다)."""
    from capa_simulation.api import alert_capture
    from capa_simulation.components.equipment_scenario_management import report_session_notices
    from capa_simulation.components.equipment_scenario_status import (
        render_legacy_trace_warning,
        report_unscheduled_units,
    )
    from capa_simulation.components.space_floor_layout import (
        floor_layout_differences,
        report_canvas_outside,
        report_layout_notices,
        report_layout_warnings,
        space_layout_notices,
    )
    from capa_simulation.services.simulation_cache import get_floors_outside_canvas

    session = context.session
    snapshot = context.snapshot
    empty = context.no_fleet
    notices = (
        []
        if empty
        else space_layout_notices(session, floor_layout_differences(context.database, session))
    )
    outside = (
        {}
        if empty
        else get_floors_outside_canvas(snapshot.token, snapshot.equipment, context.floor_canvases)
    )
    warnings, doubled = draft_warnings(context, draft)
    with alert_capture.captured(TITLE, SCREEN) as bucket:
        render_legacy_trace_warning(session)
        # 일정 없이 연 세션(`unmerged`)의 상태 알림 — 새 서버 세션은 쌍을 옮긴 알림(`SB-14`)을 싣지
        # 않아(notice 는 일정 없이 엶에만) 이 줄은 `SB-20` 하나다.
        report_session_notices(session)
        report_layout_notices(session, notices)
        report_unscheduled_units(session, [] if empty else sorted(snapshot.unscheduled_units))
        report_canvas_outside(session, outside, context.floor_canvases)
        report_layout_warnings(session, warnings, doubled)
    # 재지 못한 회차(`warnings` None)는 빈 표지라 싣지 않는다 — 앞 회차의 Alarm 줄이 그대로다.
    notes = [dict(note) for note in bucket]
    # 일정 없는 호기를 넣는 길은 새 화면의 단추다 — 가용설비 현황과 같은 글이라야 어느 화면이 먼저
    # 내도 Alarm 줄이 같다.
    from capa_simulation.api.available_equipment_view import unscheduled_note

    for note in notes:
        if note["code"] == "EQ-04" and note.get("active"):
            mine = unscheduled_note(session)
            note.update({name: mine[name] for name in ("short", "full")})
    return notes


def draft_notes(context: SpaceContext, draft: Any) -> list[dict[str, Any]]:
    """적용 답이 싣는 상태 알림 — 저장 안 한 배치의 겹침(`EQ-17`) 표지 하나(켜짐 · 꺼짐). 지금
    화면은 적용 회차가 스스로 `report_layout_warnings` 를 불러 그 표지를 남기므로 적용 바로 뒤
    저장 · 버리기에도 Alarm 줄이 선다. 새 화면은 그 표지를 적용 답에서 받아 화면 묶음 다시 받기
    (저장 답이 먼저 오면 버려진다)에 기대지 않는다. `state_notes` 와 같은 함수 · 같은 재료라 지문이
    같고 뒤 묶음 답의 같은 표지는 껍데기가 거른다. 재지 못한 편집본(검증 실패 · 읽기 실패)은 빈
    목록이다. 「버리기」 답도 그 회차의 표지를 싣는다(버리기 바로 뒤 적용에도 앞 줄이 닫힌다)."""
    from capa_simulation.api import alert_capture
    from capa_simulation.components.space_floor_layout import report_layout_warnings
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS

    try:
        warnings, doubled = draft_warnings(context, draft)
    except BOOTSTRAP_ERRORS:
        # 편집본을 바꾼 뒤 재지 못한 회차(캐시 밖 층 도면 읽기가 다른 프로세스 잠김에 걸림 등) —
        # 받아진 적용 · 버리기 답은 그대로 내고 표지는 싣지 않는다. 꺼진 표지를 실으면 겹침이
        # 남았는데 서 있는 줄이 「해소」 로 닫힌다(`report_layout_warnings` 의 None 갈래 — 앞 줄
        # 그대로).
        return []
    with alert_capture.captured(TITLE, SCREEN) as bucket:
        report_layout_warnings(context.session, warnings, doubled)
    return [dict(note) for note in bucket]


def saved_notes(context: SpaceContext, follow: Mapping[str, str] | None) -> list[dict[str, Any]]:
    """「배치 저장」 답이 싣는 꺼진 겹침 표지(`EQ-17`) — 저장 뒤 이 탭이 읽을 쌍(옮길 쌍 `follow`,
    없으면 요청이 실은 쌍 · 새 세션 기본값)의 범위로 짓는다. 지금 앱은 저장 뒤 회차가 새 리비전
    쌍의 세션으로 그 표지를 내므로 저장 앞 범위의 열린 줄이 「범위 바뀜」 으로 닫히고 그 알림창
    칸이 걷힌다(7차 반박 B4 — 저장 앞 범위로 지으면 「해소」 로 닫히고 칸이 남았다). 저장한
    편집본에는 겹칠 편집이 없어 재지 않는다. 리비전을 만들지 않는 저장(FAB 만)은 범위가 그대로라
    「해소」 다."""
    from capa_simulation.api import alert_capture, equipment_scenarios
    from capa_simulation.components.space_floor_layout import report_layout_warnings
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.services.space_layout_edit import LayoutWarnings

    pair = (
        (str(follow["scenario_id"]), str(follow["schedule_revision_id"]))
        if follow
        else equipment_scenarios.requested_pair()
    )
    try:
        session = equipment_scenarios.open_session(context.database, pair)
    except BOOTSTRAP_ERRORS:
        # 저장은 이미 끝났다 — 저장 뒤 세션을 읽지 못하면(다른 프로세스 잠김 등) 답은 그대로 내고
        # 표지는 싣지 않는다(뒤 화면 묶음이 그 범위의 표지를 낸다 — `draft_notes` 의 재기 실패와
        # 같은 뜻).
        return []
    with alert_capture.captured(TITLE, SCREEN) as bucket:
        report_layout_warnings(session, LayoutWarnings(), ())
    return [dict(note) for note in bucket]


def layer_view(context: SpaceContext, fab: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """색 기준 「필요 단축」 을 고른 요청의 화면 칸 — 카드 칸(전환 · 흐리게 · 기준 달) · 목표 팝업
    재료 · FAB 요약 · 추가 호기 표 · 못 칠한 자리. 보기가 쉬는 요청(배치 편집 중)은 카드 칸과 잠긴
    목표 줄만이다."""
    from capa_simulation.api import space_layer

    if not context.layer_requested:
        return None
    query = context.extras.get("query") or {}
    ask = space_layer.parse(query)
    loaded = space_layer.load(context)
    level = loaded.level if loaded is not None else space_layer.level_of(ask)
    return {
        "card": space_layer.card_parts(context, loaded, ask),
        "level": space_layer.level_field(level, resting=not context.layer_active),
        "summary": fab["summary"] if fab is not None else None,
        "virtuals": fab["virtuals"] if fab is not None else None,
        "stop": space_layer.stop_view(loaded) if loaded is not None else None,
        "resting": not context.layer_active,
        # 배치 편집으로 쉬는 회차의 표지 한 마디(`_render_layer_rest_caption` — FAB 편집에서만
        # 본문에
        # 선다; 층 상세는 편집기 위 캡션이 같은 글을 적는다).
        "restNote": None if context.layer_active else dict(REST_NOTE),
    }


# 층 목록 두 표 내려받기 등급(지금 `grade_ui.toolbar_scope("equipment.export", …)`).
EXPORT_ACTION: Final = "equipment.export"

REST_NOTE: Final = {
    "icon": "pause_circle",
    "text": "필요 단축 보기 쉼",
    "help": "배치 편집 중에는 필요 단축 보기를 쉽니다 — 편집을 끄면 다시 보입니다.",
}


def screen_view(
    context: SpaceContext, *, compare: bool, pending: bool, draft: Any = None
) -> dict[str, Any]:
    """화면 묶음 — 지문 덩이 + 화면 재료(+ 필요 단축 보기 칸 · 조회 조건 줄 · 상태 알림 · 호기 없는
    화면의 본문 머리 「연결 대기」)."""
    from capa_simulation.api import space_layer, space_no_fleet
    from capa_simulation.api.table_csv import offer
    from capa_simulation.components import space_floor_list as sfl

    loaded = space_layer.load(context)
    fab = space_layer.fab_parts(context, loaded) if loaded is not None else None
    tables = floor_tables(
        context, compare=compare, layer_columns=fab["columns"] if fab is not None else None
    )
    targets = search_targets(context)
    made = blocks(context, compare=compare, tables=tables, pending=pending)
    inactive = tables["inactive"]
    query = context.extras.get("query") or {}
    level = (
        (loaded.level if loaded is not None else space_layer.level_of(space_layer.parse(query)))
        if context.layer_requested
        else None
    )
    alerts = state_notes(context, draft) + (list(loaded.notes) if loaded is not None else [])
    if fab is not None:
        # 필요 단축 FAB 요약 한 줄(지문 덩이 — 지금 화면 `render_fab_layer_summary` 의 캡션 글).
        made["space_status/short.summary"] = [
            f":material/{fab['summary']['icon']}: {fab['summary']['text']}"
        ]
    return {
        "blocks": {key: value for key, value in made.items() if value is not None},
        "screen": {
            "floorList": {
                "label": FLOOR_LIST_LABEL,
                "help": f"{sfl._LIST_HELP} {sfl._INACTIVE_HELP}",
                "toggle": floor_state_lock(context),
                # 표 도구 막대 CSV — 지금 st.dataframe 에 넘기는 프레임(`_table_rows` — 칸 원래
                # 값)을 건넨다(`table_csv.offer` — 화면은 그 응답 자리로 서버 CSV 를 받는다).
                # 내려받기는 설비 화면 내려받기 등급(관리자부터)에만 선다(지금
                # `toolbar_scope("equipment.export")` — 등급 밖이면 `csv` 거짓 · 창구 403).
                "active": offer(
                    _table_payload(tables["active"]), tables["active"], action=EXPORT_ACTION
                ),
                "inactive": (
                    offer(_table_payload(inactive), inactive, action=EXPORT_ACTION)
                    if not inactive.empty
                    else None
                ),
                "inactiveLabel": f"비활성 층 {len(inactive)}개" if not inactive.empty else None,
            },
            "search": {"label": UNIT_SEARCH_LABEL, "targets": targets},
            "card": card(context),
            "fabButton": {"label": FAB_BUTTON_LABEL, "help": FAB_BUTTON_HELP},
            "exited": exited_note(context),
            "layer": layer_view(context, fab),
            # 조회 조건 줄은 필요 단축을 고른 요청만 싣는다 — 끈 화면은 시뮬레이션 쪽을 열지 않는다
            # (화면이 줄을 비운다).
            "conditions": (
                space_layer.conditions(context, query, level=level)
                if context.layer_requested
                else None
            ),
            "alerts": alerts,
            # 호기 없는 화면 — 제목(풍선) + 점선 「설비 운영 DB 연결 대기」
            # (지금 `render_pending_source`).
            "noFleet": context.no_fleet,
            "pending": space_no_fleet.pending_source() if context.no_fleet else None,
        },
    }


# --------------------------------------------------------------------------- 층 사용 편집
def floor_state_editor(context: SpaceContext) -> dict[str, Any]:
    """층 사용 편집표 재료 — 30줄(동 · 층 · 사용 · 사유 · 호기 · 배치대수 · 미배치대수), 저장본
    version, 동 머리(사용 · 사용 안 함 · 생산라인 아님), 칸 풍선. 호기는 오늘 기준 층마다 설비 대수
    (`floor_unit_counts` — 끄기 확인의 n)."""
    from capa_simulation.api.space_draft import plain_text
    from capa_simulation.components import space_floor_list as sfl
    from capa_simulation.services.equipment_contract import VALID_BUILDINGS
    from capa_simulation.services.fab_layout import FLOOR_KEYS, floor_param
    from capa_simulation.services.floor_state import (
        ACTIVE_STATE,
        FLOOR_REASON_LABELS,
        FLOOR_REASON_MAX_CHARS,
        floor_unit_counts,
        reason_cell_text,
    )
    from capa_simulation.services.simulation_cache import get_space_equipment_status

    today_status = get_space_equipment_status(
        context.equipment, context.downtime, as_of=context.today
    )
    counts = floor_unit_counts(today_status)
    placed = {placement.key: placement for placement in placements(context)}
    inactive = context.floor_states.inactive
    return {
        "version": context.floor_states.version,
        "rows": [
            {
                "floor": floor_param(key),
                "동": key[0],
                "층": key[1],
                "use": key not in inactive,
                "reason": reason_cell_text(inactive[key]) if key in inactive else None,
                "units": int(counts.get(key, 0)),
                "placed": placed[key].placed if key in placed else 0.0,
                "unplaced": placed[key].unplaced if key in placed else 0.0,
            }
            for key in FLOOR_KEYS
        ],
        "reasonMax": FLOOR_REASON_MAX_CHARS,
        "buildings": list(VALID_BUILDINGS),
        "bulk": [{"value": ACTIVE_STATE, "label": "사용"}]
        + [{"value": code, "label": label} for code, label in FLOOR_REASON_LABELS.items()],
        "help": {
            "save": sfl._SAVE_HELP,
            "use": sfl._USE_HELP,
            # 지금 칸 풍선은 마크다운이라 예시 글의 괄호를 막아 둔다 — 새 칸 머리 풍선은 평문이다.
            "reason": plain_text(sfl._REASON_HELP),
            "units": sfl._UNITS_HELP,
            "placed": sfl._PLACED_HELP,
            "unplaced": sfl._UNPLACED_HELP,
            "confirm": sfl._CONFIRM_HELP,
        },
        # 초안이 있는 동안 FAB 도면에서 층을 열 때의 앱 안 확인창 — 본문은 지금 확인 글의
        # 첫 줄(사라지는 편집)이고 제목이 어느 층인지 말한다.
        "openLost": sfl.FLOOR_OPEN_CONFIRM.partition("\n")[0],
        "openDiscardLabel": sfl.FLOOR_OPEN_DISCARD_LABEL,
        # 3D 통로로 옮기려 할 때 초안을 두고 거절하는 경고 한 줄 — 층 낱말마다
        # (`floor_open_refused`).
        "openRefused": {floor_param(key): floor_open_refused(key) for key in FLOOR_KEYS},
    }


def floor_open_refused(key: FloorKey) -> str:
    """층 사용 초안이 있는데 확인 없이 온 열기의 거절 글(맨 글) — 지금 화면
    `space_floor_list.floor_open_allowed` 가 층 목록 알림 칸에 내는 경고 한 줄과 같은 글이다(그
    함수는 글을 세션 칸에 바로 담아 꺼낼 길이 없어 같은 꼴을 여기서 짓고, 시험이 층마다 그 함수의
    글과 맞댄다)."""
    from capa_simulation.api.space_draft import plain_text
    from capa_simulation.components.literal_markdown import quoted
    from capa_simulation.services.fab_layout import floor_label

    return plain_text(
        f"저장하지 않은 층 사용 편집이 있어 {quoted(floor_label(key))} 층을 열지 않았습니다."
    )


def _floor_draft(raw: object) -> dict[FloorKey, str]:
    """요청의 초안 `{층 낱말: 사유}` → (동, 층) → 사유. 층이 아니면 거절(422)."""
    from capa_simulation.api.space_editor import SpaceRequestError, parse_floor

    if not isinstance(raw, Mapping):
        raise SpaceRequestError(422, "bad_floors", "floors 는 {층 낱말: 사유} 객체입니다.")
    draft: dict[FloorKey, str] = {}
    for word, reason in raw.items():
        key = parse_floor(str(word))
        if reason is None:
            continue
        if not isinstance(reason, str):
            raise SpaceRequestError(422, "bad_reason", "사유는 글입니다.")
        draft[key] = reason
    return draft


def save_floor_states(context: SpaceContext, body: Mapping[str, Any]) -> dict[str, Any]:
    """층 사용 저장 — 지금 `space_floor_list._save` · `_confirm_save` · `_write` 와 같은 차례(등급 →
    사유 검증 → 호기 남은 층 끄기 확인 → 버전 대조 쓰기)."""
    from capa_simulation.api.space_draft import plain_text
    from capa_simulation.api.space_editor import SpaceRequestError, _edit_mode
    from capa_simulation.auth import grades
    from capa_simulation.components import space_floor_list as sfl
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence._sql_helpers import ProfileVersionConflict
    from capa_simulation.persistence.equipment_cache import (
        clear_floor_state_cache,
        get_equipment_repository,
        load_floor_states,
    )
    from capa_simulation.services.fab_layout import floor_label
    from capa_simulation.services.floor_state import FloorStates, prepare_floor_states

    grades.require("equipment.save")
    if not _edit_mode(context).floor_state:
        raise SpaceRequestError(409, "floor_state_locked", floor_state_lock(context)["lock"] or "")
    draft = _floor_draft(body.get("floors"))
    expected = body.get("expectedVersion")
    if not isinstance(expected, int):
        raise SpaceRequestError(422, "bad_version", "expectedVersion 은 정수입니다.")
    database = context.database
    try:
        prepare_floor_states(draft)
    except ValueError as error:
        return {
            "saved": False,
            "kind": "error",
            "message": f"층 사용 설정을 저장하지 못했습니다: {bootstrap_error_message(error)}",
        }
    counts = {floor_label(row_key): int(count) for row_key, count in _unit_counts(context).items()}
    base = (expected, context.floor_states.rows)
    risky = sfl._risky(draft, base, counts, database)
    confirmed = body.get("confirmed")
    shown = (
        tuple((str(item[0]), int(item[1])) for item in confirmed)
        if isinstance(confirmed, Sequence) and not isinstance(confirmed, str)
        else None
    )
    stored_version = context.floor_states.version
    if risky and risky != shown and stored_version == expected:
        return {
            "saved": False,
            "confirm": {
                "floors": [list(item) for item in risky],
                "line": plain_text(sfl._risky_line(risky)),
                "overlays": [plain_text(line) for line in sfl._overlay_lines(database, risky)],
                "help": sfl._CONFIRM_HELP,
            },
        }
    repository = get_equipment_repository(database)
    try:
        stored = repository.save_floor_states(draft, expected_version=expected, source=sfl.SOURCE)
    except ProfileVersionConflict as error:
        clear_floor_state_cache()
        return {
            "saved": False,
            "kind": "warning",
            "message": plain_text(
                f"{bootstrap_error_message(error)} 편집표를 최신 저장본으로 다시 세웠습니다 — 다시 "
                "고친 뒤 저장하세요."
            ),
            "restart": True,
        }
    except BOOTSTRAP_ERRORS as error:
        return {
            "saved": False,
            "kind": "error",
            "message": "층 사용 설정을 저장하지 못했습니다: "
            + bootstrap_error_message(error, database_paths=(Path(database),)),
        }
    if stored is None:
        return {"saved": False, "kind": "info", "message": "바뀐 층이 없습니다."}
    clear_floor_state_cache()
    states: FloorStates = load_floor_states(database)
    return {
        "saved": True,
        "message": plain_text(sfl._saved_message(draft)),
        "version": states.version,
    }


def _unit_counts(context: SpaceContext) -> dict[FloorKey, int]:
    from capa_simulation.services.floor_state import floor_unit_counts
    from capa_simulation.services.simulation_cache import get_space_equipment_status

    return floor_unit_counts(
        get_space_equipment_status(context.equipment, context.downtime, as_of=context.today)
    )


# --------------------------------------------------------------------------- 창구
def _context(request: Request) -> SpaceContext:
    from capa_simulation.api.space_editor import _context_from

    return _context_from(request)


def _answer(handler: Callable[[Request], dict[str, Any]], request: Request) -> JSONResponse:
    from capa_simulation.api.space_editor import _answer as answer

    return answer(handler, request)


def view_route(request: Request) -> JSONResponse:
    """FAB 전체 화면 묶음 — 질의 `asOf` · `basis` · `off` · `compare=1`(· 스위치 판 `today`)."""

    def handle(request: Request) -> dict[str, Any]:
        # 무거운 import 는 처리기 안(데우기 잠금 뒤 — `space_editor._answer`).
        from capa_simulation.api.app import served_meta
        from capa_simulation.api.space_draft import open_draft
        from capa_simulation.api.space_editor import process_condition
        from capa_simulation.api.space_no_fleet import fab_only

        context = _context(request)
        # 호기 없는 화면은 FAB 대기분만 본다(`space_no_fleet.fab_only`).
        draft = fab_only(context, open_draft(context, create=False).draft)
        pending = draft is not None and draft.has_changes()
        made = screen_view(
            context,
            compare=request.query_params.get("compare") == "1",
            pending=pending,
            draft=draft,
        )
        query = request.query_params
        return {
            **made,
            # 조회 조건 패널의 공용 공정 줄(B7 — 화면이 껍데기에 알린다).
            "process": process_condition(
                context,
                shared=tuple(word for word in query.getlist("process") if word),
                origin=query.get("origin") or None,
            ),
            "meta": {
                **served_meta(),
                "today": context.today.isoformat(),
                "asOf": context.as_of.isoformat(),
                "basis": context.choice.basis,
            },
        }

    return _answer(handle, request)


def floor_states_route(request: Request) -> JSONResponse:
    """층 사용 편집표 재료."""

    def handle(request: Request) -> dict[str, Any]:
        return floor_state_editor(_context(request))

    return _answer(handle, request)


async def _body(request: Request) -> Mapping[str, Any]:
    from capa_simulation.api.space_editor import _payload

    return await _payload(request)


async def _write(
    request: Request, work: Callable[[SpaceContext, Mapping[str, Any]], Any]
) -> JSONResponse:
    """쓰기 창구 공통 — 본문 · 문맥 · 등급 거절(403) · 거절 글을 봉투로."""
    from starlette.concurrency import run_in_threadpool

    from capa_simulation.api.app import envelope, refusal
    from capa_simulation.api.space_editor import SpaceRequestError, _warm_imports
    from capa_simulation.api.write_gate import refusal_parts
    from capa_simulation.auth import grades

    def run(body: Mapping[str, Any]) -> Any:
        _warm_imports()
        return work(_context(request), body)

    try:
        body = await _body(request)
        answer = await run_in_threadpool(run, body)
    except SpaceRequestError as error:
        return refusal(error.status, error.code, error.message)
    except grades.REFUSALS as error:
        return refusal(403, *refusal_parts(error))
    return envelope(answer)


async def floor_states_save_route(request: Request) -> JSONResponse:
    """층 사용 저장 — 본문 `{floors: {층 낱말: 사유}, expectedVersion, confirmed?}`."""
    return await _write(request, save_floor_states)


def _summary(context: SpaceContext) -> dict[str, Any]:
    from capa_simulation.api import space_no_fleet
    from capa_simulation.api.space_draft import open_draft, summary
    from capa_simulation.api.space_editor import _edit_mode

    opened = open_draft(context, create=False)
    # 호기 없는 화면은 FAB 대기분만 든 상자다(지금 `frames=None` — `space_no_fleet`).
    draft = space_no_fleet.fab_only(context, opened.draft)
    mode = _edit_mode(context, draft)
    made = summary(context, draft, editable=bool(mode.layout_editable), mode=mode)
    if context.no_fleet:
        made = space_no_fleet.summary(made)
    return {
        **made,
        "rebuilt": opened.note if opened.rebuilt else None,
        "rebuiltShort": opened.short if opened.rebuilt else None,
    }


def draft_route(request: Request) -> JSONResponse:
    """저장 안 한 배치 상자 재료."""
    return _answer(lambda request: _summary(_context(request)), request)


def _save(context: SpaceContext, body: Mapping[str, Any]) -> dict[str, Any]:
    from capa_simulation.api.space_draft import STORE, who

    user, tab = who()
    # 읽고 쓰는 동안 같은 탭의 설비 마스터 op · 적용이 끼지 않게(편집본 하나 — 탭 잠금).
    with STORE.tab_lock(user, tab):
        return _save_locked(context, body)


def _save_locked(context: SpaceContext, body: Mapping[str, Any]) -> dict[str, Any]:
    from capa_simulation.api.space_draft import (
        SaveRefused,
        first_press_refusal,
        open_draft,
        plain_text,
        save,
    )
    from capa_simulation.page_bootstrap import bootstrap_error_message

    opened = open_draft(context, create=False)
    if opened.now and opened.draft is not None and opened.draft.rebuilt_by:
        # 이 누름이 남의 저장을 처음 알아채 편집본을 다시 세웠다(가정 배치는 다시 얹음) — 쓰지 않고
        # 거절한다(`first_press_refusal`). 지금 앱은 같은 누름을 저장소 충돌로 거절하고 다시 연
        # 화면의 알림(EQ-05)을 본 뒤 다시 저장하게 한다(R4 「나중 저장 거절」).
        return {
            "saved": False,
            "message": (
                "저장하지 못했습니다: " + first_press_refusal(opened.draft, opened.draft.rebuilt_by)
            ),
            "rebuilt": opened.note,
            "rebuiltShort": opened.short,
            "summary": _summary(context),
        }
    if context.no_fleet:
        # 호기 없는 화면 — FAB 대기분만 쓴다(설비 마스터 탭의 저장 안 한 편집은 두고 리비전 없음).
        from capa_simulation.api import space_no_fleet

        fab_done = space_no_fleet.save(context, opened.draft)
        if fab_done is None:
            return {
                "saved": False,
                "message": space_no_fleet.NOTHING_TO_SAVE,
                "summary": _summary(context),
            }
        if not fab_done["saved"]:
            return fab_done
        return {**fab_done, "alerts": saved_notes(context, None)}
    if opened.draft is None or not opened.draft.has_changes():
        return {
            "saved": False,
            "message": "저장할 배치 변경이 없습니다.",
            "summary": _summary(context),
        }
    # 같은 탭 설비 마스터 표의 편집(칸 고침 · 다른 두 표 · 이름 바꿈)도 이 편집본에 있어 함께
    # 저장된다(지금 한 버퍼 — 「저장 안 한 배치 변경」 상자의 「설비 마스터 다른 편집 n건」 · 풍선).
    note = body.get("note")
    saved_by = body.get("savedBy")
    try:
        done = save(
            context.database,
            opened.draft,
            note.strip() if isinstance(note, str) else "",
            saved_by.strip() or None if isinstance(saved_by, str) else None,
            basis=context.session.save_basis(),
        )
    except SaveRefused as error:
        refused: dict[str, Any] = {
            "saved": False,
            "message": plain_text(f"저장하지 못했습니다: {error}"),
        }
        if error.equipment_saved:
            # FAB 만 거부되고 설비 쪽은 썼다 — 화면이 쌍을 옮기고 다른 화면을 다시 받게 한다.
            refused["equipmentSaved"] = True
            refused["follow"] = error.follow
        return refused
    except ValueError as error:
        return {
            "saved": False,
            "message": plain_text(f"저장하지 못했습니다: {bootstrap_error_message(error)}"),
        }
    # 쌍을 든 탭이 제 저장으로 낡지 않게 새 일정 리비전으로 옮길 쌍(가용설비 저장과 같은 `follow`).
    # 저장한 편집본에는 겹칠 편집이 없다 — 저장 뒤 회차의 꺼진 겹침 표지(저장 뒤 범위)를 싣는다.
    return {
        "saved": True,
        "message": plain_text(done.message),
        "follow": done.follow,
        "alerts": saved_notes(context, done.follow),
    }


async def draft_save_route(request: Request) -> JSONResponse:
    """「배치 저장」 — 본문 `{note, savedBy}`."""
    return await _write(request, _save)


def _discard(context: SpaceContext, body: Mapping[str, Any]) -> dict[str, Any]:
    """버리기 — `all` · `fab` · `layout`(배치 변경만), 그리고 `layout_latest`(「배치 변경 버리고
    최신 rM 불러오기」 — 지금 `_discard_layout_and_load_latest`). 마지막은 배치 변경만 버린 뒤 남은
    설비 편집이 없을 때만 옮길 쌍(`load`)을 돌려준다 — 화면이 설비 시나리오 활성화 길로 그 쌍을
    싣는다(편집본째 버리는 확인한 불러오기를 부르지 않아 FAB 대기분은 남는다). 남았으면 불러오지
    않고 지금 화면 글로 까닭을 말한다. 답은 남은 편집본의 겹침 표지(`alerts` — `draft_notes`)를
    싣는다(지금 버리기 회차가 내는 표지)."""
    from capa_simulation.api.space_draft import (
        LAYOUT_ONLY_EMPTY,
        LAYOUT_ONLY_LEFT,
        STORE,
        _latest_load,
        discard,
        who,
    )
    from capa_simulation.services.korean_particle import with_object_particle

    scope = body.get("scope")
    if scope not in ("all", "fab", "layout", "layout_latest"):
        from capa_simulation.api.space_editor import SpaceRequestError

        raise SpaceRequestError(
            422, "bad_scope", "scope 는 all · fab · layout · layout_latest 입니다."
        )
    # 호기 없는 화면의 「모두 버리기」 는 FAB 대기분만 버린다(지금 `_discard_space_layout(False)` —
    # 설비 마스터 탭의 저장 안 한 편집은 그대로).
    left = discard(
        context,
        "layout"
        if scope == "layout_latest"
        else "fab"
        if context.no_fleet and scope == "all"
        else str(scope),
    )
    # 버린 회차의 겹침 표지(남은 편집본 — 다 버렸으면 꺼짐). 그 탭 쓰기와 겹치지 않게 탭 잠금 안.
    with STORE.tab_lock(*who()):
        notes = {"alerts": draft_notes(context, left)}
    message = None
    if scope == "layout":
        message = (
            LAYOUT_ONLY_LEFT if left is not None and left.frames_changed() else LAYOUT_ONLY_EMPTY
        )
    if scope != "layout_latest":
        return {"message": message, **notes}
    latest = _latest_load(context)
    revision = f"r{latest['no']}" if latest is not None else "최신"
    # 남은 설비 편집 — 한 편집본의 세 표 · 이름 바꿈과 설비 마스터 표의 못 읽은 칸(지금 한 버퍼).
    remaining = left is not None and (left.frames_changed() or bool(left.overlay))
    if remaining or latest is None:
        return {
            "message": (
                "배치 변경만 버렸습니다 — 설비 마스터의 다른 편집이 남아 있어 최신 "
                f"{with_object_particle(revision)} 불러오지 않았습니다. 사이드바 「최신 {revision} "
                "불러오기」 에서 변경을 버리고 불러오세요."
            ),
            "load": None,
            **notes,
        }
    return {
        **notes,
        "message": None,
        "load": {
            "target": latest["target"],
            "done": (
                f"배치 변경을 버리고 최신 {with_object_particle(revision)} 불러왔습니다 — 배치 "
                "편집을 할 수 있습니다."
            ),
        },
    }


async def draft_discard_route(request: Request) -> JSONResponse:
    """「버리기」 — 본문 `{scope: all | fab | layout | layout_latest}`."""
    return await _write(request, _discard)


def routes() -> list[Route]:
    """`/api/v1` 묶음에 꽂을 경로."""
    from starlette.routing import Route

    return [
        Route("/views/space-status", view_route, methods=["GET"]),
        Route("/space/floor-states", floor_states_route, methods=["GET"]),
        Route("/space/floor-states", floor_states_save_route, methods=["PUT"]),
        Route("/space/draft", draft_route, methods=["GET"]),
        Route("/space/draft/save", draft_save_route, methods=["POST"]),
        Route("/space/draft/discard", draft_discard_route, methods=["POST"]),
    ]


__all__ = [
    "SCREEN",
    "blocks",
    "card",
    "floor_open_refused",
    "floor_state_editor",
    "floor_tables",
    "routes",
    "save_floor_states",
    "screen_view",
    "search_targets",
]
