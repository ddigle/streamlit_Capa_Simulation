# Purpose: 가용설비 현황 「Static 대비 일정」 새 서버 창구 덩이와 내려받기를 지킨다.

"""새 서버 「Static 대비 일정」 창구(`api.availability_gap_view`).

시뮬레이션 DB 는 빈 저장소 — 첫 계산 요청이 내장 시드를 공식버전으로 세운다(운영 서버 아님).
설비 DB 는
합성 데모 fleet(`equipment_samples` — 오늘 기준)을 저장본 하나로 세우고, Cut-off 는 설비 공정 모두 ·
입력 비가동은 조회 달의 한 칸이다. 값은 지금 패널이 부르는 같은 캐시 함수에서 나오므로 여기서는
덩이 꼴 · 갈래(조회 결과 · 표시 · 호기 필터 · 고른 칸)와 지금 화면 글을 본다 — 지금 앱과 값의 같음은
지문 대조가 본다.
"""

from __future__ import annotations

import io
import json
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pandas as pd
import pytest
from asgi_driver import http
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.routing import Mount

from capa_simulation import settings
from capa_simulation.api import availability_gap_view as gap
from capa_simulation.api import calc_entry
from capa_simulation.api.host import use_data_dir
from capa_simulation.api.identity_gate import RequestIdentityGate
from capa_simulation.persistence.equipment_cache import (
    clear_equipment_repository,
    clear_manual_downtime_cache,
    clear_process_cutoff_cache,
)
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.equipment_samples import (
    sample_downtime_schedule,
    sample_equipment_baseline,
    sample_equipment_master,
)

G = "available_equipment_status@Summary/gap"
# 내장 시드 기준정보의 공정(합성 DEMO_*) — 합성 fleet 공정을 여기로 옮겨 맞댄다.
SEED_PROCESSES = {"Mold": "DEMO_Chip_Attach", "Final Test": "DEMO_Final_Test"}
SEED_REST = "DEMO_Wafer_Inspect"


def _month_of(day: date) -> int:
    return day.year * 100 + day.month


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    from capa_simulation.persistence.cache import get_scenario_repository

    root = tmp_path_factory.mktemp("gapdb")
    get_scenario_repository(str((root / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    use_data_dir(root)
    today = date.today()
    # 합성 fleet 의 공정을 내장 시드 기준정보(Static)의 공정 이름으로 옮긴다 — 두 쪽이 맞아야
    # GAP 이 선다.
    master = sample_equipment_master(anchor_date=today)
    master["공정소분류"] = master["공정소분류"].map(
        lambda name: SEED_PROCESSES.get(str(name), SEED_REST)
    )
    baseline = sample_equipment_baseline()
    baseline = baseline.loc[baseline["공정"].isin(list(SEED_PROCESSES))].copy()
    baseline["공정"] = baseline["공정"].map(SEED_PROCESSES)
    repository = DuckDBEquipmentRepository(root / "equipment_availability.duckdb")
    repository.initialize()
    repository.save_snapshot(baseline, master, sample_downtime_schedule(anchor_date=today))
    processes = sorted({str(name) for name in master["공정소분류"].dropna()})
    repository.save_process_cutoff(
        pd.DataFrame(
            {
                "공정": processes,
                "Cutoff일수": [5.0] * len(processes),
                "비고": ["DEMO"] * len(processes),
            }
        )
    )
    month = _month_of(today)
    # 첫 공정 이달에 크게 넣는다 — 그 달 가용만큼만 빠지고 넘친 몫은 풍선이 말한다.
    repository.save_manual_downtime(
        {(processes[0], month): 9999.0},
        processes=processes,
        months=[month],
        expected_version=None,
        saved_by="DEMO",
        note="DEMO",
    )
    clear_equipment_repository()
    clear_process_cutoff_cache()
    clear_manual_downtime_cache()
    yield root
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()
    clear_equipment_repository()
    clear_process_cutoff_cache()
    clear_manual_downtime_cache()


@pytest.fixture
def app(folder: Path) -> Starlette:
    return Starlette(
        routes=[Mount("/api/v1", app=Starlette(routes=list(gap.ROUTES)))],
        middleware=[Middleware(RequestIdentityGate)],
    )


def _get(app: Starlette, query: dict[str, str] | None = None) -> dict[str, Any]:
    target = "/api/v1/views/available-equipment/gap"
    if query:
        target += "?" + urlencode(query)
    response = http(app, "GET", target, headers={"x-capa-tab": "tabA"})
    body = json.loads(response.body)
    assert response.status == 200, body
    blocks: dict[str, Any] = body["data"]["blocks"]
    return blocks


def _codes(blocks: dict[str, Any]) -> list[str]:
    return [str(note["code"]) for note in blocks[f"{G}.alerts"]["items"]]


def test_the_comparison_figure_and_the_alerts_follow_the_tab_order(app: Starlette) -> None:
    blocks = _get(app)
    assert _codes(blocks) == [
        "SB-19",
        "SB-20",
        "EQ-04",
        "EQ-12",
        "EQ-07",
        "EQ-08",
        "EQ-06",
        "EQ-20",
        "EQ-22",
        "EQ-23",
    ]
    notes = {note["code"]: note for note in blocks[f"{G}.alerts"]["items"]}
    # 입력 비가동 칸이 조회 달에 있다 — 설비 일정 기준 가용에서 뺀다(EQ-23, 고칠 자리는
    # Preference 탭).
    assert notes["EQ-23"]["active"] is True and notes["EQ-23"]["tab"] == "Preference"
    assert "입력 비가동 반영(1칸" in notes["EQ-23"]["short"]
    assert notes["EQ-08"]["active"] is False
    assert blocks[f"{G}.row"]["result"] == "가용대수 비교"
    assert blocks[f"{G}.row"]["help"].startswith("조회 결과 — 가용대수 비교는")
    figure = blocks[f"{G}.figure"]
    assert figure["chart"]["traces"] and figure["data"]
    # 입력 비가동을 뺀 몫이 그림 풍선에 실린다(지금 `availability_gap_figure`).
    assert "입력 비가동 −" in json.dumps(figure["data"], ensure_ascii=False)
    card = blocks[f"{G}.card"]
    assert "units" not in card and "categories" not in card


def test_the_process_is_a_condition_row_with_the_total_apart(app: Starlette) -> None:
    """공정은 조건 카드 상자가 아니라 조회 조건 패널 「공정」 줄이다(하나 고름). 「전체 합계」 는
    공정 선택지에 들지 않고, 강조 · 출처는 서버가 달지 않는다(브라우저가 안다)."""
    blocks = _get(app)
    assert "process" not in blocks[f"{G}.card"]
    row = blocks[f"{G}.process"]
    assert (row["slug"], row["screen"], row["mode"]) == ("process", "Static 대비 일정", "single")
    assert (row["value"], row["whole"], row["selected"]) == ("전체 합계", "전체 합계", [])
    assert row["options"] and "전체 합계" not in row["options"]
    assert (row["accent"], row["status"], row["disabled"]) == (False, None, False)
    picked = row["options"][1]
    chosen = _get(app, {"process": picked})[f"{G}.process"]
    assert (chosen["value"], chosen["selected"]) == (row["texts"][1], [picked])
    # 이 탭에 없는 공정 · 「전체 합계」 는 합계로 연다.
    for outside in ("DEMO-NOT-HERE", "전체 합계"):
        assert _get(app, {"process": outside})[f"{G}.process"]["value"] == "전체 합계"


def test_a_stop_before_the_choices_locks_the_process_row(app: Starlette) -> None:
    blocks = _get(app, {"start": "2026-12-31", "end": "2026-12-01"})
    row = blocks[f"{G}.process"]
    assert (row["value"], row["disabled"], row["options"]) == ("계산 멈춤", True, [])


def test_the_sheet_draws_a_canvas_pair_and_an_empty_evidence_slot(app: Starlette) -> None:
    blocks = _get(app, {"result": "분류별 내역"})
    frame = blocks[f"{G}.sheet.frame"]
    assert frame["label_px"] == 260 and frame["narrow_label_px"] == 150 and frame["cell"] is None
    assert blocks[f"{G}.sheet.labels"]["data"] == [] or blocks[f"{G}.sheet.labels"]["layout"]
    customdata = blocks[f"{G}.sheet.months"]["data"][0]["customdata"]
    assert {tuple(item[:2]) for item in customdata} >= {(frame["months"][0], "static:owned")}
    assert blocks[f"{G}.evidence"]["empty"] == "고른 칸이 없습니다."
    assert blocks[f"{G}.evidence"]["label"] == "근거"
    row = blocks[f"{G}.row"]
    assert row["detail"] == "시트" and row["files"]["xlsx"].startswith("Static_대비_일정_시트_")
    assert row["help"].endswith(
        "호기 목록은 호기별 기여를 상태 분류(셋업 진행중 · 입고 예정 · 보관 …)로 봅니다."
    )
    # 호기 필터 카드 — 컬럼만 고르게 하고 값 칸은 고른 컬럼만.
    units = blocks[f"{G}.card"]["units"]
    assert (
        units["label"] == "호기 필터" and "공정구분" in units["columns"] and units["values"] == []
    )
    # 컬럼 · 값을 모두 걷는 단추 — 새 화면 낱말(보드 MB-RESET ② 나, 지금 앱은 「호기 필터 초기화」).
    assert units["reset"] == "호기 필터 지우기"


def test_a_clicked_schedule_cell_shows_the_input_line_and_says_the_overflow(app: Starlette) -> None:
    first = _get(app, {"result": "분류별 내역"})
    frame = first[f"{G}.sheet.frame"]
    month = _month_of(date.today())
    assert month in frame["months"]
    blocks = _get(
        app, {"result": "분류별 내역", "cell": f"{frame['fingerprint']}|{month}|sched:available"}
    )
    assert blocks[f"{G}.sheet.frame"]["cell"] == [month, "sched:available"]
    evidence = blocks[f"{G}.evidence"]
    assert evidence["heading"].endswith("설비 일정 기준 가용 · 전체 합계")
    formula = evidence["parts"][0]
    assert formula["kind"] == "formula" and "(그 가운데 입력 비가동 −" in formula["text"]
    # 넣은 대수가 그 달 가용보다 크면 가용 0 에서 멈추고 풍선이 말한다.
    assert "가운데 그 달 가용만큼만 뺐습니다" in formula["help"]
    tables = [part["table"] for part in evidence["parts"] if part["kind"] == "table"]
    at = [column["name"] for column in tables[0]["columns"]].index("설비명")
    names = [row[at]["text"] for row in tables[0]["rows"]]
    assert "입력 비가동 · Preference" in names
    # 숫자 칸은 지금 칸 설정 자릿수(%.3f), 합계 줄의 빈 칸은 「—」.
    total = tables[0]["rows"][-1]
    assert any(cell["text"] == "—" for cell in total)
    # 다른 범위의 지문은 버린다(지금 open_sheet_cell).
    stale = _get(app, {"result": "분류별 내역", "cell": f"other|{month}|sched:available"})
    assert stale[f"{G}.evidence"]["empty"] == "고른 칸이 없습니다."


def test_static_and_gap_cells_show_their_own_cards(app: Starlette) -> None:
    frame = _get(app, {"result": "분류별 내역"})[f"{G}.sheet.frame"]
    month = frame["months"][0]
    static = _get(
        app, {"result": "분류별 내역", "cell": f"{frame['fingerprint']}|{month}|static:owned"}
    )
    parts = static[f"{G}.evidence"]["parts"]
    kinds = [part["kind"] for part in parts]
    assert kinds[0] in {"formula", "line"}
    if kinds[0] == "formula":
        assert parts[0]["text"].startswith("보유 ")
        assert any(part.get("text", "").startswith("출처 · RQ_EQP_OWN") for part in parts)
    gap_card = _get(
        app, {"result": "분류별 내역", "cell": f"{frame['fingerprint']}|{month}|gap:available"}
    )
    first = gap_card[f"{G}.evidence"]["parts"][0]
    if first["kind"] == "formula":
        assert first["text"].startswith("GAP 가용 = 설비 일정 ")
        assert first["help"].startswith("음수: 기준정보(약속)가")


def test_the_gap_period_field_carries_the_range_panel_limits(app: Starlette) -> None:
    # Static 대비 일정 카드의 「조회일」 도 Main 과 같은 범위 날짜 판(지금 render_equipment_period).
    card = _get(app, {"start": "1999-01-01", "end": "1999-02-01"})[f"{G}.card"]
    assert card["period_limits"][0] == "1999-01-01"
    assert card["period_limits"][1] > "2030-01-01"


def test_a_unit_filter_marks_the_row_and_blanks_static(app: Starlette) -> None:
    blocks = _get(app, {"result": "분류별 내역"})
    column = "공정구분"
    values = blocks[f"{G}.card"]["units"]
    assert column in values["columns"]
    picked_card = _get(app, {"result": "분류별 내역", "ucols": json.dumps([column])})
    options = picked_card[f"{G}.card"]["units"]["values"][0]["options"]
    assert options, "공정구분 값이 있어야 한다"
    query = {
        "result": "분류별 내역",
        "ucols": json.dumps([column]),
        f"u.{column}": json.dumps(options[:1]),
    }
    filtered = _get(app, query)
    marks = filtered[f"{G}.row"]["marks"]
    mark = next(item for item in marks if item["text"] == "호기 필터")
    assert mark["icon"] == "filter_alt"
    assert mark["help"].startswith(f"{column}: {options[0]} — 호기 ")
    assert mark["help"].endswith(
        "기존보유 · 입력 비가동은 호기 속성이 없어 빠지고, Static · GAP 은 공정 단위 기준정보라 "
        "맞대지 않습니다(—)."
    )
    if f"{G}.sheet.frame" in filtered:
        fingerprint = filtered[f"{G}.sheet.frame"]["fingerprint"]
        month = filtered[f"{G}.sheet.frame"]["months"][0]
        card = _get(app, {**query, "cell": f"{fingerprint}|{month}|static:owned"})[f"{G}.evidence"]
        assert card["parts"][0]["kind"] == "line"


def test_the_unit_list_says_the_input_is_not_in_the_list(app: Starlette) -> None:
    blocks = _get(app, {"result": "분류별 내역", "detail": "호기 목록"})
    marks = blocks[f"{G}.row"]["marks"]
    assert {"text": "입력 비가동 · 이 목록에 없음", "icon": "event_busy"}.items() <= marks[
        -1
    ].items()
    assert marks[-1]["help"].startswith(
        "입력 비가동(가용설비 현황 › Preference)은 호기에 잇지 않은"
    )
    assert "반영" not in marks[-1]["text"]
    table = blocks[f"{G}.units"]
    assert [column["name"] for column in table["columns"]][:3] == ["월", "공정", "분류"]
    assert blocks[f"{G}.card"]["categories"]["help"].startswith("분류는 호기 상태 기준이라")
    assert blocks[f"{G}.units.files"]["csv"].startswith("일정기준_가용대수_호기목록_")


def test_the_cross_check_names_the_months_in_the_row_help(app: Starlette) -> None:
    blocks = _get(app, {"result": "확보율 교차검증"})
    row = blocks[f"{G}.row"]
    assert "detail" not in row
    if f"{G}.check" in blocks:
        assert row["help"].startswith("맞대어 본 달: ")
        names = [column["name"] for column in blocks[f"{G}.check"]["columns"]]
        assert names[-3:] == ["Static확보율", "일정기준확보율", "확보율차이"]
        assert all(row_[-1]["text"].endswith("%") for row_ in blocks[f"{G}.check"]["rows"])
    else:
        assert blocks[f"{G}.lines"]["items"]


def test_the_cross_check_rate_texts_are_the_current_styler_texts() -> None:
    """지금 화면은 두 확보율 칸을 `percent_table` 의 Styler 글로 보인다(칸 설정 꼴을 빼고) — 1000%
    를 넘는 확보율도 천 단위 쉼표(「5,142.9%」)다. 차이 칸은 칸 설정 꼴(`%+.1f%%` — 쉼표 없음)이
    이긴다. 서버 칸 글은 그 둘과 같다."""
    from streamlit.elements.lib.pandas_styler_utils import _use_display_values

    from capa_simulation.components.availability_gap_panel import (
        _CROSS_CHECK_DIGITS,
        _CROSS_CHECK_FORMAT,
    )
    from capa_simulation.components.percent_cells import percent_table

    frame = pd.DataFrame(
        {
            "Static확보율": [51.429, 1.2345, 0.0, None],
            "일정기준확보율": [56.0, 0.0005, 12.5, 0.9],
            "확보율차이": [457.1, -123.4, 0.0, None],
        }
    )
    from pandas.io.formats.style import Styler

    styler, _config = percent_table(frame, _CROSS_CHECK_FORMAT, digits=_CROSS_CHECK_DIGITS)
    assert isinstance(styler, Styler)
    translated: Any = getattr(styler, "_translate")(False, False)  # noqa: B009 — 판다스 속 함수
    shown = _use_display_values(frame, translated)
    texts = gap.cross_check_texts()
    for name in _CROSS_CHECK_DIGITS:
        assert [texts[name](value) for value in frame[name]] == list(shown[name]), name
    assert texts["Static확보율"](51.429) == "5,142.9%"
    assert [texts["확보율차이"](value) for value in frame["확보율차이"]] == [
        "+457.1%",
        "-123.4%",
        "+0.0%",
        "",
    ]
    # Streamlit sprintf-js 의 부호 — −0 은 0 이상이라 「+」(파이썬 `:+.1f` 는 「-0.0」).
    assert texts["확보율차이"](-0.0) == "+0.0%"
    assert texts["확보율차이"](-0.04) == "-0.0%"


def test_the_sheet_files_are_the_screen_sheet(app: Starlette) -> None:
    csv = http(
        app,
        "GET",
        "/api/v1/views/available-equipment/gap/sheet.csv?" + urlencode({"result": "분류별 내역"}),
    )
    assert csv.status == 200
    table = pd.read_csv(io.BytesIO(csv.body), encoding="utf-8-sig")
    assert list(table.columns[:3]) == ["공정", "그룹", "항목"] and len(table) == 9
    assert set(table["공정"]) == {"전체 합계"}
    xlsx = http(app, "GET", "/api/v1/views/available-equipment/gap/sheet.xlsx")
    assert xlsx.status == 200 and xlsx.body[:2] == b"PK"
    units = http(app, "GET", "/api/v1/views/available-equipment/gap/units.csv")
    assert units.status == 200 and units.body.startswith("﻿월,공정,분류".encode())
    missing = http(app, "GET", "/api/v1/views/available-equipment/gap/other.csv")
    assert missing.status == 404


def test_no_cutoff_stops_with_one_grey_line(tmp_path: Path) -> None:
    from capa_simulation.persistence.cache import get_scenario_repository

    get_scenario_repository(str((tmp_path / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    use_data_dir(tmp_path)
    try:
        repository = DuckDBEquipmentRepository(tmp_path / "equipment_availability.duckdb")
        repository.initialize()
        clear_equipment_repository()
        clear_process_cutoff_cache()
        clear_manual_downtime_cache()
        local = Starlette(
            routes=[Mount("/api/v1", app=Starlette(routes=list(gap.ROUTES)))],
            middleware=[Middleware(RequestIdentityGate)],
        )
        blocks = _get(local)
        # 저장본이 없다 — 호기 없음 표지(값 한 마디 + 풍선)가 본문 머리에 선다(샘플 스위치는
        # 없다 — AE11).
        assert blocks[f"{G}.mark"]["text"] == "조회할 호기 없음"
        # 풍선은 새 앱 글 — 「샘플 데이터」 스위치 구절 없음(stale-texts (가)).
        assert blocks[f"{G}.mark"]["help"] == (
            "가용설비 현황 「설비 마스터」 탭에서 호기를 입력하면 화면을 살펴볼 수 있습니다."
        )
        line = blocks[f"{G}.lines"]["items"][0]
        assert line["text"] == "공정별 Cut-off 가 없습니다."
        assert line["help"].startswith("공정별 Cut-off 를 먼저 적어야")
        assert f"{G}.row" not in blocks and f"{G}.figure" not in blocks
        # 빈 상태는 셈이 멈춘 것이 아니다 — 「공정」 줄은 「고를 공정 없음」 으로 잠긴다.
        row = blocks[f"{G}.process"]
        assert (row["value"], row["disabled"], row["options"]) == ("고를 공정 없음", True, [])
        # 같은 빈 설비 DB 의 Preference — 넣을 칸이 없다(공정 없음): 표 · 저장 줄 대신 평문 한
        # 줄과 풍선.
        from capa_simulation.api import available_equipment_view, grid_drafts

        meta = available_equipment_view.view({})["blocks"][
            "available_equipment_status@Preference/downtime.meta"
        ]
        assert meta["no_cells"]["text"] == "넣을 칸이 없습니다."
        assert meta["no_cells"]["help"]
        # 그 화면도 편집본은 열린다(남은 초안 「되돌리기」 의 바탕) — 줄이 없는 표.
        drafts = Starlette(
            routes=[
                Mount(
                    "/api/v1",
                    app=Starlette(routes=[*available_equipment_view.ROUTES, *grid_drafts.routes()]),
                )
            ],
            middleware=[Middleware(RequestIdentityGate)],
        )
        opened = http(
            drafts,
            "POST",
            "/api/v1/equipment/manual-downtime/draft",
            headers={"x-capa-tab": "tabA", "content-type": "application/json"},
            body=b"{}",
        )
        assert opened.status == 200, opened.body
        grid_drafts.BOOK.clear()
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
        calc_entry.forget_rechecks()
        clear_equipment_repository()
        clear_process_cutoff_cache()
        clear_manual_downtime_cache()


def _ask(**changes: Any) -> gap.Asked:
    base = gap.Asked(
        start=date(2026, 11, 1),
        end=date(2026, 12, 31),
        default_start=date(2026, 11, 1),
        default_end=date(2026, 12, 31),
        process=None,
        result="분류별 내역",
        detail="시트",
        unit_columns=(),
        unit_values={},
        categories=(),
        cell=None,
    )
    from dataclasses import replace

    return replace(base, **changes)


def test_unit_filter_values_skip_blanks_and_an_empty_pick_filters_nothing() -> None:
    """빈 값은 선택지에 없고(앞뒤 공백 뗌), 값이 하나도 없는 컬럼은 컬럼 선택지에도 없다. 값을
    고르지 않은 컬럼은 거르지 않는다. 고른 이름은 글자 그대로(물결표 · 별표) 풍선 글에 실린다 —
    새 화면은 글자로만 넣는다."""
    units = pd.DataFrame(
        {
            "설비명": ["EQ-1", "EQ-2", "EQ-3", "EQ-4", "EQ-5"],
            "공정소분류": ["P1", "P1", "P1", "P1", "P2"],
            "공정구분": ["L~A~X", "L*A*X", " ", None, "L~A~X"],
            "Model": [None, " ", None, "", None],
        }
    )
    card, chosen, applied, heading = gap._unit_filters(
        units, {"P1"}, _ask(unit_columns=("공정구분", "Model"))
    )
    assert "Model" not in card["columns"] and card["chosen"] == ["공정구분"]
    assert card["values"] == [{"column": "공정구분", "options": ["L*A*X", "L~A~X"], "picked": []}]
    assert chosen is None and applied == [] and heading is None
    card, chosen, applied, heading = gap._unit_filters(
        units,
        {"P1"},
        _ask(unit_columns=("공정구분",), unit_values={"공정구분": ("L~A~X", "L*A*X")}),
    )
    # 공정 범위(P1) 안 호기만 센다 — P2 의 EQ-5 는 같은 값이어도 빠진다.
    assert chosen == {"EQ-1", "EQ-2"}
    assert applied == ["공정구분: L~A~X, L*A*X"]
    assert heading == "공정구분: L~A~X · L*A*X"


def test_a_static_failure_stays_in_the_tab_and_draws_the_schedule_only(
    app: Starlette, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Static(시뮬레이션 DB)을 못 읽어도 이 탭 안에서만 알린다 — 200 · EQ-08 · 설비 일정 기준만
    든 시트,
    확보율 교차검증은 「데이터 Error」 마크 + EQ-09 사건 알림(지금 페이지 갈래)."""
    from capa_simulation.api import shortening_view

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("DEMO 기준정보를 읽지 못했습니다")

    monkeypatch.setattr(shortening_view, "page_context", broken)
    total = _get(app, {"result": "분류별 내역"})
    notes = {note["code"]: note for note in total[f"{G}.alerts"]["items"]}
    assert notes["EQ-08"]["active"] is True
    assert "DEMO 기준정보를 읽지 못했습니다" in notes["EQ-08"]["full"]
    # 전체 합계는 한쪽 공정을 빼므로(모든 공정이 설비 쪽에만) 그릴 값이 없다 — 지금 패널과 같다.
    assert total[f"{G}.lines"]["items"] == [{"text": "표시할 값이 없습니다."}]
    # 공정을 고르면 설비 일정 기준만 든 시트가 서고 줄 끝 표지가 까닭을 말한다.
    blocks = _get(app, {"result": "분류별 내역", "process": "DEMO_Chip_Attach"})
    assert f"{G}.sheet.frame" in blocks and f"{G}.error" not in blocks
    mark = blocks[f"{G}.row"]["marks"][0]
    assert mark["text"] == "한쪽 공정 · GAP 없음"
    assert mark["help"].startswith(
        "Static 을 읽지 못해 「DEMO_Chip_Attach」 공정의 GAP 을 내지 않습니다."
    )
    check = _get(app, {"result": "확보율 교차검증"})
    assert check[f"{G}.error"] == {
        "code": "EQ-09",
        "mark": "데이터 Error",
        "next": "Alarm 확인 필요",
    }
    errors = [note for note in check[f"{G}.alerts"]["items"] if note["code"] == "EQ-09"]
    assert errors and "소요대수를 읽지 못해 확보율을 맞댈 수 없습니다." in errors[0]["full"]


def test_no_official_version_leaves_the_unit_list_out_like_the_page(
    app: Starlette, monkeypatch: pytest.MonkeyPatch
) -> None:
    """공식버전이 없는 저장소(넷째 표본) — 지금 페이지는 `load_page_context` 가 불러온 리비전
    없음으로 멈춰 Static 을 어디서도 읽지 않는다(`static_availability` None · EQ-08). 모든 공정이
    설비 쪽에만 있어 전체 합계 범위가 비고, 「분류별 내역 › 호기 목록」 은 「표시할 값이 없습니다.」
    한 줄뿐 — 호기 목록 덩이가 없다(12차 h01: 10차부터 넷째 표본 지문 실패 1 `gap.units` 는 지금 앱
    쪽 뜨기가 숨은 Preference 표를 집은 것 — 새 서버는 지금 패널과 같았다)."""
    from capa_simulation.api import calc_entry
    from capa_simulation.io.reference_cache import NO_OFFICIAL_MESSAGE

    def no_official(*_args: Any, **_kwargs: Any) -> Any:
        raise calc_entry.NoRevision()

    monkeypatch.setattr(calc_entry, "open_source", no_official)
    blocks = _get(app, {"result": "분류별 내역", "detail": "호기 목록"})
    assert blocks[f"{G}.lines"]["items"] == [{"text": "표시할 값이 없습니다."}]
    assert f"{G}.units" not in blocks and f"{G}.sheet.frame" not in blocks
    notes = {note["code"]: note for note in blocks[f"{G}.alerts"]["items"]}
    assert notes["EQ-08"]["active"] is True
    assert NO_OFFICIAL_MESSAGE.split(" — ")[0] in notes["EQ-08"]["full"]


def test_a_start_after_the_end_answers_without_months(app: Starlette) -> None:
    """조회일 시작이 끝보다 늦으면(새 화면은 시작 · 끝 칸이 둘) Main 과 같은 거절 글로 멈춘다 —
    500 이 아니다."""
    blocks = _get(app, {"start": "2027-03-01", "end": "2026-12-01"})
    assert blocks[f"{G}.period_error"] == {"items": ["시작일은 종료일보다 늦을 수 없습니다."]}
    assert f"{G}.row" not in blocks and f"{G}.error" not in blocks


def test_the_files_refuse_below_the_export_grade(
    app: Starlette, monkeypatch: pytest.MonkeyPatch
) -> None:
    """내려받기는 설비 화면 내려받기 등급(관리자부터)만 — 창구 앞 등급 판정의 거절 글(403)."""
    from capa_simulation.auth import grades

    monkeypatch.setattr(grades, "caller", lambda: grades.Caller(grades.VIEWER))
    response = http(app, "GET", "/api/v1/views/available-equipment/gap/sheet.csv")
    body = json.loads(response.body)
    assert response.status == 403
    assert body["error"] == "grade" and body["message"] == grades.refusal_text("equipment.export")
    # 화면 덩이는 그대로 서되 내려받기 파일 이름 칸이 없다(메뉴를 그리지 않음).
    blocks = _get(app, {"result": "분류별 내역"})
    assert "files" not in blocks[f"{G}.row"]
