# Purpose: 설비 시나리오 리비전 둘의 호기별 날짜 · 한쪽에만 있는 호기 · 공정×월 가용 차이를 낸다.

"""두 설비 시나리오 리비전의 일정 견주기.

두 리비전을 **모두 지금 공통 대장에 얹은** 한 벌(`MergedView`)끼리 견준다. 호기는 이름이 아니라
호기 키로 맞물린 채 들어오므로 이름을 바꾼 호기도 한 줄이고, 공정 · 사용기준 같은 공통 칸은 양쪽이
늘 같다 — 남는 차이는 일정 리비전이 든 것뿐이다. 기준(`base`)에서 견줄 쪽(`other`)으로 본 차이다.

- **날짜 차이**(`CHANGE_COLUMNS`) — 양쪽에 일정이 있는 호기의 다른 칸마다 한 줄. 날짜 여섯은 날 수,
  비가동은 같은 유형끼리 시작일이 가까운 것부터 짝지어 시작 · 종료가 옮긴 날 수를 낸다. 시나리오
  메모 · 비가동 상세사유 · 비고만 다른 줄은 `날짜` 가 거짓이다.
- **한쪽에만**(`ONE_SIDED_COLUMNS`) — 한쪽 리비전에만 일정 행이 있는 호기와 그 날짜 여섯.
- **가용 차이**(`AVAILABILITY_COLUMNS`) — 공정 × 달 설비 일정 기준 가용대수(환산)에서 **그
  리비전의** 입력 비가동을 뺀 값의 차이. 필요 단축 일정 · 공정 Capa 상세와 같은 셈이고, 차이 가운데
  입력 비가동 때문인 몫(`입력비가동몫`)을 함께 낸다. 값이 같은 칸은 싣지 않는다.

이 모듈은 DB · 화면 · 시나리오 이름을 모른다.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Final, Protocol

import pandas as pd

from capa_simulation.services.equipment_availability import build_equipment_lifecycle_spans
from capa_simulation.services.equipment_contract import (
    CONVERSION_RATIO_COLUMN,
    EQUIPMENT_ID_COLUMN,
    SCENARIO_MEMO_COLUMN,
    SCENARIO_SCHEDULE_DATE_COLUMNS,
)
from capa_simulation.services.equipment_scenario import MergedView, _comparable
from capa_simulation.services.manual_downtime import (
    ManualRow,
    apply_manual_downtime,
    manual_downtime_key,
)
from capa_simulation.services.monthly_equipment_availability import (
    build_monthly_equipment_availability,
    processes_in,
    span_date_range,
)
from capa_simulation.services.process_cutoff import missing_cutoff_processes
from capa_simulation.services.securement_cross_check import dynamic_available_equipment

__all__ = [
    "AVAILABILITY_COLUMNS",
    "BASE_SIDE",
    "CHANGE_COLUMNS",
    "DOWNTIME_ITEM",
    "ONE_SIDED_COLUMNS",
    "OTHER_SIDE",
    "ComparedSnapshot",
    "ScenarioComparison",
    "compare_equipment_scenarios",
    "shift_words",
]

PROCESS_COLUMN: Final = "공정소분류"
BASE_SIDE: Final = "기준"
OTHER_SIDE: Final = "견줄 쪽"
DOWNTIME_ITEM: Final = "비가동"
CHANGE_COLUMNS: Final = (
    "설비명",
    "공정",
    "항목",
    BASE_SIDE,
    OTHER_SIDE,
    "일수",
    "차이",
    "한쪽",
    "날짜",
)
"""`일수` 는 견줄 쪽 − 기준(비가동은 시작이 옮긴 날, 시작이 같으면 종료가 옮긴 날), `차이` 는 그 글,
`한쪽` 은 한쪽에만 값이 있을 때 그 쪽(`BASE_SIDE` · `OTHER_SIDE`, 양쪽에 있으면 빈 글)이다."""
ONE_SIDED_COLUMNS: Final = ("설비명", "공정", "있는 쪽", *SCENARIO_SCHEDULE_DATE_COLUMNS)
AVAILABILITY_COLUMNS: Final = (
    "공정",
    "생산계획년월",
    BASE_SIDE,
    OTHER_SIDE,
    "차이",
    "입력비가동몫",
)
# 가용 값의 부동소수 끝자리를 털어 내는 자리(`manual_downtime` 과 같다).
_DECIMALS: Final = 9


class ComparedSnapshot(MergedView, Protocol):
    """견줄 한 벌 — `MergedView` 에 기존 보유대수와 계산 표를 더했다(저장소 `EquipmentSnapshot`)."""

    @property
    def baseline(self) -> pd.DataFrame: ...

    def calculation_frames(self) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]: ...


@dataclass(frozen=True, eq=False)
class ScenarioComparison:
    """견준 결과 — 표 셋과 Cut-off 가 없어 가용을 세지 못한 공정(원본 이름)."""

    changes: pd.DataFrame
    one_sided: pd.DataFrame
    availability: pd.DataFrame
    uncut_processes: tuple[str, ...] = ()

    @property
    def dated_units(self) -> int:
        """날짜(비가동 시작 · 종료 포함)가 하나라도 다른 호기 수."""
        return int(self.changes.loc[self.changes["날짜"], "설비명"].nunique())

    @property
    def noted_units(self) -> int:
        """날짜는 모두 같고 메모 · 사유만 다른 호기 수."""
        return int(self.changes["설비명"].nunique()) - self.dated_units


def compare_equipment_scenarios(
    base: ComparedSnapshot,
    other: ComparedSnapshot,
    *,
    base_manual: Sequence[ManualRow],
    other_manual: Sequence[ManualRow],
    cutoff: pd.DataFrame,
    months: Sequence[int],
) -> ScenarioComparison:
    """두 한 벌을 견준다. **같은 공통 대장**과 합친 것이어야 한다(호기 키 쌍이 같다 — 다르면
    `ValueError`)."""
    if tuple(base.unit_key_pairs) != tuple(other.unit_key_pairs):
        raise ValueError("두 한 벌의 공통 대장이 달라 일정을 견줄 수 없습니다.")
    before, after = base.calculation_frames(), other.calculation_frames()
    left = _monthly_available(before, base_manual, cutoff, months)
    # 일정 · 비가동이 같은 두 리비전(입력 비가동만 다름)은 구간을 두 번 만들지 않는다.
    same = before[1].equals(after[1]) and before[2].equals(after[2])
    right = _monthly_available(
        after, other_manual, cutoff, months, schedule_only=left.schedule_only if same else None
    )
    owned = {
        name
        for frames in (before, after)
        for name in processes_in(frames[1].loc[:, [PROCESS_COLUMN]], frames[0])
    }
    return ScenarioComparison(
        changes=_changes(base, other),
        one_sided=_one_sided(base, other),
        availability=_availability_difference(left, right),
        uncut_processes=tuple(missing_cutoff_processes(owned, cutoff)),
    )


def shift_words(days: int) -> str:
    """옮긴 날 수의 글 — 방향은 낱말, 양은 양수(「44일 늦음」 · 「3일 빠름」). 0 은 빈 글."""
    if not days:
        return ""
    return f"{abs(days):,}일 {'늦음' if days > 0 else '빠름'}"


# ── 호기별 날짜 ─────────────────────────────────────────────────────────────────────


def _changes(base: MergedView, other: MergedView) -> pd.DataFrame:
    """양쪽에 일정이 있는 호기의 다른 칸 — 공통 행 차례, 호기 안에서는 날짜 여섯 → 비가동 → 메모."""
    apart = base.unscheduled_units | other.unscheduled_units
    left, right = base.equipment, other.equipment
    before_events = _events(base.downtime)
    after_events = _events(other.downtime)
    rows: list[dict[str, Any]] = []
    columns = [*SCENARIO_SCHEDULE_DATE_COLUMNS, SCENARIO_MEMO_COLUMN]
    for name, process, old, new in zip(
        left[EQUIPMENT_ID_COLUMN],
        left[PROCESS_COLUMN],
        left.loc[:, columns].itertuples(index=False, name=None),
        right.loc[:, columns].itertuples(index=False, name=None),
        strict=True,
    ):
        unit = str(name)
        if unit in apart:
            continue
        place = {"설비명": unit, "공정": _text(process)}
        for column, was, now in zip(SCENARIO_SCHEDULE_DATE_COLUMNS, old, new, strict=False):
            if _comparable(was) != _comparable(now):
                rows.append({**place, "항목": column, **_date_change(was, now)})
        for kind, was_event, now_event in _paired_events(
            before_events.get(unit, ()), after_events.get(unit, ())
        ):
            rows.append(
                {**place, "항목": f"{DOWNTIME_ITEM} {kind}", **_event_change(was_event, now_event)}
            )
        if _comparable(old[-1]) != _comparable(new[-1]):
            rows.append(
                {
                    **place,
                    "항목": SCENARIO_MEMO_COLUMN,
                    BASE_SIDE: _comparable(old[-1]),
                    OTHER_SIDE: _comparable(new[-1]),
                    "일수": None,
                    "차이": "",
                    "한쪽": _lone_side(_comparable(old[-1]), _comparable(new[-1])),
                    "날짜": False,
                }
            )
    frame = pd.DataFrame(rows, columns=list(CHANGE_COLUMNS))
    frame["일수"] = frame["일수"].astype("Int64")
    frame["날짜"] = frame["날짜"].astype("bool")
    return frame


def _date_change(was: Any, now: Any) -> dict[str, Any]:
    days = _days(was, now)
    return {
        BASE_SIDE: _comparable(was),
        OTHER_SIDE: _comparable(now),
        "일수": days,
        "차이": shift_words(days or 0),
        "한쪽": _lone_side(_comparable(was), _comparable(now)),
        "날짜": True,
    }


def _lone_side(was: str, now: str) -> str:
    if was and now:
        return ""
    return BASE_SIDE if was else OTHER_SIDE


def _days(was: Any, now: Any) -> int | None:
    if pd.isna(was) or pd.isna(now):
        return None
    return int((pd.Timestamp(now).normalize() - pd.Timestamp(was).normalize()).days)


@dataclass(frozen=True)
class _Event:
    """비가동 한 줄 — 유형 · 시작일 · 종료일 · 상세사유 · 비고."""

    kind: str
    start: pd.Timestamp
    end: pd.Timestamp | None
    reason: str
    note: str

    @property
    def span(self) -> str:
        return f"{_comparable(self.start)} ~ {_comparable(self.end)}".rstrip()


def _events(downtime: pd.DataFrame) -> dict[str, tuple[_Event, ...]]:
    grouped: dict[str, list[_Event]] = {}
    for name, kind, start, end, reason, note in zip(
        downtime[EQUIPMENT_ID_COLUMN],
        downtime["비가동유형"],
        downtime["시작일"],
        downtime["종료일"],
        downtime["상세사유"],
        downtime["비고"],
        strict=True,
    ):
        grouped.setdefault(str(name), []).append(
            _Event(
                kind=_comparable(kind),
                start=pd.Timestamp(start),
                end=None if pd.isna(end) else pd.Timestamp(end),
                reason=_comparable(reason),
                note=_comparable(note),
            )
        )
    return {name: tuple(events) for name, events in grouped.items()}


def _paired_events(
    before: Sequence[_Event], after: Sequence[_Event]
) -> list[tuple[str, _Event | None, _Event | None]]:
    """다른 비가동만 (유형, 기준 줄, 견줄 줄) — 똑같은 줄은 걷고, 같은 유형끼리 시작일이 가장 가까운
    것부터 짝짓는다(한쪽이 더 많으면 남는 줄은 한쪽에만 있는 비가동이다)."""
    left, right = list(before), list(after)
    for event in before:
        if event in right:
            right.remove(event)
            left.remove(event)
    pairs: list[tuple[str, _Event | None, _Event | None]] = []
    while True:
        near = min(
            (
                (abs((now.start - was.start).days), was.start, now.start, was, now)
                for was in left
                for now in right
                if was.kind == now.kind
            ),
            key=lambda item: item[:3],
            default=None,
        )
        if near is None:
            break
        was, now = near[3], near[4]
        left.remove(was)
        right.remove(now)
        pairs.append((was.kind, was, now))
    pairs += [(event.kind, event, None) for event in left]
    pairs += [(event.kind, None, event) for event in right]
    return sorted(pairs, key=lambda pair: (pair[0], min(e.start for e in pair[1:] if e)))


def _event_change(was: _Event | None, now: _Event | None) -> dict[str, Any]:
    if was is None or now is None:
        return {
            BASE_SIDE: was.span if was else "",
            OTHER_SIDE: now.span if now else "",
            "일수": None,
            "차이": "",
            "한쪽": BASE_SIDE if was else OTHER_SIDE,
            "날짜": True,
        }
    began = _days(was.start, now.start) or 0
    ended = _days(was.end, now.end)
    words = [f"시작 {shift_words(began)}"] if began else []
    if ended:
        words.append(f"종료 {shift_words(ended)}")
    elif (was.end is None) != (now.end is None):
        words.append("종료일 없어짐" if now.end is None else "종료일 생김")
    texts = [
        _event_text(event, reason=was.reason != now.reason, note=was.note != now.note)
        for event in (was, now)
    ]
    return {
        BASE_SIDE: texts[0],
        OTHER_SIDE: texts[1],
        "일수": began or ended or None,
        "차이": " · ".join(words),
        "한쪽": "",
        "날짜": bool(words),
    }


def _event_text(event: _Event, *, reason: bool, note: bool) -> str:
    """비가동 한 줄의 글 — 기간에, 다른 쪽과 다른 사유 · 비고만 잇는다."""
    parts = [event.span]
    if reason and event.reason:
        parts.append(event.reason)
    if note and event.note:
        parts.append(event.note)
    return " · ".join(parts)


# ── 한쪽에만 ────────────────────────────────────────────────────────────────────────


def _one_sided(base: MergedView, other: MergedView) -> pd.DataFrame:
    """한쪽에만 일정이 있는 호기 — 공통 행 차례, 날짜는 있는 쪽의 것."""
    parts = []
    for side, view, missing in (
        (BASE_SIDE, base, other.unscheduled_units - base.unscheduled_units),
        (OTHER_SIDE, other, base.unscheduled_units - other.unscheduled_units),
    ):
        frame = view.equipment
        rows = frame.loc[frame[EQUIPMENT_ID_COLUMN].isin(list(missing))]
        part = rows.loc[:, [EQUIPMENT_ID_COLUMN, PROCESS_COLUMN, *SCENARIO_SCHEDULE_DATE_COLUMNS]]
        part = part.rename(columns={EQUIPMENT_ID_COLUMN: "설비명", PROCESS_COLUMN: "공정"})
        part.insert(2, "있는 쪽", side)
        parts.append(part)
    return pd.concat(parts).sort_index(kind="stable").reset_index(drop=True)


# ── 공정 × 월 가용 ──────────────────────────────────────────────────────────────────


@dataclass(frozen=True, eq=False)
class _Available:
    """한쪽의 공정 × 달 가용(환산) — 일정만으로 낸 값과 입력 비가동을 뺀 값."""

    schedule_only: pd.DataFrame
    applied: pd.DataFrame


def _monthly_available(
    frames: tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame],
    manual: Sequence[ManualRow],
    cutoff: pd.DataFrame,
    months: Sequence[int],
    *,
    schedule_only: pd.DataFrame | None = None,
) -> _Available:
    baseline, equipment, downtime = frames
    if schedule_only is None:
        span = span_date_range(months, cutoff) if months else None
        spans = (
            pd.DataFrame()
            if span is None
            else build_equipment_lifecycle_spans(
                equipment, downtime, start_date=span[0], end_date=span[1], with_unit_share=True
            )
        )
        ratios = {
            str(unit).strip(): float(ratio)
            for unit, ratio in zip(
                equipment[EQUIPMENT_ID_COLUMN], equipment[CONVERSION_RATIO_COLUMN], strict=True
            )
            if pd.notna(ratio)
        }
        schedule_only = dynamic_available_equipment(
            build_monthly_equipment_availability(
                spans, baseline, cutoff, months, conversion_ratios=ratios
            ),
            weighted=True,
        )
    applied, _ = apply_manual_downtime(schedule_only, manual_downtime_key(manual, months))
    return _Available(schedule_only=schedule_only, applied=applied)


def _availability_difference(left: _Available, right: _Available) -> pd.DataFrame:
    """값이 다른 (공정, 달)만 — 한쪽에 줄이 없으면 그 공정 · 달에 셀 설비가 없는 것이라 0 이다."""
    values = pd.concat(
        {
            BASE_SIDE: _by_month(left.applied),
            OTHER_SIDE: _by_month(right.applied),
            "base_schedule": _by_month(left.schedule_only),
            "other_schedule": _by_month(right.schedule_only),
        },
        axis=1,
    ).fillna(0.0)
    values["차이"] = (values[OTHER_SIDE] - values[BASE_SIDE]).round(_DECIMALS)
    schedule = (values["other_schedule"] - values["base_schedule"]).round(_DECIMALS)
    values["입력비가동몫"] = (values["차이"] - schedule).round(_DECIMALS)
    result = values.loc[values["차이"].ne(0)].sort_index().reset_index()
    result["생산계획년월"] = result["생산계획년월"].astype("int64")
    return result.loc[:, list(AVAILABILITY_COLUMNS)]


def _by_month(available: pd.DataFrame) -> pd.Series:
    return available.groupby(["공정", "생산계획년월"])["가용대수"].sum().astype("float64")


def _text(value: Any) -> str:
    return _comparable(value).strip()
