# Purpose: 가용설비 현황 새 서버 창구(화면 값·Cut-off·입력 비가동·설비 마스터 편집본)를 지킨다.

"""새 서버 가용설비 현황 창구(`api.available_equipment_view`).

DB 는 합성 데모 fleet(`equipment_samples` — 오늘 기준)을 저장본 하나로 세운 사본이다. 쓰기는 지금
화면이 부르는 같은 저장소 함수를 지나므로, 저장 뒤 저장소를 다시 읽어 지금 앱이 읽을 값과 같은지
본다(지금 앱은 같은 `load_*` 캐시 경계로 읽는다).
"""

from __future__ import annotations

import json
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
from test_web_space_editor import _saved_fleet

from capa_simulation import settings
from capa_simulation.api import available_equipment_view as view
from capa_simulation.api import grid_drafts
from capa_simulation.api.identity_gate import RequestIdentityGate
from capa_simulation.persistence.equipment_cache import (
    clear_equipment_repository,
    clear_manual_downtime_cache,
    clear_process_cutoff_cache,
)
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.equipment_samples import sample_equipment_master


@pytest.fixture
def app(tmp_path: Path) -> Any:
    yield from _served(tmp_path, sample_equipment_master(anchor_date=date.today()))


def _served(tmp_path: Path, master: pd.DataFrame) -> Any:
    """설비 마스터 하나를 저장본으로 세운 사본 DB 위의 창구 앱(시험이 끝나면 설정 · 캐시를
    되돌린다)."""
    from capa_simulation.api import app as api_app

    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH, api_app._SERVED["data_dir"])
    database = _saved_fleet(tmp_path / "equipment.duckdb", master)
    repository = DuckDBEquipmentRepository(database)
    # Cut-off 는 공정 하나만 — 나머지 공정은 「Cut-off 를 적지 않은 공정」(EQ-12) 이다.
    repository.save_process_cutoff(
        pd.DataFrame({"공정": ["Mold"], "Cutoff일수": [12.0], "비고": ["DEMO 기준"]})
    )
    api_app.remember_data_dir(tmp_path)
    clear_process_cutoff_cache()
    clear_manual_downtime_cache()
    grid_drafts.BOOK.clear()
    routes = [*view.ROUTES, *grid_drafts.routes()]
    yield Starlette(
        routes=[Mount("/api/v1", app=Starlette(routes=routes))],
        middleware=[Middleware(RequestIdentityGate)],
    )
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH, api_app._SERVED["data_dir"] = before
    clear_equipment_repository()
    clear_process_cutoff_cache()
    clear_manual_downtime_cache()
    grid_drafts.BOOK.clear()


def _call(app: Any, method: str, path: str, body: Any = None) -> tuple[int, dict[str, Any]]:
    raw = b"" if body is None else json.dumps(body).encode("utf-8")
    headers = {"content-type": "application/json", "x-capa-tab": "tabA"}
    response = http(app, method, "/api/v1" + path, headers=headers, body=raw)
    return response.status, json.loads(response.body)


def _blocks(app: Any, query: str = "") -> dict[str, Any]:
    status, body = _call(app, "GET", f"/views/available-equipment{query}")
    assert status == 200, body
    blocks: dict[str, Any] = body["data"]["blocks"]
    return blocks


def _codes(block: dict[str, Any]) -> list[str]:
    return [str(note["code"]) for note in block["items"]]


def test_the_view_gives_each_tab_its_alerts_in_the_screen_order(app: Any) -> None:
    blocks = _blocks(app)
    assert blocks["available_equipment_status/title"] == {"items": ["가용설비 현황"]}
    assert _codes(blocks["available_equipment_status/alerts"]) == [
        "SB-19",
        "SB-20",
        "EQ-04",
        "EQ-12",
        "EQ-19",
        "EQ-26",
    ]
    assert _codes(blocks["available_equipment_status@Summary/alerts"]) == [
        "SB-19",
        "SB-20",
        "EQ-04",
        "EQ-12",
        "EQ-20",
        "EQ-22",
    ]
    assert _codes(blocks["available_equipment_status@Preference/alerts"]) == [
        "SB-19",
        "SB-20",
        "EQ-04",
        "EQ-12",
    ]
    # 합성 데모 fleet 에는 Main 설비 묶음이 없어 모듈 환산비 합 점검은 꺼진 표지다.
    assert blocks["available_equipment_status/alerts"]["items"][-1]["active"] is False
    missing = blocks["available_equipment_status/alerts"]["items"][3]
    assert missing["active"] is True and "Cut-off 를 적지 않은 공정" in missing["short"]
    assert missing["page"] == "가용설비 현황" and missing["href"] == "available_equipment_status"


def _module_master() -> pd.DataFrame:
    """합성 데모 fleet + Main 설비 DEMO-MAIN-01 에 묶은 모듈 둘(환산비 0.6 · 0.6 — 합 1.2). 모듈은
    한 호기를 베낀 미배치 줄이라 묶음 칸이 모두 같다."""
    master = sample_equipment_master(anchor_date=date.today())
    row = master.iloc[0].to_dict()
    modules = [
        {
            **row,
            "설비명": name,
            "Main 설비": "DEMO-MAIN-01",
            "환산비": 0.6,
            "X좌표": None,
            "Y좌표": None,
            "레이아웃표시": "N",
        }
        for name in ("DEMO-M1", "DEMO-M2")
    ]
    extra = pd.DataFrame(modules).astype(master.dtypes.to_dict())
    return pd.concat([master, extra], ignore_index=True)


@pytest.fixture
def module_app(tmp_path: Path) -> Any:
    yield from _served(tmp_path, _module_master())


def test_the_master_tab_flags_module_groups_whose_ratios_do_not_add_up_to_one(
    module_app: Any,
) -> None:
    """지금 `equipment_master_tab.report_module_ratio_sums` — 설비 마스터 탭 알림 끝의 `EQ-26` 이
    저장본에서 환산비 합이 1 이 아닌 Main 설비 묶음을 센다(DEMO-MAIN-01 0.6 + 0.6 = 1.2). 글은
    「합이 1 이 아닌 모듈 환산비 묶음 1개」 · 고칠 곳은 설비 마스터 탭, 묶음 표가 딸린다. Summary ·
    Preference 탭에는 싣지 않는다(묶음이 없는 fleet 의 꺼진 표지는 위 탭 차례 시험)."""
    blocks = _blocks(module_app)
    note = blocks["available_equipment_status/alerts"]["items"][-1]
    assert note["code"] == "EQ-26" and note["active"] is True
    assert note["short"] == "합이 1 이 아닌 모듈 환산비 묶음 1개 — 설비 마스터 환산비 칸"
    assert "DEMO-MAIN-01 1.2" in note["full"]
    assert note["tab"] == "설비 마스터"
    (listed,) = note["tables"]
    assert [row[:3] for row in listed["rows"]] == [["DEMO-MAIN-01", 2, 1.2]]
    for tab in ("Summary", "Preference"):
        assert "EQ-26" not in _codes(blocks[f"available_equipment_status@{tab}/alerts"])


HEAD_BLOCKS = [
    "available_equipment_status/title",
    "available_equipment_status/cutoff",
    "available_equipment_status/texts",
    "available_equipment_status/grades",
]


def test_each_tab_part_is_the_whole_bundle_cut_to_that_tab(app: Any) -> None:
    """보는 탭 몫(질의 `tab` — AE15 (가))은 세 탭 묶음(질의 없음 — 지문 도구 · 시험 몫)을 그 탭
    몫으로 자른 것과 같다: 머리 덩이 넷(제목 · 「가용설비 설정」 재료 · 글 · 등급 — 사이드바 상자는
    모든 탭)에 그 탭 알림 차례 · 본문 덩이, 「Static 대비 일정」(gap)은 머리 덩이만(그 탭 값 ·
    알림은 따로 창구). 값은 같고, 세 탭 몫을 이으면 질의 없는 묶음과 덩이 이름 · 차례까지 같다."""
    whole = _blocks(app, "?theme=light")
    parts = {tab: _blocks(app, f"?tab={tab}&theme=light") for tab in view.TABS}
    summary = [key for key in whole if key.startswith("available_equipment_status@Summary/")]
    preference = [key for key in whole if key.startswith("available_equipment_status@Preference/")]
    assert set(parts["master"]) == {*HEAD_BLOCKS, "available_equipment_status/alerts"}
    assert set(parts["summary"]) == {*HEAD_BLOCKS, *summary}
    assert "available_equipment_status@Summary/weekly.figure" in parts["summary"]
    assert set(parts["gap"]) == set(HEAD_BLOCKS)
    assert set(parts["preference"]) == {*HEAD_BLOCKS, *preference}
    assert "available_equipment_status@Preference/downtime.table" in parts["preference"]
    for tab, blocks in parts.items():
        for key, value in blocks.items():
            assert value == whole[key], (tab, key)
    joined = [
        key
        for key in whole
        if any(key in parts[tab] for tab in ("master", "summary", "preference"))
    ]
    assert joined == list(whole)


def test_the_master_tab_part_skips_the_summary_work(
    app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """지금 앱 사양 R23(`test_equipment_pages::test_the_master_tab_run_skips_the_summary_work`) —
    설비 마스터 회차에는 Summary 의 주차 가용대수 · 일정 미정 · 사용기준 밖 셈을 하지 않고, 입력
    비가동 표도 짓지 않는다(보는 탭 몫만 — AE15 (가)). Summary › Main 몫만 주차 셈을, Preference
    몫만 입력 비가동 표를 짓고, 「Static 대비 일정」 몫은 어느 셈도 하지 않는다."""
    from capa_simulation.services import simulation_cache

    calls: list[str] = []

    def record(name: str, target: Any) -> Any:
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            calls.append(name)
            return target(*args, **kwargs)

        return wrapped

    for name in (
        "get_weekly_equipment_availability",
        "get_undated_equipment",
        "get_usage_excluded_equipment",
    ):
        monkeypatch.setattr(simulation_cache, name, record(name, getattr(simulation_cache, name)))
    monkeypatch.setattr(view, "explore_blocks", record("explore", view.explore_blocks))
    monkeypatch.setattr(view, "manual_blocks", record("manual", view.manual_blocks))

    _blocks(app, "?tab=master")
    assert calls == []
    _blocks(app, "?tab=gap")
    assert calls == []
    _blocks(app, "?tab=summary&theme=light")
    assert "explore" in calls and "get_weekly_equipment_availability" in calls
    assert "get_undated_equipment" in calls and "manual" not in calls
    calls.clear()
    _blocks(app, "?tab=preference")
    assert calls == ["manual"]
    calls.clear()
    # ① 로 돌아와도 다시 부르지 않는다.
    _blocks(app, "?tab=master")
    assert calls == []


def test_an_unknown_tab_is_refused(app: Any) -> None:
    status, body = _call(app, "GET", "/views/available-equipment?tab=main")
    assert status == 422 and body["error"] == "bad_tab", body


def test_the_weekly_trend_has_its_heading_value_long_data_and_a_stacked_bar(app: Any) -> None:
    blocks = _blocks(app)
    table = blocks["available_equipment_status@Summary/weekly.table"]
    assert [column["name"] for column in table["columns"]] == [
        "주차시작일",
        "Weeknum",
        "상태",
        "대수",
    ]
    states = {row[2]["value"] for row in table["rows"]}
    assert states == {"가용대수", "비가동대수"}
    assert blocks["available_equipment_status@Summary/weekly.value"]["items"][0].startswith(
        "마지막 주 "
    )
    figure = blocks["available_equipment_status@Summary/weekly.figure"]
    # 지금 앱 Altair 그림의 Vega-Lite 명세(쌓은 막대 — R7 (가)) · 자료 · 밝은 테마 설정.
    assert figure["spec"]["mark"]["type"] == "bar"
    assert figure["spec"]["encoding"]["y"]["stack"] == "zero"
    assert figure["chart"]["theme"] == "light"
    (name,) = figure["datasets"]
    assert figure["spec"]["data"] == {"name": name}
    # 그리는 자료 = 지문 자료(F1) — 그림 막대는 「표」 보기(weekly.trend · 지문 등록 덩이)와 같은
    # 주 · 같은 값이다. 「표」 칸 글은 칸 설정 없는 st.dataframe 수 꼴(F2 — 긴 소수 글 없음).
    trend = blocks["available_equipment_status@Summary/weekly.trend"]
    names = [column["name"] for column in trend["columns"]]
    weeks = [row[names.index("Weeknum")]["value"] for row in trend["rows"]]
    assert figure["spec"]["encoding"]["x"]["sort"] == weeks
    for state in ("가용대수", "비가동대수"):
        drawn = [row for row in figure["datasets"][name] if row["상태"] == state]
        assert [row["Weeknum"] for row in drawn] == weeks
        assert [row["대수"] for row in drawn] == [
            float(row[names.index(state)]["value"]) for row in trend["rows"]
        ]
    dark = _blocks(app, "?theme=dark")["available_equipment_status@Summary/weekly.figure"]
    assert dark["chart"]["theme"] == "dark"
    assert dark["config"]["background"] != figure["config"]["background"]
    assert (
        dark["spec"]["encoding"]["color"]["scale"]["range"]
        != (figure["spec"]["encoding"]["color"]["scale"]["range"])
    )
    assert all(len(cell["text"]) <= 12 for row in trend["rows"] for cell in row)
    # 거꾸로 된 기간은 결과 대신 까닭 한 줄이다(지금 화면 st.error 와 같은 글).
    upside = _blocks(app, "?start=2027-02-01&end=2027-01-01")
    assert upside["available_equipment_status@Summary/error"] == {"items": [view.PERIOD_ERROR]}


def test_a_filter_narrows_the_weekly_count(app: Any) -> None:
    whole = _blocks(app)["available_equipment_status@Summary/weekly.table"]["rows"]
    row = _blocks(app)["available_equipment_status@Summary/process"]
    first = row["options"][0]
    narrowed = _blocks(app, "?" + urlencode({"processes": json.dumps([first])}))
    rows = narrowed["available_equipment_status@Summary/weekly.table"]["rows"]
    assert sum(row[3]["value"] for row in rows) < sum(row[3]["value"] for row in whole)


def test_the_process_is_the_shared_condition_field(app: Any) -> None:
    # Main 의 공정소분류는 조회 조건 패널의 공용 공정 칸이다(지금 equipment_explorer shared_screen
    # 「가용설비」 — render_process_filter): 카드 안 상자가 없고, 걸린 조건 줄에 공정을 적지 않으며,
    # 공용 값 가운데 이 화면 선택지에 없는 것은 걸지 않는다(shared_process.applied).
    from capa_simulation.components.process_field import filter_value

    blocks = _blocks(app)
    assert "processes" not in blocks["available_equipment_status@Summary/card"]
    row = blocks["available_equipment_status@Summary/process"]
    assert row["slug"] == "process" and row["name"] == "공정" and row["screen"] == "가용설비"
    options = row["options"]
    assert row["value"] == filter_value([], options, str) == f"전체 {len(options)}공정"
    assert row["accent"] is False and row["selected"] == [] and row["icon"] == "filter_alt"
    whole = blocks["available_equipment_status@Summary/weekly.table"]["rows"]
    # 이 화면에 없는 공정만 든 공용 값 — 전체 그대로 · 「없는 공정」 아이콘.
    gone = _blocks(app, "?" + urlencode({"processes": json.dumps(["없는 공정"])}))
    assert gone["available_equipment_status@Summary/weekly.table"]["rows"] == whole
    assert gone["available_equipment_status@Summary/process"]["icon"] == "filter_alt_off"
    assert gone["available_equipment_status@Summary/process"]["missing"] == ["없는 공정"]
    # 둘이 걸리면 「<첫 공정> 외 1개」 · 강조 · 풍선 전체 목록, 다른 화면이 보낸 값이면 「HOME
    # 에서」.
    picked = [options[1], options[0], "없는 공정"]
    two = _blocks(app, "?" + urlencode({"processes": json.dumps(picked), "porigin": "HOME"}))
    shown = two["available_equipment_status@Summary/process"]
    assert shown["selected"] == [options[0], options[1]]
    assert shown["value"] == f"{shown['texts'][0]} 외 1개"
    assert shown["accent"] is True and shown["status"] == {"text": "HOME 에서"}
    assert shown["help"] == f"{shown['texts'][0]} · {shown['texts'][1]}"
    assert not any(
        item.startswith("공정소분류")
        for item in two["available_equipment_status@Summary/filters"]["items"]
    )
    # 제 화면이 보낸 값이면 출처 표지 없음.
    mine = _blocks(app, "?" + urlencode({"processes": json.dumps(picked), "porigin": "가용설비"}))
    assert mine["available_equipment_status@Summary/process"]["status"] is None


def test_the_availability_tables_are_plain_dataframes(app: Any) -> None:
    # 가용대수 「표」 보기 · 「공정별 내역」 표는 칸 설정 없는 st.dataframe(지금 _availability) —
    # 칸마다 자동 폭(화면이 glide 처럼 잰다), 열 줄을 넘으면 350px 표 안 스크롤(지금 기본 높이), 그
    # 밑은 내용 높이.
    blocks = _blocks(app)
    for name in ("weekly.trend", "process.table"):
        table = blocks[f"available_equipment_status@Summary/{name}"]
        assert all(column.get("auto") is True for column in table["columns"]), name
        expected = (
            view.AUTO_TABLE_HEIGHT_PX if len(table["rows"]) > view.AUTO_TABLE_ROWS else "content"
        )
        assert table["height"] == expected, name


def test_the_period_field_carries_the_range_panel_limits(app: Any) -> None:
    # 「조회일」 은 지금 render_equipment_period(date_range_field — min · max 없음) 범위 날짜
    # 판이다: 고를 수 있는 끝은 지금 date_panel._limits(오늘 앞뒤 십 년, 값이 그 밖이면 값까지)와
    # 같다.
    from capa_simulation.components.date_panel import _limits

    status, body = _call(app, "GET", "/views/available-equipment")
    assert status == 200, body
    card = body["data"]["blocks"]["available_equipment_status@Summary/card"]
    start, end = (date.fromisoformat(day) for day in card["period"])
    today = date.fromisoformat(body["data"]["meta"]["today"])
    low, high = _limits((start, end), None, None, today)
    assert card["period_limits"] == [low.isoformat(), high.isoformat()]
    far = _blocks(app, "?start=1999-01-01&end=1999-02-01")[
        "available_equipment_status@Summary/card"
    ]
    assert far["period_limits"][0] == "1999-01-01"


def test_the_cutoff_form_offers_the_roundtrip_csv_like_the_page(app: Any) -> None:
    # 지금 cutoff_management._render_roundtrip_csv — 폼 오른쪽 위 「CSV
    # 다운로드」(process_cutoff.csv · 저장된 표 그대로 · 감춘 칸 포함 · BOM 붙은 UTF-8, 내려받기
    # 등급만).
    # 단추 이름만 새 화면 낱말(「CSV 내려받기」 — 낱말 표 N-7, 2026-12-13 보드 D0-WHEN W-WORDS 나).
    from capa_simulation.api.react_words import CSV_DOWNLOAD_LABEL
    from capa_simulation.persistence.equipment_cache import load_process_cutoff
    from capa_simulation.services.process_cutoff import PROCESS_CUTOFF_COLUMNS

    status, body = _call(app, "GET", "/equipment/cutoff")
    assert status == 200, body
    assert body["data"]["csv"] == {
        "label": CSV_DOWNLOAD_LABEL,
        "href": "/api/v1/equipment/cutoff/process_cutoff.csv",
    }
    response = http(
        app, "GET", "/api/v1/equipment/cutoff/process_cutoff.csv", headers={"x-capa-tab": "tabA"}
    )
    assert response.status == 200
    stored = load_process_cutoff(str(settings.EQUIPMENT_DUCKDB_PATH))
    missing = [column for column in PROCESS_CUTOFF_COLUMNS if column not in stored.columns]
    frame = stored.reindex(columns=[*stored.columns, *missing]) if missing else stored
    assert response.body == frame.to_csv(index=False).encode("utf-8-sig")
    assert response.body.startswith("\ufeff공정".encode())


def test_the_missing_cutoff_line_bolds_the_same_word_as_the_page(app: Any) -> None:
    # 지금 cutoff_management._render_missing_cutoffs — st.warning 「… **빠집니다** — 이름」.
    # 새 창구는 표지 없는 글과 굵게 그릴 말을 따로 싣는다(이름은 막은 평문 그대로).
    status, body = _call(app, "GET", "/equipment/cutoff")
    assert status == 200, body
    data = body["data"]
    assert data["missing_strong"] == "빠집니다"
    if data["missing_text"]:
        assert "산출에서 빠집니다 — " in data["missing_text"]
        assert "**" not in data["missing_text"]


def _current_cutoff_days_help() -> str:
    """지금 앱 Cut-off 편집 표 「Cutoff일수」 칸 설정(`NumberColumn("Cutoff일수", …, help=…)`)의
    풍선 글 — 지금 앱 파일은 고치지 않으므로 소스에서 읽는다."""
    import ast

    source = (
        Path(__file__).resolve().parents[1] / "src/capa_simulation/components/cutoff_management.py"
    )
    found = [
        keyword.value.value
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "NumberColumn"
        and node.args
        and isinstance(node.args[0], ast.Constant)
        and node.args[0].value == "Cutoff일수"
        for keyword in node.keywords
        if keyword.arg == "help" and isinstance(keyword.value, ast.Constant)
    ]
    assert len(found) == 1, found
    return str(found[0])


def test_the_cutoff_days_column_help_is_the_current_editor_help(app: Any) -> None:
    """「Cutoff일수」 머리 풍선은 지금 편집 표 칸 설정의 help 글 그대로다(한쪽만 고치면 빨강)."""
    status, body = _call(app, "GET", "/equipment/cutoff")
    assert status == 200, body
    assert body["data"]["column_help"] == {"Cutoff일수": _current_cutoff_days_help()}
    assert view.CUTOFF_DAYS_HELP == _current_cutoff_days_help()


def test_cutoff_saves_against_the_fingerprint_and_refuses_a_stale_one(app: Any) -> None:
    status, body = _call(app, "GET", "/equipment/cutoff")
    assert status == 200, body
    data = body["data"]
    assert [row["공정"] for row in data["rows"]] == ["Mold"]
    assert data["missing"], "화면 호기 가운데 Cut-off 를 적지 않은 공정이 있다"
    rows = [*data["rows"], {"공정": data["missing"][0], "Cutoff일수": 7.5, "비고": "새 행"}]
    status, body = _call(
        app, "PUT", "/equipment/cutoff", {"rows": rows, "fingerprint": data["fingerprint"]}
    )
    assert status == 200 and body["data"]["saved"] is True, body
    stored = DuckDBEquipmentRepository(settings.EQUIPMENT_DUCKDB_PATH).load_process_cutoff()
    assert sorted(stored["공정"]) == sorted(["Mold", data["missing"][0]])
    # 옛 지문으로 다시 쓰면 남의 저장을 덮지 않고 거절한다.
    status, body = _call(
        app, "PUT", "/equipment/cutoff", {"rows": rows, "fingerprint": data["fingerprint"]}
    )
    assert status == 409 and body["error"] == "conflict", body
    # 같은 표를 지금 지문으로 다시 보내면 쓰지 않는다.
    _status, fresh = _call(app, "GET", "/equipment/cutoff")
    status, body = _call(
        app,
        "PUT",
        "/equipment/cutoff",
        {"rows": fresh["data"]["rows"], "fingerprint": fresh["data"]["fingerprint"]},
    )
    assert status == 200 and body["data"]["saved"] is False, body


def _open_manual(app: Any) -> dict[str, Any]:
    status, body = _call(app, "POST", "/equipment/manual-downtime/draft")
    assert status == 200, body
    data: dict[str, Any] = body["data"]
    return data


def _write(app: Any, draft: dict[str, Any], key: str, month: str, value: float) -> dict[str, Any]:
    op = {
        "seq": 1,
        "at": 1,
        "gen": draft["gen"],
        "op": "write",
        "table": view.MANUAL_TABLE,
        "rows": [key],
        "cols": [month],
        "values": [[value]],
    }
    status, body = _call(
        app,
        "POST",
        f"/grid-drafts/{draft['draft_id']}/ops",
        {"mount": "m-test", "known_rev": draft["rev"], "ops": [op]},
    )
    assert status == 200, body
    data: dict[str, Any] = body["data"]
    return data


def test_the_manual_downtime_draft_lives_on_the_server_and_saves_a_revision(app: Any) -> None:
    draft = _open_manual(app)
    shell = draft["shell"]
    assert shell["table"] == view.MANUAL_TABLE and shell["keyCols"][0]["name"] == "공정"
    meta = _blocks(app)["available_equipment_status@Preference/downtime.meta"]
    assert draft["value"] == meta["value"] and draft["dropped"] is None
    key, month = shell["keys"][0], shell["valueCols"][0]
    reply = _write(app, draft, key, month, 1.5)
    assert reply["counts"]["cells"] == 1 and reply["patch"][0]["v"] == 1.5
    # 같은 사람 · 탭이 다시 열면 같은 번호 · 같은 초안이다(새로고침 — 결정 7).
    again = _open_manual(app)
    assert again["draft_id"] == draft["draft_id"] and again["draft"]["cells"] == [[0, 0, 1.5]]
    status, body = _call(
        app,
        "PUT",
        "/equipment/manual-downtime",
        {
            "draft_id": draft["draft_id"],
            "expected_rev": reply["rev"],
            "saved_by": "DEMO",
            "note": "",
        },
    )
    assert status == 200 and body["data"]["saved"] is True, body
    profile = DuckDBEquipmentRepository(settings.EQUIPMENT_DUCKDB_PATH).load_manual_downtime()
    assert profile.version == 1 and profile.cells == {(key, int(month)): 1.5}
    clear_manual_downtime_cache()
    table = _blocks(app)["available_equipment_status@Preference/downtime.table"]
    assert table["rows"][0][1] == {"value": 1.5, "text": "1.50"}


def test_someone_elses_save_refuses_mine_and_keeps_the_cells_until_the_newest_is_loaded(
    app: Any,
) -> None:
    """남이 먼저 저장했으면 거절하고 적은 칸은 남긴다 — 최신 값으로 다시 열 때 버린 칸 수를
    말한다."""
    draft = _open_manual(app)
    key, month = draft["shell"]["keys"][0], draft["shell"]["valueCols"][0]
    reply = _write(app, draft, key, month, 2.0)
    other = draft["shell"]["keys"][1]
    DuckDBEquipmentRepository(settings.EQUIPMENT_DUCKDB_PATH).save_manual_downtime(
        {(other, int(month)): 3.0},
        processes=[other],
        months=[int(month)],
        expected_version=0,
        saved_by="남",
    )
    clear_manual_downtime_cache()
    status, body = _call(
        app,
        "PUT",
        "/equipment/manual-downtime",
        {"draft_id": draft["draft_id"], "expected_rev": reply["rev"], "saved_by": "", "note": ""},
    )
    assert (status, body["error"]) == (409, "conflict"), body
    assert "입력 비가동을 저장해 저장하지 않았습니다" in body["message"]
    reopened = _open_manual(app)
    assert reopened["value"] != draft["value"] and reopened["draft"]["cells"] == []
    assert "1개를 버렸습니다" in reopened["dropped"]


# --------------------------------------------------------------------------- 설비 마스터 편집본
@pytest.fixture
def master_app(app: Any) -> Any:
    from capa_simulation.api import equipment_drafts
    from capa_simulation.services.equipment_samples import (
        sample_downtime_schedule,
        sample_equipment_baseline,
    )

    # 기존 보유대수 예시 행(손대지 않은 합성 행)은 저장 벽이 막는다 — 값을 바꾼 저장본으로
    # 다시 세운다.
    baseline = sample_equipment_baseline()
    baseline["기존보유대수"] = baseline["기존보유대수"] + 1
    DuckDBEquipmentRepository(settings.EQUIPMENT_DUCKDB_PATH).save_snapshot(
        baseline,
        sample_equipment_master(anchor_date=date.today()),
        sample_downtime_schedule(anchor_date=date.today()),
    )
    clear_equipment_repository()
    equipment_drafts.BOOK.clear()
    routes = [*equipment_drafts.ROUTES]
    yield Starlette(
        routes=[Mount("/api/v1", app=Starlette(routes=routes))],
        middleware=[Middleware(RequestIdentityGate)],
    )
    equipment_drafts.BOOK.clear()


def _master_open(app: Any) -> dict[str, Any]:
    status, body = _call(app, "POST", "/equipment/drafts")
    assert status == 200, body
    data: dict[str, Any] = body["data"]
    return data


def test_the_master_draft_loads_edits_undoes_and_saves_a_revision(master_app: Any) -> None:
    opened = _master_open(master_app)
    assert opened["grid"]["counts"]["loaded"] == 0 and opened["grid"]["counts"]["total"] > 0
    assert opened["summary"]["total"] == 0
    names = opened["loader"]["names"][:2]
    status, body = _call(
        master_app, "POST", f"/equipment/drafts/{opened['draft_id']}/load", {"names": names}
    )
    assert status == 200, body
    grid = body["data"]["grid"]
    assert [row["id"] for row in grid["rows"]] == [f"s:{name}" for name in reversed(names)] or {
        row["id"] for row in grid["rows"]
    } == {f"s:{name}" for name in names}
    row_id = grid["rows"][0]["id"]
    memo = "DEMO 메모 고침"
    ops = [{"op": "cell", "base": grid["base"], "id": row_id, "col": "시나리오 메모", "text": memo}]
    status, body = _call(
        master_app, "POST", f"/equipment/drafts/{opened['draft_id']}/ops", {"ops": ops}
    )
    assert status == 200, body
    reply = body["data"]
    assert reply["summary"]["cells"] == 1 and [row["id"] for row in reply["rows"]] == [row_id]
    assert reply["changes"]["counts"]["cells"] == 1
    # 한 단계 되돌리기 — 저장 전 변경이 0 으로 돌아간다.
    status, body = _call(
        master_app,
        "POST",
        f"/equipment/drafts/{opened['draft_id']}/ops",
        {"ops": [{"op": "undo", "base": grid["base"]}]},
    )
    assert status == 200 and body["data"]["summary"]["cells"] == 0, body
    status, body = _call(
        master_app, "POST", f"/equipment/drafts/{opened['draft_id']}/ops", {"ops": ops}
    )
    assert status == 200, body
    status, body = _call(
        master_app,
        "POST",
        f"/equipment/drafts/{opened['draft_id']}/save",
        {"note": "DEMO 저장", "saved_by": "DEMO"},
    )
    assert status == 200 and body["data"]["saved"] is True, body
    assert "설비 데이터를 저장했습니다" in body["data"]["message"]
    reopened = body["data"]["draft"]
    assert reopened["draft_id"] != opened["draft_id"] and reopened["summary"]["total"] == 0
    assert row_id in {row["id"] for row in reopened["grid"]["rows"]}, "불러온 목록을 지킨다"
    # 지금 앱이 여는 같은 저장소 · 같은 입구로 다시 읽으면 고친 메모가 든 새 일정 리비전이다.
    from capa_simulation.api import space_editor

    clear_equipment_repository()
    session = space_editor.open_session(str(settings.EQUIPMENT_DUCKDB_PATH))
    assert session.snapshot is not None
    master = session.snapshot.equipment.set_index("설비명")
    assert master.loc[row_id.removeprefix("s:"), "시나리오 메모"] == memo


def test_a_stale_draft_save_is_refused_after_someone_elses_save(master_app: Any) -> None:
    opened = _master_open(master_app)
    name = opened["loader"]["names"][0]
    _call(master_app, "POST", f"/equipment/drafts/{opened['draft_id']}/load", {"names": [name]})
    ops = [
        {
            "op": "cell",
            "base": opened["base"],
            "id": f"s:{name}",
            "col": "시나리오 메모",
            "text": "A",
        }
    ]
    _call(master_app, "POST", f"/equipment/drafts/{opened['draft_id']}/ops", {"ops": ops})
    # 같은 사람 다른 탭이 먼저 저장한다(다른 편집본).
    other = http(
        master_app,
        "POST",
        "/api/v1/equipment/drafts",
        headers={"content-type": "application/json", "x-capa-tab": "tabB"},
        body=b"",
    )
    other_data = json.loads(other.body)["data"]
    http(
        master_app,
        "POST",
        f"/api/v1/equipment/drafts/{other_data['draft_id']}/load",
        headers={"content-type": "application/json", "x-capa-tab": "tabB"},
        body=json.dumps({"names": [name]}).encode(),
    )
    http(
        master_app,
        "POST",
        f"/api/v1/equipment/drafts/{other_data['draft_id']}/ops",
        headers={"content-type": "application/json", "x-capa-tab": "tabB"},
        body=json.dumps({"ops": [{**ops[0], "base": other_data["base"], "text": "B"}]}).encode(),
    )
    saved = http(
        master_app,
        "POST",
        f"/api/v1/equipment/drafts/{other_data['draft_id']}/save",
        headers={"content-type": "application/json", "x-capa-tab": "tabB"},
        body=b"{}",
    )
    assert saved.status == 200, saved.body
    # 이 누름이 남의 저장을 처음 알아챘다 — 쓰지 않고 지금 글(`common_conflict_reopened`)로 거절하며
    # 새 저장본에서 다시 세운 표(버림 알림 — Space 와 한 벌)를 함께 준다.
    status, body = _call(master_app, "POST", f"/equipment/drafts/{opened['draft_id']}/save", {})
    assert status == 200 and body["data"]["saved"] is False, body
    assert "이 화면을 그 저장본으로 다시 열었습니다" in body["data"]["message"]
    reopened = body["data"]["draft"]
    assert reopened["notice"] and "설비 편집(설비 마스터·Space 배치)을 버리고" in reopened["notice"]
    assert reopened["summary"]["pending"] == 0


def test_the_master_grid_and_loader_match_what_the_screen_gives_its_grid(
    master_app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """같은 DB · 같은 날 — 지금 화면이 표 부품(`equipment_master_grid._GRID`)에 넘기는 칸 정의 ·
    칸 묶음 · 잠금 · 불러오기 재료와 새 서버 편집본 응답이 같다(줄은 둘 다 아직 비었다)."""
    from streamlit.testing.v1 import AppTest
    from test_equipment_pages import PROJECT_ROOT, _page_script

    from capa_simulation.components import equipment_master_grid

    calls: list[dict[str, Any]] = []
    original = equipment_master_grid._GRID

    def record(*args: Any, **kwargs: Any) -> Any:
        calls.append({"key": kwargs.get("key"), "data": kwargs.get("data")})
        return original(*args, **kwargs)

    monkeypatch.setattr(equipment_master_grid, "_GRID", record)
    page = PROJECT_ROOT / "app_pages" / "available_equipment_status.py"
    app = AppTest.from_string(
        _page_script(page, settings.EQUIPMENT_DUCKDB_PATH), default_timeout=120
    ).run()
    assert not app.exception, [item.message for item in app.exception]
    screen = {call["key"]: call["data"] for call in calls}
    table, loader = screen["equipment_grid_table"], screen["equipment_grid_loader"]
    opened = _master_open(master_app)
    for name in ("columns", "colSets", "lockSets", "lockReasons", "scenario", "newRowsLocked"):
        assert opened["grid"][name] == table[name], name
    assert opened["grid"]["rows"] == table["rows"] == []
    for name in (
        "names",
        "ids",
        "processes",
        "conditions",
        "alertIds",
        "missing",
        "loadedCount",
        "total",
        "limit",
        "firstData",
        "newEnabled",
        "newRowsLocked",
    ):
        assert opened["loader"][name] == loader[name], name


def test_a_viewer_cutoff_save_is_refused_with_the_grade_text(
    app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """등급 밑 Cut-off 저장 — 403 과 지금 refusal_text 글(튜플 repr 이 아님)."""
    from capa_simulation.auth import grades

    _status, body = _call(app, "GET", "/equipment/cutoff")
    data = body["data"]
    monkeypatch.setattr(grades, "caller", lambda: grades.Caller(grades.VIEWER))
    status, refused = _call(
        app, "PUT", "/equipment/cutoff", {"rows": data["rows"], "fingerprint": data["fingerprint"]}
    )
    assert status == 403 and refused["error"] == "grade", refused
    assert refused["message"] == grades.refusal_text("equipment.cutoff")


def test_an_unreadable_equipment_db_gives_the_error_place_and_the_locked_settings_box(
    app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """서버가 뜬 뒤 설비 DB 를 읽지 못한 회차(다른 프로세스가 쥔 잠김 등 — 지금 화면 머리의
    `BOOTSTRAP_ERRORS` 갈래): 「데이터 Error」 자리 · EQ-09 사건 알림(「설비 현황을 준비하지
    못했습니다. …」) · 잠긴 「가용설비 설정」 상자(풍선 `LOCKED_HELP`)만 — 탭 재료 · Cut-off
    팝업 재료는 없다. 콘솔에 요청 실패가 남지 않게 200 이다."""
    import duckdb

    from capa_simulation.api import space_editor
    from capa_simulation.components.equipment_settings_dialog import LOCKED_HELP

    def locked(path: str) -> Any:
        raise duckdb.IOException(f'IO Error: Could not set lock on file "{path}": Conflicting lock')

    monkeypatch.setattr(space_editor, "open_session", locked)
    blocks = _blocks(app)
    assert blocks["available_equipment_status/error"] == {
        "code": "EQ-09",
        "mark": "데이터 Error",
        "next": "Alarm 확인 필요",
    }
    assert blocks["available_equipment_status/settings"] == {
        "title": "가용설비 설정",
        "help": LOCKED_HELP,
        "locked": True,
    }
    (note,) = blocks["available_equipment_status/alerts"]["items"]
    assert note["code"] == "EQ-09", note
    assert note["short"].startswith("가용설비 현황을 준비하지 못했습니다(설비 DB)"), note
    assert note["full"].startswith("설비 현황을 준비하지 못했습니다. "), note
    assert "available_equipment_status/cutoff" not in blocks
    assert not any(key.startswith("available_equipment_status@") for key in blocks), blocks.keys()
    # 보는 탭 몫(질의 `tab`)도 같은 오류 자리 하나다.
    for tab in view.TABS:
        assert _blocks(app, f"?tab={tab}") == blocks, tab
    # 기억한 탭(Preference · 「Static 대비 일정」)이 같이 연 요청도 콘솔 · 둘째 알림 없이 200.
    status, body = _call(app, "POST", "/equipment/manual-downtime/draft")
    assert status == 200 and body["data"] == {"unreadable": True}, body
    from capa_simulation.api import availability_gap_view

    gap = Starlette(
        routes=[Mount("/api/v1", app=Starlette(routes=list(availability_gap_view.ROUTES)))],
        middleware=[Middleware(RequestIdentityGate)],
    )
    status, body = _call(gap, "GET", availability_gap_view.GAP_PATH)
    assert status == 200 and body["data"]["blocks"] == {}, body
    # 기억한 탭이 Summary › Main 이고 볼 내용이 가용대수 밖(호기 현황 등)이면 같이 뜬 Main 따로
    # 창구 요청도 200 · 빈 덩이(7차 반박 D2 — 고침 앞 EquipmentUnreadable 로 500).
    from urllib.parse import urlencode

    from capa_simulation.api import equipment_main_view

    main = Starlette(
        routes=[Mount("/api/v1", app=Starlette(routes=list(equipment_main_view.ROUTES)))],
        middleware=[Middleware(RequestIdentityGate)],
    )
    for question in ("호기 현황", "비가동 호기", "Qual 일정", "단계 전환"):
        target = f"{equipment_main_view.MAIN_PATH}?{urlencode({'question': question})}"
        status, body = _call(main, "GET", target)
        assert status == 200 and body["data"]["blocks"] == {}, (question, body)
        assert body["data"]["meta"]["equipment"] is None, body


def test_the_cutoff_filter_labels_are_the_screen_option_text(app: Any) -> None:
    """「표 보기 ▾」 공정 거름 선택지 글자 — 지금 `render_table_view_controls(value_labels=…)` 의
    `unique_format_func`(표시명이 없으면 빈 사전 — 글자 = 원본)."""
    status, body = _call(app, "GET", "/equipment/cutoff")
    assert status == 200, body
    data = body["data"]
    assert data["filter_labels"] == {}, data["filter_labels"]
    assert [row["공정"] for row in data["rows"]] == ["Mold"]
    # 표시명이 있으면 원본 → 보이는 글자, 다른 선택지와 겹친 표시명은 「표시명 (원본)」(빈 값은
    # 선택지 밖).
    from types import SimpleNamespace

    from capa_simulation.components.process_labels import ProcessLabels

    opened = SimpleNamespace(labels=ProcessLabels(labels={"DA2": "DA", "Mold": "몰드"}))
    assert view._filter_labels(opened, ["DA", "DA2", " ", "Mold", "DA"]) == {  # type: ignore[arg-type]
        "DA": "DA",
        "DA2": "DA (DA2)",
        "Mold": "몰드",
    }


def test_the_preference_table_lists_the_saved_processes_by_the_period_months(app: Any) -> None:
    """지금 test_equipment_pages 의 「Preference 탭은 저장본 공정을 조회기간 달로」 — Preference
    표의 행은 저장본의 공정(지금 `manual_tab_processes` — 정렬 · 앞뒤 공백 뗌), 열은 사이드바
    조회기간의 달이다(요청 조회기간 2026-07 ~ 09)."""
    table = _blocks(app, "?from=2026-07&to=2026-09")[
        "available_equipment_status@Preference/downtime.table"
    ]
    assert [column["name"] for column in table["columns"]] == ["공정", "202607", "202608", "202609"]
    from capa_simulation.api import space_editor
    from capa_simulation.services.monthly_equipment_availability import processes_in

    snapshot = space_editor.open_session(str(settings.EQUIPMENT_DUCKDB_PATH)).snapshot
    assert snapshot is not None
    baseline, equipment, _ = snapshot.calculation_frames()
    expected = sorted({str(name).strip() for name in processes_in(equipment, baseline)})
    assert [row[0]["value"] for row in table["rows"]] == expected


def test_the_manual_downtime_caption_is_plain_text(app: Any) -> None:
    """입력 비가동 제목 줄 캡션은 평문이다 — 저장자 · 메모에 구두점(「a_b」 · 「(26.11-v2)」 ·
    「x*y」)이 있어도 새 화면 줄(평글로 그림)에 사람 글 막음 역빗금이 실리지 않고, 지금 캡션
    (마크다운)이 그리는 글자 그대로다."""
    saved_by, note = "DEMO a_b", "금형 반영 (26.11-v2) v1.2-A x*y"
    DuckDBEquipmentRepository(settings.EQUIPMENT_DUCKDB_PATH).save_manual_downtime(
        {("Mold", 202607): 1.0},
        processes=["Mold"],
        months=[202607],
        expected_version=0,
        saved_by=saved_by,
        note=note,
    )
    clear_manual_downtime_cache()
    caption = _blocks(app)["available_equipment_status@Preference/downtime.caption"]["items"][0]
    assert f"{saved_by} · {note}" in caption and "\\" not in caption, caption


def test_an_unreadable_equipment_db_does_not_fail_the_master_draft_open(
    master_app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """같은 회차에 먼저 뜬 설비 마스터의 편집본 열기 — 콘솔에 요청 실패 · 둘째 알림을 남기지 않게
    200 + `unreadable` 만(알림은 화면 값 창구의 EQ-09 하나)."""
    import duckdb

    from capa_simulation.api import space_editor

    def locked(path: str) -> Any:
        raise duckdb.IOException(f'IO Error: Could not set lock on file "{path}": Conflicting lock')

    monkeypatch.setattr(space_editor, "open_session", locked)
    status, body = _call(master_app, "POST", "/equipment/drafts")
    assert status == 200 and body["data"] == {"unreadable": True}, body


def test_an_unreadable_reopen_refuses_with_the_wrapped_text_only(
    master_app: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """저장 · 버리기 뒤 다시 열기(`_reopened` → `open_draft`)가 설비 DB 를 못 읽으면 그 거절 본문
    (`answer_refusal` — 503 · `unreadable`)은 지금 화면 머리(EQ-09)와 같은 감싸개 글만 싣고, DuckDB
    날 원문은 서버 로그로만 간다."""
    import duckdb

    from capa_simulation.api import equipment_drafts, space_editor
    from capa_simulation.page_bootstrap import OPEN_FAILED_LEAD, bootstrap_error_message

    raw = 'IO Error: Cannot open file "/demo/elsewhere/raw-origin.duckdb": RAWMARK-5c1'
    failure = duckdb.IOException(raw)

    def broken(_path: str) -> Any:
        raise failure

    monkeypatch.setattr(space_editor, "open_session", broken)
    equipment = settings.EQUIPMENT_DUCKDB_PATH.resolve()
    with caplog.at_level("WARNING", logger=equipment_drafts.__name__):
        with pytest.raises(equipment_drafts.DraftError) as caught:
            equipment_drafts.open_draft({})
    error = caught.value
    assert (error.status, error.code) == (503, equipment_drafts.UNREADABLE)
    assert error.message == "설비 현황을 준비하지 못했습니다. " + bootstrap_error_message(
        failure, database_paths=(equipment,), markdown=False
    )
    refused = json.loads(bytes(equipment_drafts.answer_refusal(error).body))
    assert refused["message"] == error.message
    assert OPEN_FAILED_LEAD in error.message and f"`{equipment}`" in error.message
    assert "RAWMARK-5c1" not in error.message and "raw-origin" not in error.message
    assert "RAWMARK-5c1" in caplog.text, "날 원문은 서버 로그(개발자 진단)에 남는다"
