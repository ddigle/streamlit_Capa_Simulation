# Purpose: 필요 단축 일정 「누적 진척」 띠 · 주차별 그림 · 설정 팝업의 기록과 목표를 화면으로 본다.

"""필요 단축 일정 「누적 진척」(2026-11-20 사용자 보드 답 누적-1 A · 누적-2 c · 누적-3 a · 누적-4
「한 줄 기록」 · 누적-5 a).

화면은 `test_required_shortening_tab` 의 흉내 스크립트로 돈다(빈 설비 DB 는 샘플 fleet, 저장본
DB 는 `test_shortening_progress_tab._saved_database`). 일수는 합성 예시(DEMO)다.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

import duckdb
import pandas as pd
import pytest
from alert_marks import active_state, flashed, texts
from process_board_press import apply_board, board_data, board_options, live_board
from streamlit.testing.v1 import AppTest
from test_required_shortening_tab import _csv, _database, _html, _run, _run_static
from test_shortening_progress_tab import _name_input as _baseline_name
from test_shortening_progress_tab import _progress_cards, _saved_database
from test_shortening_progress_tab import _save_button as _baseline_save

import capa_simulation.components.edit_file_tail as edit_file_tail
import capa_simulation.components.required_shortening_panel as required_shortening_panel
from capa_simulation.components.required_shortening_panel import (
    PROCESS_BOARD_KEY,
    REPORT_SNAPSHOT_ALERT,
    REPORT_XLSX_KEY,
    SHORTENING_DIALOG_HOST,
    SHORTENING_PROCESS_KEY,
    UNSAVED_SCENARIO_MARK,
)
from capa_simulation.components.shortening_cumulative import (
    _FILL_BUTTON_KEY,
    _FILL_KEY,
    _GOAL_CLEAR_KEY,
    _GOAL_SAVE_KEY,
    _RECORD_DELETE_KEY,
    _RECORD_SAVE_KEY,
    _WEEKS_BUTTON_KEY,
    CUMULATIVE_BUTTON_KEY,
    CUMULATIVE_DIALOG,
    CUMULATIVE_TITLE,
    SCREEN_TOTAL_KEY,
    ScreenTotal,
    strip_markup,
)
from capa_simulation.components.shortening_progress_panel import SHORTENING_COMPARE_KEY
from capa_simulation.components.shortening_report_workbook import SNAPSHOT_UNREAD_MARK
from capa_simulation.components.shortening_source import SHORTENING_BASIS_KEY
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.required_shortening import KIND_SHORTENED
from capa_simulation.services.shortening_progress_log import (
    PROGRESS_DAYS_MAX,
    ProgressEntry,
    ProgressGoal,
    ProgressGoalState,
    ProgressLog,
    ProgressWeek,
)
from capa_simulation.services.shortening_progress_reasons import (
    ProgressSnapshotDraft,
    snapshot_digest,
)

THIS_WEEK = ProgressWeek.of(date.today())


def _seed(
    database_path: Path, entries: list[tuple[ProgressWeek, int]], goal: ProgressGoal | None = None
) -> None:
    repository = DuckDBEquipmentRepository(database_path)
    for week, days in entries:
        repository.save_shortening_progress_entry(week, days, expected_days=None)
    if goal is not None:
        repository.save_shortening_progress_goal(goal, expected_version=None)


def _strip(app: AppTest) -> str:
    body = _html(app)
    start = body.index('<div class="shk-cum"')
    return body[start : body.index("</div>", start)]


def _charts(app: AppTest) -> list[dict[str, Any]]:
    return [json.loads(chart.proto.spec) for chart in app.get("plotly_chart")]


def _number(app: AppTest, label: str) -> Any:
    return next(widget for widget in app.number_input if widget.label == label)


def _open(app: AppTest) -> AppTest:
    app.button(key=CUMULATIVE_BUTTON_KEY).click().run()
    assert not app.exception
    assert app.session_state[SHORTENING_DIALOG_HOST.open_key] == CUMULATIVE_DIALOG
    return app


def test_without_records_the_strip_stands_with_marks_and_a_locked_weeks_button(
    tmp_path: Path,
) -> None:
    """누적-5 a — 진척 비교를 고르지 않아도 머리 한 줄이 KPI 위에 선다. 기록 · 목표가 없으면 점선
    표지(설계 규칙 UI-LAY-10)이고 「주차별」 은 잠겨 까닭 풍선을 단다(UI-INP-07)."""
    app = _run(_database(tmp_path))
    assert not app.exception
    strip = _strip(app)
    assert "기록 없음" in strip and "최종 목표 미지정" in strip
    body = _html(app)
    assert body.index('class="shk-cum"') < body.index('class="shk-kpis"')
    weeks = app.button(key=_WEEKS_BUTTON_KEY)
    assert weeks.disabled and "기록이 없습니다" in str(weeks.help)
    # 사이드바 상자 — 상자 = 단추 → 같은 제목 팝업(UI-LAY-01).
    assert CUMULATIVE_TITLE in [button.label for button in app.sidebar.button]
    clear_equipment_repository()


def test_the_strip_gives_way_from_the_first_record_and_stacks_the_overdue_note() -> None:
    """띠는 한 줄(UI-LAY-13) — 「첫 기록 … →」 과 「최종 목표 …」 가 따로 줄어(앞 글이 먼저, 목표
    칸이 좁으면 컨테이너 질의로 숨김) 목표 글이 남고, 목표 주차 지남은 남은 일수 아래 작은
    줄이다."""
    log = ProgressLog(
        entries=(
            ProgressEntry(ProgressWeek(2026, 40), 2200),
            ProgressEntry(ProgressWeek(2026, 46), 1790),
        ),
        goal=ProgressGoalState(goal=ProgressGoal(600, ProgressWeek(2026, 44)), version=1),
    )
    markup = strip_markup(log, date(2026, 11, 20))
    assert '<span class="shk-cum-route-from">첫 기록 2,200일(26-W40) →</span>' in markup
    assert '<span class="shk-cum-route-goal">최종 목표 600일(26-W44)</span>' in markup
    assert '남은 1,190일<span class="shk-cum-left-note">목표 주차 지남</span>' in markup
    assert "@container (max-width: 220px)" in markup


def test_records_draw_the_latest_days_change_and_what_is_left_to_the_goal(tmp_path: Path) -> None:
    """값은 기록 기준 — 마지막 기록 · 그 앞 기록 대비(늘면 ▲ 와 +) · 첫 기록 → 목표 막대와 남은
    일수. 「주차별」 을 누르면 띠 아래에 꺾은선 + 목표선이 펼쳐지고 앱 전체가 다시 돌아도 남는다."""
    database_path = _database(tmp_path)
    _seed(
        database_path,
        [(THIS_WEEK.shifted(-2), 142), (THIS_WEEK.shifted(-1), 120), (THIS_WEEK, 126)],
        ProgressGoal(30, THIS_WEEK.shifted(5)),
    )
    app = _run(database_path)
    assert not app.exception
    strip = _strip(app)
    assert "126일" in strip and THIS_WEEK.label in strip
    assert "지난 기록 대비 ▲ +6일" in strip
    assert f"최종 목표 30일({THIS_WEEK.shifted(5).label})" in strip
    assert "남은 96일" in strip
    assert not _charts(app)

    app.button(key=_WEEKS_BUTTON_KEY).click().run()
    assert not app.exception
    (figure,) = _charts(app)
    line = figure["data"][0]
    assert line["y"] == [142, 120, 126]
    assert line["marker"]["symbol"] == ["circle", "circle", "triangle-up"], "늘어난 주는 ▲"
    rises = figure["data"][1]
    assert rises["text"] == ["+6일"]
    shapes = figure["layout"]["shapes"]
    assert any(shape.get("y0") == 30 and shape.get("y1") == 30 for shape in shapes), "목표선"

    app.run()
    assert len(_charts(app)) == 1, "편 상태는 세션 칸 — 앱 전체 회차에도 남는다"
    app.button(key=_WEEKS_BUTTON_KEY).click().run()
    assert not _charts(app)
    clear_equipment_repository()


def test_this_weeks_value_is_locked_on_the_sample_fleet(tmp_path: Path) -> None:
    """샘플 fleet 은 기준선과 같은 까닭으로 「이번 주 값 넣기」 가 잠긴다 — 손으로는 적는다."""
    app = _open(_run(_database(tmp_path)))
    fill = app.button(key=_FILL_BUTTON_KEY)
    assert fill.disabled and "기준선과 같은 까닭" in str(fill.help)
    assert not app.button(key=_RECORD_SAVE_KEY).disabled
    clear_equipment_repository()


def test_a_record_is_filled_from_the_screen_saved_edited_and_deleted(tmp_path: Path) -> None:
    """「이번 주 값 넣기」 는 본문이 그린 화면 합계로 이번 주 칸을 채우고(고쳐 적을 수 있다) 「기록
    저장」 이 공용 기록에 남긴다. 팝업은 열린 채 띠가 새 값으로 선다(UI-STA-06), 결과는 알림창."""
    database_path, _ = _saved_database(tmp_path)
    app = _run(database_path)
    assert not app.exception
    total = app.session_state[SCREEN_TOTAL_KEY]
    assert isinstance(total, ScreenTotal) and total.refusal is None
    _open(app)

    fill = app.button(key=_FILL_BUTTON_KEY)
    assert not fill.disabled and f"{total.days:,}일" in str(fill.help)
    fill.click().run()
    assert not app.exception
    assert _number(app, "단축 필요일수").value == total.days
    _number(app, "단축 필요일수").set_value(total.days + 5).run()
    app.button(key=_RECORD_SAVE_KEY).click().run()
    assert not app.exception
    log = DuckDBEquipmentRepository(database_path).load_shortening_progress_log()
    assert [(entry.week, entry.days) for entry in log.entries] == [(THIS_WEEK, total.days + 5)]
    assert app.session_state[SHORTENING_DIALOG_HOST.open_key] == CUMULATIVE_DIALOG
    assert f"{total.days + 5:,}일" in _strip(app)
    assert any("누적 진척 기록을 저장했습니다" in text for text in texts(flashed(app)))

    # 같은 값으로 다시 누르면 쓰지 않는다(알림창 「바뀐 것이 없습니다」).
    app.button(key=_RECORD_SAVE_KEY).click().run()
    assert not app.exception
    assert DuckDBEquipmentRepository(database_path).load_shortening_progress_log().days_of(
        THIS_WEEK
    ) == (total.days + 5)

    app.button(key=_RECORD_DELETE_KEY).click().run()
    assert not app.exception
    assert not DuckDBEquipmentRepository(database_path).load_shortening_progress_log().entries
    assert "기록 없음" in _strip(app)
    clear_equipment_repository()


def _earlier_secure(draft: ProgressSnapshotDraft, days: int) -> ProgressSnapshotDraft:
    """첫 당긴 호기의 확보 시점(기존 Qual)을 `days` 일 늦춘 스냅숏 — 그 주에서 이 주로 오면 「Qual
    당김」 이다."""
    records = draft.units.to_dict("records")
    position = next(
        index
        for index, record in enumerate(records)
        if record["구분"] == KIND_SHORTENED and isinstance(record["기존 Qual"], date)
    )
    record = records[position]
    secure = record["기존 Qual"]
    assert isinstance(secure, date)
    records[position] = {
        **record,
        "기존 Qual": secure + timedelta(days=days),
        "단축일수": int(str(record["단축일수"])) + days,
    }
    units = pd.DataFrame(records, columns=list(draft.units.columns)).astype(
        {"단축일수": "Int64", "모듈 수": "Int64"}
    )
    moved = replace(draft, units=units, days=draft.days + days)
    return replace(moved, digest=snapshot_digest(moved))


def test_a_filled_save_keeps_the_screen_table_and_the_weeks_chart_tags_the_change(
    tmp_path: Path,
) -> None:
    """「이번 주 값 넣기」 로 저장하면 그 화면 호기 표가 기록과 함께 남고(설비 0037 — 합은 넣은
    화면 합계, 범위 · 기준은 그 화면), 앞 주도 넣기 근거가 있으면 「주차별」 그림에 그 주 까닭
    꼬리표가 선다(2026-11-20 · 21 보드 답 중간-1). 기록을 지우면 스냅숏도 지워진다."""
    database_path, _ = _saved_database(tmp_path)
    app = _run(database_path)
    total = app.session_state[SCREEN_TOTAL_KEY]
    assert isinstance(total, ScreenTotal) and total.refusal is None and total.units is not None
    _open(app)
    app.button(key=_FILL_BUTTON_KEY).click().run()
    app.button(key=_RECORD_SAVE_KEY).click().run()
    assert not app.exception
    repository = DuckDBEquipmentRepository(database_path)
    (snapshot,) = repository.load_shortening_progress_snapshots()
    assert snapshot.week == THIS_WEEK and snapshot.draft.days == total.days
    assert snapshot.draft.processes == total.scope and snapshot.draft.basis == total.basis
    assert not snapshot.draft.units.empty

    past = _earlier_secure(snapshot.draft, 9)
    previous = THIS_WEEK.shifted(-1)
    assert repository.save_shortening_progress_entry(
        previous, past.days, expected_days=None, snapshot=past
    )
    clear_equipment_repository()
    app = _run(database_path)
    app.button(key=_WEEKS_BUTTON_KEY).click().run()
    assert not app.exception
    (figure,) = _charts(app)
    tags = [note["text"] for note in figure["layout"]["annotations"] if "−9일" in note["text"]]
    assert len(tags) == 1 and "Qual 당김 1대" in tags[0], figure["layout"]["annotations"]
    assert "합 −9일 = 지난 기록 대비 −9일" in figure["data"][0]["hovertext"][1]
    assert figure["data"][0]["marker"]["symbol"][1] == "triangle-down"

    _open(app)
    app.button(key=_RECORD_DELETE_KEY).click().run()
    assert not app.exception
    assert [item.week for item in repository.load_shortening_progress_snapshots()] == [previous]
    clear_equipment_repository()


def test_a_record_refuses_a_save_when_someone_else_changed_that_week(tmp_path: Path) -> None:
    """겹친 저장(UI-STA-05) — 팝업이 본 뒤 남이 같은 주를 고쳤으면 쓰지 않고 곁 + 알림창으로
    알린다."""
    database_path, _ = _saved_database(tmp_path)
    app = _open(_run(database_path))
    _number(app, "단축 필요일수").set_value(50).run()
    _seed(database_path, [(THIS_WEEK, 70)])
    clear_equipment_repository()
    app.button(key=_RECORD_SAVE_KEY).click().run()
    assert not app.exception
    assert (
        DuckDBEquipmentRepository(database_path).load_shortening_progress_log().days_of(THIS_WEEK)
        == 70
    )
    assert any("다른 사용자가 먼저" in text for text in texts(flashed(app, "warning")))
    clear_equipment_repository()


def _stored(database_path: Path) -> int | None:
    return (
        DuckDBEquipmentRepository(database_path).load_shortening_progress_log().days_of(THIS_WEEK)
    )


def test_an_unchanged_save_is_judged_by_the_store_not_by_what_the_popup_saw(
    tmp_path: Path,
) -> None:
    """칸이 본 값(100) 그대로 눌러도 그 사이 남이 120 으로 고쳤으면 겹친 저장이다 — 「이미 100일」
    이라는 사실과 다른 글을 내지 않고 120 을 남긴다."""
    database_path, _ = _saved_database(tmp_path)
    _seed(database_path, [(THIS_WEEK, 100)])
    app = _open(_run(database_path))
    assert _number(app, "단축 필요일수").value == 100
    DuckDBEquipmentRepository(database_path).save_shortening_progress_entry(
        THIS_WEEK, 120, expected_days=100
    )
    clear_equipment_repository()
    app.button(key=_RECORD_SAVE_KEY).click().run()
    assert not app.exception
    assert _stored(database_path) == 120
    assert any("다른 사용자가 먼저" in text for text in texts(flashed(app, "warning")))
    assert not any("바뀐 것이 없습니다" in text for text in texts(flashed(app)))
    assert _number(app, "단축 필요일수").value == 120, "칸이 지금 저장본으로 새로 선다"
    clear_equipment_repository()


def test_a_delete_refuses_a_record_this_popup_never_saw(tmp_path: Path) -> None:
    """팝업을 연 때 그 주가 비어 있었는데 남이 넣고(70) 다시 고쳤으면(80) 「기록 지우기」 는 겹친
    저장으로 거절한다 — 누른 회차에 새로 읽은 값을 기대값으로 넘기지 않는다."""
    database_path, _ = _saved_database(tmp_path)
    app = _open(_run(database_path))
    assert app.button(key=_RECORD_DELETE_KEY).disabled
    repository = DuckDBEquipmentRepository(database_path)
    repository.save_shortening_progress_entry(THIS_WEEK, 70, expected_days=None)
    clear_equipment_repository()
    _number(app, "단축 필요일수").set_value(5).run()
    assert not app.button(key=_RECORD_DELETE_KEY).disabled, "표가 70 을 보여 지우기가 풀린다"
    repository.save_shortening_progress_entry(THIS_WEEK, 80, expected_days=70)
    clear_equipment_repository()
    app.button(key=_RECORD_DELETE_KEY).click().run()
    assert not app.exception
    assert _stored(database_path) == 80
    assert any("다른 사용자가 먼저" in text for text in texts(flashed(app, "warning")))
    assert not any("기록을 지웠습니다" in text for text in texts(flashed(app)))

    # 거절 뒤 칸이 지금 값(80)을 본 세대로 다시 서므로 다시 누르면 지운다.
    app.button(key=_RECORD_DELETE_KEY).click().run()
    assert not app.exception
    assert _stored(database_path) is None
    clear_equipment_repository()


def _dialog_script(database_path: str, today: str) -> None:
    """팝업 본문만 — 화면 합계는 시험이 세션 칸에 넣는다(본문이 덮지 않게)."""
    from datetime import date

    from capa_simulation.components.shortening_cumulative import _dialog_body

    _dialog_body(database_path, date.fromisoformat(today))


def test_a_screen_total_above_the_input_limit_locks_the_fill(tmp_path: Path) -> None:
    """화면 합계가 적을 수 있는 위끝을 넘으면 「이번 주 값 넣기」 는 잠기고 풍선이 까닭을 말한다.
    눌린 채 남은 넣은 값(세션 칸)이 있어도 칸은 그 값으로 서지 않아 팝업이 멈추지 않는다."""
    database_path = _database(tmp_path)
    app = AppTest.from_function(
        _dialog_script, args=(str(database_path), date.today().isoformat()), default_timeout=60
    )
    app.session_state[SCREEN_TOTAL_KEY] = ScreenTotal(
        days=PROGRESS_DAYS_MAX + 20_001,
        level_percent=110,
        process_count=70,
        selected=False,
        basis="Static",
    )
    app.run()
    assert not app.exception
    fill = app.button(key=_FILL_BUTTON_KEY)
    assert fill.disabled and "위끝" in str(fill.help)
    # 잠기기 전에 넣은 값이 세션 칸에 남은 회차 — 칸은 그 값으로 서지 않는다.
    app.session_state[_FILL_KEY] = (THIS_WEEK.label, PROGRESS_DAYS_MAX + 20_001)
    app.run()
    assert not app.exception
    assert _number(app, "단축 필요일수").value is None
    clear_equipment_repository()


def test_the_goal_is_saved_and_cleared_from_the_popup(tmp_path: Path) -> None:
    database_path, _ = _saved_database(tmp_path)
    _seed(database_path, [(THIS_WEEK.shifted(-1), 80), (THIS_WEEK, 60)])
    app = _open(_run(database_path))
    goal_week = THIS_WEEK.shifted(6)
    _number(app, "목표 일수").set_value(30).run()
    next(widget for widget in app.selectbox if widget.label == "목표 주차").set_value(
        goal_week.label
    ).run()
    app.button(key=_GOAL_SAVE_KEY).click().run()
    assert not app.exception
    state = DuckDBEquipmentRepository(database_path).load_shortening_progress_log().goal
    assert (state.goal, state.version) == (ProgressGoal(30, goal_week), 1)
    assert "남은 30일" in _strip(app)

    app.button(key=_GOAL_CLEAR_KEY).click().run()
    assert not app.exception
    state = DuckDBEquipmentRepository(database_path).load_shortening_progress_log().goal
    assert (state.goal, state.version) == (None, 2)
    assert "최종 목표 미지정" in _strip(app)
    clear_equipment_repository()


def test_a_goal_with_only_days_is_refused_beside_the_inputs(tmp_path: Path) -> None:
    database_path, _ = _saved_database(tmp_path)
    app = _open(_run(database_path))
    _number(app, "목표 일수").set_value(30).run()
    app.button(key=_GOAL_SAVE_KEY).click().run()
    assert not app.exception
    assert [item.value for item in app.warning] == ["목표 일수와 목표 주차를 함께 적으세요."]
    assert DuckDBEquipmentRepository(database_path).load_shortening_progress_log().goal.version == 0
    clear_equipment_repository()


def _shortened_days(units: pd.DataFrame) -> int:
    """호기별 단축 일정 CSV(화면과 같은 목표 · 공정 · 달)의 당긴 호기 단축일수 합."""
    chosen = units.loc[units["구분"].eq(KIND_SHORTENED), "단축일수"]
    return int(pd.to_numeric(chosen, errors="coerce").fillna(0).sum())


def test_this_weeks_value_follows_the_basis_switch_even_beside_another_basis_baseline(
    tmp_path: Path,
) -> None:
    """「이번 주 값 넣기」 의 화면 합계는 조건 카드 「Static | 설비 마스터」 전환이 고른 기준의
    계획이다. 진척 비교가 기준선과 같은 다른 기준의 계획을 보이는 회차(보드 답 Q14 (가))에도 합계는
    전환의 기준 그대로다 — 풍선이 그 기준을 말한다."""
    database_path, _ = _saved_database(tmp_path)
    app = _run_static(database_path)
    assert not app.exception, [element.message for element in app.exception]
    static_total = app.session_state[SCREEN_TOTAL_KEY]
    assert isinstance(static_total, ScreenTotal) and static_total.refusal is None
    _, units = _csv(app, "equipment_shortening_units_csv")
    assert set(units["현재 일정 기준"]) == {"Static"}
    assert static_total.days == _shortened_days(units) and static_total.basis == "Static"

    # Static 기준선을 남긴다(그때 전환 Static).
    app = _baseline_name(app).set_value("Static 기준선").run()
    app = _baseline_save(app).click().run()
    assert not app.exception, [element.message for element in app.exception]
    (stored,) = DuckDBEquipmentRepository(database_path).list_shortening_baselines()

    app = app.sidebar.button_group(key=SHORTENING_BASIS_KEY).set_value("설비 마스터").run()
    assert not app.exception, [element.message for element in app.exception]
    master_total = app.session_state[SCREEN_TOTAL_KEY]
    _, units = _csv(app, "equipment_shortening_units_csv")
    assert set(units["현재 일정 기준"]) == {"설비 마스터"}
    assert master_total.days == _shortened_days(units) and master_total.basis == "설비 마스터"
    # 두 기준의 합계가 이 표본에서 달라야 아래 단언이 무엇을 막는다.
    assert master_total.days != static_total.days

    # 전환은 설비 마스터 그대로 Static 기준선과 견준다 — 본문은 Static 계획, 합계는 설비 마스터.
    app = app.selectbox(key=SHORTENING_COMPARE_KEY).set_value(stored.baseline_id).run()
    assert not app.exception, [element.message for element in app.exception]
    assert "이 기준으로 견줌(전환은 설비 마스터)" in _html(app)
    assert app.session_state[SCREEN_TOTAL_KEY] == master_total
    _open(app)
    help_text = str(app.button(key=_FILL_BUTTON_KEY).help)
    assert f"{master_total.days:,}일(설비 마스터 기준 · 목표" in help_text
    clear_equipment_repository()


def test_applying_processes_keeps_the_basis_the_comparison_and_the_strip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """조건 카드 「공정」 은 여럿 고른 뒤 「적용」 한 번이다(2026-11-20 사용자 결정). 「적용」 은 앱
    전체 회차 하나이고 같은 카드의 「Static | 설비 마스터」 전환 · 진척 비교 고름 · 머리 「누적
    진척」 띠를 건드리지 않는다 — 진척 비교는 적용한 공정의 카드로 좁혀 견주고, 「이번 주 값 넣기」
    의 화면 합계는 적용한 공정 · 전환의 기준 그대로의 합계다. 전환을 바꿔도 적용한 공정은
    그대로다."""
    live_board(monkeypatch)
    database_path, _ = _saved_database(tmp_path)
    app = _run_static(database_path)
    assert not app.exception, [element.message for element in app.exception]
    app = _baseline_name(app).set_value("Static 기준선").run()
    app = _baseline_save(app).click().run()
    assert not app.exception, [element.message for element in app.exception]
    (stored,) = DuckDBEquipmentRepository(database_path).list_shortening_baselines()
    app = app.selectbox(key=SHORTENING_COMPARE_KEY).set_value(stored.baseline_id).run()
    assert not app.exception, [element.message for element in app.exception]
    whole_cards = _progress_cards(app)
    strip = _strip(app)
    options = board_options(app, PROCESS_BOARD_KEY)
    chosen = next(option for option in options if [option] != whole_cards)
    runs = int(app.session_state["test_runs"])

    app = apply_board(app, PROCESS_BOARD_KEY, [chosen])

    assert not app.exception, [element.message for element in app.exception]
    assert int(app.session_state["test_runs"]) - runs == 1
    assert app.session_state[SHORTENING_BASIS_KEY] == "Static"
    assert app.session_state[SHORTENING_COMPARE_KEY] == stored.baseline_id
    assert set(_progress_cards(app)) <= {chosen}
    assert _strip(app) == strip
    total = app.session_state[SCREEN_TOTAL_KEY]
    _, units = _csv(app, "equipment_shortening_units_csv")
    assert set(units["공정"]) <= {chosen}
    assert (total.basis, total.selected) == ("Static", True)
    assert total.days == _shortened_days(units)

    app = app.sidebar.button_group(key=SHORTENING_BASIS_KEY).set_value("설비 마스터").run()
    assert not app.exception, [element.message for element in app.exception]
    assert app.session_state[SHORTENING_PROCESS_KEY] == [chosen]
    assert board_data(app, PROCESS_BOARD_KEY)["selected"] == [chosen]
    assert app.session_state[SCREEN_TOTAL_KEY].basis == "설비 마스터"
    clear_equipment_repository()


def _report(app: AppTest) -> tuple[str, list[str], str]:
    """잡아 둔 「진척 보고」 — 파일 이름, 시트 이름들, 글자(sharedStrings) 전부를 한 글로."""
    captured = app.session_state["captured_downloads"][REPORT_XLSX_KEY]
    data = captured["data"]
    assert isinstance(data, bytes)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        workbook = archive.read("xl/workbook.xml").decode("utf-8")
        strings = archive.read("xl/sharedStrings.xml").decode("utf-8")
    return str(captured["file_name"]), re.findall(r'<sheet name="([^"]+)"', workbook), strings


_SHEET_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def _week_row(app: AppTest, week: ProgressWeek) -> dict[str, object]:
    """잡아 둔 「진척 보고」 「누적 진척」 시트에서 주차 칸(A)이 `week` 인 줄 — 칸 단위로 푼 (열
    글자 → 값). 빈 칸은 없다(숫자는 정수)."""
    data = app.session_state["captured_downloads"][REPORT_XLSX_KEY]["data"]
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        shared = [
            "".join(item.itertext())
            for item in ElementTree.fromstring(archive.read("xl/sharedStrings.xml")).findall(
                "m:si", _SHEET_NS
            )
        ]
        sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    lines = []
    for row in sheet.findall("m:sheetData/m:row", _SHEET_NS):
        cells: dict[str, object] = {}
        for cell in row.findall("m:c", _SHEET_NS):
            value = cell.find("m:v", _SHEET_NS)
            if value is None or value.text is None:
                continue
            column = re.sub(r"\d", "", str(cell.get("r")))
            text = value.text
            cells[column] = shared[int(text)] if cell.get("t") == "s" else int(float(text))
        lines.append(cells)
    (line,) = [cells for cells in lines if cells.get("A") == week.label]
    return line


def test_the_report_this_week_line_follows_a_hand_save_then_a_filled_save(tmp_path: Path) -> None:
    """같은 세션에서 기록이 바뀌면 통을 다시 짓는다(기억 키에 기록 · 스냅숏) — 「누적 진척」 이번 주
    줄을 칸으로 본다: 기록 전에는 단축 필요일수 · 기록 칸이 비고, 손으로 적어 저장하면 그 수와
    「손으로 적음」, 「이번 주 값 넣기」 로 저장하면 화면 합계와 「넣기」 · 넣기 화면 합계다."""
    database_path, _ = _saved_database(tmp_path)
    app = _run(database_path)
    total = app.session_state[SCREEN_TOTAL_KEY]
    line = _week_row(app, THIS_WEEK)
    assert "C" not in line and "G" not in line

    _open(app)
    _number(app, "단축 필요일수").set_value(total.days + 7).run()
    app.button(key=_RECORD_SAVE_KEY).click().run()
    assert not app.exception
    line = _week_row(app, THIS_WEEK)
    assert (line["C"], line["G"]) == (total.days + 7, "손으로 적음") and "H" not in line

    app.button(key=_FILL_BUTTON_KEY).click().run()
    app.button(key=_RECORD_SAVE_KEY).click().run()
    assert not app.exception
    line = _week_row(app, THIS_WEEK)
    assert (line["C"], line["G"], line["H"]) == (total.days, "넣기", total.days)
    clear_equipment_repository()


def test_the_report_without_readable_snapshots_falls_back_to_the_records_and_alerts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """넣기 스냅숏만 못 읽으면 「진척 보고」 는 기록만으로 선다(넣기 주가 「손으로 적음」, 「지난 주
    대비」 는 견주지 않음)고 상태 알림 `RS-08` 이 알린다. 기록부터 못 읽으면 단추가 없다(띠가
    알린다)."""
    database_path, _ = _saved_database(tmp_path)
    app = _run(database_path)
    assert active_state(app, REPORT_SNAPSHOT_ALERT) is None
    _open(app)
    app.button(key=_FILL_BUTTON_KEY).click().run()
    app.button(key=_RECORD_SAVE_KEY).click().run()
    assert _week_row(app, THIS_WEEK)["G"] == "넣기"

    def broken(_path: str) -> object:
        raise duckdb.Error("DEMO 스냅숏 읽기 실패")

    monkeypatch.setattr(required_shortening_panel, "load_shortening_progress_snapshots", broken)
    app = _run(database_path)
    assert not app.exception, [element.message for element in app.exception]
    _, sheets, strings = _report(app)
    assert sheets == ["누적 진척", "지난 주 대비"]
    assert _week_row(app, THIS_WEEK)["G"] == "손으로 적음"
    assert "넣기로 남긴 주가 둘이 안 돼 견주지 않습니다" in strings
    assert "조건 표지" in strings and SNAPSHOT_UNREAD_MARK in strings
    note = active_state(app, REPORT_SNAPSHOT_ALERT)
    assert note is not None and note["level"] == "check"
    assert "DEMO 스냅숏 읽기 실패" in note["full"]

    monkeypatch.setattr(required_shortening_panel, "load_shortening_progress_log", broken)
    app.session_state["captured_downloads"] = {}
    app = app.run()
    assert not app.exception, [element.message for element in app.exception]
    assert REPORT_XLSX_KEY not in app.session_state["captured_downloads"]
    assert "equipment_shortening_units_csv" in app.session_state["captured_downloads"]
    assert active_state(app, REPORT_SNAPSHOT_ALERT) is None
    clear_equipment_repository()


def test_the_unread_snapshot_mark_is_part_of_the_remembered_report_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """스냅숏이 아직 없는 통과 스냅숏을 못 읽어 비우고 지은 통은 스냅숏 몫이 같다 — 같은 세션에서
    읽기가 깨지면 기억한 통을 그대로 내지 않고 조건 표지를 단 통을 다시 짓는다(기억 키에 「못
    읽음」), 다시 읽히면 표지가 걷힌다."""
    database_path, _ = _saved_database(tmp_path)
    app = _run(database_path)
    _, _, strings = _report(app)
    assert SNAPSHOT_UNREAD_MARK not in strings

    def broken(_path: str) -> object:
        raise duckdb.Error("DEMO 스냅숏 읽기 실패")

    with monkeypatch.context() as patch:
        patch.setattr(required_shortening_panel, "load_shortening_progress_snapshots", broken)
        app = app.run()
        assert not app.exception, [element.message for element in app.exception]
        _, _, strings = _report(app)
        assert SNAPSHOT_UNREAD_MARK in strings

    app = app.run()
    assert not app.exception, [element.message for element in app.exception]
    _, _, strings = _report(app)
    assert SNAPSHOT_UNREAD_MARK not in strings
    clear_equipment_repository()


def test_the_progress_report_holds_the_stored_weeks_and_adds_the_comparison_when_chosen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """「내려받기 ▾」 의 「진척 보고」(2026-11-29 사용자 답) — 누적 진척 · 지난 주 대비는 남긴
    기록 · 넣기 스냅숏이고(이번 주 넣기 · 앞 주 넣기 → 두 주를 견줌), 기준선을 고르면 진척 비교 ·
    이행 지연이 더 서고 그 머리에 화면 조건 줄이 선다. 파일 이름은 받은 날의 주이고 저장하지 않은
    기준 정보 · 생산 계획 고침이 있으면 `_unsaved` 와 조건 표지다. 같은 세션에서 기록이 바뀌면 통도
    다시 짓는다(기억 키)."""
    database_path, _ = _saved_database(tmp_path)
    app = _run(database_path)
    name, sheets, strings = _report(app)
    assert name == f"required_shortening_report_{THIS_WEEK.label}.xlsx"
    assert sheets == ["누적 진척", "지난 주 대비"]
    assert "넣기로 남긴 주가 둘이 안 돼 견주지 않습니다" in strings

    _open(app)
    app.button(key=_FILL_BUTTON_KEY).click().run()
    app.button(key=_RECORD_SAVE_KEY).click().run()
    assert not app.exception
    # 같은 세션 — 기록이 바뀐 회차에 통을 다시 지었다(기억 키에 기록 · 스냅숏 — 칸 단위는
    # `test_the_report_this_week_line_follows_a_hand_save_then_a_filled_save`).
    assert _week_row(app, THIS_WEEK)["G"] == "넣기"
    repository = DuckDBEquipmentRepository(database_path)
    (snapshot,) = repository.load_shortening_progress_snapshots()
    previous = THIS_WEEK.shifted(-1)
    past = _earlier_secure(snapshot.draft, 9)
    assert repository.save_shortening_progress_entry(
        previous, past.days, expected_days=None, snapshot=past
    )
    clear_equipment_repository()
    app = _run(database_path)
    _, sheets, strings = _report(app)
    assert sheets == ["누적 진척", "지난 주 대비"]
    assert f"{previous.label} → {THIS_WEEK.label}" in strings
    assert "Qual 당김" in strings and "넣기" in strings

    app = _baseline_name(app).set_value("DEMO 기준선").run()
    app = _baseline_save(app).click().run()
    assert not app.exception, [element.message for element in app.exception]
    (stored,) = repository.list_shortening_baselines()
    app = app.selectbox(key=SHORTENING_COMPARE_KEY).set_value(stored.baseline_id).run()
    assert not app.exception, [element.message for element in app.exception]
    _, sheets, strings = _report(app)
    assert sheets == ["누적 진척", "지난 주 대비", "진척 비교", "이행 지연"]
    assert "기준선과 받은 날의 계획을 견줌 — 받는 날마다 달라집니다" in strings
    # 화면 조건 줄(`_report_heading`) — 목표 · 기준 · 공정 범위 · 기준선(라벨 「기준 · 저장일 ·
    # 이름」).
    for text in ("목표 확보율", "110%", "현재 일정 기준", "맞댄 공정 전체", "공정 범위"):
        assert text in strings, text
    assert f"설비 마스터 · {stored.saved_at:%Y-%m-%d} · DEMO 기준선" in strings
    assert "조건 표지" not in strings

    # 저장하지 않은 기준 정보 · 생산 계획 고침 — 파일 이름 꼬리와 조건 표지(기억 키의 머리 줄이
    # 바뀐다).
    monkeypatch.setattr(edit_file_tail, "has_unsaved_scenario_changes", lambda: True)
    monkeypatch.setattr(required_shortening_panel, "has_unsaved_scenario_changes", lambda: True)
    app = app.run()
    assert not app.exception, [element.message for element in app.exception]
    name, _, strings = _report(app)
    assert name == f"required_shortening_report_{THIS_WEEK.label}_unsaved.xlsx"
    assert "조건 표지" in strings and UNSAVED_SCENARIO_MARK in strings
    clear_equipment_repository()
