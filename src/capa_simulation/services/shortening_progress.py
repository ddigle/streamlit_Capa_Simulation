# Purpose: 필요 단축 일정 기준선과 지금 계획의 호기 결과를 짝지어 시점·단축일수 변동을 낸다.

"""필요 단축 일정 진척 비교(2026-10-08 사용자 요청, 시안 B 「호기마다 과거·현재 두 줄」).

「과거 시점의 필요시점/확보시점 대비 지금 생산성 향상·납기 단축으로 그 시점과 단축 일수가 얼마나
움직였는가」를 낸다. 원인(UPEH·효율·납기·계획)은 보지 않는다 — **날짜가 움직인 것만** 견준다.
Streamlit·DB 를 모르는 순수 함수다. 입력은 같은 목표 하나의 호기 표 두 벌이다.

- 과거: 기준선의 그 목표 호기 표(`ShorteningBaseline.units_at`).
- 현재: 지금 계획의 그 목표 호기 표(`LevelPlan.units`).

두 표는 같은 칸(`공정`·`호기`·`구분`·`기존 Qual`·`목표 Qual`·`단축일수`·`모듈 수`)을 갖는다. **필요
시점**은 목표 Qual(그때까지 Qual 을 마쳐야 한다), **확보 시점**은 기존 Qual(지금 일정대로면 그날
Qual 이 끝난다)이고, 단축일수 = 확보 − 필요다.

## 짝짓기

공정 안에서만 짝짓는다(공정 이름은 원본이다 — 표시명은 화면 라벨일 뿐).

- 당긴 호기(`단축`)는 **같은 호기**끼리 — 호기는 설비명, 모듈 묶음은 설비키(Main 설비)다. 기준선을
  저장한 뒤 이름이 바뀐 호기는 두 공통 대장 리비전의 호기 키로 이은 지도(`unit_lineage`)가 지금
  이름으로 옮겨 한 줄로 견주고, 그때 이름은 `기준선 호기` 칸에 남긴다. 이을 근거가 없는 호기만
  이름으로 짝짓는다.
- 가상 호기 「추가N」(`신규`)은 **공정 안 차례**(추가1, 추가2 …)끼리다. 이름이 그 차례다.

## 상태

| 짝 | 상태 |
| --- | --- |
| 둘 다 있는 당긴 호기 | 단축일수가 줄면 `개선`, 늘면 `악화`, 같으면 `변동 없음` |
| 둘 다 있는 가상 호기 | `신규 유지` — 단축일수가 없어 필요 시점 이동만 적는다 |
| 지금에만 | `신규 필요` — 그때는 단축(또는 신규 투자)이 필요 없던 호기 |
| 과거에만 | `해소` — 지금 계획에서는 단축 대상이 아니다(가상 호기면 신규 투자가 필요 없다) |
| 기준선 공정이 지금 맞댄 공정에 없음 | `지금 범위 밖` — 짝짓지 않는다(해소가 아니다) |
| 과거 필요 시점이 지금의 오늘보다 앞 | `필요 시점 지남` — 견주지 않는다(아래) |
| 둘 다 있는 당긴 호기, 한쪽만 확보 시점 없음 | `기준 바뀜` — 견주지 않는다(아래) |

**필요 시점 지남.** 지금 계획은 오늘보다 앞으로 당길 수 없다(`required_shortening` 의 바닥이
`max(구간 시작, 오늘)`). 그래서 기준선을 저장한 뒤 오늘이 지나 과거 필요 시점이 오늘보다 앞이 된
호기는, 아무 진척이 없어도 필요 시점이 오늘로 밀려 단축일수가 줄거나(개선처럼) 후보에서 빠진다
(해소처럼). 그런 호기는 두 줄을 그대로 보이되 상태를 `필요 시점 지남` 으로 두고 증감·합계·대수에서
뺀다 — 성과로 세지 않는다. 오늘 바로 그날은 지금 계획도 닿으므로 견준다(엄격한 `<`). 필요 시점이
지난 추가N 은 홀로 서고 남은 추가N 끼리 차례로 짝짓는다(지금 계획에는 오늘보다 앞의 신규 필요가
없다).

**기준 바뀜**(2026-11-20 결과 보드 여쭘-4 a). Static 기준의 남는 호기(구분 `단축` 인데 확보 시점 ·
단축일수가 없는 줄 — 현재 일정 없음)는 단축일수를 0일로 셀 수 없다. 그래서 같은 호기가 한 시점에서는
남는 호기이고 다른 시점에서는 날짜를 받은 호기면(어느 쪽이든) 진척이 아니라 견주는 범위가 바뀐
것으로 보고 `기준 바뀜` 으로 둔다 — `필요 시점 지남` 과 같이 두 줄은 그대로 보이되
증감·합계·대수에서 뺀다. 차례는 `지금 범위 밖` → `필요 시점 지남` → `기준 바뀜` 이다(필요 시점이
지난 호기는 날짜를 받았어도 `필요 시점 지남` — 그 몫은 `lapsed_current_days` 하나에만 든다). 그 밖의
남는 호기 짝은 그대로다 — 두 시점 모두 남는 호기면 양쪽 0일이라 `변동 없음`(필요 시점 이동만
적는다), 한쪽에만 있으면 `신규 필요`·`해소` 다. 가상 호기 「추가N」 은 차례끼리만 짝지어 이름 있는
남는 호기와 섞이지 않는다. 판정은 행의 꼴(확보 시점이 있나)로만 한다 — 설비 마스터 기준 후보는 Qual
일정이 있어야 들어 남는 호기가 없고, 화면은 늘 기준선과 같은 현재 일정 기준의 계획과 견준다.

`단축일수 증감` 은 현재 − 과거(음수가 줄임)이고, 한쪽에만 있는 당긴 호기는 없는 쪽을 0일로 센다 —
그래서 공정·전체의 증감이 그대로 합계의 차이다(`필요 시점 지남` · `기준 바뀜` 은 양쪽 합계에서 함께
뺀다). 가상 호기는 단축일수가 없어 비운다.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from itertools import zip_longest
from typing import Any

import pandas as pd

from capa_simulation.services.frame_contracts import blank_cell
from capa_simulation.services.required_shortening import (
    KIND_NEW,
    KIND_SHORTENED,
    LEVEL_COLUMN,
    level_percent,
    unit_number,
)
from capa_simulation.services.unit_lineage import NO_LINEAGE, UnitLineage

__all__ = [
    "BASELINE_UNIT_COLUMN",
    "KNOWN_UNIT_COLUMN",
    "NAME_TAKEN_COLUMN",
    "PROGRESS_COLUMNS",
    "PROGRESS_EXPORT_COLUMNS",
    "PROGRESS_IMPROVED",
    "PROGRESS_KEPT_NEW",
    "PROGRESS_LAPSED",
    "PROGRESS_NEW",
    "PROGRESS_OUT_OF_SCOPE",
    "PROGRESS_REBASED",
    "PROGRESS_RESOLVED",
    "PROGRESS_UNCHANGED",
    "PROGRESS_WORSENED",
    "ProgressSummary",
    "ScopeDifference",
    "compare_progress",
    "master_unit",
    "progress_export_frame",
    "progress_rows_in_order",
    "rename_suspects",
    "scope_difference",
    "summarize_progress",
]

PROGRESS_IMPROVED = "개선"
PROGRESS_WORSENED = "악화"
PROGRESS_UNCHANGED = "변동 없음"
PROGRESS_NEW = "신규 필요"
PROGRESS_RESOLVED = "해소"
PROGRESS_KEPT_NEW = "신규 유지"
PROGRESS_OUT_OF_SCOPE = "지금 범위 밖"
PROGRESS_LAPSED = "필요 시점 지남"
PROGRESS_REBASED = "기준 바뀜"

BASELINE_UNIT_COLUMN = "기준선 호기"
"""과거 시점의 이름 — 그때도 있던 호기의 이름이 바뀐 행만 채운다(그때는 당기지 않던 `신규 필요` 도.
그 밖은 None)."""

KNOWN_UNIT_COLUMN = "같은 호기 확인"
"""과거와 지금 공통 대장에 같은 호기가 있음을 호기 키로 안 행(참/거짓). 이름 바꿈 의심
(`rename_suspects`)이 이런 행을 빼려고 읽는다 — 파일에는 싣지 않는다."""

NAME_TAKEN_COLUMN = "이름 넘어간 호기"
"""그때 이름을 지금은 그때의 다른 호기가 쓰는 과거 행(참/거짓 — `UnitLineage.displaced`). 같은
이름의 지금 호기는 이 행의 호기가 아니므로 설비 마스터 값은 `master_unit` 으로만 찾는다 — 파일에는
싣지 않는다."""

_INTERNAL_COLUMNS = (KNOWN_UNIT_COLUMN, NAME_TAKEN_COLUMN)

PROGRESS_COLUMNS = (
    "공정",
    "호기",
    "구분",
    "상태",
    "과거 필요 시점",
    "과거 확보 시점",
    "과거 단축일수",
    "현재 필요 시점",
    "현재 확보 시점",
    "현재 단축일수",
    "단축일수 증감",
    "필요 시점 이동(일)",
    "확보 시점 이동(일)",
    "모듈 수",
    BASELINE_UNIT_COLUMN,
    *_INTERNAL_COLUMNS,
)
"""짝지은 행. 시점은 `date`(없으면 None), 일수는 `Int64` 다. 이동은 현재 − 과거(양수가 늦춰짐)."""

PROGRESS_EXPORT_COLUMNS = (
    LEVEL_COLUMN,
    *(column for column in PROGRESS_COLUMNS if column not in _INTERNAL_COLUMNS),
)
"""「진척 비교 CSV」 의 칸(끝이 `기준선 호기`). 시점은 `YYYY-MM-DD` 글자다."""

_DATE_COLUMNS = ("과거 필요 시점", "과거 확보 시점", "현재 필요 시점", "현재 확보 시점")
_INTEGER_COLUMNS = (
    "과거 단축일수",
    "현재 단축일수",
    "단축일수 증감",
    "필요 시점 이동(일)",
    "확보 시점 이동(일)",
    "모듈 수",
)

Record = Mapping[str, object]


@dataclass(frozen=True)
class ProgressSummary:
    """고른 공정들의 요약. 일수는 당긴 호기의 단축일수 합이다(가상 호기는 0일).

    `필요 시점 지남` 행은 일수·추가N 대수에서 양쪽 모두 뺀다 — `lapsed` 가 그 대수,
    `lapsed_current_days` 가 그 행들의 지금 단축일수 합(비교 안 함 화면의 합계와 맞춰 볼 수
    있게)이다. `기준 바뀜` 행도 일수에서 양쪽 모두 뺀다 — `rebased` 가 그 대수,
    `rebased_current_days` 가 그 행들의 지금 단축일수 합이다(남는 호기 쪽은 0일). 그래서 견준 지금
    계획과 같은 계획이면 비교 안 함 화면의 합계 = `current_days` + `lapsed_current_days` +
    `rebased_current_days` 다(기준선의 현재 일정 기준이 화면 전환과 다르면 진척 비교는 그 기준의
    계획과 견주므로 맞지 않는다).
    """

    past_days: int = 0
    current_days: int = 0
    improved: int = 0
    worsened: int = 0
    unchanged: int = 0
    new: int = 0
    resolved: int = 0
    kept_new: int = 0
    out_of_scope: int = 0
    past_virtual: int = 0
    current_virtual: int = 0
    lapsed: int = 0
    lapsed_current_days: int = 0
    rebased: int = 0
    rebased_current_days: int = 0

    @property
    def change(self) -> int:
        """현재 − 과거. 음수가 줄인 것이다."""
        return self.current_days - self.past_days


@dataclass(frozen=True)
class ScopeDifference:
    """기준선과 지금의 조회 달·맞댄 공정이 어떻게 다른가."""

    baseline_months: tuple[int, int]
    current_months: tuple[int, int]
    added: tuple[str, ...] = ()
    """지금만 맞댄 공정."""

    removed: tuple[str, ...] = ()
    """기준선에만 있던 공정(지금 범위 밖)."""

    @property
    def months_differ(self) -> bool:
        return self.baseline_months != self.current_months

    @property
    def differs(self) -> bool:
        return self.months_differ or bool(self.added) or bool(self.removed)


def compare_progress(
    past: pd.DataFrame,
    current: pd.DataFrame,
    *,
    current_processes: Iterable[str],
    today: date,
    lineage: UnitLineage = NO_LINEAGE,
) -> pd.DataFrame:
    """같은 목표의 과거·현재 호기 표를 짝지은 행(`PROGRESS_COLUMNS`).

    `current_processes` 는 지금 계획이 맞댄 공정(`ShorteningPlan.processes`)이다 — 그 밖의 기준선
    공정은 `지금 범위 밖` 이다. `today` 는 지금 계획의 오늘(`ShorteningPlan.today`)이다 — 과거 필요
    시점이 그보다 앞인 행은 `필요 시점 지남` 이다. 한 시점에서만 남는 호기(확보 시점 없음)인 당긴
    호기는 `기준 바뀜` 이다. 공정은 지금 맞댄 공정 차례, 그 뒤에 범위 밖 공정(기준선 차례)이다.
    공정 안은 당긴 호기를 확보 시점(지금, 없으면 과거) → 호기 번호 차례로, 그 뒤에 가상 호기다.

    `lineage` 는 과거 호기를 지금 이름에 잇는 지도다(모듈 설명 「짝짓기」). 지금 표에 그 대장에 없는
    호기가 있으면(다른 리비전으로 낸 계획) 걸지 않는다 — 이름으로만 짝짓는다.
    """
    if not current.empty:
        pulled = current.loc[current["구분"].eq(KIND_SHORTENED), "호기"]
        if not lineage.covers(str(unit) for unit in pulled):
            lineage = NO_LINEAGE
    scope = [str(process) for process in current_processes]
    in_scope = set(scope)
    past_by = _by_process(past)
    current_by = _by_process(current)
    order = [process for process in scope if process in past_by or process in current_by]
    order += [process for process in past_by if process not in in_scope]
    rows: list[dict[str, object]] = []
    for process in order:
        rows.extend(
            _process_rows(
                process,
                past_by.get(process, []),
                current_by.get(process, []),
                inside=process in in_scope,
                today=today,
                lineage=lineage,
            )
        )
    return _frame(rows)


def summarize_progress(
    rows: pd.DataFrame, processes: Iterable[str] | None = None
) -> ProgressSummary:
    """짝지은 행의 요약. `processes` 를 주면 그 공정만 센다(화면 범위)."""
    if processes is not None:
        rows = rows.loc[rows["공정"].isin(list(processes))]
    status = rows["상태"]
    lapsed = status.eq(PROGRESS_LAPSED)
    rebased = status.eq(PROGRESS_REBASED)
    shortened = rows["구분"].eq(KIND_SHORTENED) & ~lapsed & ~rebased
    virtual = rows["구분"].eq(KIND_NEW) & ~lapsed
    return ProgressSummary(
        past_days=_total(rows.loc[shortened, "과거 단축일수"]),
        current_days=_total(rows.loc[shortened, "현재 단축일수"]),
        improved=int(status.eq(PROGRESS_IMPROVED).sum()),
        worsened=int(status.eq(PROGRESS_WORSENED).sum()),
        unchanged=int(status.eq(PROGRESS_UNCHANGED).sum()),
        new=int(status.eq(PROGRESS_NEW).sum()),
        resolved=int(status.eq(PROGRESS_RESOLVED).sum()),
        kept_new=int(status.eq(PROGRESS_KEPT_NEW).sum()),
        out_of_scope=int(status.eq(PROGRESS_OUT_OF_SCOPE).sum()),
        past_virtual=int((virtual & rows["과거 필요 시점"].notna()).sum()),
        current_virtual=int((virtual & rows["현재 필요 시점"].notna()).sum()),
        lapsed=int(lapsed.sum()),
        lapsed_current_days=_total(rows.loc[lapsed, "현재 단축일수"]),
        rebased=int(rebased.sum()),
        rebased_current_days=_total(rows.loc[rebased, "현재 단축일수"]),
    )


def master_unit(row: Mapping[Hashable, Any]) -> str | None:
    """짝지은 행의 호기를 설비 마스터에서 찾을 이름. 지운 호기의 이름을 지금 다른 호기가 쓰면
    (`NAME_TAKEN_COLUMN`) 마스터에 없는 호기라 None 이다 — 남의 Qual 상태 · 담당자를 제 것으로 읽지
    않게."""
    taken = row.get(NAME_TAKEN_COLUMN)
    return None if not blank_cell(taken) and bool(taken) else str(row["호기"])


def rename_suspects(rows: pd.DataFrame, processes: Iterable[str] | None = None) -> tuple[str, ...]:
    """한 공정 안에 당긴 호기의 `해소` 와 `신규 필요` 가 함께 있는데 같은 호기인지 모르는 공정(행
    차례).

    앱 안에서 이름을 바꾼 호기는 호기 키로 이어져 한 행이다. 엑셀 · CSV 로 통째로 바꾼 이름(지운
    호기와 새 호기로 들어가 키도 새것이다)과, 이름이 바뀌면서 갈라지거나 합쳐지거나 모듈이 빠진
    묶음(`unit_lineage` 가 잇지 않는다)은 같은 설비가 옛 이름 `해소` · 새 이름 `신규 필요` 두 줄로
    갈린다 — 실제로 다른 호기가 빠지고 들어온 것과 가를 근거가 없다. 화면이 그 가능성을 알리게
    공정만 돌려준다. 두 시점에 모두 있던 호기임을 아는 행(`KNOWN_UNIT_COLUMN` — 이름을 바꿨든
    그대로든)은 이름 바꿈일 수 없어 세지 않는다. 가상 호기(추가N)는 이름이 차례라 보지 않는다.
    `processes` 를 주면 그 공정만 본다(화면 범위).
    """
    if rows.empty:
        return ()
    if processes is not None:
        rows = rows.loc[rows["공정"].isin(list(processes))]
    unknown = rows.loc[rows["구분"].eq(KIND_SHORTENED) & ~rows[KNOWN_UNIT_COLUMN].eq(True)]
    resolved = set(unknown.loc[unknown["상태"].eq(PROGRESS_RESOLVED), "공정"])
    new = set(unknown.loc[unknown["상태"].eq(PROGRESS_NEW), "공정"])
    return tuple(
        str(process) for process in dict.fromkeys(rows["공정"]) if process in resolved & new
    )


def scope_difference(
    *,
    baseline_months: tuple[int, int],
    baseline_processes: Iterable[str],
    months: Sequence[int],
    processes: Iterable[str],
) -> ScopeDifference:
    """기준선의 (시작 월, 끝 월)·맞댄 공정과 지금의 달·맞댄 공정을 견준다."""
    before = [str(process) for process in baseline_processes]
    now = [str(process) for process in processes]
    current = (int(months[0]), int(months[-1])) if months else baseline_months
    return ScopeDifference(
        baseline_months=(int(baseline_months[0]), int(baseline_months[1])),
        current_months=current,
        added=tuple(process for process in now if process not in set(before)),
        removed=tuple(process for process in before if process not in set(now)),
    )


def progress_export_frame(
    rows: pd.DataFrame, *, level: float, processes: Sequence[str]
) -> pd.DataFrame:
    """「진척 비교 CSV」 의 표(`PROGRESS_EXPORT_COLUMNS`). 공정은 `processes` 차례(화면 차례)다."""
    chosen = progress_rows_in_order(rows, processes)
    for column in _DATE_COLUMNS:
        chosen[column] = [None if day is None else day.isoformat() for day in chosen[column]]
    chosen.insert(0, LEVEL_COLUMN, level_percent(level))
    return chosen.loc[:, list(PROGRESS_EXPORT_COLUMNS)].reset_index(drop=True)


def progress_rows_in_order(rows: pd.DataFrame, processes: Sequence[str]) -> pd.DataFrame:
    """짝지은 행 가운데 `processes` 의 행을 그 차례로(공정 안 차례는 그대로) — 「진척 비교 CSV」 와
    「진척 보고」 「진척 비교」 시트가 같은 행 · 같은 차례를 쓴다."""
    names = [str(process) for process in processes]
    order = {name: index for index, name in enumerate(names)}
    chosen = rows.loc[rows["공정"].isin(names)].copy()
    chosen["_order"] = chosen["공정"].map(order)
    return chosen.sort_values("_order", kind="stable").drop(columns="_order")


# ---------------------------------------------------------------------- 짝짓기


def _by_process(frame: pd.DataFrame) -> dict[str, list[dict[str, object]]]:
    grouped: dict[str, list[dict[str, object]]] = {}
    if frame.empty:
        return grouped
    for record in frame.to_dict("records"):
        row = {str(key): value for key, value in record.items()}
        grouped.setdefault(str(row["공정"]), []).append(row)
    return grouped


def _process_rows(
    process: str,
    past: list[dict[str, object]],
    current: list[dict[str, object]],
    *,
    inside: bool,
    today: date,
    lineage: UnitLineage,
) -> list[dict[str, object]]:
    if not inside:
        return [
            _row(process, row, None, today=today, lineage=lineage, out_of_scope=True)
            for row in sorted(past, key=_secure_order)
        ]
    past_units: dict[str, Record] = {}
    # 그때 이름을 지금은 그때의 다른 호기가 쓰는 과거 호기 — 이름이 같은 지금 행과 짝짓지 않고 홀로
    # 선다.
    alone: list[Record] = []
    for row in past:
        if row["구분"] != KIND_SHORTENED:
            continue
        unit = str(row["호기"])
        if lineage.displaced(unit):
            alone.append(row)
        else:
            past_units[lineage.links.get(unit, unit)] = row
    current_units = {str(row["호기"]): row for row in current if row["구분"] == KIND_SHORTENED}
    pairs: list[tuple[Record | None, Record | None]] = [
        (past_units.get(name), current_units.get(name))
        for name in dict.fromkeys((*past_units, *current_units))
    ]
    pairs += [(row, None) for row in alone]
    pairs.sort(key=lambda pair: _secure_order(pair[1] or pair[0] or {}))
    rows = [_row(process, before, now, today=today, lineage=lineage) for before, now in pairs]
    past_virtual = sorted((row for row in past if row["구분"] == KIND_NEW), key=_virtual_order)
    current_virtual = sorted(
        (row for row in current if row["구분"] == KIND_NEW), key=_virtual_order
    )
    # 필요 시점이 지난 과거 추가N 은 지금 계획에 짝이 있을 수 없다(오늘보다 앞의 신규 필요는 서지
    # 않는다) — 홀로 세우고 남은 것끼리 차례로 짝짓는다. 당긴 호기는 같은 실물이라 짝을 지킨다.
    lapsed_virtual = [row for row in past_virtual if (_need(row) or date.max) < today]
    past_virtual = [row for row in past_virtual if (_need(row) or date.max) >= today]
    rows += [_row(process, row, None, today=today, lineage=lineage) for row in lapsed_virtual]
    rows += [
        _row(process, before, now, today=today, lineage=lineage)
        for before, now in zip_longest(past_virtual, current_virtual)
    ]
    return rows


def _secure_order(row: Record) -> tuple[date, int, int, str]:
    name = str(row["호기"])
    number = unit_number(name)
    secure = _day(row["기존 Qual"]) or _day(row["목표 Qual"]) or date.max
    return (secure, 0 if number is not None else 1, number or 0, name)


def _virtual_order(row: Record) -> tuple[int, str]:
    name = str(row["호기"])
    number = unit_number(name)
    return (number if number is not None else 0, name)


def _row(
    process: str,
    past: Record | None,
    current: Record | None,
    *,
    today: date,
    lineage: UnitLineage,
    out_of_scope: bool = False,
) -> dict[str, object]:
    either = current if current is not None else past
    assert either is not None
    kind = str(either["구분"])
    shortened = kind == KIND_SHORTENED
    # 그때 줄이 없는 당긴 호기(신규 필요)도 그때 있던 호기면 그때 이름을 안다 — 빈 칸은 「이름이
    # 그대로」 거나 「같은 호기인지 모름」 이다.
    then: str | None = None
    if shortened and past is not None:
        then = str(past["호기"])
    elif shortened:
        then = lineage.origins.get(str(either["호기"]))
    known = then is not None and then in lineage.links
    name = str(either["호기"]) if then is None else lineage.links.get(then, then)
    past_need, current_need = _need(past), _need(current)
    past_secure, current_secure = _secure(past), _secure(current)
    past_days, current_days = _days(past), _days(current)
    lapsed = not out_of_scope and past_need is not None and past_need < today
    # 한 시점은 남는 호기(확보 시점 없음), 다른 시점은 날짜를 받은 호기 — 진척이 아니라 범위가
    # 바뀌었다.
    rebased = (
        shortened
        and not out_of_scope
        and not lapsed
        and past is not None
        and current is not None
        and (past_secure is None) != (current_secure is None)
    )
    if out_of_scope:
        status = PROGRESS_OUT_OF_SCOPE
    elif lapsed:
        status = PROGRESS_LAPSED
    elif rebased:
        status = PROGRESS_REBASED
    elif past is None:
        status = PROGRESS_NEW
    elif current is None:
        status = PROGRESS_RESOLVED
    elif not shortened:
        status = PROGRESS_KEPT_NEW
    else:
        change = (current_days or 0) - (past_days or 0)
        status = (
            PROGRESS_IMPROVED
            if change < 0
            else PROGRESS_WORSENED
            if change > 0
            else PROGRESS_UNCHANGED
        )
    compared = shortened and not out_of_scope and not lapsed and not rebased
    delta = (current_days or 0) - (past_days or 0) if compared else None
    return {
        "공정": process,
        "호기": name,
        "구분": kind,
        "상태": status,
        "과거 필요 시점": past_need,
        "과거 확보 시점": past_secure,
        "과거 단축일수": past_days,
        "현재 필요 시점": current_need,
        "현재 확보 시점": current_secure,
        "현재 단축일수": current_days,
        "단축일수 증감": delta,
        "필요 시점 이동(일)": _shift(past_need, current_need),
        "확보 시점 이동(일)": _shift(past_secure, current_secure),
        "모듈 수": _whole(either["모듈 수"]) or 1,
        BASELINE_UNIT_COLUMN: then if then is not None and then != name else None,
        KNOWN_UNIT_COLUMN: known,
        NAME_TAKEN_COLUMN: then is not None and lineage.displaced(then),
    }


def _need(row: Record | None) -> date | None:
    return None if row is None else _day(row["목표 Qual"])


def _secure(row: Record | None) -> date | None:
    if row is None or row["구분"] != KIND_SHORTENED:
        return None
    return _day(row["기존 Qual"])


def _days(row: Record | None) -> int | None:
    if row is None or row["구분"] != KIND_SHORTENED:
        return None
    return _whole(row["단축일수"])


def _shift(before: date | None, after: date | None) -> int | None:
    return None if before is None or after is None else (after - before).days


# ---------------------------------------------------------------------- 표


def _frame(rows: list[dict[str, object]]) -> pd.DataFrame:
    if not rows:
        frame = pd.DataFrame({column: pd.Series(dtype="object") for column in PROGRESS_COLUMNS})
    else:
        frame = pd.DataFrame(rows, columns=list(PROGRESS_COLUMNS))
    for column in _INTEGER_COLUMNS:
        frame[column] = pd.to_numeric(frame[column]).astype("Int64")
    return frame


def _total(values: pd.Series) -> int:
    return int(pd.to_numeric(values).fillna(0).sum())


def _day(value: object) -> date | None:
    if blank_cell(value):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    stamp = pd.Timestamp(str(value))
    return None if pd.isna(stamp) else stamp.date()


def _whole(value: object) -> int | None:
    return None if blank_cell(value) else round(float(str(value)))
