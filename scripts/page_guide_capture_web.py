# Purpose: 가이드 촬영 계획의 같은 낱말을 새 화면(React)에서 몰고 재어 찍는다.

"""따라하기 가이드 촬영기 — 새 화면 판.

계획의 `surface` 가 `web` 이면 `scripts/build_page_guide.py` 가 이 촬영기를 쓴다. 동작 · 표적 낱말,
가림, 찍기, 실패를 적는 꼴은 지금 화면 판(`page_guide_capture.Camera`) 그대로이고, 화면 이름에 기댄
몫만 바꾼다 — 표적 찾기는 `page_guide_helpers_web.js` 가 `window.__g` 의 같은 이름을 덮어 맡는다.

- `key:` 표적은 새 화면 요소의 `data-key` 다(지금 위젯 key 와 이름이 같은 것이 많다).
- 쉼은 새 화면이 내는 `data-test-script-state` 와 머리 진행 줄이 함께 멎은 때다.
- 찍기 전에 오른쪽 아래 알림창이 걷힐 때까지 기다린다(그림을 가리고 찍을 때마다 달라진다).
- 화면을 여는 길은 사이드바 링크다. 접힌 묶음은 펴고, 개발 로그인이 서면 누른다.
- 운영 서버에서 개발자에게만 서는 선택지(Space 조건 카드의 `live`)는 답에서 걷고 찍는다 — 확인용
  서버는 운영이 아니라 모두 세우는데 가이드는 모든 사람이 본다.
"""

from __future__ import annotations

import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Final

import page_guide_capture as base

WEB_HELPERS_JS: Final = (
    base.HELPERS_JS
    + ";\n"
    + Path(__file__).with_name("page_guide_helpers_web.js").read_text(encoding="utf-8")
)
LOGIN_JS: Final = "!!document.querySelector('[data-key=dev_login_enter]')"
TOAST_TIMEOUT_SECONDS: Final = 30.0
SPACE_VIEW_PATTERN: Final = "**/views/space-status*"
SPACE_CARD_PATH: Final = ("data", "screen", "card")


def without_developer_choices(body: Any) -> Any:
    """Space 현황 답에서 개발자에게만 서는 색 기준 묶음(`screen.card.live`)을 걷는다 — 볼 수 없는
    사람이 받는 답과 같은 꼴이다."""
    node: Any = body
    for name in SPACE_CARD_PATH:
        node = node.get(name) if isinstance(node, dict) else None
    if isinstance(node, dict) and node.get("live") is not None:
        node["live"] = None
    return body


def _answer_without_developer_choices(route: Any) -> None:
    response = route.fetch()
    if "application/json" not in response.headers.get("content-type", ""):
        route.fulfill(response=response)
        return
    route.fulfill(response=response, json=without_developer_choices(response.json()))


class WebCamera(base.Camera):
    """새 화면 세션 하나를 계획의 낱말로 몬다."""

    helpers = WEB_HELPERS_JS

    def _enter_app(self, op: Mapping[str, Any]) -> None:
        self.page.route(SPACE_VIEW_PATTERN, _answer_without_developer_choices)
        self.page.goto(
            self.base_url,
            wait_until="domcontentloaded",
            timeout=base.INTRO_TIMEOUT_SECONDS * 1000,
        )
        deadline = time.monotonic() + base.INTRO_TIMEOUT_SECONDS
        while True:
            if time.monotonic() > deadline:
                raise base.CaptureError("기다림 넘음 — 입장 화면")
            if self.safe(LOGIN_JS):
                self.page.locator("[data-key=dev_login_enter]").click()
            state = self.safe(base.INTRO_STATE_JS)
            if state == "ready":
                self.js(base.INTRO_CLICK_JS)
            elif state == "hidden" and self.safe("__g.navs().length"):
                break
            time.sleep(0.3)
        self.settle()
        time.sleep(2.0)

    def _nav(self, op: Mapping[str, Any]) -> None:
        super()._nav(op)
        # 화면 몸은 주소가 바뀐 뒤에 선다 — 본문이 글을 낼 때까지 기다린다.
        self.wait_for(
            lambda: self.safe("(()=>{const m=__g.main(); return m ? m.innerText.length : 0})()"),
            lambda size: bool(size) and size > 60,
            base.SETTLE_TIMEOUT_SECONDS,
            "화면 본문",
        )
        self.settle()

    def _fill(self, op: Mapping[str, Any]) -> None:
        label, value = str(op["label"]), str(op["value"])
        kind = self.js("__g.widgetKind(arg)", label)
        if kind == "select":
            if not self.js("__g.pickOption(arg[0], arg[1])", [label, value]):
                raise base.CaptureError("고를 값 없음")
        elif kind == "stSelectbox":
            # 새 화면의 고르기 단추는 글을 받지 않는다 — 편 목록에서 그 항목을 누른다.
            self.click(f"__g.fillInput({base._q(label)})")
            time.sleep(0.8)
            option = self.js("__g.optionFor(arg)", value)
            if option is None:
                raise base.CaptureError("고를 값 없음")
            self.click_at(option)
        else:
            super()._fill(op)
            return
        self.settle()
        time.sleep(0.4)

    def _grid_edit(self, op: Mapping[str, Any]) -> None:
        """새 화면 표는 보이는 줄만 그린다 — 고칠 줄이 설 때까지 한 화면씩 굴린 뒤 같은 길로
        고친다."""
        grid = self.expr(op["grid"])
        spec = {"row": op["row"], "rowColumn": op.get("row_column"), "column": op["column"]}
        self.js(f"__g.gridScroll({grid}, true)")
        for _ in range(base.EGRID_SCROLL_PAGES):
            time.sleep(0.25)
            if self.js(f"__g.locateCell({grid}, arg)", spec) is not None:
                break
            if not self.js(f"__g.gridScroll({grid}, false)"):
                break
        super()._grid_edit(op)

    def mask(self) -> None:
        self.wait_for(
            lambda: self.safe("__g.toasts()"),
            lambda count: count == 0,
            TOAST_TIMEOUT_SECONDS,
            "알림창 걷힘",
        )
        super().mask()
