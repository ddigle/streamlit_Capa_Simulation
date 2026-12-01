# Purpose: 요청마다 신원 칸(contextvars)과 그 칸을 읽는 새 서버용 등급 판정기 · 감사 해석기를 둔다.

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
- 「이 등급으로 보기」 는 받지 않는다 — 화면 값이고, 쓰기 벽은 늘 실제 등급이다.

통합인증 꺼짐(개발 PC · 시험 빌드)에서는 칸에 신원이 없다 — 지금 앱의 개발 길과 같은 뜻으로
「운영 아님 → 제한 없음」 이 먼저 판정한다. 켜짐에서 문지기(`auth/gate.py`)가 검증한 신원을 이
칸에 넘기는 일은 문지기를 고치는 다음 몫이다.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

from capa_simulation.audit import recorder
from capa_simulation.auth import grade_store, grades, runtime
from capa_simulation.auth.config import SsoMode
from capa_simulation.auth.identity import Identity, session_check


@dataclass(frozen=True)
class RequestIdentity:
    """요청 하나의 신원 칸.

    `identity` 는 문지기가 검증한 신원이다(통합인증 꺼짐이면 없다). 본문 · 머리의 값을 신원으로
    쓰지 않는다. `tab` 은 새 화면이 싣는 브라우저 탭 표지(감사 `tab8` · 편집본 열쇠용 — 신원
    아님). `renewals` 는 쓰는 순간 다시 검증할 때 갱신 표를 볼지다 — 요청 안은 거짓(문지기와 같은
    엄격 판정), 일감 스레드는 참(맡길 때 잡은 신원이라 그 사이의 갱신을 견준다).
    """

    identity: Identity | None
    tab: str | None = None
    renewals: bool = False


_CURRENT: ContextVar[RequestIdentity | None] = ContextVar("capa_request_identity", default=None)
_UNRESTRICTED = grades.Caller(grades.DEVELOPER, unrestricted=True)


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


def api_actor() -> recorder.Actor | None:
    """감사 행위자 해석기 — 칸에 신원이 있으면 그 사람, 없으면 None(빈 행위자)."""
    held = current()
    if held is None or held.identity is None:
        return None
    loginid = held.identity.loginid
    return recorder.Actor(loginid, True, grade_store.grade_of(runtime.config(), loginid))


def install_api_judge() -> None:
    """새 서버 기동 때 판정기를 꽂고 꽂혔는지 단언한다 — 안 꽂힌 채 뜨면 모든 쓰기가 지난다."""
    grades.install_caller_source(api_caller)
    if grades.caller_source() is not api_caller:
        raise RuntimeError("접속 등급 판정기를 꽂지 못했습니다 — 새 서버를 띄우지 않습니다.")
