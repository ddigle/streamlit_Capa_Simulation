# Purpose: 새 서버 입장 화면 섬 창구가 지금 부품과 같은 등록 글 · 라벨 · 요약 · 영상을 내는지 본다.

"""입장 화면 섬 창구(`api.intro_view`).

- **등록 글** — 지금 `intro_overlay._registered_js` 의 네 상수 · `intro.js` 를 그대로 싣고 Streamlit
  전용
  머리 둘(기록 지킴이 · 테마 키 규칙)만 뺀다. 지문 붙은 주소 · 옛 주소 404 · 오래 쥐는 캐시 머리.
- **data · 라벨** — 지금 `_data()` 와 같고 다른 것은 새 화면 몫 둘(착지 초점 · 테마 칸)뿐이다. 라벨
  조각은
  `summary_label_script` 가 끼우던 글과 같고 서식은 사이드바 머리칸 자리만 바뀐다.
- **요약** — 빈 저장소(첫 요청이 내장 시드를 공식버전으로 세움)에서 지금 화면 첫 회차와 같은 함수
  값을 내고,
  지문 덩이는 등록표 `home/intro.summary` 의 지금 앱 쪽 `pick` 과 같은 칸이다.
- **티저 없음** — 지금 입장 화면은 40초 티저를 걷었다(Introduce 는 섬 data `videos` 의 바탕 영상).
  요약에 티저 칸이 없고 티저 주소는 없는 길(`not_found`)이다.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, intro_view
from capa_simulation.api.host import create_host
from capa_simulation.components import intro_overlay, intro_summary
from capa_simulation.components.history_guard import history_guard_script
from capa_simulation.components.theme_toggle import SIDEBAR_HEADER_SLOT, THEME_RULE_SCRIPT

PROJECT_ROOT = Path(__file__).resolve().parents[1]


# --------------------------------------------------------------------------- 등록 글
def test_the_module_is_the_registered_js_without_the_streamlit_preludes() -> None:
    text = intro_view.module_text()
    registered = intro_overlay._registered_js()
    assert text.endswith(intro_overlay._asset_text("intro.js"))
    for name in ("OVERLAY_HTML", "OVERLAY_CSS", "FONT_DATA", "NUMBER_FONT_DATA"):
        line = next(item for item in registered.splitlines() if item.startswith(f"const {name} = "))
        assert line in text, name
    assert history_guard_script() not in text
    assert THEME_RULE_SCRIPT not in text
    # 걷은 두 머리 말고는 지금 등록 글과 같다.
    assert (
        registered.replace(history_guard_script() + "\n", "").replace(THEME_RULE_SCRIPT + "\n", "")
        == text
    )


def test_the_overlay_data_differs_only_in_landing_and_theme() -> None:
    now = intro_overlay._data()
    served = intro_view.overlay_data()
    assert {key: value for key, value in served.items() if key not in ("landing", "theme")} == {
        key: value for key, value in now.items() if key not in ("landing", "theme")
    }
    assert served["theme"] == {"param": None, "button_id": None}
    assert served["landing"]["tabs"] is None and served["landing"]["current"] is None
    assert "aria-selected" in served["landing"]["heading"]


def test_the_label_parts_are_the_label_script_pieces_on_the_new_slot() -> None:
    parts = intro_view.label_parts()
    script = intro_summary.summary_label_script()
    assert parts["id"] == intro_overlay.SUMMARY_LABEL_ID == "capa-brand-label"
    assert json.dumps(parts["icon"]) in script
    assert parts["hint"] in script
    assert parts["aria"] in script and parts["waiting"] in script
    for mode in ("light", "dark"):
        css = parts["css"][mode]
        assert SIDEBAR_HEADER_SLOT not in css
        assert css.lstrip().startswith(intro_view.LABEL_SLOT + " { container: capa-sidebar-head")
        assert css == intro_summary._label_css(mode).replace(
            SIDEBAR_HEADER_SLOT, intro_view.LABEL_SLOT
        )


def test_the_summary_pick_is_the_registry_pick() -> None:
    registry = json.loads(
        (PROJECT_ROOT / "scripts" / "fp_registry.json").read_text(encoding="utf-8")
    )
    home = next(screen for screen in registry["screens"] if screen["id"] == "home")
    block = next(item for item in home["blocks"] if item["id"] == intro_view.SUMMARY_BLOCK)
    assert tuple(block["apptest"]["pick"]) == intro_view.SUMMARY_PICK
    assert block["apptest"]["key"] == intro_summary.INTRO_SUMMARY_KEY
    assert block["api"]["path"] == "/api/v1/intro/summary"
    assert "start" not in intro_view.SUMMARY_PICK


# --------------------------------------------------------------------------- 창구 끝-끝
@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """빈 저장소 — 첫 요약 요청이 내장 시드를 공식버전으로 세운다(운영 서버 아님)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("introdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def test_the_shell_names_a_digest_module_served_immutable(host: Any) -> None:
    response = http(host, "GET", "/api/v1/intro/shell")
    assert response.status == 200
    data = json.loads(response.body)["data"]
    assert data["module"] == f"/intro/module/{data['digest']}.js"
    assert data["label"]["css"]["light"] != data["label"]["css"]["dark"]
    module = http(host, "GET", f"/api/v1{data['module']}")
    assert module.status == 200
    assert (module.header("content-type") or "").startswith("text/javascript")
    assert (module.header("cache-control") or "") == intro_view.MODULE_CACHE_CONTROL
    assert module.body.decode("utf-8") == intro_view.module_text()
    stale = http(host, "GET", "/api/v1/intro/module/0000000000000000.js")
    assert stale.status == 404
    assert json.loads(stale.body)["error"] == "stale_module"


def test_the_summary_is_the_first_run_summary_with_its_fingerprint_block(host: Any) -> None:
    response = http(host, "GET", "/api/v1/intro/summary")
    assert response.status == 200
    data = json.loads(response.body)["data"]
    summary = data["summary"]
    assert summary["available"] is True, summary.get("reason")
    # 지금 화면 첫 회차(미루지 않음)와 같은 함수 값 — 서버 캐시에서 꺼낸다.
    expected, _identity, pending = intro_summary._look_up(
        settings.DUCKDB_PATH.resolve().as_posix(), defer=False
    )
    assert pending is False
    assert summary == expected
    assert data["blocks"][intro_view.SUMMARY_BLOCK] == {
        key: summary.get(key) for key in intro_view.SUMMARY_PICK
    }
    assert "start" in summary and "start" not in data["blocks"][intro_view.SUMMARY_BLOCK]
    assert "teaser" not in data
    assert set(data["meta"]) >= {"today", "input"}


def test_the_teaser_is_gone_and_the_films_ride_the_island_data(host: Any) -> None:
    """지금 입장 화면은 40초 티저를 걷고 Introduce 를 바탕 영상으로 바꿨다 — 티저 창구는
    없는 길(`not_found`)이고 요약에 티저 칸이 없으며, 섬 data 의 영상 목록(`videos`)은 지금
    `intro_overlay._data()` 와 같고 그 파일은 새 서버가 `/app/static/…` 으로 내준다(주소 끝 내용
    지문은 보지 않고, 범위 요청도 그대로)."""
    response = http(host, "GET", "/api/v1/intro/teaser")
    assert response.status == 404 and json.loads(response.body)["error"] == "not_found"
    data = json.loads(http(host, "GET", "/api/v1/intro/summary").body)["data"]
    assert "teaser" not in data
    shell = json.loads(http(host, "GET", "/api/v1/intro/shell").body)["data"]
    assert shell["data"]["videos"] == intro_overlay._data()["videos"] != []
    first = shell["data"]["videos"][0]
    for key in ("video", "poster"):
        # 주소 끝의 내용 지문(`?v=`)은 서버가 보지 않는다 — 파일 그대로 내준다.
        assert re.fullmatch(r"app/static/intro/[\w-]+\.(mp4|jpg)\?v=[0-9a-f]{8}", first[key])
        served = http(host, "GET", "/" + first[key])
        assert served.status == 200, first[key]
    ranged = http(host, "GET", "/" + first["video"], headers={"Range": "bytes=0-15"})
    assert ranged.status == 206 and len(ranged.body) == 16
