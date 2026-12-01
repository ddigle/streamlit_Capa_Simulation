# Purpose: 요청마다 신원 칸과 새 서버 판정기 · 해석기의 차례 · 기본값 · 섞이지 않음을 지킨다.

"""신원 칸(사전 작업 12 최소판) 시험.

지켜야 할 기본값 셋 — 칸이 빈(낯선) 요청 · 스레드는 열람, 판정기가 넘어지면 열람, 행위자를 못
정하면 빈 행위자 — 과 판정 차례(지금 `_judged` 와 같음)를 본다. 칸은 요청이 끝나면 되돌아가고,
겹쳐 도는 요청끼리 섞이지 않는다.
"""

from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import Iterator

import pytest
from sso_support import LOGINID, OTHER_LOGINID, use_config

from capa_simulation.audit import recorder
from capa_simulation.auth import grades, names, request_context, runtime
from capa_simulation.auth.identity import Identity


@pytest.fixture(autouse=True)
def _fresh_runtime() -> Iterator[None]:
    runtime.reset()
    yield
    runtime.reset()


def _identity(loginid: str, *, ended: bool = False) -> Identity:
    now = int(time.time())
    start = now - (200_000 if ended else 10)
    return Identity(
        loginid=loginid,
        name="개발 사용자",
        dept="개발부서",
        iat=start,
        exp=start + 3_600,
        jti="jti-demo",
        sid="sid-demo",
        auth_time=start,
    )


def test_the_slot_is_empty_outside_a_request_and_restored_after() -> None:
    assert request_context.current() is None
    held = request_context.RequestIdentity(identity=None, tab="tab-1")
    with request_context.bound(held):
        assert request_context.current() is held
        with request_context.bound(None):
            assert request_context.current() is None
        assert request_context.current() is held
    assert request_context.current() is None


def test_the_slot_is_restored_even_when_the_body_raises() -> None:
    with pytest.raises(RuntimeError), request_context.bound(request_context.RequestIdentity(None)):
        raise RuntimeError("끊김")
    assert request_context.current() is None


def test_development_without_sso_is_unrestricted_like_the_current_app() -> None:
    caller = request_context.api_caller()

    assert caller.unrestricted and caller.grade == grades.DEVELOPER


def test_production_with_sso_off_is_manager_like_the_current_app(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(names.ENV_APP_ENV, "prod")
    monkeypatch.setenv(names.ENV_SSO, "off")

    assert request_context.api_caller() == grades.Caller(grades.MANAGER)


def test_the_app_itself_is_unrestricted_before_any_grade() -> None:
    use_config()
    with recorder.as_system():
        assert request_context.api_caller().unrestricted


def test_an_empty_slot_reads_as_viewer_when_sso_is_on() -> None:
    use_config()

    assert request_context.api_caller() == grades.Caller(grades.VIEWER)
    with request_context.bound(request_context.RequestIdentity(identity=None, tab="t")):
        assert request_context.api_caller() == grades.Caller(grades.VIEWER)


def test_a_bound_identity_is_checked_again_at_the_moment_of_writing() -> None:
    use_config()
    developer = request_context.RequestIdentity(_identity(LOGINID))
    viewer = request_context.RequestIdentity(_identity(OTHER_LOGINID))
    ended = request_context.RequestIdentity(_identity(LOGINID, ended=True))

    with request_context.bound(developer):
        assert request_context.api_caller() == grades.Caller(grades.DEVELOPER)
    with request_context.bound(viewer):
        assert request_context.api_caller() == grades.Caller(grades.VIEWER)
    with request_context.bound(ended):
        caller = request_context.api_caller()
    assert caller.grade == grades.VIEWER and caller.ended is not None


def test_the_actor_is_empty_without_an_identity() -> None:
    assert request_context.api_actor() is None
    with request_context.bound(request_context.RequestIdentity(identity=None, tab="t")):
        assert request_context.api_actor() is None
    use_config()
    with request_context.bound(request_context.RequestIdentity(_identity(LOGINID))):
        actor = request_context.api_actor()
    assert actor is not None and actor.actor == LOGINID and actor.verified


def test_installing_the_judge_is_asserted() -> None:
    request_context.install_api_judge()

    assert grades.caller_source() is request_context.api_caller


def test_a_judge_that_falls_over_reads_as_viewer(monkeypatch: pytest.MonkeyPatch) -> None:
    request_context.install_api_judge()

    def broken() -> grades.Caller:
        raise RuntimeError("판정기 넘어짐")

    monkeypatch.setattr(runtime, "config", broken)

    assert grades.caller() == grades.Caller(grades.VIEWER)


def test_a_stranger_thread_does_not_inherit_the_slot() -> None:
    """칸을 담은 문맥에서 세운 새 스레드는 칸을 물려받지 않는다 — 열람 쪽으로 닫힌다."""
    use_config()
    seen: list[grades.Caller] = []
    with request_context.bound(request_context.RequestIdentity(_identity(LOGINID))):
        worker = threading.Thread(target=lambda: seen.append(request_context.api_caller()))
        worker.start()
        worker.join()

    assert seen == [grades.Caller(grades.VIEWER)]


def test_overlapping_requests_never_see_each_others_identity() -> None:
    """요청 서른 개를 신원 넷으로 섞어 한꺼번에 — 스레드 풀 일꾼을 돌려 써도 섞이지 않는다."""
    use_config()
    identities = [
        request_context.RequestIdentity(_identity(LOGINID), tab="dev"),
        request_context.RequestIdentity(_identity(OTHER_LOGINID), tab="other"),
        request_context.RequestIdentity(None, tab="none"),
    ]

    def judged() -> tuple[str | None, grades.Caller]:
        held = request_context.current()
        time.sleep(0.002)
        return (held.tab if held else None), request_context.api_caller()

    async def one(held: request_context.RequestIdentity) -> tuple[str | None, grades.Caller]:
        from anyio import to_thread

        with request_context.bound(held):
            return await to_thread.run_sync(judged)

    async def many() -> list[tuple[str | None, grades.Caller]]:
        return list(await asyncio.gather(*(one(identities[i % 3]) for i in range(30))))

    results = asyncio.run(many())
    expected = {
        "dev": grades.Caller(grades.DEVELOPER),
        "other": grades.Caller(grades.VIEWER),
        "none": grades.Caller(grades.VIEWER),
    }

    for index, (tab, caller) in enumerate(results):
        assert tab == identities[index % 3].tab
        assert caller == expected[str(tab)]
    assert request_context.current() is None
