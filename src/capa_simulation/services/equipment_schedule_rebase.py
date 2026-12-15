# Purpose: 남의 저장 뒤 고치던 설비 일정 편집(일정 일곱 칸·비가동 줄)을 새 저장본 위에 옮긴다.

"""설비 일정 편집 다시 얹기(설비 시나리오 2단계).

남이 공통 대장만 저장했거나 다른 시나리오의 「함께 넣기」 만 들어왔을 때, 저장하지 않은 **일정 쪽**
편집(날짜 여섯·시나리오 메모 칸과 비가동 줄의 더함·고침·지움)을 새 저장본 위에 옮겨 남긴다. 옮겨도
되는 때인지는 부르는 쪽이 가린다 — 이 모듈은 DB·화면을 모른다.

- 호기는 **호기 키**로 잇는다(편집본 설비명 → 옛 저장본 설비명 → 키 → 새 저장본 설비명). 남이 그
  사이 이름을 바꾼 호기도 따라가고, 저장하지 않은 내 이름 바꿈이 있어도 같은 호기로 읽는다.
- 남이 지운 호기(새 저장본에 키가 없음)의 편집은 버리고 그 수와 설비명을 돌려준다.
- 일정 칸의 못 읽은 글(「9월 초」 — 편집본 밖의 칸 초안)도 일정 편집이다. 새 저장본 줄로 옮기고, 그
  칸에 고친 값이 함께 있으면 한 칸으로 센다.
- 비가동은 줄마다 세 갈래로 맞춘다 — 새 저장본 줄에서 내가 지운(고치기 앞) 줄을 빼고 내가
  더한(고친 뒤) 줄을 넣는다. 통째로 갈아 끼우면 「함께 넣기」 가 막 더한 비가동이 사라진다. 같은
  (호기, 유형, 시작일) 줄을 그 사이 남도 더했으면 내 줄이 그 자리에 서고(저장은 그 셋이 겹치면
  거부한다) 대신한 남의 줄 수를 돌려준다 — 저장하면 남의 종료일·사유가 이 시나리오에서 사라진다.
- 어느 호기의 것인지 아직 모르는 비가동 줄(설비명이 빈 줄·대장에 없는 이름)은 친 그대로 남기고 편집
  수에 든다.
- 공통 쪽 편집(공통 칸·이름·새 호기·지운 호기)은 일정 편집이 아니다. 내가 지운 호기·새 호기에 딸린
  비가동 줄도 세지 않는다. 남았는지는 `common_edits_left` 가 말한다.
- 「바뀐 칸」·「바뀐 줄」 은 설비 마스터 표와 같은 견줌이다(`equipment_grid.cell_text` — 날짜 시각
  단위·빈 값의 꼴과 무관). 다시 얹은 수는 새 저장본과 다른 칸·줄 수라 다시 얹은 뒤 화면의 「저장 전
  변경」 이 말하는 수와 같다(남의 저장을 알아챈 그 누름이 더 얹은 칸은 여기서 세지 않는다 — 부르는
  쪽의 결과 글이 말한다).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Final

import pandas as pd

from capa_simulation.services.equipment_contract import (
    DOWNTIME_COLUMNS,
    EQUIPMENT_COLUMNS,
    EQUIPMENT_ID_COLUMN,
    SCENARIO_SCHEDULE_COLUMNS,
)
from capa_simulation.services.equipment_grid import (
    SAVED_PREFIX,
    cell_text,
    grid_index,
    overlay_key,
    overlay_parts,
    store_cell,
)
from capa_simulation.services.space_layout_edit import natural_name_key

_DOWNTIME_VALUES: Final = tuple(
    column for column in DOWNTIME_COLUMNS if column != EQUIPMENT_ID_COLUMN
)
# 비가동 한 줄의 이름(유형, 시작일)이 다섯 칸 글 가운데 선 자리.
_IDENTITY_SPOTS: Final = (_DOWNTIME_VALUES.index("비가동유형"), _DOWNTIME_VALUES.index("시작일"))

# 비가동 한 줄 — (호기 키, 설비명 밖 다섯 칸 글).
Event = tuple[str, tuple[str, ...]]


@dataclass(frozen=True)
class SavedSchedule:
    """저장본 한 벌의 일정 쪽 재료 — 39칸 설비 마스터·비가동 일정·(설비명, 호기 키) 쌍."""

    equipment: pd.DataFrame
    downtime: pd.DataFrame
    unit_key_pairs: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class RebasedSchedule:
    """`rebase_schedule_edits` 의 결과.

    - `equipment`·`downtime` — 다시 얹은 편집본 두 표.
    - `applied` — 다시 얹어 남은 일정 편집 수(새 저장본과 다른 일정 칸 + 바뀐 비가동 줄).
    - `dropped`·`dropped_units` — 남이 지운 호기라 버린 편집 수와 그 편집본 설비명(자연 정렬).
    - `replaced` — 값이 다른 내 비가동 줄이 대신한 남의 새 줄 수(같은 호기·유형·시작일).
    - `names` — 이어진 저장본 호기의 편집본 설비명 → 다시 얹은 표의 설비명.
    - `unread` — 새 저장본 줄로 옮긴 일정 칸의 못 읽은 글(`overlay_key` → 친 글).
    """

    equipment: pd.DataFrame
    downtime: pd.DataFrame
    applied: int = 0
    dropped: int = 0
    dropped_units: tuple[str, ...] = ()
    replaced: int = 0
    names: Mapping[str, str] = field(default_factory=dict)
    unread: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class _CellEdit:
    """한 호기에서 고친 일정 칸 — 값이 바뀐 칸(`columns`)과 못 읽은 글(`unread` — 칸 → 친 글)."""

    key: str
    name: str
    position: int
    columns: tuple[str, ...]
    unread: Mapping[str, str]

    @property
    def count(self) -> int:
        return len({*self.columns, *self.unread})


@dataclass(frozen=True)
class _ScheduleEdits:
    """옛 저장본과 견준 내 일정 편집.

    - `names` — 편집본에 살아 있는 저장본 호기의 키 → 편집본 설비명.
    - `removed`·`added` — 사라진(고치기 앞)·새로 선(고친 뒤) 비가동 줄. `added` 는 편집본 줄 자리.
    - `own` — 내 공통 편집(새 호기·지운 호기)에 딸린 줄의 편집본 줄 자리.
    - `loose` — 설비명이 비었거나 어느 호기의 것도 아닌 줄의 편집본 줄 자리.
    """

    cells: tuple[_CellEdit, ...] = ()
    names: Mapping[str, str] = field(default_factory=dict)
    removed: Counter[Event] = field(default_factory=Counter)
    added: tuple[tuple[Event, int], ...] = ()
    own: tuple[int, ...] = ()
    loose: tuple[int, ...] = ()

    @property
    def count(self) -> int:
        return sum(edit.count for edit in self.cells) + _changed(
            Counter(event for event, _ in self.added), self.removed, loose=len(self.loose)
        )


def _changed(added: Counter[Event], removed: Counter[Event], *, loose: int = 0) -> int:
    """바뀐 줄 수 — 넣음·뺌·고침을 한 줄로 세어 많은 쪽(「비가동 일정 n행 바뀜」 과 같은 셈).
    `loose` 는 호기를 모르는 줄 수(넣은 쪽)다."""
    return max(sum(added.values()) + loose, sum(removed.values()))


def _column_texts(frame: pd.DataFrame, columns: Sequence[str]) -> list[list[str]]:
    """칸마다의 글(계약 칸이 없는 표면 빈 글)."""
    return [
        [cell_text(value) for value in frame[column].tolist()]
        if column in frame.columns
        else [""] * len(frame)
        for column in columns
    ]


def _event_rows(
    downtime: pd.DataFrame, keys: Mapping[str, str]
) -> list[tuple[str | None, tuple[str, ...]]]:
    """비가동 줄마다 (호기 키 — 모르는 설비명이면 None, 다섯 칸 글)."""
    names = [cell_text(value) for value in downtime[EQUIPMENT_ID_COLUMN].tolist()]
    values = zip(*_column_texts(downtime, _DOWNTIME_VALUES), strict=True)
    return [(keys.get(name), row) for name, row in zip(names, values, strict=True)]


def _identity(event: Event) -> tuple[str, str, str]:
    key, values = event
    return key, values[_IDENTITY_SPOTS[0]], values[_IDENTITY_SPOTS[1]]


def _schedule_edits(
    old: SavedSchedule,
    equipment: pd.DataFrame,
    downtime: pd.DataFrame,
    renames: Mapping[str, str],
    unread: Mapping[str, str],
) -> _ScheduleEdits:
    index = grid_index(equipment, old.equipment, renames)
    typed: dict[str, dict[str, str]] = {}
    for spot, text in unread.items():
        row_id, column = overlay_parts(spot)
        if column in SCENARIO_SCHEDULE_COLUMNS:
            typed.setdefault(row_id, {})[column] = text
    saved_keys = {str(name): str(key) for name, key in old.unit_key_pairs}
    now_names = [cell_text(value) for value in equipment[EQUIPMENT_ID_COLUMN].tolist()]
    now = _column_texts(equipment, SCENARIO_SCHEDULE_COLUMNS)
    before = _column_texts(old.equipment, SCENARIO_SCHEDULE_COLUMNS)
    cells: list[_CellEdit] = []
    names: dict[str, str] = {}
    for row_id, position in index.live.items():
        saved_position = index.saved.get(row_id)
        key = saved_keys.get(index.saved_name(row_id) or "")
        if saved_position is None or key is None:
            continue
        names[key] = now_names[position]
        columns = tuple(
            column
            for column, mine, theirs in zip(SCENARIO_SCHEDULE_COLUMNS, now, before, strict=True)
            if mine[position] != theirs[saved_position]
        )
        if columns or row_id in typed:
            cells.append(
                _CellEdit(key, now_names[position], position, columns, typed.get(row_id, {}))
            )
    keys = {name: key for key, name in names.items()}
    left = Counter(
        (key, values)
        for key, values in _event_rows(old.downtime, saved_keys)
        if key is not None and key in names
    )
    added: list[tuple[Event, int]] = []
    own: list[int] = []
    loose: list[int] = []
    known = {*now_names, *saved_keys} - {""}
    event_names = [cell_text(value) for value in downtime[EQUIPMENT_ID_COLUMN].tolist()]
    for position, (key, values) in enumerate(_event_rows(downtime, keys)):
        if key is None:
            (own if event_names[position] in known else loose).append(position)
        elif left[(key, values)] > 0:
            left[(key, values)] -= 1
        else:
            added.append(((key, values), position))
    return _ScheduleEdits(tuple(cells), names, +left, tuple(added), tuple(own), tuple(loose))


def schedule_edit_count(
    old: SavedSchedule,
    equipment: pd.DataFrame,
    downtime: pd.DataFrame,
    renames: Mapping[str, str],
    *,
    unread: Mapping[str, str],
) -> int:
    """저장하지 않은 일정 편집 수 — 고친 일정 칸(값이 바뀌었거나 못 읽은 글이 든 칸) + 바뀐 비가동
    줄(내 새 호기의 것은 뺀다). `renames` 는 저장 안 한 이름 지도(지금 이름 → 저장본 이름), `unread`
    는 못 읽은 칸 글(`overlay_key` → 친 글)이다."""
    return _schedule_edits(old, equipment, downtime, renames, unread).count


def common_edits_left(
    old_equipment: pd.DataFrame,
    equipment: pd.DataFrame,
    renames: Mapping[str, str],
    *,
    ignored: Collection[str] = (),
) -> bool:
    """설비 마스터에 일정 일곱 칸 밖의 편집(공통 칸·이름·새 호기·지운 호기)이 있는가. `ignored` 는
    보지 않을 칸(가정 배치를 다시 얹었으면 배치 일곱 칸)이다."""
    index = grid_index(equipment, old_equipment, renames)
    if index.deleted or any(index.is_new(row_id) for row_id in index.live):
        return True
    skipped = {*SCENARIO_SCHEDULE_COLUMNS, *ignored}
    columns = [column for column in EQUIPMENT_COLUMNS if column not in skipped]
    pairs = [(position, index.saved[row_id]) for row_id, position in index.live.items()]
    return any(
        mine[position] != theirs[saved_position]
        for mine, theirs in zip(
            _column_texts(equipment, columns), _column_texts(old_equipment, columns), strict=True
        )
        for position, saved_position in pairs
    )


def rebase_schedule_edits(
    old: SavedSchedule,
    equipment: pd.DataFrame,
    downtime: pd.DataFrame,
    new: SavedSchedule,
    *,
    renames: Mapping[str, str],
    unread: Mapping[str, str],
    onto: pd.DataFrame | None = None,
    keep_common: bool = False,
) -> RebasedSchedule:
    """편집본(`equipment`·`downtime`)의 일정 편집을 새 저장본(`new`) 위에 다시 얹는다.

    일정 칸은 `onto`(주지 않으면 새 저장본 설비 마스터 — 가정 배치를 먼저 다시 얹은 표를 줄 수
    있다) 위에 넣는다. `keep_common` 은 새 저장본의 설비 마스터가 옛 저장본과 같을 때만
    쓴다(비가동만 들어온 「함께 넣기」) — 편집본 설비 마스터를 공통 편집째 그대로 두고 비가동만
    맞춘다(새 호기에 딸린 줄도 남긴다).
    """
    edits = _schedule_edits(old, equipment, downtime, renames, unread)
    new_names = {str(key): str(name) for name, key in new.unit_key_pairs}
    targets = dict(edits.names) if keep_common else new_names
    base = equipment if keep_common else onto if onto is not None else new.equipment
    result = base.reset_index(drop=True).copy()
    applied, dropped, gone = _lay_cells(edits, equipment, result, new, targets, keep_common)
    events, applied_rows, dropped_rows, gone_rows, replaced = _lay_downtime(
        edits, old, downtime, new, targets, keep_own=keep_common
    )
    return RebasedSchedule(
        equipment=result,
        downtime=events,
        applied=applied + applied_rows,
        dropped=dropped + dropped_rows,
        dropped_units=tuple(sorted(gone | gone_rows, key=natural_name_key)),
        replaced=replaced,
        names={name: targets[key] for key, name in edits.names.items() if key in targets},
        unread={
            overlay_key(SAVED_PREFIX + new_names[edit.key], column): text
            for edit in edits.cells
            if edit.key in new_names
            for column, text in edit.unread.items()
        },
    )


def _lay_cells(
    edits: _ScheduleEdits,
    equipment: pd.DataFrame,
    result: pd.DataFrame,
    new: SavedSchedule,
    targets: Mapping[str, str],
    keep_common: bool,
) -> tuple[int, int, set[str]]:
    """일정 칸 편집을 `result` 에 넣는다 — (다시 얹은 칸 수, 버린 칸 수, 버린 호기)."""
    positions = _first_positions(result)
    saved = _first_positions(new.equipment)
    alive = {str(key): str(name) for name, key in new.unit_key_pairs}
    applied = dropped = 0
    gone: set[str] = set()
    for edit in edits.cells:
        if edit.key not in alive:
            dropped += edit.count
            gone.add(edit.name)
            continue
        standing = set(edit.unread)
        for column in edit.columns:
            value = equipment[column].iat[edit.position]
            if not keep_common:
                store_cell(result, positions[targets[edit.key]], column, value)
            theirs = new.equipment[column].iat[saved[alive[edit.key]]]
            if cell_text(theirs) != cell_text(value):
                standing.add(column)
        applied += len(standing)
    return applied, dropped, gone


def _first_positions(frame: pd.DataFrame) -> dict[str, int]:
    positions: dict[str, int] = {}
    for position, value in enumerate(frame[EQUIPMENT_ID_COLUMN].tolist()):
        positions.setdefault(cell_text(value), position)
    return positions


def _lay_downtime(
    edits: _ScheduleEdits,
    old: SavedSchedule,
    downtime: pd.DataFrame,
    new: SavedSchedule,
    targets: Mapping[str, str],
    *,
    keep_own: bool,
) -> tuple[pd.DataFrame, int, int, set[str], int]:
    """새 저장본 비가동에 내 줄 편집을 얹는다 — (표, 바뀐 줄 수, 버린 줄 수, 버린 호기, 내 줄이
    대신한 남의 줄 수)."""
    old_keys = {str(name): str(key) for name, key in old.unit_key_pairs}
    new_keys = {str(name): str(key) for name, key in new.unit_key_pairs}
    alive = set(new_keys.values())
    known = set(_event_rows(old.downtime, old_keys))
    waiting: dict[tuple[str, str, str], list[tuple[Event, int]]] = {}
    for event, position in edits.added:
        if event[0] in alive:
            waiting.setdefault(_identity(event), []).append((event, position))
    removed = Counter({event: n for event, n in edits.removed.items() if event[0] in alive})
    start = len(new.downtime)
    order: list[tuple[int, str | None]] = []
    before: Counter[Event] = Counter()
    after: Counter[Event] = Counter()
    replaced = 0

    def place(spot: tuple[Event, int]) -> None:
        event, position = spot
        order.append((start + position, targets[event[0]]))
        after[event] += 1

    for position, (key, values) in enumerate(_event_rows(new.downtime, new_keys)):
        if key is None or key not in targets:
            continue
        event = (key, values)
        before[event] += 1
        mine = waiting.get(_identity(event))
        if removed[event] > 0:
            removed[event] -= 1
        elif mine and event not in known:
            replaced += int(mine[0][0] != event)
        else:
            order.append((position, targets[key]))
            after[event] += 1
            continue
        if mine:
            place(mine.pop(0))
    for event, position in edits.added:
        spot = (event, position)
        if spot in waiting.get(_identity(event), ()):
            place(spot)
    own_names = [cell_text(value) or None for value in downtime[EQUIPMENT_ID_COLUMN].tolist()]
    own = sorted((*edits.own, *edits.loose)) if keep_own else edits.loose
    order.extend((start + position, own_names[position]) for position in own)
    lost_added = Counter(event for event, _ in edits.added if event[0] not in alive)
    lost_removed = Counter(
        {event: n for event, n in edits.removed.items() if event[0] not in alive}
    )
    gone = {edits.names[key] for key, _ in (*lost_added, *lost_removed)}
    return (
        _picked_rows(new.downtime, downtime, order),
        _changed(after - before, before - after, loose=len(edits.loose)),
        _changed(lost_added, lost_removed),
        gone,
        replaced,
    )


def _picked_rows(
    saved: pd.DataFrame, mine: pd.DataFrame, order: Sequence[tuple[int, str | None]]
) -> pd.DataFrame:
    """새 저장본 줄과 편집본 줄을 이은 표에서 `order`(자리, 설비명) 차례로 고른다 — 칸 형은 새
    저장본 그대로."""
    columns = list(DOWNTIME_COLUMNS)
    left = saved.loc[:, columns].reset_index(drop=True)
    right = mine.loc[:, columns].reset_index(drop=True).astype(left.dtypes.to_dict())
    pool = left if right.empty else right if left.empty else pd.concat([left, right])
    result = pool.iloc[[position for position, _ in order]].reset_index(drop=True)
    result[EQUIPMENT_ID_COLUMN] = pd.Series(
        [name for _, name in order], index=result.index, dtype=left[EQUIPMENT_ID_COLUMN].dtype
    )
    return result
