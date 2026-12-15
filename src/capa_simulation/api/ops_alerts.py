# Purpose: 새 서버 바깥 틀 알림 판정 — 개발자 상태 알림(AD · SY) · 로그인 최대 시간 알림 · 서버
# 재시작 표지를 요청 칸 신원으로 짓는다.

"""바깥 틀(`GET /api/v1/shell/status` 의 `shell/alerts`)에 싣는 운영 알림(장부 F6 · F2 의 AD-20).

지금 앱은 이 알림들을 `app.py` 가 회차마다 그리는 함수(`render_*_alert`)로 낸다. 새 서버는 **판정 ·
글을 두 벌 짓지 않고** 그 함수를 그대로 불러 표지만 받는다(`alert_capture.captured` — 지금 앱 함수가
낸 `alerts.emit` 을 그리지 않고 모음). 바꾸는 것은 「누가 보나」 판정 하나다.

- **개발자 판정 바꿔 끼우기**(`_judged_by_request`): 빌린 함수는 개발자 몫을 지금 앱 판정
  (`admin_view.developer_alerts_visible` · `sso_identity.viewer_is_developer`)으로 가른다 — 둘 다
  Streamlit 쿠키 · 세션 칸을 읽어 새 서버 요청에서는 통합인증 켜짐이면 늘 「개발자 아님」 이 된다.
  그래서 부르는 동안만, 부르는 스레드에만 새 서버 판정(요청 칸 — `developer_alerts_visible` ·
  `admin_walls.real_developer`)을 돌려주는 대역을 그 이름 자리에 끼운다(다른 스레드는 원래 함수).
  부하 알림의 판정(`load_signal`)도 같은 자리에서 창구 요청 부하 값(`start_check_view.load_signal`)
  으로 바꾼다 — 지금 판정은 Streamlit 세션 수를 읽는다.
- **알림 갈래**(지금 `app.py` 차례): 시작 점검 `AD-01` · 화면 오류 `AD-22` · 서버 부하 `AD-26` ·
  토큰 넷 `AD-10` · `AD-11` · `AD-23` · `AD-24` · 동기화 여덟 `SY-01` ~ `SY-08`. 낼 일이 있을 수
  없는 프로세스(결과 파일 · CD 전용 환경변수 · 동기화 설정이 없는 개발 PC — 프로세스 동안 그대로)는
  빌린 함수가 아무것도 내지 않아 빈 목록이다(지문 덩이 `shell/alerts` 그대로).
- **새 서버만의 갈래**(`_own`) — 지금 앱에 없는 알림은 빌릴 함수가 없어 여기서 짓는다. 지금은
  `SY-09` 하나다(`render_unsynced_saves_alert` — 올리기가 멈춘 동안 저장한 DB 가 있음, 누구에게나).
  재료는 빌린 동기화 갈래와 같은 일꾼 사본이고 같은 조건(`sync_alerts_possible`)에서만 표지를
  쓴다.
- **넘어져도 상태 창구는 선다**: 갈래 하나가 예외를 내면 그 갈래만 빼고 로그 한 줄.
- **로그인 최대 시간 10분 전**(`AD-20` — `expiry_notes`): 요청 칸 신원의 최대 시간 끝이 10분 안이면
  사건 알림 하나(고정 id — 그 로그인 묶음 지문, 화면이 같은 탭에서 한 번만 띄운다). 판정은 지금
  `sso_expiry.minutes_to_cap` 그대로.
- **서버 재시작 표지**(`GL-07` — `restart_payload`): 프로세스마다 한 번 정한 부트 표지와 알림 표지.
  탭이 앞서 받은 표지와 견주어 다르면 띄우는 일은 바깥 틀 몫이다.

이 모듈은 머리에서 Streamlit 을 들이지 않는다(빌린 함수는 부를 때 늦게 들인다).
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    from capa_simulation.services.object_storage_manifest import DatasetName

_LOGGER = logging.getLogger(__name__)

_SWAP_LOCK: Final = threading.Lock()
_BOOT_LOCK: Final = threading.Lock()
_BOOT: dict[str, str] = {}
# 「마지막으로 정본에 올라간 저장」 줄 머리 — 지금 `alert_center.LAST_SAVE_PREFIX` 와 같은 글(시험이
# 묶는다 — 그 모듈은 들일 때 화면 조각을 등록해 부르지 않는다).
LAST_SAVE_PREFIX: Final = "마지막으로 정본에 올라간 저장"


def developer_alerts_visible() -> bool:
    """지금 `admin_view.developer_alerts_visible` 의 새 판 — 요청 칸으로 개발자 몫(`diag.full` ·
    운영 아닌 켜짐은 실제 개발자 — `stop_panel_view.fold_visible`)이거나 「이 등급으로 보기」 중."""
    from capa_simulation.api import stop_panel_view
    from capa_simulation.auth import request_context

    try:
        return request_context.preview_grade() is not None or stop_panel_view.fold_visible()
    except Exception:  # noqa: BLE001 — 판정이 넘어지면 닫힌 쪽(개발자 아님)
        return False


def real_developer() -> bool:
    """요청 칸 신원이 실제 개발자인가(`admin_walls.real_developer` — 미리 보기를 따르지 않음)."""
    from capa_simulation.api import admin_walls

    try:
        return admin_walls.real_developer()
    except Exception:  # noqa: BLE001 — 판정이 넘어지면 닫힌 쪽
        return False


def _routed(
    original: Callable[..., Any], value: Callable[[], Any], owner: int
) -> Callable[..., Any]:
    def judged(*args: Any, **kwargs: Any) -> Any:
        if threading.get_ident() != owner:
            return original(*args, **kwargs)
        return value()

    return judged


@contextmanager
def _judged_by_request() -> Iterator[None]:
    """빌린 알림 함수가 읽는 판정 이름 자리에 새 서버 판정을 끼운다 — 이 스레드만, 나갈 때
    되돌린다."""
    from capa_simulation.api import start_check_view
    from capa_simulation.components import (
        container_start_check,
        object_sync_status,
        page_failure_card,
        sso_identity,
    )

    alerts_visible = developer_alerts_visible()
    developer = real_developer()
    owner = threading.get_ident()
    swaps: list[tuple[Any, str, Callable[[], Any]]] = [
        (container_start_check, "developer_alerts_visible", lambda: alerts_visible),
        (object_sync_status, "developer_alerts_visible", lambda: alerts_visible),
        (page_failure_card, "developer_alerts_visible", lambda: alerts_visible),
        (sso_identity, "viewer_is_developer", lambda: developer),
        (container_start_check, "load_signal", start_check_view.load_signal),
    ]
    with _SWAP_LOCK:
        saved = [(module, name, getattr(module, name)) for module, name, _ in swaps]
        try:
            for (module, name, value), (_, _, original) in zip(swaps, saved, strict=True):
                setattr(module, name, _routed(original, value, owner))
            yield
        finally:
            for module, name, original in saved:
                setattr(module, name, original)


def _borrowed() -> list[tuple[str, Callable[[], Any]]]:
    """지금 `app.py` 가 회차마다 부르는 알림 함수(차례 그대로)."""
    from capa_simulation.components import (
        container_start_check,
        object_sync_status,
        page_failure_card,
    )

    return [
        ("start_check", container_start_check.render_start_check_alert),
        ("page_failure", page_failure_card.render_page_failure_alert),
        ("load", container_start_check.render_load_alert),
        ("token", container_start_check.render_token_alert),
        ("object_sync", object_sync_status.render_object_sync_alerts),
    ]


def _own() -> list[tuple[str, Callable[[], Any]]]:
    """새 서버만 내는 알림 함수(빌린 갈래 뒤)."""
    return [("unsynced_saves", render_unsynced_saves_alert)]


UNSYNCED_SAVES_CODE: Final = "SY-09"
UNSYNCED_SAVES_SHORT: Final = "저장이 아직 버킷에 오르지 않음"
# 멈춘 까닭이 「게시하지 못한 세대가 있음」 일 때(개발자 · 누구나 읽는 꼴) — 그 세대에 담긴 저장은
# 스냅샷이 버킷에 있고, 되돌리기로 그 세대를 고르면 정본에 든다. 서버는 어느 쪽인지 모른다.
UNPUBLISHED_SHORT: Final = "게시하지 못한 세대가 있어 올리기가 멈춤"
UNPUBLISHED_READER_SHORT: Final = "저장이 다음 배포에 보이지 않을 수 있음"


def unsynced_saves() -> tuple[str | None, tuple[DatasetName, ...]]:
    """(멈춘 까닭, 버킷에 오르지 않은 DB) — 올리기가 멈춘(`SY-03` 판정) 동안 바뀐 DB 가 있을 때만
    DB 가 찬다. 올리기 실패(`SY-02`)는 그 알림이 이미 「저장이 정본에 올라가지 못함」 이다."""
    from capa_simulation import sync_boot
    from capa_simulation.components import object_sync_status as screen
    from capa_simulation.services.object_storage_manifest import DATASET_NAMES

    if not sync_boot.is_managed():
        return None, ()
    status, health = screen.current_health()
    if health.blocked is None or status is None:
        return health.blocked, ()
    return health.blocked, tuple(name for name in DATASET_NAMES if status.dirty.get(name))


def render_unsynced_saves_alert() -> None:
    """`SY-09` — 저장은 받되(막지 않는다) 그 저장이 아직 버킷에 오르지 않았음을 누구에게나 알린다.

    지문 내용은 DB 이름 목록이라 멈춘 동안 다른 DB 에 첫 저장이 들면 다시 뜬다. 짧은 글 · 전문은
    지금 `SY-02` · `SY-03` 과 같은 꼴 — 누구나 읽는 꼴(끝 「개발자에게 알려 주세요」)과 개발자 몫
    전문(멈춘 까닭 · CI/CD · 환경변수 표 · 「그 화면으로」 Admin 「DB 동기화」)이다.

    멈춘 까닭이 「게시하지 못한 세대가 있음」 이면 그 세대에 담긴 저장은 스냅샷이 버킷에 있고 그
    뒤의 저장만 이 서버에 있다(`object_sync_engine._park_pending`). 변경 표시는 두 경우 모두, 또
    되돌리기로 그 세대가 정본이 된 뒤에도 서 있어 여기서 가르지 않고, 셋 다에 맞는
    글(`_unpublished_texts`)을 낸다 — 「정본에 들지 않았다」 고 단언하지 않고, 되돌리기로 그 세대를
    고른 뒤의 CI/CD 를 「저장이 사라진다」 고 말리지 않는다.
    """
    from capa_simulation import alerts, sync_boot
    from capa_simulation.components import object_sync_status as screen
    from capa_simulation.navigation import ADMIN_AREA
    from capa_simulation.page_bootstrap import ADMIN_TAIL
    from capa_simulation.page_tabs_state import tab_label
    from capa_simulation.services.object_storage_manifest import DATASET_LABELS, PushDecision

    if not sync_boot.sync_alerts_possible():
        return
    admin = developer_alerts_visible()
    blocked, names = unsynced_saves()
    active = bool(names)
    labels = " · ".join(DATASET_LABELS[name] for name in names)
    reason = "" if blocked is None else screen.BLOCKED_LABELS.get(blocked, blocked)
    if not active:
        text = full = None
    elif blocked == PushDecision.BLOCKED_UNPUBLISHED.value:
        text, full = _unpublished_texts(labels, admin=admin, tail=ADMIN_TAIL)
    elif admin:
        text = f"{UNSYNCED_SAVES_SHORT} — {labels}"
        full = (
            f"올리기가 멈춘 동안({reason}) 저장한 {labels} DB 가 아직 버킷에 오르지 않았습니다. "
            "이 서버에만 있어 CI/CD 를 누르거나 C-DEP 환경변수 표를 고치면(어느 칸이든 pod 가 다시 "
            "뜸) 사라집니다. Admin 「DB 동기화」 와 런북 「세대 되돌리기」 를 보세요."
        )
    else:
        text = f"{UNSYNCED_SAVES_SHORT}{ADMIN_TAIL}"
        full = (
            "올리기가 멈춘 동안 저장한 것이 아직 버킷(정본)에 오르지 않았습니다 — 이 서버에만 "
            "있어 다음 배포에 사라질 수 있습니다. 개발자에게 알려 주세요."
        )
    to_panel = admin and active
    alerts.state(
        UNSYNCED_SAVES_CODE,
        scope=None,
        content=list(names) or None,
        active=active,
        text=text,
        full=full,
        goto=(tab_label(ADMIN_AREA), ADMIN_AREA.href) if to_panel else None,
        target=screen.sync_panel_target() if to_panel else None,
    )


def _unpublished_texts(labels: str, *, admin: bool, tail: str) -> tuple[str, str]:
    """게시하지 못한 세대가 있어 멈춘 동안의 `SY-09` (짧은 글, 전문) — 담긴 저장과 그 뒤의 저장을
    나눠 말한다. 되돌리기로 그 세대가 정본이 된 뒤에도 맞는 말만 쓴다."""
    if not admin:
        return (
            f"{UNPUBLISHED_READER_SHORT}{tail}",
            "올리기가 멈췄습니다 — 저장한 것이 다음 배포에 보이지 않을 수 있습니다. 개발자에게 "
            "알려 주세요.",
        )
    return (
        f"{UNPUBLISHED_SHORT} — {labels}",
        f"게시하지 못한 세대가 있어 올리기가 멈췄습니다(저장한 DB — {labels}). 그 세대에 담긴 "
        "저장은 스냅샷이 버킷에 남아 있고, 그 뒤의 저장만 이 서버에 있어 CI/CD 를 누르거나 C-DEP "
        "환경변수 표를 고치면(어느 칸이든 pod 가 다시 뜸) 사라집니다. 런북 「세대 되돌리기」 로 "
        "이어 갈 세대를 고른 뒤 CI/CD 로 받습니다 — 목록에 그 세대가 없으면 CI/CD 전에 알려 "
        "주세요.",
    )


def _without_blank_page(note: dict[str, Any]) -> dict[str, Any]:
    """화면이 없는 표지(「그 화면으로」 없는 알림)는 화면 칸을 걷는다 — 바깥 틀이 지금 화면을
    단다."""
    if not note.get("page"):
        note.pop("page", None)
        note.pop("href", None)
    return note


def state_notes() -> list[dict[str, Any]]:
    """개발자 상태 알림 표지들(조건이 없으면 해소 표지) — 낼 일이 없는 프로세스는 빈 목록."""
    from capa_simulation.api.alert_capture import captured

    notes: list[dict[str, Any]] = []
    for name, render in (*_borrowed(), *_own()):
        try:
            with captured("", "") as bucket, _judged_by_request():
                render()
        except Exception:  # noqa: BLE001 — 알림 한 갈래가 상태 창구를 멈추지 않는다
            _LOGGER.exception("운영 알림을 짓지 못했습니다(%s).", name)
            continue
        notes.extend(_without_blank_page(note) for note in bucket)
    return notes


def expiry_notes(now: int | None = None) -> list[dict[str, Any]]:
    """로그인 최대 시간 10분 전 사건 알림(`AD-20`) — 요청 칸에 신원이 있고 그 끝이 10분 안일
    때만."""
    from capa_simulation.auth import request_context, runtime

    held = request_context.current()
    identity = None if held is None else held.identity
    if identity is None:
        return []
    from capa_simulation import alerts
    from capa_simulation.api.alert_capture import captured
    from capa_simulation.components import sso_expiry

    try:
        cfg = runtime.config()
        minutes = sso_expiry.minutes_to_cap(identity, cfg, int(time.time()) if now is None else now)
        if minutes is None:
            return []
        with captured("", ""):
            note = alerts.event_note(
                sso_expiry.ALERT_CODE,
                text=sso_expiry.SHORT_TEXT.format(minutes=minutes),
                full=sso_expiry.FULL_TEXT.format(period=sso_expiry._period(cfg)),
                alert_id=sso_expiry.expiry_alert_id(identity),
            )
    except Exception:  # noqa: BLE001 — 알림 하나가 상태 창구를 멈추지 않는다
        _LOGGER.exception("로그인 최대 시간 알림을 짓지 못했습니다.")
        return []
    return [_without_blank_page(dict(note))]


def frame_notes() -> list[dict[str, Any]]:
    """바깥 틀 `shell/alerts` 에 더할 운영 알림 — 상태 알림 뒤 로그인 최대 시간 알림. 어느 몫이
    넘어져도(빌린 모듈을 들이다 넘어짐 등) 그 몫만 빼고 상태 창구는 선다."""
    notes: list[dict[str, Any]] = []
    for part in (state_notes, expiry_notes):
        try:
            notes.extend(part())
        except Exception:  # noqa: BLE001 — 운영 알림이 상태 창구를 멈추지 않는다
            _LOGGER.exception("운영 알림을 짓지 못했습니다(%s).", part.__name__)
    return notes


# --------------------------------------------------------------------------- 서버 재시작
def boot_mark() -> str:
    """이 프로세스의 부트 표지 — 처음 물을 때 한 번 정해 프로세스 동안 같다."""
    with _BOOT_LOCK:
        mark = _BOOT.get("mark")
        if mark is None:
            from capa_simulation import alerts

            mark = _BOOT["mark"] = alerts.new_id()
        return mark


def last_save_line(saved_utc: str, restarted_utc: str) -> str:
    """「마지막으로 정본에 올라간 저장 ○시 ○분」(KST) — 지금 `alert_center.last_save_line` 과 같은
    셈(시험이 묶는다). 다시 선 날과 다르면 「○월 ○일」 을 앞에, 시각을 못 읽으면 빈 글."""
    from capa_simulation.korea_time import KST

    def kst(value: str) -> datetime:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        return moment.astimezone(KST)

    try:
        saved, restarted = kst(saved_utc), kst(restarted_utc)
    except (ValueError, OverflowError):
        return ""
    day = "" if saved.date() == restarted.date() else f"{saved.month}월 {saved.day}일 "
    return f"{LAST_SAVE_PREFIX} {day}{saved.hour}시 {saved.minute:02d}분"


def restart_payload() -> dict[str, Any]:
    """서버 재시작 알림 재료(`GL-07`) — 부트 표지와 그 표지의 알림 표지(정본을 받은 시작이면 끝 줄
    「마지막으로 정본에 올라간 저장」). 바깥 틀이 탭의 앞 표지와 다를 때만 띄운다."""
    from capa_simulation import alerts, sync_boot
    from capa_simulation.api.alert_capture import captured

    mark = boot_mark()
    found = sync_boot.last_canonical_save()
    last_save = "" if found is None else last_save_line(*found)
    # 화면 칸을 읽지 않게 받아 모으기 안에서 짓는다(표지는 화면 · 주소를 싣지 않는다).
    with captured("", ""):
        notice = dict(alerts.server_restart_note(mark, last_save=last_save))
    return {"mark": mark, "notice": notice}


def reset() -> None:
    """시험 전용 — 부트 표지를 잊는다."""
    with _BOOT_LOCK:
        _BOOT.clear()
