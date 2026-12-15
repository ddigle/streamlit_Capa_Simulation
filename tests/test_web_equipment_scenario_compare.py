# Purpose: 새 서버 설비 시나리오 「견주기」 창구의 고르기 · 표 셋 · 표지 · 엑셀 · 등급을 지킨다.

"""견주기 창구(`api/equipment_scenario_compare`).

시험 설비 DB 에 「운영 일정」(공식) 과 복제한 「셋업 실무」 를 두고 일정 · 입력 비가동 · 이름을
저장소로 고친 뒤 창구를 부른다. 셈의 세부는 `test_equipment_scenario_compare.py` 가 본다 — 여기는
무엇과 무엇을 견주나, 화면 글, 파일, 막힘이다. 설비는 모두 합성이다.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from urllib.parse import quote, urlencode

import pandas as pd
import pytest
from asgi_driver import http
from test_equipment_availability import _baseline, _downtime, _equipment
from test_equipment_scenario_repository import (
    OPERATIONS,
    _clone,
    _request,
    _scenario,
    _session,
    _set,
    _with_unit,
)
from test_unit_lineage import _rename
from xlsx_read import read_workbook

from capa_simulation import settings
from capa_simulation.api import calc_entry, equipment_scenario_compare
from capa_simulation.api.host import EQUIPMENT_DB_NAME, create_host
from capa_simulation.persistence.equipment_cache import (
    clear_equipment_repository,
    clear_process_cutoff_cache,
)
from capa_simulation.persistence.equipment_repository import (
    DuckDBEquipmentRepository,
    EquipmentScenarioIncompatible,
)
from capa_simulation.services.display_order import DISPLAY_ORDER_RULE_COLUMNS

PROCESS = "Process-A"
PERIOD = {"from": "202608", "to": "202610"}


class World:
    """새 서버 하나와 그 설비 저장소 — 저장소로 고치고 창구를 부른다."""

    def __init__(self, app: Any, repository: DuckDBEquipmentRepository) -> None:
        self.app = app
        self.repository = repository
        self.plan = _clone(repository).equipment_scenario_id

    def latest(self, scenario_id: str) -> str:
        found = _scenario(self.repository, scenario_id).latest_schedule_revision_id
        assert found is not None
        return found

    def pair(self, scenario_id: str, revision_id: str | None = None) -> str:
        return f"{scenario_id}:{revision_id or self.latest(scenario_id)}"

    def edit(self, scenario_id: str, name: str, column: str, value: str) -> None:
        session = _session(self.repository, scenario_id)
        self.repository.save_equipment(
            _request(session, scenario_id, equipment=_set(session.equipment, name, column, value))
        )

    def manual(self, scenario_id: str, month: int, units: float) -> None:
        saved = self.repository.save_schedule_manual_downtime(
            scenario_id,
            {(PROCESS, month): units},
            processes=[PROCESS],
            months=[month],
            expected_hash=None,
        )
        assert saved is not None

    def call(self, path: str, **query: str) -> Any:
        _forget()
        return http(self.app, "GET", f"/api/v1{path}?{urlencode({**PERIOD, **query})}")

    def view(self, **query: str) -> dict[str, Any]:
        response = self.call("/equipment-scenarios/compare", **query)
        assert response.status == 200, response.body
        data: dict[str, Any] = json.loads(response.body)["data"]
        return data


def _forget() -> None:
    """저장소로 곧바로 쓴 것을 창구가 바로 보게 캐시를 비운다."""
    clear_equipment_repository()
    clear_process_cutoff_cache()


@pytest.fixture
def world(tmp_path: Path) -> Iterator[World]:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path / "data"
    folder.mkdir()
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    repository = DuckDBEquipmentRepository(folder / EQUIPMENT_DB_NAME)
    repository.initialize()
    repository.save_snapshot(_baseline(), _equipment(), _downtime(), note="처음")
    repository.save_process_cutoff(
        pd.DataFrame({"공정": [PROCESS], "Cutoff일수": [5.0], "비고": ["DEMO"]})
    )
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    _forget()
    yield World(create_host(tmp_path / "www", data_dir=folder), repository)
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()
    _forget()


def _rows(data: dict[str, Any], key: str) -> list[list[str]]:
    table = next(item["table"] for item in data["tables"] if item["key"] == key)
    return [[cell["text"] for cell in row] for row in table["rows"]]


def _column(data: dict[str, Any], key: str, name: str) -> dict[str, Any]:
    table = next(item["table"] for item in data["tables"] if item["key"] == key)
    column: dict[str, Any] = next(item for item in table["columns"] if item["name"] == name)
    return column


# ── 무엇과 견주나 ───────────────────────────────────────────────────────────────────


def test_an_assumption_is_compared_with_the_official_revision_by_default(world: World) -> None:
    world.edit(world.plan, "EQ-02", "Qual일정", "2026-09-03")

    data = world.view(a=world.pair(world.plan))

    assert data["base"] == "셋업 실무 r2"
    assert data["picked"] == {"scenario": OPERATIONS, "revision": world.latest(OPERATIONS)}
    assert [item["name"] for item in data["scenarios"]] == ["운영 일정", "셋업 실무"]
    assert [item["label"].split(" · ")[0] for item in data["revisions"]] == ["r1"]
    assert "공식 v1" in data["revisions"][0]["label"]


def test_the_official_revision_comes_before_a_newer_one_of_that_scenario(world: World) -> None:
    """공식으로 지정하지 않은 새 리비전이 있어도 견줄 쪽의 처음 값은 공식 리비전이다."""
    official = world.latest(OPERATIONS)
    session = _session(world.repository)
    world.repository.save_equipment(
        _request(
            session,
            equipment=_set(session.equipment, "EQ-02", "Qual일정", "2026-09-03"),
            publish_official=False,
        )
    )
    assert world.latest(OPERATIONS) != official

    data = world.view(a=world.pair(world.plan))

    assert data["picked"] == {"scenario": OPERATIONS, "revision": official}
    assert [item["label"].split(" · ")[0] for item in data["revisions"]] == ["r2", "r1"]


def test_the_official_scenario_is_compared_with_the_next_scenario(world: World) -> None:
    data = world.view(a=world.pair(OPERATIONS))

    assert data["base"] == "운영 일정 r1 · 공식 v1"
    assert data["picked"] == {"scenario": world.plan, "revision": world.latest(world.plan)}
    # 기준 리비전은 견줄 리비전 목록에 없다 — 이 시나리오에는 그것뿐이라 시나리오도 빠진다.
    assert [item["id"] for item in data["scenarios"]] == [world.plan]


def test_two_revisions_of_one_scenario_can_be_compared(world: World) -> None:
    first = world.latest(world.plan)
    world.edit(world.plan, "EQ-02", "Qual일정", "2026-09-03")

    data = world.view(a=world.pair(world.plan), b=world.pair(world.plan, first))

    assert data["picked"] == {"scenario": world.plan, "revision": first}
    assert [item["label"].split(" · ")[0] for item in data["revisions"]] == ["r1"]
    # 기준이 새 리비전이라 거꾸로 본 차이다.
    assert _rows(data, "changes") == [
        ["EQ-02", PROCESS, "Qual일정", "2026-09-03", "2026-08-21", "13일 빠름"]
    ]


def test_a_scenario_picked_without_its_revision_opens_at_the_latest(world: World) -> None:
    world.edit(world.plan, "EQ-02", "Qual일정", "2026-09-03")

    for stale in (f"{world.plan}:", f"{world.plan}:gone"):
        data = world.view(a=world.pair(OPERATIONS), b=stale)
        assert data["picked"] == {"scenario": world.plan, "revision": world.latest(world.plan)}
    # 그 사이 사라진 시나리오면 기본으로 연다.
    data = world.view(a=world.pair(OPERATIONS), b="gone:gone")
    assert data["picked"]["scenario"] == world.plan


def test_the_picked_revision_that_became_the_base_falls_back_to_the_official(world: World) -> None:
    """견줄 쪽으로 골라 둔 리비전을 기준으로 고르면 처음처럼 공식과 견준다 — 고른 적 없는 같은
    시나리오의 앞 리비전으로 옮겨 가지 않는다."""
    first = world.latest(world.plan)
    world.edit(world.plan, "EQ-02", "Qual일정", "2026-09-03")
    here = world.pair(world.plan)

    data = world.view(a=here, b=here)

    assert data["picked"] == {"scenario": OPERATIONS, "revision": world.latest(OPERATIONS)}
    # 기준이 최신일 때 같은 시나리오를 새로 고르면 그 앞 리비전이다.
    data = world.view(a=here, b=f"{world.plan}:")
    assert data["picked"] == {"scenario": world.plan, "revision": first}


def test_a_missing_base_is_refused(world: World) -> None:
    for wrong, code in (("gone:gone", "no_scenario"), (f"{OPERATIONS}:gone", "no_revision")):
        response = world.call("/equipment-scenarios/compare", a=wrong)
        assert (response.status, json.loads(response.body)["error"]) == (404, code)


def test_a_lone_revision_has_nothing_to_be_compared_with(tmp_path: Path) -> None:
    side = SimpleNamespace(scenario=SimpleNamespace(equipment_scenario_id="one"), revision=None)
    catalog = SimpleNamespace(latest_release=None)
    assert equipment_scenario_compare._other_side(catalog, side, [], None) is None  # type: ignore[arg-type]


# ── 표와 글 ─────────────────────────────────────────────────────────────────────────


def test_the_three_tables_and_the_summary_line(world: World) -> None:
    world.edit(world.plan, "EQ-02", "Qual일정", "2026-09-03")
    world.edit(world.plan, "EQ-01", "정지일정", "2026-12-01")
    session = _session(world.repository)
    world.repository.save_equipment(
        _request(
            session,
            equipment=_with_unit(session.equipment, "EQ-NEW", 70),
            propagate_new_units=False,
        )
    )

    data = world.view(a=world.pair(OPERATIONS))

    assert [item["label"] for item in data["tables"]] == [
        "호기별 날짜 차이",
        "한쪽에만 있는 호기",
        "공정×월 가용 차이",
    ]
    assert _rows(data, "changes") == [
        ["EQ-01", PROCESS, "정지일정", "", "2026-12-01", "셋업 실무 r3에만"],
        ["EQ-02", PROCESS, "Qual일정", "2026-08-21", "2026-09-03", "13일 늦음"],
    ]
    assert [row[:4] for row in _rows(data, "one_sided")] == [
        ["EQ-NEW", PROCESS, "운영 일정 r2", "2026-08-01"]
    ]
    available = _rows(data, "availability")
    assert [row[1] for row in available] == ["2026-08", "2026-09", "2026-10"]
    assert all(row[4].startswith(("−", "≈ −")) for row in available)
    assert data["summary"] == (
        "날짜가 다른 호기 2대 · 한쪽에만 있는 호기 1대 · 가용이 다른 공정·달 3칸"
    )
    assert data["marks"] == []
    assert _column(data, "changes", "설비명")["pinned"] is True
    # 정렬은 글이 아니라 날 수로 한다(한쪽에만 있는 줄은 수가 없다).
    changes = data["tables"][0]["table"]["rows"]
    assert [row[-1]["value"] for row in changes] == [None, 13]


def test_the_same_content_says_there_is_nothing(world: World) -> None:
    data = world.view(a=world.pair(OPERATIONS))

    assert [_rows(data, item["key"]) for item in data["tables"]] == [[], [], []]
    assert [item["empty"] for item in data["tables"]] == [
        "날짜가 다른 호기가 없습니다.",
        "한쪽에만 있는 호기가 없습니다.",
        "가용이 다른 공정·달이 없습니다.",
    ]
    assert data["summary"].startswith("날짜가 다른 호기 0대 · 한쪽에만")


def test_the_available_gap_names_the_share_of_each_revisions_manual_downtime(
    world: World,
) -> None:
    """입력 비가동만 다른 두 리비전 — 날짜는 같고 가용 차이가 모두 그 몫이다."""
    world.manual(world.plan, 202609, 0.5)

    data = world.view(a=world.pair(OPERATIONS))

    assert _rows(data, "changes") == []
    ((process, month, _, _, gap),) = _rows(data, "availability")
    assert (process, month, gap) == (PROCESS, "2026-09", "−0.50 (입력 비가동 −0.50)")
    column = _column(data, "availability", "차이")
    assert column["align"] == "left" and "입력 비가동" in column["help"]


def test_a_memo_only_difference_is_counted_apart_from_the_dates(world: World) -> None:
    world.edit(world.plan, "EQ-02", "시나리오 메모", "가속")

    data = world.view(a=world.pair(OPERATIONS))

    assert data["summary"].startswith("날짜가 다른 호기 0대 · 메모만 다른 호기 1대 · ")
    assert _rows(data, "changes") == [
        ["EQ-02", PROCESS, "시나리오 메모", "", "가속", "셋업 실무 r2에만"]
    ]


def test_a_renamed_unit_keeps_its_row_and_shows_the_name_of_that_time(world: World) -> None:
    old = world.latest(OPERATIONS)
    _rename(world.repository, "EQ-02", "DEMO-TCB-R32")
    world.edit(OPERATIONS, "DEMO-TCB-R32", "Qual일정", "2026-08-25")

    data = world.view(a=world.pair(OPERATIONS, old), b=world.pair(OPERATIONS))

    assert _rows(data, "one_sided") == []
    (row,) = data["tables"][0]["table"]["rows"]
    assert row[0] == {"value": "DEMO-TCB-R32", "text": "DEMO-TCB-R32 (옛 이름 EQ-02)"}
    # 줄 이름 칸은 가로로 밀어도 남는다 — 옛 이름이 이어져 넓어지면 좁은 창을 덮지 않게 풀린다.
    assert "pinned" not in _column(data, "changes", "설비명")
    assert row[-1]["text"] == "4일 늦음"


def test_units_gone_from_the_ledger_and_uncut_processes_are_marked(world: World) -> None:
    old = world.latest(OPERATIONS)
    session = _session(world.repository)
    world.repository.save_equipment(
        _request(
            session,
            equipment=session.equipment.loc[session.equipment["설비명"].ne("EQ-02")],
        )
    )
    world.repository.save_process_cutoff(pd.DataFrame({"공정": [], "Cutoff일수": [], "비고": []}))

    data = world.view(a=world.pair(OPERATIONS), b=world.pair(OPERATIONS, old))

    assert data["marks"] == [
        {"text": "지금 대장에 없는 호기 1대", "help": r"EQ\-02"},
        {"text": "Cut-off 없는 공정 1개", "help": r"Process\-A"},
    ]


def test_a_gone_unit_without_a_schedule_on_either_side_is_not_marked(world: World) -> None:
    """저장할 때 공통 대장에 있었다는 것만으로는 세지 않는다 — 그 리비전에 일정도 비가동도 없던
    호기는 견주지 못한 것이 아니다."""
    session = _session(world.repository)
    world.repository.save_equipment(
        _request(
            session,
            equipment=_with_unit(session.equipment, "EQ-NEW", 70),
            propagate_new_units=False,
        )
    )
    world.edit(world.plan, "EQ-02", "Qual일정", "2026-09-03")
    with_unit = world.latest(OPERATIONS)
    session = _session(world.repository)
    world.repository.save_equipment(
        _request(session, equipment=session.equipment.loc[session.equipment["설비명"].ne("EQ-NEW")])
    )

    data = world.view(a=world.pair(world.plan), b=world.pair(OPERATIONS))
    assert data["marks"] == []
    # 그 호기의 일정이 든 리비전이면 선다.
    data = world.view(a=world.pair(world.plan), b=world.pair(OPERATIONS, with_unit))
    assert data["marks"] == [{"text": "지금 대장에 없는 호기 1대", "help": r"EQ\-NEW"}]


def test_a_unit_put_back_under_the_same_name_is_told_apart_in_the_mark(world: World) -> None:
    """지운 뒤 같은 이름으로 다시 넣은 호기는 다른 호기다 — 표에 그 이름이 서 있으므로 표지의 이름에
    그렇다고 적는다(화면 풍선과 엑셀 머리 줄)."""
    old = world.latest(OPERATIONS)
    session = _session(world.repository)
    unit = session.equipment["설비명"].eq("EQ-02")
    world.repository.save_equipment(_request(session, equipment=session.equipment.loc[~unit]))
    again = _session(world.repository)
    world.repository.save_equipment(
        _request(
            again,
            equipment=pd.concat([again.equipment, session.equipment.loc[unit]], ignore_index=True),
        )
    )
    query = {"a": world.pair(OPERATIONS), "b": world.pair(OPERATIONS, old)}

    data = world.view(**query)

    assert [row[:3] for row in _rows(data, "one_sided")] == [["EQ-02", PROCESS, "운영 일정 r3"]]
    (mark,) = data["marks"]
    assert mark["text"] == "지금 대장에 없는 호기 1대"
    assert mark["help"].replace("\\", "") == "EQ-02 (지금 같은 이름은 다른 호기)"
    sheets = read_workbook(world.call("/equipment-scenarios/compare.xlsx", **query).body)
    heads = [sheets["한쪽에만 있는 호기"].row(index)[:2] for index in range(8)]
    assert ["지금 대장에 없는 호기", "EQ-02 (지금 같은 이름은 다른 호기)"] in heads


def test_a_revision_that_no_longer_fits_the_ledger_says_why(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.persistence import equipment_cache

    def refuse(*_: object) -> None:
        raise EquipmentScenarioIncompatible("셋업 실무", 1, "Qual일정이 반입일정보다 빠릅니다.")

    monkeypatch.setattr(equipment_cache, "load_merged_equipment_snapshot", refuse)
    data = world.view(a=world.pair(OPERATIONS))

    assert data["error"].startswith("견줄 수 없습니다: 「셋업 실무」 r1을 지금 공통 대장과")
    assert "tables" not in data and data["scenarios"]
    response = world.call("/equipment-scenarios/compare.xlsx", a=world.pair(OPERATIONS))
    assert (response.status, json.loads(response.body)["error"]) == (409, "incompatible")


@pytest.mark.parametrize(
    ("values", "text"),
    [
        ((12.4, 10.9, -1.5, 0.0), "−1.50"),
        ((10.0, 12.25, 2.25, -0.75), "+2.25 (입력 비가동 −0.75)"),
        # 적힌 두 값으로 빼면 −1.50 인데 원값 차이는 −1.51 로 적힌다.
        ((12.404, 10.896, -1.508, 0.0), "≈ −1.51"),
        # 둘째 자리에서 0 으로 사라지는 차이는 보일 때까지 자리를 늘린다.
        ((12.4, 12.404, 0.004, 0.0), "≈ +0.004"),
    ],
)
def test_the_gap_text_can_be_checked_by_hand(
    values: tuple[float, float, float, float], text: str
) -> None:
    assert equipment_scenario_compare.gap_text(*values) == text


def test_a_display_name_that_clashes_with_another_process_is_told_apart(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """줄이 공정 이름으로만 갈리는 표라, 표시명이 다른 공정의 원본 이름과 같으면 원본을 잇는다."""
    from capa_simulation.api import static_capa_view
    from capa_simulation.components.process_labels import ProcessLabels

    monkeypatch.setattr(
        static_capa_view,
        "process_labels",
        lambda _database: ProcessLabels(version=1, labels={PROCESS: "Process-B"}),
    )
    session = _session(world.repository)
    world.repository.save_equipment(
        _request(
            session,
            equipment=_with_unit(session.equipment, "EQ-B1", 70, 공정소분류="Process-B"),
            propagate_new_units=False,
        )
    )
    world.edit(world.plan, "EQ-02", "Qual일정", "2026-09-03")

    data = world.view(a=world.pair(OPERATIONS))

    assert _rows(data, "changes")[0][1] == "Process-B (Process-A)"
    assert _rows(data, "one_sided")[0][1] == "Process-B"
    assert data["marks"][0]["help"] == r"Process\-B"


def _display_order(*values: str, modes: tuple[str, ...] = ("사용자지정",)) -> pd.DataFrame:
    """공용 표시순서 — 산출 결과 › 확보율 범위의 공정 차례(`modes` 가 둘이면 서로 부딪치는 규칙)."""
    rows = [
        ("산출 결과", "확보율", 1, "공정", mode, value, place, "Y")
        for mode in modes
        for place, value in enumerate(values, start=1)
    ]
    columns = ["페이지 구분", "탭 구분", *DISPLAY_ORDER_RULE_COLUMNS]
    return pd.DataFrame(rows, columns=columns)


def test_the_available_gaps_stand_in_the_shared_process_order(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """공정은 공용 표시순서, 공정 안에서는 달 차례다 — 화면과 엑셀이 같다. 규칙이 깨졌거나 등록한
    시나리오가 없으면 이름 차례다."""
    late = "2026-09-03"
    session = _session(world.repository)
    rows = session.equipment
    for x, process in ((50, "Process-B"), (70, "Process-C")):
        rows = _with_unit(rows, f"EQ-{process[-1]}", x, 공정소분류=process, Qual일정="2026-08-21")
    world.repository.save_equipment(
        _request(session, equipment=rows.assign(Qual일정=pd.to_datetime(rows["Qual일정"])))
    )
    world.repository.save_process_cutoff(
        pd.DataFrame(
            {
                "공정": [PROCESS, "Process-B", "Process-C"],
                "Cutoff일수": [5.0] * 3,
                "비고": ["DEMO"] * 3,
            }
        )
    )
    for name in ("EQ-02", "EQ-B", "EQ-C"):
        world.edit(world.plan, name, "Qual일정", late)
    query = {"a": world.pair(OPERATIONS)}

    def shown(order: pd.DataFrame | None) -> list[list[str]]:
        def opened(*_: object) -> Any:
            if order is None:
                raise calc_entry.NoRevision
            return SimpleNamespace(reference_tables={"RQ_DISPLAY_ORDER": order})

        monkeypatch.setattr(calc_entry, "open_source", opened)
        monkeypatch.setattr(calc_entry, "selected_period", lambda *_: (202608, 202610))
        rows = [row[:2] for row in _rows(world.view(**query), "availability")]
        sheet = read_workbook(world.call("/equipment-scenarios/compare.xlsx", **query).body)
        cells = [sheet["공정×월 가용 차이"].row(index)[:2] for index in range(40)]
        assert [cell for cell in cells if cell and str(cell[0]).startswith("Process-")] == rows
        return rows

    def expected(*processes: str) -> list[list[str]]:
        return [[process, month] for process in processes for month in ("2026-08", "2026-09")]

    by_name = expected(PROCESS, "Process-B", "Process-C")
    assert shown(None) == by_name
    # 규칙에 없는 공정(Process-B)은 뒤다.
    ordered = shown(_display_order("Process-C", PROCESS))
    assert ordered == expected("Process-C", PROCESS, "Process-B")
    assert shown(_display_order("Process-C", PROCESS, modes=("사용자지정", "오름차순"))) == by_name


# ── 파일 ────────────────────────────────────────────────────────────────────────────


def test_the_file_holds_the_screen_rows_with_the_original_process_names(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.api import static_capa_view
    from capa_simulation.components.process_labels import ProcessLabels

    monkeypatch.setattr(
        static_capa_view,
        "process_labels",
        lambda _database: ProcessLabels(version=1, labels={PROCESS: "TCB 본딩"}),
    )
    world.edit(world.plan, "EQ-02", "Qual일정", "2026-09-03")
    world.manual(world.plan, 202609, 0.5)
    query = {"a": world.pair(OPERATIONS), "b": world.pair(world.plan)}

    data = world.view(**query)
    assert _rows(data, "changes")[0][1] == "TCB 본딩"
    assert data["file"] == "설비_시나리오_견주기_운영_일정_r1_셋업_실무_r3.xlsx"

    response = world.call("/equipment-scenarios/compare.xlsx", **query)
    assert response.status == 200
    named = dict(response.headers)["content-disposition"]
    assert named == f"attachment; filename*=UTF-8''{quote(data['file'])}"
    sheets = read_workbook(response.body)
    assert list(sheets) == [item["label"] for item in data["tables"]]
    for sheet in sheets.values():
        assert sheet.row(1)[:2] == ["기준", "운영 일정 r1 · 공식 v1"]
        assert sheet.row(2)[:2] == ["견줄 쪽", "셋업 실무 r3"]
        cells = {cell.value for cell in sheet.cells.values()}
        assert PROCESS in cells or sheet.name == "한쪽에만 있는 호기"
        assert "TCB 본딩" not in cells
    heads = [sheets["공정×월 가용 차이"].row(index)[:2] for index in range(8)]
    assert ["조회기간", "2026-08 ~ 2026-10"] in heads


def test_the_table_csv_is_served_from_the_same_address(world: World) -> None:
    world.edit(world.plan, "EQ-02", "Qual일정", "2026-09-03")
    source = f"/equipment-scenarios/compare?{urlencode({**PERIOD, 'a': world.pair(OPERATIONS)})}"
    data = world.view(a=world.pair(OPERATIONS))
    assert data["tables"][0]["table"]["csv"] is True

    response = http(
        world.app,
        "GET",
        f"/api/v1/tables/csv?{urlencode({'src': source, 'ptr': '/tables/0/table'})}",
    )

    assert response.status == 200, response.body
    body = json.loads(response.body)["data"]
    assert body["head"].strip("﻿\n") == "설비명,공정,항목,운영 일정 r1,셋업 실무 r2,차이"
    assert body["rows"] == [f"EQ-02,{PROCESS},Qual일정,2026-08-21,2026-09-03,13일 늦음\n"]


def test_below_the_export_grade_the_tables_stay_and_the_files_do_not(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.auth import grades

    world.edit(world.plan, "EQ-02", "Qual일정", "2026-09-03")
    assert world.view(a=world.pair(OPERATIONS))["file"]
    monkeypatch.setattr(grades, "caller", lambda: grades.Caller(grades.VIEWER))

    data = world.view(a=world.pair(OPERATIONS))
    assert len(_rows(data, "changes")) == 1
    assert data["file"] is None and data["tables"][0]["table"]["csv"] is False
    response = world.call("/equipment-scenarios/compare.xlsx", a=world.pair(OPERATIONS))
    body = json.loads(response.body)
    assert (response.status, body["error"]) == (403, "grade")
    assert body["message"] == grades.refusal_text("equipment.export")
