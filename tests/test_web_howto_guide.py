# Purpose: 새 서버가 따라하기 가이드 주소 · 옆 창 값을 지금 page_guide 와 같은 차례로 싣는지 지킨다.

"""새 화면 Guide 의 따라하기 가이드 길(시험 판 틈 T10).

- 화면마다 가이드 이름은 지금 화면 파일의 `render_page_guide(..., howto=)` 그대로다(HOME 은 `lob`).
- 여는 주소는 요청마다 사내판(`static/guides/local/`) → 예시판(`static/guides/howto/`) 차례로
  처음 있는 파일 — 지금 `page_guide.find_howto_guide` 와 같은 파일을 고른다. 둘 다 없으면
  None(md 대화상자).
- 옆 창 이름 · 폭 · 고르는 차례는 `page_guide` 값 그대로다(생성 JSON `howto`).
- 그 주소를 새 서버가 지금 주소(`/app/static/…`) 그대로 내준다 — 가이드 원고 · 그림은 지금 파일이다.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from test_page_guide import _howto_calls

from capa_simulation.api import host, shell_manifest
from capa_simulation.api.host import create_host
from capa_simulation.components import page_guide

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def app(tmp_path: Path) -> Any:
    return create_host(tmp_path)


def _manifest(app: Any) -> dict[str, Any]:
    response = http(app, "GET", "/api/v1/shell/manifest")
    assert response.status == 200
    data: dict[str, Any] = json.loads(response.body)["data"]
    return data


def test_each_screen_names_the_guide_its_page_opens() -> None:
    """생성 JSON 의 가이드 이름은 화면 파일의 `howto=` 와 하나씩 맞는다 — 가이드마다 화면 하나."""
    by_page = {page: guide for guide, pages in _howto_calls().items() for page in pages}
    named = {
        item["id"]: item["howto"]
        for item in shell_manifest.declarations()["screens"]
        if item["howto"] is not None
    }
    assert named == {Path(page).stem: guide for page, guide in by_page.items()}
    assert named["home"] == "lob"
    for guide in named.values():
        assert re.fullmatch(r"[a-z][a-z0-9_]*", guide), guide


def test_the_window_values_and_the_order_are_page_guides() -> None:
    window = shell_manifest.declarations()["howto"]
    assert window["window"] == page_guide.GUIDE_WINDOW_NAME == "capa-guide"
    assert window["width"] == page_guide.GUIDE_WINDOW_WIDTH == 520
    assert window["folders"] == [folder for _kind, folder in page_guide.HOWTO_FOLDERS]
    assert window["prefix"] == "/" + page_guide.STATIC_URL_PREFIX
    # 새 서버가 가이드를 찾는 폴더는 `/app/static/…` 으로 내주는 바로 그 폴더 — 지금 정적 서빙
    # 폴더와 같다.
    assert shell_manifest.STATIC_DIR == host.STATIC_DIR == page_guide.STATIC_DIR


def test_the_address_follows_the_internal_board_then_the_example_like_page_guide(
    tmp_path: Path,
) -> None:
    """같은 폴더에서 지금 `find_howto_guide` 와 같은 파일을 고른다 — 사내판 → 예시판 → 없음."""
    local = tmp_path / "guides" / "local" / "lob.html"
    example = tmp_path / "guides" / "howto" / "lob.html"
    for path in (local, example):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("<!doctype html>", encoding="utf-8")

    def both() -> tuple[str | None, str | None]:
        picked = page_guide.find_howto_guide("lob", static_dir=tmp_path)
        return (
            shell_manifest.howto_href("lob", static_dir=tmp_path),
            None if picked is None else "/" + picked.url,
        )

    assert both() == ("/app/static/guides/local/lob.html",) * 2
    local.unlink()
    assert both() == ("/app/static/guides/howto/lob.html",) * 2
    example.unlink()
    assert both() == (None, None)
    for bad in ("", "../lob", "Lob", "lob.html"):
        assert shell_manifest.howto_href(bad, static_dir=tmp_path) is None


def test_the_manifest_route_carries_each_guide_address_and_the_window(app: Any) -> None:
    data = _manifest(app)
    assert data["howto"] == {"window": "capa-guide", "width": 520}
    by_id = {item["id"]: item for item in data["screens"]}
    for item in data["screens"]:
        found = page_guide.find_howto_guide(item["howto"]) if item["howto"] else None
        expected = None if found is None or not item["has_guide"] else "/" + found.url
        assert item["howto_href"] == expected, item["id"]
    assert by_id["home"]["howto_href"] in {
        "/app/static/guides/local/lob.html",
        "/app/static/guides/howto/lob.html",
    }
    # 따라하기 가이드가 없는 화면은 md 대화상자만(주소 없음).
    assert by_id["static_capa"]["has_guide"] and by_id["static_capa"]["howto_href"] is None
    assert by_id["production_progress"]["howto_href"] is None


def test_a_copied_internal_board_wins_on_the_next_request(
    app: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """사내가 사내판을 복사하면 서버를 다시 띄우지 않아도 다음 요청부터 그것을 연다."""
    static = tmp_path / "static"
    (static / "guides" / "howto").mkdir(parents=True)
    (static / "guides" / "howto" / "lob.html").write_text("example", encoding="utf-8")
    monkeypatch.setattr(shell_manifest, "STATIC_DIR", static)
    home = next(item for item in _manifest(app)["screens"] if item["id"] == "home")
    assert home["howto_href"] == "/app/static/guides/howto/lob.html"
    (static / "guides" / "local").mkdir()
    (static / "guides" / "local" / "lob.html").write_text("internal", encoding="utf-8")
    home = next(item for item in _manifest(app)["screens"] if item["id"] == "home")
    assert home["howto_href"] == "/app/static/guides/local/lob.html"


def test_the_server_hands_out_the_same_guide_file_at_that_address(app: Any) -> None:
    """가이드 원고 · 그림은 지금 파일 그대로 — 새 서버가 지금 주소로 내준다(화면 껍데기로
    떨어지지 않음)."""
    address = next(item["howto_href"] for item in _manifest(app)["screens"] if item["id"] == "home")
    response = http(app, "GET", address)
    assert response.status == 200
    assert (response.header("content-type") or "").startswith("text/html")
    served = PROJECT_ROOT / "static" / address.removeprefix("/app/static/")
    assert response.body == served.read_bytes()
    missing = http(app, "GET", "/app/static/guides/howto/nope.html")
    assert missing.status == 404
