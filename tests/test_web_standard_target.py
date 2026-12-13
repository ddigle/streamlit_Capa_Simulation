# Purpose: 새 서버 표준 목표 창구가 지금 화면과 같은 글 · 규칙 · 저장으로 덩이를 내고 쓰는지 지킨다.

"""새 서버 표준 목표 창구(`api.standard_target_view`).

- 화면 쪽 글 · 규칙(로직 분석 식 세 줄 · 조회일 맞춤 · 제외 행 풍선 · 위젯 이름표)은 화면 파일
  (`app_pages/standard_target_capa.py` — import 하면 화면을 그림)에서 함수 · 상수 · 글을 떼어 와
  견준다(두 벌의 그물 — static_capa 와 같은 결).
- 창구는 내장 시드로 첫 공식버전을 스스로 세운 빈 저장소에서 끝까지 부른다 — 빈 가용설비의 빈 결과
  한 줄 → 붙여넣기 저장(지금 저장소 함수) → 표 · CSV → 같은 열쇠 두 번 = 한 번 쓰기 → 비우기.
- 쓰기는 등급(`target.availability`)을 서버가 먼저 본다 — 열람이면 403 이고 쓰지 않는다.
- 계산 · 쓰기 창구는 Streamlit 세션 칸에 닿지 않는다(D5).
"""

from __future__ import annotations

import ast
import csv
import io
import json
import sys
from collections.abc import Callable
from datetime import date
from decimal import Decimal, InvalidOperation
from math import isfinite
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from urllib.parse import quote

import pandas as pd
import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry
from capa_simulation.api import standard_target_view as view
from capa_simulation.api.host import create_host

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PAGE = PROJECT_ROOT / "app_pages" / "standard_target_capa.py"
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))


def _page_tree() -> ast.Module:
    return ast.parse(PAGE.read_text(encoding="utf-8"))


def _page_literals() -> dict[str, Any]:
    """화면 파일의 맨 위 이름 = 글자값(글 · 수 · 사전 · 목록)."""
    out: dict[str, Any] = {}
    for node in _page_tree().body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            try:
                out[node.targets[0].id] = ast.literal_eval(node.value)
            except ValueError:
                continue
    return out


def _page_strings() -> set[str]:
    return {
        node.value
        for node in ast.walk(_page_tree())
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }


def _page_functions(*names: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    """화면 파일의 함수 몇을 떼어 실행할 이름 칸으로."""
    from collections.abc import Sequence

    from capa_simulation.components.formula_text import EQUALS, consistent_places

    nodes: list[ast.stmt] = [
        item
        for item in _page_tree().body
        if isinstance(item, ast.FunctionDef) and item.name in names
    ]
    assert {getattr(node, "name", "") for node in nodes} == set(names)
    namespace: dict[str, Any] = {
        "pd": pd,
        "Decimal": Decimal,
        "InvalidOperation": InvalidOperation,
        "isfinite": isfinite,
        "EQUALS": EQUALS,
        "consistent_places": consistent_places,
        "Sequence": Sequence,
        "date": date,
        **(extra or {}),
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(PAGE), "exec"), namespace)
    return namespace


# --------------------------------------------------------------------------- 화면 파일과 한 벌
def test_the_view_texts_are_the_page_texts() -> None:
    page = _page_literals()
    for name in (
        "DETAIL_LEVEL_LABELS",
        "OUTPUT_METRICS",
        "OUTPUT_METRIC_HELP",
        "CONTRIBUTION_TABLE_MAX_HEIGHT_PX",
        "CONTRIBUTION_TABLE_CONTENT_ROWS",
        "LOGIC_EMPTY",
        "AVAILABILITY_EMPTY",
        "MISSING_LIST_TITLE",
        "MISSING_PROCESS_HELP",
        "PASTE_OPENING",
        "CLEAR_OPENING",
        "CLEAR_CONFIRM_HELP",
        "CLEAR_LOCKED_HELP",
    ):
        assert getattr(view, name) == page[name], name
    assert list(view.AVAILABILITY_BASED_METRICS) and set(view.AVAILABILITY_BASED_METRICS) == {
        "일 표준 가능량",
        "가용대수",
    }
    keys = page["LOGIC_FILTER_KEYS"]
    assert [field for field, _label in view.LOGIC_FIELDS] == list(keys)
    strings = _page_strings()
    for text in (
        view.DATE_LABEL,
        view.FILTER_LABEL,
        view.FILTER_PLACEHOLDER,
        view.RESTORE_LABEL,
        view.DETAIL_LABEL,
        view.LEVEL_LABEL,
        view.PKG_LABEL,
        view.OUTPUT_LABEL,
        view.PASTE_LABEL,
        view.CLEAR_CONFIRM_LABEL,
        view.PASTE_TEXT_LABEL,
        view.PASTE_APPLY_LABEL,
        view.PASTE_EMPTY_TEXT,
        view.PASTE_SAVED_TEXT,
        view.CLEARED_TEXT,
        view.EXCEPTIONS_LABEL,
        view.CONTRIBUTION_CAPTION,
        view.LOGIC_HEADING,
        view.UPEH_EMPTY_MESSAGE,
        view.CARD_LABEL,
        f"#### {view.RESULT_HEADING}",
        f"#### {view.CONTRIBUTION_HEADING}",
        "Weeknum",
        "양산",
        "WF 속성",
    ):
        assert text in strings, text
    # 「입력 초기화」 는 지금 앱 이름 — 새 화면은 「입력 지우기」(보드 MB-RESET ③ 나 · react_words).
    assert "입력 초기화" in strings
    source = PAGE.read_text(encoding="utf-8")
    assert '"target.availability"' in source and view.PASTE_ACTION == "target.availability"
    assert "page_size=80" in source and view.PAGE_SIZE == 80


def _rows() -> list[dict[str, float]]:
    return [
        # 2026-10-26 E2E — 인수를 깎아 적으면 다시 셈한 결과가 어긋났다.
        {
            "원수요_부하량": 54698.63,
            "STEP_소요대수": 1.49386,
            "공정 유효 Capa": 54698.63 / 1.49386,
            "RUN_DAY": 31.0,
            "대당 일 Capa": 54698.63 / 1.49386 / 31.0,
            "가용대수": 40.0,
            "일 표준 가능량": 54698.63 / 1.49386 / 31.0 * 40.0,
        },
        # 여섯째 자리까지 더 적어도 맞출 수 없는 줄 — 「≈」.
        {
            "원수요_부하량": 100.0,
            "STEP_소요대수": 0.0000003,
            "공정 유효 Capa": 100.0 / 0.0000003,
            "RUN_DAY": 30.0,
            "대당 일 Capa": 100.0 / 0.0000003 / 30.0,
            "가용대수": float("nan"),
            "일 표준 가능량": float("nan"),
        },
        {
            "원수요_부하량": 9267.79,
            "STEP_소요대수": 34.226,
            "공정 유효 Capa": 270.78,
            "RUN_DAY": 30.0,
            "대당 일 Capa": 9.026,
            "가용대수": 49.0,
            "일 표준 가능량": 442.274,
        },
    ]


def test_the_logic_formula_is_the_page_formula() -> None:
    page = _page_functions(
        "_format_metric", "_operand_text", "_formula_line", "logic_formula_text", "_recomputed"
    )
    for row in _rows():
        series = pd.Series(row)
        assert view.logic_formula_text(series) == page["logic_formula_text"](series)
    approximate = view.logic_formula_text(pd.Series(_rows()[1])).splitlines()
    assert "≈" in approximate[1] and "100.00 ÷ 0.00 ≈" in approximate[1]
    exact = view.logic_formula_text(pd.Series(_rows()[0])).splitlines()
    assert " = " in exact[1].strip()[2:] and "≈" not in exact[1]
    for value, places in ((1234.5678, 2), (float("nan"), 2), (31.0, 1), ("x", 2)):
        assert view.format_metric(value, places) == page["_format_metric"](value, places)
    assert view.exception_process_help(1234) == "현재 조회범위 제외 행: 1,234"


def test_dates_are_fitted_like_the_page() -> None:
    """조회일 맞춤 — 지금 화면 `_fit_dates_to_period`(세션 곁 칸)와 같은 값 · 같은 알림 여부."""
    literals = _page_literals()
    for wanted, lower, upper in (
        ((date(2026, 11, 2), date(2027, 3, 31)), date(2026, 11, 1), date(2028, 12, 31)),
        ((date(2025, 1, 1), date(2025, 2, 1)), date(2026, 11, 1), date(2028, 12, 31)),
        ((date(2026, 1, 1), date(2029, 2, 1)), date(2026, 11, 1), date(2028, 12, 31)),
        ((date(2029, 1, 1), date(2029, 2, 1)), date(2026, 11, 1), date(2028, 12, 31)),
    ):
        session: dict[str, Any] = {}
        page = _page_functions(
            "_saved_day",
            "_fit_dates_to_period",
            extra={
                "st": SimpleNamespace(session_state=session),
                "START_DATE_KEY": "s",
                "END_DATE_KEY": "e",
                "DATES_BEFORE_FIT_KEY": literals["DATES_BEFORE_FIT_KEY"],
            },
        )
        session["s"], session["e"] = wanted
        told = page["_fit_dates_to_period"](wanted, lower, upper)
        fitted = view.fit_dates(wanted, lower, upper)
        page_pair = (session["s"], session["e"])
        if page_pair[0] > page_pair[1]:
            page_pair = (page_pair[0], page_pair[0])
        assert (fitted.start, fitted.end) == page_pair
        assert bool(fitted.notes and fitted.notes[0].startswith("조회일이")) == told
    reverse = view.fit_dates(
        (date(2027, 3, 1), date(2027, 1, 1)), date(2026, 1, 1), date(2028, 1, 1)
    )
    assert (reverse.start, reverse.end) == (date(2027, 3, 1), date(2027, 3, 1))
    assert reverse.notes == ("시작일이 종료일보다 늦어 종료일을 시작일에 맞췄습니다.",)


def test_params_refuse_malformed_values() -> None:
    with pytest.raises(view.ViewError):
        view.parse_params({"start": "2026-13-01"})
    with pytest.raises(view.ViewError):
        view.parse_params({"processes": "Mold"})
    with pytest.raises(view.ViewError):
        view.parse_params({"page": "-1"})
    params = view.parse_params({"processes": "[]", "detail": "0", "logic": '["26-W45", null]'})
    assert params.processes == () and params.detail is False and params.logic == ("26-W45", None)
    assert view.parse_params({}).processes is None


# --------------------------------------------------------------------------- 창구 끝-끝
@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """빈 저장소 — 첫 계산 요청이 내장 시드를 공식버전으로 세운다(운영 서버 아님)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("webdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    view.ONCE.forget()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()
    view.ONCE.forget()


BASE = "/api/v1/views/standard-target"


def _json(app: Any, target: str, method: str = "GET", body: Any = None) -> tuple[int, Any]:
    payload = b"" if body is None else json.dumps(body).encode()
    headers = {"content-type": "application/json"} if body is not None else None
    response = http(app, method, target, headers=headers, body=payload)
    return response.status, json.loads(response.body)


def _repository() -> Any:
    from capa_simulation.persistence.equipment_cache import get_equipment_repository

    return get_equipment_repository(str(settings.EQUIPMENT_DUCKDB_PATH.resolve()))


def _saved() -> pd.DataFrame:
    """지금 앱 저장소 함수로 다시 읽는다 — 새 서버가 쓴 것을 지금 화면이 읽는 길 그대로."""
    frame: pd.DataFrame = _repository().load_standard_target_availability()
    return frame


def test_the_route_walks_empty_paste_table_and_clear(host: Any) -> None:
    status, body = _json(host, BASE)
    assert status == 200
    data = body["data"]
    blocks, shown = data["blocks"], data["view"]
    assert blocks["standard_target_capa/title"] == {"items": ["표준 목표"]}
    assert blocks["standard_target_capa/card"]["items"][0] == "표준 목표 조건"
    assert [row["slug"] for row in blocks["standard_target_capa/conditions"]["rows"]] == [
        "scenario",
        "period",
    ]
    assert "standard_target_capa/exceptions" in blocks
    assert shown["output"]["options"] == ["일 표준 가능량", "대당 일 Capa", "가용대수", "로직 분석"]
    preset = shown["preset"]
    assert set(preset) == {
        "start",
        "end",
        "processes",
        "show_detail",
        "detail_level",
        "output_metric",
    }
    # 빈 가용설비 — 가용대수를 곱하는 표만 빈 결과 한 줄, 잠긴 「입력 초기화」 는 까닭 풍선.
    assert (
        shown["body"]
        == {
            "kind": "empty",
            "heading": f"주차별 {shown['output']['value']}",
            "line": view.AVAILABILITY_EMPTY,
        }
        or shown["output"]["value"] not in view.AVAILABILITY_BASED_METRICS
    )
    assert shown["actions"]["clear"] == {
        "label": "입력 지우기",
        "icon": "delete",
        "disabled": True,
        "help": view.CLEAR_LOCKED_HELP,
    }
    assert shown["texts"]["clear_title"] == "입력 지우기"
    status, unit = _json(host, f"{BASE}?metric={quote('대당 일 Capa')}")
    assert status == 200 and unit["data"]["view"]["body"]["kind"] == "weekly"
    dates = shown["dates"]
    query = f"?start={quote(dates['start'])}&end={quote(dates['end'])}"
    # 창 열기 — PA-01(서버 글) · 양식 이름
    status, form = _json(host, f"{BASE}/availability/form{query}")
    assert status == 200 and form["data"]["ok"] and form["data"]["note"]["code"] == "PA-01"
    assert form["data"]["note"]["full"] == view.PASTE_OPENING
    template = http(host, "GET", f"{BASE}/template.csv{query}")
    assert template.status == 200
    rows = list(csv.reader(io.StringIO(template.body.decode("utf-8-sig"))))
    header, first = rows[0], rows[1]
    assert first[-1] == ""  # 저장값이 없으면 빈칸
    pasted = "\n".join(["\t".join(header), "\t".join([*first[:-1], "3"])])
    # 빈 글은 쓰지 않고 FL-04
    status, refused = _json(host, f"{BASE}/availability{query}", "POST", {"text": " ", "key": "k0"})
    assert status == 422 and refused["data"]["note"]["code"] == "FL-04"
    assert refused["data"]["note"]["full"] == view.PASTE_EMPTY_TEXT
    # 모르는 공정은 지금 파서가 막는다(FL-04)
    status, unknown = _json(
        host,
        f"{BASE}/availability{query}",
        "POST",
        {"text": "\n".join(["\t".join(header), f"DEMO-없는-공정\t{first[1]}\t3"]), "key": "k1"},
    )
    assert status == 422 and unknown["data"]["ok"] is False and _saved().empty
    save = f"{BASE}/availability{query}"
    # 열쇠 없는 적용은 거르지 못하므로 쓰지 않는다(장부 `KEY_AND_TEXT` — 화면은 창마다 열쇠를
    # 싣는다).
    for keyless in ({"text": pasted}, {"text": pasted, "key": ""}):
        status, refused = _json(host, save, "POST", keyless)
        assert (status, refused["error"]) == (422, "key_missing") and _saved().empty
        assert refused["message"] == view.KEY_MISSING_TEXT
    status, saved = _json(host, save, "POST", {"text": pasted, "key": "k2"})
    assert status == 200 and saved["data"]["ok"] and saved["data"]["note"]["code"] == "FL-01"
    assert saved["data"]["note"]["full"] == view.PASTE_SAVED_TEXT
    frame = _saved()
    assert frame[["공정", "Weeknum"]].values.tolist() == [[first[0], first[1]]]
    assert float(frame["가용대수"].iloc[0]) == 3.0
    # 같은 열쇠 · 같은 글 = 한 번 쓰기(같은 답) — 그 사이 다른 값이 있어도 덮지 않는다.
    _repository().save_standard_target_availability(
        pd.DataFrame({"공정": [first[0]], "Weeknum": [first[1]], "가용대수": [9.0]})
    )
    from capa_simulation.persistence.equipment_cache import clear_standard_target_availability_cache

    clear_standard_target_availability_cache()
    status, again = _json(host, save, "POST", {"text": pasted, "key": "k2"})
    assert again["data"] == saved["data"]
    assert float(_saved()["가용대수"].iloc[0]) == 9.0
    # 양식은 누르는 순간의 저장값을 싣는다(그 사이 남이 저장한 9 대 — 옛 양식으로 덮지 않게).
    template = http(host, "GET", f"{BASE}/template.csv{query}")
    rows = list(csv.reader(io.StringIO(template.body.decode("utf-8-sig"))))
    assert rows[1][:2] == first[:2] and float(rows[1][-1]) == 9.0
    # 끊긴 첫 붙여넣기 뒤 같은 열쇠로 다른 표를 붙여 누른 적용은 새로 쓴다.
    other = "\n".join(["\t".join(header), "\t".join([*first[:-1], "5"])])
    status, fresh = _json(host, save, "POST", {"text": other, "key": "k2"})
    assert status == 200 and fresh["data"]["note"]["id"] != saved["data"]["note"]["id"]
    assert float(_saved()["가용대수"].iloc[0]) == 5.0
    # 표 · CSV — 저장값이 선다
    status, after = _json(host, f"{BASE}{query}")
    assert after["data"]["view"]["body"]["kind"] in ("weekly", "empty")
    assert after["data"]["view"]["actions"]["clear"]["disabled"] is False
    csv_response = http(host, "GET", f"{BASE}/weekly.csv{query}&metric={quote('대당 일 Capa')}")
    assert csv_response.status == 200 and csv_response.body.startswith(b"\xef\xbb\xbf")
    disposition = csv_response.header("content-disposition") or ""
    assert quote("Standard_Target_Capa_대당 일 Capa_") in disposition
    # 비우기 — 확인 없이는 쓰지 않는다
    status, _ = _json(host, f"{BASE}/availability/clear{query}", "POST", {"key": "c1"})
    assert status == 422 and not _saved().empty
    status, refused = _json(host, f"{BASE}/availability/clear{query}", "POST", {"confirmed": True})
    assert (status, refused["error"]) == (422, "key_missing") and not _saved().empty
    status, cleared = _json(
        host, f"{BASE}/availability/clear{query}", "POST", {"key": "c2", "confirmed": True}
    )
    assert status == 200 and cleared["data"]["note"]["full"] == view.CLEARED_TEXT
    assert _saved().empty


def test_writes_are_refused_below_the_manager_grade(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.audit import recorder
    from capa_simulation.auth import grades, request_context

    events: list[tuple[str, str]] = []
    monkeypatch.setattr(
        recorder, "record", lambda ev, **kw: events.append((ev, kw["det"]["action"]))
    )
    before = grades.caller_source()
    grades.install_caller_source(lambda: grades.Caller(grades.VIEWER))
    try:
        status, body = _json(host, BASE)
        assert status == 200 and body["data"]["view"]["actions"]["shown"] is False
        for method, target, payload in (
            ("POST", f"{BASE}/availability", {"text": "공정\tWeeknum\t가용대수", "key": "v"}),
            ("POST", f"{BASE}/availability/clear", {"confirmed": True, "key": "v2"}),
            ("GET", f"{BASE}/availability/form", None),
            ("GET", f"{BASE}/template.csv", None),
        ):
            response = http(
                host,
                method,
                target,
                headers={"content-type": "application/json"} if payload else None,
                body=b"" if payload is None else json.dumps(payload).encode(),
            )
            assert response.status == 403, target
        # 거절 한 번 = 감사 한 줄 — 쓰기 둘(붙여넣기 적용 · 초기화)에 막힌 읽기 둘(창 열기 · 양식 —
        # 끝 검토 R6)도 같은 사건 · 같은 동작이다.
        assert events == [("authz_fail_grade", "target.availability")] * 4
    finally:
        grades.install_caller_source(before or request_context.api_caller)


def test_the_routes_never_touch_the_streamlit_session(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """계산 · 쓰기 창구는 세션 칸을 읽지도 쓰지도 않는다(D5 — 모든 요청이 함께 쓰는 모의 칸)."""
    import traceback

    import streamlit.runtime.state.session_state_proxy as proxy

    touched: list[str] = []
    real: Callable[[], Any] = proxy.get_session_state

    def traced() -> Any:
        frames = [f for f in traceback.extract_stack()[:-1] if "capa_simulation" in f.filename]
        touched.append(" / ".join(f"{Path(f.filename).name}:{f.lineno}" for f in frames[-3:]))
        return real()

    monkeypatch.setattr(proxy, "get_session_state", traced)
    for target in (
        BASE,
        f"{BASE}?metric={quote('대당 일 Capa')}&detail=1&level=Stack",
        f"{BASE}?metric={quote('로직 분석')}",
        f"{BASE}?start=2001-01-01&end=2001-02-01",  # 맞춤 알림(FL-03) 길
        f"{BASE}/weekly.csv?metric={quote('대당 일 Capa')}",
        f"{BASE}/template.csv",
        f"{BASE}/availability/form",
        f"{BASE}/availability/clear-form",
    ):
        assert http(host, "GET", target).status == 200, target
    status, _body = _json(host, f"{BASE}/availability", "POST", {"text": "", "key": "s"})
    assert status == 422
    assert touched == []


def test_saved_settings_outside_the_options_fall_back(host: Any) -> None:
    """옛 표시 항목(「일 최대 투입 가능량」) · 모르는 분류 수준 · 없는 공정은 기본값으로 — 화면이
    죽지 않는다(지금 화면의 세션 값 되돌림과 같다)."""
    query = (
        f"?metric={quote('일 최대 투입 가능량')}&level=X&processes={quote(json.dumps(['없는']))}"
    )
    status, body = _json(host, f"{BASE}{query}")
    assert status == 200
    shown = body["data"]["view"]
    assert shown["output"]["value"] == "일 표준 가능량"
    assert shown["level"]["value"] == "제품정보"
    assert shown["filter"]["selected"] == []


def test_a_calculation_stop_is_the_page_stop(host: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """계산이 멈추면 지금 화면과 같은 글 · 같은 ST-20 알림(calculation_stop_notice →
    data_error_note)이고 조회 조건 줄은 「계산 멈춤」 이다. 카드는 조회일까지만 선다."""
    from capa_simulation.components.data_error_mark import data_error_note
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.services import simulation_cache

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("시험용 표준 목표 계산 오류")

    monkeypatch.setattr(simulation_cache, "get_standard_target_summary", broken)
    status, body = _json(host, f"{BASE}?start=2001-01-01&end=2001-01-02")
    assert status == 200
    blocks = body["data"]["blocks"]
    message = bootstrap_error_message(ValueError("시험용 표준 목표 계산 오류"))
    assert blocks["standard_target_capa/error"]["message"] == message
    notes = blocks["standard_target_capa/alerts"]["items"]
    # 맞춤 알림(FL-03)은 멈춘 회차에도 함께 나간다 — 세션에 남지 않는다.
    assert [note["code"] for note in notes] == ["FL-03", "ST-20"]
    expected = data_error_note(message, code="ST-20")
    for field in ("code", "kind", "level", "short", "full"):
        assert notes[1].get(field) == expected.get(field), field
    # 카드는 조회일 칸까지만 선다(화면 상태) — 글 잎이 없어 지문 카드 덩이는 두지 않는다(지금 앱
    # 쪽 카드 덩이도 서지 않는다).
    assert "standard_target_capa/card" not in blocks
    shown = body["data"]["view"]
    assert shown["card"]["label"] == "표준 목표 조건" and "dates" in shown
    period = blocks["standard_target_capa/conditions"]["rows"][1]["status"]
    assert "멈춤" in period["text"]
    assert body["data"]["view"]["body"] == {"kind": "error"}
    source = PAGE.read_text(encoding="utf-8")
    assert "calculation_stop_notice(exc, labels=process_labels)" in source


def test_a_stop_before_the_dates_draws_no_card(host: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """유효 기간 · 설비 DB 앞머리에서 멈추면 지금 화면은 조건 카드를 만들기 전에
    멈춘다(`st.stop()` 이 `condition_card` 앞) — 새 화면도 카드를 세우지 않는다(카드 자리 · 지문
    카드 덩이 모두 없음)."""
    from capa_simulation.services import month_filter

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("RQ_UPEH의 필수 연결 키에 누락값이 있습니다.")

    monkeypatch.setattr(month_filter, "available_month_range", broken)
    status, body = _json(host, BASE)
    assert status == 200
    blocks = body["data"]["blocks"]
    assert blocks["standard_target_capa/error"]["mark"] == "데이터 Error"
    assert blocks["standard_target_capa/error"]["next"] == "Alarm 확인 필요"
    assert [note["code"] for note in blocks["standard_target_capa/alerts"]["items"]] == ["ST-20"]
    assert "standard_target_capa/card" not in blocks
    assert "card" not in body["data"]["view"] and "dates" not in body["data"]["view"]


def test_a_paste_window_whose_saved_values_cannot_be_read_is_refused_with_the_equipment_db(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """창 열기가 저장된 가용설비를 다시 읽지 못하면(설비 DB 잠김 등) 화면 값 풀기에서 멈추지 않고
    `paste_form` 의 거절 길에 닿는다 — 200 답 · FL-04 · 설비 DB 하나(지금 `_paste_dialog` 의
    `database_paths=(EQUIPMENT_DUCKDB_PATH,)`). 양식 이름 · 여는 알림(PA-01)은 없다 — 지금 본문은
    거절하고 돌아가 제목만 선 빈 팝업 틀이 남는다(창 쪽은 vitest)."""
    import duckdb

    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.persistence import equipment_cache

    error = duckdb.IOException("Could not set lock on file: Conflicting lock is held (PID 1)")

    def locked(*_args: Any, **_kwargs: Any) -> Any:
        raise error

    monkeypatch.setattr(equipment_cache, "load_standard_target_availability", locked)
    status, body = _json(host, f"{BASE}/availability/form")
    assert status == 200
    answer = body["data"]
    assert answer["ok"] is False and "template" not in answer
    note = answer["note"]
    assert note["code"] == "FL-04" and note["level"] == "error"
    expected = bootstrap_error_message(error, database_paths=(settings.EQUIPMENT_DUCKDB_PATH,))
    assert note["full"] == view._refused(expected)["note"]["full"]
    assert str(settings.EQUIPMENT_DUCKDB_PATH) in note["full"]
    assert str(settings.DUCKDB_PATH) not in note["full"]
    source = PAGE.read_text(encoding="utf-8")
    assert "bootstrap_error_message(exc, database_paths=(EQUIPMENT_DUCKDB_PATH,))" in source
    # 쓰기 창구(붙여넣기 적용)는 그대로 화면 값을 저장값과 함께 푼다 — 못 읽으면 멈춤(409).
    status, _ = _json(host, f"{BASE}/availability", "POST", {"text": "x", "key": "lock"})
    assert status == 409


def test_a_refusal_note_keeps_a_windows_database_path_as_written() -> None:
    """DB 오류 글의 파일 칸(코드 칸)에 든 Windows 경로를 알림 평문이 적은 그대로 싣는다 — CI Windows
    임시 폴더 `D:\\a\\_temp\\…` 의 `\\_` 가 막음 풀기에 먹히지 않는다. 리눅스 경로에는 역슬래시가
    없어 그 꼴을 흉내 낸다. 거절 글이 사용자가 친 값을 코드 칸째 되풀이할 때(붙여넣기 「`A~B`」)
    물결표 막음(`\\~`)은 풀려 친 그대로 `A~B` 다. 나머지 글과 코드 칸에 막음 아닌 역슬래시가 없는
    글은 `alerts.plain_text` 와 같은 평문이다."""
    from pathlib import PureWindowsPath

    import duckdb

    from capa_simulation import alerts
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.services.weekly_availability_input import (
        parse_weekly_availability_clipboard,
    )

    error = duckdb.IOException("Could not set lock on file: Conflicting lock is held (PID 1)")
    windows = PureWindowsPath(r"D:\a\_temp\pytest-0\equipment_availability.duckdb")
    paths: Any = (windows,)
    message = bootstrap_error_message(error, database_paths=paths)
    full = view._refused(message)["note"]["full"]
    assert str(windows) in full
    assert full.replace(str(windows), "<파일>") == alerts.plain_text(
        message.replace(str(windows), "<파일>")
    )
    posix = bootstrap_error_message(error, database_paths=(Path("/srv/a_b/equipment.duckdb"),))
    with pytest.raises(ValueError) as typed:
        parse_weekly_availability_clipboard(
            "공정\tWeeknum\t가용대수\n`A~B`\t2026-W02\t1\n", known_processes=["DEMO_P1"]
        )
    echo = bootstrap_error_message(typed.value)
    assert "['A~B']" in view._refused(echo)["note"]["full"]
    short = r"C:\Users\RUNNER~1\a\_temp\x.duckdb"
    assert short in view._refused(bootstrap_error_message(ValueError(f"`{short}`")))["note"]["full"]
    for text in (posix, echo, view.PASTE_EMPTY_TEXT, "**굵게** `코드` \\~물결 :material/info: 끝"):
        assert view._refused(text)["note"]["full"] == alerts.plain_text(text)
