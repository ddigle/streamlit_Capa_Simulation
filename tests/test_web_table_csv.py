# Purpose: 읽기 표 도구 막대 CSV 창구 — 지금 내려받기와 같은 바이트 · 등급 · 거절을 지킨다.

"""읽기 표 CSV(`api/table_csv.py`).

값 글 · 파일 바이트는 Streamlit 1.63 견본 화면에서 머리 없는 Chrome 으로 받은 파일 그대로다(7차
table-csv 갈래 `worklog/react-trial/w7-table-csv/ref` — 값 갈래 아홉 · 시각 꼴 설정 · 기본 색인 ·
이름 있는 색인 · 보일 이름 설정 · 정렬 두 번). 창구는 화면 값 창구를 같은 머리로 다시 불러 그 표의
원본 프레임을 잡고, 설비 시나리오 두 표는 설비 화면 내려받기 등급(관리자부터 — 지금
`grade_ui.toolbar_scope`)으로 막는다.
"""

from __future__ import annotations

import csv
import datetime as dt
import functools
import io
import json
from typing import Any
from urllib.parse import quote, urlencode

import numpy as np
import pandas as pd
import pytest
from asgi_driver import http
from test_equipment_scenario_repository import OPERATIONS
from test_web_equipment_scenes import (  # noqa: F401 — 합성 설비 DB 앱
    TAB,
    _clone,
    _forget,
    _their_save,
    world,
)

from capa_simulation.api import table_csv
from capa_simulation.api.table_csv import csv_bytes, js_number, value_text

V = "/api/v1"
SCENARIOS = "/blocks/scenario_management@설비 시나리오~1scenarios"
REVISIONS = "/blocks/scenario_management@설비 시나리오~1revisions"
VIEW = "/views/scenario-management/equipment"


# --------------------------------------------------------------------------- 값 글
@pytest.mark.parametrize(
    ("value", "text"),
    [
        (1.5, "1.5"),
        (0.1 + 0.2, "0.30000000000000004"),
        (1e21, "1e+21"),
        (1e16, "10000000000000000"),
        (1e-7, "1e-7"),
        (0.00001, "0.00001"),
        (-0.0, "-0"),
        (2.0, "2"),
        (123456789.123, "123456789.123"),
        (-1234.5e-10, "-1.2345e-7"),
        (float("nan"), ""),
        (float("inf"), "Infinity"),
    ],
)
def test_numbers_are_js_number_text(value: float, text: str) -> None:
    """수 칸 글은 JS `String(수)` — 파이썬 repr 과 갈리는 자리(1e16 · 1e-7 · -0)도 견본과 같다."""
    assert js_number(value) == text


def test_each_value_kind_reads_as_the_streamlit_file() -> None:
    """빈 값 · NaN · NaT 는 빈칸, 참거짓 true/false, 시각 ISO 밀리초(칸 꼴 설정과 상관없음), 날
    YYYY-MM-DD."""
    assert value_text(None) == "" and value_text(pd.NaT) == "" and value_text(pd.NA) == ""
    assert value_text(True) == "true" and value_text(np.bool_(False)) == "false"
    assert value_text(np.int64(-2)) == "-2"
    assert value_text(pd.Timestamp("2026-12-04 09:30:15")) == "2026-12-04T09:30:15.000"
    assert value_text(dt.date(2026, 1, 2)) == "2026-01-02"
    assert value_text("줄\n바꿈") == "줄\n바꿈"


def test_the_file_bytes_match_a_streamlit_download() -> None:
    """견본 화면(값 갈래 표 · 기본 색인 · 이름 있는 색인 · 정렬)에서 받은 파일과 바이트가 같다."""
    kinds = pd.DataFrame(
        {
            "정수": [1, -2, 0, 1234567, 5],
            "실수": [1.5, 0.1 + 0.2, 1e21, 1e-7, -0.0],
            "실수2": [1e16, 123456789.123, 0.00001, float("nan"), 2.0],
            "빈칸글": ["가", None, "a,b", 'q"t', "줄\n바꿈"],
            "참거짓": [True, False, True, False, True],
            "시각": pd.to_datetime(
                pd.Series(
                    [
                        "2026-12-04 09:30:15",
                        "2026-01-02 00:00:00",
                        None,
                        "2025-06-30 23:59:59",
                        "2026-12-04 10:00:00",
                    ]
                )
            ),
            "날": [
                dt.date(2026, 12, 4),
                dt.date(2026, 1, 2),
                None,
                dt.date(2025, 6, 30),
                dt.date(2026, 12, 4),
            ],
            "정수빈": pd.array([1, None, 3, None, 5], dtype="Int64"),
            "공백": [" 앞", "뒤 ", "", "  ", "x"],
        }
    )
    expected = (
        "﻿정수,실수,실수2,빈칸글,참거짓,시각,날,정수빈,공백\n"
        "1,1.5,10000000000000000,가,true,2026-12-04T09:30:15.000,2026-12-04,1, 앞\n"
        "-2,0.30000000000000004,123456789.123,,false,2026-01-02T00:00:00.000,2026-01-02,,뒤 \n"
        '0,1e+21,0.00001,"a,b",true,,,3,\n'
        '1234567,1e-7,,"q""t",false,2025-06-30T23:59:59.000,2025-06-30,,  \n'
        '5,-0,2,"줄\n바꿈",true,2026-12-04T10:00:00.000,2026-12-04,5,x\n'
    )
    assert csv_bytes(kinds) == expected.encode("utf-8")
    ranged = pd.DataFrame({"a": [3, 1, 2], "b": ["x", "y", "z"]})
    assert csv_bytes(ranged, hide_index=False) == "﻿,a,b\n0,3,x\n1,1,y\n2,2,z\n".encode()
    assert (
        csv_bytes(ranged, hide_index=False, order=[1, 2, 0])
        == "﻿,a,b\n1,1,y\n2,2,z\n0,3,x\n".encode()
    )
    named = pd.DataFrame({"a": [3, 1]}, index=pd.Index(["r1", "r2"], name="열쇠"))
    assert csv_bytes(named, hide_index=False) == "﻿열쇠,a\nr1,3\nr2,1\n".encode()


def test_a_date_column_over_timestamps_reads_as_the_day() -> None:
    """시각 칸에 `DateColumn` 을 건 표(지금 설비 조회 `_table` · 전환 일정 목록)는 Streamlit 이 date
    칸으로 내보내 날만 쓴다 — 지금 앱에서 받은 호기 목록 파일(7차 v-browser `cur-unit_list.csv`
    「…,가용,2025-08-13,2025-08-27」 · 전환 일정 목록 「…,2026-12-02,…」)과 같은 꼴. 칸 설정
    없는 시각 칸 · 빈 시각은 그대로다."""
    frame = pd.DataFrame(
        {
            "설비명": ["EQ-01", "EQ-02"],
            "반입일정": pd.to_datetime(pd.Series(["2025-08-13", None])),
            "Qual일정": pd.to_datetime(pd.Series(["2025-08-27 00:00:00", "2026-03-10 00:00:00"])),
            "시각": pd.to_datetime(pd.Series(["2026-12-04 09:30:15", None])),
        }
    )
    assert (
        csv_bytes(frame, dates=["반입일정", "Qual일정", "없는 칸"])
        == (
            "﻿설비명,반입일정,Qual일정,시각\n"
            "EQ-01,2025-08-13,2025-08-27,2026-12-04T09:30:15.000\n"
            "EQ-02,,2026-03-10,\n"
        ).encode()
    )
    ranged = pd.DataFrame({"날": pd.to_datetime(pd.Series(["2026-01-02"]))})
    assert csv_bytes(ranged, hide_index=False, dates=["날"]) == "﻿,날\n0,2026-01-02\n".encode()


def test_the_file_name_is_the_streamlit_export_name() -> None:
    moment = dt.datetime(2026, 12, 3, 16, 7, 42, tzinfo=dt.timezone.utc)
    assert table_csv.export_name(moment) == "2026-12-03T16-07_export.csv"


# --------------------------------------------------------------------------- 창구
def _csv(app: Any, src: str, ptr: str) -> tuple[int, dict[str, Any]]:
    target = f"{V}/tables/csv?" + urlencode({"src": src, "ptr": ptr}, quote_via=quote)
    response = http(app, "GET", target, headers={"x-capa-tab": TAB})
    return response.status, json.loads(response.body)


def _view(app: Any) -> dict[str, Any]:
    response = http(app, "GET", V + VIEW, headers={"x-capa-tab": TAB})
    assert response.status == 200, response.body
    return dict(json.loads(response.body)["data"])


def _expected(database: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """지금 탭이 `st.dataframe` 에 넘기는 두 프레임(같은 함수 · 같은 인자)."""
    from capa_simulation.api.equipment_scenarios import open_session
    from capa_simulation.components import equipment_scenario_management as em
    from capa_simulation.persistence.equipment_cache import (
        latest_equipment_revision_id,
        load_equipment_revision_summaries,
        load_equipment_schedule_revisions,
    )

    session = open_session(database, None)
    previews = em._latest_layout_previews(database, session)
    scenarios = em.scenario_rows(
        session,
        official_revision_no=em.official_release_revision_no(session),
        layout_previews=previews,
    )
    chosen = session.scenario_id
    assert chosen is not None
    picked = next(
        item for item in session.catalog.scenarios if item.equipment_scenario_id == chosen
    )
    latest = latest_equipment_revision_id(database)
    release = session.catalog.latest_release
    revisions = em.revision_rows(
        load_equipment_schedule_revisions(database, chosen),
        common_numbers={
            item.revision_id: item.revision_no
            for item in load_equipment_revision_summaries(database, latest)
        },
        official_id=None if release is None else release.schedule_revision_id,
        official_no=None if release is None else release.release_no,
        layout_previews=(
            {picked.latest_schedule_revision_id: previews[chosen]}
            if picked.latest_schedule_revision_id is not None and chosen in previews
            else None
        ),
    )
    return scenarios, revisions


@pytest.mark.parametrize("grade", ["viewer", "editor", "manager", "developer"])
def test_the_equipment_scenario_tables_export_from_the_manager(
    world: Any,  # noqa: F811 — 들인 픽스처
    grade: str,
) -> None:
    """grade_ui_equip — 설비 시나리오 두 표의 도구 막대 내려받기는 관리자부터(지금
    `toolbar_scope("equipment.export")`). 화면 값은 등급 값(`export`)만 싣고 덩이 꼴은 그대로,
    창구는 지금 탭이 넘기는 프레임의 CSV 줄을 내고 등급 밖이면 403 · 거절 글이다."""
    from capa_simulation.auth import grades, request_context

    app, repository = world
    _clone(repository, "셋업 실무")
    _forget()
    held = grades.caller_source()
    manager = grade in ("manager", "developer")
    try:
        grades.install_caller_source(lambda: grades.Caller(grade))
        data = _view(app)
        assert data["export"] is manager
        assert table_csv.TOKEN not in json.dumps(data, ensure_ascii=False)
        # 덩이는 칸 · 줄 그대로에 내려받기를 세우나(`csv`)만 더한다 — 화면이 그 응답 주소 · 자리로
        # 바꾼다.
        blocks = data["blocks"]
        assert blocks["scenario_management@설비 시나리오/scenarios"]["csv"] is manager
        assert blocks["scenario_management@설비 시나리오/revisions"]["csv"] is manager
        scenarios, revisions = _expected(str(repository.database_path))
        for pointer, frame in ((SCENARIOS, scenarios), (REVISIONS, revisions)):
            status, body = _csv(app, VIEW, pointer)
            if not manager:
                assert status == 403, body
                assert body["error"] == "grade"
                assert body["message"] == grades.refusal_text("equipment.export")
                continue
            assert status == 200, body
            got = body["data"]
            assert got["name"].endswith("_export.csv")
            assert (got["head"] + "".join(got["rows"])).encode("utf-8") == csv_bytes(frame)
            assert len(got["rows"]) == len(frame)
    finally:
        grades.install_caller_source(held or request_context.api_caller)


def test_a_table_that_is_not_offered_or_not_there_is_refused(
    world: Any,  # noqa: F811 — 들인 픽스처
) -> None:
    """표 자리가 아니면 422, 없는 표 404, 프레임을 건네지 않은 덩이(알림 덩이) 409, 창구 자신을 다시
    부르는 주소 422(퍼센트 부호로 쓴 것도), 안쪽 창구의 거절은 그대로."""
    app, _repository = world
    assert _csv(app, "views/x", SCENARIOS)[0] == 422
    assert _csv(app, VIEW, "blocks")[0] == 422
    assert _csv(app, "/tables/csv?src=/x", SCENARIOS)[0] == 422
    # 퍼센트 부호로 비켜 쓴 창구 자신도(푼 경로로 견줌 — 겹쳐 다시 부르지 않는다).
    encoded = "/%74ables/csv?" + urlencode({"src": VIEW, "ptr": "/blocks"})
    assert _csv(app, encoded, SCENARIOS)[0] == 422
    assert _csv(app, "/%74ables%2Fcsv?src=/x", SCENARIOS)[0] == 422
    assert _csv(app, VIEW, "/blocks/없는 표")[0] == 404
    status, body = _csv(app, VIEW, "/blocks/scenario_management@설비 시나리오~1alerts")
    assert status == 409 and body["error"] == "no_frame"
    status, body = _csv(app, "/views/없는-화면", SCENARIOS)
    assert status == 404 and body["error"] == "not_found"


def test_the_sort_order_is_the_screen_s_and_the_lines_are_the_server_s(
    world: Any,  # noqa: F811 — 들인 픽스처
) -> None:
    """서버는 원래 차례의 줄 글을 내고 화면이 제 정렬 차례로 잇는다 — 차례만 바꿔 이은 바이트가 그
    차례 프레임의 파일과 같다(지금 내려받기는 화면 정렬을 따른다 — 견본 정렬 두 번)."""
    app, repository = world
    _clone(repository, "셋업 실무")
    _clone(repository, "셋업 둘")
    _forget()
    status, body = _csv(app, VIEW, SCENARIOS)
    assert status == 200, body
    rows = body["data"]["rows"]
    order = list(reversed(range(len(rows))))
    scenarios, _revisions = _expected(str(repository.database_path))
    joined = body["data"]["head"] + "".join(rows[index] for index in order)
    assert joined.encode("utf-8") == csv_bytes(scenarios, order=order)


def test_a_table_outside_the_equipment_screens_exports_for_every_grade(
    world: Any,  # noqa: F811 — 들인 픽스처
) -> None:
    """설비 화면 밖 읽기 표(시나리오 관리 「공식 이력」)는 지금 앱처럼 등급과 상관없이 막대에
    내려받기가 선다 — 열람으로도 `csv` 참 · 창구 200(머리 줄은 지금 탭 프레임의 열 이름)."""
    from capa_simulation.auth import grades, request_context

    app, _repository = world
    held = grades.caller_source()
    try:
        grades.install_caller_source(lambda: grades.Caller(grades.VIEWER))
        response = http(app, "GET", f"{V}/scenario-mgmt/history", headers={"x-capa-tab": TAB})
        assert response.status == 200, response.body
        block = json.loads(response.body)["data"]["blocks"]["scenario_management/history"]
        assert block["csv"] is True
        status, body = _csv(app, "/scenario-mgmt/history", "/blocks/scenario_management~1history")
        assert status == 200, body
        assert body["data"]["head"] == "\ufeff공식버전,시나리오,리비전,지정시각,공식버전명\n"
    finally:
        grades.install_caller_source(held or request_context.api_caller)


@pytest.mark.parametrize(
    ("query", "name"),
    [
        ({"question": "호기 현황", "view": "호기 목록"}, "unit.list"),
        ({"question": "Qual 일정"}, "qual.counts"),
        (
            {
                "question": "단계 전환",
                "view": "전환 일정 목록",
                "start": "2026-07-01",
                "end": "2026-09-30",
                "as_of": "2026-08-15",
            },
            "transition.list",
        ),
    ],
)
def test_the_main_window_tables_export_from_the_manager(
    world: Any,  # noqa: F811 — 들인 픽스처
    query: dict[str, str],
    name: str,
) -> None:
    """가용설비 Main 따로 창구(가용대수 밖 볼 내용 넷)의 읽기 표도 설비 화면 표처럼 관리자부터
    막대에 내려받기가 서고(열람은 `csv` 거짓 · 창구 403), 창구는 그 질의 그대로 다시 불러 같은
    줄 수를 낸다. 머리는 보이는 칸만이다 — 모듈 행 없는 표본의 전환 일정 목록은 숨긴 「설비키」 를
    싣지 않는다(지금 `column_config` None 칸은 내려받기에 없다)."""
    from capa_simulation.auth import grades, request_context

    app, _repository = world
    src = "/views/available-equipment/main?" + urlencode(query)
    block_id = f"available_equipment_status@Summary/{name}"
    ptr = "/blocks/" + block_id.replace("~", "~0").replace("/", "~1")
    # 첫 요청(빈 시뮬레이션 DB 의 첫 시나리오 세움)은 처음 등급으로 — 열람은 그것을 못 한다.
    assert http(app, "GET", V + src, headers={"x-capa-tab": TAB}).status == 200
    held = grades.caller_source()
    try:
        for grade, allowed in ((grades.VIEWER, False), (grades.MANAGER, True)):
            grades.install_caller_source(functools.partial(grades.Caller, grade))
            response = http(app, "GET", V + src, headers={"x-capa-tab": TAB})
            assert response.status == 200, response.body
            block = json.loads(response.body)["data"]["blocks"][block_id]
            assert block["csv"] is allowed
            status, body = _csv(app, src, ptr)
            if not allowed:
                assert status == 403, body
                continue
            assert status == 200, body
            assert len(body["data"]["rows"]) == len(block["rows"])
            heads = [column["name"] for column in block["columns"] if not column.get("hidden")]
            assert body["data"]["head"] == "﻿" + ",".join(heads) + "\n"
            # 날짜 칸(지금 DateColumn — 호기 목록 반입일정 · Qual일정, 전환 일정 목록 전환일)은
            # 날만 — 화면 칸 글과 같다.
            dated = {"unit.list": ("반입일정", "Qual일정"), "transition.list": ("전환일",)}
            parsed = list(csv.reader(io.StringIO("".join(body["data"]["rows"]))))
            shown_names = [column["name"] for column in block["columns"]]
            for column in dated.get(name, ()):
                at, shown_at = heads.index(column), shown_names.index(column)
                got_days = [line[at] for line in parsed]
                assert got_days == [row[shown_at]["text"] for row in block["rows"]], column
                assert any(got_days) and all(len(day) in (0, 10) for day in got_days), column
            if name == "transition.list":
                assert [column["name"] for column in block["columns"] if column.get("hidden")] == [
                    "설비키"
                ]
                assert "설비키" not in body["data"]["head"]
                assert body["data"]["rows"][0].count(",") == len(heads) - 1
    finally:
        grades.install_caller_source(held or request_context.api_caller)


def test_a_table_changed_since_the_screen_is_refused_not_recomputed(
    world: Any,  # noqa: F811 — 들인 픽스처
) -> None:
    """지금 내려받기는 화면이 든 프레임 그대로다. 화면 값 응답이 실은 표 지문(`csv_sum`)을 함께
    보내면 그 사이 남의 저장으로 값이 바뀐 표(같은 줄 수)는 다시 지은 값을 내지 않고 409
    `table_moved` 로 거절한다 — 화면을 다시 받은 뒤의 지문이면 200. 지문 없이 부르면 다시 지은
    표다(시험 도구)."""
    from capa_simulation.auth import grades, request_context

    app, repository = world
    src = "/views/available-equipment/main?" + urlencode(
        {"question": "호기 현황", "view": "호기 목록"}
    )
    block_id = "available_equipment_status@Summary/unit.list"
    ptr = "/blocks/" + block_id.replace("~", "~0").replace("/", "~1")
    assert http(app, "GET", V + src, headers={"x-capa-tab": TAB}).status == 200
    held = grades.caller_source()

    def screen() -> dict[str, Any]:
        response = http(app, "GET", V + src, headers={"x-capa-tab": TAB})
        assert response.status == 200, response.body
        block: dict[str, Any] = json.loads(response.body)["data"]["blocks"][block_id]
        return block

    def download(total: str | None) -> tuple[int, dict[str, Any]]:
        query = {"src": src, "ptr": ptr, **({"sum": total} if total else {})}
        target = f"{V}/tables/csv?" + urlencode(query, quote_via=quote)
        response = http(app, "GET", target, headers={"x-capa-tab": TAB})
        return response.status, json.loads(response.body)

    try:
        grades.install_caller_source(functools.partial(grades.Caller, grades.MANAGER))
        shown = screen()
        assert isinstance(shown["csv_sum"], str) and shown["csv_sum"]
        assert download(shown["csv_sum"])[0] == 200
        # 다른 세션이 EQ-02 Qual일정을 바꿔 저장한다(화면은 그대로 — 줄 수는 같다).
        _their_save(repository, OPERATIONS, "Qual일정", "2026-09-30")
        status, body = download(shown["csv_sum"])
        assert status == 409 and body["error"] == "table_moved", body
        assert body["message"] == table_csv.TABLE_MOVED
        again = screen()
        assert len(again["rows"]) == len(shown["rows"]) and again["csv_sum"] != shown["csv_sum"]
        status, body = download(again["csv_sum"])
        assert status == 200 and "2026-09-30" in "".join(body["data"]["rows"])
        assert download(None)[0] == 200
        # 내려받기가 서지 않는 등급의 응답은 지문을 싣지 않는다.
        grades.install_caller_source(functools.partial(grades.Caller, grades.VIEWER))
        assert "csv_sum" not in screen()
    finally:
        grades.install_caller_source(held or request_context.api_caller)


def test_columns_hidden_on_the_toolbar_are_left_out_of_the_file(
    world: Any,  # noqa: F811 — 들인 픽스처
) -> None:
    """막대 「칸 보이기 · 숨기기」 로 숨긴 칸(`hide`)은 내려받기에도 없다 — 지금 Streamlit
    내려받기는 숨긴 칸을 거른 칸 차례로 낸다(columns 가 isHidden 을 거름). 숨기지 않은 칸 ·
    차례는 그대로다."""
    app, repository = world
    _forget()
    status, whole = _csv(app, VIEW, SCENARIOS)
    assert status == 200, whole
    scenarios, _revisions = _expected(str(repository.database_path))
    dropped = [str(scenarios.columns[0]), str(scenarios.columns[-1])]
    query = {"src": VIEW, "ptr": SCENARIOS}
    hides = "".join(f"&hide={quote(name)}" for name in dropped)
    target = f"{V}/tables/csv?" + urlencode(query, quote_via=quote) + hides
    response = http(app, "GET", target, headers={"x-capa-tab": TAB})
    assert response.status == 200, response.body
    body = json.loads(response.body)["data"]
    kept = scenarios.drop(columns=dropped)
    joined = body["head"] + "".join(body["rows"])
    assert joined.encode("utf-8") == csv_bytes(kept)
    assert body["head"] != whole["data"]["head"]


def test_the_index_turned_on_from_the_toolbar_leads_the_file(
    world: Any,  # noqa: F811 — 들인 픽스처
) -> None:
    """막대 칸 판 「(index)」 를 켜고 내려받으면(`index=1`) 색인 칸이 앞에 선다.

    지금 내려받기(Static Capa 경고 표에서 켜고 받은 파일 — 머리 빈칸 · 0, 1, …,
    w10-tables cm1)와 같은 꼴이다. 켜지 않으면 색인 없이 그대로."""
    app, repository = world
    _forget()
    status, whole = _csv(app, VIEW, SCENARIOS)
    assert status == 200, whole
    scenarios, _revisions = _expected(str(repository.database_path))
    query = {"src": VIEW, "ptr": SCENARIOS, "index": "1"}
    target = f"{V}/tables/csv?" + urlencode(query, quote_via=quote)
    response = http(app, "GET", target, headers={"x-capa-tab": TAB})
    assert response.status == 200, response.body
    body = json.loads(response.body)["data"]
    joined = body["head"] + "".join(body["rows"])
    assert joined.encode("utf-8") == csv_bytes(scenarios, hide_index=False)
    assert body["head"].startswith("﻿,") and not whole["data"]["head"].startswith("﻿,")


def test_a_non_default_index_rides_the_table_block_and_a_default_one_does_not() -> None:
    """기본 0 ~ n-1 색인은 덩이에 싣지 않는다(화면이 줄 차례로 세운다).

    거른 프레임 · 이름 있는 색인은 줄마다 {원래 값, 보일 글}로 싣는다 — 보일 글은 CSV
    칸 글과 같은 꼴."""
    block = {"columns": [{"name": "a", "label": "a"}], "rows": [[{"value": 1, "text": "1"}]]}
    assert "frame_index" not in table_csv.offer(block, pd.DataFrame({"a": [1]}))
    picked = pd.DataFrame({"a": [3, 1, 2]}, index=[7, 3, 11])
    # 덩이가 이미 든 `index`(표 차례 — 점검 미리보기 · 산출 결과 목록)는 그대로.
    assert table_csv.offer({**block, "index": 2}, picked)["index"] == 2
    assert table_csv.offer(block, picked)["frame_index"] == [
        {"value": 7, "text": "7"},
        {"value": 3, "text": "3"},
        {"value": 11, "text": "11"},
    ]
    named = pd.DataFrame({"a": [3, 1]}, index=pd.Index(["r1", "r2"], name="열쇠"))
    assert table_csv.index_cells(named) == [
        {"value": "r1", "text": "r1"},
        {"value": "r2", "text": "r2"},
    ]
    floats = pd.DataFrame({"a": [1, 2]}, index=pd.Index([0.5, float("nan")]))
    assert table_csv.index_cells(floats) == [
        {"value": 0.5, "text": "0.5"},
        {"value": None, "text": ""},
    ]
