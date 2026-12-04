# Purpose: 가용설비 Main 「Qual 일정」 · 「단계 전환」 새 서버 덩이가 지금 탐색기와 같은지 본다.

"""새 서버 `api.equipment_explore_views` — 지금 `equipment_explorer._render_result` ·
`_transitions` 와 맞댄다.

지문 대조(합성 표본)는 모듈 행이 없고 「오늘」 하나로만 돈다(전환이 모두 예정). 여기서는 모듈
행 · 기준일로 완료 · 예정이 갈리는 작은 합성 마스터를 지금 화면 함수에 그대로 넣어(그리는 함수만
받아 적음) 새 서버 덩이와 견준다 — 표(칸 차례 · 값 · 보이는 글) · 지표 다섯 · 그림 명세. 창구
갈래(Main 따로 창구의 질의 `question` · 기준일 · 기간 거꾸로 · 꼴 틀린 값 · 걸린 조건 줄)는 합성
데모 fleet 사본(`test_web_available_equipment` 의 `app`)으로 본다.
"""

from __future__ import annotations

import contextlib
import json
from datetime import date
from typing import Any, Literal
from urllib.parse import urlencode

import pandas as pd
import pytest
import streamlit as st
from test_web_available_equipment import _blocks, _call, app  # noqa: F401 — 창구 바탕(합성 fleet)
from test_web_vega_charts import _named, _streamlit_marshalled

from capa_simulation.api import equipment_explore_views as more
from capa_simulation.api import table_csv
from capa_simulation.components import equipment_explorer
from capa_simulation.components.process_labels import ProcessLabels
from capa_simulation.services.equipment_contract import (
    empty_downtime_schedule,
    empty_equipment_master,
)

PREFIX = "available_equipment_status@Summary"
LABELS = ProcessLabels(version=1, labels={"Other": "표시-OT"})


def _master() -> pd.DataFrame:
    """모듈 두 행(EQ-MAIN 묶음 — 같은 날 입고, Qual 은 한 행만) · 신규 호기 EQ-QUAL · 기존 호기
    둘(하나는 「Other」 공정 — 표시명이 있음)."""
    equipment = empty_equipment_master()
    rows = [
        # (설비명, 공정소분류, Main 설비, 기존, 반입, Qual, Qual상태)
        ("EQ-MOD-A", "Die Attach", "EQ-MAIN", "N", date(2026, 10, 1), date(2026, 10, 10), "계획"),
        ("EQ-MOD-B", "Die Attach", "EQ-MAIN", "N", date(2026, 10, 1), None, None),
        ("EQ-QUAL", "Die Attach", None, "N", date(2026, 10, 2), date(2026, 10, 9), "확정"),
        ("EQ-OTHER", "Other", None, "N", date(2026, 9, 20), date(2026, 10, 3), "완료"),
        ("EQ-OLD", "Die Attach", None, "Y", None, None, None),
    ]
    for index, (unit, process, parent, old, arrival, qual, state) in enumerate(rows):
        equipment.loc[index] = {column: None for column in equipment.columns}
        equipment.loc[index, ["설비명", "공정소분류", "공정구분", "투자구분", "공정대분류"]] = [
            unit,
            process,
            "Line-A",
            "양산",
            "조립",
        ]
        equipment.loc[index, ["사용기준", "보관유무", "기존설비여부", "레이아웃표시"]] = [
            "HBM",
            "N",
            old,
            "N",
        ]
        equipment.loc[index, "Main 설비"] = parent
        equipment.loc[index, "반입일정"] = arrival
        equipment.loc[index, "Qual일정"] = qual
        equipment.loc[index, "Qual상태"] = state
    return equipment


class _Drawn:
    """지금 화면 함수가 그린 것 — 표(프레임 · 칸 차례 · 칸 설정) · 지표 · 그림 · 글."""

    def __init__(self) -> None:
        self.tables: list[dict[str, Any]] = []
        self.metrics: list[dict[str, str]] = []
        self.charts: list[Any] = []
        self.texts: list[str] = []


@pytest.fixture
def drawn(monkeypatch: pytest.MonkeyPatch) -> _Drawn:
    seen = _Drawn()

    def table(data: Any, **kwargs: Any) -> None:
        seen.tables.append({"frame": data, **kwargs})

    monkeypatch.setattr(st, "dataframe", table)
    monkeypatch.setattr(
        st,
        "metric",
        lambda label, value, **_: seen.metrics.append({"label": label, "value": value}),
    )
    monkeypatch.setattr(st, "altair_chart", lambda chart, **_: seen.charts.append(chart))
    monkeypatch.setattr(st, "markdown", lambda body, **_: seen.texts.append(str(body)))
    monkeypatch.setattr(st, "caption", lambda body, **_: seen.texts.append(str(body)))
    monkeypatch.setattr(equipment_explorer, "metric_row", lambda **_: contextlib.nullcontext())
    return seen


def _current(
    question: str,
    view: str,
    expression: str,
    *,
    as_of: date,
    query: dict[str, str] | None = None,
    mode: str = "light",
) -> None:
    """지금 `_render_result` 를 그 볼 내용 · 보기 · 표현으로 부른다(거름은 질의 꼴 그대로)."""
    from capa_simulation.api import figures

    stages, schedule, confirmations = more.transition_picks(query or {})
    shown = equipment_explorer._Shown(
        question=question,
        view=view,
        filtered=_master(),
        downtime=empty_downtime_schedule(),
        baseline=pd.DataFrame(),
        start=date(2026, 9, 1),
        end=date(2026, 12, 31),
        as_of=as_of,
        uses_period=question == more.TRANSITION,
        transition_stages=stages,
        transition_schedule=schedule,
        transition_confirmations=confirmations,
        labels=LABELS,
        today=as_of,
        owner_tab=None,
    )
    picked: figures.Mode = "dark" if mode == "dark" else "light"
    figures.build_in_mode(
        picked, lambda: equipment_explorer._render_result(shown, expression=expression)
    )


def _ours(
    question: str,
    *,
    as_of: date,
    query: dict[str, str] | None = None,
    mode: Literal["light", "dark"] = "light",
) -> dict[str, Any]:
    if question == more.QUAL:
        return more.qual_blocks(
            PREFIX, _master(), empty_downtime_schedule(), as_of=as_of, labels=LABELS, mode=mode
        )
    return more.transition_blocks(
        PREFIX,
        _master(),
        {"question": question, **(query or {})},
        start=date(2026, 9, 1),
        end=date(2026, 12, 31),
        as_of=as_of,
        labels=LABELS,
        mode=mode,
    )


def _texts(table: dict[str, Any]) -> list[list[str]]:
    return [[cell["text"] for cell in row] for row in table["rows"]]


def _frame_texts(frame: pd.DataFrame) -> list[list[str]]:
    """지금 표 칸의 보이는 글 — 날짜는 YYYY-MM-DD(칸 설정), 빈 칸은 빈 글(placeholder), 수는
    기본 꼴."""
    from capa_simulation.api.cell_text import dataframe_default_number

    def text(value: Any) -> str:
        if value is None or (not isinstance(value, str) and pd.isna(value)):
            return ""
        if hasattr(value, "strftime"):
            return str(value.strftime("%Y-%m-%d"))
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return dataframe_default_number(value)
        return str(value)

    return [[text(value) for value in row] for row in frame.itertuples(index=False, name=None)]


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_the_qual_unit_list_counts_and_chart_are_what_the_current_result_box_draws(
    drawn: _Drawn, mode: Literal["light", "dark"]
) -> None:
    ours = _ours(more.QUAL, as_of=date(2026, 10, 6), mode=mode)
    assert ours[f"{PREFIX}/qual.heading"] == {"items": ["#### Qual 일정 · 2026-10-06"]}

    _current(more.QUAL, "호기 목록", "표", as_of=date(2026, 10, 6), mode=mode)
    (listed,) = drawn.tables
    # 지금 표는 칸 차례(column_order)만 보인다 — 모듈 행이 있어 「Main 설비」 가 설비명 옆에 선다.
    order = listed["column_order"]
    assert order == ["설비명", "Main 설비", "공정소분류", "Qual일정", "Qual상태", "상태"]
    table = ours[f"{PREFIX}/qual.table"]
    assert [column["name"] for column in table["columns"]] == order
    assert _texts(table) == _frame_texts(listed["frame"].loc[:, order])
    # 표 색인(막대 「(index)」 · CSV index=1 — 지문이 견주지 않는 칸)이 지금 st.dataframe 프레임
    # 색인과 같다. 거르고 정렬한 프레임이라 기본 색인이 아니다.
    assert table[table_csv.INDEX] == table_csv.index_cells(listed["frame"])
    # Qual일정이 빈 모듈 형제(EQ-MOD-B) · 기존 호기는 목록에 없다. 공정 칸 글만 표시명이다.
    assert [row[0]["text"] for row in table["rows"]] == ["EQ-OTHER", "EQ-QUAL", "EQ-MOD-A"]
    assert {row[2]["text"] for row in table["rows"]} == {"표시-OT", "Die Attach"}

    drawn.tables.clear()
    _current(more.QUAL, "Qual상태 분포", "표", as_of=date(2026, 10, 6), mode=mode)
    (counts,) = drawn.tables
    assert _texts(ours[f"{PREFIX}/qual.counts"]) == _frame_texts(counts["frame"])
    # 고정 지분은 거르기 전에 매긴다 — Qual 이 한 행뿐인 모듈 묶음은 0.5대.
    assert _texts(ours[f"{PREFIX}/qual.counts"]) == [
        ["계획", "0.5"],
        ["확정", "1"],
        ["완료", "1"],
        ["지연", "0"],
    ]

    _current(more.QUAL, "Qual상태 분포", "차트", as_of=date(2026, 10, 6), mode=mode)
    (chart,) = drawn.charts
    theirs, names = _streamlit_marshalled(chart)
    figure = ours[f"{PREFIX}/qual.figure"]
    assert _named(figure["spec"], list(figure["datasets"])) == _named(theirs, names)
    assert figure["chart"]["theme"] == mode


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_transitions_split_done_from_planned_by_the_day_and_fold_module_rows(
    drawn: _Drawn, mode: Literal["light", "dark"]
) -> None:
    for as_of, done, planned in (
        (date(2026, 10, 6), "4건", "2건"),
        (date(2026, 10, 11), "6건", "0건"),
    ):
        drawn.__init__()  # type: ignore[misc]
        ours = _ours(more.TRANSITION, as_of=as_of, mode=mode)
        _current(more.TRANSITION, "단계별 건수", "표", as_of=as_of, mode=mode)
        assert ours[f"{PREFIX}/transition.metrics"]["items"] == drawn.metrics
        values = {item["label"]: item["value"] for item in drawn.metrics}
        # 모듈 두 행이 같은 날 입고 = 설비 한 대의 전환 한 건(입고 셋 · Qual 셋 — 모듈 Qual 은
        # 한 행).
        assert values["전환 일정"] == "6건" and values["대상 설비"] == "3대"
        assert (values["완료"], values["예정"]) == (done, planned)
        (summary,) = drawn.tables
        assert _texts(ours[f"{PREFIX}/transition.summary"]) == _frame_texts(summary["frame"])
        assert ours[f"{PREFIX}/transition.heading"] == {
            "items": [f"#### 단계 전환 · 2026-09-01 ~ 2026-12-31 · 기준일 {as_of:%Y-%m-%d}"]
        }

        drawn.__init__()  # type: ignore[misc]
        _current(more.TRANSITION, "단계별 건수", "차트", as_of=as_of, mode=mode)
        (chart,) = drawn.charts
        theirs, names = _streamlit_marshalled(chart)
        figure = ours[f"{PREFIX}/transition.figure"]
        assert _named(figure["spec"], list(figure["datasets"])) == _named(theirs, names)

        drawn.__init__()  # type: ignore[misc]
        _current(more.TRANSITION, "전환 일정 목록", "표", as_of=as_of, mode=mode)
        (events,) = drawn.tables
        table = ours[f"{PREFIX}/transition.list"]
        frame = events["frame"]
        assert [column["name"] for column in table["columns"]] == [
            str(name) for name in frame.columns
        ]
        assert _texts(table) == _frame_texts(frame)
        # 표 색인(막대 「(index)」 · CSV index=1 — 지문이 견주지 않는 칸)이 지금 프레임 색인과 같다.
        assert table.get(table_csv.INDEX) == table_csv.index_cells(frame)
        # 모듈 행이 있어 설비키는 「설비」 칸으로 보이고, 설비명은 고정 칸이다(지금 column_config).
        config = events["column_config"]
        by_name = {column["name"]: column for column in table["columns"]}
        assert config["설비키"] is not None and by_name["설비키"]["label"] == "설비"
        assert not by_name["설비키"].get("hidden")
        assert by_name["설비명"].get("pinned") is True
        assert {row[2]["text"] for row in table["rows"]} == {"표시-OT", "Die Attach"}


def test_transition_filters_follow_the_current_order_and_hide_the_unit_key_without_modules(
    drawn: _Drawn,
) -> None:
    query = {
        "schedule": "예정",
        "stages": json.dumps(["Qual", "입고"]),
        "confirmations": json.dumps(["계획"]),
    }
    ours = _ours(more.TRANSITION, as_of=date(2026, 10, 6), query=query)
    _current(more.TRANSITION, "전환 일정 목록", "표", as_of=date(2026, 10, 6), query=query)
    (events,) = drawn.tables
    table = ours[f"{PREFIX}/transition.list"]
    assert _texts(table) == _frame_texts(events["frame"])
    # Qual상태 를 고르면 Qual 전환만 남는다 — 계획인 모듈 행 하나(설비키 = EQ-MAIN).
    assert [row[0]["text"] for row in table["rows"]] == ["EQ-MOD-A"]
    assert more.transition_filter_items(query) == [
        "전환단계: Qual, 입고",
        "Qual상태: 계획",
        "일정상태: 예정",
    ]

    # 모듈 행이 없는 결과는 설비키 칸을 숨긴다(자료에는 남김 — 지금 column_config None).
    plain = _ours(
        more.TRANSITION,
        as_of=date(2026, 10, 6),
        query={"stages": json.dumps(["Qual"]), "confirmations": json.dumps(["완료"])},
    )
    by_name = {column["name"]: column for column in plain[f"{PREFIX}/transition.list"]["columns"]}
    assert by_name["설비키"].get("hidden") is True

    # 맞는 전환이 없으면 제목 뒤 빈 줄 하나(표 · 지표 · 그림 없음).
    empty = _ours(more.TRANSITION, as_of=date(2026, 10, 11), query={"schedule": "예정"})
    assert empty[f"{PREFIX}/transition.empty"] == {"items": [more.TRANSITION_EMPTY_TEXT]}
    assert not [name for name in empty if name.endswith(("list", "metrics", "summary", "figure"))]
    drawn.__init__()  # type: ignore[misc]
    _current(
        more.TRANSITION, "단계별 건수", "차트", as_of=date(2026, 10, 11), query={"schedule": "예정"}
    )
    assert more.TRANSITION_EMPTY_TEXT in drawn.texts and not drawn.metrics


def _thirds_master() -> pd.DataFrame:
    """모듈 세 행(EQ-TRI 묶음 — 그 시점 보유 지분 1/3 씩) 가운데 한 행만 Qual 을 마쳐 상태가
    갈리고, 혼자인 호기 하나가 마친 쪽에 더해진다 — 상태별 지분 합이 2/3 · 4/3(정수가 아님)."""
    equipment = empty_equipment_master()
    rows = [
        ("EQ-TRI-A", "EQ-TRI", date(2026, 10, 3), "완료"),
        ("EQ-TRI-B", "EQ-TRI", date(2026, 10, 20), "계획"),
        ("EQ-TRI-C", "EQ-TRI", date(2026, 10, 20), "계획"),
        ("EQ-SOLO", None, date(2026, 9, 5), "완료"),
    ]
    for index, (unit, parent, qual, state) in enumerate(rows):
        equipment.loc[index] = {column: None for column in equipment.columns}
        equipment.loc[index, ["설비명", "공정소분류", "공정구분", "투자구분", "공정대분류"]] = [
            unit,
            "Die Attach",
            "Line-A",
            "양산",
            "조립",
        ]
        equipment.loc[index, ["사용기준", "보관유무", "기존설비여부", "레이아웃표시"]] = [
            "HBM",
            "N",
            "N",
            "N",
        ]
        equipment.loc[index, "Main 설비"] = parent
        equipment.loc[index, "반입일정"] = date(2026, 9, 1) if parent is None else date(2026, 10, 1)
        equipment.loc[index, "Qual일정"] = qual
        equipment.loc[index, "Qual상태"] = state
    return equipment


def test_a_status_split_by_a_third_counts_like_the_current_result_box(
    drawn: _Drawn, monkeypatch: pytest.MonkeyPatch
) -> None:
    """호기 현황 › 상태 분포의 설비대수(그 시점 보유 지분 합)는 지금 결과 상자와 같은 반올림이다
    — 합성 표본은 상태별 합이 모두 정수라 반올림 자리를 바꿔도 지문이 짚지 못한다(8차 반박 F2).
    1/3 지분 설비가 한 상태에 들어가는 재료로 값 · 보이는 글을 지금 `_render_result` 가 그린 표와
    맞댄다."""
    from capa_simulation.api import equipment_main_view
    from capa_simulation.services.simulation_cache import get_equipment_status_as_of

    monkeypatch.setattr(equipment_explorer, "render_heading_value", lambda *_, **__: None)
    as_of = date(2026, 10, 6)
    status = get_equipment_status_as_of(_thirds_master(), empty_downtime_schedule(), as_of=as_of)
    ours = equipment_main_view.status_counts(status)
    shown = equipment_explorer._Shown(
        question="호기 현황",
        view="상태 분포",
        filtered=_thirds_master(),
        downtime=empty_downtime_schedule(),
        baseline=pd.DataFrame(),
        start=date(2026, 9, 1),
        end=date(2026, 12, 31),
        as_of=as_of,
        uses_period=False,
        transition_stages=(),
        transition_schedule="전체",
        transition_confirmations=(),
        labels=LABELS,
        today=as_of,
        owner_tab=None,
    )
    equipment_explorer._render_result(shown, expression="표")
    (theirs,) = drawn.tables
    split = dict(zip(ours["상태"], ours["설비대수"], strict=True))
    assert (split["셋업 진행중"], split["가용"]) == (0.666667, 1.333333)
    assert ours["설비대수"].tolist() == theirs["frame"]["설비대수"].tolist()
    assert _texts(equipment_main_view.read_table(ours)) == _frame_texts(theirs["frame"])


def test_bad_filter_values_are_refused_or_dropped() -> None:
    with pytest.raises(more.ExploreError):
        more.transition_picks({"schedule": "언젠가"})
    with pytest.raises(more.ExploreError):
        more.transition_picks({"stages": "Qual"})
    # 고를 수 없는 값은 버린다(지금 multiselect 는 선택지 밖 값을 세션에 두지 않는다).
    assert more.transition_picks({"stages": json.dumps(["Qual", "없는 단계"])})[0] == ("Qual",)


# --------------------------------------------------------------------------- 창구 갈래
MAIN = "/views/available-equipment/main"


@pytest.fixture
def served(app: Any) -> Any:  # noqa: F811
    """`app` 의 합성 fleet 바탕에 Main 따로 창구를 더한 창구."""
    from starlette.applications import Starlette
    from starlette.middleware import Middleware
    from starlette.routing import Mount

    from capa_simulation.api import available_equipment_view as view
    from capa_simulation.api import equipment_main_view as main
    from capa_simulation.api.identity_gate import RequestIdentityGate

    return Starlette(
        routes=[Mount("/api/v1", app=Starlette(routes=[*view.ROUTES, *main.ROUTES]))],
        middleware=[Middleware(RequestIdentityGate)],
    )


def _q(**params: str) -> str:
    return "?" + urlencode(params)


def _main(view_app: Any, query: str) -> dict[str, Any]:
    status, body = _call(view_app, "GET", MAIN + query)
    assert status == 200, body
    blocks: dict[str, Any] = body["data"]["blocks"]
    return blocks


def test_the_card_carries_the_as_of_and_transition_fields_whatever_is_picked(
    served: Any,
) -> None:
    """화면 값 묶음 카드는 기준일 칸(처음 값 오늘 · 지금 date_field 범위 오늘 앞뒤 십 년) ·
    단계 전환 거름 칸 셋을 늘 싣고, 볼 내용 · 기준일 · 거름은 묶음 질의가 아니다(묶음은 Qual
    일정 · 단계 전환 덩이를 짓지 않는다)."""
    view_app = served
    plain = _blocks(view_app)
    assert f"{PREFIX}/weekly.heading" in plain
    assert not [name for name in plain if "/qual." in name or "/transition." in name]
    card = plain[f"{PREFIX}/card"]
    assert card["as_of"]["label"] == "기준일"
    assert card["as_of"]["min"] < card["as_of"]["default"] < card["as_of"]["max"]
    assert [field["label"] for field in card["transition"]["fields"]] == [
        "전환단계",
        "일정상태",
        "Qual상태",
    ]
    asked = _blocks(view_app, _q(question="단계 전환", as_of="2026-12-31", schedule="예정"))
    assert asked[f"{PREFIX}/card"] == card
    assert not [name for name in asked if "/qual." in name or "/transition." in name]


def test_the_main_window_builds_the_asked_question_with_its_alerts(served: Any) -> None:
    view_app = served
    plain = _blocks(view_app)
    qual = _main(view_app, _q(question="Qual 일정", as_of="2026-12-31"))
    assert qual[f"{PREFIX}/qual.heading"] == {"items": ["#### Qual 일정 · 2026-12-31"]}
    # 두 보기 · 두 표현을 함께 싣는다(보기를 바꿔도 다시 부르지 않음).
    assert {f"{PREFIX}/qual.table", f"{PREFIX}/qual.counts", f"{PREFIX}/qual.figure"} <= set(qual)
    # 알림 차례는 가용대수와 같다(지금 화면 — 미확인 EQ-21 은 호기 현황 상태 분포 · 호기
    # 목록에서만).
    assert qual[f"{PREFIX}/main.alerts"]["items"] == plain[f"{PREFIX}/alerts"]["items"]
    # Qual 일정의 「호기 목록」 보기도 미확인을 싣지 않는다(볼 내용이 호기 현황이 아님).
    listed = _main(view_app, _q(question="Qual 일정", view="호기 목록"))
    assert [note["code"] for note in listed[f"{PREFIX}/main.alerts"]["items"]] == [
        note["code"] for note in plain[f"{PREFIX}/alerts"]["items"]
    ]
    assert f"{PREFIX}/main.filters" not in qual

    # 거꾸로 된 조회기간은 기간을 쓰는 「단계 전환」 만 막는다(「Qual 일정」 은 기준일만 씀).
    upside = {"start": "2027-02-01", "end": "2027-01-01"}
    blocked = _main(view_app, _q(question="단계 전환", **upside))
    assert blocked[f"{PREFIX}/main.error"] == {"items": ["시작일은 종료일보다 늦을 수 없습니다."]}
    assert f"{PREFIX}/transition.heading" not in blocked
    assert f"{PREFIX}/main.error" not in _main(view_app, _q(question="Qual 일정", **upside))

    status, body = _call(view_app, "GET", MAIN + _q(question="단계 전환", schedule="언젠가"))
    assert status == 422 and body["error"] == "bad_filter"
    status, body = _call(view_app, "GET", MAIN + _q(question="Qual 일정", as_of="2026-02-30"))
    assert status == 422 and body["error"] == "bad_day"
    status, body = _call(view_app, "GET", MAIN + _q(question="Qual 일정", view="없는 보기"))
    assert status == 422 and body["error"] == "bad_view"


def test_the_filter_line_names_the_picked_process_as_its_box_shows_it(
    served: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """공정소분류는 조회 조건 패널의 공용 공정 칸이다(지금 shared_screen 「가용설비」) — 그 칸
    판의 보이는 글이 겹치면 「표시명 (원본)」 으로 가르고(값은 원본), 걸린 조건 줄에는 공정을
    적지 않는다(머리 띠 공정 칩이 말함 — UI-TXT-07). 단계 전환 거름 몫은 따로 창구가 싣고 화면이
    끝에 잇는다(지금 차례)."""
    from capa_simulation.api import static_capa_view

    view_app = served
    row = _blocks(view_app)[f"{PREFIX}/process"]
    first, second = row["options"][:2]
    # 둘째 공정의 표시명을 첫째 공정의 원본 이름으로 — 같은 글자 둘.
    monkeypatch.setattr(
        static_capa_view,
        "process_labels",
        lambda _db: ProcessLabels(version=1, labels={second: first}),
    )
    row = _blocks(view_app)[f"{PREFIX}/process"]
    labels = dict(zip(row["options"], row["texts"], strict=True))
    assert labels[first] == first and labels[second] == f"{first} ({second})"
    picked = {"processes": json.dumps([second]), "schedule": "예정"}
    narrowed = _blocks(view_app, _q(**picked))
    assert narrowed[f"{PREFIX}/filters"]["items"] == []
    assert narrowed[f"{PREFIX}/process"]["value"] == f"{first} ({second})"
    transition = _main(view_app, _q(question="단계 전환", **picked))
    assert transition[f"{PREFIX}/main.filters"]["items"] == ["일정상태: 예정"]
    assert (
        _blocks(view_app, _q(processes=json.dumps([first])))[f"{PREFIX}/process"]["value"] == first
    )
