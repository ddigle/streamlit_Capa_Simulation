# Purpose: 개편 Static Capa 서버 몫(views-15 처음 차례)을 지킨다 — 경고 표만 모자란 대수 큰 순.

"""Static Capa 경고 기준 미달 표의 처음 차례(머리를 누르지 않은 차례)가 모자란 대수(가용 −
소요) 큰 순이고, 같으면 지금 차례 그대로이며, 「확보 기준 추가 확보」 표 · 「정렬 없음」 CSV 가
덩이 줄과 같은 차례를 받는지 본다. 합성 표만 쓴다(DEMO 값).
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np
import pandas as pd
import pytest
from asgi_driver import http

from capa_simulation.api import static_capa_view


def _frame(index: list[int] | None = None) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "생산계획년월": [202612, 202702, 202706, 202802, 202804],
            "공정": ["DEMO-공정 A", "DEMO-공정 B", "DEMO-공정 D", "DEMO-공정 C", "DEMO-공정 E"],
            "확보율": [0.961, 0.98, 0.97, 0.95, 0.875],
            "가용대수": [32.0, 23.0, 18.0, 59.0, 7.0],
            "소요대수": [33.3, 23.5, 18.6, 62.1, 8.0],
            "경고기준 필요대수": [2.0, 1.0, 1.0, 3.0, 1.0],
            "확보기준 추가대수": [3.0, 2.0, 2.0, 7.0, 1.0],
            "확보목표 총 필요대수": [5.0, 3.0, 3.0, 10.0, 2.0],
        },
        index=index,
    )


def test_the_most_short_row_comes_first_and_ties_keep_the_current_order() -> None:
    ordered = static_capa_view.worst_first(_frame())
    # 28.02 DEMO-공정 C(−3.1대)가 첫 줄, 그다음 −1.3 · −1.0 · −0.6 · −0.5.
    assert ordered["공정"].tolist() == [
        "DEMO-공정 C",
        "DEMO-공정 A",
        "DEMO-공정 E",
        "DEMO-공정 D",
        "DEMO-공정 B",
    ]
    # 기본 색인이면 새 차례로 다시 매김(색인을 싣지 않는 지금 꼴).
    assert isinstance(ordered.index, pd.RangeIndex)
    same = _frame()
    same["가용대수"] = [10.0, 10.0, 10.0, 10.0, 10.0]
    same["소요대수"] = [11.0, 11.0, 11.0, 11.0, 11.0]
    assert static_capa_view.worst_first(same)["공정"].tolist() == same["공정"].tolist()


def test_a_non_default_index_travels_with_its_row_and_empty_values_go_last() -> None:
    frame = _frame(index=[7, 3, 11, 5, 9])
    frame.loc[3, "가용대수"] = np.nan
    ordered = static_capa_view.worst_first(frame)
    assert ordered.index.tolist()[0] == 5 and ordered.index.tolist()[-1] == 3
    assert static_capa_view.worst_first(frame.iloc[0:0]).empty


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """빈 저장소 — 첫 계산 요청이 내장 시드를 공식버전으로 세운다(운영 서버 아님)."""
    from capa_simulation import settings
    from capa_simulation.api import calc_entry
    from capa_simulation.api.host import create_host
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("staticdb")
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


def test_only_the_warning_table_is_reordered_and_its_csv_follows(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    import csv
    import dataclasses
    import io
    from urllib.parse import quote, urlencode

    original = static_capa_view.compute

    def with_shortfalls(source: Any, selected: Any) -> Any:
        done = original(source, selected)
        return dataclasses.replace(done, warning=_frame(), secure=_frame())

    monkeypatch.setattr(static_capa_view, "compute", with_shortfalls)
    status, body = _json(host, "/api/v1/views/static-capa")
    assert status == 200
    blocks = body["data"]["blocks"]
    warning = [row[1]["value"] for row in blocks["static_capa/warning.table"]["rows"]]
    secure = [row[1]["value"] for row in blocks["static_capa/secure.table"]["rows"]]
    assert warning[0] == "DEMO-공정 C"
    # 확보 기준 추가 확보 표는 지금 차례 그대로.
    assert secure == _frame()["공정"].tolist()
    # 머리 누름 정렬 자리(칸 · 막대 끝)는 그대로 — 차례만 바뀜.
    assert blocks["static_capa/warning.table"]["bar"]["column"] == "확보율"
    # 「정렬 없음」 CSV(표 CSV 창구 줄 차례)도 덩이 줄과 같은 차례 — 첫 줄이 같은 줄.
    block = blocks["static_capa/warning.table"]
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
    first = next(csv.reader(io.StringIO(lines["data"]["rows"][0])))
    assert first[1] == "DEMO-공정 C"


def test_the_bar_bands_follow_each_month_threshold() -> None:
    """막대 띠 경계(개편 views-32)는 줄마다 그 달 판정 경계다.

    달별 기준이 다른 두 줄은 경계가 다르다."""
    from capa_simulation.services.securement_threshold import SecurementThresholds

    thresholds = SecurementThresholds(1.10, 1.00, monthly=((202802, 1.20, 1.05),))
    frame = _frame()
    block = static_capa_view.shortfall_table(
        frame,
        warning_section=True,
        label_of=str,
        secure_threshold=1.10,
        thresholds=thresholds,
    )
    bands = block["bar"]["bands"]
    assert len(bands) == len(block["rows"]) == len(frame)
    months = frame["생산계획년월"].tolist()
    for (warning, secure), month in zip(bands, months, strict=True):
        boundary = thresholds.boundary_for(month)
        assert (secure, warning) == (round(boundary[0], 6), round(boundary[1], 6))
    special = bands[months.index(202802)]
    usual = bands[months.index(202804)]
    assert special != usual and special[1] > usual[1]
    # 막대 끝 · 칠은 그대로(띠는 새 열쇠).
    plain = static_capa_view.shortfall_table(
        frame, warning_section=True, label_of=str, secure_threshold=1.10
    )
    assert "bands" not in plain["bar"]
    assert {k: v for k, v in block["bar"].items() if k != "bands"} == plain["bar"]


def test_each_row_carries_its_detail_destination_in_row_order() -> None:
    """줄마다 갈 곳(개편 views-23) — 원본 공정 · 년월, 처음 차례를 세운 뒤의 줄 차례와 같다."""
    frame = static_capa_view.worst_first(_frame())
    block = static_capa_view.shortfall_table(
        frame, warning_section=True, label_of=lambda name: f"표시 {name}", secure_threshold=1.10
    )
    assert block["links"][0] == {"process": "DEMO-공정 C", "month": 202802}
    assert [link["process"] for link in block["links"]] == [
        row[1]["value"] for row in block["rows"]
    ]
    # 보이는 글은 표시명이어도 갈 곳은 원본 공정.
    assert block["rows"][0][1]["text"] == "표시 DEMO-공정 C"
