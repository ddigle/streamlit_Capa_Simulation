# Purpose: 새 서버 공정 Capa 상세 창구가 지금 화면과 같은 글 · 덩이 · 거절 · 파일로 답하는지 지킨다.

"""새 서버 공정 Capa 상세 창구(`api.process_detail_view`).

- 화면 글(카드 이름 · 머리 배지 · 풍선)은 화면 파일(`app_pages/process_capa_detail.py` — import 하면
  화면을 그림)의 상수를 떼어 와 견준다(두 벌의 그물).
- 창구는 내장 시드로 첫 공식버전을 스스로 세운 빈 저장소에서 끝까지 부른다. 설비 DB 가 비어 있어
  설비 일정이 서지 않는 갈래(① 만 · PD-01 · 호기 CSV 없음)를 탄다. 설비 일정이 서는 갈래와 지금
  화면과의 값 같음은 지문 대조(`scripts/fp_registry.json` 의 이 화면 덩이)가 합성 검수 표본으로
  본다.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, process_detail_view
from capa_simulation.api.host import create_host

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PAGE = PROJECT_ROOT / "app_pages" / "process_capa_detail.py"
VIEW = "/api/v1/views/process-capa-detail"


def _page_constants() -> dict[str, Any]:
    tree = ast.parse(PAGE.read_text(encoding="utf-8"))
    out: dict[str, Any] = {}
    for node in tree.body:
        if not (isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)):
            continue
        try:
            out[node.targets[0].id] = ast.literal_eval(node.value)
        except ValueError:
            continue
    return out


def test_screen_texts_match_the_page_file() -> None:
    constants = _page_constants()
    for name in (
        "CARD_LABEL",
        "OFFICIAL_BADGE",
        "HOME_RATE_TOLERANCE",
        "SHORTENING_LINK_OFFICIAL_HELP",
        "UPEH_SCOPE_HELP",
        "INVERSE_HELP",
        "INVERSE_NONE_MARK",
        "INVERSE_NONE_HELP",
    ):
        assert getattr(process_detail_view, name) == constants[name], name
    # 카드 아이콘은 화면 파일의 `:material/<이름>:` 꼴에서 이름만.
    assert constants["CARD_ICON"] == f":material/{process_detail_view.CARD_ICON}:"
    source = PAGE.read_text(encoding="utf-8")
    for text in (
        process_detail_view.NO_PROCESS_TEXT,
        process_detail_view.PRODUCT_FILTER_HELP.replace("\n", ""),
        process_detail_view.BACK_TO_SHORTENING_HELP,
    ):
        flat = "".join(part.strip().strip('"') for part in source.splitlines())
        assert text.replace(" ", "") in flat.replace(" ", ""), text


def test_registry_blocks_point_at_this_view() -> None:
    registry = json.loads((PROJECT_ROOT / "scripts" / "fp_registry.json").read_text("utf-8"))
    screen = next(item for item in registry["screens"] if item["id"] == "process_capa_detail")
    assert len(screen["blocks"]) >= 10
    for block in screen["blocks"]:
        api = block["api"]
        target = api.get("path") or f"/api/v1/views/{api['view']}"
        assert target in (
            f"/api/v1{process_detail_view.VIEW_PATH}",
            f"/api/v1{process_detail_view.ROUTE_FACTORS_PATH}",
        ), block["id"]
        assert block["today"] in ("free", "depends")


# --------------------------------------------------------------------------- 창구 끝-끝
@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """빈 저장소 — 첫 계산 요청이 내장 시드를 공식버전으로 세운다. 설비 DB 는 비어 있다."""
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("webdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _json(app: Any, target: str) -> tuple[int, dict[str, Any]]:
    response = http(app, "GET", target)
    return response.status, json.loads(response.body)


def _blocks(app: Any, query: str = "") -> dict[str, Any]:
    status, body = _json(app, f"{VIEW}{query}")
    assert status == 200, body
    return {
        key.removeprefix("process_capa_detail/"): value
        for key, value in body["data"]["blocks"].items()
    }


def test_the_view_serves_the_screen_blocks_without_a_schedule(host: Any) -> None:
    blocks = _blocks(host)
    assert blocks["title"] == {"items": ["공정 Capa 상세"]}
    for name in ("header", "kpis", "tools", "canvas.labels", "canvas.months", "canvas.frame"):
        assert name in blocks, name
    assert blocks["header"]["items"][0].startswith("**")
    assert "Static · Core Data" in blocks["header"]["items"][0]
    assert [item["label"] for item in blocks["kpis"]["items"]] == [
        "최저 확보율",
        "확보 기준 미달",
        "부족 원인",
        "대책",
    ]
    # 설비 일정이 서지 않으면 대책은 「일정 없음」, 그 자리는 마크 · 알림은 본문 PD-01 이 맨 앞.
    assert blocks["kpis"]["items"][3]["value"] == "일정 없음"
    assert blocks["absent"]["mark"] == "데이터 Error"
    codes = [note["code"] for note in blocks["alerts"]["items"]]
    assert codes[0] == "PD-01" and codes[-1] == "PD-04"
    assert "closing" not in blocks
    # 설비 일정이 서지 않으면 제약 시뮬레이션 링크는 자리를 지킨 채 꺼지고 풍선이 까닭(D11).
    link = blocks["links"]["constraint"]
    assert link["disabled"] is True and link["help"].startswith("설비 일정이 서야 엽니다 — ")
    for name in ("canvas.labels", "canvas.months"):
        chart = blocks[name]["chart"]
        assert chart["schema"] == "capa-figure/1" and chart["theme"] == "light"
    frame = blocks["canvas.frame"]
    months = frame["months"]
    assert months and frame["column_px"] > 0 and frame["header_height"] > 0
    # 근거 카드는 모든 달 몫(달 칸 누름 왕복 0), 여는 달이 지문 덩이다.
    assert sorted(blocks["evidence.months"]) == sorted(str(month) for month in months)
    entry = blocks["entry"]
    assert entry["month"] in months
    assert blocks["evidence"]["month"] == entry["month"]
    assert entry["process"] in [value for value, _label in entry["options"]]
    assert blocks["card.condition"]["items"][0] == "공정 상세 조건"
    rows = blocks["conditions"]["rows"]
    assert [row["slug"] for row in rows][:2] == ["scenario", "period"]
    assert rows[-1]["slug"] == "process"


def test_a_dark_theme_bakes_another_template(host: Any) -> None:
    light = _blocks(host)["canvas.months"]
    dark = _blocks(host, "?theme=dark")["canvas.months"]
    assert dark["chart"]["theme"] == "dark"
    # 색은 그림에 구워진다(칸 채움 · 글자색) — 자리 · 값은 같고 색만 다르다.
    assert [trace.get("type") for trace in dark["data"]] == [
        trace.get("type") for trace in light["data"]
    ]
    assert dark["data"] != light["data"]
    assert dark["layout"]["template"] != light["layout"]["template"]


def test_an_unknown_process_opens_the_default_and_sends_pd02(host: Any) -> None:
    default = _blocks(host)["entry"]["process"]
    blocks = _blocks(host, "?process=%EC%97%86%EB%8A%94%20%EA%B3%B5%EC%A0%95")
    assert blocks["entry"]["process"] == default
    assert "PD-02" in [note["code"] for note in blocks["alerts"]["items"]]


def test_a_month_outside_the_axis_opens_the_default_month_and_sends_pd03(host: Any) -> None:
    default = _blocks(host)["entry"]
    blocks = _blocks(host, f"?process={default['process']}&month=203912")
    assert blocks["entry"]["month"] == default["month"]
    assert "PD-03" in [note["code"] for note in blocks["alerts"]["items"]]


def test_collapsed_sections_and_the_product_toggle_reach_the_canvas(host: Any) -> None:
    opened = _blocks(host)
    folded = _blocks(host, "?collapsed=summary&expand=1")
    assert folded["tools"]["sections"]["opened"] == [
        section for section in ("dynamic", "downtime_effect", "units", "downtime")
    ]
    # ① 이 접히면(설비 일정 없음 — ② 도 없음) 제품별 소요대수는 쓰지 못한다.
    assert folded["tools"]["expand"]["disabled"] is True
    assert folded["canvas.frame"]["height"] < opened["canvas.frame"]["height"]


@pytest.mark.parametrize(
    ("query", "status", "error"),
    [
        ("?collapsed=nope", 422, "bad_query"),
        ("?basis=both", 422, "bad_query"),
        ("?units_view=x", 422, "bad_query"),
        ("?split=nope", 422, "bad_query"),
        ("?month=202713", 422, "bad_query"),
        ("?upeh=abc", 422, "bad_query"),
        ("?theme=blue", 422, "bad_theme"),
        ("?source=nope", 422, "bad_source"),
    ],
)
def test_the_view_refuses_with_a_readable_reason(
    host: Any, query: str, status: int, error: str
) -> None:
    got, body = _json(host, f"{VIEW}{query}")
    assert (got, body["error"]) == (status, error)
    assert body["message"]


def test_route_factors_answer_for_the_opening_month(host: Any) -> None:
    month = _blocks(host)["entry"]["month"]
    status, body = _json(host, f"{VIEW}/route-factors")
    assert status == 200
    blocks = body["data"]["blocks"]
    assert blocks["process_capa_detail/route_factors.meta"]["month"] == month
    table = blocks.get("process_capa_detail/route_factors")
    if table is not None:
        assert table["columns"] and all(
            set(cell) == {"value", "text"} for row in table["rows"] for cell in row
        )
    got, refused = _json(host, f"{VIEW}/route-factors?at=203912")
    assert (got, refused["error"]) == (422, "bad_month")


def test_the_sheet_downloads_and_the_unit_csv_needs_a_schedule(host: Any) -> None:
    response = http(host, "GET", f"{VIEW}/sheet.xlsx")
    assert response.status == 200
    disposition = response.header("content-disposition") or ""
    assert disposition.startswith("attachment; filename*=UTF-8''process_capa_detail_")
    assert disposition.endswith(".xlsx")
    assert response.body[:2] == b"PK"
    status, body = _json(host, f"{VIEW}/units.csv")
    assert (status, body["error"]) == (409, "no_schedule")


def test_an_upeh_assumption_adds_the_badge_reset_and_effect_line(host: Any) -> None:
    card = _blocks(host)["card.condition"]
    if not card["upeh"].get("options"):
        pytest.skip("시드 조회기간에 이번 달 이후의 달이 없다 — 가정을 걸 구간이 없음")
    before = _blocks(host)["kpis"]
    blocks = _blocks(host, "?upeh=110")
    assert ":orange-badge[UPEH 가정 110%" in blocks["header"]["items"][0]
    # 가정 프레임이 공식 확보율 칸에 새지 않는다 — 다시 100% 로 열면 KPI 가 처음 그대로.
    assert _blocks(host, "?upeh=100")["kpis"] == before
    assert "100% 로" in blocks["card.condition"]["items"]
    assert blocks["effect"]["icon"] == "science"
    # 범위 밖은 지금 칸처럼 가까운 끝으로.
    assert _blocks(host, "?upeh=300")["card.condition"]["upeh"]["percent"] == 150


def test_the_query_parsers_keep_browser_values() -> None:
    ask = process_detail_view.parse_ask(
        {"process": " P ", "month": "202703", "from": "shortening", "target": "1.1", "h_rate": "1"}
    )
    assert (ask.process, ask.month, ask.source) == ("P", 202703, "shortening")
    assert ask.card == {"target": "1.1"} and ask.home == {"h_rate": "1"}
    options = process_detail_view.parse_options(
        {"collapsed": "units, downtime", "expand": "1", "upeh": "79", "upeh_from": "2027-01"}
    )
    assert options.collapsed == frozenset({"units", "downtime"})
    assert options.expand is True and options.upeh_percent == 80 and options.upeh_start == 202701
