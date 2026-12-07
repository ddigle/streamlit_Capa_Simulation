# Purpose: 새 서버 Static Capa 창구가 지금 화면과 같은 규칙 · 글 · 알림으로 덩이를 내는지 지킨다.

"""새 서버 Static Capa 창구(`api.static_capa_view` · `api.calc_entry` · `api.cell_text`).

- 화면 쪽 규칙 셋과 글은 화면 파일(`app_pages/static_capa.py` — import 하면 화면을 그림)에서 함수 ·
  상수를 떼어 와 견준다(두 벌의 그물).
- ST-01 · GL-02 알림은 지금 함수(`alert_uncounted_demand` · `render_schema_ahead_warning`)가 내는
  표지를 붙잡아 새 서버가 지은 칸과 견준다.
- 칸 글은 지문 도구의 브라우저 흉내(`scripts/fp_core.py`)와 같아야 한다 — 반이 걸린 값까지.
- 창구는 내장 시드로 첫 공식버전을 스스로 세운 빈 저장소에서 끝까지 부른다(첫 계산 요청의
  부트스트랩).
"""

from __future__ import annotations

import ast
import csv
import datetime
import io
import json
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
from asgi_driver import http

from capa_simulation import alerts, settings
from capa_simulation.api import calc_entry, cell_text, shell_status, static_capa_view
from capa_simulation.api.host import create_host

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PAGE = PROJECT_ROOT / "app_pages" / "static_capa.py"
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import fp_core  # noqa: E402


def _page_tree() -> ast.Module:
    return ast.parse(PAGE.read_text(encoding="utf-8"))


def _page_function(name: str) -> Callable[..., Any]:
    """화면 파일은 import 하면 화면을 그리므로 함수 하나만 떼어 실행한다."""
    from capa_simulation.services.month_columns import month_label

    node = next(
        item
        for item in _page_tree().body
        if isinstance(item, ast.FunctionDef) and item.name == name
    )
    namespace: dict[str, Any] = {"np": np, "pd": pd, "month_label": month_label}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(PAGE), "exec"), namespace)
    function: Callable[..., Any] = namespace[name]
    return function


def _page_constants() -> dict[str, Any]:
    return {
        node.targets[0].id: node.value.value
        for node in _page_tree().body
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and isinstance(node.value, ast.Constant)
    }


def _shortfalls() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "생산계획년월": [202612, 202612, 202702],
            "공정": ["Process-A", "Process-B", "Process-A"],
            "확보율": [0.9625, np.nan, 1.125],
            "가용대수": [32.25, 6.0, 20.0],
            "소요대수": [33.3, 7.9, 19.2],
            "경고기준 필요대수": [2.0, 2.0, np.nan],
            "확보기준 추가대수": [3.0, 1.0, 2.0],
            "확보목표 총 필요대수": [5.0, 3.0, 2.0],
        },
        index=[7, 3, 11],
    )


# --------------------------------------------------------------------------- 두 벌 그물
def test_screen_rules_match_the_page_file() -> None:
    frame = _shortfalls()
    for warning in (True, False):
        mine = static_capa_view.display_shortfalls(frame, warning_section=warning)
        theirs = _page_function("_display_shortfalls")(frame, warning_section=warning)
        pd.testing.assert_frame_equal(mine, theirs)
    for column in ("경고기준 필요대수", "확보목표 총 필요대수", "확보기준 추가대수"):
        assert static_capa_view.monthly_peak(frame, column) == _page_function("_monthly_peak")(
            frame, column
        )
        assert static_capa_view.monthly_peak(frame.iloc[0:0], column) == 0
    for rates in ([], [0.5, 1.12], [None, float("inf"), 0.3]):
        series = pd.Series(rates, dtype="float64")
        assert static_capa_view.bar_top(series, secure_threshold=1.1) == _page_function("_bar_top")(
            series, secure_threshold=1.1
        )


def test_screen_texts_and_headings_match_the_page_file() -> None:
    constants = _page_constants()
    for name in (
        "WARNING_EMPTY_TEXT",
        "SECURE_EMPTY_TEXT",
        "SHORTFALL_TABLE_MAX_HEIGHT_PX",
        "SHORTFALL_TABLE_CONTENT_ROWS",
    ):
        assert getattr(static_capa_view, name) == constants[name], name
    source = PAGE.read_text(encoding="utf-8")
    for icon, text, badge, color in static_capa_view.HEADINGS.values():
        assert f'"#### :material/{icon}: {text} :{color}-badge[{badge}]"' in source
    for name, label, _kind in static_capa_view.WARNING_COLUMNS:
        if name != label:
            assert f'"{label}"' in source
    for name, _label, _kind in static_capa_view.BASE_COLUMNS + static_capa_view.WARNING_COLUMNS:
        width = static_capa_view.COLUMN_WIDTHS.get(name, "small")
        pattern = rf'"{name}": [\w.]+\((?:[^()]|\([^()]*\))*?width="{width}"'
        assert re.search(pattern, source), (name, width)
    assert f'condition_card("{static_capa_view.THRESHOLD_CARD_LABEL}"' in source
    assert f'icon=":material/{static_capa_view.THRESHOLD_CARD_ICON}:"' in source
    assert f'empty_message="{static_capa_view.EMPTY_DEMAND_MESSAGE}"' in source


def _page_metric_cards() -> list[tuple[str, ast.expr | None]]:
    """화면 파일의 지표 카드 차례 — (이름표, tone 식). 맨 `st.metric` 은 tone 이 없다(평상)."""
    cards: list[tuple[int, str, ast.expr | None]] = []
    for node in ast.walk(_page_tree()):
        if not isinstance(node, ast.Call) or not node.args:
            continue
        func = node.func
        name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
        if name not in ("render_status_metric", "metric"):
            continue
        label = node.args[0]
        assert isinstance(label, ast.Constant), ast.unparse(node)
        tone = next((kw.value for kw in node.keywords if kw.arg == "tone"), None)
        cards.append((node.lineno, str(label.value), tone))
    return [(label, tone) for _line, label, tone in sorted(cards, key=lambda card: card[0])]


@pytest.mark.parametrize("rows", [0, 1, 3])
def test_metric_tones_follow_the_page_file_and_status_metric(rows: int) -> None:
    """지표 카드 상태색(tone)은 새 서버에 다시 지은 규칙이다 — 화면 파일의 tone 식을 같은 표로
    풀어 서버 값과 견주고, `_shortage_tone` 은 `status_metric.shortage_tone` 과 묶는다(D2)."""
    from capa_simulation.components.status_metric import shortage_tone

    for count in (0, 1, 7):
        assert static_capa_view._shortage_tone(count) == shortage_tone(count)
    frame = _shortfalls().iloc[:rows]
    cards = dict(_page_metric_cards())
    namespace = {
        "warning_shortfalls": frame,
        "secure_shortfalls": frame,
        "shortage_tone": shortage_tone,
        "len": len,
        "int": int,
    }
    served = static_capa_view.warning_metrics(frame) + static_capa_view.secure_metrics(frame)
    assert [item["label"] for item in served] == [label for label, _tone in _page_metric_cards()]
    for item in served:
        expression = cards[item["label"]]
        expected = (
            None
            if expression is None
            else eval(compile(ast.Expression(expression), str(PAGE), "eval"), {}, namespace)
        )
        assert item.get("tone") == expected, item["label"]


def test_uncounted_demand_note_matches_the_current_alert(monkeypatch: pytest.MonkeyPatch) -> None:
    from capa_simulation.components import required_exclusion_notice as notice
    from capa_simulation.components.state_alerts import AlertScope
    from capa_simulation.services.required_equipment import RequiredExclusionCounts

    captured: list[dict[str, Any]] = []
    monkeypatch.setattr(alerts, "state", lambda code, **kwargs: captured.append(kwargs))
    table = {
        "title": "t",
        "columns": ["a"],
        "rows": [[1]],
        "total": 1,
        "file": "f.csv",
        "shown": {},
        "help": {},
    }
    lists = [notice.ExclusionList("t", pd.DataFrame(), (), "f.csv", "k", {}, table)]  # type: ignore[arg-type]
    scope = static_capa_view.PeriodScope(
        {"token": "pristine-1", "period": [202601, 202612]}, "S · r1"
    )
    for counts, carried in (
        (RequiredExclusionCounts(8, 2, 21, 3, 1), lists),
        (RequiredExclusionCounts(), []),
        (RequiredExclusionCounts(0, 1, 0), [lists[0]._replace(table=None)]),
    ):
        captured.clear()
        notice.alert_uncounted_demand(
            counts,
            code="ST-01",
            scope=AlertScope(scope.scope, scope.label),
            scope_name=notice.PERIOD_SCOPE,
            lists=carried,
        )
        expected = alerts.state_note("ST-01", **captured[0], pageless=True)
        mine = static_capa_view.uncounted_demand_note(counts, scope=scope, lists=carried)
        for field in (
            "code",
            "kind",
            "level",
            "active",
            "short",
            "full",
            "scope_label",
            "fp",
            "scope",
            "tables",
        ):
            assert mine.get(field) == expected.get(field), field


def test_schema_ahead_note_matches_the_current_alert(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from capa_simulation import page_bootstrap
    from capa_simulation.persistence import cache as persistence_cache
    from capa_simulation.persistence._migration_core import SchemaAheadOfCode

    for notice in (None, SchemaAheadOfCode("시뮬레이션 DB", 99, 41)):
        captured: list[tuple[str, dict[str, Any]]] = []

        def record(code: str, sink: list[tuple[str, dict[str, Any]]] = captured, **kw: Any) -> None:
            sink.append((code, kw))

        monkeypatch.setattr(alerts, "state", record)
        page_bootstrap.render_schema_ahead_warning(notice, code="GL-02")
        code, kwargs = captured[0]
        expected = alerts.state_note(code, **kwargs, pageless=True)

        class _Repo:
            schema_ahead = notice

        monkeypatch.setattr(persistence_cache, "get_scenario_repository", lambda _db: _Repo())
        assert shell_status.schema_ahead_note(str(tmp_path / "x.duckdb")) == dict(expected)


# --------------------------------------------------------------------------- 칸 글
_HALVES = [32.25, 0.05, 0.15, 2.5, 33.300000001807014, 18.55670104058543, 1e-9, 0.0, 120.45]


@pytest.mark.parametrize("value", [*_HALVES, 2.9, -0.25, None, float("nan")])
def test_cell_text_equals_the_browser_model(value: float | None) -> None:
    """반이 걸린 값에서도 지문 도구의 브라우저 흉내(sprintf-js · percent 막대)와 같은 글이다."""
    assert cell_text.fixed_unit(value, 1, "대") == fp_core.printf_cell(value, "%.1f대")
    assert cell_text.integer_unit(value, "대") == fp_core.printf_cell(value, "%d대")
    percent = {"type_config": {"type": "progress", "format": "percent"}}
    if value is None or not (value == value):  # 빈 값
        assert cell_text.percent(value) == ""
    else:
        assert cell_text.percent(value / 100) == fp_core.browser_cell_text(value / 100, percent)


def test_half_values_round_away_from_zero_like_the_browser() -> None:
    assert cell_text.fixed_unit(32.25, 1, "대") == "32.3대"  # 파이썬 `%.1f` 는 「32.2」
    assert cell_text.integer_unit(2.9, "대") == "2대"
    assert cell_text.percent(0.961) == "96.10%"
    assert cell_text.percent(float("inf")) == ""


# --------------------------------------------------------------------------- 계산 입구
@pytest.mark.parametrize(
    ("raw", "kind", "ident"),
    [
        ("", "official", None),
        (None, "official", None),
        ("revision:ab-1", "revision", "ab-1"),
        ("draft:z9", "draft", "z9"),
    ],
)
def test_parse_source_reads_three_kinds(raw: str | None, kind: str, ident: str | None) -> None:
    ref = calc_entry.parse_source(raw)
    assert (ref.kind, ref.ident) == (kind, ident)


@pytest.mark.parametrize("raw", ["revision:", "draft:a b", "latest", "revision:../x"])
def test_parse_source_refuses_other_shapes(raw: str) -> None:
    with pytest.raises(calc_entry.SourceError) as caught:
        calc_entry.parse_source(raw)
    assert caught.value.status == 422


# --------------------------------------------------------------------------- 창구 끝-끝
@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """빈 저장소 — 첫 계산 요청이 내장 시드를 공식버전으로 세운다(운영 서버 아님)."""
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


def test_the_view_serves_registry_blocks_from_a_seeded_store(host: Any) -> None:
    status, body = _json(host, "/api/v1/views/static-capa?today=2026-11-02")
    assert status == 200
    data = body["data"]
    blocks = data["blocks"]
    for name in (
        "title",
        "conditions",
        "card.threshold",
        "alerts",
        "warning.heading",
        "secure.heading",
        "warning.metrics",
        "secure.metrics",
    ):
        assert f"static_capa/{name}" in blocks, name
    for section in ("warning", "secure"):
        assert (f"static_capa/{section}.table" in blocks) != (
            f"static_capa/{section}.empty" in blocks
        )
    assert blocks["static_capa/title"] == {"items": ["Static Capa"]}
    assert blocks["static_capa/card.threshold"]["items"][0] == "판정 기준"
    # 질의 today 는 아직 쓰지 않는다 — 서버가 본 업무 오늘을 적는다(D3). DB 정체는 지문 판만.
    assert data["meta"]["today"] == datetime.date.today().isoformat()
    assert data["meta"]["input"] is None
    assert len(data["meta"]["period"]) == 2
    from capa_simulation.scenario_state import is_pristine_content_token

    assert is_pristine_content_token(body["versions"]["content_token"])
    rows = blocks["static_capa/conditions"]["rows"]
    assert [row["slug"] for row in rows] == ["scenario", "period"]
    assert rows[1]["status"]["icon"] in ("check_circle", "block")


def test_the_fingerprint_host_reports_the_db_it_opened(host: Any, tmp_path: Path) -> None:
    """지문 판(`input_identity=True`)은 기동 때 연 두 DB 의 바이트 정체를 응답 meta.input 에
    싣는다 — 지문 도구의 입력 정체와 같은 셈이어야 머리 대조가 뜻이 있다(D3). 정체는 서버 시작
    마이그레이션(L38) **앞** 바이트다 — 지문 도구가 넘기기 전에 잰 값과 맞는다."""
    import shutil

    import duckdb
    import fp_service

    from capa_simulation.api.app import remember_input
    from capa_simulation.api.host import database_identity

    folder = tmp_path / "db"
    folder.mkdir()
    shutil.copy2(settings.DUCKDB_PATH, folder / "capa_simulation.duckdb")
    duckdb.connect(str(folder / "equipment_availability.duckdb")).close()
    sim, eq = folder / "capa_simulation.duckdb", folder / "equipment_availability.duckdb"
    expected = fp_service.input_identity(sim, eq)
    assert database_identity(sim, eq) == expected
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    try:
        app = create_host(tmp_path, data_dir=folder, input_identity=True)
        status, body = _json(app, "/api/v1/shell/manifest")
        assert status == 200 and body["data"]["meta"]["input"] == expected
    finally:
        remember_input(None)
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before


def test_the_view_answers_the_same_for_an_explicit_revision(host: Any) -> None:
    _status, first = _json(host, "/api/v1/views/static-capa")
    revision = first["versions"]["revision_id"]
    status, again = _json(host, f"/api/v1/views/static-capa?source=revision:{revision}")
    assert status == 200
    assert again["data"]["blocks"] == first["data"]["blocks"]


@pytest.mark.parametrize(
    ("target", "status", "error"),
    [
        ("/api/v1/views/static-capa?source=draft:nope", 404, "draft_not_found"),
        ("/api/v1/views/static-capa?source=revision:0000", 404, "revision_not_found"),
        ("/api/v1/views/static-capa?source=nope", 422, "bad_source"),
        ("/api/v1/views/static-capa?from=2026-13", 422, "bad_month"),
    ],
)
def test_the_view_refuses_with_a_readable_reason(
    host: Any, target: str, status: int, error: str
) -> None:
    got, body = _json(host, target)
    assert (got, body["error"]) == (status, error)
    assert body["message"]


def _toolbar_csv(frame: Any, section: str) -> bytes:
    """지금 표 도구 막대 내려받기 파일 꼴(머리는 프레임 열 이름, 칸은 원래 값 — 공정 원본 · 확보율
    원값, BOM · LF) — 옛 창구 `shortfalls.csv` 가 짓던 바이트를 시험이 짓는다(그 창구는 걷었다)."""
    import math

    def value(item: Any) -> Any:
        if item is None:
            return ""
        if isinstance(item, float):
            if math.isnan(item):
                return ""
            return int(item) if item.is_integer() else repr(item)
        return item

    view = static_capa_view
    tail = view.WARNING_COLUMNS if section == "warning" else view.SECURE_COLUMNS
    spec = view.BASE_COLUMNS + tail
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow([name for name, _label, _kind in spec])
    shown = static_capa_view.display_shortfalls(frame, warning_section=section == "warning")
    for record in shown.itertuples(index=False, name=None):
        writer.writerow([value(item) for item in record])
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def test_the_old_shortfall_csv_channel_is_gone(host: Any) -> None:
    """부족 표 내려받기는 표 CSV 창구 하나다 — 옛 창구 `/views/static-capa/shortfalls.csv` 는
    걷었다."""
    old = "/api/v1/views/static-capa/shortfalls.csv?section=warning"
    assert http(host, "GET", old).status == 404


def test_the_toolbar_csv_follows_the_screen_order_through_the_table_channel(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """부족 표 덩이는 표 CSV 창구 자리(`csv` · `csv_sum`)를 싣는다.

    그 창구가 짓는 줄은 지금 막대 내려받기 파일(`_toolbar_csv` 와 같은 바이트)을 줄마다
    낸다 — 화면은 제 정렬 차례로 잇는다. 시드 저장소에는 부족 줄이 없어 계산 결과에 합성
    부족 표를 끼운다(두 창구가 같은 계산을 부른다)."""
    import dataclasses
    from urllib.parse import quote, urlencode

    original = static_capa_view.compute

    def with_shortfalls(source: Any, selected: Any) -> Any:
        done = original(source, selected)
        return dataclasses.replace(done, warning=_shortfalls(), secure=_shortfalls())

    monkeypatch.setattr(static_capa_view, "compute", with_shortfalls)
    status, body = _json(host, "/api/v1/views/static-capa")
    assert status == 200
    block = body["data"]["blocks"]["static_capa/warning.table"]
    assert block["csv"] is True and isinstance(block["csv_sum"], str)
    query = urlencode(
        {
            "src": "/views/static-capa",
            "ptr": "/blocks/static_capa~1warning.table",
            "sum": block["csv_sum"],
        },
        quote_via=quote,
    )
    got, lines = _json(host, f"/api/v1/tables/csv?{query}")
    assert got == 200
    joined = lines["data"]["head"] + "".join(lines["data"]["rows"])
    # 경고 표 처음 차례는 모자란 대수 큰 순(개편 views-15 — 「정렬 없음」 내려받기도 그 차례).
    first_order = static_capa_view.worst_first(_shortfalls())
    assert joined.encode("utf-8") == _toolbar_csv(first_order, "warning")
    assert len(lines["data"]["rows"]) == len(block["rows"]) == 3
    # 줄은 덩이 줄과 같은 차례다 — 화면이 「가용대수」 내림으로 정렬해 이으면 첫 줄이
    # 가장 큰 가용대수다.
    order = sorted(
        range(len(block["rows"])), key=lambda index: -float(block["rows"][index][3]["value"])
    )
    first = next(csv.reader(io.StringIO(lines["data"]["rows"][order[0]])))
    assert float(first[3]) == 32.25


def test_shell_status_draws_the_header_and_neutral_conditions(host: Any) -> None:
    status, body = _json(host, "/api/v1/shell/status")
    assert status == 200
    data = body["data"]
    assert data["header"]["top"] and data["header"]["bottom"]
    assert data["conditions"]["rows"][1]["status"]["text"].startswith("선택 · ")
    assert len(data["credits"]) == 2
    notes = data["blocks"]["shell/alerts"]["items"]
    assert [note["code"] for note in notes] == ["GL-02"]
    assert notes[0]["active"] is False


def test_empty_result_boxes_say_so_in_one_plain_line(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """두 결과 상자가 비면 표 덩이 대신 「…이 없습니다」 평문 한 줄 덩이가 선다(AMB-02 (가))."""
    from capa_simulation.services import securement_rate

    def emptied(rate: pd.DataFrame, **kwargs: Any) -> tuple[pd.DataFrame, pd.DataFrame]:
        warning, secure = original(rate, **kwargs)
        return warning.iloc[0:0], secure.iloc[0:0]

    original = securement_rate.build_securement_shortfall_tables
    monkeypatch.setattr(securement_rate, "build_securement_shortfall_tables", emptied)
    status, body = _json(host, "/api/v1/views/static-capa")
    blocks = body["data"]["blocks"]
    assert status == 200
    assert blocks["static_capa/warning.empty"] == {"items": [static_capa_view.WARNING_EMPTY_TEXT]}
    assert blocks["static_capa/secure.empty"] == {"items": [static_capa_view.SECURE_EMPTY_TEXT]}
    assert "static_capa/warning.table" not in blocks and "static_capa/secure.table" not in blocks
    assert blocks["static_capa/warning.metrics"]["items"][0] == {
        "label": "미달 공정·월",
        "value": "0건",
        "tone": "neutral",
    }


@pytest.mark.parametrize(
    ("capacity_fails", "status_icon", "status_text"),
    [
        pytest.param(False, "check_circle", "적용 · ", id="확보율 단계 오류는 적용을 둠"),
        pytest.param(True, "block", "계산 멈춤", id="계산 자체가 멈추면 계산 멈춤"),
    ],
)
def test_a_stop_follows_the_page_flow_and_sends_st20(
    host: Any,
    monkeypatch: pytest.MonkeyPatch,
    capacity_fails: bool,
    status_icon: str,
    status_text: str,
) -> None:
    """화면 파일과 같은 멈춤 갈래 — 오류 덩이 · ST-20 사건 알림 · 조회기간 표지."""
    from capa_simulation.components.data_error_mark import data_error_note
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.services import simulation_cache

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("시험용 확보율 오류")

    def capacity(*_args: Any, **_kwargs: Any) -> bool:
        if capacity_fails:
            raise ValueError("시험용 계산 멈춤")
        return True

    monkeypatch.setattr(simulation_cache, "get_scenario_securement_rate", broken)
    monkeypatch.setattr(simulation_cache, "check_scenario_capacity", capacity)
    status, body = _json(host, "/api/v1/views/static-capa")
    blocks = body["data"]["blocks"]
    assert status == 200
    message = bootstrap_error_message(
        ValueError("시험용 계산 멈춤" if capacity_fails else "시험용 확보율 오류")
    )
    assert blocks["static_capa/error"]["message"] == message
    assert blocks["static_capa/error"]["mark"] == "데이터 Error"
    assert blocks["static_capa/error"]["next"] == "Alarm 확인 필요"
    assert blocks["static_capa/error"]["line"] is None
    [note] = blocks["static_capa/alerts"]["items"]
    expected = data_error_note(message, code="ST-20")
    for field in ("code", "kind", "level", "short", "full", "id"):
        assert note.get(field) == expected.get(field), field
    period = blocks["static_capa/conditions"]["rows"][1]["status"]
    assert period["icon"] == status_icon and period["text"].startswith(status_text)
    assert "static_capa/warning.table" not in blocks


def test_a_threshold_read_failure_stops_like_the_page_with_st20(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """판정 기준을 읽다 실패하면 500 이 아니라 화면 파일처럼 카드 없이 「데이터 Error」 마크 ·
    ST-20 알림으로 멈춘다(D9). 조회기간은 유효 기간을 풀기 전이라 고른 값 그대로다."""
    from capa_simulation.components.data_error_mark import data_error_note
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.persistence import cache

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("시험용 판정 기준 오류")

    monkeypatch.setattr(cache, "load_global_securement_threshold", broken)
    status, body = _json(host, "/api/v1/views/static-capa")
    assert status == 200
    blocks = body["data"]["blocks"]
    message = bootstrap_error_message(ValueError("시험용 판정 기준 오류"))
    assert blocks["static_capa/error"]["message"] == message
    assert blocks["static_capa/error"]["mark"] == "데이터 Error"
    assert blocks["static_capa/error"]["next"] == "Alarm 확인 필요"
    assert "static_capa/card.threshold" not in blocks
    [note] = blocks["static_capa/alerts"]["items"]
    expected = data_error_note(message, code="ST-20")
    for field in ("code", "kind", "level", "short", "full"):
        assert note.get(field) == expected.get(field), field
    period = blocks["static_capa/conditions"]["rows"][1]["status"]
    assert period["text"].startswith("선택 · ")
    assert "static_capa/warning.metrics" not in blocks
    source = PAGE.read_text(encoding="utf-8")
    assert 'render_data_error(bootstrap_error_message(exc), code="ST-20")' in source


def test_the_calculation_routes_never_touch_the_streamlit_session(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """계산 창구는 계산 함수 때문에 Streamlit 을 라이브러리로 들이지만 세션 칸은 읽지도 쓰지도
    않는다 — 실행 문맥 없는 서버에서 `st.session_state` 는 모든 요청 · 사람이 함께 쓰는 프로세스
    하나의 모의 칸이라, 한 번이라도 닿으면 사람 사이로 샌다(D5 — 준비 13 전까지의 그물)."""
    import traceback

    import streamlit.runtime.state.session_state_proxy as proxy

    touched: list[str] = []
    real = proxy.get_session_state

    def traced() -> Any:
        frames = [f for f in traceback.extract_stack()[:-1] if "capa_simulation" in f.filename]
        touched.append(" / ".join(f"{Path(f.filename).name}:{f.lineno}" for f in frames[-3:]))
        return real()

    monkeypatch.setattr(proxy, "get_session_state", traced)
    # 내장 시드에는 계획 제외가 없어 목록(파일 이름 고침 꼬리를 짓는 길)이 서지 않는다 — 한 줄
    # 넣는다.
    from capa_simulation.services import simulation_cache

    summary = simulation_cache.get_scenario_result_summary

    def with_exclusion(*args: Any, **kwargs: Any) -> Any:
        row = {"생산계획년월": 202612, "제품정보": "DEMO-P", "Stack": "1", "CUSTOM": "DEMO"}
        frame = pd.DataFrame([{**row, "WF 구분": "DEMO", "누락 기준정보": "RQ_YIELD"}])
        return summary(*args, **kwargs)._replace(load_exclusions=frame)

    monkeypatch.setattr(simulation_cache, "get_scenario_result_summary", with_exclusion)
    _status, body = _json(host, "/api/v1/views/static-capa")
    [note] = body["data"]["blocks"]["static_capa/alerts"]["items"]
    assert note["active"] and note.get("tables"), "목록이 선 판으로 본다"
    for target in (
        "/api/v1/shell/status",
        "/api/v1/views/static-capa",
    ):
        assert http(host, "GET", target).status == 200, target
    assert touched == []
    # 편집본처럼 저장 판이 아닌 계산 대상이면 서버가 꼬리를 정해 넘긴다(세션 칸 없이).
    from capa_simulation.components.process_labels import ProcessLabels
    from capa_simulation.components.required_exclusion_notice import plan_exclusion_lists

    rows = pd.DataFrame(
        [
            {
                "생산계획년월": 202612,
                "제품정보": "DEMO-P",
                "Stack": "1",
                "CUSTOM": "DEMO",
                "WF 구분": "DEMO",
                "누락 기준정보": "RQ_YIELD",
            }
        ]
    )
    for unsaved, name in ((True, "Capa_Load_Exclusions_x_unsaved.csv"), (False, None)):
        [item] = plan_exclusion_lists(
            rows,
            None,
            display_order=None,
            labels=ProcessLabels(),
            file_suffix="x",
            unsaved=unsaved,
        )
        assert item.file_name == (name or "Capa_Load_Exclusions_x.csv")
    assert touched == []


def test_no_official_is_a_scene_not_a_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """공식버전이 없는 저장소 — 거절(404)이 아니라 지금 화면과 같은 장면이다(D4 · 결정 9): 카드는
    기간 없이, 자리에는 빈 상태 회색 줄, 알림은 상태 알림 SC-01, 조건 줄 「올라온 리비전 없음」."""
    from capa_simulation import scenario_activation
    from capa_simulation.components.data_error_mark import data_error_note
    from capa_simulation.page_bootstrap import empty_state, no_revision_message
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path / "db"
    folder.mkdir()
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    monkeypatch.setattr(scenario_activation, "builtin_seed_allowed", lambda: False)
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    try:
        app = create_host(tmp_path / "www", data_dir=folder)
        status, body = _json(app, "/api/v1/shell/status")
        assert status == 200, body
        rows = body["data"]["conditions"]["rows"]
        assert rows[0]["value"] == "올라온 리비전 없음" and rows[0]["status"] is None
        assert body["data"]["header"] == shell_status.header(None)
        assert body["data"]["meta"]["revision"] is None

        status, body = _json(app, "/api/v1/views/static-capa")
        assert status == 200, body
        blocks = body["data"]["blocks"]
        message = no_revision_message()
        state = empty_state(message)
        assert state is not None and state.missing is not None
        error = blocks["static_capa/error"]
        assert (error["mark"], error["line"], error["code"]) == (None, state.line, "ST-20")
        [note] = blocks["static_capa/alerts"]["items"]
        expected = data_error_note(message, code="ST-20")
        assert note["code"] == "SC-01"
        for field in ("code", "kind", "level", "short", "full", "active"):
            assert note.get(field) == expected.get(field), field
        assert blocks["static_capa/card.threshold"]["items"][0] == "판정 기준"
        rows = blocks["static_capa/conditions"]["rows"]
        assert rows[0]["value"] == "올라온 리비전 없음"
        assert rows[1]["status"]["text"].startswith("선택 · ")
        assert "static_capa/warning.metrics" not in blocks
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
        calc_entry.forget_rechecks()
    source = PAGE.read_text(encoding="utf-8")
    # 화면 파일 차례 — 판정 기준 카드를 꽂은 뒤 load_page_context 가 멈추면 기간 없는 카드 · ST-20.
    assert source.index("with condition_card(") < source.index("context = load_page_context()")
    assert "securement_threshold_caption(thresholds, start_month=0, end_month=0" in source
