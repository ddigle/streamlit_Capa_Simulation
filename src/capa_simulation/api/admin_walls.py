# Purpose: Admin 쓰기 넷(공지 · 사내 DB 계정 · 토큰 · 동기화 올리기)의 개발자 벽과 감사 줄을
# 서버 함수로 둔다.

"""Admin 의 「화면 콜백에만 있던 개발자 벽」 을 새 서버 함수 안으로(R3 ㄱ · 설계 `api.md` 5-2 · A8).

지금 앱은 공지 보내기 · 거두기, 사내 DB 계정 넣기 · 지우기, 토큰 넣기, 동기화 「지금 올리기」 를
화면 콜백이 「실제 개발자인가」 로 다시 보고, 거절 · 실패 · 성공 감사 줄도 화면이 남긴다
(`components/notice_admin.py` · `bdq_login_admin.py` · `bdq_token_admin.py` ·
`object_sync_status.py`).
그 뒤 쓰는 함수(`notice_board.send` · `bdq_login.login_from_form` · …)에는 벽이 없다. 새 화면은
콜백이 없으니 **창구가 부르는 이 함수들이 벽과 감사 줄을 진다** — 판정 · 감사 낱말(`ev` · `det`)은
지금 화면과 같다. 기존 서비스 파일(`notice_board` 등)에 옮기는 일은 본선 A8 몫이라 손대지
않는다(가정).

벽은 둘이다 — 섞지 않는다.

- **공지**(`notice_wall_locked`): 지금 `developer_wall_locked` 와 같다 — 운영 서버이고 실제 개발자가
  아니면 막는다. 개발 PC(운영 아님)는 연다.
- **사내 DB 계정 · 토큰 · 동기화 올리기**(`real_developer`): 지금 `viewer_is_developer` 와 같다 —
  통합인증이 켜짐이고 검증한 신원이 개발자일 때만 연다. 개발 PC 에서도 닫힌다(그래서 이 시험
  빌드에서는 늘 거절이다). `grades.require` 로 바꾸면 개발 PC 에서 열려 지금과 달라진다.

신원은 요청 칸(`auth.request_context`)이 든 것이다 — 문지기가 검증해 담는다(꺼짐 기동은 비어 있다).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, time
from typing import Any, Final

from capa_simulation import notice_board
from capa_simulation.audit import recorder as audit_recorder
from capa_simulation.auth import access_store, request_context, runtime
from capa_simulation.auth.config import SsoMode

# 감사 사건 이름 — 지금 화면 조각과 같은 낱말(시험이 묶는다).
AUDIT_NOTICE_SEND: Final = "admin_notice_send"
AUDIT_NOTICE_WITHDRAW: Final = "admin_notice_withdraw"
AUDIT_BDQ_SET: Final = "admin_bdq_login_set"
AUDIT_BDQ_DELETE: Final = "admin_bdq_login_delete"
AUDIT_TOKEN_SET: Final = "admin_token_set"
AUDIT_SYNC_PUSH: Final = "admin_sync_push"

# 거절 글 — 지금 화면 조각과 같은 값(시험이 묶는다).
NOTICE_NOT_ADMIN: Final = "개발자만 공지를 보내고 거둘 수 있습니다"
NOTICE_SENT: Final = "공지 보냄 · {until} 까지"
NOTICE_WITHDRAWN: Final = "공지 거둠"
NOTICE_CHANGED: Final = "서 있는 공지가 바뀌었습니다 — 서 있는 공지를 보고 다시 보내세요"
NOTICE_ENDED: Final = "서 있던 공지가 끝났거나 거둬졌습니다 — 다시 보내세요"
NOTICE_GONE: Final = "서 있는 공지가 바뀌어 거두지 않았습니다"
NOTICE_ALREADY_GONE: Final = "서 있던 공지는 이미 끝났거나 거둬졌습니다"
NEXT_DAY_WORD: Final = "내일 "
REPLACES_SUFFIX: Final = " · 서 있는 공지 바뀜"


class WallRefused(Exception):
    """벽이 막았다 — 창구는 403 과 이 글을 낸다."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class Outcome:
    """쓰기 한 번의 결과 — 창구가 봉투에 싣는다. `ok` 가 거짓이면 409(바뀜) · 422(입력).
    `fixable` 은 사용자가 고칠 수 있는 글 거부(`notice_board.NoticeInvalid`)라 창구가 200 +
    `refused` 로 내는 결과다(읽지 못한 끝 시각 같은 요청 꼴은 422 그대로)."""

    ok: bool
    message: str
    status: int = 200
    level: str = "success"
    data: dict[str, Any] | None = None
    fixable: bool = False


def _loginid() -> str | None:
    held = request_context.current()
    if held is None or held.identity is None:
        return None
    return held.identity.loginid


def real_developer() -> bool:
    """요청 신원이 실제 개발자인가 — 지금 `sso_identity.viewer_is_developer` 와 같은 판정.

    통합인증이 켜짐이 아니면 늘 거짓이다(미리 보기를 따르지 않는 실제 판정)."""
    cfg = runtime.config()
    if cfg.mode is not SsoMode.ON:
        return False
    loginid = _loginid()
    return loginid is not None and access_store.is_admin(cfg, loginid)


def notice_wall_locked() -> bool:
    """공지 · 공용 표시순서 · 표시명 붙여넣기의 두 번째 벽 — 지금 `developer_wall_locked` 와
    같다."""
    return runtime.config().operational and not real_developer()


# --------------------------------------------------------------------------- 공지
def _target(notice_id: str) -> dict[str, str]:
    return {"type": "notice", "id": notice_id}


def confirm_line(until: datetime, *, replaces: bool, now: datetime | None = None) -> str:
    """확인 팝업 값 한 줄 — `notice_admin.confirm_line` 과 같은 글(시험이 묶는다)."""
    day = NEXT_DAY_WORD if notice_board.is_next_day(until, now) else ""
    line = f"끝 {day}{notice_board.clock_text(until)}"
    return line + (REPLACES_SUFFIX if replaces else "")


def stale_seed(chosen: Any, seeded: object, moment: datetime) -> bool:
    """끝 시각 칸이 손대지 않은 기본값 그대로이고 그 기본값이 지났나 — `notice_admin.stale_seed` 와
    같은 판정(시험이 묶는다). 사람이 고른 값(심은 시각과 다름)은 지났어도 거짓이다."""
    if not isinstance(chosen, time) or not isinstance(seeded, str):
        return False
    try:
        target = datetime.fromisoformat(seeded)
    except ValueError:
        return False
    if target.utcoffset() is None:
        return False
    return chosen == target.time() and target <= moment


def seed_value(target: datetime) -> dict[str, str]:
    """끝 시각 칸에 심을 값 — 칸 글(`HH:MM`)과 심은 끝(날짜 · 시각대까지 — 다음 판정의 `seeded`)."""
    return {"until": target.strftime("%H:%M"), "seed": target.isoformat()}


def check_notice(raw: str, clock: Any, seeded: str = "") -> Outcome:
    """「보내기」 첫 누름 — 벽 · 글 · 끝 시각을 보고 확인 팝업에 쥘 값을 돌려준다(아직 쓰지
    않음). 손대지 않은 기본값(`seeded` 를 심은 그대로)이 지났으면 지금 기준 새 기본값으로 바꿔 보고
    그 값을 `renewed` 로 돌려준다 — 칸도 그 값으로 간다(지금 `_open_confirm` 의 `_seed_until`, 글
    거부 때도)."""
    if notice_wall_locked():
        raise WallRefused(NOTICE_NOT_ADMIN)
    moment = notice_board.now_kst()
    renewed: dict[str, str] | None = None
    if stale_seed(clock, seeded, moment):
        target = notice_board.default_until(moment)
        clock = target.time()
        renewed = seed_value(target)
    until = notice_board.until_from_time(clock, moment)
    try:
        text = notice_board.check(raw, until, now=moment)
    except notice_board.NoticeInvalid as exc:
        return Outcome(
            False,
            exc.message,
            status=422,
            level="error",
            data=None if renewed is None else {"renewed": renewed},
            fixable=True,
        )
    standing = notice_board.current(moment)
    expected = "" if standing is None else standing.id
    return Outcome(
        True,
        "",
        data={
            "text": text,
            "until": until.isoformat(),
            "expected": expected,
            "confirm": confirm_line(until, replaces=bool(expected), now=moment),
            "renewed": renewed,
        },
    )


def send_notice(text: str, until_iso: str, expected: str) -> Outcome:
    """팝업의 「보내기」 — 다시 판정하고 쥔 값을 그대로 보낸다(`notice_admin.submit_notice` 와 같은
    결과 · 감사 줄). 같은 내용을 두 번 보내면 저장이 같은 공지를 돌려준다(줄은 한 번)."""
    if notice_wall_locked():
        audit_recorder.record(AUDIT_NOTICE_SEND, out="denied", det={"result": "not_admin"})
        raise WallRefused(NOTICE_NOT_ADMIN)
    try:
        until = datetime.fromisoformat(until_iso)
    except ValueError:
        return Outcome(False, "끝 시각을 읽지 못했습니다", status=422, level="error")
    before = notice_board.current()
    try:
        notice = notice_board.send(text, until, expected=expected)
    except notice_board.NoticeChanged as exc:
        result, message = ("ended", NOTICE_ENDED) if exc.ended else ("changed", NOTICE_CHANGED)
        audit_recorder.record(AUDIT_NOTICE_SEND, out="fail", det={"result": result})
        return Outcome(False, message, status=409, level="warning")
    except notice_board.NoticeInvalid as exc:
        audit_recorder.record(AUDIT_NOTICE_SEND, out="fail", det={"result": "invalid"})
        return Outcome(False, exc.message, status=422, level="error", fixable=True)
    if before is None or before.id != notice.id:
        audit_recorder.record(
            AUDIT_NOTICE_SEND,
            tgt=_target(notice.id),
            det={"result": "sent", "until": notice.until.isoformat(timespec="minutes")},
        )
    # 보낸 뒤 첫 회차처럼 끝 시각 칸은 그때의 새 기본값으로 간다(지금 `CLEAR_KEY` → `_seed_until`).
    fresh = seed_value(notice_board.default_until(notice_board.now_kst()))
    return Outcome(
        True, NOTICE_SENT.format(until=notice_board.until_text(notice)), data={"fresh": fresh}
    )


def withdraw_notice(notice_id: str) -> Outcome:
    """「거두기」 — 다시 판정하고 그린 공지가 아직 서 있을 때만 걷는다(`withdraw_notice` 와
    같다)."""
    if notice_wall_locked():
        audit_recorder.record(
            AUDIT_NOTICE_WITHDRAW, out="denied", tgt=_target(notice_id), det={"result": "not_admin"}
        )
        raise WallRefused(NOTICE_NOT_ADMIN)
    if not notice_board.withdraw(notice_id):
        ended = notice_board.current() is None
        audit_recorder.record(
            AUDIT_NOTICE_WITHDRAW,
            out="fail",
            tgt=_target(notice_id),
            det={"result": "ended" if ended else "changed"},
        )
        message = NOTICE_ALREADY_GONE if ended else NOTICE_GONE
        return Outcome(False, message, status=409, level="warning")
    audit_recorder.record(
        AUDIT_NOTICE_WITHDRAW, tgt=_target(notice_id), det={"result": "withdrawn"}
    )
    return Outcome(True, NOTICE_WITHDRAWN)


# --------------------------------------------------------------------------- 사내 DB 계정 · 토큰
def _developer_or_refuse(event: str, message: str) -> None:
    if not real_developer():
        audit_recorder.record(event, out="denied", det={"result": "not_admin"})
        raise WallRefused(message)


def save_bdq_login(account: str, password: str) -> Outcome:
    """사내 DB 자동 로그인 계정 넣기 — `bdq_login_admin.submit_login` 의 벽 · 감사 줄을 진다."""
    from capa_simulation.components import bdq_login_admin as screen
    from capa_simulation.io import bdq_login

    _developer_or_refuse(AUDIT_BDQ_SET, screen.NOT_ADMIN_MESSAGE)
    if not account or not password:
        return Outcome(False, screen.BLANK_MESSAGE, status=422, level="error")
    outcome = bdq_login.login_from_form(account, password, _loginid() or "")
    result = outcome.result
    if outcome.saved:
        audit_recorder.record(
            AUDIT_BDQ_SET, det=screen._audit_det(outcome, {"result": "saved", "reason": ""})
        )
        return Outcome(True, f"BigDataQuery {screen.result_words(result)}")
    if result.ok:
        audit_recorder.record(
            AUDIT_BDQ_SET,
            out="fail",
            det=screen._audit_det(
                outcome, {"result": "save_failed", "reason": screen._code(outcome.save_failure)}
            ),
        )
        return Outcome(False, screen.SAVE_FAILED_MESSAGE, status=409, level="error")
    audit_recorder.record(
        AUDIT_BDQ_SET,
        out="fail",
        det=screen._audit_det(outcome, {"result": result.outcome, "reason": result.reason}),
    )
    return Outcome(False, screen.failure_line(result), status=409, level="error")


def forget_bdq_login() -> Outcome:
    """사내 DB 자동 로그인 계정 지우기 — `bdq_login_admin._delete` 의 벽 · 감사 줄을 진다."""
    from capa_simulation.components import bdq_login_admin as screen
    from capa_simulation.io import bdq_login

    _developer_or_refuse(AUDIT_BDQ_DELETE, screen.NOT_ADMIN_MESSAGE)
    write = bdq_login.forget_login()
    if write.ok:
        audit_recorder.record(AUDIT_BDQ_DELETE, det={"result": "deleted"})
        return Outcome(True, "저장된 계정을 지웠습니다")
    audit_recorder.record(AUDIT_BDQ_DELETE, out="fail", det={"result": screen._code(write.reason)})
    return Outcome(False, f"지우지 못했습니다 — {write.reason}", status=409, level="error")


def install_bdq_token(raw: str) -> Outcome:
    """사내 DB 예비 토큰 넣기 — `bdq_token_admin.install_from_dialog` 의 벽 · 감사 줄을 진다(값 ·
    지문은 싣지 않는다)."""
    from capa_simulation.components import bdq_token_admin as screen
    from capa_simulation.io import bdq_token

    _developer_or_refuse(AUDIT_TOKEN_SET, screen.NOT_ADMIN_MESSAGE)
    outcome = bdq_token.install_token(raw)
    if outcome.status == "refused":
        audit_recorder.record(AUDIT_TOKEN_SET, out="fail", det={"result": "refused"})
        return Outcome(False, f"넣지 않았습니다 — {outcome.reason}", status=422, level="error")
    if outcome.status == "same":
        audit_recorder.record(AUDIT_TOKEN_SET, det={"result": "same"})
        return Outcome(True, "같은 토큰이 이미 들어 있습니다 — 바뀐 것이 없습니다", level="info")
    expires = screen.read_current().expires_at
    audit_recorder.record(
        AUDIT_TOKEN_SET, det={"result": "installed", "expires": screen._utc_text(expires)}
    )
    when = "모름" if expires is None else screen._clock(expires, screen.SHORT_CLOCK_FORMAT)
    return Outcome(True, f"BigDataQuery 토큰을 넣었습니다 · 만료 {when}")


# --------------------------------------------------------------------------- 동기화 올리기
def request_sync_upload(running: Callable[[], Any] | None = None) -> Outcome:
    """「지금 올리기」 — `object_sync_status._upload_now` 의 벽 · 감사 줄을 진다."""
    from capa_simulation import object_sync_worker
    from capa_simulation.components import object_sync_status as screen

    _developer_or_refuse(AUDIT_SYNC_PUSH, screen.NOT_ADMIN_MESSAGE)
    worker = (running or object_sync_worker.running_worker)()
    if worker is None:
        audit_recorder.record(AUDIT_SYNC_PUSH, out="fail", det={"result": "no_worker"})
        return Outcome(False, screen.NO_WORKER_MESSAGE, status=409, level="error")
    audit_recorder.record(AUDIT_SYNC_PUSH, det={"result": "requested"})
    worker.request_now()
    return Outcome(True, "올리기를 시작했습니다")
