# Purpose: 새 서버 제약 시뮬레이션 창구가 여러 조건에서 지금 화면과 같은 덩이 · 글을 내는지 지킨다.

"""새 서버 제약 시뮬레이션(`api.constraint_simulation_view`) — 지금 화면과 두 벌 견주기.

- **글**: 화면 파일(`app_pages/constraint_simulation.py` — import 하면 화면을 그림)의 상수 · 위젯
  글을 AST 로 떼어 새 서버 글 모듈(`api.constraint_simulation_text`)과 견준다.
- **조건 여럿**: 지문 도구(`scripts/fp_screens.py`)는 새 세션 첫 화면 하나만 뜬다. 입력
  묶기(화면 파일 안 `:938-961`)를 옮긴 위험은 기본값 밖 조건에서 드러나므로, 같은 합성 DB
  사본 · 같은 「오늘」 로 지금 화면(AppTest — 세션 칸을 미리 심음)과 새 서버(같은 조건을
  질의로)를 견준다. 견주는 덩이 · 꼴은 지문 등록표(`scripts/fp_registry.json`)와 지문 도구
  함수(`fp_core` · `fp_api`) 그대로다.
- 합성 표본(`FP_SIM_DB` · `FP_EQ_DB` — 지문 도구와 같은 환경 값)이 없으면 조건 견주기는 건너뛴다.
"""

from __future__ import annotations

import ast
import datetime as real_dt
import os
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

from capa_simulation.api import constraint_simulation_text as text
from capa_simulation.api import constraint_simulation_view as view

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PAGE = PROJECT_ROOT / "app_pages" / "constraint_simulation.py"
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

TODAY = real_dt.date(2026, 11, 2)
PROCESS = "Wafer Incoming Inspection"  # 표시명 「WF 입고검사」 — 합성 표본의 첫 공정


def _page_constants() -> dict[str, Any]:
    tree = ast.parse(PAGE.read_text(encoding="utf-8"))
    found: dict[str, Any] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            try:
                found[node.targets[0].id] = ast.literal_eval(node.value)
            except ValueError:
                continue
    return found


def test_card_text_is_the_page_text() -> None:
    constants = _page_constants()
    for name in (
        "CARD_LABEL",
        "NO_PRODUCT_MARK",
        "HELD_LABEL",
        "HELD_HELP",
        "HELD_IDLE_PLACEHOLDER",
        "HELD_IDLE_HELP",
        "OWNED_LABEL",
        "OWNED_HELP",
        "NEW_UNITS_HELP",
        "NEW_SINCE_HELP",
        "PROPORTIONAL_LABEL",
        "PROPORTIONAL_HELP",
    ):
        assert getattr(text, name) == constants[name], name
    source = " ".join(PAGE.read_text(encoding="utf-8").split())
    flat = source.replace('" "', "")
    for phrase in (
        text.PRODUCT_HELP,
        text.TARGET_HELP,
        text.GENERAL_HELP,
        text.MODIFY_HELP,
        text.PERIOD_MOVED,
        "제약 시작",
        "제약 끝",
        "신규 기준일",
        "신규 설비는 개조 없이",
        "개조 필요",
    ):
        assert phrase in flat, phrase


def test_settle_period_follows_the_state_rules() -> None:
    months = [202611, 202612, 202701, 202702]
    assert view.settle_period(months, default_start=202612, start=None, end=None) == (
        202612,
        202702,
        False,
        False,
    )
    # 고친 값 — 보이는 달 밖이면 가장 가까운 달 · 옮김 표지
    assert view.settle_period(months, default_start=202612, start=202605, end=202701) == (
        202611,
        202701,
        True,
        True,
    )
    # 시작이 끝보다 뒤면 끝을 시작으로
    assert view.settle_period(months, default_start=202611, start=202702, end=202612)[:2] == (
        202702,
        202702,
    )


def test_half_up_rounds_like_the_number_field() -> None:
    assert view.half_up(109.5) == 110
    assert view.half_up(108.5) == 109
    assert view.half_up(108.49) == 108


def test_bad_query_is_refused() -> None:
    from starlette.datastructures import QueryParams

    with pytest.raises(view.RequestError):
        view.parse(QueryParams("start=2026-13"))
    with pytest.raises(view.RequestError):
        view.parse(QueryParams("modify=maybe"))
    asked = view.parse(QueryParams("held=A&held=B&held=A&general=home&month=202701"))
    assert asked.held == ("A", "B")
    assert asked.general_home is True
    assert asked.month == 202701


# --------------------------------------------------------------------------- 조건 여럿 견주기
CASES: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {
    # (지금 화면 세션 칸, 새 서버 질의)
    "개조 끔 · 비중 끔": (
        {"constraint_sim_modify": False, "constraint_sim_proportional": False},
        {"modify": "0", "proportional": "0"},
    ),
    "보유 호기 · 사라진 호기 · 목록 밖 보유": (
        {
            "constraint_sim_held_units": {PROCESS: ["DEMO-WII-002", "DEMO-WII-011", "DEMO-GONE-9"]},
            "constraint_sim_owned_units": 1,
        },
        {"held": ["DEMO-WII-002", "DEMO-WII-011", "DEMO-GONE-9"], "owned": "1"},
    ),
    "신규 켬 · 기준 105 · 제약 140 · 개조 45일": (
        {
            "constraint_sim_new_units": True,
            "constraint_sim_general": 105.0,
            "constraint_sim_target": 140,
            "constraint_sim_mod_days": 45,
        },
        {"new_units": "1", "general": "105", "target": "140", "mod_days": "45"},
    ),
    "다른 공정 · HOME 기준 단추": (
        {"constraint_sim_process": "TC Bonding", "constraint_sim_general": None},
        {"process": "TC Bonding", "general": "home"},
    ),
    "누른 달 · 모자란 달이 있는 공정": (
        {
            "constraint_sim_process": "Post Mold Cure",
            "constraint_sim_month": 202705,
            "constraint_sim_month_picked": True,
        },
        {"process": "Post Mold Cure", "month": "202705"},
    ),
    "설비 일정 없음(빈 상태 회색 줄)": (
        {"constraint_sim_process": "Tape Pocket Inspection"},
        {"process": "Tape Pocket Inspection"},
    ),
    "설비 일정 없음(Cut-off 미기재 마크)": (
        {"constraint_sim_process": "Shipping Inspection"},
        {"process": "Shipping Inspection"},
    ),
    "고친 기간 · 부품 제품": (
        {
            "constraint_sim_period_edited": True,
            "constraint_sim_period_start": 202701,
            "constraint_sim_period_end": 202712,
            "constraint_sim_product": "DEMO-H12A (DEMO_CUSTOM_A)",
        },
        {"start": "202701", "end": "202712", "product": "DEMO-H12A (DEMO_CUSTOM_A)"},
    ),
}


@pytest.fixture(scope="module")
def sample() -> tuple[Path, Path]:
    sim, eq = os.environ.get("FP_SIM_DB"), os.environ.get("FP_EQ_DB")
    if not sim or not eq:
        pytest.skip("합성 표본(FP_SIM_DB · FP_EQ_DB)이 없다 — 조건 견주기는 지문 도구와 함께 돈다")
    return Path(sim), Path(eq)


@pytest.mark.parametrize("case", list(CASES))
def test_conditions_match_the_page(
    case: str, sample: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import fp_api
    import fp_core
    import fp_registry
    import fp_today
    import streamlit as st
    import test_fp_screen_capture as capture
    from starlette.datastructures import QueryParams
    from streamlit.testing.v1 import AppTest

    import capa_simulation.settings as settings
    from capa_simulation.api import calc_entry

    sim, eq = tmp_path / "sim.duckdb", tmp_path / "eq.duckdb"
    shutil.copy2(sample[0], sim)
    shutil.copy2(sample[1], eq)
    monkeypatch.setattr(settings, "DUCKDB_PATH", sim)
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", eq)
    st.cache_data.clear()
    st.cache_resource.clear()
    calc_entry.forget_rechecks()
    capture.stub_unregistered_components(monkeypatch)
    capture.install_recorders(monkeypatch)
    state, query = CASES[case]
    registry = fp_registry.load()
    specs = registry.screen(view.VIEW).blocks
    restore = fp_today.freeze(TODAY)
    try:
        capture.RECORD.clear()
        app = AppTest.from_file(str(capture.APP), default_timeout=600)
        for key, value in state.items():
            app.session_state[key] = value
        app.switch_page("app_pages/constraint_simulation.py").run()
        assert not app.exception, [item.message for item in app.exception]
        found = capture.leaves(app)
        left = {spec.id: capture.resolve(spec, app, found, True) for spec in specs}
        params = QueryParams(
            [
                (name, item)
                for name, value in query.items()
                for item in (value if isinstance(value, list) else [value])
            ]
        )
        source = calc_entry.open_source(str(sim.resolve()), calc_entry.parse_source(None))
        selected = calc_entry.selected_period(source, None, None)
        built = view.compute_view(source, selected, view.parse(params), theme="light")
        right = {
            spec.id: fp_api.block_from_payload(spec, built.blocks[spec.id], keep=True)
            for spec in specs
            if spec.id in built.blocks
        }
    finally:
        restore()
    assert {key for key, value in left.items() if value is not None} == set(right)
    head = {"header": {}}
    findings = fp_core.compare(
        {**head, "blocks": {key: value for key, value in left.items() if value is not None}},
        {**head, "blocks": right},
        show_values=True,
    )
    if findings and os.environ.get("CS_DEBUG"):
        import json

        for key in sorted(right):
            print(key, json.dumps(left[key].get("values"), ensure_ascii=False))
            print(key, json.dumps(right[key].get("values"), ensure_ascii=False))
    assert not [item.line() for item in findings], [item.line() for item in findings]
