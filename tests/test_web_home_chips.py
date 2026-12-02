# Purpose: 새 서버 HOME 주요 Case 칩 누름 확인 창구가 지금 칩 콜백과 같은 차례로 답하는지 지킨다.

"""`GET /api/v1/views/home/chip-check` — 지금 `home_main_case_chips._open_slot` 과 같은 차례.

장면은 지금 칩 시험(`tests/test_home_main_case_chips.py`)과 같은 저장소다 — 내장 시드 공식버전(S1)과
리비전이 둘인 「증설안」(S2), Case1 은 S2 의 새 리비전.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry
from capa_simulation.api.host import create_host
from capa_simulation.components.home_main_case_chips import changed_slot_notice
from capa_simulation.persistence.cache import clear_global_main_cases_cache
from capa_simulation.persistence.models import ScenarioCreate
from capa_simulation.persistence.repository import DuckDBScenarioRepository


class Seeded:
    def __init__(self, folder: Path) -> None:
        from capa_simulation.application_bootstrap import ensure_initial_scenario

        self.database = folder / "capa_simulation.duckdb"
        self.repository = DuckDBScenarioRepository(self.database)
        self.repository.initialize()
        release = ensure_initial_scenario(self.repository).release
        assert release is not None
        base = self.repository.load_revision(release.revision_id)
        tables = {name: frame.copy() for name, frame in base.tables.items()}
        second = self.repository.create_scenario(
            ScenarioCreate(
                scenario_name="증설안",
                source_simulation_code="CASE",
                source_simulation_name="증설안",
                source_type="DUCKDB_SCENARIO_CLONE",
                pipeline_version="duckdb-rq-snapshot-v3",
            ),
            tables,
            base.preset,
        )
        newer = self.repository.save_revision(
            second.scenario.scenario_id, tables, base.preset, revision_name="증설안 확정"
        )
        self.official = (base.scenario.scenario_id, base.revision.revision_id)
        self.case_scenario = second.scenario.scenario_id
        self.older = second.revision.revision_id
        self.newer = newer.revision.revision_id
        self.set_case(1, self.case_scenario, self.newer)

    def set_case(self, case_no: int, scenario_id: str | None, revision_id: str | None) -> None:
        self.repository.replace_global_main_case(case_no, scenario_id, revision_id, source="시험")
        clear_global_main_cases_cache()


@pytest.fixture
def world(tmp_path: Path) -> Any:
    clear_global_main_cases_cache()
    seeded = Seeded(tmp_path)
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path / "www", data_dir=tmp_path)
    yield app, seeded
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()
    clear_global_main_cases_cache()


def _check(app: Any, index: int, pair: tuple[str | None, str | None]) -> dict[str, Any]:
    query = f"index={index}&scenario={pair[0] or ''}&revision={pair[1] or ''}"
    response = http(app, "GET", f"/api/v1/views/home/chip-check?{query}")
    assert response.status == 200, response.body
    data: dict[str, Any] = json.loads(response.body)["data"]
    return data


def _drawn(app: Any, index: int) -> tuple[str | None, str | None]:
    """HOME 화면 값 묶음이 그린 칩 짝(브라우저가 든 값)."""
    response = http(app, "GET", "/api/v1/views/home")
    body = json.loads(response.body)
    chip = body["data"]["blocks"]["home/card.view"]["chips"]["items"][index]
    target = chip["target"]
    return (None, None) if target is None else (target[0], target[1])


def test_clicking_a_case_loads_it_with_the_sidebar_notice(world: Any) -> None:
    app, seeded = world
    drawn = _drawn(app, 1)
    assert drawn == (seeded.case_scenario, seeded.newer)
    answer = _check(app, 1, drawn)
    assert answer["action"] == "load"
    assert (answer["scenario_id"], answer["revision_id"]) == drawn
    assert len(answer["period"]) == 2
    # 사이드바 불러오기와 같은 성공 글(FL-01 — 지금 load_saved_revision 의 「… 불러왔습니다」).
    assert answer["notices"] == [{"kind": "success", "text": "증설안 r2를 불러왔습니다."}]


def test_a_chip_drawn_before_another_session_changed_its_case_loads_nothing(world: Any) -> None:
    app, seeded = world
    drawn = _drawn(app, 1)
    seeded.set_case(1, seeded.case_scenario, seeded.older)
    answer = _check(app, 1, drawn)
    assert answer == {
        "action": "none",
        "notices": [{"kind": "warning", "text": changed_slot_notice(1)}],
    }
    # 새로 그린 칩을 누르면 새 Case 가 온다.
    assert _check(app, 1, _drawn(app, 1))["revision_id"] == seeded.older


def test_a_chip_whose_scenario_was_archived_meanwhile_loads_nothing(world: Any) -> None:
    app, seeded = world
    drawn = _drawn(app, 1)
    seeded.repository.archive_scenario(seeded.case_scenario)
    clear_global_main_cases_cache()
    answer = _check(app, 1, drawn)
    assert answer["action"] == "none"
    assert answer["notices"] == [{"kind": "warning", "text": changed_slot_notice(1)}]


def test_an_unset_case_opens_the_settings_on_that_case(world: Any) -> None:
    app, _seeded = world
    assert _drawn(app, 2) == (None, None)
    assert _check(app, 2, (None, None)) == {"action": "settings", "case": 2}


def test_an_official_chip_drawn_before_a_new_release_elsewhere_loads_nothing(world: Any) -> None:
    app, seeded = world
    drawn = _drawn(app, 0)
    assert drawn == seeded.official
    seeded.repository.publish_official_revision(
        seeded.case_scenario, seeded.newer, release_name="새 공식"
    )
    answer = _check(app, 0, drawn)
    assert answer["action"] == "none"
    assert answer["notices"] == [{"kind": "warning", "text": changed_slot_notice(0)}]
    assert _drawn(app, 0) == (seeded.case_scenario, seeded.newer)


def test_a_revision_the_load_refuses_leaves_the_scenario_and_says_why(world: Any) -> None:
    app, _seeded = world
    drawn = _drawn(app, 1)
    with patch(
        "capa_simulation.services.revision_compatibility.revision_block_reason",
        lambda _tables: "옛 리비전입니다",
    ):
        answer = _check(app, 1, drawn)
    assert answer == {"action": "none", "notices": [{"kind": "warning", "text": "옛 리비전입니다"}]}


def test_a_bad_index_is_refused(world: Any) -> None:
    app, _seeded = world
    assert http(app, "GET", "/api/v1/views/home/chip-check?index=3").status == 422


def test_a_stopped_home_locks_only_the_unset_chip(
    world: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """계산이 멈춘 회차에는 「HOME 설정」 팝업을 열 수 없어 미지정 칩만 잠그고 풍선이 까닭을 말한다.
    올릴 리비전이 있는 칩은
    그대로 누를 수 있다 — 다른 Case 로 옮기는 것이 멈춘 화면에서 벗어나는 길이다(stopped_chips)."""
    from capa_simulation.components.home_main_case_chips import STOPPED_UNSET_HELP
    from capa_simulation.services import simulation_cache

    app, seeded = world

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("시험용 계산 오류")

    monkeypatch.setattr(simulation_cache, "get_home_simulation", broken)
    response = http(app, "GET", "/api/v1/views/home")
    blocks = json.loads(response.body)["data"]["blocks"]
    assert blocks["home/error"]["code"] == "HM-01"
    chips = {chip["key"]: chip for chip in blocks["home/card.view"]["chips"]["items"]}
    unset = chips["home_main_case_chip_case2"]
    assert unset["dashed"] and unset["disabled"] and unset["help"].endswith(STOPPED_UNSET_HELP)
    assert not chips["home_main_case_chip_case1"]["disabled"]
    assert not chips["home_main_case_chip_official"]["disabled"]
    # 멈춘 회차에도 올릴 리비전이 있는 칩은 누르면 불러온다(벗어나는 길).
    assert _check(app, 1, (seeded.case_scenario, seeded.newer))["action"] == "load"
