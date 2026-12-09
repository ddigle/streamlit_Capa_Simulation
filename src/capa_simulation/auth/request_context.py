# Purpose: 요청마다 신원 칸과 그 칸을 읽는 새 서버용 실제 · 화면 등급 판정 · 감사 해석기를 둔다.

"""요청 문맥의 신원 칸(사전 작업 12 의 최소판 — 새 서버 전용).

지금 앱의 판정기(`components/sso_identity.real_caller`)는 쿠키를 Streamlit 실행 문맥에서 읽는다.
새 서버(`capa_simulation.api`)에는 그 문맥이 없으므로 요청마다 한 칸(`ContextVar`)에 신원을 담고,
판정기 · 해석기가 그 칸을 읽는다. 지금 앱의 판정기는 고치지 않는다 — 이 모듈은 새 서버가 기동 때
`install_api_judge()` 로 꽂는다.

- **칸은 요청 하나의 것이다.** 문지기 자리의 미들웨어가 `bound(...)` 로 담고 요청이 끝나면 `finally`
  로 되돌린다. uvicorn 은 요청마다 새 작업을 만들고, Starlette 는 동기 처리기를 스레드 풀에서 돌릴
  때 문맥을 복사해 넘긴다 — 같은 일꾼 스레드를 다음 요청이 써도 앞 신원이 남지 않는다.
- **판정 차례는 지금 판정기(`_judged`)와 같다** — 운영 아님 → 제한 없음 · 앱 자신(`as_system`) →
  제한 없음 · 통합인증 켜짐 아님 → 관리자 · **칸이 비었으면 열람**(지금 「실행 문맥 없는 낯선
  스레드 → 열람」 의 짝) · 칸의 신원을 쓰는 순간 다시 검증 → 끝났으면 「로그인 끝남」, 아니면 등급
  파일의 등급. 판정기가 넘어지면 `grades.caller` 가 열람으로 읽는다.
- **판정기를 안 꽂으면 제한 없음이다**(`grades.caller`). 그래서 새 서버는 기동 때 꽂고 꽂혔는지
  단언한다(`install_api_judge` — 아니면 서버를 띄우지 않는다).
- **「이 등급으로 보기」 는 화면 판정만 따른다**(지금 `sso_identity.screen_grade` · `viewer_can` 의
  짝). 브라우저가 머리(`X-Capa-Preview-Grade`)로 실은 등급을 칸에 담고(꼴만 거른 값), 화면
  판정기(`api_screen_caller`)가 운영 + 통합인증 켜짐의 실제 개발자일 때만 그 등급으로 읽는다. 등급은
  열람 · 실무자 · 관리자 가운데 하나라 늘 낮추기만 한다. 쓰는 순간의 벽(`grades.require` · 감사
  표지)은 늘 실제 등급(`api_caller`)이다 — 지금 앱처럼 「저장은 내 실제 등급」.
- **화면 판정 자리는 이 모듈에 있다**(`screen_allowed` — 새 서버 창구의 화면 고르기 · 숨김 · 등급 밖
  누름 버림). 꽂힌 화면 판정기(`install_screen_source`)가 있으면 그것을, 없으면 실제 등급
  (`grades.caller`)을 본다. 지금 앱 `grades.allowed` 는 늘 실제 등급이고 고치지 않는다(보드 6 —
  지금 앱 src 0 줄) — 새 서버 창구는 `grades.allowed` 를 부르지 않는다(시험이 그물).

통합인증 꺼짐(개발 PC · 시험 빌드)에서는 칸에 신원이 없다 — 지금 앱의 개발 길과 같은 뜻으로
「운영 아님 → 제한 없음」 이 먼저 판정한다. 켜짐에서 문지기(`auth/gate.py`)가 검증한 신원을 이
칸에 넘기는 일은 문지기를 고치는 다음 몫이다.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Final

from capa_simulation.audit import recorder
from capa_simulation.auth import access_store, grade_store, grades, runtime
from capa_simulation.auth.config import SsoMode
from capa_simulation.auth.identity import Identity, session_check


@dataclass(frozen=True)
class RequestIdentity:
    """요청 하나의 신원 칸.

    `identity` 는 문지기가 검증한 신원이다(통합인증 꺼짐이면 없다). 본문 · 머리의 값을 신원으로
    쓰지 않는다. `tab` 은 새 화면이 싣는 브라우저 탭 표지(감사 `tab8` · 편집본 열쇠용 — 신원
    아님). `renewals` 는 쓰는 순간 다시 검증할 때 갱신 표를 볼지다 — 요청 안은 거짓(문지기와 같은
    엄격 판정), 일감 스레드는 참(맡길 때 잡은 신원이라 그 사이의 갱신을 견준다). `preview` 는
    브라우저가 실은 「이 등급으로 보기」 등급(`PREVIEW_GRADES` 꼴만 — 쓰는 것은 `preview_grade` 가
    자격을 본 뒤다).
    """

    identity: Identity | None
    tab: str | None = None
    renewals: bool = False
    preview: str | None = None


_LOGGER = logging.getLogger(__name__)
_CURRENT: ContextVar[RequestIdentity | None] = ContextVar("capa_request_identity", default=None)
_UNRESTRICTED = grades.Caller(grades.DEVELOPER, unrestricted=True)
_SCREEN_SOURCE: Callable[[], grades.Caller] | None = None
# 「이 등급으로 보기」 로 고를 수 있는 등급 — 지금 `sso_identity.PREVIEW_GRADES` 와 같다
# (시험이 묶는다).
PREVIEW_GRADES: Final = (grades.VIEWER, grades.EDITOR, grades.MANAGER)


@contextmanager
def bound(value: RequestIdentity | None) -> Iterator[None]:
    """그 안에서 신원 칸을 `value` 로 둔다. 무엇이 지나가도 끝에 되돌린다."""
    token = _CURRENT.set(value)
    try:
        yield
    finally:
        _CURRENT.reset(token)


def current() -> RequestIdentity | None:
    """지금 문맥의 신원 칸(요청 밖 · 칸을 담지 않은 스레드는 None)."""
    return _CURRENT.get()


def _now() -> int:
    return int(time.time())


def api_caller() -> grades.Caller:
    """새 서버의 「지금 쓰는 사람」 판정기(모듈 설명의 차례)."""
    cfg = runtime.config()
    if not cfg.operational:
        return _UNRESTRICTED
    if recorder.system_actor() is not None:
        return _UNRESTRICTED
    if cfg.mode is not SsoMode.ON:
        return grades.Caller(grades.MANAGER)
    held = current()
    if held is None or held.identity is None:
        return grades.Caller(grades.VIEWER)
    problem, _end = session_check(held.identity, cfg, _now(), renewals=held.renewals)
    if problem is not None:
        return grades.Caller(grades.VIEWER, ended=problem.value)
    return grades.Caller(grade_store.grade_of(cfg, held.identity.loginid))


def real_developer() -> bool:
    """요청 신원이 실제 개발자인가 — 지금 `sso_identity.viewer_is_developer` 와 같은 판정(통합인증이
    켜짐이 아니면 늘 거짓 · 미리 보기를 따르지 않는다). 「이 등급으로 보기」 의 자격이다."""
    cfg = runtime.config()
    if cfg.mode is not SsoMode.ON:
        return False
    held = current()
    if held is None or held.identity is None:
        return False
    return access_store.is_admin(cfg, held.identity.loginid)


def preview_available() -> bool:
    """「이 등급으로 보기」 를 세우나 — 운영 + 켜짐의 실제 개발자(지금
    `access_list_admin.preview_available`). 운영 아닌 곳은 제한이 없어 서지 않는다."""
    cfg = runtime.config()
    return cfg.operational and cfg.mode is SsoMode.ON and real_developer()


def preview_grade() -> str | None:
    """「이 등급으로 보기」 중이면 그 등급 — 운영 + 켜짐의 실제 개발자 요청에만 있다(지금
    `sso_identity.preview_grade`). 자격이 없으면 머리를 실어도 없는 것으로 본다."""
    held = current()
    if held is None or held.preview not in PREVIEW_GRADES:
        return None
    if not preview_available():
        return None
    return held.preview


def api_screen_caller() -> grades.Caller:
    """새 서버의 화면 판정기(`screen_allowed`) — 지금 `sso_identity.screen_grade` 와 같은 차례.

    꽂힌 실제 판정기(`grades.caller`)의 답을 바탕으로 — 제한 없음 · 로그인 끝남은 그대로, 실제
    등급이 개발자이고 「이 등급으로 보기」 중이면 그 등급. 쓰는 순간의 벽은 이것을 보지 않는다."""
    who = grades.caller()
    if who.unrestricted or who.ended is not None:
        return who
    if who.grade == grades.DEVELOPER:
        preview = preview_grade()
        if preview is not None:
            return grades.Caller(preview)
    return who


def api_actor() -> recorder.Actor | None:
    """감사 행위자 해석기 — 칸에 신원이 있으면 그 사람, 없으면 None(빈 행위자)."""
    held = current()
    if held is None or held.identity is None:
        return None
    loginid = held.identity.loginid
    return recorder.Actor(loginid, True, grade_store.grade_of(runtime.config(), loginid))


def install_screen_source(source: Callable[[], grades.Caller] | None) -> None:
    """화면 판정기를 꽂는다(같은 함수면 그대로). `None` 이면 뺀다(화면 판정도 실제 등급)."""
    global _SCREEN_SOURCE
    _SCREEN_SOURCE = source


def screen_source() -> Callable[[], grades.Caller] | None:
    """꽂힌 화면 판정기(시험이 「꽂혔다」 를 단언한다)."""
    return _SCREEN_SOURCE


def screen_caller() -> grades.Caller:
    """화면 판정의 사람 — 꽂힌 화면 판정기가 있으면 그것, 없으면 실제 등급(`grades.caller`).
    판정기가 넘어지면 열람(넓어지지 않는다)."""
    source = _SCREEN_SOURCE
    if source is None:
        return grades.caller()
    try:
        return source()
    except Exception:  # noqa: BLE001 — 판정기가 넘어져도 넓어지지 않는다
        _LOGGER.exception("화면 등급을 정하지 못했습니다 — 열람으로 읽습니다.")
        return grades.Caller(grades.VIEWER)


def screen_allowed(action: str) -> bool:
    """화면 등급으로 그 동작을 세우나(기록 없음 — 화면 고르기 · 숨김 · 등급 밖 누름 버림). 화면
    판정기가 꽂혀 있지 않으면 실제 등급(`grades.allowed` 와 같은 답)이다. 쓰는 순간의 벽은
    `grades.require` 다."""
    need = grades.need_of(action)
    who = screen_caller()
    if who.unrestricted:
        return True
    if who.ended is not None:
        return False
    return grades.at_least(who.grade, need)


def install_api_judge() -> None:
    """새 서버 기동 때 판정기 둘(실제 · 화면)을 꽂고 꽂혔는지 단언한다 — 안 꽂힌 채 뜨면 모든
    쓰기가 지난다."""
    grades.install_caller_source(api_caller)
    install_screen_source(api_screen_caller)
    if grades.caller_source() is not api_caller:
        raise RuntimeError("접속 등급 판정기를 꽂지 못했습니다 — 새 서버를 띄우지 않습니다.")
    if screen_source() is not api_screen_caller:
        raise RuntimeError("화면 등급 판정기를 꽂지 못했습니다 — 새 서버를 띄우지 않습니다.")
