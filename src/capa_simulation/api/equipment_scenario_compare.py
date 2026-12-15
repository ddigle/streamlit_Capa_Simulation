# Purpose: 새 서버 설비 시나리오 「견주기」 창구 — 두 리비전의 일정 차이 표 셋과 엑셀을 낸다.

"""시나리오 관리 › 설비 시나리오 › 견주기 창구(새 화면만).

- **두 리비전** — 질의 `a`(기준) · `b`(견줄 쪽)가 저마다 「설비 시나리오 id:일정 리비전 id」 다. `b`
  를 비우거나 목록에 없거나 기준과 같은 리비전이면 공식 → 다른 시나리오의 최신 → 같은 시나리오의
  다른 리비전 차례로 고른다.
- **셈**은 `services/equipment_scenario_compare` 다 — 두 리비전을 모두 지금 공통 대장에 얹고, 같은
  둘을 거듭 보면 담아 둔 값이다(`simulation_cache.get_equipment_scenario_comparison`). 입력 비가동은
  리비전마다 제 것을 읽는다. 달은 화면의 조회기간이다.
- **공정 차례**(가용 차이 표 · CSV · 엑셀)는 필요 단축 일정 · 공정 고르기와 같은 공용 표시순서다.
  표시순서는 리비전 내용이 아니라 담아 둔 값에 싣지 않고 꺼낸 뒤 건다.
- **글은 서버가 짓는다** — 화면 표의 공정은 표시명, 엑셀은 원본 공정명이다(설계 규칙 UI-DAT-10).
  이름이 바뀐 호기는 지금 이름 칸에 그 리비전을 저장할 때의 이름을 잇는다(호기 이름 대장).
- 지금 대장과 합쳐지지 않는 리비전이면 표 대신 까닭 한 줄이다. 표 CSV · 엑셀은 설비 화면 내려받기
  등급부터다.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, Final
from urllib.parse import quote

from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from capa_simulation.api.equipment_scenarios import (
    _AUTO_PX,
    _CELL_PAD_PX,
    EXPORT,
    Refused,
    _database,
    _handled,
    _text_px,
    frame_table,
    parse_pair,
)

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.calc_entry import CalcSource
    from capa_simulation.persistence.equipment_repository import (
        EquipmentRelease,
        EquipmentScenarioCatalog,
        EquipmentScenarioSummary,
        EquipmentScheduleRevisionSummary,
        EquipmentSnapshot,
    )
    from capa_simulation.services.equipment_scenario_compare import ScenarioComparison

VIEW_PATH: Final = "/equipment-scenarios/compare"
FILE_PATH: Final = "/equipment-scenarios/compare.xlsx"
XLSX: Final = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MINUS: Final = "−"
# 풍선에 이름을 다 적는 한도 — 넘으면 「외 n」.
NAMED_LIMIT: Final = 20
# 가로로 밀어도 남는 첫 칸(줄 이름)의 폭 한도(px) — 좁은 창 표 폭의 45% 안(설계 규칙 UI-DAT-13).
PINNED_PX: Final = 150
REUSED_NAME: Final = " (지금 같은 이름은 다른 호기)"
SHIFT_HELP: Final = "기준에서 견줄 쪽으로 본 차이입니다. 비가동은 시작 · 종료를 따로 셉니다."
UNITS_HELP: Final = "설비 일정 기준 가용대수(환산)에서 그 리비전의 입력 비가동을 뺀 값입니다."
UNITS_GAP_HELP: Final = "견줄 쪽 − 기준. 괄호는 그 가운데 입력 비가동 때문에 달라진 몫입니다."


@dataclass(frozen=True)
class Side:
    """견줄 한쪽 — 설비 시나리오와 그 일정 리비전."""

    scenario: EquipmentScenarioSummary
    revision: EquipmentScheduleRevisionSummary

    @property
    def label(self) -> str:
        """표 머리 · 엑셀 머리의 이름표(「운영 일정 r12」)."""
        return f"{self.scenario.scenario_name} r{self.revision.revision_no}"

    def titled(self, release: EquipmentRelease | None) -> str:
        """이름표에 공식 번호를 이은 것(「운영 일정 r12 · 공식 v7」)."""
        if release is None or release.schedule_revision_id != self.revision.schedule_revision_id:
            return self.label
        return f"{self.label} · 공식 v{release.release_no}"


@dataclass(frozen=True, eq=False)
class Compared:
    """한 요청의 결과 — 화면 표와 엑셀이 함께 쓴다."""

    comparison: ScenarioComparison
    common_no: int
    months: tuple[int, ...]
    former: Mapping[str, str]
    """지금 이름 → 그 리비전을 저장할 때의 이름(둘이면 「 · 」 로 잇는다)."""
    gone: tuple[str, ...]
    """두 리비전에 일정이나 비가동이 있는데 지금 공통 대장에 없는 호기 — 그때 이름."""
    processes: tuple[str, ...]
    """지금 공통 대장의 공정(원본 이름) — 표시명이 겹치는 공정을 가르는 모집단."""


# ── 고른 두 리비전 ───────────────────────────────────────────────────────────────────


def _revisions(database: str, scenario_id: str) -> tuple[EquipmentScheduleRevisionSummary, ...]:
    from capa_simulation.persistence.equipment_cache import load_equipment_schedule_revisions

    return load_equipment_schedule_revisions(database, scenario_id)


def _base_side(database: str, catalog: EquipmentScenarioCatalog, raw: str | None) -> Side:
    pair = parse_pair(raw)
    scenario = catalog.scenario(pair[0]) if pair is not None else None
    if pair is None or scenario is None:
        raise Refused(
            404, "no_scenario", "그 설비 시나리오를 찾을 수 없습니다 — 목록을 다시 보세요."
        )
    wanted = pair[1] or scenario.latest_schedule_revision_id
    for revision in _revisions(database, scenario.equipment_scenario_id):
        if revision.schedule_revision_id == wanted:
            return Side(scenario, revision)
    raise Refused(404, "no_revision", "그 리비전을 찾을 수 없습니다 — 목록을 다시 보세요.")


def _others(database: str, catalog: EquipmentScenarioCatalog, base: Side) -> list[Side]:
    """견줄 수 있는 리비전 모두 — 시나리오 목록 차례, 시나리오 안에서는 번호 큰 것부터. 기준은
    뺀다."""
    return [
        Side(scenario, revision)
        for scenario in catalog.scenarios
        for revision in _revisions(database, scenario.equipment_scenario_id)
        if revision.schedule_revision_id != base.revision.schedule_revision_id
    ]


def _other_side(
    catalog: EquipmentScenarioCatalog, base: Side, others: Sequence[Side], raw: str | None
) -> Side | None:
    """견줄 쪽 — 고른 리비전, 없으면 고른 시나리오의 최신, 그것도 없으면 기본(모듈 설명의 차례).
    골라 둔 리비전이 기준이 되었으면 고른 것이 없는 것이다 — 고른 적 없는 이웃 리비전으로 말없이
    옮기지 않는다."""
    pair = parse_pair(raw)
    if pair is not None and pair[1] != base.revision.schedule_revision_id:
        mine = [side for side in others if side.scenario.equipment_scenario_id == pair[0]]
        picked = [side for side in mine if side.revision.schedule_revision_id == pair[1]]
        if mine:
            return (picked or mine)[0]
    release = catalog.latest_release
    home = base.scenario.equipment_scenario_id
    elsewhere = [side for side in others if side.scenario.equipment_scenario_id != home]
    official = [
        side
        for side in elsewhere
        if release is not None
        and side.revision.schedule_revision_id == release.schedule_revision_id
    ]
    return next(iter([*official, *elsewhere, *others]), None)


def _source(database: str, query: Mapping[str, str]) -> CalcSource | None:
    """화면이 불러온 Capa 리비전 — 조회기간과 공용 표시순서를 여기서 읽는다. 등록한 시나리오가
    없으면 None."""
    from capa_simulation.api import calc_entry

    try:
        return calc_entry.open_source(database, calc_entry.parse_source(query.get("source")))
    except calc_entry.NoRevision:
        return None


def _months(source: CalcSource | None, query: Mapping[str, str]) -> tuple[int, ...]:
    """화면 조회기간의 달 — 설비 화면들과 같은 길(요청 값, 없으면 불러온 리비전의 것 · 앱 기본)."""
    from capa_simulation.api import calc_entry
    from capa_simulation.services.manual_downtime import period_months

    asked = (query.get("from"), query.get("to"))
    period = (
        calc_entry.default_period(*asked)
        if source is None
        else calc_entry.selected_period(source, *asked)
    )
    start, end = sorted(period)
    return period_months(start, end)


# ── 셈 ──────────────────────────────────────────────────────────────────────────────


def _compared(
    database: str, base: Side, other: Side, source: CalcSource | None, months: tuple[int, ...]
) -> Compared:
    from capa_simulation.persistence.equipment_cache import (
        latest_equipment_revision_id,
        load_merged_equipment_snapshot,
        load_process_cutoff,
        load_schedule_manual_downtime,
    )
    from capa_simulation.services.simulation_cache import (
        equipment_comparison_cache_key,
        get_equipment_scenario_comparison,
    )

    common_id = latest_equipment_revision_id(database)
    if common_id is None:
        raise KeyError("공통 대장 리비전이 없습니다.")
    ids = (base.revision.schedule_revision_id, other.revision.schedule_revision_id)
    before, after = (load_merged_equipment_snapshot(database, common_id, item) for item in ids)
    ours, theirs = (load_schedule_manual_downtime(database, item).rows for item in ids)
    cutoff = load_process_cutoff(database)
    comparison = get_equipment_scenario_comparison(
        equipment_comparison_cache_key(
            before.token,
            after.token,
            base_manual=ours,
            other_manual=theirs,
            cutoff=cutoff,
            months=months,
        ),
        before,
        after,
        cutoff,
    )
    former, gone = _past_names(database, before, (before, after))
    processes = {*before.equipment["공정소분류"].dropna(), *before.baseline["공정"].dropna()}
    return Compared(
        replace(comparison, availability=_in_screen_order(comparison.availability, source)),
        before.revision.revision_no,
        months,
        former,
        gone,
        tuple(sorted(str(name).strip() for name in processes)),
    )


def _in_screen_order(rows: pd.DataFrame, source: CalcSource | None) -> pd.DataFrame:
    """공정을 공용 표시순서(산출 결과 › 확보율 범위)로, 공정 안에서는 달 차례 그대로 — 규칙 밖
    공정은 이름 차례로 뒤이고, 규칙이 없거나 깨졌으면 모두 이름 차례다."""
    from capa_simulation.api.admin_area import group_processes

    ordered = group_processes(source, sorted(set(rows["공정"])))
    place = {name: index for index, name in enumerate(ordered)}
    return rows.sort_values("공정", key=lambda names: names.map(place), kind="stable").reset_index(
        drop=True
    )


def _past_names(
    database: str, current: EquipmentSnapshot, sides: Sequence[EquipmentSnapshot]
) -> tuple[dict[str, str], tuple[str, ...]]:
    """두 리비전을 저장할 때 본 공통 대장의 이름을 호기 키로 지금 이름에 맞댄다 — 바뀐 이름과, 지금
    대장에 없어 합칠 때 일정 · 비가동을 버린 호기. 그 이름을 지금 다른 호기가 쓰면 이름 뒤에
    적는다(지운 뒤 같은 이름으로 다시 넣은 호기는 키가 달라 다른 호기다)."""
    from capa_simulation.persistence.equipment_cache import load_unit_ledger

    now = {key: name for name, key in current.unit_key_pairs}
    taken = set(now.values())
    former: dict[str, list[str]] = {}
    gone: dict[str, str] = {}
    for side in sides:
        saved_with = side.schedule.common_revision_id if side.schedule is not None else None
        for past, _, key in load_unit_ledger(database, saved_with):
            name = now.get(key)
            if name is None:
                if key in side.orphan_keys:
                    gone.setdefault(key, f"{past}{REUSED_NAME}" if past in taken else past)
            elif name != past and past not in former.setdefault(name, []):
                former[name].append(past)
    return (
        {name: " · ".join(names) for name, names in former.items() if names},
        tuple(gone.values()),
    )


# ── 화면 글 ─────────────────────────────────────────────────────────────────────────


def units_text(value: float) -> str:
    """대수 글 — 소수 둘째 자리. 0 이 아닌 값이 0 으로 적히면 보일 때까지 한 자리씩 더 본다."""
    digits = 2
    text = f"{value:,.{digits}f}"
    while round(value, 9) != 0 and float(text.replace(",", "")) == 0 and digits < 9:
        digits += 1
        text = f"{value:,.{digits}f}"
    return text


def signed_units(value: float) -> str:
    sign = "+" if value > 0 else MINUS if value < 0 else ""
    return f"{sign}{units_text(abs(value))}"


def gap_text(base: float, other: float, gap: float, manual: float) -> str:
    """차이 글 — 곁에 적힌 두 값으로 다시 빼서 어긋나면 「≈」(UI-DAT-07), 입력 비가동 때문인 몫이
    있으면 괄호로 잇는다."""
    shown = signed_units(gap)
    before, after = (float(units_text(value).replace(",", "")) for value in (base, other))
    if signed_units(round(after - before, 9)) != shown:
        shown = f"≈ {shown}"
    return f"{shown} (입력 비가동 {signed_units(manual)})" if round(manual, 9) else shown


def summary_line(comparison: ScenarioComparison) -> str:
    parts = [f"날짜가 다른 호기 {comparison.dated_units:,}대"]
    if comparison.noted_units:
        parts.append(f"메모만 다른 호기 {comparison.noted_units:,}대")
    parts.append(f"한쪽에만 있는 호기 {len(comparison.one_sided):,}대")
    parts.append(f"가용이 다른 공정·달 {len(comparison.availability):,}칸")
    return " · ".join(parts)


def _named(names: Sequence[str]) -> str:
    shown = ", ".join(names[:NAMED_LIMIT])
    rest = len(names) - NAMED_LIMIT
    return f"{shown} 외 {rest:,}" if rest > 0 else shown


def _marks(done: Compared, label: Callable[[object], str]) -> list[dict[str, str]]:
    """셈에 들지 못한 것 — 해당이 있을 때만 선다(표지 + 이름 풍선). 풍선은 마크다운이라 이름의
    부호를 막는다."""
    from capa_simulation.components.literal_markdown import literal_markdown

    uncut = [label(name) for name in done.comparison.uncut_processes]
    marks = []
    if done.gone:
        marks.append((f"지금 대장에 없는 호기 {len(done.gone):,}대", done.gone))
    if uncut:
        marks.append((f"Cut-off 없는 공정 {len(uncut):,}개", tuple(uncut)))
    return [{"text": text, "help": literal_markdown(_named(names))} for text, names in marks]


# ── 화면 표 ─────────────────────────────────────────────────────────────────────────


def _table(
    frame: pd.DataFrame,
    *,
    cells: Mapping[str, Sequence[tuple[Any, str]]] | None = None,
    helps: Mapping[str, str] | None = None,
    left: Sequence[str] = (),
) -> dict[str, Any]:
    """표 덩이 — `cells` 는 보이는 글이 값과 다른 열(값은 정렬 · 찾기 몫), `left` 는 왼쪽 맞춤 열.
    칸 폭은 모든 줄의 글에 맞춘다(표본 줄만 재는 자동 폭은 괄호 글이 든 줄을 자른다)."""
    from capa_simulation.api.available_equipment_view import (
        AUTO_TABLE_HEIGHT_PX,
        AUTO_TABLE_ROWS,
    )
    from capa_simulation.api.table_csv import offer

    table = frame_table(frame)
    if len(frame) > AUTO_TABLE_ROWS:
        table["height"] = AUTO_TABLE_HEIGHT_PX
    for position, column in enumerate(table["columns"]):
        name = column["name"]
        for row, (value, text) in zip(table["rows"], (cells or {}).get(name, ()), strict=False):
            row[position] = {"value": value, "text": text}
        if name in left:
            column["align"] = "left"
        if helps and name in helps:
            column["help"] = helps[name]
        longest = max([_text_px(name), *(_text_px(row[position]["text"]) for row in table["rows"])])
        low, high = _AUTO_PX
        column["px"] = math.ceil(min(high, max(low, longest + _CELL_PAD_PX)))
        column.pop("auto", None)
        if position == 0 and column["px"] <= PINNED_PX:
            column["pinned"] = True
    return offer(table, frame, action=EXPORT)


def _unit_cells(names: Sequence[str], former: Mapping[str, str]) -> list[tuple[Any, str]]:
    return [
        (name, f"{name} (옛 이름 {former[name]})" if name in former else name) for name in names
    ]


def _changes_table(
    done: Compared, base: Side, other: Side, label: Callable[[object], str]
) -> dict[str, Any]:
    import pandas as pd

    from capa_simulation.services.equipment_scenario_compare import BASE_SIDE, OTHER_SIDE

    rows = done.comparison.changes
    lone = {BASE_SIDE: f"{base.label}에만", OTHER_SIDE: f"{other.label}에만"}
    words = [lone.get(side, text) for side, text in zip(rows["한쪽"], rows["차이"], strict=True)]
    frame = pd.DataFrame(
        {
            "설비명": rows["설비명"],
            "공정": [label(name) for name in rows["공정"]],
            "항목": rows["항목"],
            base.label: rows[BASE_SIDE],
            other.label: rows[OTHER_SIDE],
            "차이": words,
        }
    )
    days = [None if pd.isna(value) else int(value) for value in rows["일수"]]
    return _table(
        frame,
        cells={
            "설비명": _unit_cells(list(frame["설비명"]), done.former),
            "차이": list(zip(days, words, strict=True)),
        },
        helps={"차이": SHIFT_HELP},
    )


def _one_sided_table(
    done: Compared, base: Side, other: Side, label: Callable[[object], str]
) -> dict[str, Any]:
    import pandas as pd

    from capa_simulation.services.equipment_contract import SCENARIO_SCHEDULE_DATE_COLUMNS
    from capa_simulation.services.equipment_scenario_compare import BASE_SIDE, OTHER_SIDE

    rows = done.comparison.one_sided
    frame = pd.DataFrame(
        {
            "설비명": rows["설비명"],
            "공정": [label(name) for name in rows["공정"]],
            "있는 쪽": rows["있는 쪽"].map({BASE_SIDE: base.label, OTHER_SIDE: other.label}),
            **{
                column: pd.to_datetime(rows[column]).dt.strftime("%Y-%m-%d").fillna("")
                for column in SCENARIO_SCHEDULE_DATE_COLUMNS
            },
        }
    )
    return _table(frame, cells={"설비명": _unit_cells(list(frame["설비명"]), done.former)})


def _availability_table(
    done: Compared, base: Side, other: Side, label: Callable[[object], str]
) -> dict[str, Any]:
    import pandas as pd

    from capa_simulation.services.equipment_scenario_compare import BASE_SIDE, OTHER_SIDE
    from capa_simulation.services.month_columns import iso_month_text

    rows = done.comparison.availability
    before, after, gaps = (list(rows[name]) for name in (BASE_SIDE, OTHER_SIDE, "차이"))
    texts = [
        gap_text(*values) for values in zip(before, after, gaps, rows["입력비가동몫"], strict=True)
    ]
    frame = pd.DataFrame(
        {
            "공정": [label(name) for name in rows["공정"]],
            "월": [iso_month_text(int(month)) for month in rows["생산계획년월"]],
            base.label: before,
            other.label: after,
            "차이": gaps,
        }
    )
    return _table(
        frame,
        cells={
            base.label: [(value, units_text(value)) for value in before],
            other.label: [(value, units_text(value)) for value in after],
            "차이": list(zip(gaps, texts, strict=True)),
        },
        helps={base.label: UNITS_HELP, other.label: UNITS_HELP, "차이": UNITS_GAP_HELP},
        left=("차이",),
    )


# ── 창구 ────────────────────────────────────────────────────────────────────────────


def _opened(query: Mapping[str, str]) -> tuple[str, str, EquipmentScenarioCatalog, Side]:
    """(시뮬레이션 DB, 설비 DB, 설비 시나리오 목록, 기준 쪽)."""
    from capa_simulation.api import app
    from capa_simulation.persistence.equipment_cache import load_equipment_scenario_catalog

    database = _database()
    catalog = load_equipment_scenario_catalog(database)
    return app.database(), database, catalog, _base_side(database, catalog, query.get("a"))


def compare_view(query: Mapping[str, str]) -> dict[str, Any]:
    """「견주기」 칸의 값 — 고르기 상자 둘 · 요약 한 줄 · 표지 · 표 셋."""
    from capa_simulation.api import static_capa_view
    from capa_simulation.auth import request_context
    from capa_simulation.components import equipment_compare_workbook as workbook
    from capa_simulation.components import equipment_scenario_management as em
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.persistence.equipment_repository import EquipmentScenarioIncompatible

    sim, database, catalog, base = _opened(query)
    others = _others(database, catalog, base)
    other = _other_side(catalog, base, others, query.get("b"))
    release = catalog.latest_release
    data: dict[str, Any] = {
        "base": base.titled(release),
        "empty": None if other is not None else "견줄 다른 리비전이 없습니다.",
        "texts": {
            "base": "기준",
            "scenario": "견줄 설비 시나리오",
            "revision": "견줄 리비전",
            "file": "엑셀로 받기",
        },
    }
    if other is None:
        return data
    picked = other.scenario.equipment_scenario_id
    data["scenarios"] = [
        {"id": item, "name": name}
        for item, name in {
            side.scenario.equipment_scenario_id: side.scenario.scenario_name for side in others
        }.items()
    ]
    data["revisions"] = [
        {
            "id": side.revision.schedule_revision_id,
            "label": em._revision_label(
                side.revision,
                official_id=release.schedule_revision_id if release is not None else None,
                official_no=release.release_no if release is not None else None,
            ),
        }
        for side in others
        if side.scenario.equipment_scenario_id == picked
    ]
    data["picked"] = {"scenario": picked, "revision": other.revision.schedule_revision_id}
    source = _source(sim, query)
    try:
        done = _compared(database, base, other, source, _months(source, query))
    except EquipmentScenarioIncompatible as error:
        return {**data, "error": f"견줄 수 없습니다: {bootstrap_error_message(error)}"}
    # 표시명이 다른 공정과 겹치면 「표시명 (원본)」 으로 가른다 — 줄이 공정 이름으로만 갈린다.
    label = static_capa_view.process_labels(sim).unique_format_func(done.processes)
    return {
        **data,
        "summary": summary_line(done.comparison),
        "marks": _marks(done, label),
        "tables": [
            {
                "key": "changes",
                "label": workbook.CHANGES_SHEET,
                "empty": "날짜가 다른 호기가 없습니다.",
                "table": _changes_table(done, base, other, label),
            },
            {
                "key": "one_sided",
                "label": workbook.ONE_SIDED_SHEET,
                "empty": "한쪽에만 있는 호기가 없습니다.",
                "table": _one_sided_table(done, base, other, label),
            },
            {
                "key": "availability",
                "label": workbook.AVAILABILITY_SHEET,
                "empty": "가용이 다른 공정·달이 없습니다.",
                "table": _availability_table(done, base, other, label),
            },
        ],
        "file": file_name(base, other) if request_context.screen_allowed(EXPORT) else None,
    }


def file_name(base: Side, other: Side) -> str:
    from capa_simulation.components.table_toolbar import file_name_part

    pair = "_".join(file_name_part(side.label, fallback="설비_시나리오") for side in (base, other))
    return f"설비_시나리오_견주기_{pair}.xlsx"


def compare_file(query: Mapping[str, str]) -> tuple[str, bytes]:
    """「엑셀로 받기」 — 화면과 같은 질의의 시트 셋(원본 공정명). 내려받기 등급 밖이면 403."""
    from capa_simulation.api.write_gate import screen_refusal
    from capa_simulation.components import equipment_compare_workbook as workbook
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.persistence.equipment_repository import EquipmentScenarioIncompatible
    from capa_simulation.services.month_columns import iso_month_text

    refused = screen_refusal(EXPORT)
    if refused is not None:
        raise Refused(403, *refused)
    sim, database, catalog, base = _opened(query)
    other = _other_side(catalog, base, _others(database, catalog, base), query.get("b"))
    if other is None:
        raise Refused(409, "no_other", "견줄 다른 리비전이 없습니다.")
    source = _source(sim, query)
    try:
        done = _compared(database, base, other, source, _months(source, query))
    except EquipmentScenarioIncompatible as error:
        raise Refused(409, "incompatible", bootstrap_error_message(error)) from error
    release = catalog.latest_release
    gone = [("지금 대장에 없는 호기", _named(done.gone))] if done.gone else []
    uncut = done.comparison.uncut_processes
    request = workbook.CompareWorkbookRequest(
        comparison=done.comparison,
        base=base.label,
        other=other.label,
        former_names=done.former,
        heading=(
            ("기준", base.titled(release)),
            ("견줄 쪽", other.titled(release)),
            ("공통 대장", f"r{done.common_no}"),
            ("결과", summary_line(done.comparison)),
        ),
        sheet_heading={
            workbook.CHANGES_SHEET: gone,
            workbook.ONE_SIDED_SHEET: gone,
            workbook.AVAILABILITY_SHEET: [
                (
                    "조회기간",
                    f"{iso_month_text(done.months[0])} ~ {iso_month_text(done.months[-1])}",
                ),
                ("값", UNITS_HELP),
                *([("Cut-off 없는 공정", _named(uncut))] if uncut else []),
            ],
        },
    )
    return file_name(base, other), workbook.equipment_compare_workbook(request)


@_handled
def compare_route(request: Request) -> Response:
    """GET /equipment-scenarios/compare — 「견주기」 칸."""
    from capa_simulation.api import app

    return app.envelope(compare_view(request.query_params))


@_handled
def compare_file_route(request: Request) -> Response:
    """GET /equipment-scenarios/compare.xlsx — 같은 질의의 엑셀."""
    name, body = compare_file(request.query_params)
    return Response(
        body,
        media_type=XLSX,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"},
    )


def routes() -> list[Route]:
    return [
        Route(VIEW_PATH, compare_route, methods=["GET"]),
        Route(FILE_PATH, compare_file_route, methods=["GET"]),
    ]
