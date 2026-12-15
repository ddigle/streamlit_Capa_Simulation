# Purpose: 설비 시나리오 세션(새 세션 공식·고르기·낡음·합칠 수 없음·판정)과 사이드바 줄을 검증한다.

"""설비 시나리오 세션(`equipment_scenario_activation`)과 그 화면 조각.

세션은 (시나리오, 일정 리비전) 하나를 고정해 든다 — 새 세션은 최신 공식 발행, 남이 내 시나리오에
저장해도 그대로(「낡음」 — 일정 칸 잠금), 남이 공통을 고쳐 고정 쌍이 합쳐지지 않으면 그 시나리오
최신으로 옮기고 알린다. 사이드바 줄은 페이지가 그 회차 목록으로 그리고 `app.py` 는 설비 DB 를 열지
않는다.
"""

from __future__ import annotations

import json
from dataclasses import fields
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from alert_marks import alert_notes, events
from streamlit.proto.Dataframe_pb2 import Dataframe
from streamlit.testing.v1 import AppTest
from test_equipment_scenario_repository import (
    OPERATIONS,
    _clone,
    _request,
    _seeded,
    _session,
    _set,
)

from capa_simulation.alerts import SHORT_LIMIT
from capa_simulation.components.equipment_data_workspace import save_result_message
from capa_simulation.components.equipment_save_fields import (
    EquipmentSaveBasis,
)
from capa_simulation.components.equipment_scenario_status import (
    EQUIPMENT_SCENARIO_FIELD_KEY,
    equipment_status_badge,
    equipment_value_label,
)
from capa_simulation.equipment_scenario_activation import (
    SELECTION_KEY,
    EquipmentSession,
)
from capa_simulation.navigation import (
    AVAILABLE_EQUIPMENT_STATUS,
    EQUIPMENT_GAP_TAB,
    EQUIPMENT_SUMMARY_TAB,
    EQUIPMENT_SUMMARY_TAB_KEY,
    EQUIPMENT_TAB_KEY,
    PROCESS_CAPA_DETAIL,
    REQUIRED_SHORTENING,
    SPACE_STATUS,
)
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import (
    DuckDBEquipmentRepository,
    EquipmentRelease,
    EquipmentRevisionSummary,
    EquipmentSaveRequest,
    EquipmentSaveResult,
    EquipmentScenarioCatalog,
    EquipmentScenarioSummary,
    EquipmentScheduleRevisionSummary,
    PropagatedRevision,
)
from capa_simulation.services.equipment_grid import scenario_column_help

PROJECT_ROOT = Path(__file__).resolve().parents[1]
APP_PATH = PROJECT_ROOT / "app.py"


@pytest.fixture(autouse=True)
def _fresh_caches() -> Any:
    """캐시는 프로세스에 하나라 시험마다 비운다(다른 DB 경로라도 칸 수를 차지한다)."""
    clear_equipment_repository()
    yield
    clear_equipment_repository()


def _resolving(database: str) -> None:
    """한 회차: 세션을 세우고 판정·라벨을 세션 칸에 적는다(시험이 읽는다)."""
    import streamlit as st

    from capa_simulation.components.equipment_data_workspace import ensure_equipment_drafts
    from capa_simulation.equipment_scenario_activation import (
        resolve_equipment_session,
        space_edit_mode,
    )

    session = resolve_equipment_session(database)
    ensure_equipment_drafts(session.snapshot)
    st.session_state["seen"] = {
        "scenario": session.scenario_id,
        "name": session.scenario_name,
        "revision_no": session.revision_no,
        "latest_no": session.latest_revision_no,
        "release_no": session.release_no,
        "official_scenario": session.is_official_scenario,
        "official_pair": session.is_official_pair,
        "assumption": session.is_assumption,
        "stale": session.stale,
        "space": space_edit_mode(session, stamped_role=None).layout,
        "notice": session.notice,
        "token": session.snapshot.token if session.snapshot is not None else None,
    }


def _app(repository: DuckDBEquipmentRepository) -> AppTest:
    return AppTest.from_function(
        _resolving, args=(str(repository.database_path),), default_timeout=60
    )


def _seen(app: AppTest) -> dict[str, Any]:
    assert not app.exception, [item.message for item in app.exception]
    seen = app.session_state["seen"]
    assert isinstance(seen, dict)
    return seen


def _select(app: AppTest, scenario_id: str, schedule_revision_id: str | None) -> None:
    app.session_state[SELECTION_KEY] = {
        "scenario_id": scenario_id,
        "schedule_revision_id": schedule_revision_id,
    }


def test_a_new_session_opens_the_latest_official_release(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    _clone(repository)
    release = repository.latest_equipment_release()
    assert release is not None

    seen = _seen(_app(repository).run())

    assert seen["scenario"] == OPERATIONS and seen["name"] == "운영 일정"
    assert (seen["revision_no"], seen["latest_no"], seen["release_no"]) == (1, 1, 1)
    assert seen["official_scenario"] and seen["official_pair"] and seen["space"] == "official"
    assert not seen["assumption"] and not seen["stale"]
    assert seen["token"] == _session(repository).token


def test_a_new_session_on_an_unpublished_newer_revision_opens_stale(tmp_path: Path) -> None:
    """공식 시나리오에 발행하지 않은 더 새 리비전이 있으면 새 세션은 공식 발행 그대로 연다 —
    낡음."""
    repository = _seeded(tmp_path)
    session = _session(repository)
    repository.save_equipment(
        _request(
            session,
            equipment=_set(session.equipment, "EQ-02", "Qual일정", "2026-08-24"),
            publish_official=False,
        )
    )

    seen = _seen(_app(repository).run())

    assert (seen["revision_no"], seen["latest_no"], seen["release_no"]) == (1, 2, 1)
    assert seen["official_pair"] and seen["stale"]
    # 공식 시나리오의 낡은 세션도 공식 배치를 고친다(위치는 공통 — 새 호기만 꺼진다, 설계 8-4).
    assert seen["space"] == "official"


def test_another_scenario_is_an_assumption_and_edits_its_own_layout(tmp_path: Path) -> None:
    """가정 설비 시나리오 세션의 Space 는 그 시나리오의 배치 차이를 고친다(LY4 — 1단계 「공식 발행
    쌍에서만」 잠금을 걷었다)."""
    repository = _seeded(tmp_path)
    clone = _clone(repository)
    app = _app(repository)
    _select(app, clone.equipment_scenario_id, clone.latest_schedule_revision_id)

    seen = _seen(app.run())

    assert seen["name"] == "셋업 실무" and seen["revision_no"] == 1
    assert seen["assumption"] and not seen["official_scenario"] and not seen["official_pair"]
    assert seen["space"] == "overlay" and not seen["stale"]


def test_someone_elses_save_into_my_scenario_keeps_my_pin_and_marks_it_stale(
    tmp_path: Path,
) -> None:
    """남이 내 시나리오에 일정을 저장하면 세션은 고른 리비전 그대로다(고정) — 「최신 r2 있음」."""
    repository = _seeded(tmp_path)
    clone = _clone(repository)
    app = _app(repository)
    _select(app, clone.equipment_scenario_id, clone.latest_schedule_revision_id)
    before = _seen(app.run())

    theirs = _session(repository, clone.equipment_scenario_id)
    repository.save_equipment(
        _request(
            theirs,
            clone.equipment_scenario_id,
            equipment=_set(theirs.equipment, "EQ-02", "Qual일정", "2026-09-01"),
        )
    )
    after = _seen(app.run())

    assert before["token"] == after["token"]
    assert (after["revision_no"], after["latest_no"]) == (1, 2)
    assert after["stale"] and not after["official_pair"]
    # 남이 일정만 저장했다(배치 지문 같음) — 가정 배치 편집은 빨리 감기로 이어진다(설계 6-1).
    assert after["space"] == "overlay"


def test_a_pinned_pair_that_no_longer_merges_moves_to_the_latest_with_a_notice(
    tmp_path: Path,
) -> None:
    """r1 에만 Qual일정이 있는 호기의 Qual상태를 남이 비우면(교차 검증은 최신·공식만 지킨다) r1 을
    든 세션은 다음 회차에 그 시나리오 최신으로 옮기고 한 번 알린다(검토 2-12)."""
    repository = _seeded(tmp_path)
    app = _app(repository)
    pinned = _seen(app.run())
    first = _session(repository)
    repository.save_equipment(
        _request(first, equipment=_set(first.equipment, "EQ-02", "Qual일정", None))
    )
    second = _session(repository)
    repository.save_equipment(
        _request(second, equipment=_set(second.equipment, "EQ-02", "Qual상태", None))
    )

    moved = _seen(app.run())

    assert pinned["revision_no"] == 1
    assert moved["revision_no"] == 2 and not moved["stale"]
    assert moved["notice"] is not None
    assert "「운영 일정」 r1" in moved["notice"] and "r2" in moved["notice"]
    assert "합칠 수 없어" in moved["notice"]
    # 다음 회차에는 다시 알리지 않는다.
    assert _seen(app.run())["notice"] is None


def _switching(database: str) -> None:
    """한 회차씩: 0 = 편집 + FAB 대기 → 버리기 확인 없이 고르기, 1 = 확인하고 고르기, 2 = 다시
    세움."""
    import streamlit as st

    from capa_simulation.components.equipment_data_workspace import (
        BUFFER_KEY,
        ensure_equipment_drafts,
        pending_fab_layout,
        pop_drafts_replaced,
        render_reopen_notices,
        replace_equipment_buffer,
        stage_fab_layout,
    )
    from capa_simulation.equipment_scenario_activation import (
        current_selection,
        resolve_equipment_session,
        select_equipment_scenario,
    )
    from capa_simulation.persistence.equipment_cache import load_equipment_scenario_catalog
    from capa_simulation.services.fab_layout import fab_marks_fingerprint, prepare_fab_layout_marks

    step = int(st.session_state.get("step", 0))
    st.session_state["step"] = step + 1
    session = resolve_equipment_session(database)
    frames = ensure_equipment_drafts(session.snapshot)
    target = next(
        item
        for item in load_equipment_scenario_catalog(database).scenarios
        if item.scenario_name == "셋업 실무"
    )
    if step == 0:
        edited = frames[1].copy()
        edited.loc[edited.index[0], "담당자"] = "미저장 편집"
        replace_equipment_buffer((frames[0], edited, frames[2]))
        stage_fab_layout(
            None,
            prepare_fab_layout_marks(
                [{"id": "B", "kind": "block", "x": 1, "y": 1, "w": 5, "h": 3, "link": "C1 2F"}],
                (101.0, 62.0),
            ),
            base=(None, fab_marks_fingerprint(())),
        )
        st.session_state["refusal"] = select_equipment_scenario(
            database,
            target.equipment_scenario_id,
            target.latest_schedule_revision_id,
            discard=False,
        )
        st.session_state["after_refusal"] = current_selection()
    elif step == 1:
        st.session_state["accepted"] = select_equipment_scenario(
            database,
            target.equipment_scenario_id,
            target.latest_schedule_revision_id,
            discard=True,
        )
        st.session_state["buffer_after"] = BUFFER_KEY in st.session_state
        st.session_state["fab_kept"] = pending_fab_layout() is not None
    else:
        st.session_state["replaced"] = pop_drafts_replaced()
        render_reopen_notices()
        st.session_state["now"] = (session.scenario_name, session.revision_no)


def test_switching_with_unsaved_edits_needs_the_discard_check_and_keeps_the_fab(
    tmp_path: Path,
) -> None:
    repository = _seeded(tmp_path)
    _clone(repository)
    app = AppTest.from_function(
        _switching, args=(str(repository.database_path),), default_timeout=60
    )
    app.run()
    app.run()
    app.run()

    assert not app.exception, [item.message for item in app.exception]
    assert "변경을 버리고 불러오기" in app.session_state["refusal"]
    assert app.session_state["after_refusal"][0] == OPERATIONS
    assert app.session_state["accepted"] is None
    assert app.session_state["buffer_after"] is False
    assert app.session_state["fab_kept"] is True
    # 고르기는 편집본을 비운 뒤라 「처음 세움」 이다 — 「다른 사용자가 저장」 알림이 없다.
    assert app.session_state["replaced"] is False
    assert not [element for element in app.warning if "버리고" in str(element.value)]
    assert app.session_state["now"] == ("셋업 실무", 1)


def _chip_before_page(database: str) -> None:
    """`app.py` 차례 그대로 — 변경 칩 목록을 페이지(`resolve_equipment_session`)보다 먼저 정한다.
    단추 둘은 Space 「공식으로 바꾸기」·팝업 「불러오기」 처럼 `select_equipment_scenario` 로
    옮긴다."""
    import streamlit as st

    from capa_simulation.components.change_summary import session_changes
    from capa_simulation.equipment_scenario_activation import (
        resolve_equipment_session,
        select_equipment_scenario,
    )
    from capa_simulation.persistence.equipment_cache import load_equipment_scenario_catalog

    chips = [(item["top"], item["text"]) for item in session_changes(None, hrefs={})]
    st.session_state.setdefault("chips", []).append(chips)
    catalog = load_equipment_scenario_catalog(database)
    assumption = next(item for item in catalog.scenarios if item.scenario_name == "셋업 실무")
    release = catalog.latest_release
    assert release is not None

    def move(scenario_id: str, schedule_revision_id: str | None) -> None:
        assert (
            select_equipment_scenario(database, scenario_id, schedule_revision_id, discard=True)
            is None
        )

    st.button(
        "가정으로",
        key="to_assumption",
        on_click=move,
        args=(assumption.equipment_scenario_id, assumption.latest_schedule_revision_id),
    )
    st.button(
        "공식으로",
        key="to_official",
        on_click=move,
        args=(release.equipment_scenario_id, release.schedule_revision_id),
    )
    resolve_equipment_session(database)


def test_the_change_chip_follows_a_scenario_switch_in_the_same_run(tmp_path: Path) -> None:
    """설비 시나리오를 옮긴 회차의 변경 칩 「설비 가정」 — 칩은 페이지보다 먼저 서지만 옮기는 콜백이
    라벨을 바로 적어 한 회차 늦지 않는다(가정으로 옮기면 그 회차에 서고, 공식으로 돌아오면 그
    회차에 사라진다)."""
    repository = _seeded(tmp_path)
    _clone(repository)
    app = AppTest.from_function(
        _chip_before_page, args=(str(repository.database_path),), default_timeout=60
    )
    app.run()
    app.button(key="to_assumption").click().run()
    app.button(key="to_official").click().run()

    assert not app.exception, [item.message for item in app.exception]
    assumed = [("설비 가정", "가정 「셋업 실무」 r1")]
    assert app.session_state["chips"] == [[], assumed, []]


def _own_save(database: str, change: str) -> None:
    """0 = 세움, 1 = 이 세션이 저장(일정 또는 공통), 2 = 다음 회차."""
    import pandas as pd
    import streamlit as st

    from capa_simulation.components.equipment_data_workspace import (
        REOPENED_NOTICE_KEY,
        ensure_equipment_drafts,
        save_equipment_buffer,
    )
    from capa_simulation.components.flash import pending_flash
    from capa_simulation.equipment_scenario_activation import resolve_equipment_session
    from capa_simulation.persistence.equipment_cache import get_equipment_repository

    step = int(st.session_state.get("step", 0))
    st.session_state["step"] = step + 1
    session = resolve_equipment_session(database)
    frames = ensure_equipment_drafts(session.snapshot)
    st.session_state.setdefault("revisions", []).append(session.revision_no)
    st.session_state.setdefault("reopened", []).append(pending_flash(REOPENED_NOTICE_KEY))
    if step == 1:
        edited = frames[1].copy()
        if change == "schedule":
            edited.loc[edited["설비명"].eq("EQ-02"), "Qual일정"] = pd.Timestamp("2026-08-25")
        else:
            edited.loc[edited.index[0], "담당자"] = "새 담당"
        st.session_state["message"] = save_equipment_buffer(
            get_equipment_repository(database),
            (frames[0], edited, frames[2]),
            "이 세션 저장",
            basis=session.save_basis(),
        )


@pytest.mark.parametrize(("change", "revisions"), [("schedule", [1, 1, 2]), ("common", [1, 1, 1])])
def test_an_own_schedule_save_moves_the_selection_and_a_common_save_keeps_it(
    tmp_path: Path, change: str, revisions: list[int]
) -> None:
    repository = _seeded(tmp_path)
    app = AppTest.from_function(
        _own_save, args=(str(repository.database_path), change), default_timeout=60
    )
    app.run()
    app.run()
    app.run()

    assert not app.exception, [item.message for item in app.exception]
    assert app.session_state["revisions"] == revisions
    # 제 저장 뒤 다시 세우는 회차는 「다른 사용자가 … 다시 열었습니다」 가 아니다.
    assert app.session_state["reopened"] == [None, None, None]
    message = app.session_state["message"]
    if change == "schedule":
        assert "「운영 일정」 r2" in message and "공식 v2" in message
    else:
        assert "공통 대장 r2" in message and "「운영 일정」" not in message


def _all_nodes(app: AppTest) -> list[Any]:
    stack = list(app.main.children.values())
    nodes: list[Any] = []
    while stack:
        node = stack.pop()
        nodes.append(node)
        stack.extend(getattr(node, "children", {}).values())
    return nodes


def _dataframes(app: AppTest) -> list[Any]:
    return [node.proto for node in _all_nodes(app) if getattr(node, "type", None) == "dataframe"]


def _master_tab(repository: DuckDBEquipmentRepository) -> AppTest:
    """새 세션으로 연 가용설비 현황 탭 ① 「설비 마스터」(표 대역)."""
    from test_equipment_pages import _page_script

    from capa_simulation.navigation import EQUIPMENT_MASTER_TAB

    page = PROJECT_ROOT / "app_pages" / "available_equipment_status.py"
    app = AppTest.from_string(_page_script(page, repository.database_path), default_timeout=90)
    app.session_state[EQUIPMENT_TAB_KEY] = EQUIPMENT_MASTER_TAB
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    return app


@pytest.mark.parametrize("stale", [False, True])
def test_a_stale_session_locks_the_schedule_cells_and_row_adds_but_not_common_cells(
    tmp_path: Path, stale: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """낡은 세션의 설비 마스터 탭 — 표 data 가 시나리오 일곱 칸을 잠그고(`stale`) 새 행·저장본 호기
    지우기를 막으며 맨 위에 그 알림이 선다. 비가동 일정 작은 편집표는 통째로 잠기고 「선택 행 삭제」
    가 꺼진다 — 기존 보유대수는 공통이라 그대로 지운다. 칸 머리 풍선 첫 마디가 어느 쪽인지
    말한다."""
    from grid_fake import install_fake_grid, last, load

    from capa_simulation.components import equipment_master_grid as emg
    from capa_simulation.components.equipment_master_tab import TABLE_KEY
    from capa_simulation.services.equipment_contract import (
        EQUIPMENT_COLUMNS,
        SCENARIO_SCHEDULE_COLUMNS,
    )

    grid = install_fake_grid(monkeypatch)
    repository = _seeded(tmp_path)
    if stale:
        session = _session(repository)
        repository.save_equipment(
            _request(
                session,
                equipment=_set(session.equipment, "EQ-02", "Qual일정", "2026-08-24"),
                publish_official=False,
            )
        )
    app = _master_tab(repository)
    load(app, [], kind="all")

    table = last(grid, emg.GRID_KEY)
    assert ("stale" in table["lockReasons"]) is stale
    # 잠금 갈래 `stale` 은 시나리오 일곱 칸이고, 낡은 회차에는 모든 줄이 그 갈래를 든다.
    assert sorted(table["lockSets"]["stale"]) == sorted(
        EQUIPMENT_COLUMNS.index(column) for column in SCENARIO_SCHEDULE_COLUMNS
    )
    assert table["rows"]
    assert all(("stale" in row.get("locks", ())) is stale for row in table["rows"])
    assert table["newRowsLocked"] is stale
    # 낡음은 머리 줄 표지 「일정 잠김」 의 풍선 · 상태 알림이고 경고 상자는 서지 않는다(c1).
    helps = [str(item.proto.help) for item in app.caption if item.proto.help]
    assert not any("가 더 새롭습니다" in item.value for item in app.warning)
    if stale:
        assert "최신 r2를 불러온 뒤 지우세요" in str(table["deleteLock"])
        assert any("가 더 새롭습니다" in text for text in helps), helps
    else:
        assert table["deleteLock"] is None
        assert not any("가 더 새롭습니다" in text for text in helps)
    columns = {column["name"]: column for column in table["columns"]}
    assert columns["Qual일정"]["help"].startswith("시나리오 — 「운영 일정」 에만 저장")
    assert columns["담당자"]["help"].startswith("공통 — 모든 설비 시나리오에 같은 값")
    assert columns["Qual상태"]["help"].startswith("공통 — 공식 일정 기준")
    assert [column["name"] for column in table["columns"]] == list(EQUIPMENT_COLUMNS)

    deletes = {}
    for name in ("기존 보유대수", "비가동 일정"):
        app.session_state[TABLE_KEY] = name
        app.run()
        assert not app.exception, [item.message for item in app.exception]
        slug = "baseline" if name == "기존 보유대수" else "downtime"
        deletes[slug] = next(
            button for button in app.button if button.key == f"equipment_{slug}_delete_selected_v1"
        )
        if slug == "downtime":
            downtime = next(
                proto
                for proto in _dataframes(app)
                if proto.editing_mode != Dataframe.READ_ONLY
                and "비가동유형" in json.loads(proto.columns or "{}")
            )
            locked = {
                name
                for name, config in json.loads(downtime.columns).items()
                if config.get("disabled")
            }
            assert bool(locked) is stale
            assert (downtime.editing_mode == Dataframe.FIXED) is stale
    assert deletes["downtime"].disabled is stale
    assert not deletes["baseline"].disabled
    if stale:
        assert "최신 r2를 불러온 뒤 지우세요" in str(deletes["downtime"].help)


def test_a_stale_common_save_goes_through_and_a_schedule_save_is_refused(tmp_path: Path) -> None:
    """낡은 세션도 공통 칸은 저장된다. 일정을 고친 저장은 「「운영 일정」 r2」 충돌로 막힌다."""
    from capa_simulation.persistence.equipment_repository import EquipmentRevisionConflict

    repository = _seeded(tmp_path)
    pinned = _session(repository)
    repository.save_equipment(
        _request(
            pinned,
            equipment=_set(pinned.equipment, "EQ-02", "Qual일정", "2026-08-24"),
            publish_official=False,
        )
    )
    common = repository.latest_revision_id()
    assert common is not None and pinned.schedule is not None
    stale = repository.load_merged_snapshot(common, pinned.schedule.schedule_revision_id)

    result = repository.save_equipment(
        _request(stale, equipment=_set(stale.equipment, "EQ-01", "담당자", "공통만"))
    )
    assert result.common is not None and result.schedule is None
    fresh = repository.load_merged_snapshot(
        str(repository.latest_revision_id()), pinned.schedule.schedule_revision_id
    )
    with pytest.raises(EquipmentRevisionConflict, match="「운영 일정」 r2"):
        repository.save_equipment(
            _request(fresh, equipment=_set(fresh.equipment, "EQ-02", "Qual일정", "2026-09-30"))
        )


def test_a_stale_paste_that_changes_the_schedule_side_is_refused_before_preview(
    tmp_path: Path,
) -> None:
    from capa_simulation.components.equipment_data_workspace import (
        ImportReview,
        stale_paste_refusal,
    )

    saved = _session(_seeded(tmp_path))
    master = saved.equipment
    current = (saved.baseline, master, saved.downtime.iloc[0:0])
    basis = EquipmentSaveBasis(
        "operations", "운영 일정", release_no=1, stale=True, revision_no=1, latest_revision_no=2
    )

    def review(target: str, candidate: pd.DataFrame, downtime: pd.DataFrame) -> ImportReview:
        return ImportReview(
            target=target,
            payload="",
            source=current,
            candidate=(current[0], candidate, downtime),
            changes=pd.DataFrame(),
        )

    common_only = _set(master, "EQ-01", "담당자", "공통만")
    assert (
        stale_paste_refusal(review("설비 마스터", common_only, current[2]), current, basis) is None
    )
    dated = _set(master, "EQ-02", "Qual일정", "2026-09-30")
    refusal = stale_paste_refusal(review("설비 마스터", dated, current[2]), current, basis)
    assert refusal is not None and "호기 1대" in refusal and "최신 r2" in refusal
    added = pd.concat([master, master.iloc[[0]].assign(설비명="EQ-NEW")], ignore_index=True)
    refusal = stale_paste_refusal(review("설비 마스터", added, current[2]), current, basis)
    assert refusal is not None and "새 호기 1행" in refusal
    downtime = pd.DataFrame(
        {
            "설비명": ["EQ-01"],
            "비가동유형": ["PM"],
            "시작일": [pd.Timestamp("2026-09-01")],
            "종료일": [pd.NaT],
            "상세사유": [None],
            "비고": [None],
        }
    )
    refusal = stale_paste_refusal(review("비가동 일정", master, downtime), current, basis)
    assert refusal is not None and "비가동 일정" in refusal


@pytest.mark.parametrize(
    ("seen", "latest", "topic", "subject", "object_"),
    [
        (1, 7, "r1은", "r7이", "r7을"),
        (2, 5, "r2는", "r5가", "r5를"),
        (9, 11, "r9는", "r11이", "r11을"),
    ],
)
def test_the_stale_and_load_words_pick_the_particles_after_the_revision_numbers(
    seen: int, latest: int, topic: str, subject: str, object_: str
) -> None:
    """리비전 번호 뒤 조사는 끝소리로 고른다 — 「r2 을」·「r1 는」·「r7 가」 가 아니다."""
    from capa_simulation.components.equipment_data_workspace import (
        _stale_lock_message,
        stale_delete_lock,
    )
    from capa_simulation.components.equipment_scenario_status import (
        loaded_revision_message,
        stale_save_warning,
    )

    basis = EquipmentSaveBasis(
        "setup", "셋업", release_no=1, stale=True, revision_no=seen, latest_revision_no=latest
    )
    lock = _stale_lock_message(basis)
    assert lock.startswith(f"「셋업」 {subject} 더 새롭습니다 — 지금 보는 r{seen}에서는")
    assert f"최신 {object_} 불러오세요." in lock
    delete = stale_delete_lock(basis)
    assert delete.startswith(f"지금 보는 {topic} 「셋업」 최신이 아니라 지울 수 없습니다")
    assert delete.endswith(f"최신 {object_} 불러온 뒤 지우세요.")
    assert stale_save_warning(seen, latest).startswith(
        f"지금 보는 {topic} 최신(r{latest})이 아니라"
    )
    assert (
        loaded_revision_message("셋업", latest) == f"설비 시나리오 「셋업」 {object_} 불러왔습니다."
    )


def test_the_save_always_does_what_the_request_defaults_say() -> None:
    """저장 자리에 체크가 없어 저장 요청 기본값이 곧 동작이다 — 질문 1(공식 발행)·F6(새 호기 함께
    넣기)·F2(새 비가동 모든 시나리오) 모두 켬(검수표 11/02 equip-13 — 지금 기본값 그대로)."""
    defaults = {field.name: field.default for field in fields(EquipmentSaveRequest)}
    assert defaults["publish_official"] is True
    assert defaults["propagate_new_units"] is True and defaults["propagate_new_downtime"] is True


def test_the_save_result_names_both_sides_the_propagation_the_release_and_removed_units() -> None:
    from datetime import datetime

    common = EquipmentRevisionSummary("c3", 3, None, 0, 2, 0, datetime(2026, 10, 24))
    schedule = EquipmentScheduleRevisionSummary(
        "s5", "operations", 5, "save", datetime(2026, 10, 24)
    )
    result = EquipmentSaveResult(
        common=common,
        schedule=schedule,
        propagated=(
            PropagatedRevision(
                "setup", "셋업 실무", 4, 2, downtime=(("EQ-NEW", "PM", "2026-09-01"),), skipped=1
            ),
        ),
        release_no=3,
        new_units=("EQ-NEW",),
        removed_units=("EQ-OLD",),
        removed_elsewhere=("셋업 실무", "반입 지연"),
    )

    message = save_result_message(result, scenario_name="운영 일정")

    assert "공통 대장 r3 · 「운영 일정」 r5" in message
    assert "「셋업 실무」 r4(호기 2대 · 비가동 1건)" in message
    assert "비가동 1건은" in message
    # 첫 문장이 일어난 일이다 — 알림창은 앞 60자 안팎만 보인다(`alerts.SHORT_LIMIT`).
    assert message.startswith(
        "설비 데이터를 저장했습니다 — 지운 호기 1대(다른 설비 시나리오 2개 일정도 빠짐) · "
        "공식 v3 지정 · 다른 설비 시나리오 1개에 호기 2대 · 비가동 1건."
    ), message
    assert message.index(" · 다른 설비 시나리오 1개에") <= SHORT_LIMIT
    assert "「새 호기」 칸에서" not in message
    # 일어난 일만 — 하는 법 · 어디에 반영되는지는 적지 않는다(2026-11-05 사용자 결정).
    assert "이름 바꾸기" not in message and "Space 현황" not in message

    withheld = save_result_message(
        EquipmentSaveResult(common=None, schedule=schedule, release_withheld=True),
        scenario_name="운영 일정",
    )
    assert "공식 지정은 하지 않았습니다" in withheld
    assert "시나리오 관리 › 설비 시나리오" in withheld


def test_column_help_says_common_status_or_scenario() -> None:
    assert scenario_column_help("Qual일정", "셋업 실무") == "시나리오 — 「셋업 실무」 에만 저장"
    assert scenario_column_help("시나리오 메모", None) == "시나리오 — 지금 설비 시나리오에만 저장"
    assert scenario_column_help("반입상태", None) == "공통 — 공식 일정 기준"
    assert scenario_column_help("Maker", None) == "공통 — 모든 설비 시나리오에 같은 값"


def _catalog(*, release_rev: str | None, latest: str, latest_no: int) -> EquipmentScenarioCatalog:
    from datetime import datetime

    return EquipmentScenarioCatalog(
        scenarios=(
            EquipmentScenarioSummary(
                "operations",
                "운영 일정",
                "ACTIVE",
                list_order=1,
                latest_schedule_revision_id=latest,
                latest_revision_no=latest_no,
                revision_count=latest_no,
            ),
        ),
        latest_release=(
            EquipmentRelease(3, "operations", release_rev, datetime(2026, 10, 24))
            if release_rev is not None
            else None
        ),
    )


def test_the_row_label_and_badge_follow_the_three_judgements() -> None:
    catalog = _catalog(release_rev="s12", latest="s12", latest_no=12)
    official = EquipmentSession(catalog, catalog.scenarios[0], "s12")
    assert equipment_value_label(official) == "운영 일정 · r12"
    assert equipment_status_badge(official, unsaved=False) == ":green-badge[공식 v3]"
    assert equipment_status_badge(official, unsaved=True) == ":orange-badge[미저장 변경]"

    newer = _catalog(release_rev="s12", latest="s14", latest_no=14)
    stale = EquipmentSession(newer, newer.scenarios[0], "s12")
    assert stale.stale and stale.is_official_pair
    # 공식 발행 쌍이면 낡아도 「공식 v3」 이 먼저다 — 낡음은 본문 배너와 잠근 칸이 말한다.
    assert equipment_status_badge(stale, unsaved=False) == ":green-badge[공식 v3]"
    older = EquipmentSession(newer, newer.scenarios[0], "s11")
    assert equipment_status_badge(older, unsaved=False) == ":orange-badge[최신 r14 있음]"
    # 미저장 편집이 있어도 낡음이 가려지지 않는다 — 저장하려 할 때에야 거절로 알게 되지 않게
    # (공식 발행 쌍이어도 낡으면 저장은 같은 까닭으로 거절된다).
    assert equipment_status_badge(older, unsaved=True) == (
        ":orange-badge[미저장 변경 · 최신 r14 있음]"
    )
    assert equipment_status_badge(stale, unsaved=True) == (
        ":orange-badge[미저장 변경 · 최신 r14 있음]"
    )
    unpublished = _catalog(release_rev="s12", latest="s14", latest_no=14)
    latest = EquipmentSession(unpublished, unpublished.scenarios[0], "s14")
    assert equipment_status_badge(latest, unsaved=False) == ":gray-badge[저장된 리비전]"


# ── app.py 와 함께 ─────────────────────────────────────────────────────────────────────


@pytest.fixture
def _shell(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AppTest:
    """빈 시나리오 DB(내장 시드) + 래퍼로 한 번 저장한 설비 DB 를 보는 `app.py`."""
    import capa_simulation.components.horizontal_scrollbar as horizontal_scrollbar
    import capa_simulation.components.intro_overlay as intro_overlay
    import capa_simulation.components.intro_summary as intro_summary
    import capa_simulation.settings as settings

    monkeypatch.setattr(settings, "DUCKDB_PATH", tmp_path / "scenario.duckdb")
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", tmp_path / "equipment.duckdb")
    monkeypatch.setattr(horizontal_scrollbar, "render_horizontal_scrollbar", lambda *a, **k: None)
    monkeypatch.setattr(intro_overlay, "render_intro_overlay", lambda: None)
    monkeypatch.setattr(intro_summary, "_SUMMARY", lambda **kwargs: None)
    _seeded(tmp_path)
    return AppTest.from_file(str(APP_PATH), default_timeout=300)


def _field(app: AppTest) -> Any:
    return next(
        (button for button in app.sidebar.button if button.key == EQUIPMENT_SCENARIO_FIELD_KEY),
        None,
    )


def _sidebar_captions(app: AppTest) -> list[str]:
    return [str(item.value) for item in app.sidebar.caption]


def test_the_row_stands_on_the_equipment_screens_with_this_runs_label(_shell: AppTest) -> None:
    app = _shell.run()
    assert _field(app) is None  # HOME 은 설비 시나리오를 읽지 않는다

    # Space 현황도 고를 수 있는 줄이다(설비 시나리오 2단계 S3 — 그 시나리오의 배치를 그린다).
    for spec in (
        AVAILABLE_EQUIPMENT_STATUS,
        REQUIRED_SHORTENING,
        PROCESS_CAPA_DETAIL,
        SPACE_STATUS,
    ):
        app.switch_page(spec.path).run()
        assert not app.exception, [item.message for item in app.exception]
        field = _field(app)
        assert field is not None, spec.path
        assert field.label == "운영 일정 · r1" and not field.disabled
        assert ":green-badge[공식 v1]" in _sidebar_captions(app)


def test_every_equipment_tab_has_the_equipment_row(_shell: AppTest) -> None:
    """설비 데이터를 읽지 않던 Qual 마감 계산기 탭은 필요 단축 일정 팝업으로 옮겼다(2026-10-24) —
    가용설비 현황에는 줄을 빼는 탭이 없다."""
    assert AVAILABLE_EQUIPMENT_STATUS.equipment_scenario_tabs is None
    app = _shell.run()
    app.switch_page(AVAILABLE_EQUIPMENT_STATUS.path).run()
    assert _field(app) is not None
    app.session_state[EQUIPMENT_TAB_KEY] = EQUIPMENT_SUMMARY_TAB
    app.session_state[EQUIPMENT_SUMMARY_TAB_KEY] = EQUIPMENT_GAP_TAB
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    assert _field(app) is not None


def test_the_badge_turns_when_someone_else_publishes_in_the_same_run(
    _shell: AppTest, tmp_path: Path
) -> None:
    """공식이 바뀌면 고정한 세션 줄은 그 회차에 「최신 r2 있음」 으로 바뀐다 — 줄을 페이지가 그
    회차 목록으로 그리므로 한 회차 늦지 않는다."""
    app = _shell.run()
    app.switch_page(AVAILABLE_EQUIPMENT_STATUS.path).run()
    repository = DuckDBEquipmentRepository(tmp_path / "equipment.duckdb")
    session = _session(repository)
    repository.save_equipment(
        _request(session, equipment=_set(session.equipment, "EQ-02", "Qual일정", "2026-08-24"))
    )
    app.run()

    assert not app.exception, [item.message for item in app.exception]
    field = _field(app)
    assert field is not None and field.label == "운영 일정 · r1"
    assert ":orange-badge[최신 r2 있음]" in _sidebar_captions(app)


def test_the_shell_never_opens_the_equipment_repository_and_a_warm_page_run_does_not_either(
    _shell: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`app.py` 는 설비 DB 를 열지 않는다(HOME 회차에 저장소 호출 0). 설비 화면도 바뀐 것 없는
    회차는 목록·공통 최신·합친 본문을 캐시에서 받아 저장소를 부르지 않는다."""
    calls: list[str] = []
    for name, value in list(vars(DuckDBEquipmentRepository).items()):
        if name.startswith("__") or not callable(value):
            continue

        def counted(*args: object, __name: str = name, __func: Any = value, **kw: object) -> Any:
            calls.append(__name)
            return __func(*args, **kw)

        monkeypatch.setattr(DuckDBEquipmentRepository, name, counted)

    app = _shell.run()
    assert not app.exception, [item.message for item in app.exception]
    assert calls == []

    app.switch_page(AVAILABLE_EQUIPMENT_STATUS.path).run()
    assert not app.exception, [item.message for item in app.exception]
    assert calls  # 첫 진입은 읽는다
    calls.clear()
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    assert calls == []


# ── 팝업 ─────────────────────────────────────────────────────────────────────────────


def _popup(database: str, page_file: str) -> None:
    """설비 화면 한 회차 + 팝업 본문(호스트 프래그먼트 없이 본문만). `edit` 이면 처음 한 번 공통 칸
    하나를 고친다."""
    from pathlib import Path

    import streamlit as st

    from capa_simulation.components.equipment_data_workspace import (
        ensure_equipment_drafts,
        replace_equipment_buffer,
    )
    from capa_simulation.components.equipment_scenario_status import (
        render_equipment_scenario_dialog_body,
    )
    from capa_simulation.equipment_scenario_activation import resolve_equipment_session

    session = resolve_equipment_session(database)
    frames = ensure_equipment_drafts(session.snapshot)
    if st.session_state.get("edit") and not st.session_state.get("edited"):
        edited = frames[1].copy()
        edited.loc[edited.index[0], "담당자"] = "팝업 저장"
        replace_equipment_buffer((frames[0], edited, frames[2]))
        st.session_state["edited"] = True
    st.session_state["now"] = (session.scenario_name, session.revision_no)
    render_equipment_scenario_dialog_body(Path(database), page_file=page_file)


def test_the_popup_loads_another_scenario_and_says_so(tmp_path: Path) -> None:
    from capa_simulation.components.equipment_scenario_status import (
        DIALOG_REVISION_KEY,
        DIALOG_SCENARIO_KEY,
        FLASH_KEY,
        LOAD_BUTTON_KEY,
    )

    repository = _seeded(tmp_path)
    clone = _clone(repository)
    app = AppTest.from_function(
        _popup,
        args=(str(repository.database_path), Path(AVAILABLE_EQUIPMENT_STATUS.path).name),
        default_timeout=60,
    ).run()
    assert not app.exception, [item.message for item in app.exception]
    assert app.session_state["now"] == ("운영 일정", 1)

    app.selectbox(key=DIALOG_SCENARIO_KEY).set_value(clone.equipment_scenario_id).run()
    assert app.session_state[DIALOG_REVISION_KEY] == clone.latest_schedule_revision_id
    app.button(key=LOAD_BUTTON_KEY).click().run()

    assert not app.exception, [item.message for item in app.exception]
    assert app.session_state["now"] == ("셋업 실무", 1)
    assert app.session_state[FLASH_KEY] == "설비 시나리오 「셋업 실무」 r1을 불러왔습니다."


@pytest.mark.parametrize(
    ("page", "modes"),
    [
        (AVAILABLE_EQUIPMENT_STATUS.path, ["불러오기", "저장"]),
        (REQUIRED_SHORTENING.path, ["불러오기", "저장"]),
        (PROCESS_CAPA_DETAIL.path, None),
    ],
)
def test_the_save_section_stands_only_on_the_screens_that_build_the_draft(
    tmp_path: Path, page: str, modes: list[str] | None
) -> None:
    from capa_simulation.components.equipment_scenario_status import (
        EQUIPMENT_SCENARIO_DIALOG_MODE_KEY,
    )

    repository = _seeded(tmp_path)
    app = AppTest.from_function(
        _popup, args=(str(repository.database_path), Path(page).name), default_timeout=60
    ).run()

    assert not app.exception, [item.message for item in app.exception]
    controls = [
        widget
        for widget in app.get("button_group")
        if getattr(widget, "key", None) == EQUIPMENT_SCENARIO_DIALOG_MODE_KEY
    ]
    if modes is None:
        assert controls == []
    else:
        assert [list(getattr(widget, "options", ())) for widget in controls] == [modes]


def test_the_popup_save_writes_the_edit_into_the_session_scenario(tmp_path: Path) -> None:
    from capa_simulation.components.equipment_scenario_status import (
        EQUIPMENT_SCENARIO_DIALOG_MODE_KEY,
        FLASH_KEY,
        SAVE_BUTTON_KEY,
        SAVE_MODE,
    )

    repository = _seeded(tmp_path)
    app = AppTest.from_function(
        _popup,
        args=(str(repository.database_path), Path(AVAILABLE_EQUIPMENT_STATUS.path).name),
        default_timeout=60,
    )
    app.session_state["edit"] = True
    app.session_state[EQUIPMENT_SCENARIO_DIALOG_MODE_KEY] = SAVE_MODE
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    assert not app.button(key=SAVE_BUTTON_KEY).disabled
    app.button(key=SAVE_BUTTON_KEY).click().run()

    assert not app.exception, [item.message for item in app.exception]
    assert "공통 대장 r2" in app.session_state[FLASH_KEY].message
    assert repository.list_revisions()[0].revision_no == 2


def _popup_with_edits(database: str, page_file: str) -> None:
    """`_popup` 과 같되 처음 한 번 `edits`((설비명, 칸, 값))를 편집본에 넣고, `downtime`((설비명,
    유형, 시작일))이 있으면 비가동 한 줄을 더한다."""
    from pathlib import Path

    import pandas as pd
    import streamlit as st

    from capa_simulation.components.equipment_data_workspace import (
        ensure_equipment_drafts,
        replace_equipment_buffer,
    )
    from capa_simulation.components.equipment_scenario_status import (
        render_equipment_scenario_dialog_body,
    )
    from capa_simulation.equipment_scenario_activation import resolve_equipment_session

    session = resolve_equipment_session(database)
    frames = ensure_equipment_drafts(session.snapshot)
    edits = st.session_state.get("edits") or []
    downtime = st.session_state.get("downtime")
    if (edits or downtime) and not st.session_state.get("edited"):
        edited = frames[1].copy()
        for name, column, value in edits:
            edited.loc[edited["설비명"].eq(name), column] = value
        stops = frames[2]
        if downtime:
            name, kind, start = downtime
            row = {"설비명": name, "비가동유형": kind, "시작일": pd.Timestamp(start)}
            stops = pd.concat([stops, pd.DataFrame([row])], ignore_index=True)[stops.columns]
        replace_equipment_buffer((frames[0], edited, stops))
        st.session_state["edited"] = True
    render_equipment_scenario_dialog_body(Path(database), page_file=page_file)


def _section_with_edits(database: str) -> None:
    """시나리오 관리 「설비 시나리오」 탭 — 처음 한 번 `edits` 를 편집본에 넣는다."""
    import streamlit as st

    from capa_simulation.components.equipment_data_workspace import (
        ensure_equipment_drafts,
        replace_equipment_buffer,
    )
    from capa_simulation.components.equipment_scenario_management import (
        render_equipment_scenario_management,
    )
    from capa_simulation.equipment_scenario_activation import resolve_equipment_session

    session = resolve_equipment_session(database)
    frames = ensure_equipment_drafts(session.snapshot)
    if not st.session_state.get("edited"):
        edited = frames[1].copy()
        for name, column, value in st.session_state["edits"]:
            edited.loc[edited["설비명"].eq(name), column] = value
        replace_equipment_buffer((frames[0], edited, frames[2]))
        st.session_state["edited"] = True
    render_equipment_scenario_management(database, session)


@pytest.mark.parametrize("place", ["팝업", "시나리오 관리"])
def test_a_load_locked_by_unsaved_edits_says_why_only_while_locked(
    tmp_path: Path, place: str
) -> None:
    """저장하지 않은 편집이 있으면 「불러오기」 가 잠기고 그 동안만 풍선이 까닭을 말한다 — 체크로
    풀리면 풍선이 없다(설계 규칙 UI-INP-07)."""
    from capa_simulation.components import equipment_scenario_management as management
    from capa_simulation.components import equipment_scenario_status as status

    repository = _seeded(tmp_path)
    database = str(repository.database_path)
    popup = place == "팝업"
    app = (
        AppTest.from_function(
            _popup_with_edits,
            args=(database, Path(AVAILABLE_EQUIPMENT_STATUS.path).name),
            default_timeout=60,
        )
        if popup
        else AppTest.from_function(_section_with_edits, args=(database,), default_timeout=60)
    )
    load_key = status.LOAD_BUTTON_KEY if popup else management.LOAD_BUTTON_KEY
    discard_key = status.DISCARD_KEY if popup else management.DISCARD_KEY
    app.session_state["edits"] = [("EQ-01", "시나리오 메모", "저장 안 한 메모")]
    app.run()
    app.run()

    assert not app.exception, [item.message for item in app.exception]
    locked = app.button(key=load_key)
    assert locked.disabled
    assert locked.help == management.LOAD_DISCARD_HELP

    app.checkbox(key=discard_key).check().run()
    assert not app.exception, [item.message for item in app.exception]
    unlocked = app.button(key=load_key)
    assert not unlocked.disabled
    assert not unlocked.help


def test_a_load_with_no_revision_says_so_before_the_discard_check() -> None:
    """리비전이 없으면 체크로도 풀리지 않는다 — 그 까닭이 먼저고, 잠기지 않았으면 풍선이 없다."""
    from capa_simulation.components.equipment_scenario_management import LOAD_DISCARD_HELP
    from capa_simulation.components.equipment_scenario_status import (
        NO_REVISIONS_LINE,
        load_locked_help,
    )

    assert load_locked_help(discard=False, has_revisions=False) == NO_REVISIONS_LINE
    assert load_locked_help(discard=True, has_revisions=False) == NO_REVISIONS_LINE
    assert load_locked_help(discard=False, has_revisions=True) == LOAD_DISCARD_HELP
    assert load_locked_help(discard=True, has_revisions=True) is None


def test_a_stale_popup_save_names_the_schedule_cells_to_undo_before_and_after_the_click(
    tmp_path: Path,
) -> None:
    """낡기 전에 일정·시나리오 메모 칸과 공통 칸을 고친 세션 — 팝업 「저장」 은 경고 글에 그 칸 수와
    고칠 길(되돌리면 공통 칸은 저장된다)을 적고, 누르면 같은 글로 거부한다(예전에는 「공통 칸만
    저장됩니다」 라더니 「화면을 다시 불러와 …」 로 통째로 거부했다 — 다시 불러오면 공통 편집까지
    잃는다). 그 칸을 되돌리면 공통 칸이 저장된다(설비 마스터 탭의 고칠 것 줄과 같은 판정)."""
    from capa_simulation.components.equipment_data_workspace import (
        BUFFER_KEY,
        EQUIPMENT_DRAFT_KEY,
        STALE_SCENARIO_EDITS_ELSEWHERE,
    )
    from capa_simulation.components.equipment_scenario_status import (
        EQUIPMENT_SCENARIO_DIALOG_MODE_KEY,
        FLASH_KEY,
        SAVE_BUTTON_KEY,
        SAVE_MODE,
    )

    repository = _seeded(tmp_path)
    clone = _clone(repository, "E2E~가정~D")
    app = AppTest.from_function(
        _popup_with_edits,
        args=(str(repository.database_path), Path(AVAILABLE_EQUIPMENT_STATUS.path).name),
        default_timeout=60,
    )
    _select(app, clone.equipment_scenario_id, clone.latest_schedule_revision_id)
    app.session_state["edits"] = [
        ("EQ-01", "시나리오 메모", "낡기 전 메모"),
        ("EQ-01", "담당자", "공통 담당"),
    ]
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    theirs = _session(repository, clone.equipment_scenario_id)
    repository.save_equipment(
        _request(
            theirs,
            clone.equipment_scenario_id,
            equipment=_set(theirs.equipment, "EQ-02", "Qual일정", "2026-09-01"),
        )
    )
    app.session_state[EQUIPMENT_SCENARIO_DIALOG_MODE_KEY] = SAVE_MODE
    app.run()
    assert not app.exception, [item.message for item in app.exception]

    line = STALE_SCENARIO_EDITS_ELSEWHERE.format(cells=1, units=1, spots="EQ\\-01 시나리오 메모")
    warnings = [str(item.value) for item in app.warning]
    assert any("공통 칸만 저장됩니다" in text for text in warnings)
    assert line in warnings
    before = len(repository.list_revisions())
    app.button(key=SAVE_BUTTON_KEY).click().run()
    assert not app.exception, [item.message for item in app.exception]
    # 아무것도 저장하지 않은 거부는 팝업 안 상자가 아니라 알림창 · Alarm 이다(설계 규칙 UI-NTF-03 —
    # 사이드바 줄의 알림 칸이 다음 회차에 낸다, 이 대본에는 그 줄이 없어 담긴 채 남는다).
    assert [str(item.value) for item in app.error] == []
    refused = app.session_state[FLASH_KEY]
    assert (refused.kind, refused.popup_only) == ("error", True)
    assert refused.message == f"저장하지 못했습니다: {line}"
    assert len(repository.list_revisions()) == before

    frames = app.session_state[BUFFER_KEY]
    saved = app.session_state[EQUIPMENT_DRAFT_KEY]
    reverted = frames[1].copy()
    reverted.loc[reverted["설비명"].eq("EQ-01"), "시나리오 메모"] = saved.loc[
        saved["설비명"].eq("EQ-01"), "시나리오 메모"
    ].to_numpy()
    app.session_state[BUFFER_KEY] = (frames[0], reverted, frames[2])
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    assert line not in [str(item.value) for item in app.warning]
    app.button(key=SAVE_BUTTON_KEY).click().run()
    assert not app.exception, [item.message for item in app.exception]
    assert "공통 대장 r2" in app.session_state[FLASH_KEY].message
    assert len(repository.list_revisions()) == before + 1


def test_a_popup_save_refusal_keeps_the_tildes_of_the_scenario_name(tmp_path: Path) -> None:
    """팝업 「저장」 의 거부 글이 담은 설비 시나리오 이름(「E2E~가정~D」)은 물결표 그대로다 — 낡기
    전에 비가동 한 줄을 더한 세션의 저장은 저장소가 「다른 사용자가 먼저 「…」 r2를 저장해」 로
    거부하고, 그 글을 마크다운이 「E2E<del>가정</del>D」 로 그렸다."""
    from capa_simulation.components.equipment_scenario_status import (
        EQUIPMENT_SCENARIO_DIALOG_MODE_KEY,
        FLASH_KEY,
        SAVE_BUTTON_KEY,
        SAVE_MODE,
    )

    repository = _seeded(tmp_path)
    clone = _clone(repository, "E2E~가정~D")
    app = AppTest.from_function(
        _popup_with_edits,
        args=(str(repository.database_path), Path(AVAILABLE_EQUIPMENT_STATUS.path).name),
        default_timeout=60,
    )
    _select(app, clone.equipment_scenario_id, clone.latest_schedule_revision_id)
    app.session_state["downtime"] = ("EQ-01", "공사", "2026-09-05")
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    theirs = _session(repository, clone.equipment_scenario_id)
    repository.save_equipment(
        _request(
            theirs,
            clone.equipment_scenario_id,
            equipment=_set(theirs.equipment, "EQ-02", "Qual일정", "2026-09-01"),
        )
    )
    app.session_state[EQUIPMENT_SCENARIO_DIALOG_MODE_KEY] = SAVE_MODE
    app.run()
    app.button(key=SAVE_BUTTON_KEY).click().run()

    assert not app.exception, [item.message for item in app.exception]
    # 거부는 알림창 · Alarm 으로 가는 칸에 마크다운 원문으로 담긴다(물결표를 막은 채).
    refused = app.session_state[FLASH_KEY].message
    assert "다른 사용자가 먼저 「E2E\\~가정\\~D」 r2를 저장해" in refused, refused


def _row_and_popup(database: str, page_file: str) -> None:
    """사이드바 설비 시나리오 줄(저장 결과·세션 이동 알림을 그린다) + 팝업 본문. 처음 한 번
    `edits`((설비명, 칸, 값))를 편집본에 넣는다."""
    from pathlib import Path

    import streamlit as st

    from capa_simulation.components.equipment_data_workspace import (
        ensure_equipment_drafts,
        replace_equipment_buffer,
    )
    from capa_simulation.components.equipment_scenario_status import (
        render_equipment_scenario_dialog_body,
        render_equipment_scenario_row,
    )
    from capa_simulation.equipment_scenario_activation import resolve_equipment_session

    session = resolve_equipment_session(database)
    frames = ensure_equipment_drafts(session.snapshot)
    edits = st.session_state.get("edits") or []
    if edits and not st.session_state.get("edited"):
        edited = frames[1].copy()
        for name, column, value in edits:
            edited.loc[edited["설비명"].eq(name), column] = value
        replace_equipment_buffer((frames[0], edited, frames[2]))
        st.session_state["edited"] = True
    render_equipment_scenario_row(session)
    if st.session_state.get("popup", True):
        render_equipment_scenario_dialog_body(Path(database), page_file=page_file)


def test_the_popup_save_result_keeps_the_tildes_of_the_scenario_name(tmp_path: Path) -> None:
    """팝업 저장 뒤 결과 알림(「…「E2E~가정~D」 r2.」)은 물결표 그대로다 — 설비 마스터 탭은 같은
    `save_result_message` 를 감싸 그리는데 팝업 쪽은 그대로 그려 「E2E<del>가정</del>D」 가 됐다.
    2026-11-03(결정 보드 D3 (가))부터 사이드바 줄 아래가 아니라 오른쪽 아래 알림창이다 — 알림창은
    평문(`textContent`)이라 이름의 물결표가 그대로 보인다."""
    from capa_simulation.components.equipment_scenario_status import (
        EQUIPMENT_SCENARIO_DIALOG_MODE_KEY,
        SAVE_BUTTON_KEY,
        SAVE_MODE,
    )

    repository = _seeded(tmp_path)
    clone = _clone(repository, "E2E~가정~D")
    app = AppTest.from_function(
        _row_and_popup,
        args=(str(repository.database_path), Path(AVAILABLE_EQUIPMENT_STATUS.path).name),
        default_timeout=60,
    )
    _select(app, clone.equipment_scenario_id, clone.latest_schedule_revision_id)
    app.session_state["edits"] = [("EQ-01", "시나리오 메모", "팝업 저장")]
    app.session_state[EQUIPMENT_SCENARIO_DIALOG_MODE_KEY] = SAVE_MODE
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    app.button(key=SAVE_BUTTON_KEY).click().run()

    assert not app.exception, [item.message for item in app.exception]
    assert not app.sidebar.success
    sent = [str(note["full"]) for note in alert_notes(app) if note.get("flash") == "success"]
    assert any("「E2E~가정~D」 r2" in text for text in sent), sent


def test_the_session_move_notice_keeps_the_tildes_of_the_scenario_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """고정 쌍이 합쳐지지 않아 그 시나리오 최신으로 옮긴 알림(「「…」 r1을 … 합칠 수 없어」)은 날
    설비 시나리오 이름을 담는다 — 사이드바 줄과 시나리오 관리 구획 모두 사건 알림(`SB-14` —
    알림창 · Alarm, 평문)으로 물결표 그대로 낸다(자리에는 그리지 않는다)."""
    import capa_simulation.settings as settings

    repository = _seeded(tmp_path)
    repository.rename_equipment_scenario(OPERATIONS, name="운영~일정~A", expected_name="운영 일정")
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", repository.database_path)

    def unmergeable() -> None:
        first = _session(repository)
        repository.save_equipment(
            _request(first, equipment=_set(first.equipment, "EQ-02", "Qual일정", None))
        )
        second = _session(repository)
        repository.save_equipment(
            _request(second, equipment=_set(second.equipment, "EQ-02", "Qual상태", None))
        )

    row = AppTest.from_function(
        _row_and_popup,
        args=(str(repository.database_path), Path(AVAILABLE_EQUIPMENT_STATUS.path).name),
        default_timeout=60,
    )
    row.session_state["popup"] = False
    row.run()
    assert not row.exception, [item.message for item in row.exception]
    unmergeable()
    row.run()
    assert not row.exception, [item.message for item in row.exception]
    # 세션 이동은 사건 알림(`SB-14` — 오른쪽 아래 알림창, 평문)이다. 사이드바 줄 아래에 그리지
    # 않는다.
    assert not row.sidebar.warning
    moved = [str(note["full"]) for note in alert_notes(row) if note.get("code") == "SB-14"]
    assert any("「운영~일정~A」 r1" in text for text in moved), moved

    def section() -> None:
        from capa_simulation.components.equipment_scenario_management import (
            render_equipment_scenario_section,
        )

        render_equipment_scenario_section()

    pinned = repository.list_schedule_revisions(OPERATIONS)[-1]
    app = AppTest.from_function(section, default_timeout=60)
    _select(app, OPERATIONS, pinned.schedule_revision_id)
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    assert not [item for item in app.warning if "합칠 수 없어" in str(item.value)]
    warnings = [str(note["full"]) for note in events(app, "SB-14")]
    assert any(f"「운영~일정~A」 r{pinned.revision_no}" in text for text in warnings), warnings


def test_the_popup_save_note_names_the_small_editors_apply_button(tmp_path: Path) -> None:
    """「저장」 구획의 말은 단추 풍선 한 줄이다(검수표 11/02 equip-13) — 늘 하는 일 · 작은 편집표의
    적용 전 편집은 Guide 다. 걷힌 옛 폼의 「보기 적용」 을 가리키지 않는다(E2E — 칸을 고친 뒤 팝업
    「저장」 을 연 꼴)."""
    from capa_simulation.components.equipment_scenario_status import (
        EQUIPMENT_SCENARIO_DIALOG_MODE_KEY,
        SAVE_BUTTON_HELP,
        SAVE_BUTTON_KEY,
        SAVE_MODE,
    )

    repository = _seeded(tmp_path)
    app = AppTest.from_function(
        _popup,
        args=(str(repository.database_path), Path(AVAILABLE_EQUIPMENT_STATUS.path).name),
        default_timeout=60,
    )
    app.session_state["edit"] = True
    app.session_state[EQUIPMENT_SCENARIO_DIALOG_MODE_KEY] = SAVE_MODE
    app.run()

    assert not app.exception, [item.message for item in app.exception]
    captions = [str(item.value) for item in app.caption]
    # 설명 줄 · 체크는 없다 — 무엇이 어디로 저장되나는 저장 단추 풍선 한 줄이다.
    assert not any("편집본에 적용" in caption for caption in captions)
    assert not list(app.checkbox)
    assert not any("공통 칸은 공통 대장" in caption for caption in captions)
    assert app.button(key=SAVE_BUTTON_KEY).help == SAVE_BUTTON_HELP
    assert "바뀐 쪽만 새 리비전이 됩니다" in SAVE_BUTTON_HELP
    for gone in ("편집본에 적용", "새 호기", "새 비가동", "지운 호기"):
        assert gone not in SAVE_BUTTON_HELP, gone
    assert not any("보기 적용" in caption or "폼에서" in caption for caption in captions)


def test_a_stale_popup_save_offers_loading_the_latest_beside_the_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """낡은 세션 팝업 「저장」 의 거절 곁에 「최신 rN 불러오기(변경 버림)」 — 누르면 세션이 그 설비
    시나리오 최신으로 옮고 저장 안 한 편집은 버려지며 사이드바 줄이 불러왔다고 알린다(E2E #79 —
    거절 글만 있어 사이드바 팝업 「불러오기」 로 다시 찾아가야 했다).

    팝업은 조건 팝업 호스트 프래그먼트 안이라 콜백으로 옮기면 그 프래그먼트만 다시 돌아 페이지가
    낡은 세션 그대로 남는다 — 팝업 「불러오기」 처럼 옮긴 뒤 앱 전체 재실행(`st.rerun()`, 범위
    인자 없음)을 부르는지 본다(AppTest 는 프래그먼트만 다시 돌리지 못해 부름을 기록한다)."""
    import streamlit

    from capa_simulation.components.equipment_data_workspace import BUFFER_KEY
    from capa_simulation.components.equipment_scenario_status import (
        EQUIPMENT_SCENARIO_DIALOG_MODE_KEY,
        FLASH_KEY,
        LOAD_LATEST_BUTTON_KEY,
        SAVE_MODE,
    )

    repository = _seeded(tmp_path)
    clone = _clone(repository, "셋업 실무")
    app = AppTest.from_function(
        _popup_with_edits,
        args=(str(repository.database_path), Path(AVAILABLE_EQUIPMENT_STATUS.path).name),
        default_timeout=60,
    )
    _select(app, clone.equipment_scenario_id, clone.latest_schedule_revision_id)
    app.session_state["edits"] = [("EQ-01", "시나리오 메모", "낡기 전 메모")]
    app.run()
    theirs = _session(repository, clone.equipment_scenario_id)
    repository.save_equipment(
        _request(
            theirs,
            clone.equipment_scenario_id,
            equipment=_set(theirs.equipment, "EQ-02", "Qual일정", "2026-09-01"),
        )
    )
    app.session_state[EQUIPMENT_SCENARIO_DIALOG_MODE_KEY] = SAVE_MODE
    app.run()
    assert not app.exception, [item.message for item in app.exception]

    button = app.button(key=LOAD_LATEST_BUTTON_KEY)
    assert button.label == "최신 r2 불러오기(변경 버림)"
    reruns: list[tuple[tuple[object, ...], dict[str, object]]] = []
    original = streamlit.rerun

    def record(*args: Any, **kwargs: Any) -> None:
        reruns.append((args, kwargs))
        original(*args, **kwargs)

    monkeypatch.setattr(streamlit, "rerun", record)
    button.click().run()

    assert not app.exception, [item.message for item in app.exception]
    assert reruns == [((), {})]
    latest = next(
        item
        for item in repository.list_equipment_scenarios()
        if item.equipment_scenario_id == clone.equipment_scenario_id
    )
    assert app.session_state[SELECTION_KEY] == {
        "scenario_id": clone.equipment_scenario_id,
        "schedule_revision_id": latest.latest_schedule_revision_id,
    }
    assert "r2" in app.session_state[FLASH_KEY] and "불러왔습니다" in app.session_state[FLASH_KEY]
    memos = app.session_state[BUFFER_KEY][1]["시나리오 메모"].astype("string")
    assert not memos.eq("낡기 전 메모").fillna(False).any()


@pytest.mark.parametrize("downtime", [False, True], ids=["common-only", "new-downtime"])
def test_a_hypothetical_popup_save_publishes_only_when_it_reaches_the_official(
    tmp_path: Path, downtime: bool
) -> None:
    """가정 설비 시나리오 세션의 팝업 「저장」 은 체크 없이 저장하고, 공식에 넣을 것이 없으면 공식
    발행이 그대로다(옛 체크가 서지 않던 길과 같은 결과 — E2E #135). 새 비가동처럼 함께 넣기로 공식
    설비 시나리오에 새 리비전이 생기는 저장이면 공식으로 발행한다 — 설비 마스터 탭과 같은 규칙."""
    from capa_simulation.components.equipment_scenario_status import (
        EQUIPMENT_SCENARIO_DIALOG_MODE_KEY,
        SAVE_BUTTON_KEY,
        SAVE_MODE,
    )

    repository = _seeded(tmp_path)
    clone = _clone(repository, "셋업 실무")
    app = AppTest.from_function(
        _popup_with_edits,
        args=(str(repository.database_path), Path(AVAILABLE_EQUIPMENT_STATUS.path).name),
        default_timeout=60,
    )
    _select(app, clone.equipment_scenario_id, clone.latest_schedule_revision_id)
    app.session_state["edits"] = [("EQ-01", "담당자", "공통 담당")]
    if downtime:
        app.session_state["downtime"] = ("EQ-01", "PM", "2026-11-03")
    app.session_state[EQUIPMENT_SCENARIO_DIALOG_MODE_KEY] = SAVE_MODE
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    assert not list(app.checkbox)

    before = repository.latest_equipment_release()
    assert before is not None
    app.button(key=SAVE_BUTTON_KEY).click()
    app.run()
    assert not app.exception, [item.message for item in app.exception]

    after = repository.latest_equipment_release()
    assert after is not None
    assert after.release_no == before.release_no + (1 if downtime else 0)


def _manual(repository: DuckDBEquipmentRepository, scenario_id: str, units: float) -> str:
    """입력 비가동만 바꾼 새 리비전 하나 — 그 id."""
    saved = repository.save_schedule_manual_downtime(
        scenario_id,
        {("Process-A", 202608): units},
        processes=["Process-A"],
        months=[202608],
        expected_hash=None,
    )
    assert saved is not None
    return saved.schedule.schedule_revision_id


def test_a_manual_downtime_release_keeps_the_session_official(tmp_path: Path) -> None:
    """공식을 보던 세션 — 남이 입력 비가동만 저장해 공식 번호가 올라도 그 발행 쌍으로
    따라가고(기준선 저장이 막히지 않는다) 토큰이 같아 편집본이 산다."""
    repository = _seeded(tmp_path)
    app = _app(repository).run()
    before = _seen(app)
    newest = _manual(repository, OPERATIONS, 2.0)

    after = _seen(app.run())

    assert (after["revision_no"], after["latest_no"], after["release_no"]) == (2, 2, 2)
    assert after["official_pair"] and not after["stale"]
    assert after["token"] == before["token"]
    assert app.session_state[SELECTION_KEY]["schedule_revision_id"] == newest


def test_a_manual_downtime_save_does_not_lock_the_schedule_of_an_assumption(
    tmp_path: Path,
) -> None:
    """가정 시나리오에 고정한 세션 — 남의 입력 비가동 저장은 일정 칸을 잠그지 않고(낡음 아님), 값이
    다른 더 새 리비전이 있다는 것은 배지가 말한다. 남의 일정 저장은 지금처럼 낡음이다."""
    from capa_simulation.api.equipment_scenarios import open_session

    repository = _seeded(tmp_path)
    clone = _clone(repository)
    pair = (clone.equipment_scenario_id, clone.latest_schedule_revision_id)
    database = str(repository.database_path)
    _manual(repository, clone.equipment_scenario_id, 2.0)

    session = open_session(database, pair)

    assert (session.stale, session.manual_stale, session.newer) == (False, True, True)
    basis = session.save_basis()
    assert basis is not None and not basis.stale
    assert "최신 r2 있음" in equipment_status_badge(session, unsaved=False)
    # 일정만 저장하면 반대다 — 그 사이 입력 비가동이 되돌아와 지문이 같으면 Preference 는 열려 있다.
    _manual(repository, clone.equipment_scenario_id, 0.0)
    current = _session(repository, clone.equipment_scenario_id)
    repository.save_equipment(
        _request(
            current,
            clone.equipment_scenario_id,
            equipment=_set(current.equipment, "EQ-01", "Qual일정", "2026-08-20"),
        )
    )
    clear_equipment_repository()
    session = open_session(database, pair)
    assert (session.stale, session.manual_stale) == (True, False)
