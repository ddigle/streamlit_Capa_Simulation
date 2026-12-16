# Purpose: 따라하기 가이드의 새 화면 촬영기가 앱 · DB 폴더 · 동작을 옳게 고르는지 잰다.

"""새 화면 촬영기(`scripts/page_guide_capture_web.py` · `page_guide_helpers_web.js`).

화면을 실제로 찍는 것은 생성기(`scripts/build_page_guide.py --example`)의 몫이고, 여기서는 계획의
`surface` 가 앱 · 촬영기 · DB 폴더를 고르는 길과, 새 화면에서만 다른 동작(고르기 칸 · 알림창
기다림)을 브라우저 없이 가짜 페이지로 본다.
"""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import build_page_guide as builder  # noqa: E402
import check_deploy_screens as screens  # noqa: E402
import page_guide_capture as capture  # noqa: E402
import page_guide_capture_web as capture_web  # noqa: E402
import page_guide_core as core  # noqa: E402

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
GUIDES = tuple(sorted(path.parent.name for path in core.HOWTO_DIR.glob("*/plan.json")))
# 새 화면 도우미만 두는 이름 — 나머지는 지금 화면 도우미의 같은 이름을 덮은 것이다.
WEB_ONLY = {"web", "toasts", "pickOption", "gridScroll"}


def _skeleton(**plan: Any) -> core.Skeleton:
    return core.Skeleton(name="demo", folder=Path("demo"), content={}, plan=plan)


def test_every_guide_is_shot_from_the_new_screen() -> None:
    """예시판 그림은 동료가 쓰는 새 화면이다 — 새 가이드도 `surface: web` 으로 시작한다."""
    assert GUIDES
    assert [name for name in GUIDES if not core.load_skeleton(name).on_web] == []


def test_the_surface_picks_the_app_and_the_camera(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: list[tuple[str, object]] = []
    monkeypatch.setattr(
        screens, "web_app", lambda _port, data, **_options: calls.append(("web", data))
    )
    monkeypatch.setattr(
        screens, "StreamlitApp", lambda _port, **options: calls.append(("now", options["root"]))
    )
    paths = (tmp_path / "db" / "a.duckdb", tmp_path / "db" / "b.duckdb")

    builder.app_for(_skeleton(surface="web"), 8771, tmp_path, paths, 1.0)
    builder.app_for(_skeleton(), 8771, tmp_path, paths, 1.0)

    assert calls == [("web", tmp_path / "db"), ("now", tmp_path)]
    assert builder.camera_for(_skeleton(surface="web")) is capture_web.WebCamera
    assert builder.camera_for(_skeleton()) is capture.Camera


def test_the_new_server_opens_a_side_copy_that_keeps_an_earlier_change(tmp_path: Path) -> None:
    """새 서버는 제 트리의 `data/` 를 거절해 옆 폴더를 연다. 다시 돌 때 새로 덮으면 앞 실행이 바꾼
    것을 기준 지문이 보지 못하므로 있던 사본을 그대로 둔다."""
    data = tmp_path / "data"
    data.mkdir()
    for name in builder.DATABASE_NAMES:
        (data / name).write_bytes(b"seed")

    opened = builder.app_data(_skeleton(surface="web"), tmp_path)
    assert opened != data
    assert [path.read_bytes() for path in sorted(opened.iterdir())] == [b"seed", b"seed"]

    (opened / builder.DATABASE_NAMES[0]).write_bytes(b"changed")
    again = builder.app_data(_skeleton(surface="web"), tmp_path)
    assert (again / builder.DATABASE_NAMES[0]).read_bytes() == b"changed"
    assert (data / builder.DATABASE_NAMES[0]).read_bytes() == b"seed"
    assert builder.app_data(_skeleton(), tmp_path) == data


def test_the_new_screen_helper_replaces_only_known_names() -> None:
    """새 화면 도우미는 지금 화면 도우미 뒤에 붙어 같은 이름을 덮는다 — 이름이 어긋나면 덮지 못한 채
    지금 화면의 표적 찾기가 남는다."""
    base = (SCRIPTS / "page_guide_helpers.js").read_text(encoding="utf-8")
    web = (SCRIPTS / "page_guide_helpers_web.js").read_text(encoding="utf-8")
    names = set(re.findall(r"^\s*g\.(\w+) = ", web, flags=re.MULTILINE))
    known = set(re.findall(r"^\s*g\.(\w+) = ", base, flags=re.MULTILINE))

    assert names - known == WEB_ONLY - {"web"}
    assert "stMain" not in web and "st-key-" not in web
    assert base in capture_web.WEB_HELPERS_JS and web in capture_web.WEB_HELPERS_JS


class _Page:
    """`evaluate` 가 식을 적고 정해진 값을 낸다."""

    def __init__(self, answers: dict[str, Any]) -> None:
        self.answers = answers
        self.seen: list[str] = []

    def evaluate(self, script: str, _arg: Any = None) -> Any:
        expression = script.rsplit("return (", 1)[1]
        self.seen.append(expression)
        return next((value for key, value in self.answers.items() if key in expression), None)


def _camera(answers: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> tuple[Any, _Page]:
    monkeypatch.setattr(time, "sleep", lambda _seconds: None)
    camera = capture_web.WebCamera(None, "", viewport=(1440, 900), scale=1, mask=[], needles=[])
    page = _Page({"__g.idle()": "notRunning", **answers})
    camera.page = page
    return camera, page


def test_a_select_is_picked_by_value_and_a_missing_value_stops(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    op = {"op": "fill", "label": "카드 차례", "value": "최대 부족 큰 순"}
    camera, page = _camera({"widgetKind": "select", "pickOption": True}, monkeypatch)
    camera.run_ops("01_demo", [op])
    assert any("pickOption" in expression for expression in page.seen)

    camera, _page = _camera({"widgetKind": "select", "pickOption": False}, monkeypatch)
    with pytest.raises(capture.CaptureError):
        camera.run_ops("01_demo", [op])


def test_the_shot_waits_until_the_toasts_are_gone(monkeypatch: pytest.MonkeyPatch) -> None:
    """알림창이 그림을 가리면 찍을 때마다 달라진다 — 걷히지 않으면 찍지 않는다."""
    camera, page = _camera({"__g.toasts()": 0}, monkeypatch)
    camera.mask()
    assert any("hideAll" in expression for expression in page.seen)

    monkeypatch.setattr(capture_web, "TOAST_TIMEOUT_SECONDS", -1.0)
    camera, page = _camera({"__g.toasts()": 2}, monkeypatch)
    with pytest.raises(capture.CaptureError):
        camera.mask()
    assert not any("hideAll" in expression for expression in page.seen)


def test_the_guide_never_shows_the_choices_only_developers_see() -> None:
    """가이드는 모든 사람이 본다 — 운영 서버에서 개발자에게만 서는 색 기준 묶음을 답에서 걷는다.
    걷는 자리 이름은 서버가 짓는 카드와 같아야 한다."""
    from capa_simulation.api import space_status

    source = Path(space_status.__file__).read_text(encoding="utf-8")
    assert '"live": space_live.card_parts(context)' in source and '"card": card(context)' in source
    assert 'Route("/views/space-status"' in source

    body = {"data": {"card": {"options": ["공정구분"], "live": {"options": ["설비 상태"]}}}}
    assert capture_web.without_developer_choices(body) == {
        "data": {"card": {"options": ["공정구분"], "live": None}}
    }
    others: tuple[Any, ...] = ({"data": {"card": None}}, {"error": "x"}, [])
    for other in others:
        assert capture_web.without_developer_choices(other) == other
