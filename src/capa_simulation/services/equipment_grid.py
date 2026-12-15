# Purpose: 설비 마스터 표의 칸 정의·행 id·data·출납 반영·차이·되돌리기를 streamlit 없이 낸다.

"""가용설비 현황 「설비 마스터」 탭 표의 streamlit 을 모르는 부분(개편 명세 4~7장).

- **칸 정의**(`GRID_COLUMNS`) — 계약 39칸 차례(`EQUIPMENT_COLUMNS`) 그대로, 칸마다 글
  꼴(`kind`)·저장 갈래(`scope` — 공통·배치·시나리오·상태)·폭·고를 값. 칸 묶음(`COLUMN_SETS`)과 상세
  묶음(`DETAIL_GROUPS`)도 여기 한 곳이다. 브라우저로 가는 자리 번호는 모두 이 차례다.
- **행 id**(`grid_index`) — 저장본 호기는 `s:` + 저장본 설비명(이름을 바꿔도 그대로), 이 세션 새
  호기는 `n:` + 지금 이름이다. 짝은 저장의 호기 키
  규칙(`equipment_scenario.inherited_unit_names`)으로 잇는다 — 둘이 갈리면 표가 「바뀐 칸」 으로
  보인 호기가 저장에서 새 호기가 된다. 같은 이름의 둘째 줄 꼬리는 설비명에 나올 수 없는 글자
  (`DUPLICATE_MARK`)로 붙이고, 저장본 호기인지는 id 글자를 풀지 않고 `GridIndex.saved` 로 가른다.
  저장본 이름이 바뀌면 불러온 목록·상세 id 를 새 id 로 옮긴다 — 자기 저장 뒤는 `save_id_map`, 남의
  저장 뒤는 호기 키로 잇는 `renamed_saved_ids`.
- **칸 글자**(`cell_text`) — 화면 글자이자 견줌 글자. 「바뀐 칸」 은 저장본 글자와 편집본 글자가
  다른 칸이다(형과 상관없다).
- **data**(`grid_data`·`loader_data`·`detail_data`·`changes_data`) — 한 회차의 표
  모양(`GridView`)에서 세 마운트(불러오기·표·오른쪽 칸)의 data 를 낸다. 같은 입력이면 같은 dict 다 —
  같은 JSON 이면 브라우저 ForwardMsg 캐시가 맞는다.
- **출납**(`pending_ops`·`apply_ops`) — 브라우저가 상태 값 `outbox` 로 보낸 「반영되지 않은 조작
  전부」 에서 아직 반영하지 않은 것만 `(at, mount, seq)` 차례로 골라 편집본 세 표에 얹는다. 칸 값은
  저장 정규화와 같은 함수(`equipment_validation.coerce_master_cell`)로 다듬고, 못 다듬은 글은
  편집본에 넣지 않고 칸 초안(`overlay`)에 둔다 — 편집본 세 표는 늘 계약 dtype 이다. 모듈 묶음 한
  줄의 같이 바뀌는 칸(`UNIT_SHARED_COLUMNS`)을 고치면 표 전체의 형제 줄도 같은 값이 되고(칸 ·
  호기 상세 · 붙여넣기 · 값 넣기 — `_write_shared`), 불러오지 않은 형제는 고친 줄 바로 아래에
  끼운다(`GridApplied.inserted`).
- **되돌리기**(`UndoStep`) — 한 조작의 역 patch(칸 자리·옛 값, 뺀 행·넣은 행, 옮긴 행 id). 표의
  조작만 쌓이고 다른 길(Space 적용·작은 편집표 적용)이 편집본을 바꾸면 목록을 비우므로 나중
  것부터(LIFO) 되돌리면 자리가 늘 맞는다. 행 조각을 든 단계를 버릴 때는 그보다 앞 단계도 함께
  버린다(뒤 단계만 남는다). 되돌리는 길은 「저장 전 변경」 의 「한 단계 되돌리기」 하나다.
- **배치 칸**(`scope` 「배치」) — 공식 설비 시나리오에서는 공식 배치(공통 대장), 가정 설비
  시나리오에서는 그 시나리오의 배치 차이로 저장된다(설비 시나리오 2단계 S3 — 어디에 고치나는
  Space 와 같은 판정 `equipment_scenario_activation.space_edit_mode(...).layout`). 그 판정이
  잠금(`"locked"`)이면(`GridContext.layout_lock`) 있던 호기의 배치 일곱 칸은 잠그고, 새 호기는
  자리 없이(동·층·X좌표·Y좌표 잠금 — 있는 묶음에 드는 모듈은 그 묶음의 동·층) 둔다. 이름·묶음·
  배치·행을 바꾼 조작 뒤마다 설비 마스터 탭 제출과 같은
  판정(`equipment_data_workspace.layout_edits(...).apply` — `locked_layout`)으로 맞춘다.

업무 검증은 여기와 `equipment_validation` 이 한다 — 브라우저는 data 가 준 잠금·고를 값·자리 계산만
안다.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from functools import lru_cache
from typing import Any, Final, Literal

import numpy as np
import pandas as pd
from pandas.api.types import is_datetime64_any_dtype, is_float_dtype

from capa_simulation.services import grid_outbox
from capa_simulation.services.equipment_contract import (
    AREA_CODE_COLUMN,
    AREA_CODES,
    ARRIVAL_ACTUAL_COLUMN,
    ARRIVAL_DATE_COLUMN,
    ARRIVAL_STATUS_COLUMN,
    ARRIVAL_STATUSES,
    CONVERSION_RATIO_COLUMN,
    COORDINATE_COLUMNS,
    DATE_COLUMNS,
    EQUIPMENT_COLUMNS,
    EQUIPMENT_ID_COLUMN,
    FLAG_COLUMNS,
    INVESTMENT_CAPA_COLUMN,
    MEMO_COLUMNS,
    PARENT_EQUIPMENT_COLUMN,
    QUAL_ACTUAL_COLUMN,
    QUAL_CONFIRMATION_STATUSES,
    QUAL_DATE_COLUMN,
    QUAL_STATUS_COLUMN,
    RELOCATION_DATE_COLUMN,
    SCENARIO_LAYOUT_COLUMNS,
    SCENARIO_MEMO_COLUMN,
    SCENARIO_SCHEDULE_COLUMNS,
    STOP_DATE_COLUMN,
    STORAGE_FLAG_COLUMN,
    UNIT_CONSISTENT_COLUMNS,
    UNIT_SAVE_CONSISTENT_COLUMNS,
    UNIT_SHARED_COLUMNS,
    USAGE_BASIS_COLUMN,
    VALID_BUILDINGS,
    VALID_FLOORS,
    counts_for_capacity,
)
from capa_simulation.services.equipment_scenario import inherited_unit_names
from capa_simulation.services.equipment_units import GroupWrite, plan_group_writes
from capa_simulation.services.equipment_validation import (
    CellParseError,
    MasterIssue,
    coerce_master_cell,
    equipment_master_issues,
    same_column,
)
from capa_simulation.services.floor_layout_profile import FloorCanvasMap
from capa_simulation.services.frame_contracts import scalar_match_key
from capa_simulation.services.korean_particle import with_object_particle
from capa_simulation.services.layout_overlay import (
    Place,
    assumption_common_places,
    misplaced_rows,
    place_of,
    place_rows,
)
from capa_simulation.services.space_layout_edit import (
    NameChange,
    PendingRenames,
    apply_name_changes,
    check_new_unit_name,
    check_unit_rename,
    compose_unit_renames,
    module_group_rows,
    natural_name_key,
    reserved_names,
    restore_saved_layout,
    saved_layout_drift,
)

Frames = tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]

# ------------------------------------------------------------------ 한계(합성 표본 측정으로 정한다)
# 한 번에 불러오는 호기(개편 명세 13장 D6 — 사용자 R3 「1,000대」). 넘으면 앞 1,000대만 불러온다.
GRID_ROW_LIMIT: Final = 1_000
# 한 번에 붙이는 칸. 넘으면 브라우저가 넣지 않고 메뉴 「엑셀·CSV」 의 「엑셀·CSV로 한꺼번에」 를
# 권한다.
GRID_PASTE_CELLS: Final = 5_000
# 브라우저가 들고 있는 보낼 목록의 칸 상한. 붙여넣기 상한이 먼저 걸린다.
GRID_OUTBOX_CELLS: Final = 10_000
# 되돌리기 단계 수. 통째 단계(엑셀·CSV 「편집본에 넣기」)는 그 앞 단계를 모두 버린다.
UNDO_LIMIT: Final = 40
MOUNT_LIMIT: Final = grid_outbox.MOUNT_LIMIT
pending_ops = grid_outbox.pending_ops
# 「저장 전 변경」 의 고칠 것 줄·호기별 변경 줄 상한.
CHANGE_ERROR_LIMIT: Final = 30
CHANGE_LINE_LIMIT: Final = 300

SAVED_PREFIX: Final = "s:"
NEW_PREFIX: Final = "n:"
# 같은 이름 둘째 줄의 id 꼬리 앞 글자. 설비명 규칙(`space_layout_edit._require_name` — 인쇄 가능한
# 글자만)이 받지 않는 글자라 저장본 이름(예 `WB~01`)과 겹치지 않는다. 그래도 겹치면 번호를 올린다.
DUPLICATE_MARK: Final = "\x1f"

# ------------------------------------------------------------------ 칸 도움말(공통·배치·시나리오)
# 상태 두 칸은 공통이지만 「확정」 은 공식 일정이 확정됐다는 뜻이다(결정 모음 — 칸 머리).
_STATUS_COLUMNS = (ARRIVAL_STATUS_COLUMN, QUAL_STATUS_COLUMN)
COMMON_COLUMN_HELP: Final = "공통 — 모든 설비 시나리오에 같은 값"
STATUS_COLUMN_HELP: Final = "공통 — 공식 일정 기준"
# 배치 일곱 칸(설비 시나리오 2단계 S3 — LY1). 공식 설비 시나리오에서는 공통 대장(공식 배치)에, 가정
# 설비 시나리오에서는 그 시나리오의 배치 차이로 저장된다.
LAYOUT_COLUMN_HELP: Final = (
    "배치 — 공식 설비 시나리오에서는 공식 배치(공통 대장), 가정 시나리오에서는 이 시나리오에만"
    "(공식과 다른 것만 저장)"
)


def scenario_column_help(column: str, scenario_name: str | None) -> str:
    """칸 도움말 첫 마디 — 공통·상태·배치·시나리오 가운데 어느 쪽인지. 옛 RawData 편집표 머리와 새
    표 머리가 같은 글이다."""
    if column in SCENARIO_SCHEDULE_COLUMNS:
        where = f"「{scenario_name}」 에만" if scenario_name else "지금 설비 시나리오에만"
        return f"시나리오 — {where} 저장"
    if column in SCENARIO_LAYOUT_COLUMNS:
        return LAYOUT_COLUMN_HELP
    if column in _STATUS_COLUMNS:
        return STATUS_COLUMN_HELP
    return COMMON_COLUMN_HELP


# ------------------------------------------------------------------ 칸 정의

ColumnKind = Literal["name", "text", "memo", "date", "number", "choice"]
ColumnScope = Literal["common", "layout", "scenario", "status"]
# 칸 폭 갈래(브라우저 CSS `.emg-w-<폭>`) — 시안 2차의 폭 그대로다.
ColumnWidth = Literal["name", "short", "status", "date", "num", "text", "memo"]
# 머리 정렬 표지(브라우저 `// <grid-sort>`) — 칸 꼴과 따로다. 빈 글이면 칸 꼴의 차례이고,
# `capa` 는 글 칸인 투자Capa 의 머리 정렬만 수 차례다(K 천 · M 백만 — Space 색 기준
# `space_color_basis.capa_number` 와 같은 읽기). 다른 글 칸과 조건 값 목록(`_sorted_values`)은
# 글 차례 그대로다.
ColumnSort = Literal["", "capa"]

FLAG_VALUES: Final = ("Y", "N")
_SHORT_TEXT_COLUMNS = frozenset(
    {"공정대분류", "공정구분", INVESTMENT_CAPA_COLUMN, "투자구분", "사용기준", "담당자"}
)
_MEMO_COLUMNS = frozenset(
    {*MEMO_COLUMNS, "반입/Qual 이력", "호기이력", "설비이력", SCENARIO_MEMO_COLUMN}
)
_NUMBER_COLUMNS = frozenset({*COORDINATE_COLUMNS, CONVERSION_RATIO_COLUMN})
_CHOICES: Mapping[str, tuple[tuple[str, ...], bool]] = {
    "동": (VALID_BUILDINGS, True),
    "층": (VALID_FLOORS, True),
    ARRIVAL_STATUS_COLUMN: (tuple(ARRIVAL_STATUSES), True),
    QUAL_STATUS_COLUMN: (tuple(QUAL_CONFIRMATION_STATUSES), True),
    **{column: (FLAG_VALUES, False) for column in FLAG_COLUMNS},
}


@dataclass(frozen=True)
class GridColumn:
    """표 칸 하나. `options`·`blank` 은 고르는 칸(`choice`)만 — 빈 값을 받는 칸만 「(비움)」 이
    있다. `suggest` 는 글 칸의 제안(Area Code)이고 목록 밖 값은 막지 않는다(경고). `sort` 는 머리
    정렬 표지(`ColumnSort`)다."""

    name: str
    kind: ColumnKind
    scope: ColumnScope
    width: ColumnWidth
    options: tuple[str, ...] = ()
    blank: bool = True
    suggest: tuple[str, ...] = ()
    sort: ColumnSort = ""


def _column(name: str) -> GridColumn:
    scope: ColumnScope = (
        "scenario"
        if name in SCENARIO_SCHEDULE_COLUMNS
        else "layout"
        if name in SCENARIO_LAYOUT_COLUMNS
        else "status"
        if name in _STATUS_COLUMNS
        else "common"
    )
    if name == EQUIPMENT_ID_COLUMN:
        return GridColumn(name, "name", scope, "name")
    if name in DATE_COLUMNS:
        return GridColumn(name, "date", scope, "date")
    if name in _NUMBER_COLUMNS:
        return GridColumn(name, "number", scope, "num")
    if name in _CHOICES:
        options, blank = _CHOICES[name]
        width: ColumnWidth = "status" if name in _STATUS_COLUMNS else "short"
        return GridColumn(name, "choice", scope, width, options=options, blank=blank)
    if name == AREA_CODE_COLUMN:
        return GridColumn(name, "text", scope, "short", suggest=AREA_CODES)
    if name in _MEMO_COLUMNS:
        return GridColumn(name, "memo", scope, "memo")
    if name == INVESTMENT_CAPA_COLUMN:
        return GridColumn(name, "text", scope, "short", sort="capa")
    return GridColumn(name, "text", scope, "short" if name in _SHORT_TEXT_COLUMNS else "text")


GRID_COLUMNS: Final[tuple[GridColumn, ...]] = tuple(_column(name) for name in EQUIPMENT_COLUMNS)
COLUMN_INDEX: Final[Mapping[str, int]] = {
    name: index for index, name in enumerate(EQUIPMENT_COLUMNS)
}
NAME_INDEX: Final = COLUMN_INDEX[EQUIPMENT_ID_COLUMN]


@dataclass(frozen=True)
class ColumnSet:
    """칸 묶음 하나(표 위 고르기). 설비명은 늘 맨 왼쪽 고정 칸이라 묶음에 넣지 않는다."""

    key: str
    label: str
    tip: str
    columns: tuple[str, ...]


# 칸 묶음 다섯(개편 명세 4-2). 「전체 39칸」 은 계약(엑셀 양식) 차례다 — 여러 칸 붙여넣기가 양식과
# 맞는다(13장 D10).
COLUMN_SETS: Final[tuple[ColumnSet, ...]] = (
    ColumnSet(
        "basic",
        "기본",
        "공정·위치와 반입·Qual 일정 요약",
        (
            "공정소분류",
            AREA_CODE_COLUMN,
            "Model",
            "동",
            "층",
            ARRIVAL_DATE_COLUMN,
            ARRIVAL_STATUS_COLUMN,
            QUAL_DATE_COLUMN,
            QUAL_STATUS_COLUMN,
            "담당자",
        ),
    ),
    ColumnSet(
        "schedule",
        "일정",
        "일정(시나리오) 여섯 + 실적·상태(공통)",
        (
            ARRIVAL_DATE_COLUMN,
            ARRIVAL_ACTUAL_COLUMN,
            ARRIVAL_STATUS_COLUMN,
            QUAL_DATE_COLUMN,
            QUAL_ACTUAL_COLUMN,
            QUAL_STATUS_COLUMN,
            "제진대일정",
            "물류일정",
            STOP_DATE_COLUMN,
            RELOCATION_DATE_COLUMN,
            SCENARIO_MEMO_COLUMN,
        ),
    ),
    ColumnSet(
        "place",
        "위치",
        "배치 일곱 칸(배치) + 공정·Main 설비·환산비(공통)",
        (
            "공정소분류",
            "동",
            "층",
            "X좌표",
            "Y좌표",
            "Xsize",
            "Ysize",
            "레이아웃표시",
            PARENT_EQUIPMENT_COLUMN,
            CONVERSION_RATIO_COLUMN,
        ),
    ),
    ColumnSet(
        "memo",
        "이력·메모",
        "이력·메모(공통) + 시나리오 메모",
        (
            "공정소분류",
            "담당자",
            "반입/Qual 이력",
            "호기이력",
            "설비이력",
            *MEMO_COLUMNS,
            SCENARIO_MEMO_COLUMN,
        ),
    ),
    ColumnSet(
        "all",
        "전체 39칸",
        "모든 칸 — 엑셀 양식 차례",
        tuple(name for name in EQUIPMENT_COLUMNS if name != EQUIPMENT_ID_COLUMN),
    ),
)


@dataclass(frozen=True)
class DetailGroup:
    """오른쪽 「호기 상세」 의 칸 묶음 하나 — 범위 꼬리표(공통·배치·시나리오)와 한 줄 설명."""

    key: str
    title: str
    scope: Literal["common", "layout", "scenario"]
    note: str
    columns: tuple[str, ...]


# 상세 묶음 다섯(개편 명세 4-6 가). 39칸이 빠짐없이 한 번씩 든다(시험이 본다).
DETAIL_GROUPS: Final[tuple[DetailGroup, ...]] = (
    DetailGroup(
        "info",
        "호기 정보",
        "common",
        "어떤 설비인가",
        (
            EQUIPMENT_ID_COLUMN,
            AREA_CODE_COLUMN,
            "공정대분류",
            "공정소분류",
            "공정구분",
            "Maker",
            "Model",
            "투자Capa",
            "투자구분",
            "사용기준",
            "담당자",
            CONVERSION_RATIO_COLUMN,
            PARENT_EQUIPMENT_COLUMN,
            STORAGE_FLAG_COLUMN,
            "기존설비여부",
        ),
    ),
    DetailGroup(
        "schedule",
        "일정",
        "scenario",
        "시나리오마다 다를 수 있는 날짜 여섯 + 시나리오 메모",
        (
            "제진대일정",
            "물류일정",
            ARRIVAL_DATE_COLUMN,
            QUAL_DATE_COLUMN,
            STOP_DATE_COLUMN,
            RELOCATION_DATE_COLUMN,
            SCENARIO_MEMO_COLUMN,
        ),
    ),
    DetailGroup(
        "actual",
        "실적·상태",
        "common",
        "실제로 끝난 날과 진행 상태 — 상태는 공식 일정 기준",
        (ARRIVAL_ACTUAL_COLUMN, ARRIVAL_STATUS_COLUMN, QUAL_ACTUAL_COLUMN, QUAL_STATUS_COLUMN),
    ),
    DetailGroup(
        "place",
        "위치",
        "layout",
        "가정 시나리오는 그 시나리오에만 — 좌표·크기는 배치 편집기에서",
        ("동", "층", "X좌표", "Y좌표", "Xsize", "Ysize", "레이아웃표시"),
    ),
    DetailGroup(
        "memo",
        "이력·메모",
        "common",
        "",
        ("반입/Qual 이력", "호기이력", "설비이력", *MEMO_COLUMNS),
    ),
)

# ------------------------------------------------------------------ 잠금

# 잠금 갈래 → 칸. 모듈 묶음(Main 설비 모듈 둘 이상)의 좌표·크기, 배치 편집이 잠긴 회차(설비
# 시나리오 2단계 S3 — `space_edit_mode(...).layout == "locked"`)의 있던 호기 배치 일곱
# 칸(`layout`)과 새 호기 자리 넷(`place` — 새 호기는 자리 없이 넣는다), 낡은 세션의 시나리오 일곱
# 칸. 지운 표시 줄은 모든 칸이 잠긴다(`deleted`).
PLACE_LOCK_COLUMNS: Final = ("동", "층", "X좌표", "Y좌표")
LOCK_SETS: Final[Mapping[str, tuple[str, ...]]] = {
    "module": tuple(COORDINATE_COLUMNS),
    "layout": tuple(SCENARIO_LAYOUT_COLUMNS),
    "place": PLACE_LOCK_COLUMNS,
    "stale": tuple(SCENARIO_SCHEDULE_COLUMNS),
}
MODULE_LOCK_REASON: Final = "모듈 묶음 좌표·크기는 Space 배치 편집기에서 고칩니다"
DELETED_LOCK_REASON: Final = "지울 목록에 든 호기입니다 — 되살리면 고칠 수 있습니다"


@dataclass(frozen=True)
class GridContext:
    """한 회차의 표 조건. 글은 화면 쪽(설비 시나리오 세션)이 만들어 넘긴다.

    - `base` — 편집본이 나온 저장본 쌍 토큰 + 씨뿌린 세대. 출납 op 의 `base` 가 다르면 버린다.
    - `stale_lock` — 낡은 세션(또는 일정 없이 엶)이면 시나리오 일곱 칸 잠금 까닭.
    - `delete_lock` — 낡은 세션이면 저장본 호기 지우기 잠금 까닭(`stale_delete_lock`).
    - `layout_lock` — 배치 편집이 잠긴 회차면 그 까닭(설비 시나리오 2단계 S3 — Space 와 같은 판정
      `space_edit_mode(...)` 의 `layout == "locked"` 일 때 `master_tab_lock_reason`). 있던 호기는
      배치 일곱 칸(`layout`), 새 호기는 자리 넷(`place`)이 잠기고, 조작 뒤마다 탭 제출과 같은
      판정으로 자리를 맞춘다(`locked_layout`). 공식(`"official"`)·가정(`"overlay"`) 편집이면 None
      이다 — 배치 칸은 `official` 에 따라 공식 배치 또는 그 가정 시나리오의 배치 차이로 저장된다.
    - `location_options` — 동·층 고를 값(Space 층 사용 상태로 좁힌 것). 없으면 유효 동·층 전부.
    - `floors_by_building` — 동 → 사용 층(`floor_state.floors_by_building`). 있으면 층 칸 정의에
      `optionsBy` 로 실어 표 칸·호기 상세 「위치」·새 호기 초안이 그 줄의 동으로 층 선택지를 좁힌다
      (「C1 + 3F」 처럼 짝만 꺼진 층 — 칸 단위 `location_options` 로는 못 거른다). 지금 값은 남는다.
    - `official_places` — 가정 설비 시나리오 편집 회차(`"overlay"`)의 저장본 설비명 → 공식 일곱
      칸(그 시나리오 배치가 공식과 다른 호기만 — `EquipmentSnapshot.layout_official_places`). 「호기
      상세」 위치 묶음의 「공식: …」 한 줄과 「공식 자리로 되돌리기」(`official` op)가 쓴다(설비
      시나리오 2단계 설계 13-1). 공식·잠긴 회차는 빈 dict 다.
    - `official_cells` — 같은 호기의 공식 일곱 칸 **원래 값**(공통 대장 칸 그대로 — 반올림 없음).
      `official_places` 는 견줄 꼴(`CANVAS_DECIMALS` 반올림)이라 그대로 적으면 공식 좌표 10.25 가
      10.2 로 들어가 모듈 묶음 바둑판이 어긋난다. 「공식 자리로 되돌리기」 는 원래 값이 그 견줄 꼴과
      맞을 때 원래 값을 적고, 없거나 다르면(낡은 세션 등) 견줄 꼴을 적는다.
    - `unscheduled` — 이 시나리오에 일정 행이 없는 저장본 설비명(새 화면만 채운다 — 비면 일정 없음
      표지도 「이 시나리오에 넣기」 도 없다). `include_cells` 는 그 가운데 공식 일정이 있는 호기의
      공식 일곱 칸, `include_downtime` 은 공식 비가동 줄(설비명 밖 다섯 칸)이다 — 「이 시나리오에
      넣기」(`include` op)가 복사한다. 공식에도 일정이 없으면 열쇠가 없다.
    - `floor_canvases`·`today` — 저장 검증과 같은 인자(캔버스 밖·실적 > 오늘). 「새 호기」 칸의
      체크와 `add` op 가 규칙 표를 그 인자로 돌린다(개편 단계 C — 표의 칸 결과는 화면 쪽이 같은
      인자로 낸다).
    """

    base: str
    scenario_name: str | None = None
    official: bool = True
    stale_lock: str | None = None
    delete_lock: str | None = None
    layout_lock: str | None = None
    new_rows_locked: bool = False
    location_options: tuple[tuple[str, ...], tuple[str, ...]] | None = None
    floors_by_building: Mapping[str, tuple[str, ...]] | None = None
    official_places: Mapping[str, Place] = field(default_factory=dict)
    official_cells: Mapping[str, tuple[object, ...]] = field(default_factory=dict)
    unscheduled: frozenset[str] = frozenset()
    include_cells: Mapping[str, tuple[object, ...]] = field(default_factory=dict)
    include_downtime: Mapping[str, tuple[Mapping[str, object], ...]] = field(default_factory=dict)
    floor_canvases: FloorCanvasMap = field(default_factory=dict)
    today: date | None = None

    def lock_reasons(self) -> dict[str, str]:
        reasons = {"module": MODULE_LOCK_REASON, "deleted": DELETED_LOCK_REASON}
        if self.stale_lock:
            reasons["stale"] = self.stale_lock
        if self.layout_lock:
            reasons["layout"] = self.layout_lock
            reasons["place"] = self.layout_lock
        return reasons


# ------------------------------------------------------------------ 칸 글자


def cell_text(value: object) -> str:
    """칸 값의 화면 글자 — 빈 값 `""`, 날짜 `YYYY-MM-DD`, 수는 반올림하지 않은 짧은 꼴(`0.25`·`12`),
    글은 앞뒤 공백을 뗀다. 「바뀐 칸」 견줌도 이 글자끼리다."""
    if value is None or value is pd.NA or value is pd.NaT:
        return ""
    if isinstance(value, pd.Timestamp):
        return "" if pd.isna(value) else value.strftime("%Y-%m-%d")
    if isinstance(value, (datetime, date)):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, np.datetime64):
        return "" if np.isnat(value) else pd.Timestamp(value).strftime("%Y-%m-%d")
    if isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(
        value, (bool, np.bool_)
    ):
        number = float(value)
        if math.isnan(number):
            return ""
        if number == 0:
            return "0"
        return str(np.format_float_positional(number, trim="-"))
    return str(value).strip()


def _text_column(series: pd.Series) -> list[str]:
    """칸 하나를 화면 글자 목록으로 — 칸 형마다 한 번에(3천 줄 × 39칸을 회차마다 본다)."""
    if is_datetime64_any_dtype(series):
        stamped = series.dt.strftime("%Y-%m-%d")
        return ["" if not isinstance(text, str) else text for text in stamped.tolist()]
    return [cell_text(value) for value in series.tolist()]


def text_matrix(master: pd.DataFrame) -> list[list[str]]:
    """설비 마스터를 줄마다 39칸 화면 글자로(계약 차례). 없는 칸은 빈 글자다."""
    columns = [
        _text_column(master[name]) if name in master.columns else [""] * len(master)
        for name in EQUIPMENT_COLUMNS
    ]
    return [list(row) for row in zip(*columns, strict=True)] if columns and len(master) else []


@dataclass(frozen=True, eq=False)
class TextMatrix:
    """`text_matrix` 한 벌과 그 재료 — 그때의 계약 칸 사본(줄 자리 색인). `text_matrix_since` 가
    다음 표와 칸마다 견주어 바뀐 칸만 다시 쓴다."""

    frame: pd.DataFrame
    rows: list[list[str]]


def _contract_columns(master: pd.DataFrame) -> pd.DataFrame:
    """계약 칸 가운데 있는 것만, 줄 자리 색인 사본으로."""
    present = [name for name in EQUIPMENT_COLUMNS if name in master.columns]
    return master.loc[:, present].reset_index(drop=True)


def text_matrix_since(previous: TextMatrix | None, master: pd.DataFrame) -> TextMatrix:
    """`text_matrix(master)` 와 **같은 글자 행렬**을 앞 행렬에서 바뀐 칸만 다시 써서 낸다.

    칸 글자는 칸마다 그 칸 값으로만 정해지므로(`_text_column`), 앞 재료와 칸마다 견주어
    (`equipment_validation.same_column` — 같은 dtype 의 글자 · 실수 · 날짜만 같다고 본다) 바뀐 칸만
    다시 글자로 바꾸고 글자가 달라진 줄만 새 줄로 갈아 끼운다 — 앞 행렬의 줄 목록은 고치지 않는다.
    줄 수 · 칸 목록이 다르면(줄을 넣고 뺌) 통째로 다시 만든다.
    """
    frame = _contract_columns(master)
    if (
        previous is None
        or len(previous.frame) != len(frame)
        or list(previous.frame.columns) != list(frame.columns)
    ):
        return TextMatrix(frame, text_matrix(frame))
    changed = [name for name in frame.columns if not same_column(previous.frame[name], frame[name])]
    if not changed:
        return TextMatrix(frame, previous.rows)
    rows = list(previous.rows)
    fresh: set[int] = set()
    for name in changed:
        index = COLUMN_INDEX[str(name)]
        for position, text in enumerate(_text_column(frame[name])):
            if rows[position][index] == text:
                continue
            if position not in fresh:
                rows[position] = list(rows[position])
                fresh.add(position)
            rows[position][index] = text
    return TextMatrix(frame, rows)


def changed_positions(previous: pd.DataFrame | None, current: pd.DataFrame) -> list[int] | None:
    """두 표(같은 칸 · 줄 자리 색인)에서 값이 바뀐 줄 자리 — 줄 수 · 칸 목록이 다르거나 앞 표가
    없으면 None(통째로 다시 본다). 칸 dtype 이 바뀌어도 None 이다. 빈 값끼리는 같다고 본다."""
    if (
        previous is None
        or len(previous) != len(current)
        or list(previous.columns) != list(current.columns)
    ):
        return None
    changed = np.zeros(len(current), dtype=bool)
    for name in current.columns:
        before, after = previous[name], current[name]
        if same_column(before, after):
            continue
        if before.dtype != after.dtype:
            return None
        same = before.eq(after).fillna(False).to_numpy(dtype=bool)
        both_blank = (before.isna() & after.isna()).to_numpy(dtype=bool)
        changed |= ~(same | both_blank)
    return [int(position) for position in changed.nonzero()[0]]


def _names(master: pd.DataFrame) -> list[str]:
    if EQUIPMENT_ID_COLUMN not in master.columns:
        return [""] * len(master)
    return [cell_text(value) for value in master[EQUIPMENT_ID_COLUMN].tolist()]


# ------------------------------------------------------------------ 행 id


@dataclass(frozen=True)
class GridIndex:
    """편집본 줄 ↔ 행 id.

    - `ids` — 편집본 설비 마스터 줄 차례의 행 id(같은 이름이 둘이면 뒤 줄에 `DUPLICATE_MARK` + 번호
      꼬리 — 그 줄은 저장본 호기를 잇지 않는다).
    - `live` — 행 id → 편집본 줄 자리.
    - `saved` — `s:` 행 id → 저장본 줄 자리(지운 호기 포함). 저장본 호기인지는 이것으로만 가른다 —
      id 글자를 풀지 않는다(저장본 이름에 어떤 글자가 들어도 맞다).
    - `deleted` — 저장본에 있는데 편집본이 잇지 않는 호기(저장본 차례). 지운 표시 줄이다.
    """

    ids: tuple[str, ...]
    live: Mapping[str, int]
    saved: Mapping[str, int]
    deleted: tuple[str, ...]

    def is_new(self, row_id: str) -> bool:
        """편집본에 있고 저장본 호기를 잇지 않는 줄(이 세션 새 호기 · 같은 이름의 둘째 줄)."""
        return row_id in self.live and row_id not in self.saved

    def saved_name(self, row_id: str) -> str | None:
        """저장본 호기 줄(지운 표시 포함)의 저장본 설비명, 그 밖이면 None."""
        return row_id[len(SAVED_PREFIX) :] if row_id in self.saved else None


def grid_index(master: pd.DataFrame, saved: pd.DataFrame, renames: Mapping[str, str]) -> GridIndex:
    """행 id 를 낸다(`renames` 는 저장 안 한 이름 지도 — 지금 이름 → 저장본 이름, 저장이 넘기는 그
    지도 그대로). 저장본 이름을 잇는 줄은 `s:` + 저장본 이름, 나머지는 `n:` + 지금 이름이다."""
    names = _names(master)
    saved_names = _names(saved)
    saved_set = set(saved_names) - {""}
    inherited = inherited_unit_names(names, saved_set, renames)
    used_origins = set(inherited.values())
    bases = [
        SAVED_PREFIX + inherited[name] if name in inherited else NEW_PREFIX + name for name in names
    ]
    # 둘째 줄 꼬리가 어떤 줄의 id·저장본 호기 id 와도 겹치지 않게 — 겹치면 번호를 올린다.
    taken = set(bases) | {SAVED_PREFIX + name for name in saved_set}
    ids: list[str] = []
    seen: dict[str, int] = {}
    for base in bases:
        count = seen.get(base, 0) + 1
        seen[base] = count
        row_id = base
        if count > 1:
            row_id = f"{base}{DUPLICATE_MARK}{count}"
            while row_id in taken:
                count += 1
                row_id = f"{base}{DUPLICATE_MARK}{count}"
            taken.add(row_id)
        ids.append(row_id)
    saved_positions: dict[str, int] = {}
    for position, name in enumerate(saved_names):
        if name:
            saved_positions.setdefault(SAVED_PREFIX + name, position)
    deleted = tuple(
        SAVED_PREFIX + name
        for name in dict.fromkeys(saved_names)
        if name and name not in used_origins
    )
    return GridIndex(
        ids=tuple(ids),
        live={row_id: position for position, row_id in enumerate(ids)},
        saved=saved_positions,
        deleted=deleted,
    )


_SCENARIO_POSITIONS: Final = tuple(COLUMN_INDEX[name] for name in SCENARIO_SCHEDULE_COLUMNS)


def stale_scenario_edit_spots(
    master: pd.DataFrame, saved: pd.DataFrame, renames: Mapping[str, str]
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """저장본 호기에서 고친 시나리오 일곱 칸 — 편집본 줄 차례의 (지금 설비명, 고친 칸 이름들).
    「바뀐 칸」 표지와 같은 견줌이다.

    낡은 세션에서는 이 칸들이 잠기지만 낡기 전에 고친 값은 편집본에 남고, 일정이 바뀐 저장은
    저장소가 늘 거부한다(`EquipmentRevisionConflict`) — 화면이 저장 전에 그 칸(버려질 칸)을 알리는
    재료다. 새 호기·지운 호기는 세지 않는다(새 호기는 낡은 회차에 더할 수 없고 지운 호기는 따로
    막는다)."""
    index = grid_index(master, saved, renames)
    names = _names(master)
    buffer_texts = text_matrix(master.reset_index(drop=True))
    saved_texts = text_matrix(saved.reset_index(drop=True))
    spots: list[tuple[str, tuple[str, ...]]] = []
    for row_id, position in index.live.items():
        saved_position = index.saved.get(row_id)
        if saved_position is None:
            continue
        row, before = buffer_texts[position], saved_texts[saved_position]
        columns = tuple(
            column
            for column, spot in zip(SCENARIO_SCHEDULE_COLUMNS, _SCENARIO_POSITIONS, strict=True)
            if row[spot] != before[spot]
        )
        if columns:
            spots.append((names[position], columns))
    return tuple(spots)


def save_id_map(index: GridIndex, master: pd.DataFrame) -> dict[str, str | None]:
    """지금 행 id → 저장 뒤 행 id(이름 바꾼 호기 `s:옛 → s:새`, 새 호기 `n:X → s:X`, 지운 호기
    None). 저장 직전에 만들어 두고 저장이 성공하면 불러온 목록·상세 id 를 이 지도로 옮긴다(개편 명세
    7-3)."""
    names = _names(master)
    moved: dict[str, str | None] = {
        row_id: SAVED_PREFIX + names[position] for row_id, position in index.live.items()
    }
    moved.update({row_id: None for row_id in index.deleted})
    return moved


def renamed_saved_ids(
    before: Iterable[tuple[str, str]], after: Iterable[tuple[str, str]]
) -> dict[str, str]:
    """남의 저장으로 저장본이 바뀔 때 이름이 바뀐 저장본 호기의 행 id 옮김 지도(`s:옛` → `s:새`).

    `before`·`after` 는 옛·새 저장본의 (설비명, 호기 키) 쌍이고 짝은 호기 키로 잇는다(저장이
    이름 지도로 이은 호기는 키가 그대로다). 이름이 그대로인 호기·없어진 호기(남이 지움 — 회차마다
    거르는 그대로)·새 호기는 싣지 않는다. 행 id 가 저장본 설비명을 담으므로 이것으로 옮기지 않으면
    살아 있는 호기가 불러온 목록·상세에서 빠진다(자기 저장 뒤는 `save_id_map`)."""
    names = {key: name for name, key in after if name and key}
    return {
        SAVED_PREFIX + name: SAVED_PREFIX + names[key]
        for name, key in before
        if name and key in names and names[key] != name
    }


# ------------------------------------------------------------------ 불러온 목록


@dataclass(frozen=True)
class LoadResult:
    """불러오기 한 번의 결과 — 새 목록과 새로 든 수·이미 있던 수·상한으로 버린 수."""

    loaded: tuple[str, ...]
    added: int
    already: int
    cut: int


def load_ids(
    loaded: Sequence[str], ids: Sequence[str], *, limit: int = GRID_ROW_LIMIT
) -> LoadResult:
    """`ids` 를 불러온 목록에 더한다 — 새로 든 호기는 위로(받은 차례), 이미 있던 호기는 그 자리.
    합쳐 `limit` 을 넘으면 넘는 몫(새로 든 쪽의 뒤)을 버린다."""
    present = set(loaded)
    fresh = [row_id for row_id in dict.fromkeys(ids) if row_id not in present]
    already = len(set(ids) & present)
    room = max(limit - len(loaded), 0)
    cut = max(len(fresh) - room, 0)
    taken = fresh[:room]
    return LoadResult(tuple(taken) + tuple(loaded), len(taken), already, cut)


def prune_loaded(loaded: Sequence[str], index: GridIndex) -> tuple[str, ...]:
    """편집본에 없는 id 를 거른다 — 지운 표시 호기는 남긴다."""
    keep = set(index.live) | set(index.deleted)
    return tuple(row_id for row_id in loaded if row_id in keep)


def move_ids(ids: Sequence[str], moved: Mapping[str, str | None]) -> tuple[str, ...]:
    """id 목록을 옮김 지도로 바꾼다(None 이면 뺀다, 겹치면 첫 것만)."""
    result = [moved.get(row_id, row_id) for row_id in ids]
    return tuple(dict.fromkeys(row_id for row_id in result if row_id))


# 행 id 를 싣는 op 칸 — 하나(`id`)와 여럿(`ids`).
_OP_ID_FIELDS: Final = ("id",)
_OP_IDS_FIELDS: Final = ("ids",)


def moved_op(op: Mapping[str, Any], moved: Mapping[str, str | None]) -> dict[str, Any] | None:
    """op 의 행 id 를 `moved`(저장 뒤 id 지도 — `save_id_map`)로 옮긴 사본. 지도에 없는 id 는
    그대로, 지운 호기(None)를 가리키면 None(얹을 줄이 없다)."""
    result = dict(op)
    for name in _OP_ID_FIELDS:
        value = op.get(name)
        if isinstance(value, str) and value in moved:
            target = moved[value]
            if target is None:
                return None
            result[name] = target
    for name in _OP_IDS_FIELDS:
        values = op.get(name)
        if isinstance(values, list):
            targets = [moved.get(item, item) if isinstance(item, str) else item for item in values]
            if any(target is None for target in targets):
                return None
            result[name] = targets
    return result


def all_load_ids(
    master: pd.DataFrame, index: GridIndex, *, limit: int = GRID_ROW_LIMIT
) -> list[str]:
    """「전체 불러오기」 — 살아 있는 호기 모두, 상한을 넘으면 설비명 자연 차례 앞 `limit` 대."""
    names = _names(master)
    ordered = sorted(index.live.items(), key=lambda item: natural_name_key(names[item[1]]))
    return [row_id for row_id, _ in ordered][:limit] if len(ordered) > limit else list(index.live)


def overlay_key(row_id: str, column: str) -> str:
    """칸 초안 열쇠(세션 칸은 dict 라 글자 하나로)."""
    return f"{row_id}\t{column}"


def overlay_parts(key: str) -> tuple[str, str]:
    row_id, _, column = key.partition("\t")
    return row_id, column


def prune_overlay(overlay: Mapping[str, str], index: GridIndex) -> dict[str, str]:
    """편집본에 없는 행의 칸 초안을 걷는다(Space 가 그 호기를 지웠거나 이름을 바꾼 새 호기)."""
    return {key: text for key, text in overlay.items() if overlay_parts(key)[0] in index.live}


# ------------------------------------------------------------------ 한 회차의 표 모양


# 행 id → (편집본 글 줄, 저장본 글 줄, 바뀐 칸 — 자리 → 저장본 글자). 줄은 그 회차 글 행렬의 줄
# 객체 그대로다(같은지는 `is` 로 본다).
ChangedMemo = Mapping[str, tuple[Sequence[str], Sequence[str], Mapping[int, str]]]


@dataclass(frozen=True)
class GridSource:
    """표 모양을 낼 재료. `frames`·`saved` 는 (기존 보유대수, 설비 마스터, 비가동 일정) 이다.

    `issues` 는 편집본 설비 마스터에 규칙 표를 돌린 결과(`equipment_master_issues`, 저장과 같은
    인자), `alerts` 는 설비명 → 일정 확인 갈래 글(「Qual 미확인」 등), `table_errors` 는 표 단위
    오류 줄(기존 보유대수·비가동 일정·예시 행·모듈 묶음 바둑판), `others` 는 「저장 전 변경」 의
    다른 것 한 줄이다. `texts` 는 (편집본, 저장본) 설비 마스터의 `text_matrix` 를 미리 낸 것 —
    화면이 편집본 세대·저장본 토큰 열쇠로 메모해 넘긴다(없으면 여기서 낸다, 개편 명세 8장)."""

    frames: Frames
    saved: Frames
    renames: PendingRenames = field(default_factory=PendingRenames)
    overlay: Mapping[str, str] = field(default_factory=dict)
    issues: Sequence[MasterIssue] = ()
    alerts: Mapping[str, str] = field(default_factory=dict)
    table_errors: Sequence[str] = ()
    others: str = ""
    texts: tuple[Sequence[Sequence[str]], Sequence[Sequence[str]]] | None = None
    # 「이 시나리오에 넣기」 로 넣은 저장본 설비명(`GridState.included`).
    included: frozenset[str] = frozenset()
    # 앞 회차 표 모양의 줄마다 「바뀐 칸」 재료(`GridView.changed_memo`) — 편집본 · 저장본 글 줄이
    # 같은 줄 객체면(`text_matrix_since` 는 안 바뀐 줄을 그대로 둔다) 견주지 않고 그 결과를 쓴다.
    changed_memo: ChangedMemo | None = None


@dataclass(frozen=True)
class RowMarks:
    """한 줄의 표지 — 자리 번호(계약 차례) → 글. 「바뀐 칸」 의 값은 저장본 글자다."""

    changed: dict[int, str] = field(default_factory=dict)
    errors: dict[int, str] = field(default_factory=dict)
    warns: dict[int, str] = field(default_factory=dict)


@dataclass(frozen=True)
class GridView:
    """한 회차의 표 모양 — 세 마운트의 data 가 모두 여기서 나온다."""

    context: GridContext
    index: GridIndex
    values: Mapping[str, list[str]]
    marks: Mapping[str, RowMarks]
    locks: Mapping[str, tuple[str, ...]]
    tags: Mapping[str, str]
    names: Mapping[str, str]
    alerts: Mapping[str, str]
    errors: tuple[tuple[str | None, str, str, str], ...]
    downtime: pd.DataFrame
    source: GridSource
    # 일정 없음 줄의 표지 — 행 id → `SCHEDULE_NONE` · `SCHEDULE_INCLUDED`(`_schedule_marks`).
    schedules: Mapping[str, str] = field(default_factory=dict)
    # 다음 회차 `GridSource.changed_memo` 로 넘길 이 회차의 줄마다 「바뀐 칸」 재료.
    changed_memo: ChangedMemo = field(default_factory=dict)

    @property
    def live_count(self) -> int:
        return len(self.index.live)


def _overlay_error(column: str, text: str, current_name: str, source: GridSource) -> str:
    """칸 초안의 오류 글 — 다듬기 오류 문구, 설비명은 이름 규칙 문구."""
    if column == EQUIPMENT_ID_COLUMN:
        master, downtime = source.frames[1], source.frames[2]
        reserved = reserved_names(source.saved[1], master, downtime, source.renames)
        message = check_unit_rename(current_name, text, master=master, reserved=reserved)
        return message or "설비명을 다시 확인합니다"
    parsed = coerce_master_cell(column, text)
    return parsed.message if isinstance(parsed, CellParseError) else "값을 다시 확인합니다"


# 일정 없음 줄의 표지 — 저장해도 이 시나리오에 들지 않는 줄, 넣기로 한 줄.
SCHEDULE_NONE: Final = "none"
SCHEDULE_INCLUDED: Final = "included"


def _schedule_marks(
    source: GridSource, context: GridContext, index: GridIndex, values: Mapping[str, Sequence[str]]
) -> dict[str, str]:
    """이 시나리오에 일정이 없는 살아 있는 줄의 표지. 일정 칸에 값을 적었거나 비가동이 있는 줄은
    저장하면 스스로 들어가므로(`select_schedule_rows`) 표지가 없다 — 바뀐 칸이 이미 보인다."""
    if not context.unscheduled:
        return {}
    downtime = source.frames[2]
    held = (
        {cell_text(name) for name in downtime[EQUIPMENT_ID_COLUMN].tolist()}
        if EQUIPMENT_ID_COLUMN in downtime.columns
        else set()
    )
    marks: dict[str, str] = {}
    for row_id in index.live:
        saved = index.saved_name(row_id)
        if saved not in context.unscheduled:
            continue
        row = values[row_id]
        if saved in source.included:
            marks[row_id] = SCHEDULE_INCLUDED
        elif row[NAME_INDEX] not in held and not any(row[spot] for spot in _SCENARIO_POSITIONS):
            marks[row_id] = SCHEDULE_NONE
    return marks


def build_grid_view(source: GridSource, context: GridContext) -> GridView:
    """표 모양을 한 번에 낸다 — 편집본·저장본 글자, 줄마다 바뀐·오류·경고 표지와 잠금, 고칠 것
    목록. 「바뀐 칸」 은 앞 회차 재료(`source.changed_memo`)에서 두 글 줄이 그대로인 줄은 견주지
    않고 그 결과를 쓴다(바뀐 줄만 다시 견준다 — 처음부터 견준 것과 같다)."""
    master = source.frames[1].reset_index(drop=True)
    saved = source.saved[1].reset_index(drop=True)
    index = grid_index(master, saved, source.renames.units)
    buffer_texts, saved_texts = (
        source.texts if source.texts is not None else (text_matrix(master), text_matrix(saved))
    )
    values: dict[str, list[str]] = {}
    marks: dict[str, RowMarks] = {}
    names: dict[str, str] = {}
    tags: dict[str, str] = {}
    prior = source.changed_memo or {}
    memo: dict[str, tuple[Sequence[str], Sequence[str], Mapping[int, str]]] = {}
    for row_id, position in index.live.items():
        row = buffer_texts[position]
        values[row_id] = list(row)
        names[row_id] = row[NAME_INDEX]
        changed: dict[int, str] = {}
        saved_position = index.saved.get(row_id)
        if saved_position is not None:
            before = saved_texts[saved_position]
            kept = prior.get(row_id)
            if kept is not None and kept[0] is row and kept[1] is before:
                changed = dict(kept[2])
            else:
                changed = {j: before[j] for j in range(len(row)) if row[j] != before[j]}
            memo[row_id] = (row, before, dict(changed))
        else:
            tags[row_id] = "new"
        marks[row_id] = RowMarks(changed=changed)
    for row_id in index.deleted:
        position = index.saved[row_id]
        values[row_id] = list(saved_texts[position])
        names[row_id] = saved_texts[position][NAME_INDEX]
        tags[row_id] = "deleted"
        marks[row_id] = RowMarks()
    errors: list[tuple[str | None, str, str, str]] = []
    drafts = {
        overlay_parts(key): text
        for key, text in prune_overlay(source.overlay, index).items()
        if overlay_parts(key)[1] in COLUMN_INDEX
    }
    for issue in source.issues:
        if issue.position >= len(index.ids):
            continue
        row_id = index.ids[issue.position]
        spot = COLUMN_INDEX.get(issue.column)
        # 칸 초안이 있는 칸은 초안 글이 보인다 — 편집본 옛 값으로 낸 규칙 결과는 그 칸에
        # 싣지 않는다.
        if spot is None or (row_id, issue.column) in drafts:
            continue
        target = marks[row_id].errors if issue.blocking else marks[row_id].warns
        target.setdefault(spot, issue.message)
        if issue.blocking:
            errors.append((row_id, names[row_id], issue.column, issue.message))
    for (row_id, column), text in drafts.items():
        position = COLUMN_INDEX[column]
        message = _overlay_error(column, text, values[row_id][NAME_INDEX], source)
        values[row_id][position] = text
        marks[row_id].errors[position] = message
        marks[row_id].changed.pop(position, None)
        errors.append((row_id, names[row_id], column, message))
    errors.extend((None, "", "", line) for line in source.table_errors)
    locks = row_lock_kinds(context, index, master)
    return GridView(
        context=context,
        index=index,
        values=values,
        marks=marks,
        locks=locks,
        tags=tags,
        names=names,
        alerts={
            row_id: source.alerts[name] for row_id, name in names.items() if name in source.alerts
        },
        errors=tuple(errors),
        downtime=source.frames[2],
        source=source,
        schedules=_schedule_marks(source, context, index, values),
        changed_memo=memo,
    )


def _lock_kinds_at(
    context: GridContext, index: GridIndex, row_id: str, modules: Sequence[bool]
) -> tuple[str, ...]:
    """줄 하나의 잠금 갈래(`LOCK_SETS` 열쇠) — 낡은 세션 `stale`, 배치 편집이 잠긴 회차의 있던 호기
    `layout` · 새 호기 `place`, 모듈 묶음 `module` 차례다. 지운 표시 줄(`deleted`)은 표 모양이 따로
    본다(`lock_of`)."""
    kinds: list[str] = []
    if context.stale_lock:
        kinds.append("stale")
    if context.layout_lock:
        kinds.append(_layout_kind(index, row_id))
    position = index.live[row_id]
    if modules and modules[position]:
        kinds.append("module")
    return tuple(kinds)


def row_lock_kinds(
    context: GridContext, index: GridIndex, master: pd.DataFrame
) -> dict[str, tuple[str, ...]]:
    """편집본 줄마다의 잠금 갈래(잠금이 있는 줄만) — 표 모양(`build_grid_view`)·출납의 칸 잠금
    (`_locked`)·Space 「호기 정보」 창(`space_sheet_edit`)이 같이 쓰는 **잠금 판정 한 벌**이다.
    `master` 는 `index` 를 낸 편집본 설비 마스터다(줄 자리가 `index.live` 와 맞는다)."""
    modules = _module_flags(master.reset_index(drop=True))
    locks: dict[str, tuple[str, ...]] = {}
    for row_id in index.live:
        kinds = _lock_kinds_at(context, index, row_id, modules)
        if kinds:
            locks[row_id] = kinds
    return locks


def lock_of(view: GridView, row_id: str, column: str) -> str | None:
    """그 칸의 잠금 갈래(없으면 None). 지운 표시 줄은 모든 칸이 `deleted` 다."""
    if view.tags.get(row_id) == "deleted":
        return "deleted"
    for kind in view.locks.get(row_id, ()):
        if column in LOCK_SETS[kind]:
            return kind
    return None


# ------------------------------------------------------------------ data


def _sparse(marks: Mapping[int, str]) -> dict[str, str]:
    return {str(position): text for position, text in sorted(marks.items())}


def columns_payload(context: GridContext) -> list[dict[str, Any]]:
    """39칸 정의(계약 차례). 머리 풍선은 공통·시나리오 갈래 글 + 「· 눌러서 정렬」 이다."""
    buildings, floors = context.location_options or (VALID_BUILDINGS, VALID_FLOORS)
    result: list[dict[str, Any]] = []
    for column in GRID_COLUMNS:
        options = column.options
        if column.name == "동":
            options = tuple(buildings)
        elif column.name == "층":
            options = tuple(floors)
        item: dict[str, Any] = {
            "name": column.name,
            "kind": column.kind,
            "scope": column.scope,
            "width": column.width,
            "help": scenario_column_help(column.name, context.scenario_name),
        }
        if column.kind == "choice":
            item["options"] = list(options)
            item["blank"] = column.blank
        if column.name == "층" and context.floors_by_building is not None:
            # 짝 단위 거름 — JS `choiceOptions` 가 그 줄의 동으로 칸 단위 선택지를 좁힌다.
            item["optionsBy"] = {
                "동": {
                    building: list(floors)
                    for building, floors in context.floors_by_building.items()
                }
            }
        if column.suggest:
            item["suggest"] = list(column.suggest)
        if column.sort:
            item["sort"] = column.sort
        result.append(item)
    return result


def column_sets_payload() -> list[list[Any]]:
    """칸 묶음 다섯 — [열쇠, 이름, 풍선, 자리 번호들]."""
    return [
        [item.key, item.label, item.tip, [COLUMN_INDEX[name] for name in item.columns]]
        for item in COLUMN_SETS
    ]


def detail_groups_payload() -> list[list[Any]]:
    """상세 묶음 다섯 — [열쇠, 이름, 범위, 설명, 자리 번호들]."""
    return [
        [group.key, group.title, group.scope, group.note, [COLUMN_INDEX[c] for c in group.columns]]
        for group in DETAIL_GROUPS
    ]


def lock_sets_payload() -> dict[str, list[int]]:
    return {kind: [COLUMN_INDEX[c] for c in columns] for kind, columns in LOCK_SETS.items()}


def shared_columns_payload() -> list[int]:
    """모듈 묶음에서 같이 바뀌는 칸(`UNIT_SHARED_COLUMNS`)의 자리 번호 — 「호기 상세」 가 그 칸
    이름 곁에 「묶음」 표지를 단다(브라우저에 칸 이름을 박지 않는다)."""
    return [COLUMN_INDEX[name] for name in UNIT_SHARED_COLUMNS]


def view_token(ids: Sequence[str]) -> str:
    """불러온 목록(차례 포함)의 지문 — 바뀌면 브라우저가 고름·기준 줄·스크롤을 처음으로 돌린다
    (`moved` · `inserted` 로만 바뀐 회차는 지킨다 — 브라우저 `keptView`)."""
    return hashlib.sha1("\n".join(ids).encode("utf-8")).hexdigest()[:16]


def _row_payload(view: GridView, row_id: str) -> dict[str, Any]:
    marks = view.marks[row_id]
    row: dict[str, Any] = {"id": row_id, "values": view.values[row_id]}
    tag = view.tags.get(row_id)
    if tag:
        row["tag"] = tag
    if marks.changed:
        row["changed"] = _sparse(marks.changed)
    if marks.errors:
        row["errors"] = _sparse(marks.errors)
    if marks.warns:
        row["warns"] = _sparse(marks.warns)
    locks = view.locks.get(row_id)
    if locks and tag != "deleted":
        row["locks"] = list(locks)
    alert = view.alerts.get(row_id)
    if alert:
        row["alert"] = alert
    schedule = view.schedules.get(row_id)
    if schedule:
        row["schedule"] = schedule
    return row


def _scenario_payload(context: GridContext) -> dict[str, Any]:
    return {"name": context.scenario_name or "", "official": context.official}


def toast_payload(toast: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """오른쪽 칸 자리 거부 한 줄(`{"id", "text"}` — 「호기 추가」 막힘 · 가져오기 「찾지
    못했습니다」)을 data 로. 동작 결과는 알림창으로 가고 표 · 「저장 전 변경」 마운트에는 이 칸이
    없다."""
    return dict(toast) if toast else None


def grid_data(
    view: GridView,
    loaded: Sequence[str],
    *,
    ack: Mapping[str, Any] | None = None,
    moved: Mapping[str, str] | None = None,
    inserted: Sequence[str] = (),
    open_id: str | None = None,
) -> dict[str, Any]:
    """표 마운트(`grid`)의 data(팔레트는 화면 쪽이 더한다). 줄은 불러온 목록 차례이고 편집본에 없는
    id 는 거른다. `open_id` 는 오른쪽 「호기 상세」 에 연 행 id(그 줄에 띠)다. `moved` ·
    `inserted` 는 앞 출납이 바꾼 행 id · 끼운 형제 줄(`GridApplied`)이다 — 그 회차 하나에만 실어
    목록 지문이 그것으로만 바뀌었으면 브라우저가 고름 · 스크롤을 지킨다."""
    rows = [_row_payload(view, row_id) for row_id in loaded if row_id in view.values]
    return {
        "mode": "grid",
        "base": view.context.base,
        "ack": dict(ack or {}),
        "scenario": _scenario_payload(view.context),
        "view": view_token([row["id"] for row in rows]),
        "columns": columns_payload(view.context),
        "colSets": column_sets_payload(),
        "lockSets": lock_sets_payload(),
        "lockReasons": view.context.lock_reasons(),
        "rows": rows,
        "counts": {"loaded": len(rows), "total": view.live_count, "limit": GRID_ROW_LIMIT},
        "newRowsLocked": view.context.new_rows_locked,
        "deleteLock": view.context.delete_lock,
        "limits": {"pasteCells": GRID_PASTE_CELLS, "outboxCells": GRID_OUTBOX_CELLS},
        "moved": dict(moved or {}),
        "inserted": [row_id for row_id in inserted if row_id in view.values],
        "open": open_id if open_id is not None and open_id in view.values else None,
    }


# 표 마운트 data 가운데 회차마다 바뀌는 작은 칸 — feed 로 간다(`split_grid_data`). 나머지(칸 정의 ·
# 잠금 · 불러온 줄과 그 글)는 껍데기다.
GRID_FEED_FIELDS: Final = ("ack", "counts", "moved", "inserted", "open", "clean")
# feed 에 실을 바뀐 줄 수 상한 — 넘으면 껍데기를 새로 짓는다(feed 가 껍데기만큼 커지지 않게).
GRID_PATCH_LIMIT: Final = 200


def shell_token(shell: Mapping[str, Any]) -> str:
    """껍데기 지문 — 같은 내용이면 같은 글이다(정렬한 JSON 의 해시). feed 가 제 껍데기를 가른다."""
    text = json.dumps(shell, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def split_grid_data(
    data: Mapping[str, Any], previous: Mapping[str, Any] | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    """표 마운트 data(`grid_data` + 화면 쪽 칸)를 (껍데기, feed) 로 가른다.

    껍데기는 칸 정의 · 잠금 · 불러온 줄(그 글 · 표지)이고, feed 는 회차마다 바뀌는 작은 칸
    (`GRID_FEED_FIELDS`)과 **껍데기 뒤 바뀐 줄**(`rows` — 행 id → 줄)이다. 앞 껍데기(`previous`)의
    줄 밖 칸이 같고 불러온 줄의 id · 차례가 같으면 그 껍데기를 그대로 돌려준다 — 같은 dict 라
    브라우저가 해시 참조로 받는다(칸 하나를 고친 회차는 feed 만 간다). 바뀐 줄이
    `GRID_PATCH_LIMIT` 를 넘거나 줄 밖 칸 · 목록이 바뀌면 껍데기를 새로 짓는다(그때 feed 의 줄은
    비었다). 둘을 다시 이은 것(`join_grid_data`)은 `data` 와 같다."""
    rows = list(data.get("rows") or [])
    rest = {key: value for key, value in data.items() if key not in (*GRID_FEED_FIELDS, "rows")}
    patches: dict[str, Any] = {}
    shell: dict[str, Any] | None = None
    if previous is not None and _same_frame(previous, rest, rows):
        kept = {row["id"]: row for row in previous["rows"]}
        patches = {row["id"]: row for row in rows if row != kept[row["id"]]}
        if len(patches) <= GRID_PATCH_LIMIT:
            shell = dict(previous)
        else:
            patches = {}
    if shell is None:
        fresh = {**rest, "rows": rows}
        shell = {**fresh, "shell": shell_token(fresh)}
    feed: dict[str, Any] = {"shell": shell["shell"], "rows": patches}
    feed.update({key: data[key] for key in GRID_FEED_FIELDS if key in data})
    return shell, feed


def _same_frame(previous: Mapping[str, Any], rest: Mapping[str, Any], rows: Sequence[Any]) -> bool:
    """앞 껍데기의 줄 밖 칸이 지금 것과 같고 줄 id 차례가 같은가."""
    kept = previous.get("rows")
    if not isinstance(kept, list) or not isinstance(previous.get("shell"), str):
        return False
    if {key: value for key, value in previous.items() if key not in ("rows", "shell")} != rest:
        return False
    return [row.get("id") for row in kept] == [row.get("id") for row in rows]


def join_grid_data(shell: Mapping[str, Any], feed: Mapping[str, Any]) -> dict[str, Any]:
    """껍데기 + feed → 표 마운트 data(`split_grid_data` 의 거꾸로 — 브라우저 `joinGridData` 와 같은
    꼴). feed 가 다른 껍데기의 것이면 껍데기만."""
    joined = {key: value for key, value in shell.items() if key != "shell"}
    if feed.get("shell") != shell.get("shell"):
        return joined
    patches = feed.get("rows") or {}
    joined["rows"] = [patches.get(row["id"], row) for row in shell.get("rows") or []]
    joined.update({key: feed[key] for key in GRID_FEED_FIELDS if key in feed})
    return joined


# 불러오기 「조건별」 칸(사용자 R1 — 옛 RawData 표 보기 거르기 13칸).
CONDITION_COLUMNS: Final = (
    "공정소분류",
    "공정구분",
    "투자구분",
    "공정대분류",
    "동",
    "층",
    AREA_CODE_COLUMN,
    ARRIVAL_STATUS_COLUMN,
    QUAL_STATUS_COLUMN,
    STORAGE_FLAG_COLUMN,
    "기존설비여부",
    "레이아웃표시",
    PARENT_EQUIPMENT_COLUMN,
)
BLANK_LABEL: Final = "(빈칸)"


def _sorted_values(values: Iterable[str]) -> list[str]:
    """빈 값은 맨 끝, 나머지는 설비명과 같은 자연 차례."""
    seen = set(values)
    present = sorted((value for value in seen if value), key=natural_name_key)
    return present + ([""] if "" in seen else [])


# 조건 칸 값 번호를 글자로 싣는 64자(번호 하나 = 칸마다 정한 자리 수의 글자). 3천 대 × 13칸을 수
# 배열로 실으면 수백 KB 라, 칸마다 이은 글자 하나로 싣는다(JS `decodeCodes` 가 같은 표로 푼다).
CODE_ALPHABET: Final = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"


def code_width(count: int) -> int:
    """값 `count` 개를 번호로 적는 글자 수."""
    width = 1
    while len(CODE_ALPHABET) ** width < max(count, 1):
        width += 1
    return width


def encode_codes(codes: Sequence[int], width: int) -> str:
    """값 번호 목록을 고정 폭 글자로 잇는다(높은 자리 먼저)."""
    base = len(CODE_ALPHABET)
    chunks: list[str] = []
    for code in codes:
        digits = []
        for _ in range(width):
            code, digit = divmod(code, base)
            digits.append(CODE_ALPHABET[digit])
        chunks.append("".join(reversed(digits)))
    return "".join(chunks)


def loader_data(
    view: GridView,
    loaded: Sequence[str],
    *,
    missing: Sequence[str] = (),
    alert_ids: Sequence[str] = (),
    first_data: bool = False,
    new_enabled: bool = False,
    dialog_closed: int = 0,
    dialog_from_menu: bool = False,
    menu_key: str = "",
) -> dict[str, Any]:
    """불러오기 마운트(`loader`)의 data. `new_enabled` 면 저장된 데이터가 없는 첫 화면에 「+ 새
    호기」 단추가 선다(개편 단계 C — 누르면 오른쪽 칸 「새 호기」, 낡은 세션이면 꺼진다). 살아 있는
    호기 전부(편집본 차례)의 설비명과 조건 칸 값을 싣는다 — 이름·조건 칸이 바뀔 때만 바뀌어, 다른
    칸만 고친 회차에는 같은 메시지다. `dialog_closed` 는 「엑셀·CSV로 한꺼번에」 팝업이 닫힌 수다 —
    바뀐 회차에 첫 화면 단추나 메뉴로 연 팝업이면 초점을 연 자리로 돌린다(`dialogClosed`).
    `dialog_from_menu` 는 그 팝업을 메뉴 「엑셀·CSV」 안 단추로 열었는가, `menu_key`
    는 메뉴 칸의 key 다(메뉴는 표 컴포넌트 밖이라 브라우저가 이 key 로 찾는다).

    - `names` — 설비명. 행 id 는 `s:` + 설비명이 아닌 자리만 `ids`(자리 → id)에 싣는다(새 호기·이름
      바꾼 호기).
    - `conditions` — 조건 칸(`CONDITION_COLUMNS`, 공정소분류·동·층 포함)의 값 목록(빈 값 `""` 은 맨
      끝)과 칸마다 줄 차례로 이은 값 번호 글자(`CODE_ALPHABET`, 폭 `widths`). 공정·동층 제안과
      「조건별」(사용자 R1)이 이것을 쓴다.
    - `processes` — 공정소분류와 대수(자연 차례, 「(빈칸)」 맨 끝).
    - `loaded` 는 표에 든 행 id 전부(지울 목록에 든 호기도 표에 남는다 — 개편 명세 4-5)이고,
      `loadedCount` 는 그 가운데 살아 있는 호기 수다 — 「불러온 호기 n대 / 전체 N대」 는 둘 다 살아
      있는 호기로 센다(`total` 은 `live_count`). 지운 호기를 불러온 수에 세면 「21대 / 전체 20대」
      처럼 불러온 수가 전체를 넘었다(E2E).
    """
    live = list(view.index.live)
    names = [view.names[row_id] for row_id in live]
    ids = {
        str(position): row_id
        for position, row_id in enumerate(live)
        if row_id != SAVED_PREFIX + names[position]
    }
    values: list[list[str]] = []
    codes: list[str] = []
    widths: list[int] = []
    for column in CONDITION_COLUMNS:
        position = COLUMN_INDEX[column]
        cells = [view.values[row_id][position] for row_id in live]
        ordered = _sorted_values(cells)
        lookup = {value: number for number, value in enumerate(ordered)}
        width = code_width(len(ordered))
        values.append(ordered)
        widths.append(width)
        codes.append(encode_codes([lookup[cell] for cell in cells], width))
    counts: dict[str, int] = {}
    for cell in (view.values[row_id][COLUMN_INDEX["공정소분류"]] for row_id in live):
        counts[cell] = counts.get(cell, 0) + 1
    processes = [[label or BLANK_LABEL, counts[label]] for label in _sorted_values(counts)]
    known = set(view.values)
    return {
        "mode": "loader",
        "base": view.context.base,
        "names": names,
        "ids": ids,
        "processes": processes,
        "conditions": {
            "columns": list(CONDITION_COLUMNS),
            "values": values,
            "codes": codes,
            "widths": widths,
        },
        "loaded": [row_id for row_id in loaded if row_id in known],
        "loadedCount": sum(1 for row_id in loaded if row_id in view.index.live),
        "alertIds": [row_id for row_id in alert_ids if row_id in view.index.live],
        "total": view.live_count,
        "limit": GRID_ROW_LIMIT,
        "missing": list(missing),
        "firstData": first_data,
        "newEnabled": new_enabled,
        "newRowsLocked": view.context.new_rows_locked,
        "dialogClosed": dialog_closed,
        "dialogFromMenu": dialog_from_menu,
        "menuKey": menu_key,
    }


def _downtime_rows(downtime: pd.DataFrame, name: str) -> list[list[str]]:
    if not name or downtime.empty or EQUIPMENT_ID_COLUMN not in downtime.columns:
        return []
    owned = downtime[EQUIPMENT_ID_COLUMN].astype("string").str.strip().eq(name).fillna(False)
    rows = downtime.loc[owned.astype(bool)]
    return [
        [cell_text(row.get(column)) for column in ("비가동유형", "시작일", "종료일", "상세사유")]
        for row in rows.to_dict(orient="records")
    ]


def detail_meta(view: GridView, row_id: str) -> str:
    """상세 머리 한 줄 — 공정소분류 · Model · 동 층 · 일정 확인 갈래."""
    row = view.values[row_id]
    where = f"{row[COLUMN_INDEX['동']]} {row[COLUMN_INDEX['층']]}".strip()
    parts = [row[COLUMN_INDEX["공정소분류"]], row[COLUMN_INDEX["Model"]], where]
    parts.append(view.alerts.get(row_id, ""))
    return " · ".join(part for part in parts if part)


def official_place_words(place: Place) -> str:
    """공식 일곱 칸을 한 줄로 — 「공식: C1 2F · (12, 30) · 12×7」(빈 칸은 「미정」, 레이아웃표시
    N 이면 꼬리)."""
    building, floor, x, y, w, h, flag = place
    where = f"{building or ''} {floor or ''}".strip() or "동·층 미정"
    parts = [where]
    if x is not None or y is not None:
        parts.append(f"({cell_text(x) or '-'}, {cell_text(y) or '-'})")
    if w is not None or h is not None:
        parts.append(f"{cell_text(w) or '-'}×{cell_text(h) or '-'}")
    if flag == "N":
        parts.append("도면 표시 N")
    return "공식: " + " · ".join(parts)


def _official_names(
    index: GridIndex, parents: Sequence[str], places: Mapping[str, Place], row_id: str
) -> list[str]:
    """「공식 자리로 되돌리기」 가 돌릴 저장본 설비명 — 모듈이면 Main 설비 묶음 통째(하나만 돌리면
    바둑판 검사에 걸린다 — 설계 13-1 검토 L10). 공식과 다른 호기만이다. `parents` 는 편집본 줄마다
    Main 설비 글자다."""
    saved = index.saved_name(row_id)
    if not places or saved is None or row_id not in index.live:
        return []
    parent = parents[index.live[row_id]]
    if parent:
        members = [index.ids[k] for k, other in enumerate(parents) if other == parent]
        if len(members) >= 2:
            names = [index.saved_name(member) for member in members]
            return [name for name in names if name is not None and name in places]
    return [saved] if saved in places else []


def _official_targets(view: GridView, row_id: str) -> list[str]:
    parents = [""] * len(view.index.ids)
    for other, position in view.index.live.items():
        parents[position] = view.values[other][COLUMN_INDEX[PARENT_EQUIPMENT_COLUMN]]
    return _official_names(view.index, parents, view.context.official_places, row_id)


def _unit_group(view: GridView, row_id: str) -> dict[str, Any] | None:
    """그 줄이 든 모듈 묶음(`module_group_rows` — 둘 이상)의 Main 설비와 형제 포함 줄 수. 한 줄
    묶음 · 묶음 밖 줄은 None 이다(같이 바뀔 형제가 없다)."""
    position = view.index.live.get(row_id)
    master = view.source.frames[1].reset_index(drop=True)
    if position is None or position >= len(master):
        return None
    groups = module_group_rows(master)
    name = groups.iloc[position]
    if not isinstance(name, str):
        return None
    return {"name": name, "count": int(groups.eq(name).sum())}


INCLUDE_TIP: Final = (
    "공식 설비 시나리오의 이 호기 일정과 비가동을 복사해 넣습니다 — 이미 적은 칸은 그대로 두고, "
    "리비전을 저장하면 이 시나리오에 듭니다"
)
INCLUDE_BLANK_TIP: Final = (
    "공식 설비 시나리오에도 이 호기의 일정이 없어 빈 일정으로 넣습니다 — 리비전을 저장하면 이 "
    "시나리오에 듭니다"
)
INCLUDE_OFFICIAL_TIP: Final = (
    "이 호기를 빈 일정으로 이 시나리오에 넣습니다 — 리비전을 저장하면 이 시나리오에 듭니다"
)


def _include_detail(view: GridView, row_id: str, saved_name: str) -> dict[str, Any]:
    """「호기 상세」 의 「이 시나리오에 넣기」 재료 — 이미 넣었나, 무엇이 들어가나(풍선), 잠긴
    까닭(낡은 세션)."""
    context = view.context
    tip = (
        INCLUDE_OFFICIAL_TIP
        if context.official
        else INCLUDE_TIP
        if saved_name in context.include_cells
        else INCLUDE_BLANK_TIP
    )
    return {
        "done": view.schedules.get(row_id) == SCHEDULE_INCLUDED,
        "tip": tip,
        "lock": context.stale_lock,
    }


def detail_data(
    view: GridView,
    row_id: str | None,
    *,
    ack: Mapping[str, Any] | None = None,
    toast: Mapping[str, Any] | None = None,
    reveal_head: bool = False,
) -> dict[str, Any]:
    """오른쪽 「호기 상세」 마운트의 data. 없는 id 면 `unit` 이 None 이다(빈 상세).

    이 마운트도 출납을 보내므로 `ack`(이 마운트 몫)를 싣는다 — 빼면 브라우저가 반영된 op 를 들고
    있다가 초점이 나갈 때마다 다시 보낸다. `toast` 는 이 칸 자리 거부 한 줄(`toast_payload`),
    `reveal_head` 는 이번에 처음 선 이 칸의 머리를 보이라는 표지다(「호기 추가」 뒤). 모듈 묶음(둘
    이상) 줄이면 `unit.group`(Main 설비 · 형제 포함 줄 수)을 싣고, 브라우저가 같이 바뀌는
    칸(`sharedCols`) 이름 곁에 「묶음」 표지를 단다(2026-11-12 사용자 답 3-5)."""
    unit: dict[str, Any] | None = None
    if row_id is not None and row_id in view.values:
        unit = _row_payload(view, row_id)
        unit["meta"] = detail_meta(view, row_id)
        unit["downtime"] = _downtime_rows(view.downtime, view.names[row_id])
        deleted = view.tags.get(row_id) == "deleted"
        locked = view.context.delete_lock if row_id in view.index.saved else None
        unit["deletable"] = not deleted and not locked
        unit["deleteLock"] = locked if not deleted else None
        group = None if deleted else _unit_group(view, row_id)
        if group is not None:
            unit["group"] = group
        targets = [] if deleted else _official_targets(view, row_id)
        saved_name = view.index.saved_name(row_id)
        if targets and saved_name is not None:
            place = view.context.official_places.get(saved_name)
            unit["official"] = {
                "text": official_place_words(place) if place is not None else "공식 자리",
                "count": len(targets),
            }
        if not deleted and saved_name in view.context.unscheduled:
            unit["include"] = _include_detail(view, row_id, saved_name)
    return {
        "mode": "side",
        "panel": "detail",
        "base": view.context.base,
        "ack": dict(ack or {}),
        "toast": toast_payload(toast),
        "revealHead": reveal_head,
        "scenario": _scenario_payload(view.context),
        "columns": columns_payload(view.context),
        "groups": detail_groups_payload(),
        "lockSets": lock_sets_payload(),
        "lockReasons": view.context.lock_reasons(),
        "sharedCols": shared_columns_payload(),
        "unit": unit,
        "newRowsLocked": view.context.new_rows_locked,
    }


@dataclass(frozen=True)
class ChangeCounts:
    """「저장 전 변경」 수 — 고친 칸·새 호기·지울 호기·오류와, 「이 시나리오에 넣기」 로 넣을
    호기."""

    cells: int
    new: int
    deleted: int
    errors: int
    included: int = 0

    @property
    def total(self) -> int:
        return self.cells + self.new + self.deleted + self.included


def change_counts(view: GridView) -> ChangeCounts:
    cells = sum(
        len(view.marks[row_id].changed)
        for row_id in view.index.live
        if view.tags.get(row_id) != "new"
    )
    new = sum(1 for row_id in view.index.live if view.tags.get(row_id) == "new")
    included = sum(1 for mark in view.schedules.values() if mark == SCHEDULE_INCLUDED)
    return ChangeCounts(cells, new, len(view.index.deleted), len(view.errors), included)


def changes_data(
    view: GridView,
    *,
    ack: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """오른쪽 「저장 전 변경」 마운트의 data — 수 넷, 고칠 것(최대 30), 호기별 변경(최대
    300줄). `ack` 는 `detail_data` 와 같다(칸·호기 되돌리기를 이 마운트가 보낸다)."""
    counts = change_counts(view)
    errors = [list(item) for item in view.errors[:CHANGE_ERROR_LIMIT]]
    units: list[dict[str, Any]] = []
    lines_left = CHANGE_LINE_LIMIT
    more_lines = 0
    for row_id in (*view.index.live, *view.index.deleted):
        tag = view.tags.get(row_id)
        changed = view.marks[row_id].changed
        included = view.schedules.get(row_id) == SCHEDULE_INCLUDED
        if not changed and tag is None and not included:
            continue
        lines: list[list[str]] = []
        for position, before in sorted(changed.items()):
            if lines_left <= 0:
                more_lines += 1
                continue
            column = GRID_COLUMNS[position]
            lines.append([column.name, column.scope, before, view.values[row_id][position]])
            lines_left -= 1
        unit: dict[str, Any] = {"id": row_id, "name": view.names[row_id], "lines": lines}
        if tag:
            unit["tag"] = tag
        elif included:
            unit["tag"] = "included"
        units.append(unit)
    return {
        "mode": "side",
        "panel": "changes",
        "base": view.context.base,
        "ack": dict(ack or {}),
        "scenario": _scenario_payload(view.context),
        "counts": {
            "cells": counts.cells,
            "new": counts.new,
            "deleted": counts.deleted,
            "errors": counts.errors,
            **({"included": counts.included} if counts.included else {}),
        },
        "errors": errors,
        "moreErrors": max(len(view.errors) - CHANGE_ERROR_LIMIT, 0),
        "units": units,
        "moreLines": more_lines,
        "others": view.source.others,
    }


# ------------------------------------------------------------------ 새 호기(개편 단계 C)

# 「새 호기」 칸 초안의 기본값 — 필수 Y/N 셋(빈 값이면 저장이 막는다). 시안 2차 그대로다.
NEW_UNIT_DEFAULTS: Final[Mapping[str, str]] = {
    STORAGE_FLAG_COLUMN: "N",
    "기존설비여부": "N",
    "레이아웃표시": "Y",
}
# 체크 상자 세 줄(개편 명세 4-6 나). 「에러 없이 추가하려면」 은 설비명·공정소분류와 필수 Y/N
# 셋 — 그리고 다른 칸 값 때문에 막는 칸(Qual일정이 있는 신규 호기의 Qual상태 — 저장 규칙, 보관·
# 기존설비 제외 — 와 비어서 막는 칸, `new_unit_check`), 「가용대수에 세려면」 은 반입·Qual 일정과
# 사용기준(HBM·EDP — `counts_for_capacity`, 13장 D13), 「도면에 놓으려면」 은 동·층.
NEW_UNIT_REQUIRED: Final = (EQUIPMENT_ID_COLUMN, "공정소분류")
NEW_UNIT_FLAGS: Final = tuple(FLAG_COLUMNS)
NEW_UNIT_CALC: Final = (ARRIVAL_DATE_COLUMN, QUAL_DATE_COLUMN, USAGE_BASIS_COLUMN)
NEW_UNIT_MAP: Final = ("동", "층")
# 「비슷한 호기에서 값 가져오기」·「이 호기로 새 호기 만들기」 가 가져오는 칸 — 호기 정보
# 묶음(설비명·Main 설비 뺌)과 동·층·레이아웃표시. 기존설비여부는 N, 투자구분 「기존」 은 「신규」
# 로 바꾼다.
NEW_UNIT_COPY_COLUMNS: Final = (
    *(
        column
        for column in DETAIL_GROUPS[0].columns
        if column not in (EQUIPMENT_ID_COLUMN, PARENT_EQUIPMENT_COLUMN)
    ),
    "동",
    "층",
    "레이아웃표시",
)
# 「호기 추가」 뒤 초안에 남기는 칸(같은 공정·층의 호기를 이어 넣는다).
NEW_UNIT_KEEP_COLUMNS: Final = ("공정소분류", "동", "층")
NEW_UNIT_NAME_REQUIRED: Final = "설비명은 비울 수 없습니다"
NEW_ROWS_LOCK_REASON: Final = "이 세션에서는 새 호기를 넣을 수 없습니다"
NEW_UNIT_READY: Final = "추가할 수 있습니다"
# 규칙 표를 돌릴 때 설비명이 비었거나 이름 규칙에 걸린 초안 줄의 자리 이름 — 설비명이 빈 줄은 저장
# 정규화가 조용히 빼므로 이름 대신 쓴다. 설비명 규칙이 받지 않는 글자(`DUPLICATE_MARK`)라 겹치지
# 않는다.
_DRAFT_PLACEHOLDER: Final = f"{DUPLICATE_MARK}새 호기"


def blank_draft(keep: Mapping[str, str] | None = None) -> list[str]:
    """빈 초안(39칸 글, 계약 차례) — Y/N 셋은 기본값, `keep` 의 칸은 그 글."""
    values = [""] * len(EQUIPMENT_COLUMNS)
    for column, text in {**NEW_UNIT_DEFAULTS, **(keep or {})}.items():
        if column in COLUMN_INDEX:
            values[COLUMN_INDEX[column]] = text
    return values


def draft_texts(value: object) -> list[str] | None:
    """브라우저가 보낸 초안(39칸 글)을 거른다 — 꼴이 다르면 None."""
    if not isinstance(value, list) or len(value) != len(EQUIPMENT_COLUMNS):
        return None
    if not all(isinstance(item, str) for item in value):
        return None
    return list(value)


def kept_draft(values: Sequence[str]) -> list[str]:
    """「호기 추가」 뒤 초안 — 공정소분류·동·층만 남기고 나머지는 빈 초안."""
    return blank_draft({column: values[COLUMN_INDEX[column]] for column in NEW_UNIT_KEEP_COLUMNS})


def copied_draft(source: Sequence[str], base: Sequence[str] | None = None) -> list[str]:
    """`source`(호기 하나의 39칸 글)에서 가져오기 칸을 `base`(없으면 빈 초안)에 얹는다. 설비명·
    일정·실적·좌표·Main 설비는 가져오지 않는다 — `base` 의 값 그대로다."""
    values = list(base) if base is not None else blank_draft()
    for column in NEW_UNIT_COPY_COLUMNS:
        values[COLUMN_INDEX[column]] = source[COLUMN_INDEX[column]]
    values[COLUMN_INDEX["기존설비여부"]] = "N"
    use = COLUMN_INDEX["투자구분"]
    if values[use].strip() == "기존":
        values[use] = "신규"
    return values


def copy_source(names: Sequence[str], query: str) -> int | None:
    """가져올 호기의 자리 — `names`(편집본 설비 마스터 줄 차례의 설비명) 가운데 설비명이
    같은(대소문자·앞뒤 공백 무시) 첫 줄, 없으면 앞부분이 맞는 첫 줄. 못 찾으면 None."""
    wanted = scalar_match_key(query)
    if not wanted:
        return None
    keys = [scalar_match_key(name) for name in names]
    for position, key in enumerate(keys):
        if key == wanted:
            return position
    for position, key in enumerate(keys):
        if key and key.startswith(wanted):
            return position
    return None


def unit_texts(master: pd.DataFrame, position: int) -> list[str]:
    """편집본 설비 마스터 한 줄의 39칸 화면 글자(가져오기 재료)."""
    return text_matrix(master.iloc[[position]].reset_index(drop=True))[0]


@dataclass(frozen=True)
class NewUnitCheck:
    """「새 호기」 초안 한 벌의 판정 — 체크 상자·칸 오류·「호기 추가」 가 모두 여기서 나온다.

    - `values` — 잠긴 칸을 비운 초안 글(넣을 값). 있는 모듈 묶음에 드는 초안이면 비운 묶음 칸을
      묶음 값으로 채운 글이다(`_group_fill`). `errors`·`warns`·`locks` 는 칸 이름 → 글.
    - `required`·`flags`·`calc`·`map` — 체크 상자 줄마다 (칸, 됨). `required` 는 설비명·공정소분류
      뒤에 다른 칸 값 때문에 막는 칸이 붙는다 — Qual일정이 있는 신규 호기면 Qual상태(찼어도 남는다),
      그리고 비어서 막는 오류가 걸린 칸(좌표가 있는데 빈 크기 등, 잠긴 칸 빼고). 「에러 없이
      추가하려면」 이 막는 빈 칸을 모두 보이게(사용자 요구). `flags` 는 필수 Y/N 셋, `map` 은
      레이아웃표시가 N 이면 비었다.
    - `blocked` — 「호기 추가」 를 받지 않는다(오류가 있거나 이 세션이 새 호기를 막음). `hint` 는 그
      까닭 또는 `NEW_UNIT_READY`(가용대수에 아직 안 드는 칸이 있으면 그 말을 붙여) — 눌러서 거절될
      때의 칸 자리 거부 글이자 단추 풍선 글(`new_unit_data`)이다.
    - `name` — 넣을 설비명, `row` — 넣을 한 줄(계약 dtype). 막혔으면 None.
    """

    values: tuple[str, ...]
    errors: Mapping[str, str]
    warns: Mapping[str, str]
    locks: Mapping[str, str]
    required: tuple[tuple[str, bool], ...]
    flags: tuple[tuple[str, bool], ...]
    calc: tuple[tuple[str, bool], ...]
    map: tuple[tuple[str, bool], ...]
    blocked: bool
    hint: str
    name: str = ""
    row: pd.DataFrame | None = None


def _draft_locks(
    values: Sequence[str], master: pd.DataFrame, context: GridContext
) -> dict[str, str]:
    """초안 칸 잠금 — 이 세션이 새 호기를 막으면 모든 칸, 배치 편집이 잠긴 회차면 자리
    넷(`place` — 새 호기는 자리 없이 들어간다), 있는 모듈 묶음(Main 설비가 같은 행이 있음)에 드는
    초안이면 좌표·크기 넷(`module` — 묶음 좌표는 Space 배치 편집기 몫, D9)."""
    if context.new_rows_locked:
        reason = context.stale_lock or NEW_ROWS_LOCK_REASON
        return dict.fromkeys(EQUIPMENT_COLUMNS, reason)
    locks: dict[str, str] = {}
    if context.layout_lock:
        locks.update(dict.fromkeys(LOCK_SETS["place"], context.layout_lock))
    parent = values[COLUMN_INDEX[PARENT_EQUIPMENT_COLUMN]].strip()
    if parent and PARENT_EQUIPMENT_COLUMN in master.columns:
        parents = master[PARENT_EQUIPMENT_COLUMN].astype("string").str.strip()
        if bool(parents.eq(parent).fillna(False).any()):
            for column in LOCK_SETS["module"]:
                locks.setdefault(column, MODULE_LOCK_REASON)
    return locks


def _group_floor(master: pd.DataFrame, values: Sequence[str]) -> dict[str, str]:
    """초안이 드는 있는 묶음(Main 설비가 같은 행)의 동·층 — 묶음 행의 첫 값(없으면 빈 dict)."""
    parent = values[COLUMN_INDEX[PARENT_EQUIPMENT_COLUMN]].strip()
    if not parent or PARENT_EQUIPMENT_COLUMN not in master.columns:
        return {}
    members = master.loc[
        master[PARENT_EQUIPMENT_COLUMN].astype("string").str.strip().eq(parent).fillna(False)
    ]
    found: dict[str, str] = {}
    for column in ("동", "층"):
        texts = [cell_text(value) for value in members[column].tolist()] if len(members) else []
        found[column] = next((text for text in texts if text), "")
    return found if any(found.values()) else {}


def _group_fill(
    master: pd.DataFrame, values: Sequence[str], locks: Mapping[str, str]
) -> dict[str, str]:
    """초안이 드는 있는 묶음(Main 설비가 같은 행)과 저장이 같기를 바라는 칸(읽기·저장 막음 여섯 +
    저장 때만 막음 일곱) 가운데 **초안이 비운 칸**에 넣을 묶음 값(칸 → 글). 묶음이 그 칸에서 한
    값(빈 칸 아님)일 때만 채운다 — 이미 갈렸거나 묶음도 비었으면 채우지 않는다. 사용자가 넣은 값과
    잠긴 칸(배치 잠긴 회차의 동·층은 `_group_floor` 몫)은 손대지 않는다."""
    parent = values[COLUMN_INDEX[PARENT_EQUIPMENT_COLUMN]].strip()
    if not parent or PARENT_EQUIPMENT_COLUMN not in master.columns:
        return {}
    members = master.loc[
        master[PARENT_EQUIPMENT_COLUMN].astype("string").str.strip().eq(parent).fillna(False)
    ]
    if members.empty:
        return {}
    found: dict[str, str] = {}
    for column in (*UNIT_CONSISTENT_COLUMNS, *UNIT_SAVE_CONSISTENT_COLUMNS):
        if column in locks or values[COLUMN_INDEX[column]].strip():
            continue
        texts = {cell_text(value) for value in members[column].tolist()}
        if len(texts) == 1 and (text := next(iter(texts))):
            found[column] = text
    return found


def _draft_row(master: pd.DataFrame, cells: Mapping[str, Any]) -> pd.DataFrame:
    """초안 한 줄을 편집본 설비 마스터와 같은 칸·dtype 의 한 줄 표로(빈 칸은 그 칸 형의 결측)."""
    row = master.iloc[0:0].reindex(range(1))
    for column, value in cells.items():
        if column in row.columns:
            _store(row, 0, column, value)
    return row


def _related_rows(master: pd.DataFrame, names: Collection[str]) -> pd.DataFrame:
    """규칙 표가 초안 줄과 함께 봐야 하는 행 — 설비명이나 Main 설비가 초안의 설비명·Main 설비와
    같은 행(설비명 중복·Main 설비 충돌·모듈 행 칸 불일치·모듈 환산비가 보는 범위). 나머지 규칙은
    줄 하나만 본다 — 편집본 전체(3천 대)를 회차마다 다시 돌리지 않는다."""
    wanted = [name for name in names if name]
    if not wanted or EQUIPMENT_ID_COLUMN not in master.columns:
        return master.iloc[0:0]
    mask = master[EQUIPMENT_ID_COLUMN].astype("string").str.strip().isin(wanted)
    if PARENT_EQUIPMENT_COLUMN in master.columns:
        mask |= master[PARENT_EQUIPMENT_COLUMN].astype("string").str.strip().isin(wanted)
    return master.loc[mask.fillna(False).astype(bool)]


def _filled(values: Sequence[str], column: str) -> bool:
    return bool(values[COLUMN_INDEX[column]].strip())


def new_unit_check(
    texts: Sequence[str],
    *,
    frames: Frames,
    saved_master: pd.DataFrame,
    renames: PendingRenames,
    context: GridContext,
) -> NewUnitCheck:
    """「새 호기」 초안(39칸 글)을 편집본 위에서 본다 — 칸 다듬기(`coerce_master_cell`), 설비명 규칙
    (`check_new_unit_name` — Space 새 호기와 같은 규칙, 대소문자만 다른 이름도 막음), 그리고 편집본
    설비 마스터 + 이 초안 한 줄에 돌린 규칙 표(`equipment_master_issues` — 저장과 같은 규칙·같은
    인자) 가운데 초안 줄의 것. 「호기 추가」(`add` op)도 이 함수로 다시 본다(업무 검증은 늘
    파이썬)."""
    master, downtime = frames[1], frames[2]
    locks = _draft_locks(texts, master, context)
    values = [
        "" if column in locks and not context.new_rows_locked else texts[COLUMN_INDEX[column]]
        for column in EQUIPMENT_COLUMNS
    ]
    if context.layout_lock and not context.new_rows_locked:
        # 배치 편집이 잠긴 회차의 새 호기는 자리 없이 — 있는 묶음에 드는 모듈은 그 묶음의 동·층으로
        # 들어간다(`locked_layout` 과 같은 판정, 넣은 뒤 `_with_placement` 가 맞춘다).
        for column, text in _group_floor(master, values).items():
            values[COLUMN_INDEX[column]] = text
    if not context.new_rows_locked:
        # 있는 묶음에 드는 모듈은 초안이 비운 묶음 칸을 묶음 값으로 채운다 — 저장 때만 막는 칸이
        # 늘어 그 칸을 비워 둔 흔한 초안이 「호기 추가」 에서 막히지 않게. 넣은 값은 덮지 않는다.
        for column, text in _group_fill(master, values, locks).items():
            values[COLUMN_INDEX[column]] = text
    errors: dict[str, str] = {}
    warns: dict[str, str] = {}
    cells: dict[str, Any] = {}
    for column in EQUIPMENT_COLUMNS:
        if column == EQUIPMENT_ID_COLUMN:
            continue
        parsed = coerce_master_cell(column, values[COLUMN_INDEX[column]])
        if isinstance(parsed, CellParseError):
            errors[column] = parsed.message
            cells[column] = None
        else:
            cells[column] = parsed
    name = values[NAME_INDEX].strip()
    if not name:
        errors[EQUIPMENT_ID_COLUMN] = NEW_UNIT_NAME_REQUIRED
    else:
        refusal = check_new_unit_name(
            name,
            master=master,
            reserved=reserved_names(saved_master, master, downtime, renames),
        )
        if refusal is not None:
            errors[EQUIPMENT_ID_COLUMN] = refusal
    rule_name = name if EQUIPMENT_ID_COLUMN not in errors else _DRAFT_PLACEHOLDER
    parent = values[COLUMN_INDEX[PARENT_EQUIPMENT_COLUMN]].strip()
    related = _related_rows(master, {rule_name, parent})
    probe = _draft_row(master, {**cells, EQUIPMENT_ID_COLUMN: rule_name})
    subset = pd.concat([related, probe], ignore_index=True)
    try:
        issues = equipment_master_issues(
            subset, floor_canvases=context.floor_canvases or None, today=context.today
        )
    except ValueError:
        issues = ()
    last = len(subset) - 1
    for issue in issues:
        if issue.position != last or issue.column not in COLUMN_INDEX:
            continue
        target = errors if issue.blocking else warns
        target.setdefault(issue.column, issue.message)
    if context.new_rows_locked:
        errors.clear()
        warns.clear()

    def ok(column: str) -> bool:
        return _filled(values, column) and column not in errors

    storage = values[COLUMN_INDEX[STORAGE_FLAG_COLUMN]].strip().upper()
    existing = values[COLUMN_INDEX["기존설비여부"]].strip().upper()
    # 「에러 없이 추가하려면」 — 다른 칸 값 때문에 필수가 된 칸도 이 줄에 둔다(막대가 다 찼는데
    # 「호기 추가」 가 막히지 않게).
    required_columns: list[str] = list(NEW_UNIT_REQUIRED)
    if _filled(values, QUAL_DATE_COLUMN) and storage == "N" and existing == "N":
        required_columns.append(QUAL_STATUS_COLUMN)
    required_columns.extend(
        column
        for column in EQUIPMENT_COLUMNS
        if column in errors
        and not _filled(values, column)
        and column not in required_columns
        and column not in NEW_UNIT_FLAGS
        and column not in locks
    )
    usage = pd.DataFrame({USAGE_BASIS_COLUMN: [values[COLUMN_INDEX[USAGE_BASIS_COLUMN]]]})
    counted = bool(counts_for_capacity(usage).iloc[0])
    calc = tuple(
        (column, ok(column) and (column != USAGE_BASIS_COLUMN or counted))
        for column in NEW_UNIT_CALC
    )
    layout_flag = values[COLUMN_INDEX["레이아웃표시"]].strip().upper()
    blocked = bool(errors) or context.new_rows_locked
    if context.new_rows_locked:
        hint = context.stale_lock or NEW_ROWS_LOCK_REASON
    elif errors:
        # 칸 이름은 체크 상자 차례(에러 없이 추가하려면 → Y/N 셋 → 가용대수 → 도면) 다음 표 차례다 —
        # 표 차례만 따르면 「공정소분류 · 설비명」 처럼 체크 상자와 거꾸로 읽혔다(E2E).
        order = (*required_columns, *NEW_UNIT_FLAGS, *NEW_UNIT_CALC, *NEW_UNIT_MAP)
        named = " · ".join(
            column for column in dict.fromkeys((*order, *EQUIPMENT_COLUMNS)) if column in errors
        )
        hint = f"아직 추가할 수 없습니다 — {named} 칸을 확인합니다"
    else:
        hint = NEW_UNIT_READY
        waiting = [column for column, done in calc if not done]
        if waiting:
            hint += (
                f" — {'·'.join(waiting)} 칸이 비거나 맞지 않으면 가용대수에는 아직 들지 않습니다"
            )
    return NewUnitCheck(
        values=tuple(values),
        errors=errors,
        warns=warns,
        locks=locks,
        required=tuple((column, ok(column)) for column in required_columns),
        flags=tuple(
            (column, values[COLUMN_INDEX[column]].strip().upper() in FLAG_VALUES and ok(column))
            for column in NEW_UNIT_FLAGS
        ),
        calc=calc,
        map=() if layout_flag == "N" else tuple((column, ok(column)) for column in NEW_UNIT_MAP),
        blocked=blocked,
        hint=hint,
        name=name if not blocked else "",
        row=None if blocked else _draft_row(master, {**cells, EQUIPMENT_ID_COLUMN: name}),
    )


def _named_marks(marks: Mapping[str, str]) -> dict[str, str]:
    return {
        str(COLUMN_INDEX[column]): text for column, text in marks.items() if column in COLUMN_INDEX
    }


def new_unit_data(
    view: GridView,
    check: NewUnitCheck,
    *,
    seq: int,
    ack: Mapping[str, Any] | None = None,
    toast: Mapping[str, Any] | None = None,
    reveal_head: bool = False,
    notes: Sequence[str | tuple[str, str]] = (),
) -> dict[str, Any]:
    """오른쪽 「새 호기」 마운트의 data(개편 명세 6-3 `panel: "new"`).

    - `draft` — 이 판정을 낸 초안(`seq` 번호 — 브라우저는 제 초안보다 번호가 크면 이것으로 바꾼다:
      가져오기·「호기 추가」 뒤). `checked` 는 오류·체크를 낸 초안 번호다(브라우저가 그 뒤에 고친
      칸은 아직 판정 전이다).
    - `errors`·`warns`·`locks` — 칸 자리 번호(계약 차례) → 글. 오류는 브라우저가 그 칸을 만졌거나
      값이 있을 때만 보인다(필수 칸은 처음부터 굵은 테).
    - `tiers` — 체크 상자 줄마다 [(자리 번호, 됨)]. `blocked` 는 「호기 추가」 판정, `hint` 는 그
      단추의 풍선 글이다 — 칸에 늘 두지 않고, 더 말할 것이 없으면(`NEW_UNIT_READY`) 빈 글이다.
      `required` 는 늘 필수인 칸(설비명·공정소분류·Y/N 셋)의 자리 — 브라우저가 「호기 추가」 를
      켜고 누를 때 만진 표지를 준다. 다른 칸 값 때문에 필수가 된 칸(`tiers.required` 에만 있는 칸)의
      오류는 만지지 않아도 보인다.
    - `notes` — 칸 위 안내(가정 설비 시나리오·배치 잠금 — 새 호기의 자리) — 글 하나이거나 (표지,
      풍선) 짝(브라우저가 표지만 그리고 풍선은 `title`).
    - `locked` — 이 세션이 새 호기를 막으면 그 까닭(칸 전체를 끈다).
    - `blank` — 「양식 비우기」 가 브라우저에서 바로 세우는 빈 초안.
    - `toast` · `reveal_head` 는 `detail_data` 와 같다(「이 호기로 새 호기 만들기」 뒤 칸 머리).
    """

    def tier(items: Sequence[tuple[str, bool]]) -> list[list[Any]]:
        return [[COLUMN_INDEX[column], done] for column, done in items]

    return {
        "mode": "side",
        "panel": "new",
        "base": view.context.base,
        "ack": dict(ack or {}),
        "toast": toast_payload(toast),
        "revealHead": reveal_head,
        "scenario": _scenario_payload(view.context),
        "columns": columns_payload(view.context),
        "groups": detail_groups_payload(),
        "draft": {"seq": seq, "values": list(check.values)},
        "checked": seq,
        "errors": _named_marks(check.errors),
        "warns": _named_marks(check.warns),
        "locks": _named_marks(check.locks),
        "tiers": {
            "required": tier(check.required),
            "flags": tier(check.flags),
            "calc": tier(check.calc),
            "map": tier(check.map),
        },
        "required": [COLUMN_INDEX[column] for column in (*NEW_UNIT_REQUIRED, *NEW_UNIT_FLAGS)],
        "blocked": check.blocked,
        "hint": "" if check.hint == NEW_UNIT_READY else check.hint,
        "notes": [list(note) if isinstance(note, tuple) else note for note in notes],
        "blank": blank_draft(),
        "locked": (view.context.stale_lock or NEW_ROWS_LOCK_REASON)
        if view.context.new_rows_locked
        else None,
    }


# ------------------------------------------------------------------ 되돌리기


# 「이 시나리오에 넣기」 가 끼운 공식 비가동 한 줄 — (저장본 설비명, 유형, 시작일 `YYYY-MM-DD`).
CopiedDowntime = tuple[str, str, str]
# 「이 시나리오에 넣기」 기록 한 벌 — 넣은 호기와 끼운 비가동(`GridState.included` · `copied`).
Inclusion = tuple[frozenset[str], frozenset[CopiedDowntime]]


@dataclass(frozen=True)
class UndoStep:
    """한 조작의 역 patch. 칸은 (편집본 줄 자리, 칸, 옛 값)이고 조작 **뒤** 자리다.

    - `master_removed`·`downtime_removed` — 조작이 뺀 줄(행 이름 = 빼기 전 자리). 되돌리면 그 자리로
      다시 넣는다.
    - `master_added`·`downtime_added` — 조작이 넣은 줄의 조작 뒤 자리. 되돌리면 뺀다.
    - `overlay` — (초안 열쇠, 옛 글 또는 None). `renames` 는 옛 이름 지도(바뀌었을 때만).
    - `moved` — 조작이 바꾼 행 id(옛 → 새 — 새 호기 이름 바꿈). 되돌리면 불러온 목록의 그 id 를
      옛 id 로 돌리고 브라우저에 거꾸로 알린다. `unloaded` — 조작이 불러온 목록에서 뺀 (자리, id)
      (지운 새 호기). 되돌리면 그 자리에 다시 넣는다. 불러온 목록은 화면 조작(불러오기·빼기)으로도
      바뀌므로 사진으로 되돌리지 않는다.
    - `loaded`·`frames` — 통째 단계의 옛 불러온 목록·세 표(사진 그대로 되돌린다).
    - `included` — 조작 앞의 「이 시나리오에 넣기」 기록(바뀌었을 때만 — `Inclusion`).
    """

    label: str
    kind: Literal["cells", "rows", "whole"] = "cells"
    master: tuple[tuple[int, str, Any], ...] = ()
    downtime: tuple[tuple[int, str, Any], ...] = ()
    master_removed: pd.DataFrame | None = None
    downtime_removed: pd.DataFrame | None = None
    master_added: tuple[int, ...] = ()
    downtime_added: tuple[int, ...] = ()
    overlay: tuple[tuple[str, str | None], ...] = ()
    renames: PendingRenames | None = None
    moved: tuple[tuple[str, str], ...] = ()
    unloaded: tuple[tuple[int, str], ...] = ()
    loaded: tuple[str, ...] | None = None
    frames: Frames | None = None
    included: Inclusion | None = None


def undo_to_state(steps: Sequence[UndoStep]) -> tuple[dict[str, Any], ...]:
    """세션에 둘 기본형(dict·tuple·DataFrame)으로 — 모델 인스턴스를 세션에 두면 핫리로드 뒤
    `isinstance` 가 거짓이 된다(AGENTS 5장 21 과 같은 까닭)."""
    return tuple(
        {
            "label": step.label,
            "kind": step.kind,
            "master": step.master,
            "downtime": step.downtime,
            "master_removed": step.master_removed,
            "downtime_removed": step.downtime_removed,
            "master_added": step.master_added,
            "downtime_added": step.downtime_added,
            "overlay": step.overlay,
            "renames": None
            if step.renames is None
            else {"units": dict(step.renames.units), "groups": dict(step.renames.groups)},
            "moved": step.moved,
            "unloaded": step.unloaded,
            "loaded": step.loaded,
            "frames": step.frames,
            "included": step.included,
        }
        for step in steps
    )


def undo_step_tables(step: UndoStep) -> tuple[bool, bool, bool]:
    """되돌리면 바뀌는 표(기존 보유대수, 설비 마스터, 비가동 일정). 통째 단계는 셋 다다 — 화면이
    작은 편집표의 적용 전 편집을 먼저 편집본에 넣을지 가른다(`defer_grid_undo`)."""
    if step.kind == "whole":
        return (True, True, True)

    def rows(frame: pd.DataFrame | None) -> bool:
        return frame is not None and not frame.empty

    master = bool(step.master) or bool(step.master_added) or rows(step.master_removed)
    downtime = bool(step.downtime) or bool(step.downtime_added) or rows(step.downtime_removed)
    return (False, master, downtime)


def undo_from_state(value: object) -> tuple[UndoStep, ...]:
    """세션 칸의 기본형을 되살린다. 꼴이 다르면 빈 목록이다(되돌리기만 사라지고 편집은 그대로)."""
    if not isinstance(value, tuple):
        return ()
    steps: list[UndoStep] = []
    for item in value:
        if not isinstance(item, dict) or not isinstance(item.get("label"), str):
            return ()
        renames = item.get("renames")
        frames = item.get("frames")
        steps.append(
            UndoStep(
                label=item["label"],
                kind=item.get("kind", "cells"),
                master=tuple(item.get("master") or ()),
                downtime=tuple(item.get("downtime") or ()),
                master_removed=item.get("master_removed"),
                downtime_removed=item.get("downtime_removed"),
                master_added=tuple(item.get("master_added") or ()),
                downtime_added=tuple(item.get("downtime_added") or ()),
                overlay=tuple(item.get("overlay") or ()),
                renames=PendingRenames(
                    units=dict(renames.get("units") or {}), groups=dict(renames.get("groups") or {})
                )
                if isinstance(renames, dict)
                else None,
                moved=tuple(item.get("moved") or ()),
                unloaded=tuple(item.get("unloaded") or ()),
                loaded=tuple(item["loaded"]) if isinstance(item.get("loaded"), tuple) else None,
                frames=frames if isinstance(frames, tuple) and len(frames) == 3 else None,
                included=item.get("included"),
            )
        )
    return tuple(steps)


def push_undo(steps: Sequence[UndoStep], step: UndoStep) -> tuple[UndoStep, ...]:
    """단계를 쌓는다. 통째 단계는 앞 단계를 모두 버리고(통째 단계는 하나), 넘치면 오래된 것부터."""
    if step.kind == "whole":
        return (step,)
    return (*steps, step)[-UNDO_LIMIT:]


def after_row_steps(steps: Sequence[UndoStep]) -> tuple[UndoStep, ...]:
    """행 조각을 든 단계(지우기·되살리기·통째) 가운데 마지막 것 **뒤** 단계만 — 이름을 바꾸면 행
    조각의 옛 이름이 엉뚱한 호기에 붙으므로 버리고, 그보다 앞 단계는 자리가 맞지 않아 함께
    버린다."""
    last = max((k for k, step in enumerate(steps) if step.kind != "cells"), default=-1)
    return tuple(steps[last + 1 :])


# ------------------------------------------------------------------ 출납 반영


@dataclass(frozen=True)
class GridState:
    """출납을 얹을 세션 상태(기본형만 — 화면 쪽이 세션 칸에서 모아 넘긴다)."""

    frames: Frames
    saved: Frames
    renames: PendingRenames = field(default_factory=PendingRenames)
    overlay: Mapping[str, str] = field(default_factory=dict)
    undo: tuple[UndoStep, ...] = ()
    loaded: tuple[str, ...] = ()
    # 「새 호기」 칸 세션 초안 번호 — 그보다 작은 `draftSeq` 의 「호기 추가」 는 이미 넣었거나(두 번
    # 누름) 가져오기·「호기 추가」 뒤 바뀐 초안의 것이라 버린다(개편 명세 6-4).
    draft_seq: int = 0
    # 「이 시나리오에 넣기」 로 넣은 저장본 설비명 — 공식에도 일정이 없으면 칸이 하나도 바뀌지 않아
    # 표만 보고는 넣었는지 알 수 없다. 저장 요청(`include_units`)이 이 목록을 싣는다.
    included: frozenset[str] = frozenset()
    # 그때 끼운 공식 비가동 — 사람이 적은 줄과 가린다. 호기 통째 되돌리기가 이 줄만 걷는다.
    copied: frozenset[CopiedDowntime] = frozenset()


@dataclass(frozen=True)
class GridApplied:
    """출납 반영 결과.

    - `changed` — 편집본·칸 초안·이름 지도 가운데 하나라도 바뀌었다(세대를 올린다).
    - `frames_changed` — 바뀐 표(기존 보유대수, 설비 마스터, 비가동 일정) — 그 표의 편집표만 버린다.
    - `toast` — 이번 출납의 결과 글. 화면 쪽이 알림창으로 보낸다(막힌 「호기 추가」 만 그 칸 자리).
    - `moved` — 새 호기 이름을 바꿔(또는 그 되돌리기로) 바뀐 행 id(옛 → 새). 브라우저가 고름·초점·
      상세 id 를 옮긴다.
    - `renamed` — 이번에 반영한 설비명 이름 바꿈(옛 → 새 — 이름 바꿈을 되돌린 것 포함). 화면 쪽이
      고름·필터를 따라 옮긴다.
    - `dropped` — `base` 가 달라 버린 op 수. `refused` — 잠긴 칸·없는 행·잠긴 지우기·막힌 「호기
      추가」 로 넣지 못한 수.
    - `added` — 「새 호기」 칸에서 넣은 호기마다 (행 id, 설비명). 화면 쪽이 마지막 호기를 상세로
      연다.
    - `inserted` — 모듈 묶음 같이 쓰기가 불러온 목록에 끼운 형제 줄 id(끼운 차례). `moved` 와 함께
      다음 표 그리기에 실어 브라우저가 고름 · 기준 줄 · 스크롤을 지킨다(설계 규칙 UI-PRF-03).
    """

    state: GridState
    changed: bool = False
    frames_changed: tuple[bool, bool, bool] = (False, False, False)
    toast: str | None = None
    moved: Mapping[str, str] = field(default_factory=dict)
    renamed: Mapping[str, str] = field(default_factory=dict)
    dropped: int = 0
    refused: int = 0
    added: tuple[tuple[str, str], ...] = ()
    inserted: tuple[str, ...] = ()


def _loc(frame: pd.DataFrame, column: str) -> int:
    """칸 이름의 자리(겹친 칸 이름은 계약 밖이라 거절한다)."""
    position = frame.columns.get_loc(column)
    if not isinstance(position, int):
        raise KeyError(column)
    return position


def _missing_value(series: pd.Series) -> Any:
    if is_datetime64_any_dtype(series):
        return pd.NaT
    if is_float_dtype(series.dtype):
        return np.nan
    return pd.NA


def _store(frame: pd.DataFrame, position: int, column: str, value: Any) -> None:
    """한 칸을 계약 dtype 그대로 넣는다(빈 값은 그 칸 형의 결측)."""
    series = frame[column]
    if (
        value is None
        or value is pd.NA
        or value is pd.NaT
        or (isinstance(value, float) and math.isnan(value))
    ):
        value = _missing_value(series)
    frame.iat[position, _loc(frame, column)] = value


def store_cell(frame: pd.DataFrame, position: int, column: str, value: Any) -> None:
    """한 칸(`iloc` 줄 자리)을 계약 dtype 그대로 넣는다 — 표 출납과 같은 넣기(Space 「호기 정보」
    창이 쓴다). 값은 `coerce_master_cell` 로 다듬은 것이다."""
    _store(frame, position, column, value)


@dataclass
class _Work:
    """한 번의 `apply_ops` 동안 고쳐 가는 상태(복사본)."""

    baseline: pd.DataFrame
    master: pd.DataFrame
    downtime: pd.DataFrame
    saved: Frames
    renames: PendingRenames
    overlay: dict[str, str]
    undo: list[UndoStep]
    loaded: list[str]
    context: GridContext
    changed: list[bool] = field(default_factory=lambda: [False, False, False])
    overlay_changed: bool = False
    renames_changed: bool = False
    moved: dict[str, str] = field(default_factory=dict)
    renamed: dict[str, str] = field(default_factory=dict)
    rename_count: int = 0
    toast: str | None = None
    toast_fresh: bool = False
    touched: set[str] = field(default_factory=set)
    dropped: int = 0
    refused: int = 0
    added: list[tuple[str, str]] = field(default_factory=list)
    draft_seq: int = 0
    inserted: list[str] = field(default_factory=list)
    included: frozenset[str] = frozenset()
    copied: frozenset[CopiedDowntime] = frozenset()
    included_changed: bool = False

    def index(self) -> GridIndex:
        return grid_index(self.master, self.saved[1], self.renames.units)

    def include(self, after: Inclusion) -> Inclusion | None:
        """넣기 기록을 갈고 앞 기록을 돌려준다(그대로면 None — 역 patch 재료)."""
        before = (self.included, self.copied)
        if after == before:
            return None
        self.included, self.copied = after
        self.included_changed = True
        return before

    def say(self, text: str) -> None:
        """이번 op 의 결과 글."""
        self.toast = text
        self.toast_fresh = True


@dataclass
class _Patch:
    """op 하나가 쌓는 역 patch(조작 뒤 자리)."""

    master: dict[tuple[int, str], Any] = field(default_factory=dict)
    downtime: dict[tuple[int, str], Any] = field(default_factory=dict)
    overlay: dict[str, str | None] = field(default_factory=dict)
    renames: PendingRenames | None = None
    moved: dict[str, str] = field(default_factory=dict)
    cells: int = 0
    included: Inclusion | None = None
    downtime_added: tuple[int, ...] = ()
    downtime_removed: pd.DataFrame | None = None

    def step(self, label: str) -> UndoStep | None:
        if not (
            self.master
            or self.downtime
            or self.overlay
            or self.renames is not None
            or self.included is not None
        ):
            return None
        # 비가동 줄을 넣고 뺀 것은 늘 `included` 와 함께다. 갈래는 칸 단계 그대로 둔다 — 뺀 줄의
        # 이름은 같은 단계가 되돌리는 이름이라, 이름도 함께 돌린 되돌리기가 저 자신을 버리지 않게.
        return UndoStep(
            label=label,
            downtime_added=self.downtime_added,
            downtime_removed=self.downtime_removed,
            included=self.included,
            master=tuple((pos, col, old) for (pos, col), old in self.master.items()),
            downtime=tuple((pos, col, old) for (pos, col), old in self.downtime.items()),
            overlay=tuple(self.overlay.items()),
            renames=self.renames,
            moved=tuple(self.moved.items()),
        )


def _note_move(moved: dict[str, str], old: str, new: str) -> None:
    """옮김 지도에 old → new 를 잇는다 — 이미 X → old 가 있으면 X → new 로(제자리로 오면 뺀다)."""
    for key, value in list(moved.items()):
        if value == old:
            if key == new:
                moved.pop(key)
            else:
                moved[key] = new
            return
    if old != new:
        moved[old] = new


def _note_rename(renamed: dict[str, str], old: str, new: str) -> None:
    """이름 바꿈 지도에 old → new 를 잇는다(사슬 A→B·B→C 는 A→C, 제자리로 오면 뺀다)."""
    _note_move(renamed, old, new)


def _set_master(work: _Work, patch: _Patch, position: int, column: str, value: Any) -> bool:
    """편집본 설비 마스터 한 칸을 바꾼다 — 화면 글자가 같으면 그대로 둔다. 바뀌었으면 참."""
    current = work.master.iat[position, _loc(work.master, column)]
    if cell_text(current) == cell_text(value):
        return False
    patch.master.setdefault((position, column), current)
    _store(work.master, position, column, value)
    work.changed[1] = True
    work.touched.add(column)
    return True


def _set_overlay(work: _Work, patch: _Patch, key: str, text: str | None) -> bool:
    current = work.overlay.get(key)
    if current == text:
        return False
    patch.overlay.setdefault(key, current)
    if text is None:
        work.overlay.pop(key, None)
    else:
        work.overlay[key] = text
    work.overlay_changed = True
    return True


def _locked(work: _Work, index: GridIndex, row_id: str, column: str, modules: list[bool]) -> bool:
    """파이썬도 잠금을 본다 — 브라우저 잠금만 믿지 않는다. 갈래는 표 모양과 같은 판정이다
    (`row_lock_kinds`)."""
    return _lock_kind(work, index, row_id, column, modules) is not None


def _lock_kind(
    work: _Work, index: GridIndex, row_id: str, column: str, modules: list[bool]
) -> str | None:
    """그 칸을 잠근 갈래(`LOCK_SETS` 이름 — 설비명 · 계약 밖 칸은 `"name"`), 안 잠겼으면 None.
    갈래는 표 모양 · Space 「호기 정보」 창과 같은 잠금 판정 한 벌(`_lock_kinds_at`)의 차례이고,
    묶음 같이 쓰기가 형제 잠김 까닭(`GridContext.lock_reasons`)을 이것으로 고른다."""
    if column == EQUIPMENT_ID_COLUMN or column not in COLUMN_INDEX:
        return "name"
    for kind in _lock_kinds_at(work.context, index, row_id, modules):
        if column in LOCK_SETS[kind]:
            return kind
    return None


def _layout_kind(index: GridIndex, row_id: str) -> str:
    """배치 편집 잠금 갈래 — 있던 호기 `layout`(일곱 칸), 새 호기 `place`(자리 넷)."""
    return "layout" if row_id in index.saved else "place"


def _module_locked(index: GridIndex, row_id: str, column: str, modules: list[bool]) -> bool:
    position = index.live[row_id]
    return bool(modules and modules[position] and column in LOCK_SETS["module"])


# 칸 다듬기 기억 — 붙여넣기는 같은 (칸, 글)이 되풀이된다. 결과(`Timestamp`·수·글·NA·
# `CellParseError`)는 모두 바뀌지 않는 값이라 프로세스 안에서 나눠 써도 된다(Streamlit 캐시가
# 아니다).
_coerce = lru_cache(maxsize=8192)(coerce_master_cell)


def _module_flags(master: pd.DataFrame) -> list[bool]:
    return (
        [bool(flag) for flag in module_group_rows(master).notna().tolist()] if len(master) else []
    )


@dataclass(frozen=True)
class _Unparsed:
    """다듬지 못한 글 — 같이 쓰기 계획에서 다듬은 값과 늘 다른 값으로 견줘 형제에게 퍼지지 않고,
    고친 줄에만 칸 초안으로 남는다."""

    text: str


@dataclass
class _Shared:
    """칸 글 쓰기 한 번(op 하나)의 셈 — `_write_shared`.

    - `changed` — 고친 칸 가운데 바뀐 수(칸 초안을 두거나 걷은 것 포함).
    - `skipped` — 넣지 못한 고친 칸(없는 줄 · 잠긴 칸 · 형제가 잠긴 묶음).
    - `spread` — 형제까지 쓴 묶음 쓰기와 그때 같이 바뀐 형제 칸 수(무엇이든 바뀐 쓰기만).
    - `refusals` — 형제가 잠겨 통째로 넣지 않은 묶음 쓰기의 글.
    - `split` — 한 번에 같은 묶음 · 같은 칸에 다른 값이 와 같이 바꾸지 않은 (묶음, 칸) 수.
    """

    changed: int = 0
    skipped: int = 0
    spread: list[tuple[GroupWrite, int]] = field(default_factory=list)
    refusals: list[str] = field(default_factory=list)
    split: int = 0


GROUP_TOAST: Final = "{group} 묶음 {count:,}줄 {column} {value}"
GROUP_BLANK_VALUE: Final = "(비움)"
GROUP_TAIL: Final = " · 묶음 {groups:,}개 {cells:,}칸 같이"
GROUP_LOCKED_TOAST: Final = (
    "{group} 묶음 — 형제 {count:,}줄의 {column} 칸이 잠겨 같이 고치지 않았습니다"
)
GROUP_SPLIT_TAIL: Final = " · 묶음 안에 서로 다른 값이 와 같이 바꾸지 않은 칸 {count:,}"


def _write_shared(
    work: _Work,
    patch: _Patch,
    index: GridIndex,
    modules: list[bool],
    cells: Sequence[tuple[str, str, str]],
) -> _Shared:
    """칸 글 `(행 id, 칸, 글)` 들을 넣는다 — 표 한 칸 · 호기 상세 · 붙여넣기 · 값 넣기가 같이 쓴다.

    - 없는 줄 · 잠긴 칸은 넣지 않는다. 다듬으면 편집본, 못 다듬으면 그 줄 칸 초안이다.
    - 모듈 묶음의 같이 바뀌는 칸(`UNIT_SHARED_COLUMNS` — 2026-11-12 사용자 답 3-1 · 3-3 · 3-5)은
      형제 줄(표 전체 — 불러오지 않은 줄 · 다른 층 · 숨은 모듈 포함)도 같은 값으로 쓴다. 계획은 op
      하나에 한 번이다(`plan_group_writes`). 못 다듬은 글은 형제에게 퍼뜨리지 않는다. 같은 op 가
      Main 설비 값을 바꾸는 줄(엑셀 한 줄 붙여넣기 — 답 3-2 move)은 같이 온 칸도 그 줄만 쓴다.
    - 형제 하나라도 잠겼으면 그 묶음 쓰기를 통째로 넣지 않고 까닭을 적는다. 한 번에 같은 묶음 ·
      같은 칸에 다른 값이 오면 같이 바꾸지 않고 받은 칸만 쓴다 — 어느 값이 맞는지 고르지 않는다.
    - 고친 줄 값이 그대로여도 형제가 바뀌면 바뀐 것이다 — 갈린 묶음을 같은 값 다시 넣기로 푼다.
      막지 않는 칸(레이아웃표시 — `_QUIET_SHARED`)만은 고친 줄 값이 실제로 바뀔 때만 형제에게
      퍼뜨린다 — 보이는 모듈에 같은 Y 를 다시 붙여넣어도 일부러 끈 모듈이 켜지지 않는다.
    - 모두 같은 `_Patch` 에 쌓여 「한 단계 되돌리기」 한 번에 돌아간다. 불러오지 않은 형제는 고친
      줄 바로 아래에 끼운다(`_insert_siblings` — 되돌려도 끼운 줄은 남는다)."""
    result = _Shared()
    texts: dict[tuple[int, str], str] = {}
    planned: list[tuple[int, str, object]] = []
    for row_id, column, text in cells:
        if row_id not in index.live or _locked(work, index, row_id, column, modules):
            result.skipped += 1
            continue
        position = index.live[row_id]
        parsed = _coerce(column, text)
        texts[(position, column)] = text
        planned.append(
            (position, column, _Unparsed(text) if isinstance(parsed, CellParseError) else parsed)
        )
    if not planned:
        return result
    plan = plan_group_writes(work.master, planned)
    result.split = len(plan.split)
    for write in plan.writes:
        if isinstance(write.value, _Unparsed):
            for position in write.asked:
                key = overlay_key(index.ids[position], write.column)
                drafted = _set_overlay(work, patch, key, texts[(position, write.column)])
                result.changed += int(drafted)
            continue
        if write.group is not None and not _spreads(work, write):
            write = replace(write, group=None, rows=write.asked)
        locked = [
            position
            for position in write.rows
            if position not in write.asked
            and _locked(work, index, index.ids[position], write.column, modules)
        ]
        if locked:
            result.skipped += len(write.asked)
            result.refusals.append(_group_refusal(work, index, modules, write, locked))
            continue
        asked = together = 0
        for position in write.rows:
            cleared = _set_overlay(
                work, patch, overlay_key(index.ids[position], write.column), None
            )
            changed = _set_master(work, patch, position, write.column, write.value) or cleared
            if position in write.asked:
                asked += int(changed)
            else:
                together += int(changed)
        result.changed += asked
        if write.group is not None and (asked or together):
            result.spread.append((write, together))
            _insert_siblings(work, index, write)
    return result


# 같이 바뀌기만 하고 묶음 갈림으로 막지 않는 칸 — 고친 줄 값이 실제로 바뀔 때만 형제에게 퍼진다.
_QUIET_SHARED: Final = frozenset(UNIT_SHARED_COLUMNS) - {
    *UNIT_CONSISTENT_COLUMNS,
    *UNIT_SAVE_CONSISTENT_COLUMNS,
}


def _spreads(work: _Work, write: GroupWrite) -> bool:
    """묶음 쓰기가 형제까지 가나 — 막는 열세 칸은 늘(같은 값 다시 넣기가 갈린 묶음을 푼다), 막지
    않는 칸은 고친 줄 가운데 하나라도 값이 바뀔 때만이다(2026-11-12 설계 G4 — 일부러 끈 모듈의
    레이아웃표시를 같은 값 다시 넣기로 켜지 않는다)."""
    if write.column not in _QUIET_SHARED:
        return True
    target = cell_text(write.value)
    column = _loc(work.master, write.column)
    return any(cell_text(work.master.iat[p, column]) != target for p in write.asked)


def _group_refusal(
    work: _Work, index: GridIndex, modules: list[bool], write: GroupWrite, locked: Sequence[int]
) -> str:
    """형제가 잠겨 넣지 않은 묶음 쓰기의 글 — 첫 잠긴 형제의 잠금 까닭을 꼬리에 단다."""
    text = GROUP_LOCKED_TOAST.format(group=write.group, count=len(locked), column=write.column)
    kind = _lock_kind(work, index, index.ids[locked[0]], write.column, modules)
    reason = work.context.lock_reasons().get(kind or "", "")
    return f"{text}({reason})" if reason else text


def _insert_siblings(work: _Work, index: GridIndex, write: GroupWrite) -> None:
    """같이 쓴 형제 가운데 불러오지 않은 줄을 고친 줄(불러온 첫 줄) 바로 아래에 표 차례로
    끼운다(2026-11-12 사용자 답 3-4). 이미 불러온 형제는 자리 그대로다. 고친 줄이 목록에 없으면
    (호기 상세만 연 호기) 끼울 자리가 없어 끼우지 않는다."""
    present = set(work.loaded)
    anchor = next((index.ids[p] for p in write.asked if index.ids[p] in present), None)
    if anchor is None:
        return
    missing = [index.ids[p] for p in write.rows if index.ids[p] not in present]
    if not missing:
        return
    at = work.loaded.index(anchor) + 1
    work.loaded[at:at] = missing
    work.inserted.extend(missing)


def _group_toast(write: GroupWrite) -> str:
    """칸 하나를 묶음째 쓴 결과 글 — 「GRP-1 묶음 4줄 동 C1」(빈 값은 「(비움)」)."""
    value = cell_text(write.value) or GROUP_BLANK_VALUE
    return GROUP_TOAST.format(
        group=write.group, count=len(write.rows), column=write.column, value=value
    )


def _shared_tail(shared: _Shared) -> str:
    """붙여넣기 · 값 넣기 결과 글 꼬리 — 같이 바뀐 묶음 · 형제 잠김 · 갈려 같이 안 바꾼 칸."""
    tail = ""
    cells = sum(together for _, together in shared.spread)
    if cells:
        groups = len({write.group for write, together in shared.spread if together})
        tail += GROUP_TAIL.format(groups=groups, cells=cells)
    for refusal in shared.refusals:
        tail += f" · {refusal}"
    if shared.split:
        tail += GROUP_SPLIT_TAIL.format(count=shared.split)
    return tail


def _rename(work: _Work, patch: _Patch, index: GridIndex, row_id: str, text: str) -> int:
    """설비명 칸 확정 = 이름 바꿈(개편 명세 4-11, 사용자 R2·G4 「같은 호기」). 걸리면 칸 초안."""
    if row_id not in index.live:
        return -1
    position = index.live[row_id]
    old = cell_text(work.master.iat[position, _loc(work.master, EQUIPMENT_ID_COLUMN)])
    new = text.strip()
    key = overlay_key(row_id, EQUIPMENT_ID_COLUMN)
    if new == old:
        return 1 if _set_overlay(work, patch, key, None) else 0
    reserved = reserved_names(work.saved[1], work.master, work.downtime, work.renames)
    refusal = check_unit_rename(old, new, master=work.master, reserved=reserved)
    if refusal is not None:
        return 1 if _set_overlay(work, patch, key, text) else 0
    _set_overlay(work, patch, key, None)
    before_master = work.master.copy()
    before_downtime = work.downtime.copy()
    master, downtime = apply_name_changes(
        work.master, work.downtime, [NameChange(kind="unit", old=old, new=new)]
    )
    _record_differences(
        patch.master, before_master, master, (EQUIPMENT_ID_COLUMN, PARENT_EQUIPMENT_COLUMN)
    )
    _record_differences(patch.downtime, before_downtime, downtime, (EQUIPMENT_ID_COLUMN,))
    work.master, work.downtime = master.reset_index(drop=True), downtime.reset_index(drop=True)
    work.changed[1] = True
    work.touched.update((EQUIPMENT_ID_COLUMN, PARENT_EQUIPMENT_COLUMN))
    if not before_downtime.equals(work.downtime):
        work.changed[2] = True
    if patch.renames is None:
        patch.renames = work.renames
    saved_names = set(_names(work.saved[1])) - {""}
    work.renames = compose_unit_renames(work.renames, {old: new}, saved_names=saved_names)
    work.renames_changed = True
    # 한 번에 온 사슬(A→B 뒤 B→C)은 A→C 로 잇는다 — 화면 쪽이 한꺼번에 옮긴다.
    _note_rename(work.renamed, old, new)
    work.rename_count += 1
    if index.is_new(row_id):
        # 새 호기는 id 가 지금 이름이라 id 가 바뀐다 — 칸 초안 열쇠·불러온 목록·브라우저 고름을
        # 옮기고, 옮김을 역 patch 에도 남겨 되돌리면 제자리로 온다.
        target = NEW_PREFIX + new
        for key in [k for k in work.overlay if overlay_parts(k)[0] == row_id]:
            text_kept = work.overlay[key]
            _set_overlay(work, patch, key, None)
            _set_overlay(work, patch, overlay_key(target, overlay_parts(key)[1]), text_kept)
        _note_move(patch.moved, row_id, target)
        _note_move(work.moved, row_id, target)
        work.loaded = [target if item == row_id else item for item in work.loaded]
    return 1


def _record_differences(
    store: dict[tuple[int, str], Any],
    before: pd.DataFrame,
    after: pd.DataFrame,
    columns: Sequence[str],
) -> None:
    """두 표(같은 줄 수)에서 다른 칸의 옛 값을 쌓는다."""
    for column in columns:
        if column not in before.columns:
            continue
        old = before[column].tolist()
        new = after[column].tolist()
        for position, (left, right) in enumerate(zip(old, new, strict=True)):
            if cell_text(left) != cell_text(right):
                store.setdefault((position, column), left)


def _unit_name(work: _Work, position: int) -> str:
    return cell_text(work.master.iat[position, _loc(work.master, EQUIPMENT_ID_COLUMN)])


def _downtime_mask(downtime: pd.DataFrame, names: Collection[str]) -> list[bool]:
    if downtime.empty or EQUIPMENT_ID_COLUMN not in downtime.columns:
        return [False] * len(downtime)
    return [cell_text(value) in names for value in downtime[EQUIPMENT_ID_COLUMN].tolist()]


def _delete(work: _Work, ids: Sequence[str]) -> UndoStep | None:
    """지우기 — 저장본 호기는 지울 목록(줄은 지운 표시로 남는다), 새 호기는 바로 빠진다. 그 호기의
    비가동 일정도 함께 뺀다(2026-09-28 결정). 낡은 세션은 저장본 호기를 지우지 않는다."""
    index = work.index()
    targets: list[int] = []
    for row_id in dict.fromkeys(ids):
        if row_id not in index.live:
            work.refused += 1
            continue
        if not index.is_new(row_id) and work.context.delete_lock:
            work.refused += 1
            continue
        targets.append(index.live[row_id])
    if not targets:
        return None
    names = {_unit_name(work, position) for position in targets}
    master_removed = work.master.iloc[sorted(targets)].copy()
    downtime_flags = _downtime_mask(work.downtime, names)
    downtime_removed = work.downtime.loc[downtime_flags].copy()
    removed_ids = {index.ids[position] for position in targets}
    # 새 호기는 바로 빠져 목록에서도 뺀다(저장본 호기는 지운 표시 줄로 남는다). 뺀 자리를 역
    # patch 에 남긴다 — 목록 사진으로 되돌리면 그 뒤 불러오기·빼기가 사라진다.
    unloaded = tuple(
        (position, row_id)
        for position, row_id in enumerate(work.loaded)
        if row_id in removed_ids and index.is_new(row_id)
    )
    gone = {row_id for _, row_id in unloaded}
    work.loaded = [row_id for row_id in work.loaded if row_id not in gone]
    work.touched.add(_ROWS)
    overlay_before: dict[str, str | None] = {}
    for key in list(work.overlay):
        if overlay_parts(key)[0] in removed_ids:
            overlay_before[key] = work.overlay.pop(key)
            work.overlay_changed = True
    renames_before = work.renames
    gone_names = {index.saved_name(row_id) or "" for row_id in removed_ids}
    included_before = work.include(
        (
            work.included - gone_names,
            frozenset(line for line in work.copied if line[0] not in gone_names),
        )
    )
    remaining = {now: origin for now, origin in work.renames.units.items() if now not in names}
    if remaining != dict(work.renames.units):
        work.renames = PendingRenames(units=remaining, groups=dict(work.renames.groups))
        work.renames_changed = True
    work.master = work.master.drop(index=work.master.index[sorted(targets)]).reset_index(drop=True)
    work.downtime = work.downtime.loc[[not flag for flag in downtime_flags]].reset_index(drop=True)
    work.changed[1] = True
    if any(downtime_flags):
        work.changed[2] = True
    return UndoStep(
        label="호기 지움",
        kind="rows",
        master_removed=master_removed,
        downtime_removed=downtime_removed if not downtime_removed.empty else None,
        overlay=tuple(overlay_before.items()),
        renames=renames_before if work.renames is not renames_before else None,
        unloaded=unloaded,
        included=included_before,
    )


def _insert_row(frame: pd.DataFrame, position: int, row: pd.DataFrame) -> pd.DataFrame:
    position = min(max(position, 0), len(frame))
    return pd.concat([frame.iloc[:position], row, frame.iloc[position:]], ignore_index=True)


def _restore_position(work: _Work, index: GridIndex, saved_position: int) -> int:
    """되살릴 자리 = 저장본 차례에서 그 호기 **뒤** 저장본 호기 가운데 편집본에 남은 첫 호기의 바로
    앞 (없으면 끝). 행 번호로 넣으면 따로따로 지웠다 되살릴 때 차례만 다른 공통 리비전이 생긴다."""
    saved_names = _names(work.saved[1])
    for name in saved_names[saved_position + 1 :]:
        live = index.live.get(SAVED_PREFIX + name)
        if live is not None:
            return live
    return len(work.master)


def _downtime_key(row: Mapping[Any, Any], names: Mapping[str, str]) -> tuple[str, str, str]:
    name = cell_text(row.get(EQUIPMENT_ID_COLUMN))
    return (names.get(name, name), cell_text(row.get("비가동유형")), cell_text(row.get("시작일")))


def _restore(work: _Work, ids: Sequence[str]) -> UndoStep | None:
    """되살리기 — 지운 표시 호기를 **저장본 값**으로 저장본 차례 자리에 다시 넣고, 저장본 비가동도
    저장본 차례 자리에 넣는다. 그 사이 같은 이름이 다시 생겼으면 건너뛴다(`refused`). 묶음 이름(Main
    설비)이 바뀌었으면 되살린 모듈 행에도 얹는다(옛 이름으로 돌아오면 한 설비가 둘로 갈린다)."""
    added_master: list[int] = []
    added_downtime: list[int] = []
    saved_master, saved_downtime = work.saved[1].reset_index(drop=True), work.saved[2]
    group_now = {origin: now for now, origin in work.renames.groups.items()}
    for row_id in dict.fromkeys(ids):
        index = work.index()
        name = index.saved_name(row_id)
        if row_id not in index.deleted or name is None:
            work.refused += 1
            continue
        if name in set(_names(work.master)):
            work.refused += 1
            continue
        saved_position = index.saved[row_id]
        row = saved_master.iloc[[saved_position]].copy()
        if PARENT_EQUIPMENT_COLUMN in row.columns:
            parent = cell_text(row.iat[0, _loc(row, PARENT_EQUIPMENT_COLUMN)])
            if parent in group_now:
                row.iat[0, _loc(row, PARENT_EQUIPMENT_COLUMN)] = group_now[parent]
        row = row.reindex(columns=work.master.columns)
        position = _restore_position(work, index, saved_position)
        work.master = _insert_row(work.master, position, row.astype(work.master.dtypes.to_dict()))
        added_master = [p + 1 if p >= position else p for p in added_master] + [position]
        # 비가동 — 저장본 차례에서 그 호기 줄 뒤의 저장본 비가동 가운데 편집본에 남은 첫 줄 앞.
        now_of = {origin: now for now, origin in work.renames.units.items()}
        saved_rows = saved_downtime.reset_index(drop=True).to_dict(orient="records")
        present = {
            _downtime_key(item, {}): k
            for k, item in enumerate(work.downtime.to_dict(orient="records"))
        }
        owned = [
            k
            for k, item in enumerate(saved_rows)
            if cell_text(item.get(EQUIPMENT_ID_COLUMN)) == name
        ]
        for k in owned:
            key = _downtime_key(saved_rows[k], {})
            if key in present:
                continue
            target = len(work.downtime)
            for later in saved_rows[k + 1 :]:
                found = present.get(_downtime_key(later, now_of))
                if found is not None:
                    target = found
                    break
            piece = (
                saved_downtime.reset_index(drop=True)
                .iloc[[k]]
                .reindex(columns=work.downtime.columns)
            )
            work.downtime = _insert_row(
                work.downtime, target, piece.astype(work.downtime.dtypes.to_dict())
            )
            added_downtime = [p + 1 if p >= target else p for p in added_downtime] + [target]
            present = {
                _downtime_key(item, {}): j
                for j, item in enumerate(work.downtime.to_dict(orient="records"))
            }
    if not added_master:
        return None
    work.changed[1] = True
    work.touched.add(_ROWS)
    if added_downtime:
        work.changed[2] = True
    return UndoStep(
        label="되살리기",
        kind="rows",
        master_added=tuple(added_master),
        downtime_added=tuple(added_downtime),
    )


@dataclass
class _Reverted:
    """칸·호기 되돌리기 한 번의 셈 — 되돌린 칸·모듈 잠금으로 남긴 칸·같이 되돌린 형제 칸·넣은 호기를
    빼며 남긴 비가동, 행을 넣고 뺀 단계."""

    cells: int = 0
    kept: int = 0
    together: int = 0
    downtime_left: int = 0
    step: UndoStep | None = None
    restored: bool = False
    dropped: bool = False


def _revert(work: _Work, patch: _Patch, row_id: str, column: str | None) -> _Reverted:
    """칸·호기 되돌리기 — 저장본 값으로. 호기 통째면 지운 호기는 되살리고 새 호기는 뺀다.

    저장본 쪽으로 가는 길이라 낡은 세션의 시나리오 칸·배치 편집이 잠긴 회차의 배치 칸 잠금은 막지
    않는다 — 낡기 전에 고친 시나리오 칸을 저장본 값으로 돌려야 저장이 거부되지 않는다. 모듈 묶음
    좌표·크기만 그대로 둔다(한 모듈만 저장본 자리로 가면 묶음 모양이 갈린다 — Space 배치
    편집기 몫). 모듈 묶음 줄의 같이 바뀌는 칸(`UNIT_SHARED_COLUMNS`)은 형제 줄의 그 칸도 저마다의
    저장본 값으로 돌린다(`_revert_siblings` — 같이 쓰기로 바뀐 묶음이 갈리지 않게). 저장본이 없는
    새 형제는 막는 열세 칸만 되돌린 줄의 저장본 값으로 맞추고, 막지 않는 레이아웃표시
    (`_QUIET_SHARED`)는 그대로 둔다 — 일부러 끈 새 모듈이 되돌리기로 켜지지 않는다."""
    index = work.index()
    if column is None and row_id in index.deleted:
        return _Reverted(step=_restore(work, [row_id]), restored=True)
    if column is None and index.is_new(row_id):
        return _Reverted(step=_delete(work, [row_id]), dropped=True)
    saved_position = index.saved.get(row_id)
    if row_id not in index.live or saved_position is None:
        work.refused += 1
        return _Reverted()
    saved_row = work.saved[1].reset_index(drop=True).iloc[saved_position]
    columns = (
        [column]
        if column is not None
        else [c for c in EQUIPMENT_COLUMNS if c != EQUIPMENT_ID_COLUMN]
    )
    position = index.live[row_id]
    result = _Reverted()
    if column is None:
        result.downtime_left = _leave_scenario(
            work, patch, index.saved_name(row_id) or "", _unit_name(work, position)
        )
    modules = _module_flags(work.master)
    siblings = _revert_siblings(work, index, position, saved_row, whole=column is None)
    for name in columns:
        if name == EQUIPMENT_ID_COLUMN or name not in work.master.columns:
            continue
        if name in UNIT_SHARED_COLUMNS:
            for other, other_saved in siblings:
                if other_saved is None and name in _QUIET_SHARED:
                    continue
                key = overlay_key(index.ids[other], name)
                cleared = _set_overlay(work, patch, key, None)
                value = (saved_row if other_saved is None else other_saved).get(name)
                if _set_master(work, patch, other, name, value) or cleared:
                    result.together += 1
        cleared = _set_overlay(work, patch, overlay_key(row_id, name), None)
        changed = cell_text(work.master.iat[position, _loc(work.master, name)]) != cell_text(
            saved_row.get(name)
        )
        if changed and _module_locked(index, row_id, name, modules):
            result.kept += 1
            continue
        if _set_master(work, patch, position, name, saved_row.get(name)) or cleared:
            result.cells += 1
    if column is None or column == EQUIPMENT_ID_COLUMN:
        if _set_overlay(work, patch, overlay_key(row_id, EQUIPMENT_ID_COLUMN), None):
            result.cells += 1
        origin = cell_text(saved_row.get(EQUIPMENT_ID_COLUMN))
        if _unit_name(work, position) != origin:
            _rename(work, patch, work.index(), row_id, origin)
            result.cells += 1
    return result


def _downtime_marks(rows: Iterable[Mapping[Any, Any]]) -> set[tuple[str, str]]:
    """비가동 줄의 (유형, 시작일) — 한 호기 안에서 같은 비가동인지 가린다."""
    return {(cell_text(row.get("비가동유형")), cell_text(row.get("시작일"))) for row in rows}


def _leave_scenario(work: _Work, patch: _Patch, saved_name: str, name: str) -> int:
    """호기 통째 되돌리기가 「이 시나리오에 넣기」 도 되돌린다 — 넣을 목록에서 빼고, 넣을 때 끼운
    비가동 줄(`GridState.copied`)만 걷는다(남으면 비가동이 그 호기를 다시 이 시나리오에 끌어 온다).
    사람이 적은 줄과 시작일 · 유형을 고친 줄은 남기고 그 수를 돌려준다. 이름을 되돌리기 앞에
    부른다(비가동 줄은 지금 이름을 든다)."""
    if saved_name not in work.included:
        return 0
    owned = _downtime_mask(work.downtime, {name})
    marks = [
        (saved_name, cell_text(row.get("비가동유형")), cell_text(row.get("시작일")))
        for row in work.downtime.to_dict(orient="records")
    ]
    flags = [mine and mark in work.copied for mine, mark in zip(owned, marks, strict=True)]
    left = sum(owned) - sum(flags)
    taken = {mark for mark, flag in zip(marks, flags, strict=True) if flag}
    # 고쳐서 남은 줄은 여전히 공식에서 온 것이다 — 그 기록은 남긴다.
    still = frozenset(
        line for line in work.copied if line[0] != saved_name or (left and line not in taken)
    )
    patch.included = work.include((work.included - {saved_name}, still))
    if any(flags):
        patch.downtime_removed = work.downtime.loc[flags].copy()
        work.downtime = work.downtime.loc[[not flag for flag in flags]].reset_index(drop=True)
        work.changed[2] = True
    return left


def _revert_siblings(
    work: _Work, index: GridIndex, position: int, saved_row: pd.Series, *, whole: bool
) -> list[tuple[int, pd.Series | None]]:
    """칸·호기 되돌리기가 같은 칸을 같이 돌릴 형제 — 지금 같은 모듈 묶음(`module_group_rows`)인 줄의
    (편집본 자리, 저장본 줄). 새 형제는 저장본이 없어 None 이다(부르는 쪽이 되돌린 줄의 저장본
    값으로 맞춘다). 호기 통째 되돌리기가 Main 설비도 돌려 그 줄이 묶음을 떠나면 형제가 아니게
    되므로 같이 돌리지 않는다. 끼우지 않는다(불러온 목록 그대로)."""
    groups = module_group_rows(work.master).tolist() if len(work.master) else []
    group = groups[position] if groups else None
    if not isinstance(group, str):
        return []
    if whole and cell_text(saved_row.get(PARENT_EQUIPMENT_COLUMN)).strip() != group:
        return []
    saved = work.saved[1].reset_index(drop=True)
    pairs: list[tuple[int, pd.Series | None]] = []
    for other, name in enumerate(groups):
        if other == position or not isinstance(name, str) or name != group:
            continue
        saved_position = index.saved.get(index.ids[other])
        pairs.append((other, None if saved_position is None else saved.iloc[saved_position]))
    return pairs


def _shift_dates(work: _Work, patch: _Patch, ids: Sequence[str], days: int) -> int:
    """반입·Qual 일정 밀기 — 날짜가 있는 칸만. 둘 다 시나리오 칸이라 낡은 세션에서는 잠긴다."""
    index = work.index()
    modules = _module_flags(work.master)
    changed = 0
    for row_id in dict.fromkeys(ids):
        for column in (ARRIVAL_DATE_COLUMN, QUAL_DATE_COLUMN):
            if row_id not in index.live or _locked(work, index, row_id, column, modules):
                work.refused += 1
                continue
            position = index.live[row_id]
            value = work.master.iat[position, _loc(work.master, column)]
            if not isinstance(value, pd.Timestamp) or pd.isna(value):
                continue
            if _set_master(work, patch, position, column, value + pd.Timedelta(days=days)):
                changed += 1
    return changed


def _days(value: object) -> int | None:
    """밀 날 수 — 정수 또는 「−7」·「-7」·「+3」 글. 0 이면 None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value or None
    if isinstance(value, str):
        text = value.strip().replace("−", "-").replace("+", "")
        try:
            number = int(text)
        except ValueError:
            return None
        return number or None
    return None


def _texts(value: object) -> list[str] | None:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        return None
    return list(value)


def _apply_inverse(work: _Work, step: UndoStep) -> None:
    """역 patch 를 얹는다 — 칸 먼저, 넣은 줄 빼기, 뺀 줄 다시 넣기, 옮긴 id 돌리기. 통째 단계는 옛
    세 표·칸 초안·이름 지도·불러온 목록을 사진 그대로 돌린다."""
    if step.kind == "whole" and step.frames is not None:
        work.baseline, work.master, work.downtime = (frame.copy() for frame in step.frames)
        work.changed = [True, True, True]
        work.overlay = {key: text for key, text in step.overlay if text is not None}
        work.overlay_changed = True
        if step.renames is not None:
            work.renames = step.renames
            work.renames_changed = True
        if step.loaded is not None:
            work.loaded = list(step.loaded)
        work.include(step.included or (frozenset(), frozenset()))
        return
    for position, column, old in step.master:
        if position < len(work.master) and column in work.master.columns:
            if column == EQUIPMENT_ID_COLUMN:
                # 이름 바꿈을 되돌린다 — 화면 쪽이 고름·필터를 옛 이름으로 따라 옮긴다.
                _note_rename(work.renamed, _unit_name(work, position), cell_text(old))
            _store(work.master, position, column, old)
            work.changed[1] = True
    for position, column, old in step.downtime:
        if position < len(work.downtime) and column in work.downtime.columns:
            _store(work.downtime, position, column, old)
            work.changed[2] = True
    if step.master_added:
        drop = [p for p in sorted(set(step.master_added), reverse=True) if p < len(work.master)]
        work.master = work.master.drop(index=work.master.index[drop]).reset_index(drop=True)
        work.changed[1] = True
    if step.downtime_added:
        drop = [p for p in sorted(set(step.downtime_added), reverse=True) if p < len(work.downtime)]
        work.downtime = work.downtime.drop(index=work.downtime.index[drop]).reset_index(drop=True)
        work.changed[2] = True
    for removed, slot in ((step.master_removed, 1), (step.downtime_removed, 2)):
        if removed is None or removed.empty:
            continue
        frame = work.master if slot == 1 else work.downtime
        for label in sorted(int(item) for item in removed.index.tolist()):
            piece = removed.loc[[label]].reindex(columns=frame.columns)
            frame = _insert_row(frame, label, piece.astype(frame.dtypes.to_dict()))
        if slot == 1:
            work.master = frame
        else:
            work.downtime = frame
        work.changed[slot] = True
    for key, old in step.overlay:
        if old is None:
            work.overlay.pop(key, None)
        else:
            work.overlay[key] = old
        work.overlay_changed = True
    if step.renames is not None:
        work.renames = step.renames
        work.renames_changed = True
    if step.included is not None:
        work.include(step.included)
    for old, new in reversed(step.moved):
        work.loaded = [old if item == new else item for item in work.loaded]
        _note_move(work.moved, new, old)
    for position, row_id in sorted(step.unloaded):
        if row_id not in work.loaded:
            work.loaded.insert(min(position, len(work.loaded)), row_id)


# ------------------------------------------------------------------ 배치 편집이 잠긴 회차

# 조작이 이 칸(또는 행 차례)을 바꿨을 때만 배치를 다시 맞춘다 — 3천 대에서 한 번 0.1초 남짓이라 칸
# 고침마다 돌리지 않는다.
_ROWS = "\x00rows"
_PLACEMENT_TRIGGERS: Final = frozenset(
    {EQUIPMENT_ID_COLUMN, PARENT_EQUIPMENT_COLUMN, *SCENARIO_LAYOUT_COLUMNS, _ROWS}
)
PLACED_TOAST: Final = (
    "배치 편집이 잠겨 있어 {count:,}대의 자리를 맞췄습니다(새 호기는 자리 없이 — 있는 묶음에 드는 "
    "모듈은 그 묶음의 동·층)"
)


def locked_layout(
    master: pd.DataFrame, saved: pd.DataFrame, renames: Mapping[str, str]
) -> pd.DataFrame:
    """배치 편집이 잠긴 회차(설비 시나리오 2단계 S3 — `space_edit_mode(...).layout ==
    "locked"`)의 편집본(`master`)을 세션 저장본(`saved`) 배치로 맞춘 사본 — 설비 마스터 탭 제출·
    붙여넣기 미리보기의 `equipment_data_workspace.layout_edits(...).apply` 와 같은 판정이다(시험이
    대조한다). 있던 호기(저장의 호기 키 규칙 `inherited_unit_names` — `renames` 는 저장 안 한 이름
    지도)의 배치 일곱 칸은 저장본 값으로, 새 호기는 동·층·X좌표·Y좌표를 비우고, 있는 묶음에 드는
    모듈과 묶음에 든 동·층 미정 호기는 그 묶음의
    동·층으로(`layout_overlay.assumption_common_places`). 그러면 잠긴 회차의 저장이 배치 차이를
    만들지 않는다."""
    names = [name for name in _names(master) if name]
    saved_names = set(_names(saved)) - {""}
    origins = inherited_unit_names(names, saved_names, renames)
    governed = assumption_common_places(master, saved, origins)
    restore = {
        name: origins[name]
        for name in saved_layout_drift(saved, master, origins)
        if name not in governed
    }
    return place_rows(
        restore_saved_layout(master, saved, restore), misplaced_rows(master, governed)
    )


def _with_placement(work: _Work, step: UndoStep) -> UndoStep:
    """배치 편집이 잠긴 회차면 조작 뒤 배치를 탭 제출과 같은 판정으로 맞추고 그 칸을 그 조작의 역
    patch 에 더한다 — 되돌리면 조작과 함께 돌아간다."""
    if not work.context.layout_lock or not (work.touched & _PLACEMENT_TRIGGERS):
        return step
    after = locked_layout(work.master, work.saved[1], work.renames.units)
    changes: list[tuple[int, str, Any, Any]] = []
    for column in SCENARIO_LAYOUT_COLUMNS:
        if column not in work.master.columns or column not in after.columns:
            continue
        pairs = zip(work.master[column].tolist(), after[column].tolist(), strict=True)
        for position, (left, right) in enumerate(pairs):
            if cell_text(left) != cell_text(right):
                changes.append((position, column, left, right))
    if not changes:
        return step
    known = {(position, column) for position, column, _ in step.master}
    extra = tuple(
        (position, column, left)
        for position, column, left, _ in changes
        if (position, column) not in known
    )
    for position, column, _, right in changes:
        _store(work.master, position, column, right)
    work.changed[1] = True
    note = PLACED_TOAST.format(count=len({position for position, *_ in changes}))
    if work.toast_fresh and work.toast:
        work.toast = f"{work.toast} · {note}"
    else:
        work.say(note)
    return replace(step, master=step.master + extra)


DELETE_TOAST: Final = "{count:,}대 지울 목록에 넣음"
DELETE_NEW_TOAST: Final = "새 호기 {count:,}대 뺌"
# base 가 바뀌어 버린 op 의 글 — 까닭은 화면이 가른다(`apply_ops` 의 `dropped_toast`). 제 「리비전
# 저장」 직전 편집본에 그린 op 는 버리지 않고 저장본 위에 얹으므로(설비 마스터 탭 제 저장 이음) 그
# 까닭은 적지 않는다.
DROPPED_TOAST: Final = (
    "편집본을 다시 세운 뒤라(모두 버리기·설비 시나리오 불러오기 등) 그 전에 보낸 고침 "
    "{count}건은 반영하지 않았습니다"
)
FOREIGN_DROPPED_TOAST: Final = (
    "다른 사용자가 저장해 편집본을 다시 세운 뒤라 그 전에 보낸 고침 {count}건은 반영하지 않았습니다"
)
UNDO_EMPTY_TOAST: Final = "되돌릴 고침이 없습니다"


def _delete_toast(saved: int, new: int) -> str:
    """지우기 칸 머리 글 — 저장본 호기는 지울 목록에 들고 새 호기는 바로 빠진다(`_delete`). 섞이면
    값 그대로 둘을 잇는다."""
    parts = []
    if saved:
        parts.append(DELETE_TOAST.format(count=saved))
    if new:
        parts.append(DELETE_NEW_TOAST.format(count=new))
    return " · ".join(parts)


def _paste_toast(lines: int, changed: int, cut: int, skipped: int) -> str:
    text = f"붙여넣기 {lines:,}줄 → {changed:,}칸 바뀜"
    if cut:
        text += f" · 표 끝을 넘은 {cut:,}줄은 버림"
    if skipped:
        text += f" · 넣지 못한 칸 {skipped:,}개"
    return text


def _cell_op(work: _Work, op: Mapping[str, Any]) -> UndoStep | None:
    row_id, column, text = op.get("id"), op.get("col"), op.get("text")
    if not isinstance(row_id, str) or not isinstance(column, str) or not isinstance(text, str):
        work.refused += 1
        return None
    patch = _Patch()
    index = work.index()
    if column == EQUIPMENT_ID_COLUMN:
        if _rename(work, patch, index, row_id, text) < 0:
            work.refused += 1
        return patch.step(f"{column} 고침")
    shared = _write_shared(work, patch, index, _module_flags(work.master), [(row_id, column, text)])
    if shared.skipped:
        work.refused += 1
    if shared.refusals:
        work.say(" · ".join(shared.refusals))
    elif shared.spread:
        work.say(_group_toast(shared.spread[0][0]))
    return patch.step(f"{column} 고침")


def _paste_op(work: _Work, op: Mapping[str, Any]) -> UndoStep | None:
    ids, columns, rows = _texts(op.get("ids")), _texts(op.get("cols")), op.get("rows")
    if ids is None or columns is None or not isinstance(rows, list):
        work.refused += 1
        return None
    patch = _Patch()
    index = work.index()
    skipped = int(op["skipped"]) if isinstance(op.get("skipped"), int) else 0
    cells = [
        (row_id, column, text)
        for row_id, line in zip(ids, rows, strict=False)
        if isinstance(line, list)
        for column, text in zip(columns, line, strict=False)
        if isinstance(text, str)
    ]
    shared = _write_shared(work, patch, index, _module_flags(work.master), cells)
    work.refused += len(shared.refusals)
    cut = int(op["cut"]) if isinstance(op.get("cut"), int) else 0
    toast = _paste_toast(len(rows) + cut, shared.changed, cut, skipped + shared.skipped)
    work.say(toast + _shared_tail(shared))
    return patch.step("붙여넣기")


def _set_op(work: _Work, op: Mapping[str, Any]) -> UndoStep | None:
    ids, column, text = _texts(op.get("ids")), op.get("col"), op.get("text")
    if ids is None or not isinstance(column, str) or not isinstance(text, str):
        work.refused += 1
        return None
    patch = _Patch()
    index = work.index()
    cells = [(row_id, column, text) for row_id in dict.fromkeys(ids)]
    shared = _write_shared(work, patch, index, _module_flags(work.master), cells)
    work.refused += shared.skipped
    work.say(f"값 넣기 — {shared.changed:,}칸 바뀜" + _shared_tail(shared))
    return patch.step("값 넣기")


def _shift_op(work: _Work, op: Mapping[str, Any]) -> UndoStep | None:
    ids, days = _texts(op.get("ids")), _days(op.get("days"))
    if ids is None or days is None:
        work.refused += 1
        return None
    patch = _Patch()
    changed = _shift_dates(work, patch, ids, days)
    work.say(f"날짜 밀기 — {changed:,}칸 바뀜")
    return patch.step("날짜 밀기")


def _delete_op(work: _Work, op: Mapping[str, Any]) -> UndoStep | None:
    ids = _texts(op.get("ids"))
    if ids is None:
        work.refused += 1
        return None
    before = work.refused
    index = work.index()
    new = sum(index.is_new(row_id) for row_id in dict.fromkeys(ids))
    step = _delete(work, ids)
    refused = work.refused - before
    if step is not None:
        count = len(step.master_removed) if step.master_removed is not None else 0
        work.say(_delete_toast(count - new, new))
    if refused and work.context.delete_lock:
        text = f"{work.toast} · {work.context.delete_lock}" if step is not None else None
        work.say(text or work.context.delete_lock)
    return step


def _restore_op(work: _Work, op: Mapping[str, Any]) -> UndoStep | None:
    ids = _texts(op.get("ids"))
    if ids is None:
        work.refused += 1
        return None
    before = work.refused
    step = _restore(work, ids)
    skipped = work.refused - before
    restored = len(step.master_added) if step is not None else 0
    text = f"{restored:,}대를 되살렸습니다"
    if skipped:
        text += f" · 같은 설비명이 이미 있어 {skipped:,}대는 건너뜀"
    work.say(text)
    return step


# 「이 시나리오에 넣기」 로 넣은 호기를 되돌릴 때 사람이 적거나 고친 비가동 — 남으면 저장 때 그
# 호기가 다시 든다.
REVERT_DOWNTIME_LEFT: Final = "비가동 {count:,}건은 그대로 둡니다 — 저장하면 이 시나리오에 듭니다"


def _revert_op(work: _Work, op: Mapping[str, Any]) -> UndoStep | None:
    row_id, column = op.get("id"), op.get("col")
    if not isinstance(row_id, str) or (column is not None and not isinstance(column, str)):
        work.refused += 1
        return None
    patch = _Patch()
    name = work.index().live.get(row_id)
    label = _unit_name(work, name) if name is not None else ""
    result = _revert(work, patch, row_id, column)
    if result.restored:
        restored = len(result.step.master_added) if result.step is not None else 0
        work.say(f"{restored:,}대를 되살렸습니다")
        return result.step
    if result.dropped:
        if result.step is not None:
            work.say(f"새 호기 {with_object_particle(label)} 뺐습니다")
        return result.step
    where = f"{label} {column}" if column is not None else label
    text = (
        f"저장본 값으로 되돌림 — {where} {result.cells:,}칸"
        if result.cells or result.together
        else ""
    )
    if result.together:
        text += GROUP_TAIL.format(groups=1, cells=result.together)
    if result.kept:
        kept = f"{MODULE_LOCK_REASON} — {result.kept:,}칸은 그대로 둡니다"
        text = f"{text} · {kept}" if text else kept
    if result.downtime_left:
        left = REVERT_DOWNTIME_LEFT.format(count=result.downtime_left)
        text = f"{text} · {left}" if text else left
    if text:
        work.say(text)
    return patch.step("되돌림")


OFFICIAL_TOAST: Final = (
    "공식 자리로 되돌렸습니다 — {count:,}대(저장하면 이 설비 시나리오의 배치 차이에서 빠집니다)"
)


def _official_op(work: _Work, op: Mapping[str, Any]) -> UndoStep | None:
    """「공식 자리로 되돌리기」(가정 설비 시나리오 — 설계 13-1): 그 호기(모듈이면 Main 설비 묶음
    통째)의 배치 일곱 칸을 공식 값으로. 모듈 묶음 좌표 잠금은 보지 않는다 — 묶음 통째로 돌리므로
    바둑판이 공식 그대로다."""
    row_id = op.get("id")
    places = work.context.official_places
    if not isinstance(row_id, str) or not places:
        work.refused += 1
        return None
    index = work.index()
    parents = (
        [cell_text(value) for value in work.master[PARENT_EQUIPMENT_COLUMN].tolist()]
        if PARENT_EQUIPMENT_COLUMN in work.master.columns
        else [""] * len(work.master)
    )
    names = _official_names(index, parents, places, row_id)
    if not names:
        work.refused += 1
        return None
    patch = _Patch()
    origins = {index.saved_name(other): other for other in index.live if other in index.saved}
    moved = 0
    for name in names:
        target = origins.get(name)
        if target is None:
            continue
        position = index.live[target]
        changed = False
        for column, value in zip(
            SCENARIO_LAYOUT_COLUMNS, _official_values(work, name), strict=True
        ):
            if column not in work.master.columns:
                continue
            _set_overlay(work, patch, overlay_key(target, column), None)
            changed = _set_master(work, patch, position, column, value) or changed
        moved += int(changed)
    work.say(OFFICIAL_TOAST.format(count=moved))
    return patch.step("공식 자리로 되돌리기")


def _official_values(work: _Work, name: str) -> tuple[object, ...]:
    """그 호기의 공식 일곱 칸 — 원래 값(`official_cells`)이 견줄 꼴(`official_places`)과 맞으면
    원래 값, 아니면 견줄 꼴(GridContext 설명)."""
    place = work.context.official_places[name]
    cells = work.context.official_cells.get(name)
    if cells is not None and len(cells) == len(SCENARIO_LAYOUT_COLUMNS):
        if place_of(dict(zip(SCENARIO_LAYOUT_COLUMNS, cells, strict=True))) == place:
            return tuple(cells)
    return tuple(place)


INCLUDED_TOAST: Final = "공식 일정으로 {count:,}대를 이 시나리오에 넣었습니다"
INCLUDED_BLANK_TOAST: Final = "빈 일정으로 {count:,}대를 이 시나리오에 넣었습니다"
INCLUDED_DOWNTIME_TAIL: Final = " · 비가동 {count:,}건"
INCLUDED_BLANK_TAIL: Final = " · 공식에도 일정이 없는 {count:,}대는 빈 일정"
# 기존설비 · 보관 호기는 반입일정이 비어도 보유로 센다(`equipment_availability` 의 보유 판정).
INCLUDED_COUNTED_TAIL: Final = " · 날짜 없이 바로 셈에 드는 기존 · 보관 호기 {count:,}대"
INCLUDED_NOTHING: Final = "고른 호기 가운데 일정 없음 호기가 없습니다"


def _include_op(work: _Work, op: Mapping[str, Any]) -> UndoStep | None:
    """「이 시나리오에 넣기」(`{"op": "include", "ids": [...]}`) — 일정 없음 호기를 공식 설비
    시나리오의 그 호기 일정 일곱 칸 · 비가동으로 채워 넣는다(공식에도 없으면 빈 일정). 이미 적은 칸
    (못 읽은 글 포함)과 같은 비가동(유형 · 시작일)은 그대로 둔다 — 사람이 친 값을 덮지 않는다. 낡은
    세션은 일정 칸처럼 막는다."""
    ids = _texts(op.get("ids"))
    if ids is None:
        work.refused += 1
        return None
    context = work.context
    if context.stale_lock:
        work.refused += len(ids)
        work.say(context.stale_lock)
        return None
    index = work.index()
    targets: dict[str, int] = {}
    for row_id in dict.fromkeys(ids):
        name = index.saved_name(row_id)
        if row_id in index.live and name in context.unscheduled and name not in work.included:
            targets[str(name)] = index.live[row_id]
    if not targets:
        work.refused += len(ids)
        work.say(INCLUDED_NOTHING)
        return None
    patch = _Patch()
    rows: list[dict[str, Any]] = []
    copied: set[CopiedDowntime] = set()
    held = work.downtime.to_dict(orient="records")
    counted = 0
    for saved_name, position in targets.items():
        for column, value in zip(
            SCENARIO_SCHEDULE_COLUMNS, context.include_cells.get(saved_name, ()), strict=False
        ):
            typed = cell_text(work.master.iat[position, _loc(work.master, column)])
            if not typed and overlay_key(index.ids[position], column) not in work.overlay:
                _set_master(work, patch, position, column, value)
        name = _unit_name(work, position)
        present = _downtime_marks(
            row for row in held if cell_text(row.get(EQUIPMENT_ID_COLUMN)) == name
        )
        for row in context.include_downtime.get(saved_name, ()):
            mark = (cell_text(row.get("비가동유형")), cell_text(row.get("시작일")))
            if mark not in present:
                rows.append({**row, EQUIPMENT_ID_COLUMN: name})
                copied.add((saved_name, *mark))
        counted += int(_counted_without_dates(work, position))
    if rows:
        start = len(work.downtime)
        piece = pd.DataFrame(rows).reindex(columns=work.downtime.columns)
        piece = piece.astype(work.downtime.dtypes.to_dict())
        work.downtime = _insert_row(work.downtime, start, piece)
        patch.downtime_added = tuple(range(start, start + len(piece)))
        work.changed[2] = True
    patch.included = work.include((work.included | set(targets), work.copied | copied))
    blank = sum(1 for name in targets if name not in context.include_cells)
    if blank == len(targets):
        text = INCLUDED_BLANK_TOAST.format(count=len(targets))
    else:
        text = INCLUDED_TOAST.format(count=len(targets))
        text += INCLUDED_DOWNTIME_TAIL.format(count=len(rows)) if rows else ""
        text += INCLUDED_BLANK_TAIL.format(count=blank) if blank else ""
    text += INCLUDED_COUNTED_TAIL.format(count=counted) if counted else ""
    work.say(text)
    return patch.step("이 시나리오에 넣기")


def _counted_without_dates(work: _Work, position: int) -> bool:
    """반입일정 없이도 넣는 순간 보유로 세는 호기인가(기존설비 · 보관유무 Y)."""
    row = work.master.iloc[position]
    return not cell_text(row.get(ARRIVAL_DATE_COLUMN)) and "Y" in (
        cell_text(row.get("기존설비여부")),
        cell_text(row.get(STORAGE_FLAG_COLUMN)),
    )


ADDED_TOAST: Final = "{name} 표 맨 위에 넣었습니다 (리비전 저장 때 함께 저장)"
# 가정 설비 시나리오 편집 회차(설계 Q1) — 새 호기의 자리는 그 시나리오의 배치 차이로 가고 공식
# 배치에서는 자리 없이(있는 묶음에 드는 모듈은 그 묶음의 동·층) 들어간다.
ADDED_OVERLAY_NOTE: Final = (
    "공식 배치에는 자리 없이 들어갑니다(있는 묶음에 드는 모듈은 그 묶음의 동·층)"
)


def draft_seq_of(op: Mapping[str, Any]) -> int:
    """「호기 추가」 op 의 초안 번호(`draftSeq` — 없거나 꼴이 다르면 0)."""
    seq = op.get("draftSeq")
    return seq if isinstance(seq, int) and not isinstance(seq, bool) and seq > 0 else 0


def _add_op(work: _Work, op: Mapping[str, Any]) -> UndoStep | None:
    """「호기 추가」(`{"op": "add", "draftSeq", "draft": [39칸 글]}` — 개편 명세 4-6 나). 받은
    초안을 `new_unit_check` 로 다시 보고(업무 검증은 늘 파이썬) 막히면 넣지 않고 그 까닭을
    자리 거부 글로, 아니면 편집본 설비 마스터 **끝**에 한 줄을 잇고(행 차례는 공통 대장 내용 —
    `_common_digest`) 불러온 목록 맨 위에 둔다.

    `draftSeq` 가 세션 초안 번호(`GridState.draft_seq` — 넣을 때마다 그 번호 + 1 로 오른다)보다
    작으면 말없이 버린다(개편 명세 6-4): 같은 초안을 두 번 누른 둘째 op 가 이름 겹침으로 거부되어
    첫 op 의 성공 알림을 덮지 않게, 가져오기 뒤 옛 초안이 들어가지 않게."""
    texts = draft_texts(op.get("draft"))
    if texts is None:
        work.refused += 1
        return None
    seq = draft_seq_of(op)
    if seq < work.draft_seq:
        return None
    check = new_unit_check(
        texts,
        frames=(work.baseline, work.master, work.downtime),
        saved_master=work.saved[1],
        renames=work.renames,
        context=work.context,
    )
    if check.blocked or check.row is None:
        work.refused += 1
        work.say(check.hint)
        return None
    position = len(work.master)
    work.master = _insert_row(work.master, position, check.row.astype(work.master.dtypes.to_dict()))
    work.changed[1] = True
    work.touched.add(_ROWS)
    row_id = work.index().ids[position]
    work.loaded = [row_id, *(item for item in work.loaded if item != row_id)]
    work.added.append((row_id, check.name))
    work.draft_seq = max(work.draft_seq, seq + 1)
    text = ADDED_TOAST.format(name=with_object_particle(check.name))
    if not work.context.official and not work.context.layout_lock:
        text += f" · {ADDED_OVERLAY_NOTE}"
    work.say(text)
    return UndoStep(label=f"새 호기 {check.name}", kind="rows", master_added=(position,))


def _undo_op(work: _Work) -> None:
    """맨 위 단계 하나를 되돌린다(「저장 전 변경」 의 「한 단계 되돌리기」)."""
    if not work.undo:
        work.say(UNDO_EMPTY_TOAST)
        return
    step = work.undo.pop()
    _apply_inverse(work, step)
    work.say(f"되돌림: {step.label}")


# 「붙인 새 이름은 새 줄로」(개편 views-18 paste-new-unit (가) — React 판 설비 마스터만 보낸다, 지금
# grid.js 는 이 op 를 보내지 않아 지금 앱 그대로). 설비명 열부터 붙인 덩이 가운데 설비 마스터
# 어디에도 없는 이름의 줄.
PASTE_NEW_TOAST: Final = "새 호기 {count:,}대를 붙여 넣었습니다 (리비전 저장 때 함께 저장)"
PASTE_NEW_REFUSED: Final = "붙인 새 설비명 {count:,}개는 넣지 않았습니다 — {names}"


def _paste_new_op(work: _Work, op: Mapping[str, Any]) -> UndoStep | None:
    """붙인 새 이름 줄을 새 호기 줄로 넣는다(`{"op": "paste_new", "drafts": [[39칸 글], …]}` —
    views-18). 줄마다 「호기 추가」 와 같은 판정(`new_unit_check`)으로 보되, 설비명 규칙(빈 이름 ·
    겹침 · 대소문자만 다름 — `check_new_unit_name`)에 걸린 줄만 넣지 않고(그 이름을 한 줄로 알림),
    필수 칸(공정소분류 · Y/N 칸)이 빈 줄이나 칸 오류가 있는 줄은 **거절하지 않고** 넣는다 — 저장
    검사의 오류 칸(빨간 칸 · 「고칠 칸」 · 「리비전 저장」 막음)으로 남는다(「호기 추가」 는 막힌
    초안을 거절한다). 새 호기를 막는 회차(`new_rows_locked`)면 하나도 넣지 않는다. 넣은 줄은 편집본
    설비 마스터 끝에 잇고 불러온 목록 맨 위에 둔다(「호기 추가」 와 같음). 되돌리기 한 단계."""
    raw = op.get("drafts")
    drafts = [draft_texts(item) for item in raw] if isinstance(raw, list) else []
    if not drafts:
        work.refused += 1
        return None
    if work.context.new_rows_locked:
        work.refused += len(drafts)
        work.say(work.context.stale_lock or NEW_ROWS_LOCK_REASON)
        return None
    positions: list[int] = []
    refused: list[str] = []
    for texts in drafts:
        if texts is None:
            work.refused += 1
            continue
        check = new_unit_check(
            texts,
            frames=(work.baseline, work.master, work.downtime),
            saved_master=work.saved[1],
            renames=work.renames,
            context=work.context,
        )
        name = check.values[NAME_INDEX].strip()
        if EQUIPMENT_ID_COLUMN in check.errors:
            work.refused += 1
            refused.append(name or "빈 설비명")
            continue
        row = check.row
        if row is None:
            cells: dict[str, Any] = {}
            for column in EQUIPMENT_COLUMNS:
                if column == EQUIPMENT_ID_COLUMN:
                    continue
                parsed = coerce_master_cell(column, check.values[COLUMN_INDEX[column]])
                cells[column] = None if isinstance(parsed, CellParseError) else parsed
            row = _draft_row(work.master, {**cells, EQUIPMENT_ID_COLUMN: name})
        position = len(work.master)
        work.master = _insert_row(work.master, position, row.astype(work.master.dtypes.to_dict()))
        positions.append(position)
        row_id = work.index().ids[position]
        work.loaded = [row_id, *(item for item in work.loaded if item != row_id)]
        work.added.append((row_id, name))
    texts_out: list[str] = []
    if positions:
        work.changed[1] = True
        work.touched.add(_ROWS)
        texts_out.append(PASTE_NEW_TOAST.format(count=len(positions)))
    if refused:
        shown = ", ".join(refused[:3]) + (f" 외 {len(refused) - 3:,}개" if len(refused) > 3 else "")
        texts_out.append(PASTE_NEW_REFUSED.format(count=len(refused), names=shown))
    if texts_out:
        work.say(" · ".join(texts_out))
    if not positions:
        return None
    return UndoStep(
        label=f"새 호기 {len(positions):,}대 붙여넣기",
        kind="rows",
        master_added=tuple(positions),
    )


_OPS = {
    "cell": _cell_op,
    "paste": _paste_op,
    "set": _set_op,
    "shift": _shift_op,
    "delete": _delete_op,
    "restore": _restore_op,
    "revert": _revert_op,
    "official": _official_op,
    "include": _include_op,
    "add": _add_op,
    "paste_new": _paste_new_op,
}
OP_NAMES: Final = frozenset({*_OPS, "undo"})


def apply_ops(
    state: GridState,
    ops: Sequence[Mapping[str, Any]],
    context: GridContext,
    *,
    dropped_toast: str = DROPPED_TOAST,
) -> GridApplied:
    """출납 op 를 차례대로 편집본에 얹는다(`pending_ops` 가 고른 것).

    `base` 가 지금 편집본의 `context.base` 와 다른 op 는 반영하지 않고 버린다 — 다시 세운 편집본
    위에 옛 편집을 얹지 않는다(그 수는 결과 글 한 줄 — 글은 부르는 쪽이 까닭을 가려
    `dropped_toast` 로 준다). 잠긴 칸·지운 표시 줄·낡은 세션의 저장본 호기
    지우기는 브라우저가 막아도 여기서 한 번 더 막는다. 배치 편집이 잠긴
    회차(`context.layout_lock`)면 이름·묶음·배치·행을 바꾼 op 뒤마다 배치를 탭 제출과 같은 판정으로
    맞춘다(`locked_layout`). 내용이 그대로면 `changed` 가 거짓이다(세대를 올리지 않는다).
    """
    work = _Work(
        baseline=state.frames[0],
        master=state.frames[1].reset_index(drop=True).copy(),
        downtime=state.frames[2].reset_index(drop=True).copy(),
        saved=state.saved,
        renames=state.renames,
        overlay=dict(state.overlay),
        undo=list(state.undo),
        loaded=list(state.loaded),
        context=context,
        draft_seq=state.draft_seq,
        included=state.included,
        copied=state.copied,
    )
    for op in ops:
        if op.get("base") != context.base:
            work.dropped += 1
            continue
        name = op.get("op")
        work.toast_fresh = False
        work.touched = set()
        if name == "undo":
            _undo_op(work)
            continue
        handler = _OPS.get(str(name))
        if handler is None:
            work.refused += 1
            continue
        renamed_before = work.rename_count
        step = handler(work, op)
        if step is not None:
            work.undo = list(push_undo(work.undo, _with_placement(work, step)))
        if work.rename_count > renamed_before:
            # 이름을 바꾸면 행 조각을 든 앞 단계는 옛 이름을 지녀 버린다(그 단계까지 함께).
            work.undo = list(after_row_steps(work.undo))
    if work.dropped:
        dropped = dropped_toast.format(count=work.dropped)
        work.toast = f"{work.toast} · {dropped}" if work.toast else dropped
    frames: Frames = (work.baseline, work.master, work.downtime)
    changed = (
        any(work.changed) or work.overlay_changed or work.renames_changed or work.included_changed
    )
    new_state = GridState(
        frames=frames if changed else state.frames,
        saved=state.saved,
        renames=work.renames,
        overlay=work.overlay,
        undo=tuple(work.undo),
        loaded=tuple(work.loaded),
        included=work.included,
        copied=work.copied,
    )
    return GridApplied(
        state=new_state,
        changed=changed,
        frames_changed=(work.changed[0], work.changed[1], work.changed[2]),
        toast=work.toast,
        moved=dict(work.moved),
        renamed=dict(work.renamed),
        dropped=work.dropped,
        refused=work.refused,
        added=tuple(work.added),
        inserted=tuple(row_id for row_id in dict.fromkeys(work.inserted) if row_id in work.loaded),
    )


def whole_step(label: str, state: GridState) -> UndoStep:
    """통째 단계(엑셀·CSV 「편집본에 넣기」) — 옛 세 표·칸 초안·이름 지도·불러온 목록을 통째로
    든다."""
    baseline, master, downtime = state.frames
    return UndoStep(
        label=label,
        kind="whole",
        frames=(baseline.copy(), master.copy(), downtime.copy()),
        overlay=tuple((key, text) for key, text in state.overlay.items()),
        renames=state.renames,
        loaded=state.loaded,
        included=(state.included, state.copied),
    )
