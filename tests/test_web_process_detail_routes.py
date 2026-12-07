# Purpose: 개편 공정 Capa 상세 들어오는 길(views-23 · views-08)의 출처 띠 · 돌아가기를 지킨다.

"""주소 `from=static`(Static Capa 줄) · `from=calc`(산출 결과 「미달 첫 달」 칸)로 들어오면
출처 띠(그 화면에서 + 공정 · 달)와 돌아가기 단추(그 화면 id)를 새 열쇠(`bands.route`)로 싣고,
① Static 구획을 다시 펴며, 기존 길(HOME · 필요 단축 카드) 띠 덩이는 그대로인지 본다. 지금 앱
process_detail_state 는 고치지 않는다(새 서버 쪽 글).
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote

import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, process_detail_view
from capa_simulation.api.host import create_host

VIEW = "/api/v1/views/process-capa-detail"


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """빈 저장소 — 첫 계산 요청이 내장 시드를 공식버전으로 세운다(설비 DB 는 비어 있음)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("routedb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _blocks(app: Any, query: str = "") -> dict[str, Any]:
    response = http(app, "GET", f"{VIEW}{query}")
    assert response.status == 200, response.body
    return {
        key.removeprefix("process_capa_detail/"): value
        for key, value in json.loads(response.body)["data"]["blocks"].items()
    }


def _another(app: Any) -> tuple[str, int]:
    """기본과 다른 공정 · 축 안 둘째 달 — 들어온 길이 기본값이 아님을 보이게."""
    default = _blocks(app)
    entry = default["entry"]
    options = [value for value, _label in entry["options"]]
    process = next((name for name in options if name != entry["process"]), entry["process"])
    months = default["canvas.frame"]["months"]
    return process, months[1] if len(months) > 1 else months[0]


@pytest.mark.parametrize(
    ("word", "head", "label", "screen"),
    [
        ("static", "Static Capa 에서 열었습니다", "Static Capa", "static_capa"),
        ("calc", "산출 결과에서 열었습니다", "산출 결과", "calculation_result"),
    ],
)
def test_a_list_road_opens_that_process_and_month_with_its_band_and_back_button(
    host: Any, word: str, head: str, label: str, screen: str
) -> None:
    process, month = _another(host)
    blocks = _blocks(host, f"?process={quote(process)}&month={month}&entry={word}")
    assert blocks["entry"]["process"] == process
    assert blocks["entry"]["month"] == month
    assert blocks["entry"]["source"] == word
    # 다시 펴는 구획은 ① Static(지금 HOME 칸 길과 같은 자리).
    assert blocks["entry"]["reopen"] == "summary"
    route = blocks["bands"]["route"]
    assert route["text"].startswith(f"{head} · ")
    assert route["text"].endswith(f" · {str(month)[2:4]}.{str(month)[4:]}")
    assert route["back"] == {
        "label": label,
        "screen": screen,
        "help": process_detail_view.ROUTE_BANDS[word][3],
    }
    # 기존 길 띠는 서지 않는다.
    assert blocks["bands"]["origin"] is None and blocks["bands"]["card"] is None
    # 경고 알림(PD-02 · PD-03) 없이 그 공정 · 그 달이 열린다.
    codes = [note["code"] for note in blocks["alerts"]["items"]]
    assert "PD-02" not in codes and "PD-03" not in codes


def test_the_default_visit_and_other_roads_keep_the_band_payload() -> None:
    assert set(process_detail_view.ROUTE_BANDS) >= {"static"}
    assert set(process_detail_view.ROUTE_SECTIONS) == set(process_detail_view.ROUTE_BANDS)


def test_without_a_road_there_is_no_route_band(host: Any) -> None:
    blocks = _blocks(host)
    assert blocks["bands"] == {"origin": None, "card": None}
    assert blocks["entry"]["reopen"] is None
