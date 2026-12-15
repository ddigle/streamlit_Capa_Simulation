# Purpose: 개편 제약 영향 조건 칸의 기본값 떠남 표지(grid-31)를 서버 덩이로 지킨다.

"""기본값 규칙이 있는 칸 — 제약 시작 · 끝(제품 첫 소요 달 ~ 보이는 마지막 달) · 제약 확보율
(120) · 기준 확보율(HOME 기준) · 개조 기간(30일) — 이 기본값과 다르게 보낸 회차에만 칸 덩이에
`reset`(풍선 글 「기본값으로」)이 서고, 그 칸을 비워 보내면(↺) 기본값으로 돌아가 다시 따라감을
본다(default-reset (가)). 기본 회차 · 카드 이름표 글(지문 constraint_simulation/card)은 그대로다.
내장 시드 저장소(합성 DEMO)만 쓴다.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry
from capa_simulation.api.constraint_simulation_text import RESET_HELP
from capa_simulation.api.host import create_host

VIEW = "/api/v1/views/constraint-simulation"
FIELDS = ("target", "general", "mod_days")


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """빈 저장소 — 첫 계산 요청이 내장 시드를 공식버전으로 세운다(운영 서버 아님)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("resetdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _card(app: Any, query: str = "") -> dict[str, Any]:
    response = http(app, "GET", f"{VIEW}?{query}")
    assert response.status == 200, response.body
    card: dict[str, Any] = json.loads(response.body)["data"]["blocks"]["constraint_simulation/card"]
    return card


def test_the_default_visit_has_no_marks(host: Any) -> None:
    card = _card(host)
    assert card["period"]["reset"] == {"start": False, "end": False, "help": RESET_HELP}
    # 시작 · 끝 한 벌인 달 값 칸의 이름 · 고를 달이 없어 잠긴 까닭(풍선)은 서버 글이다.
    assert card["period"]["label"] == "제약 기간" and card["period"]["locked_help"]
    for name in FIELDS:
        assert "reset" not in card[name], name


def test_fields_off_their_default_carry_the_mark(host: Any) -> None:
    default = _card(host)
    options = [option["value"] for option in default["period"]["options"]]
    start = next(month for month in options if month != default["period"]["start"])
    card = _card(host, f"target=130&general=105&mod_days=45&start={start}")
    assert card["period"]["reset"]["start"] is True
    assert card["period"]["reset"]["end"] is False
    for name in FIELDS:
        assert card[name]["reset"] == {"help": RESET_HELP}, name
    # 기본값과 같은 값을 보내면 표지 없음(떠나지 않음).
    same = _card(host, f"target=120&mod_days=30&start={default['period']['start']}")
    assert same["period"]["reset"]["start"] is False
    assert "reset" not in same["target"] and "reset" not in same["mod_days"]
    # 카드 이름표 글(지문 덩이 items)은 표지와 무관하게 그대로.
    assert card["items"] == default["items"]


def test_emptying_one_field_follows_the_default_again(host: Any) -> None:
    default = _card(host)
    options = [option["value"] for option in default["period"]["options"]]
    start = next(month for month in options if month != default["period"]["start"])
    end = default["period"]["end"]
    edited = _card(host, f"start={start}&end={end}&target=130")
    assert edited["period"]["start"] != default["period"]["start"]
    # ↺ — 시작 칸만 비움(끝 · 확보율은 그대로 보냄): 시작은 제품 첫 소요 달로 돌아가고 표지가 걷힘.
    back = _card(host, f"end={end}&target=130")
    assert back["period"]["start"] == default["period"]["start"]
    assert back["period"]["reset"]["start"] is False
    assert back["target"]["value"] == 130 and back["target"]["reset"] == {"help": RESET_HELP}
