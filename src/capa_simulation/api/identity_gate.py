# Purpose: 새 서버 요청마다 쿠키를 다시 검증한 신원 · 탭 표지 · 미리 보기 등급을 칸에 담고 되돌린다.

"""신원 칸 미들웨어(순수 ASGI).

지금 문지기(`auth/gate.py`)는 쿠키를 검증하고 그 신원을 버린다. 새 서버는 문지기를 고치지 않고(그
파일은 지금 앱과 같이 쓴다) 그 안쪽의 이 미들웨어가 **요청마다 세션 쿠키를 다시 검증**해 신원 칸
(`auth/request_context`)에 담는다 — 지금 앱의 둘째 벽(`app.py` 의
`sso_identity.require_signed_in`)이 문지기 뒤에서 쿠키를 다시 보는 것과 같은 꼴이다. 검증은 문지기
http 와 같은 새 요청의 엄격 판정(`identity.identity_from_cookie_header` — 서명 · 그 토큰의 끝 ·
로그아웃 폐기 · 접속 명단)이다.

- **통합인증이 켜짐일 때만 신원이 선다.** 꺼짐(개발 PC · 시험 빌드)은 지금 앱과 같은 뜻으로 로그인
  없이 열리고 칸의 신원은 빈다(판정기가 「운영 아님 → 제한 없음」 · 「켜짐 아님 → 관리자」 로 먼저
  가른다). 막힘은 문지기가 앞에서 모두 막는다.
- **문지기 없이 뜬 서버는 신원을 넘기지 않는다**(`runtime.gate_installed` — 문지기가 만들어질 때
  세운 표지). 지금 앱이 「문지기 없이 시작됨」 으로 멈추는 자리의 짝이라 그때는 모두 열람이다.
- 쿠키가 신원이 아니면(없음 · 끝남 · 로그아웃 · 명단 밖 · 위조) 칸의 신원은 빈다 → 판정기가 열람으로
  읽는다. 문지기(`api/session_gate.py`)가 그런 요청을 이미 401 로 돌려보내므로 여기 닿는 것은 그
  사이에 끝난 드문 요청뿐이다.

새 화면이 싣는 탭 표지(`X-Capa-Tab`)와 「이 등급으로 보기」 등급(`X-Capa-Preview-Grade` — 꼴만 거른
값, 따를지는 화면 판정기가 실제 개발자일 때만 정한다)도 함께 담는다.

http 만 본다. 칸은 `finally` 로 되돌린다 — 응답을 보내다 끊겨도 다음 요청에 남지 않는다.
"""

from __future__ import annotations

import re
import time
from typing import Final

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from capa_simulation.auth import runtime
from capa_simulation.auth.config import SsoMode
from capa_simulation.auth.gate import request_headers
from capa_simulation.auth.identity import Identity, identity_from_cookie_header
from capa_simulation.auth.request_context import PREVIEW_GRADES, RequestIdentity, bound

TAB_HEADER: Final = "x-capa-tab"
# 「이 등급으로 보기」 등급 머리 — 브라우저 탭 하나의 화면 값(지금 그 창의 세션 칸).
PREVIEW_HEADER: Final = "x-capa-preview-grade"
# 탭 표지 꼴 — 브라우저가 지은 짧은 id(sessionStorage). 꼴 밖이면 없는 것으로 본다.
_TAB_PATTERN: Final = re.compile(r"[A-Za-z0-9_-]{1,64}")


def tab_mark(raw: str | None) -> str | None:
    """머리 값이 탭 표지 꼴이면 그 값, 아니면 None."""
    if raw is None:
        return None
    value = raw.strip()
    return value if _TAB_PATTERN.fullmatch(value) else None


def preview_mark(raw: str | None) -> str | None:
    """머리 값이 고를 수 있는 등급(열람 · 실무자 · 관리자)이면 그 값, 아니면 None."""
    if raw is None:
        return None
    value = raw.strip()
    return value if value in PREVIEW_GRADES else None


def gate_identity(scope: Scope) -> Identity | None:
    """이 요청의 세션 쿠키를 지금 다시 검증한 신원(모듈 설명). 켜짐이 아니거나 문지기 없이 떴거나
    쿠키가 신원이 아니면 None. 같은 이름의 쿠키 머리가 여럿이면 문지기와 같이 잇는다
    (`gate.request_headers`). 시험은 이 함수를 바꿔 끼운다."""
    cfg = runtime.config()
    if cfg.mode is not SsoMode.ON or not runtime.gate_installed():
        return None
    found = identity_from_cookie_header(request_headers(scope).get("cookie"), cfg, int(time.time()))
    return found if isinstance(found, Identity) else None


class RequestIdentityGate:
    """요청마다 신원 칸을 담는다(신원 · 탭 표지 · 「이 등급으로 보기」 등급)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        held = RequestIdentity(
            identity=gate_identity(scope),
            tab=tab_mark(headers.get(TAB_HEADER)),
            preview=preview_mark(headers.get(PREVIEW_HEADER)),
        )
        with bound(held):
            await self.app(scope, receive, send)
