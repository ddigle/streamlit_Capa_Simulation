# Purpose: 새 서버 껍데기 목록 생성물 · 메뉴 · Guide 창구가 지금 선언 · 사이드바와 맞는지 지킨다.

"""새 서버 껍데기(`api.shell_manifest` · `scripts/export_shell_manifest.py` · `/api/v1/guides/…`).

- 생성 JSON 이 지금 선언(`navigation`) · `app.py` 라벨에서 다시 뽑은 것과 같다(낡으면 빨강 —
  생성기를 다시 돌려 함께 커밋한다).
- 메뉴 덩이(`shell/menu`)가 지금 `app.py` 의 `st.page_link` 차례와 같다 — 선언에서 따로 지은 기대와
  견준다(운영 · 개발자 아님이면 구현 중 화면 · Admin Area 를 뺀다).
- 껍데기 창구(목록 · Guide)는 Streamlit 없이 선다.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from child_env import narrow_child_env

from capa_simulation import navigation
from capa_simulation.api import shell_manifest
from capa_simulation.api.guide_text import guide_tree
from capa_simulation.api.host import create_host
from capa_simulation.auth import request_context

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import export_shell_manifest  # noqa: E402


def test_the_manifest_file_is_the_generators_output() -> None:
    assert (
        shell_manifest.MANIFEST_FILE.read_text(encoding="utf-8") == export_shell_manifest.render()
    ), f"`{export_shell_manifest.GENERATOR}` 를 돌려 함께 커밋합니다."
    assert export_shell_manifest.main(["--check"]) == 0


def test_group_main_label_is_read_from_app_py() -> None:
    tree = ast.parse((PROJECT_ROOT / "app.py").read_text(encoding="utf-8"))
    value = next(
        node.value.value
        for node in tree.body
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id == "GROUP_MAIN_LABEL"
        and isinstance(node.value, ast.Constant)
    )
    assert shell_manifest.declarations()["group_main_label"] == value


def _expected_menu(*, hide_unfinished: bool, admin_locked: bool) -> list[list[str]]:
    """지금 `app.py` 가 세우는 사이드바 링크 차례(선언에서 따로 짓는다)."""

    def href(spec: navigation.PageSpec) -> str:
        return "" if spec.default else spec.href

    items = [[navigation.HOME.title, href(navigation.HOME)]]
    for group in navigation.SIDEBAR_GROUPS:
        if hide_unfinished and group.main.unfinished:
            continue
        subpages = [spec for spec in group.subpages if not (hide_unfinished and spec.unfinished)]
        if group.subpages:
            items.append(["현황 요약", href(group.main)])
            items.extend([spec.title, href(spec)] for spec in subpages)
        else:
            items.append([group.main.title, href(group.main)])
    if not admin_locked:
        items.append([navigation.ADMIN_AREA.title, href(navigation.ADMIN_AREA)])
    items.extend([spec.title, href(spec)] for spec in navigation.ADMIN_BOX_PAGES)
    return items


def test_the_menu_matches_the_current_sidebar_for_the_development_path() -> None:
    listed = shell_manifest.manifest()
    assert listed["hide_unfinished"] is False and listed["admin_locked"] is False
    assert shell_manifest.menu_items(listed) == _expected_menu(
        hide_unfinished=False, admin_locked=False
    )


def test_the_menu_drops_unfinished_screens_and_admin_for_a_viewer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(request_context, "screen_allowed", lambda action: False)
    listed = shell_manifest.manifest()
    assert listed["hide_unfinished"] and listed["admin_locked"]
    assert shell_manifest.menu_items(listed) == _expected_menu(
        hide_unfinished=True, admin_locked=True
    )


@pytest.fixture
def app(tmp_path: Path) -> Any:
    return create_host(tmp_path)


def test_manifest_route_carries_the_menu_block(app: Any) -> None:
    response = http(app, "GET", "/api/v1/shell/manifest")
    assert response.status == 200 and response.header("x-capa-api") == "1"
    data = json.loads(response.body)["data"]
    assert data["blocks"]["shell/menu"]["items"][0] == ["HOME", ""]
    assert data["max_tabs"] == 10
    assert {item["id"] for item in data["screens"]} >= {"home", "static_capa", "voc"}
    # 알림창 규칙은 지금 alert_center data `limits` 와 같은 원천이다(단계 시간 · 칸 수 · 반복 창 ·
    # 시선 끌기).
    from capa_simulation import alerts

    assert data["popups"] == {
        "ms": {level: alerts.POPUP_SECONDS[level] * 1000 for level in alerts.LEVELS},
        "limit": alerts.POPUP_LIMIT,
        "repeat_ms": alerts.REPEAT_WINDOW_SECONDS * 1000,
        "attention": alerts.attention_payload(),
    }


def test_guide_route_serves_the_converted_tree_and_refuses_unknown_screens(app: Any) -> None:
    """Guide 는 서버가 원문을 글 나무로 바꿔 낸다(L50) — 화면이 풀 원문은 싣지 않는다."""
    response = http(app, "GET", "/api/v1/guides/static_capa")
    data = json.loads(response.body)["data"]
    assert response.status == 200
    assert data["title"] == "Static Capa"
    assert data["heading"] == "Guide · Static Capa"
    expected = (PROJECT_ROOT / "src/capa_simulation/guides/static_capa.md").read_text(
        encoding="utf-8"
    )
    assert data["blocks"] == guide_tree(expected)
    assert "markdown" not in data
    for target in ("/api/v1/guides/nope", "/api/v1/guides/..%2Fsettings"):
        assert http(app, "GET", target).status == 404


def test_tab_labels_and_guide_flags_follow_the_current_tab_strip_and_page_guide(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """탭 이름은 「 (구현중)」 을 뗀 글(`page_tabs_state.tab_label` — B5), Guide 는 그 화면이
    `render_page_guide` 를 부르고 원문이 있을 때만 선다(지금 툴바는 가이드 없는 화면에서 감춘다 —
    B6). 잠긴 Admin Area 는 Guide 도 없다."""
    from capa_simulation.navigation import ALL_SPECS
    from capa_simulation.page_tabs_state import tab_label

    by_id = shell_manifest.screens_by_id()
    for spec in ALL_SPECS:
        item = by_id[Path(spec.path).stem]
        assert item["tab_label"] == tab_label(spec), spec.path
        assert "(구현중)" not in item["tab_label"]
        page = (PROJECT_ROOT / spec.path).read_text(encoding="utf-8")
        guide = PROJECT_ROOT / "src/capa_simulation/guides" / f"{item['id']}.md"
        assert item["has_guide"] == ("render_page_guide(" in page and guide.is_file()), spec.path
    assert not by_id["production_progress"]["has_guide"] and by_id["static_capa"]["has_guide"]
    monkeypatch.setattr(request_context, "screen_allowed", lambda action: False)
    locked = {item["id"]: item for item in shell_manifest.manifest()["screens"]}
    assert locked["admin_area"]["has_guide"] is False


def test_guide_route_keeps_the_locked_admin_area_closed_but_serves_unfinished_screens(
    app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """잠긴 Admin Area 의 Guide 는 내지 않는다(지금 화면은 잠금 안내 뒤 멈춘다). 사이드바에서만
    숨는 구현 중 화면은 주소로 열면 Guide 가 서므로 그대로 낸다(D12)."""
    assert http(app, "GET", "/api/v1/guides/admin_area").status == 200
    monkeypatch.setattr(request_context, "screen_allowed", lambda action: False)
    response = http(app, "GET", "/api/v1/guides/admin_area")
    assert response.status == 403 and json.loads(response.body)["error"] == "admin_locked"
    assert http(app, "GET", "/api/v1/guides/capa_chatbot").status == 200
    source = (PROJECT_ROOT / "app_pages/admin_area.py").read_text(encoding="utf-8")
    assert source.index("if admin_area_locked():") < source.index("render_page_guide(")


_GUARD = """
import pathlib, sys
sys.path.insert(0, sys.argv[1])
from asgi_driver import http
from capa_simulation.api.host import create_host
app = create_host(pathlib.Path(sys.argv[2]))
for target in ["/api/v1/shell/manifest", "/api/v1/guides/static_capa", "/api/v1/me"]:
    assert http(app, "GET", target).status == 200, target
loaded = sorted(name for name in sys.modules if name.split(".")[0] == "streamlit")
print(",".join(loaded[:5]))
raise SystemExit(1 if loaded else 0)
"""


def test_shell_routes_run_without_streamlit(tmp_path: Path) -> None:
    """껍데기 목록 · Guide · 나 는 Streamlit 없이 선다. 계산 창구(`/views/…` · `/shell/status`)는
    계산 함수가 아직 Streamlit 을 끌고 온다 — 사전 작업 13(계산 칸 한 창구) 뒤에 이 목록에 더한다.
    """
    result = subprocess.run(
        [sys.executable, "-c", _GUARD, str(PROJECT_ROOT / "tests"), str(tmp_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=120,
        env=narrow_child_env({"PYTHONPATH": str(PROJECT_ROOT / "src")}),
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_guide_opens_the_howto_board_of_the_page_guide(app: Any, tmp_path: Path) -> None:
    """따라하기 가이드가 있는 화면(지금 `render_page_guide(…, howto=…)` 여덟)은 Guide 가 옆 창을
    연다 — 목록이 그 주소(사내판 → 예시판 차례, 지금 `page_guide.find_howto_guide`)와 창 이름 · 폭을
    싣고, 그 주소는 새 서버가 지금 상대 자리 그대로 내준다. 없는 화면은 None(md 대화상자)."""
    from capa_simulation.components import page_guide

    data = json.loads(http(app, "GET", "/api/v1/shell/manifest").body)["data"]
    assert data["howto"] == {
        "window": page_guide.GUIDE_WINDOW_NAME,
        "width": page_guide.GUIDE_WINDOW_WIDTH,
    }
    called = {
        path.stem: str(keyword.value.value)
        for path in sorted((PROJECT_ROOT / "app_pages").glob("*.py"))
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "render_page_guide"
        for keyword in node.keywords
        if keyword.arg == "howto" and isinstance(keyword.value, ast.Constant)
    }
    assert len(called) == 8, called
    by_path = {Path(spec.path).stem: spec for spec in navigation.ALL_SPECS}
    hrefs = {item["id"]: item["howto_href"] for item in data["screens"]}
    expected = {}
    for stem, name in called.items():
        found = page_guide.find_howto_guide(name)
        assert found is not None, name
        expected[export_shell_manifest.screen_id(by_path[stem])] = "/" + found.url
    assert {key: value for key, value in hrefs.items() if value} == expected
    for href in expected.values():
        assert http(app, "GET", href).status == 200, href
    # 사내판이 있으면 그것 · 없으면 예시판 · 둘 다 없으면 None — 지금 고르는 차례와 같다.
    for folders in ((), ("guides/howto",), ("guides/local", "guides/howto")):
        root = tmp_path / ("static-" + "-".join(part.split("/")[1] for part in folders))
        for folder in folders:
            (root / folder).mkdir(parents=True, exist_ok=True)
            (root / folder / "lob.html").write_text("<p>x</p>", encoding="utf-8")
        found = page_guide.find_howto_guide("lob", static_dir=root)
        assert shell_manifest.howto_href("lob", static_dir=root) == (
            None if found is None else "/" + found.url
        )


def test_the_canon_mark_code_is_the_current_not_canonical_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """「정본 아님」 표지 코드(껍데기 상태 `canon`)는 지금
    `object_sync_status.not_canonical_code` 그대로다 — 정본이 아닌 데이터로 뜬 서버면 그 알림 코드,
    아니면 None."""
    from capa_simulation.api import shell_status
    from capa_simulation.components import object_sync_status

    monkeypatch.setattr(object_sync_status, "not_canonical_code", lambda: "SY-01")
    assert shell_status.canon_code() == "SY-01"
    monkeypatch.setattr(object_sync_status, "not_canonical_code", lambda: None)
    assert shell_status.canon_code() is None
