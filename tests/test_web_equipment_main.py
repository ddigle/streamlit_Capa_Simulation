# Purpose: 가용설비 Main 호기 현황 · 비가동 호기 창구가 지금 탐색기와 같은지 본다.

"""새 서버 `GET /views/available-equipment/main`(`api.equipment_main_view`).

두 DB 가 있다 — 합성 데모 fleet(`equipment_samples` — 오늘 기준, 그림 · 목록 · 알림 꼴)과 지금
탐색기 시험(`tests/test_equipment_explorer.py::_render_fixture`)과 같은 날짜 관계를 세운 작은 fleet
(EQ-REPAIR 10월 5 ~ 7일 고장 · EQ-QUAL 10월 1일 반입 · 10일 Qual — 기준일 판정). 작은 fleet 은 지금
`render_equipment_explorer` 를 AppTest 로 같은 표에 돌려 표 · 제목 글을 견준다.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from asgi_driver import http
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.routing import Mount
from test_web_space_editor import _saved_fleet

from capa_simulation import settings
from capa_simulation.api import available_equipment_view as view
from capa_simulation.api import equipment_main_view as main
from capa_simulation.api.identity_gate import RequestIdentityGate
from capa_simulation.persistence.equipment_cache import (
    clear_equipment_repository,
    clear_process_cutoff_cache,
)
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.equipment_samples import sample_equipment_master

S = "available_equipment_status@Summary"


def _app() -> Starlette:
    return Starlette(
        routes=[Mount("/api/v1", app=Starlette(routes=[*view.ROUTES, *main.ROUTES]))],
        middleware=[Middleware(RequestIdentityGate)],
    )


@pytest.fixture
def served(tmp_path: Path) -> Iterator[None]:
    from capa_simulation.api import app as api_app

    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH, api_app._SERVED["data_dir"])
    api_app.remember_data_dir(tmp_path)
    clear_process_cutoff_cache()
    yield
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH, api_app._SERVED["data_dir"] = before
    clear_equipment_repository()
    clear_process_cutoff_cache()


@pytest.fixture
def demo(tmp_path: Path, served: None) -> Starlette:
    """합성 데모 fleet(오늘 기준 — 41대가 넘어 Gantt 가 자르고 호기 목록이 열 줄을 넘는다)."""
    _saved_fleet(tmp_path / "equipment.duckdb", sample_equipment_master(anchor_date=date.today()))
    return _app()


def _small_frames(*, late: bool = False) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """지금 탐색기 시험 `_render_fixture` 의 표(EQ-REPAIR · EQ-READY · EQ-QUAL · EQ-OTHER).
    `late` 면 `unconfirmed_unit` 처럼 반입 · Qual 일정이 지났는데 실적이 빈 확정 호기 EQ-LATE 를
    더한다."""
    from capa_simulation.services.equipment_contract import (
        empty_downtime_schedule,
        empty_equipment_master,
    )

    equipment = empty_equipment_master()
    for index, unit in enumerate(("EQ-REPAIR", "EQ-READY", "EQ-QUAL", "EQ-OTHER")):
        equipment.loc[index] = {column: None for column in equipment.columns}
        equipment.loc[index, "설비명"] = unit
        equipment.loc[index, "공정소분류"] = "Other" if unit == "EQ-OTHER" else "Die Attach"
        equipment.loc[index, ["공정구분", "투자구분", "공정대분류"]] = ["Line-A", "양산", "조립"]
        equipment.loc[index, ["사용기준", "보관유무", "기존설비여부", "레이아웃표시"]] = [
            "HBM",
            "N",
            "Y",
            "N",
        ]
    equipment.loc[2, "기존설비여부"] = "N"
    equipment.loc[2, "반입일정"] = date(2026, 10, 1)
    equipment.loc[2, "Qual일정"] = date(2026, 10, 10)
    equipment.loc[2, "Qual상태"] = "계획"
    if late:
        equipment.loc[4] = {column: None for column in equipment.columns}
        equipment.loc[4, ["설비명", "공정소분류", "공정구분", "투자구분", "공정대분류"]] = [
            "EQ-LATE",
            "Die Attach",
            "Line-A",
            "양산",
            "조립",
        ]
        equipment.loc[4, ["사용기준", "보관유무", "기존설비여부", "레이아웃표시"]] = [
            "HBM",
            "N",
            "N",
            "N",
        ]
        equipment.loc[4, "반입일정"] = date(2026, 9, 1)
        equipment.loc[4, "반입상태"] = "확정"
        equipment.loc[4, "Qual일정"] = date(2026, 9, 20)
        equipment.loc[4, "Qual상태"] = "확정"
    downtime = empty_downtime_schedule()
    downtime.loc[0] = {column: None for column in downtime.columns}
    downtime.loc[0, ["설비명", "비가동유형"]] = ["EQ-REPAIR", "고장"]
    downtime.loc[0, ["시작일", "종료일"]] = [date(2026, 10, 5), date(2026, 10, 7)]
    baseline = pd.DataFrame(
        {"공정": ["Die Attach"], "분류": ["기존"], "기존보유대수": [5.0], "비고": [""]}
    )
    return baseline, equipment, downtime


def _small_app(tmp_path: Path, *, late: bool = False) -> Starlette:
    baseline, equipment, downtime = _small_frames(late=late)
    database = tmp_path / "small.duckdb"
    repository = DuckDBEquipmentRepository(database)
    repository.initialize()
    repository.save_snapshot(baseline, equipment, downtime)
    clear_equipment_repository()
    settings.EQUIPMENT_DUCKDB_PATH = database
    settings.DUCKDB_PATH = database.with_name("small_simulation.duckdb")
    return _app()


@pytest.fixture
def small(tmp_path: Path, served: None) -> Starlette:
    return _small_app(tmp_path)


@pytest.fixture
def small_late(tmp_path: Path, served: None) -> Starlette:
    return _small_app(tmp_path, late=True)


def _get(app: Starlette, **query: str) -> tuple[int, dict[str, Any]]:
    from urllib.parse import urlencode

    response = http(
        app,
        "GET",
        "/api/v1/views/available-equipment/main?" + urlencode(query),
        headers={"x-capa-tab": "tabA"},
    )
    return response.status, json.loads(response.body)


def _blocks(app: Starlette, **query: str) -> dict[str, Any]:
    status, body = _get(app, **query)
    assert status == 200, body
    blocks: dict[str, Any] = body["data"]["blocks"]
    return blocks


def _rows(table: dict[str, Any], column: str) -> list[Any]:
    names = [item["name"] for item in table["columns"]]
    return [row[names.index(column)]["value"] for row in table["rows"]]


def _codes(blocks: dict[str, Any]) -> list[str]:
    return [str(note["code"]) for note in blocks[f"{S}/main.alerts"]["items"]]


# --------------------------------------------------------------------------- 비가동 호기
def test_inactive_units_follow_the_chosen_day_not_the_week_end(small: Starlette) -> None:
    """지금 `test_inactive_units_follow_the_chosen_day_not_the_week_end` — 10월 6일 고장은 7일까지,
    Qual 은 10일이다. 같은 주 안에서도 기준일마다 답이 다르다."""
    picked = {"question": "비가동 호기", "processes": json.dumps(["Die Attach"])}
    first = _blocks(small, **picked, as_of="2026-10-06")
    assert set(_rows(first[f"{S}/inactive.table"], "설비명")) == {"EQ-REPAIR", "EQ-QUAL"}
    assert first[f"{S}/inactive.heading"]["items"] == ["#### 비가동 호기 · 2026-10-06 · 2대"]
    later = _blocks(small, **picked, as_of="2026-10-08")
    assert _rows(later[f"{S}/inactive.table"], "설비명") == ["EQ-QUAL"]
    none = _blocks(small, **picked, as_of="2026-10-11")
    assert f"{S}/inactive.table" not in none
    assert none[f"{S}/inactive.empty"]["items"] == [main.INACTIVE_EMPTY]


def test_the_month_view_catches_what_the_chosen_day_misses(small: Starlette) -> None:
    """지금 `test_the_month_view_catches_what_the_chosen_day_misses` — 10월 11일 시점엔 없지만 10월
    안에는 둘. 「그 달 전체」 는 기준일이 든 달이고 설비명 뒤에 비가동 시작 · 종료, 판정 범위는 제목
    풍선이다. 조건에 맞는 호기가 없으면 표가 아니라 한 줄."""
    from capa_simulation.components.equipment_explorer import INACTIVE_MONTH_HELP

    day = _blocks(small, question="비가동 호기", as_of="2026-10-11")
    assert day[f"{S}/inactive.empty"]["items"] == [main.INACTIVE_EMPTY]
    month = _blocks(small, question="비가동 호기", view="그 달 전체", as_of="2026-10-11")
    table = month[f"{S}/inactive.table"]
    assert set(_rows(table, "설비명")) == {"EQ-REPAIR", "EQ-QUAL"}
    names = [item["name"] for item in table["columns"]]
    assert names[names.index("설비명") + 1 : names.index("설비명") + 3] == [
        "비가동 시작",
        "비가동 종료",
    ]
    heading = month[f"{S}/inactive.heading"]
    assert heading["items"][0].startswith("#### 비가동 호기 · 2026-10 달 전체 · ")
    assert heading["help"] == INACTIVE_MONTH_HELP
    other = _blocks(
        small,
        question="비가동 호기",
        view="그 달 전체",
        as_of="2026-10-11",
        processes=json.dumps(["Other"]),
    )
    assert other[f"{S}/inactive.empty"]["items"] == [main.INACTIVE_MONTH_EMPTY]


def _current_explorer(session: dict[str, Any]) -> Any:
    """지금 `render_equipment_explorer` 를 작은 fleet 으로 AppTest 에 그린다(같은 표 · 같은
    오늘)."""
    from streamlit.testing.v1 import AppTest

    def page() -> None:
        from datetime import date

        from test_web_equipment_main import _small_frames

        from capa_simulation.components.equipment_explorer import render_equipment_explorer
        from capa_simulation.components.tab_state import stateful_tabs

        baseline, equipment, downtime = _small_frames()
        main_tab, _ = stateful_tabs(["Main", "Settings"], key="equipment_explorer_parity_tab")
        with main_tab:
            render_equipment_explorer(
                baseline=baseline,
                equipment=equipment,
                downtime=downtime,
                today=date(2026, 10, 6),
                owner_tab=main_tab,
            )

    app = AppTest.from_function(page, default_timeout=60)
    for key, value in session.items():
        app.session_state[key] = value
    return app.run()


@pytest.mark.parametrize(
    ("session", "query"),
    [
        (
            {
                "equipment_explorer_question": "비가동 호기",
                "equipment_explorer_as_of": date(2026, 10, 6),
            },
            {"question": "비가동 호기", "as_of": "2026-10-06"},
        ),
        (
            {
                "equipment_explorer_question": "비가동 호기",
                "equipment_explorer_inactive_view": "그 달 전체",
                "equipment_explorer_as_of": date(2026, 10, 11),
            },
            {"question": "비가동 호기", "view": "그 달 전체", "as_of": "2026-10-11"},
        ),
        (
            {
                "equipment_explorer_question": "호기 현황",
                "equipment_explorer_unit_view": "호기 목록",
                "equipment_explorer_as_of": date(2026, 10, 8),
            },
            {"question": "호기 현황", "view": "호기 목록", "as_of": "2026-10-08"},
        ),
    ],
)
def test_the_table_and_heading_are_what_the_current_explorer_draws(
    small: Starlette, session: dict[str, Any], query: dict[str, str]
) -> None:
    """같은 표 · 같은 기준일로 지금 탐색기가 그린 표(보이는 칸 `column_order` · 칸 글)와 제목 글이
    새 서버 덩이와 같다."""
    app = _current_explorer(session)
    assert not app.exception
    (frame,) = [element for element in app.dataframe]
    order = list(frame.proto.column_order)
    current = frame.value.loc[:, order].astype("string").fillna("")
    blocks = _blocks(small, **query)
    name = "unit.list" if query["question"] == "호기 현황" else "inactive.table"
    table = blocks[f"{S}/{name}"]
    assert [item["name"] for item in table["columns"]] == order
    ours = [[cell["text"] for cell in row] for row in table["rows"]]
    theirs = [
        [value[:10] if len(value) >= 10 and value[4] == "-" else value for value in row]
        for row in current.values.tolist()
    ]
    assert ours == theirs
    heading = next(str(item.value) for item in app.markdown if str(item.value).startswith("#### "))
    key = "unit.heading" if query["question"] == "호기 현황" else "inactive.heading"
    assert blocks[f"{S}/{key}"]["items"] == [heading]


# --------------------------------------------------------------------------- 호기 현황
def test_the_status_view_counts_units_and_draws_the_bar_and_the_table(demo: Starlette) -> None:
    from capa_simulation.components.equipment_explorer import STATUS_COUNT_HELP
    from capa_simulation.services.equipment_contract import EQUIPMENT_STATUSES

    blocks = _blocks(demo, question="호기 현황")
    assert blocks[f"{S}/main.ask"]["view"] == "상태 분포"
    assert blocks[f"{S}/unit.heading"]["items"][0].startswith("#### 호기 생애주기 상태 · ")
    value = blocks[f"{S}/unit.value"]
    assert value["items"][0].startswith("설비 마스터 ") and value["help"] == STATUS_COUNT_HELP
    counts = blocks[f"{S}/unit.counts"]
    assert _rows(counts, "상태") == list(EQUIPMENT_STATUSES)
    figure = blocks[f"{S}/unit.figure"]
    assert figure["spec"]["mark"]["type"] == "bar"
    assert figure["spec"]["encoding"]["y"]["sort"] == list(EQUIPMENT_STATUSES)
    # 그리는 자료 = 「표」 덩이와 같은 상태 · 같은 대수.
    (rows,) = figure["datasets"].values()
    assert [row["설비대수"] for row in rows] == _rows(counts, "설비대수")
    assert f"{S}/unit.list" not in blocks


def test_the_unit_list_shows_the_current_columns_and_a_ten_row_box(demo: Starlette) -> None:
    blocks = _blocks(demo, question="호기 현황", view="호기 목록")
    table = blocks[f"{S}/unit.list"]
    names = [item["name"] for item in table["columns"]]
    # 지금 `_with_parent` — 모듈 행이 있는 표본(지문 첫 표본)만 설비명 옆에 Main 설비.
    assert [name for name in names if name != "Main 설비"] == [
        "설비명",
        "공정소분류",
        "상태",
        "반입일정",
        "Qual일정",
    ]
    assert len(table["rows"]) > main.AUTO_TABLE_ROWS
    assert table["height"] == main.AUTO_TABLE_HEIGHT_PX
    assert f"{S}/unit.figure" not in blocks and f"{S}/unit.counts" not in blocks


def test_the_lifecycle_view_reads_the_period_and_cuts_at_forty_units(demo: Starlette) -> None:
    blocks = _blocks(demo, question="호기 현황", view="생애주기 일정")
    assert blocks[f"{S}/main.ask"] == {
        "question": "호기 현황",
        "view": "생애주기 일정",
        "as_of": blocks[f"{S}/main.ask"]["as_of"],
        "uses_period": True,
        "uses_as_of": False,
    }
    assert blocks[f"{S}/lifecycle.heading"]["items"] == [main.LIFECYCLE_HEADING]
    figure = blocks[f"{S}/lifecycle.figure"]
    assert figure["chart"]["traces"] == ["bar"]
    shown = {name for trace in figure["data"] for name in trace["y"]} if figure["data"] else set()
    assert 0 < len(shown) <= 40
    assert blocks[f"{S}/lifecycle.more"]["items"][0].startswith("40행까지 · ")
    # 조회일이 거꾸로면 조회일을 쓰는 보기만 오류다(지금 uses_period) — 상태 분포는 그대로 그린다.
    upside = {"start": "2026-12-01", "end": "2026-11-01"}
    wrong = _blocks(demo, question="호기 현황", view="생애주기 일정", **upside)
    assert wrong[f"{S}/main.error"]["items"] == [view.PERIOD_ERROR]
    assert f"{S}/lifecycle.figure" not in wrong
    status = _blocks(demo, question="호기 현황", **upside)
    assert f"{S}/main.error" not in status and f"{S}/unit.counts" in status


def test_a_value_error_while_drawing_is_the_data_error_mark_and_an_eq09_alert(
    demo: Starlette, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 지금 equipment_explorer: 볼 내용을 그리다 난 ValueError 는
    # render_data_error(markdown_safe_tildes(exc), code="EQ-09", text="설비 조회 결과를 그리지
    # 못했습니다") — 자리에는 「데이터 Error」 마크 + 둘째 칸만, 글은 사건 알림(그 회차 알림 끝 ·
    # 짧은 글 · 전문은 오류 글).
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT, data_error_note

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("설비 마스터 칸이 비었습니다 ~ 확인")

    monkeypatch.setattr(main, "_unit_blocks", broken)
    blocks = _blocks(demo, question="호기 현황")
    assert blocks[f"{S}/main.data_error"] == {
        "code": "EQ-09",
        "mark": MARK_LABEL,
        "next": MARK_NEXT,
        "line": None,
    }
    assert f"{S}/main.error" not in blocks and f"{S}/unit.counts" not in blocks
    last = blocks[f"{S}/main.alerts"]["items"][-1]
    expected = data_error_note(
        "설비 마스터 칸이 비었습니다 \\~ 확인", code="EQ-09", text=main.DATA_ERROR_TEXT
    )
    assert last["code"] == "EQ-09" and last["short"] == expected["short"]
    assert last["full"] == expected["full"] and last["page"] == "가용설비 현황"


def test_no_unit_left_says_so_instead_of_drawing(small: Starlette) -> None:
    # 남는 호기가 없는 거름(카드 칸 값이 설비 마스터에 없음). 공정은 공용 공정 값이라 이 화면에
    # 없는 공정은 걸리지 않는다(shared_process.applied — 전체 그대로).
    blocks = _blocks(
        small, question="호기 현황", view="생애주기 일정", **{"f.공정구분": json.dumps(["없는 값"])}
    )
    assert blocks[f"{S}/lifecycle.empty"]["items"] == [main.LIFECYCLE_EMPTY]
    assert f"{S}/lifecycle.figure" not in blocks


# --------------------------------------------------------------------------- 알림
def test_the_unconfirmed_alert_rides_only_on_the_views_that_name_units(
    small_late: Starlette,
) -> None:
    """지금 `test_an_unconfirmed_unit_is_a_state_alert_on_the_main_tab` — 미확인(EQ-21)은 상태
    분포 · 호기 목록에서만, 그 회차 Summary 알림 끝에. 설비 마스터 전체를 세어 기준일 · 공정을
    옮겨도 같은 지문이다. 다른 보기는 싣지 않는다(꺼진 표지도 아니다 — 지금 앱은 내지도 닫지도
    않는다)."""
    head = ["SB-19", "SB-20", "EQ-04", "EQ-12", "EQ-20", "EQ-22"]
    status = _blocks(small_late, question="호기 현황")
    assert _codes(status) == [*head, "EQ-21"]
    note = status[f"{S}/main.alerts"]["items"][-1]
    assert note["active"] is True
    # 오늘 기준(서버 업무 오늘 — 2026-12 이후): EQ-LATE 반입 · Qual 에 EQ-QUAL 의 10월 10일 Qual
    # 계획도 지났다.
    assert note["short"].startswith("미확인 2대 (반입 1 · Qual 2) — 일정이 지났는데 실적이 빔")
    assert note["tab"] == "설비 마스터"
    (listed,) = note["tables"]
    assert {row[0] for row in listed["rows"]} == {"EQ-LATE", "EQ-QUAL"}
    moved = _blocks(
        small_late,
        question="호기 현황",
        view="호기 목록",
        as_of="2026-09-02",
        processes=json.dumps(["Other"]),
    )
    assert moved[f"{S}/main.alerts"]["items"][-1]["fp"] == note["fp"]
    for asked in (
        {"question": "호기 현황", "view": "생애주기 일정"},
        {"question": "비가동 호기"},
        {"question": "비가동 호기", "view": "그 달 전체"},
    ):
        assert _codes(_blocks(small_late, **asked)) == head, asked


def test_process_display_names_label_the_tables_and_the_gantt_but_filters_stay_original(
    small: Starlette, monkeypatch: pytest.MonkeyPatch
) -> None:
    """지금 `test_process_display_names_label_the_main_tab_but_values_stay_original` 의 호기 현황 ·
    비가동 호기 몫(2026-10-10 사용자 결정) — 보이는 글자만 표시명이다. 거르는 값(질의 `processes`)은
    원본이고 표 공정 칸 · 생애주기 그림 풍선은 표시명이다."""
    from capa_simulation.api import static_capa_view
    from capa_simulation.components.process_labels import ProcessLabels

    monkeypatch.setattr(
        static_capa_view,
        "process_labels",
        lambda _database: ProcessLabels(version=1, labels={"Die Attach": "표시-DA"}),
    )
    original = {"processes": json.dumps(["Die Attach"])}
    listed = _blocks(small, question="호기 현황", view="호기 목록", **original)
    assert set(_rows(listed[f"{S}/unit.list"], "공정소분류")) == {"표시-DA"}
    for view_name, day in (("기준일 시점", "2026-10-06"), ("그 달 전체", "2026-10-11")):
        inactive = _blocks(small, question="비가동 호기", view=view_name, as_of=day, **original)
        assert set(_rows(inactive[f"{S}/inactive.table"], "공정소분류")) == {"표시-DA"}, view_name
    gantt = _blocks(
        small,
        question="호기 현황",
        view="생애주기 일정",
        start="2026-09-01",
        end="2026-12-31",
        **original,
    )
    spec = json.dumps(gantt[f"{S}/lifecycle.figure"]["data"], ensure_ascii=False)
    assert "표시-DA" in spec and "Die Attach" not in spec


def test_an_unknown_question_view_or_day_is_refused(demo: Starlette) -> None:
    for query, code in (
        ({"question": "가용대수"}, "bad_question"),
        ({"question": "호기 현황", "view": "그 달 전체"}, "bad_view"),
        ({"question": "비가동 호기", "as_of": "2026-13-01"}, "bad_day"),
    ):
        status, body = _get(demo, **query)
        assert status == 422 and body["error"] == code, (query, body)
