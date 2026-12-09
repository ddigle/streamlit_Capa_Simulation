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
import dataclasses
import datetime as real_dt
import json
import os
import shutil
import sys
from collections.abc import Mapping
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


SCHEDULE = "constraint_sim_mode"
CASES.update(
    {
        "개조 일정 — 기본": ({SCHEDULE: "schedule"}, {"mode": "schedule"}),
        "개조 일정 — 기한 · 가장 고르게 · 상한 2 · 여유 2.5 · 6대": (
            {
                SCHEDULE: "schedule",
                "constraint_sim_sched_deadline": 202706,
                "constraint_sim_sched_objective": "even",
                "constraint_sim_sched_concurrent": 2,
                "constraint_sim_sched_margin": 2.5,
                "constraint_sim_sched_units": 6,
            },
            {
                "mode": "schedule",
                "s_deadline": "202706",
                "s_objective": "even",
                "s_concurrent": "2",
                "s_margin": "2.5",
                "s_units": "6",
            },
        ),
        "개조 일정 — 달 맞춤 · 시작 달 · 다른 공정 · 기준 105": (
            {
                SCHEDULE: "schedule",
                "constraint_sim_sched_aligned": True,
                "constraint_sim_sched_start": 202702,
                "constraint_sim_process": "Post Mold Cure",
                "constraint_sim_general": 105.0,
            },
            {
                "mode": "schedule",
                "s_aligned": "1",
                "s_start": "202702",
                "process": "Post Mold Cure",
                "general": "105",
            },
        ),
        "개조 일정 — 못 맞춤(16대 · 기한 27.01)": (
            {
                SCHEDULE: "schedule",
                "constraint_sim_sched_units": 16,
                "constraint_sim_sched_deadline": 202701,
            },
            {"mode": "schedule", "s_units": "16", "s_deadline": "202701"},
        ),
        "개조 일정 — 가용보다 많은 대수(계산 오류)": (
            {
                SCHEDULE: "schedule",
                "constraint_sim_sched_units": 40,
                "constraint_sim_sched_deadline": 202703,
            },
            {"mode": "schedule", "s_units": "40", "s_deadline": "202703"},
        ),
        "개조 일정 — 설비 일정 없음": (
            {SCHEDULE: "schedule", "constraint_sim_process": "Shipping Inspection"},
            {"mode": "schedule", "process": "Shipping Inspection"},
        ),
    }
)


@pytest.fixture(scope="module")
def sample() -> tuple[Path, Path]:
    sim, eq = os.environ.get("FP_SIM_DB"), os.environ.get("FP_EQ_DB")
    if not sim or not eq:
        pytest.skip("합성 표본(FP_SIM_DB · FP_EQ_DB)이 없다 — 조건 견주기는 지문 도구와 함께 돈다")
    return Path(sim), Path(eq)


def _broken(message: str) -> Any:
    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError(message)

    return broken


def _patch_entry(monkeypatch: pytest.MonkeyPatch) -> None:
    from capa_simulation.services import simulation_cache

    monkeypatch.setattr(
        simulation_cache, "get_scenario_securement_rate", _broken("시험용 진입 오류")
    )


def _patch_stopped(monkeypatch: pytest.MonkeyPatch) -> None:
    from capa_simulation.services import simulation_cache

    _patch_entry(monkeypatch)
    monkeypatch.setattr(simulation_cache, "check_scenario_capacity", _broken("시험용 계산 멈춤"))


def _patch_product(monkeypatch: pytest.MonkeyPatch) -> None:
    from capa_simulation.services import simulation_cache

    monkeypatch.setattr(
        simulation_cache,
        "get_process_product_demand",
        _broken("시험 — 제품별 소요 표를 만들지 못했습니다"),
    )


def _patch_sum(monkeypatch: pytest.MonkeyPatch) -> None:
    from capa_simulation.services import simulation_cache

    original = simulation_cache.get_process_product_demand

    def tampered(*args: Any, **kwargs: Any) -> Any:
        table = original(*args, **kwargs).copy()
        month = next(column for column in table.columns if str(column).isdigit())
        table.loc[table.index[0], month] = float(table.loc[table.index[0], month]) + 1.0
        return table

    monkeypatch.setattr(simulation_cache, "get_process_product_demand", tampered)


def _patch_timeline(monkeypatch: pytest.MonkeyPatch) -> None:
    from capa_simulation.services import simulation_cache

    monkeypatch.setattr(
        simulation_cache, "build_process_equipment_timeline", _broken("설비 마스터 계약 위반(시험)")
    )


SCENES: dict[str, tuple[Any, dict[str, Any], dict[str, Any]]] = {
    # (흉내, 지금 화면 세션 칸, 새 서버 질의) — 지금 화면 시험이 쓰는 흉내와 같은 자리를 바꾼다.
    "진입 오류(확보율 단계 — 적용 표지 남음)": (_patch_entry, {}, {}),
    "계산 멈춤(대당 Capa · 소요대수)": (_patch_stopped, {}, {}),
    "제품별 소요 오류": (_patch_product, {}, {}),
    "계산 오류(제품별 소요 합 어긋남)": (_patch_sum, {}, {}),
    "설비 일정 계산 오류(신규 켬)": (
        _patch_timeline,
        {"constraint_sim_new_units": True},
        {"new_units": "1"},
    ),
}


def _compare(
    state: dict[str, Any],
    query: dict[str, Any],
    sample: tuple[Path, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    patch: Any = None,
    *,
    only: frozenset[str] | None = None,
) -> Any:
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
    from capa_simulation.api.app import API_PREFIX, envelope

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
    if patch is not None:
        patch(monkeypatch)
    registry = fp_registry.load()
    # 한 판(세션 칸 · 질의 한 벌)을 견준다 — 세션 판 덩이(개조 일정 지문 판 schedule.* — 경로가 다른
    # 창구)는
    # 지문 도구 몫이고, 이 견주기는 같은 덩이 id(모드는 세션 칸 · 질의로)로 두 모드를 본다.
    specs = [spec for spec in registry.screen(view.VIEW).blocks if not spec.apptest.get("session")]
    if only is not None:
        # 덩이 몇 개만 견주는 판(머리 줄 — 아래 STOP_HEADERS).
        specs = [spec for spec in specs if spec.id in only]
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
        # 새 서버 쪽은 지문 회차와 같은 길(`fp_api.capture`)로 짓는다 — 창구 봉투(`envelope` —
        # 선 위 JSON 꼴) 그대로를 받아 등록표 `api` 칸(`block` · `pick` · `fields` · `picks` ·
        # `or_block` · `absent_when`)대로 덩이를 다듬는다. 등록표는 이 판의 덩이만 실은 것(같은 줄
        # 그대로)이다.
        wire: Mapping[str, Any] = json.loads(
            bytes(envelope({"blocks": built.blocks, "meta": {"resolved": built.resolved}}).body)
        )
        asked: list[tuple[str, dict[str, str]]] = []

        def fetch(path: str, extra: Mapping[str, str]) -> Mapping[str, Any]:
            asked.append((path, dict(extra)))
            return wire

        screen = dataclasses.replace(registry.screen(view.VIEW), blocks=tuple(specs))
        one = dataclasses.replace(registry, screens=(screen,))
        done = fp_api.capture(one, fetch, {}, keep=True)
        right = done.blocks
    finally:
        restore()
    # 이 판의 덩이는 모두 한 창구(`/api/v1/views/constraint-simulation`)에서 덧 질의 없이 온다.
    assert asked == [(f"{API_PREFIX}{view.PATH}", {})], asked
    assert not done.unavailable, done.unavailable
    assert {key for key, value in left.items() if value is not None} == set(right)
    head: dict[str, Any] = {"header": {}}
    findings = fp_core.compare(
        {**head, "blocks": {key: value for key, value in left.items() if value is not None}},
        {**head, "blocks": right},
        show_values=True,
    )
    assert not [item.line() for item in findings], [item.line() for item in findings]
    return built


def _card(built: Any) -> str:
    return " ".join(built.blocks[f"{view.VIEW}/card"]["items"])


def _kpis(built: Any) -> list[str]:
    return [item["value"] for item in built.blocks.get(f"{view.VIEW}/kpis", {}).get("items", [])]


# 조건마다 그 조건이 두 길 모두에 실제로 걸렸다는 표지 — 아무 길에도 닿지 않아 같아지는 일을 막는다.
MARKS: dict[str, Any] = {
    "개조 끔 · 비중 끔": lambda b: _kpis(b)[-1] == "—" and b.resolved["proportional"] is False,
    "보유 호기 · 사라진 호기 · 목록 밖 보유": lambda b: (
        "뺐습니다" in _card(b) and "고른 호기 2대" in _card(b)
    ),
    "신규 켬 · 기준 105 · 제약 140 · 개조 45일": lambda b: (
        "기여" in _card(b) and b.blocks[f"{view.VIEW}/card"]["target"]["value"] == 140
    ),
    "다른 공정 · HOME 기준 단추": lambda b: b.resolved["process"] == "TC Bonding",
    "누른 달 · 모자란 달이 있는 공정": lambda b: (
        b.resolved["month"] == 202705
        and b.resolved["month_picked"] is True
        and f"{view.VIEW}/short" in b.blocks
    ),
    "설비 일정 없음(빈 상태 회색 줄)": lambda b: f"{view.VIEW}/empty" in b.blocks,
    "설비 일정 없음(Cut-off 미기재 마크)": lambda b: f"{view.VIEW}/error" in b.blocks,
    "고친 기간 · 부품 제품": lambda b: (
        (b.resolved["start"], b.resolved["end"]) == (202701, 202712)
        and b.resolved["product"] == "DEMO-H12A (DEMO_CUSTOM_A)"
    ),
    "개조 일정 — 기본": lambda b: f"{view.VIEW}/schedule.list" in b.blocks,
    "개조 일정 — 기한 · 가장 고르게 · 상한 2 · 여유 2.5 · 6대": lambda b: (
        b.resolved["s_deadline"] == 202706 and b.resolved["s_objective"] == "even"
    ),
    "개조 일정 — 달 맞춤 · 시작 달 · 다른 공정 · 기준 105": lambda b: (
        b.resolved["s_start"] == 202702 and b.resolved["process"] == "Post Mold Cure"
    ),
    "개조 일정 — 못 맞춤(16대 · 기한 27.01)": lambda b: (
        f"{view.VIEW}/schedule.shortfall" in b.blocks
    ),
    "개조 일정 — 가용보다 많은 대수(계산 오류)": lambda b: (
        "개조 일정을 찾지 못했습니다" in b.blocks[f"{view.VIEW}/error"]["message"]
    ),
    "개조 일정 — 설비 일정 없음": lambda b: (
        f"{view.VIEW}/error" in b.blocks and b.resolved["mode"] == "schedule"
    ),
}


@pytest.mark.parametrize("case", list(CASES))
def test_conditions_match_the_page(
    case: str, sample: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    state, query = CASES[case]
    built = _compare(state, query, sample, tmp_path, monkeypatch)
    assert MARKS[case](built), (case, built.resolved)


@pytest.mark.parametrize("scene", list(SCENES))
def test_stop_scenes_match_the_page(
    scene: str, sample: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """멈추는 갈래 — 지금 화면 시험과 같은 흉내(계산 칸 함수를 바꿈)를 두 길에 함께 건다. 새 서버도
    그 이름을 부를 때 모듈에서 찾는다."""
    patch, state, query = SCENES[scene]
    built = _compare(state, query, sample, tmp_path, monkeypatch, patch)
    assert f"{view.VIEW}/error" in built.blocks, scene


# 멈춘 갈래 머리 줄(`constraint_simulation/header` — 지금 render_header 자리) — 설비 일정 갈래는
# 공정 · 파란 배지, 제품 갈래 · 계산 오류는 배지 없이 공정(· 제품). 공정 · 제품 이름은 지금처럼
# `literal_markdown` 으로 막은 글이다(제품 「DEMO-H12A (DEMO_CUSTOM_A)」 처럼 구두점이 든 이름).
STOP_HEADERS: dict[str, tuple[Any, dict[str, Any], dict[str, Any], str | None]] = {
    **{scene: (*SCENES[scene], "blue-badge" if "설비 일정" in scene else None) for scene in SCENES},
    **{
        case: (None, *CASES[case], "blue-badge")
        for case in ("설비 일정 없음(빈 상태 회색 줄)", "설비 일정 없음(Cut-off 미기재 마크)")
    },
    "개조 일정 — 가용보다 많은 대수(계산 오류)": (
        None,
        *CASES["개조 일정 — 가용보다 많은 대수(계산 오류)"],
        None,
    ),
    "개조 일정 — 설비 일정 없음": (None, *CASES["개조 일정 — 설비 일정 없음"], "blue-badge"),
}


@pytest.mark.parametrize("scene", list(STOP_HEADERS))
def test_the_stopped_header_line_is_the_page_line(
    scene: str, sample: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """멈춘 갈래마다 머리 줄 덩이가 두 길에 함께 서거나 함께 없고, 서면 글 · 배지 꼴이 같다."""
    patch, state, query, badge = STOP_HEADERS[scene]
    name = f"{view.VIEW}/header"
    built = _compare(state, query, sample, tmp_path, monkeypatch, patch, only=frozenset({name}))
    header = built.blocks.get(name)
    if badge is None:
        assert header is None or header["badge"] is None, scene
    else:
        assert header is not None and f":{badge}[" in header["items"][0], scene


# --------------------------------------------------------------------------- 주소 넘겨받기(CS-02 ·
# CS-03) · 개조 일정 지문 판
@pytest.fixture(scope="module")
def seeded_host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """빈 저장소 — 첫 계산 요청이 내장 시드를 공식버전으로 세운다(운영 서버 아님)."""
    from capa_simulation import settings
    from capa_simulation.api import calc_entry
    from capa_simulation.api.host import create_host
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("constraintdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _view(
    app: Any, query: str, path: str = "/api/v1/views/constraint-simulation"
) -> dict[str, Any]:
    import json

    from asgi_driver import http

    response = http(app, "GET", f"{path}?{query}")
    assert response.status == 200, response.body
    data: dict[str, Any] = json.loads(response.body)["data"]
    return data


def test_an_unknown_handed_process_warns_once_and_opens_the_default(seeded_host: Any) -> None:
    """넘겨받은 공정이 선택지에 없으면 처음 열 때와 같은 기본 공정을 열고, 이 방문 한 번의 사건
    알림(CS-02 —
    지금 missing_handover_text)을 낸다. 같은 방문 표지로 다시 받아도 알림 id 가 같아 알림창에 한
    번이다."""
    from urllib.parse import quote

    query = f"process={quote('없는_공정')}&handed=v1"
    first = _view(seeded_host, query)
    notes = [
        note
        for note in first["blocks"]["constraint_simulation/alerts"]["items"]
        if note["code"] == "CS-02"
    ]
    assert len(notes) == 1
    assert "넘겨받은 공정 「없는_공정」" in notes[0]["full"] and "엽니다" in notes[0]["full"]
    assert first["meta"]["resolved"]["process"] != "없는_공정"
    again = _view(seeded_host, query)
    (repeat,) = [
        note
        for note in again["blocks"]["constraint_simulation/alerts"]["items"]
        if note["code"] == "CS-02"
    ]
    assert repeat["id"] == notes[0]["id"]
    # 다른 방문은 다른 알림 · 넘겨받지 않은(사이드바로 연) 회차는 알림이 없다.
    other = _view(seeded_host, f"process={quote('없는_공정')}&handed=v2")
    assert [
        n["id"]
        for n in other["blocks"]["constraint_simulation/alerts"]["items"]
        if n["code"] == "CS-02"
    ] != [notes[0]["id"]]
    plain = _view(seeded_host, f"process={quote('없는_공정')}")
    assert not [
        n for n in plain["blocks"]["constraint_simulation/alerts"]["items"] if n["code"] == "CS-02"
    ]


def test_a_locked_arrival_names_the_session_equipment_only_off_the_official_pair(
    seeded_host: Any,
) -> None:
    """CS-03 — HOME 칸으로 연 상세(설비 공식 고정)에서 넘어온 그 방문이고 세션 설비 시나리오가 공식
    발행 쌍이
    아닐 때만 선다. 글은 지금 화면 파일(report_locked_arrival)과 같다."""
    from types import SimpleNamespace

    source = PAGE.read_text(encoding="utf-8")
    assert 'f"설비는 세션의 「{label}」 기준 — 공정 Capa 상세는 공식 고정"' in source
    assert (
        text.locked_arrival_short("셋업 실무 r1")
        == "설비는 세션의 「셋업 실무 r1」 기준 — 공정 Capa 상세는 공식 고정"
    )
    full = text.locked_arrival_full("셋업 실무 r1")
    assert full.startswith(
        "설비는 세션의 「셋업 실무 r1」 기준입니다 — 공정 Capa 상세는 HOME 칸에서 열어 설비가 "
    )
    assert '"공식 고정이었습니다. 이 화면은 늘 사이드바 설비 시나리오로 계산합니다."' in source
    official = SimpleNamespace(is_official_pair=True)
    assert view._locked_arrival_label(view.Asked(locked=True), official) is None
    assert (
        view._locked_arrival_label(
            view.Asked(locked=False), SimpleNamespace(is_official_pair=False)
        )
        is None
    )
    # 기본 세션(공식 발행 쌍)으로 넘어온 방문은 「해소」 다.
    data = _view(seeded_host, "locked=1&handed=v1")
    (note,) = [
        n for n in data["blocks"]["constraint_simulation/alerts"]["items"] if n["code"] == "CS-03"
    ]
    assert note["active"] is False


def test_the_schedule_fingerprint_road_serves_the_schedule_mode(seeded_host: Any) -> None:
    """지문 판 경로 `/schedule` 은 질의 `mode=schedule` 과 같은 묶음이다(등록표가 덩이를 경로로
    가른다)."""
    by_query = _view(seeded_host, "mode=schedule&theme=light")
    by_path = _view(
        seeded_host, "mode=constraint&theme=light", "/api/v1/views/constraint-simulation/schedule"
    )
    assert set(by_query["blocks"]) == set(by_path["blocks"])
    assert by_path["meta"]["resolved"] == by_query["meta"]["resolved"]


def test_both_modes_raise_the_upeh_assumption_as_one_state_alert(seeded_host: Any) -> None:
    """UPEH 가정을 켠 세션(브라우저가 앱 전체 값 upeh 를 실음)이면 두 모드가 같은 상태 알림 CS-06
    하나를 낸다 — 끄면 해소
    (지금 test_both_modes_raise_the_upeh_assumption_they_do_not_apply_as_a_state_alert)."""

    def cs06(query: str) -> dict[str, Any]:
        data = _view(seeded_host, query)
        note: dict[str, Any]
        (note,) = [
            n
            for n in data["blocks"]["constraint_simulation/alerts"]["items"]
            if n["code"] == "CS-06"
        ]
        return note

    on = cs06("upeh=120")
    schedule = cs06("upeh=120&mode=schedule")
    assert on["active"] is True and schedule["active"] is True
    assert (on["fp"], on["scope"]) == (schedule["fp"], schedule["scope"])
    assert cs06("")["active"] is False


# 고를 수 있는 범위 끝까지 고른 조회기간 — 원천 달 범위가 그보다 좁으면 유효 기간이 고른 값과
# 갈려 「✓ 적용 · 유효 기간」 이 어느 기간을 싣는지 보인다.
WIDEST = "theme=light&from=200001&to=209912"


def _period_row(seeded_host: Any, *, stopped: bool = True) -> tuple[dict[str, str], str]:
    """조회기간 줄의 (표지, 고른 기간 「시작–끝」)."""
    data = _view(seeded_host, WIDEST)
    # 공통 진입이 멈춘 회차만 공정 칸이 잠기고(멈춤 글) 공정을 되받지 않는다.
    assert ("process" not in data["meta"]["resolved"]) is stopped, data["meta"]["resolved"]
    rows = data["blocks"]["constraint_simulation/conditions"]["rows"]
    (period,) = [row for row in rows if row["slug"] == "period"]
    status: dict[str, str] = period["status"]
    return status, str(period["value"]).replace(" → ", "–")


def test_entry_stops_mark_the_period_row_by_where_they_stopped(
    seeded_host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """공통 진입이 멈춘 자리마다 조회기간 줄 표지가 갈린다(`static_capa_view.blocks` 와 같은 가름) —
    판정 기준 앞이면 고른 값 「선택」, 원천 달 범위를 못 읽거나 고른 기간과 겹치지 않으면 「데이터
    없음」, 유효 기간을 정한 뒤 확보율에서 멈추면 「✓ 적용 · 유효 기간」, 대당 Capa · 소요대수
    계산이 멈췄으면 「계산 멈춤」. 합성 표본 없이 도는 판(조건 견주기는 표본이 있을 때만 돈다)."""
    from capa_simulation.persistence import cache
    from capa_simulation.services import month_filter, simulation_cache

    passed, selected = _period_row(seeded_host, stopped=False)
    assert passed["icon"] == "check_circle" and passed["text"].startswith("적용 · ")
    assert passed["text"] != f"적용 · {selected}", "유효 기간이 고른 값과 같아 가름이 안 보인다"
    with monkeypatch.context() as patch:
        patch.setattr(cache, "load_global_securement_threshold", _broken("시험 — 판정 기준"))
        assert _period_row(seeded_host) == ({"text": f"선택 · {selected}"}, selected)
    with monkeypatch.context() as patch:
        patch.setattr(month_filter, "available_month_range", _broken("시험 — 원천 달 범위"))
        assert _period_row(seeded_host)[0] == {"icon": "block", "text": "데이터 없음"}
    with monkeypatch.context() as patch:
        # 원천 달 범위가 고를 수 있는 범위보다 앞 — 고른 기간과 겹치는 달이 없다.
        patch.setattr(month_filter, "available_month_range", lambda *_args: (190001, 190012))
        assert _period_row(seeded_host)[0] == {"icon": "block", "text": "데이터 없음"}
    with monkeypatch.context() as patch:
        patch.setattr(simulation_cache, "get_scenario_securement_rate", _broken("시험 — 확보율"))
        assert _period_row(seeded_host)[0] == passed
        patch.setattr(simulation_cache, "check_scenario_capacity", _broken("시험 — 계산 멈춤"))
        assert _period_row(seeded_host)[0] == {"icon": "block", "text": "계산 멈춤"}
    # 흉내를 걷으면 같은 호스트가 다시 진입을 넘는다(멈춘 자리 기록이 요청 밖에 남지 않음).
    assert _period_row(seeded_host, stopped=False)[0] == passed


def test_a_locked_arrival_off_the_official_pair_raises_cs03_with_the_page_text(
    sample: tuple[Path, Path], tmp_path: Path
) -> None:
    """설비는 화면이 고른 쌍(머리 X-Capa-Eq · 내려받기 질의 eq_pair)을 따른다 — 공식 발행 쌍에
    고정되지 않는다. HOME
    칸으로 연 상세(공식 고정)에서 넘어온 방문(locked)이고 고른 쌍이 공식이 아니면 CS-03 이 그 글로
    선다."""
    import json
    from urllib.parse import quote

    from asgi_driver import http

    from capa_simulation import settings
    from capa_simulation.api import calc_entry
    from capa_simulation.api.host import create_host
    from capa_simulation.persistence.equipment_cache import get_equipment_repository

    data = tmp_path / "db"
    data.mkdir()
    for source in sample:
        shutil.copy(source, data / source.name)
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    try:
        app = create_host(tmp_path / "www", data_dir=data)
        equipment = str(next(data.glob("equipment*.duckdb")).resolve())
        listed = get_equipment_repository(equipment).list_equipment_scenarios()
        official = listed[0].equipment_scenario_id
        other = next(item for item in listed if item.equipment_scenario_id != official)

        def ask(query: str) -> tuple[str, dict[str, Any]]:
            response = http(app, "GET", f"/api/v1/views/constraint-simulation?{query}")
            body = json.loads(response.body)["data"]["blocks"]
            rows = body["constraint_simulation/conditions"]["rows"]
            value = next(row["value"] for row in rows if row["slug"] == "equipment_scenario")
            (note,) = [
                n for n in body["constraint_simulation/alerts"]["items"] if n["code"] == "CS-03"
            ]
            return value, note

        value, note = ask(
            f"theme=light&eq_pair={quote(other.equipment_scenario_id)}:&locked=1&handed=v1"
        )
        assert value.startswith(other.scenario_name)
        assert note["active"] is True
        assert note["short"].startswith(f"설비는 세션의 「{other.scenario_name}")
        # 같은 쌍이어도 넘어온 방문이 아니면(사이드바로 연 회차) 해소다.
        assert (
            ask(f"theme=light&eq_pair={quote(other.equipment_scenario_id)}:")[1]["active"] is False
        )
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
        calc_entry.forget_rechecks()
