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
    assert data["meta"]["today"] == "2026-11-02"
    assert len(data["meta"]["period"]) == 2
    from capa_simulation.scenario_state import is_pristine_content_token

    assert is_pristine_content_token(body["versions"]["content_token"])
    rows = blocks["static_capa/conditions"]["rows"]
    assert [row["slug"] for row in rows] == ["scenario", "period"]
    assert rows[1]["status"]["icon"] in ("check_circle", "block")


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
        ("/api/v1/views/static-capa/shortfalls.csv?section=both", 422, "bad_section"),
    ],
)
def test_the_view_refuses_with_a_readable_reason(
    host: Any, target: str, status: int, error: str
) -> None:
    got, body = _json(host, target)
    assert (got, body["error"]) == (status, error)
    assert body["message"]


def test_the_csv_carries_original_values_under_shown_labels(host: Any) -> None:
    response = http(host, "GET", "/api/v1/views/static-capa/shortfalls.csv?section=secure")
    assert response.status == 200
    assert response.header("content-disposition") == (
        'attachment; filename="static_capa_secure_shortfalls.csv"'
    )
    text = response.body.decode("utf-8")
    assert text.startswith("﻿")
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    assert rows[0] == ["년월", "공정", "확보율", "가용대수", "소요대수", "확보까지 추가"]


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
