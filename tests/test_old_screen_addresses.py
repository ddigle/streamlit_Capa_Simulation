# Purpose: 지금 앱의 옛 화면 주소가 새 서버에서 화면 껍데기로 떨어지는지 지킨다(장부 L8).

"""옛 화면 주소 걷기 — 서버 쪽(장부 L8).

지금 Streamlit 앱 주소는 `st.navigation` url_path(`/<화면 낱말>`, HOME 은 뿌리)이고 `?page=` 꼴은
없다. 새 화면은 같은 낱말 표(`screen_links`)를 뿌리에서 그대로 쓰므로(아침 보드 9 (가)) 옛 주소 =
새 주소다. 서버는 점 없는 화면 주소를 `index.html` 로 떨어뜨리기만 하면 된다 — 질의 · 끝 빗금 ·
모듈 주소 · 첫 배포에만 있던 주소(라우터가 「없는 화면 주소」 알림 + HOME 으로 받음)까지. 라우터
쪽 걷기는 `frontend/src/router/oldAddresses.test.ts` 다.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from asgi_driver import http

from capa_simulation import screen_links
from capa_simulation.api import host

INDEX = "<!doctype html><title>Capa</title><div id=root></div>"
# 첫 배포(deploy/202609151052)에만 있던 화면 주소 — 지금 앱에서도 「없는 화면 주소」 다.
RETIRED = ("capacity_standards", "process_securement")


@pytest.fixture
def www(tmp_path: Path) -> Path:
    root = tmp_path / "release"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text(INDEX, encoding="utf-8")
    return root


def _targets() -> list[str]:
    found: list[str] = []
    for screen in screen_links.SCREENS:
        found += [screen.path, f"/{screen.href}", f"/{screen.href}/", f"/{screen.href}?theme=Dark"]
    for param in screen_links.LINK_PARAMS:
        path = next(item.path for item in screen_links.SCREENS if item.screen_id == param.screen_id)
        found.append(f"{path}?{param.name}=X")
    found += ["/mod-demo_tool-first_page", *(f"/{word}" for word in RETIRED)]
    return found


def test_every_old_screen_address_falls_back_to_the_shell(www: Path) -> None:
    app = host.create_host(www)
    for target in _targets():
        response = http(app, "GET", target)  # type: ignore[arg-type]
        assert response.status == 200, target
        assert response.text == INDEX, target
        assert response.header("cache-control") == "no-cache", target


def test_old_addresses_are_the_screen_link_table() -> None:
    """옛 주소 = 표의 주소 — 별명(옮김 표)을 두지 않는다. HOME 만 뿌리, 그 밖은 `/<낱말>`."""
    screens = screen_links.SCREENS
    assert [screen.path for screen in screens].count("/") == 1
    assert all(screen.path in ("/", f"/{screen.href}") for screen in screens)
    assert not set(RETIRED) & {screen.href for screen in screen_links.SCREENS}
