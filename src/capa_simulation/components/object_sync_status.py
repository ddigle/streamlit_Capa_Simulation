# Purpose: Admin 「DB 동기화」 펼침과 동기화 상태 알림(`SY-*`)을 그리고 S3 키 기한 칸을 판정한다.

"""DB 동기화.

운영 서버는 영속 볼륨이 없어 정본이 버킷에 있다. 이 화면은 **CI/CD 를 누르기 전에 보는 자리**다 —
올릴 것이 남았는지, 마지막으로 언제 올렸는지, 왜 못 올리는지. 펼침 제목 끝 배지 하나가 지금 CI/CD 를
눌러도 되는지 판정한다(`CICD_VERDICTS` — 2026-11-14 「앱 대신 뜨는 화면」 보드 카드 p2-sync).

`managed` 가 아닌 서버(개발 PC · 사내 PC · 시험)에서는 펼침이 없고 Streamlit 호출도 없다 — 요소
순번이 그대로다. 값은 일꾼의 메모리 사본만 읽어 디스크 · 네트워크를 쓰지 않고, 주소 · 버킷 · 키를
싣지 않아 리뷰 압축본에 그대로 옮길 수 있다(갈래 낱말 · 수 · 시각뿐).

「지금 올리기」 는 통합인증이 켜진 서버의 개발자 회차에만 있다(`access_store.is_admin`). 콜백은 그
회차 쿠키의 신원을 다시 보고(접속 명단과 같은 꼴) 일꾼에 요청만 넣고 바로 돌아온다 — 올리는 시간을
화면이 기다리지 않는다.

상태 알림은 `app.py` 가 `GL-02` 곁 한 자리에서 부른다(`render_object_sync_alerts`). 프래그먼트 ·
팝업 안에서 부르지 않는다. 개발자 몫 `SY-02` · `SY-03` 줄은 이 펼침을 대상으로 들고 가 다른
화면에서 눌려도 펼침까지 연다(`open_sync_panel` — 알림 칸의 받는 쪽 `SYNC_TARGET_KIND`, 설계 규칙
UI-NAV-01).

**누구나 읽는 짧은 글 · 개발자 몫 전문**(2026-11-14 「앱 대신 뜨는 화면」 보드 카드
p1-not-canonical). 짧은 글은 누구나 읽는 꼴이고, 일반 사용자가 할 수 없는 지시(C-DEP 환경변수 칸 ·
CI/CD · 설정 파일)는 개발자 몫 전문에만 싣는다(`admin_view.developer_notes_visible` — 운영 아닌 꺼진
서버는 누구에게나). 정본 점검을 못 한 서버(`SY-06`)는 일반 사용자가 할 일이 없어 개발자 몫에만
세운다 — 정본이 아닌 것이 확인되면 `SY-05` 가 선다. 정본이 아닌 데이터로 뜬 서버(`SY-05` ·
`SY-01`)는 머리 띠에 상시 표지 「정본 아님」 이 선다(`not_canonical_code` — 알림 칸이 그린다, 누르면
Alarm 의 그 줄). 저장은 막지 않는다(2026-11-07 결정 그대로).

**거절이 이어지면 — 키 만료 의심**(`SY-07`). `SY-02` 의 갈래가 「저장소가 거절」 이면 키가 끝났거나
바뀐 것일 수 있다. 키는 C-DEP 환경변수 표에 있고 그 표는 어느 칸이든 고치면 pod 가 다시 떠, 올리지
못한 저장 · 감사 미전송 줄이 사라진다 — 그래서 표를 고치기 전 할 차례를 개발자 몫 전문에 싣는다
(일반 사용자는 할 일이 없어 `SY-06` 처럼 개발자 몫에만). `SY-02` 전문도 CI/CD 와 함께 표 고침을
말한다.

**키 기한**(`SY-08`). 사람이 C-DEP 표에 키가 끝나는 날(`CAPA_S3_KEY_EXPIRES` — KST `YYYY-MM-DD`)을
적어 두면 `KEY_EXPIRY_WARNING_DAYS` 일 전부터(지난 뒤도) 개발자에게 남은 날을 알린다 — 끝나기 전이라
올리기가 되므로 「올릴 것 없음」 · 감사 미전송 0 을 본 뒤 키 둘과 그 칸을 한 번에 바꾸는 차례다.
지문은 (기한, 남은 날)이라 하루에 한 번 새 줄이 선다(그날 남은 날이 Alarm 글과 맞게). 같은 판정
(`key_expiry_step`)이 Admin 「서버 시작 점검」 의 「S3 키 기한」 줄이다(이 프로세스의 지금 환경 —
결과 파일은 시작 때 굳어 남은 날이 흐르지 않는다). 꼴이 틀리면 그 줄만 「실패」(`AD-01`)이고 값은
싣지 않는다 — 칸을 잘못 붙여 넣으면 값이 키일 수 있다.
"""

from __future__ import annotations

import os
import re
import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Final

import streamlit as st

from capa_simulation import alerts, object_sync_worker, sync_boot
from capa_simulation.audit import read as audit_read
from capa_simulation.audit import recorder as audit_recorder
from capa_simulation.audit import shipper as audit_shipper
from capa_simulation.audit import spool as audit_spool
from capa_simulation.components import sso_identity
from capa_simulation.components.admin_view import developer_alerts_visible
from capa_simulation.components.diagnostic_copy import (
    diagnostic_text,
    plain_lines,
    render_diagnostic_copy,
)
from capa_simulation.components.flash import queue_flash, render_flash
from capa_simulation.io.container_start_report import (
    STATUS_FAILED,
    STATUS_LABELS,
    STATUS_OK,
    STATUS_SKIPPED,
)
from capa_simulation.io.object_storage import KEY_EXPIRES_ENV
from capa_simulation.korea_time import KST, kst_clock
from capa_simulation.navigation import ADMIN_AREA
from capa_simulation.object_sync_worker import (
    TITLE_BLOCKED,
    TITLE_CLEAN,
    TITLE_DIRTY,
    TITLE_FAILED,
    TITLE_UPLOADING,
    SyncHealth,
    WorkerStatus,
    assess,
)
from capa_simulation.page_bootstrap import ADMIN_TAIL
from capa_simulation.page_tabs_state import tab_label
from capa_simulation.persistence import sync_state
from capa_simulation.services.object_storage_manifest import (
    DATASET_LABELS,
    DATASET_NAMES,
    FAILURE_DENIED,
    FAILURE_LABELS,
    FAILURE_WORKER_ABSENT,
    PushDecision,
    origin_tail,
)
from capa_simulation.sidebar_status import (
    note_periodic_fragment,
    open_remembered_box,
    remembered_expander,
)

EXPANDER_KEY: Final = "admin_area_object_sync"
COPY_KEY: Final = "object_sync"
UPLOAD_NOW_KEY: Final = "admin_area_object_sync_upload_now"
FLASH_KEY: Final = "admin_area_object_sync_flash"
# 펼침이 서 있는 동안 값을 다시 보는 간격과 그 프래그먼트의 key.
REFRESH_SECONDS: Final = 5
LIVE_FRAGMENT_KEY: Final = "admin_area_object_sync_live"
DISABLED_CODE: Final = "SY-01"
OVERDUE_CODE: Final = "SY-02"
BLOCKED_CODE: Final = "SY-03"
HANDED_OVER_CODE: Final = "SY-04"
HEAD_IGNORED_CODE: Final = "SY-05"
HEAD_UNCHECKED_CODE: Final = "SY-06"
KEY_DENIED_CODE: Final = "SY-07"
KEY_EXPIRY_CODE: Final = "SY-08"
# 키 기한 알림을 세우는 날 수 — 기한까지 이만큼 남았을 때부터(지난 뒤도). 시간 상수는 코드에 둔다.
KEY_EXPIRY_WARNING_DAYS: Final = 7
# Admin 「서버 시작 점검」 표의 줄 이름(`key_expiry_step`).
KEY_EXPIRY_STEP_LABEL: Final = "S3 키 기한"
# 기한 칸의 꼴 — 반각 숫자만(전각 숫자 · 다른 구분자는 틀린 꼴).
_KEY_EXPIRY_FORM: Final = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
# 알림의 「그 화면으로」 가 Admin Area 에 닿은 뒤 이 펼침을 여는 받는 쪽의 이름
# (`alerts.GotoTarget`).
SYNC_TARGET_KIND: Final = "object_sync"
_MIB: Final = 1024 * 1024

NOT_ADMIN_MESSAGE: Final = "개발자만 지금 올리기를 쓸 수 있습니다"
NO_WORKER_MESSAGE: Final = "동기화 일꾼이 돌지 않아 올리지 못했습니다"
UPLOADING_WHY: Final = "올리는 중입니다"
BLOCKED_LABELS: Final[dict[str, str]] = {
    PushDecision.PARENT_MOVED.value: "원격이 앞섬",
    PushDecision.FORKED.value: "원격이 갈라짐",
    PushDecision.BLOCKED_UNPUBLISHED.value: "게시하지 못한 세대가 있음",
    PushDecision.REMOTE_EMPTY.value: "원격이 비어 있음",
    PushDecision.UNKNOWN_BASE.value: "이 DB 의 세대를 모름",
}


def _kst_minute(utc_text: str) -> str:
    """사내 PC `init` 이 남긴 UTC 시각 → KST 「YYYY-MM-DD HH:MM」. 읽지 못하면 받은 글 그대로."""
    moment = audit_read.parse_ts(utc_text)
    return utc_text if moment is None else kst_clock(moment, "%Y-%m-%d %H:%M")


def current_health() -> tuple[WorkerStatus | None, SyncHealth]:
    status = object_sync_worker.current_status()
    return status, assess(status, sync_state.mark_clock(), time.monotonic())


def sync_panel_target() -> alerts.GotoTarget:
    """개발자 몫 동기화 알림이 들고 가는 대상 — 받는 쪽이 이 펼침을 연다(나머지 칸은 쓰지
    않는다)."""
    return alerts.GotoTarget(kind=SYNC_TARGET_KIND, scenario="-", revision="-")


def open_sync_panel(_scenario: str, _revision: str) -> None:
    """알림 칸의 「그 화면으로」 콜백이 Admin Area 에 닿은 회차 맨 앞에서 부른다 — 「DB 동기화」
    펼침을 연다(설계 규칙 UI-NAV-01 — 데려가면 그 자리까지 연다)."""
    open_remembered_box(EXPANDER_KEY)


def failure_label(kind: str | None) -> str:
    return "" if kind is None else FAILURE_LABELS.get(kind, kind)


def not_canonical_code() -> str | None:
    """정본이 아닌 데이터로 뜬 서버면 그 알림 코드 — 정본을 받지 않음(`SY-05`)이 먼저, 동기화 꺼짐
    (`SY-01`)이 다음이다. 아니면 None. 값은 프로세스에 한 번 정한 것뿐이라 회차마다 같다(머리 띠
    「정본 아님」 표지 — 알림 칸 data)."""
    if not sync_boot.sync_alerts_possible():
        return None
    if sync_boot.head_ignored():
        return HEAD_IGNORED_CODE
    if sync_boot.sync_disabled_reason() is not None:
        return DISABLED_CODE
    return None


# 일꾼이 서지 않은 서버의 개발자 몫 전문 끝 한 줄(카드 p2-sync).
WORKER_ABSENT_LINE: Final = "일꾼이 돌지 않음 — CI/CD 를 누르면 이 서버의 저장은 사라짐."


def _overdue_full(overdue: str, *, admin: bool) -> str:
    """`SY-02` 전문 — 개발자 몫은 갈래 · 할 일 · (일꾼이 없으면) 그 한 줄, 아니면 누구나 꼴. C-DEP
    환경변수 표는 어느 칸이든 고치면 pod 가 다시 떠 CI/CD 와 같이 그 저장을 지운다."""
    if not admin:
        return (
            "저장이 정본에 올라가지 못했습니다 — 이대로 배포하거나 서버 설정을 바꾸면 그 저장은 "
            "사라집니다. 개발자에게 알려 주세요."
        )
    text = (
        f"저장이 정본에 올라가지 못했습니다 — {failure_label(overdue)}. 이대로 CI/CD 를 누르거나 "
        "C-DEP 환경변수 표를 고치면(어느 칸이든 pod 가 다시 뜸) 그 저장은 사라집니다. Admin 「DB "
        "동기화」 를 보세요."
    )
    return f"{text} {WORKER_ABSENT_LINE}" if overdue == FAILURE_WORKER_ABSENT else text


# 올리기가 이어서 「저장소가 거절」 인 개발자 회차의 짧은 글(`SY-07`).
KEY_DENIED_SHORT: Final = "키 만료 의심 — 표를 고치기 전 할 차례"


def key_denied_full(last_success_utc: str | None) -> str:
    """`SY-07` 전문 — 키가 이미 거절되는 동안의 차례다. 올리기가 되지 않아 「올릴 것 없음」 을
    기다릴 수 없으므로, 표를 고쳐 사라질 저장을 먼저 남기고 새 키를 사내 PC 에서 시험한 뒤 한 번에
    바꾼다. 마지막 올림은 KST 분까지(없으면 「없음」)."""
    last = "없음" if last_success_utc is None else _kst_minute(last_success_utc)
    return (
        "올리기가 이어서 「저장소가 거절」 로 실패합니다 — S3 키가 끝났거나 바뀌었을 수 있습니다. "
        "C-DEP 환경변수 표는 어느 칸이든 고치면 pod 가 다시 떠, 마지막 올림"
        f"({last}) 뒤의 저장과 「감사 미전송」 줄이 사라집니다. 표를 고치기 전에 ① Admin 「DB "
        "동기화」 를 「복사」 해 두고 ② 마지막 올림 뒤에 저장한 사람에게 그 내용을 CSV 로 내려받아 "
        "두게 하고 ③ 새 키를 사내 PC 프로필에 넣어 사본 받기로 먼저 시험한 뒤 ④ 표의 키 둘과 키 "
        f"기한 칸({KEY_EXPIRES_ENV})을 한 번에 바꿉니다. 다시 뜬 뒤 내려받아 둔 것을 다시 "
        "저장합니다(docs/objectstore_setup.md 2장)."
    )


@dataclass(frozen=True)
class KeyExpiry:
    """키 기한 칸 판정 — 꼴이 틀리면 두 칸이 None 이다. `days_left` 는 KST 오늘에서 기한까지 날 수
    (그날이면 0, 지났으면 음수)."""

    until: date | None
    days_left: int | None


def key_expiry(
    environ: Mapping[str, str] | None = None, *, today: date | None = None
) -> KeyExpiry | None:
    """`CAPA_S3_KEY_EXPIRES` 판정. 없거나 비면 None, 반각 `YYYY-MM-DD` 꼴의 있는 날이 아니면 틀린
    꼴."""
    text = (os.environ if environ is None else environ).get(KEY_EXPIRES_ENV, "").strip()
    if not text:
        return None
    if _KEY_EXPIRY_FORM.fullmatch(text) is None:
        return KeyExpiry(None, None)
    try:
        until = date.fromisoformat(text)
    except ValueError:
        return KeyExpiry(None, None)
    day = datetime.now(KST).date() if today is None else today
    return KeyExpiry(until, (until - day).days)


def _days_text(days: int) -> str:
    """남은 날 낱말 — 「남은 날 n일」 · 「오늘 만료」 · 「만료 n일 지남」."""
    if days > 0:
        return f"남은 날 {days}일"
    return "오늘 만료" if days == 0 else f"만료 {-days}일 지남"


def key_expiry_step(
    environ: Mapping[str, str] | None = None, *, today: date | None = None
) -> tuple[str, str, str]:
    """Admin 「서버 시작 점검」 표의 「S3 키 기한」 줄 `(단계, 결과, 까닭)` — 이 프로세스의 지금
    환경에서 판정한다. 없으면 「건너뜀」, 틀린 꼴이면 「실패」(값은 싣지 않는다), 아니면 「정상」
    과 기한 · 남은 날이다. 기한이 가까워도 「정상」 이다 — 그 알림은 `SY-08` 몫이고, `AD-01` 은
    고칠 곳이 환경변수 표라고 말하는 알림이라(비우기 차례는 싣지만) 기한 알림을 두지 않는다."""
    found = key_expiry(environ, today=today)
    if found is None:
        reason = f"{KEY_EXPIRES_ENV} 없음 — 키 기한을 보지 않음"
        return KEY_EXPIRY_STEP_LABEL, STATUS_LABELS[STATUS_SKIPPED], reason
    if found.until is None or found.days_left is None:
        reason = f"{KEY_EXPIRES_ENV} 꼴이 틀림(YYYY-MM-DD) — 키 기한을 보지 않음"
        return KEY_EXPIRY_STEP_LABEL, STATUS_LABELS[STATUS_FAILED], reason
    reason = f"기한 {found.until.isoformat()} · {_days_text(found.days_left)}"
    return KEY_EXPIRY_STEP_LABEL, STATUS_LABELS[STATUS_OK], reason


def key_expiry_alert(found: KeyExpiry | None) -> tuple[list[object], str, str] | None:
    """`SY-08` 의 (지문, 짧은 글, 전문) — 기한까지 `KEY_EXPIRY_WARNING_DAYS` 일 안이거나 지났을
    때만, 아니면 None."""
    if found is None or found.until is None or found.days_left is None:
        return None
    days = found.days_left
    if days > KEY_EXPIRY_WARNING_DAYS:
        return None
    until = found.until.isoformat()
    short = f"S3 키 기한 {until} — {_days_text(days)} · 새 키로 바꿀 차례"
    full = (
        f"C-DEP 환경변수 표의 {KEY_EXPIRES_ENV} 에 적은 S3 키 기한은 {until}(KST)입니다 — "
        f"{_days_text(days)}({KEY_EXPIRY_WARNING_DAYS}일 전부터 알립니다). 키가 끝나면 저장이 "
        "정본에 올라가지 못하고, 그 뒤 키를 바꾸려 표를 고치면 pod 가 다시 떠 올리지 못한 저장이 "
        "사라집니다. 끝나기 전에 새 키를 받아 사내 PC 프로필에 넣어 사본 받기로 시험하고, Admin "
        "「DB 동기화」 가 「올릴 것 없음」 · 「감사 미전송」 0 일 때 표의 키 둘과 이 칸을 한 번에 "
        "바꿉니다 — 표는 어느 칸이든 고치면 pod 가 다시 뜹니다(docs/objectstore_setup.md 2장)."
    )
    return [until, days], short, full


# 누구나 읽는 짧은 글(카드 p1-not-canonical).
DISABLED_SHORT: Final = "저장이 정본에 올라가지 않습니다"
HEAD_IGNORED_SHORT: Final = "정본이 아닌 데이터 — 여기 저장은 다음 배포에 사라집니다"


def render_object_sync_alerts() -> None:
    """동기화 상태 알림 여덟. `app.py` 가 회차마다 조건 없이 부른다.

    알릴 일이 있을 수 없는 프로세스(`sync_alerts_possible` 이 거짓 — 프로세스에 한 번 정한 값)에서는
    표지도 쓰지 않는다. 개발 PC · 시험의 요소 순번이 그대로다. 개발자 몫 판정은 한 번 본다 —
    개발자가 아닌 회차에도 같은 수의 표지를 쓴다(조건만 거짓).
    """
    if not sync_boot.sync_alerts_possible():
        return
    admin = developer_alerts_visible()
    reason = sync_boot.sync_disabled_reason()
    alerts.state(
        DISABLED_CODE,
        scope=None,
        content=reason,
        active=reason is not None,
        text=None if reason is None else DISABLED_SHORT,
        full=(
            None
            if reason is None
            else (
                f"동기화 꺼짐 — {reason}. 저장은 이 서버의 DB 에만 남습니다. 설정"
                "(CAPA_S3_SYNC_MODE · config/object_storage.json)을 고친 뒤 다시 띄우세요."
            )
            if admin
            else (
                "저장이 정본에 올라가지 않습니다 — 동기화가 꺼진 서버라 여기서 저장한 것은 이 "
                "서버에만 남고 다음 배포에 사라질 수 있습니다. 개발자에게 알려 주세요."
            )
        ),
    )
    managed = sync_boot.is_managed()
    status, health = current_health() if managed else (None, None)
    # 개발자 몫 줄의 「그 화면으로」 — Admin 「DB 동기화」 펼침까지(줄이 대상을 들고 간다). 개발자가
    # 아닌 회차는 그 화면이 없을 수 있어 달지 않는다.
    to_panel = (tab_label(ADMIN_AREA), ADMIN_AREA.href) if admin else None
    panel_target = sync_panel_target() if admin else None
    overdue = None if health is None else health.overdue
    alerts.state(
        OVERDUE_CODE,
        scope=None,
        content=overdue,
        active=overdue is not None,
        text=(
            None
            if overdue is None
            else f"저장이 정본에 올라가지 못함 — {failure_label(overdue)}"
            if admin
            else f"저장이 정본에 올라가지 못함{ADMIN_TAIL}"
        ),
        full=None if overdue is None else _overdue_full(overdue, admin=admin),
        goto=to_panel if overdue is not None else None,
        target=panel_target,
    )
    blocked = None if health is None else health.blocked
    label = "" if blocked is None else BLOCKED_LABELS.get(blocked, blocked)
    alerts.state(
        BLOCKED_CODE,
        scope=None,
        content=blocked,
        active=blocked is not None,
        text=(
            None
            if blocked is None
            else f"올리기가 멈춤 — {label}"
            if admin
            else f"올리기가 멈춤{ADMIN_TAIL}"
        ),
        full=(
            None
            if blocked is None
            else (
                f"올리기가 멈췄습니다 — {label}. 이 뒤의 저장은 이 서버에만 남습니다. 런북 「세대 "
                "되돌리기」 를 보고 CI/CD 전에 알려 주세요."
            )
            if admin
            else (
                "올리기가 멈췄습니다 — 이 뒤의 저장은 이 서버에만 남고 다음 배포에 사라질 수 "
                "있습니다. 개발자에게 알려 주세요."
            )
        ),
        goto=to_panel if blocked is not None else None,
        target=panel_target,
    )
    handed_over = sync_boot.handed_over_utc()
    alerts.state(
        HANDED_OVER_CODE,
        scope=None,
        content=None,
        active=handed_over is not None,
        text=None if handed_over is None else "이 DB 는 정본을 넘긴 사본입니다",
        full=(
            None
            if handed_over is None
            else (
                f"이 DB 는 {_kst_minute(handed_over)} 에 정본을 넘긴 사본입니다. 여기서 저장해도 "
                "정본에 올라가지 않습니다. 최신 데이터를 보려면 사본을 다시 받습니다(런북)."
            )
        ),
    )
    head_ignored = sync_boot.head_ignored()
    alerts.state(
        HEAD_IGNORED_CODE,
        scope=None,
        content=None,
        active=head_ignored,
        text=HEAD_IGNORED_SHORT,
        full=(
            (
                "버킷에 세대가 있는데 CAPA_S3_SYNC_MODE 칸이 managed 가 아니어서(비었거나 local) "
                "받지 않았습니다. 지금 화면은 정본이 아니고 여기서 저장한 것은 다음 CI/CD 에 "
                "사라집니다. 칸에 managed 를 넣고 CI/CD 를 다시 누르세요."
            )
            if admin
            else (
                "이 서버는 정본을 받지 않고 떴습니다. 지금 화면은 정본이 아니고 여기서 저장한 것은 "
                "다음 배포에 사라집니다 — 개발자에게 알려 주세요."
            )
        ),
    )
    # 일반 사용자는 이 알림으로 할 일이 없다 — 개발자 몫에만 선다(정본이 아닌 것이 확인되면
    # `SY-05`). 개발자가 아닌 회차의 해소 표지에는 글을 싣지 않는다(빈 CD 칸 이름이 실리지 않게).
    unchecked = " · ".join(sync_boot.head_unchecked())
    unchecked_shown = bool(unchecked) and admin
    alerts.state(
        HEAD_UNCHECKED_CODE,
        scope=None,
        content=unchecked or None,
        active=unchecked_shown,
        text=f"정본 점검 못 함 — CD 환경변수 {unchecked} 없음" if unchecked_shown else None,
        full=(
            None
            if not unchecked_shown
            else (
                f"C-DEP 환경변수 표에 {unchecked} 칸이 없어 시작 점검이 버킷에 정본이 있는지 보지 "
                "못했습니다. 정본이 있는데 받지 않은 서버라면 여기서 저장한 것은 다음 CI/CD 에 "
                "사라집니다. 표에 넣고 CI/CD 를 다시 누르세요(Admin 「서버 시작 점검」 동기화 줄)."
            )
        ),
    )
    # 거절이 이어짐(`SY-02` 의 갈래가 「저장소가 거절」) — 키 만료 의심. 일반 사용자는 할 일이 없어
    # 개발자 몫에만 서고, 지문은 갈래 하나다(마지막 올림 시각은 전문에만 — 회차마다 같다).
    denied = overdue == FAILURE_DENIED and admin
    alerts.state(
        KEY_DENIED_CODE,
        scope=None,
        content=FAILURE_DENIED if denied else None,
        active=denied,
        text=KEY_DENIED_SHORT if denied else None,
        full=(
            key_denied_full(None if status is None else status.last_success_utc) if denied else None
        ),
        goto=to_panel if denied else None,
        target=panel_target if denied else None,
    )
    # 키 기한 — 적어 둔 날까지 며칠 남았을 때부터. 개발자 몫에만 서고 「그 화면으로」 는 표를 고치기
    # 전에 볼 「DB 동기화」 펼침이다.
    expiring = key_expiry_alert(key_expiry()) if admin else None
    alerts.state(
        KEY_EXPIRY_CODE,
        scope=None,
        content=None if expiring is None else expiring[0],
        active=expiring is not None,
        text=None if expiring is None else expiring[1],
        full=None if expiring is None else expiring[2],
        goto=to_panel if expiring is not None else None,
        target=panel_target if expiring is not None else None,
    )


def _clock_text(value: str | None) -> str:
    """UTC 글 → KST 글(`korea_time`). 못 읽으면(시각대 없는 시각 포함) 받은 글 그대로."""
    if value is None:
        return "없음"
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return kst_clock(moment, "%Y-%m-%d %H:%M:%S")
    except (ValueError, OverflowError, OSError):
        return value


def status_lines(status: WorkerStatus | None, health: SyncHealth, *, now: float) -> list[str]:
    """펼침 본문 — 라벨 · 값 줄(UI-TXT-01). 값은 갈래 · 수 · 시각뿐이다."""
    if status is None:
        return [f"**까닭** · {failure_label(health.overdue)}"]
    # 시작 펜스(받기 끝에 같은 멤버로 낸 세대)면 번호 뒤 꼬리 — 저장 없이 는 세대다(UI-TXT-04 표지).
    generation = "없음" if status.seq is None else f"{status.seq}{origin_tail(status.origin)}"
    lines = [
        f"**마지막 올림** · {_clock_text(status.last_success_utc)}",
        f"**세대** · {generation}",
    ]
    changed = [DATASET_LABELS[name] for name in DATASET_NAMES if status.dirty.get(name)]
    lines.append(f"**변경 있는 DB** · {' · '.join(changed) if changed else '없음'}")
    if status.sizes:
        sizes = " · ".join(
            f"{DATASET_LABELS[name]} {size / _MIB:.1f} MiB" for name, size in status.sizes.items()
        )
        lines.append(f"**올린 크기** · {sizes}")
    if status.lock_seconds is not None:
        lines.append(f"**복사 잠금** · {status.lock_seconds:.2f}초")
    if status.transfer_seconds is not None:
        lines.append(f"**전송** · {status.transfer_seconds:.1f}초")
    if status.failures:
        lines.append(f"**연속 실패** · {status.failures}회 · {failure_label(status.failure_kind)}")
    if health.blocked is not None:
        lines.append(f"**멈춘 까닭** · {BLOCKED_LABELS.get(health.blocked, health.blocked)}")
    if status.next_try_at is not None:
        lines.append(f"**다음 시도** · {max(status.next_try_at - now, 0):.0f}초 뒤")
    if status.last_prune_utc is not None:
        lines.append(
            f"**마지막 정리** · {_clock_text(status.last_prune_utc)} · "
            f"{status.last_prune_deleted}개 지움"
        )
    if status.prune_failure is not None:
        lines.append(f"**정리 실패** · {failure_label(status.prune_failure)}")
    if audit_recorder.enabled():
        # 접속 · 작업 감사 기록 — CI/CD 앞 「지금 올리기」 뒤 0 이어야 그 pod 의 기록이 남는다.
        # 아직 열린 시간 묶음(닫히면 한 줄씩)도 센다.
        lines.append(f"**감사 미전송** · {audit_spool.unsent_count()}줄")
        audit = audit_shipper.health()
        if audit.failures:
            lines.append(
                f"**감사 올리기 실패** · {audit.failures}회 · {failure_label(audit.failure_kind)}"
            )
    return lines


def _viewer_is_developer() -> bool:
    """개발자 판정 한 벌(`sso_identity.viewer_is_developer`)을 부른다 — 시험이 이 이름을 바꿔
    끼운다."""
    return sso_identity.viewer_is_developer()


def _upload_now() -> None:
    """「지금 올리기」 콜백 — 위젯 콜백은 본문보다 먼저 돌아 보인 회차의 권한을 믿지 않는다. 거부는
    그 자리에 고칠 입력이 없어 알림창 · Alarm 에만 낸다(설계 규칙 UI-NTF-03)."""
    if not _viewer_is_developer():
        audit_recorder.record("admin_sync_push", out="denied", det={"result": "not_admin"})
        queue_flash(FLASH_KEY, NOT_ADMIN_MESSAGE, kind="error", popup_only=True)
        return
    worker = object_sync_worker.running_worker()
    if worker is None:
        audit_recorder.record("admin_sync_push", out="fail", det={"result": "no_worker"})
        queue_flash(FLASH_KEY, NO_WORKER_MESSAGE, kind="error", popup_only=True)
        return
    # 줄을 먼저 넣고 깨운다 — 일꾼이 그 올리기 앞에 한 번 더 비우므로 이 줄이 같은 올리기에 실린다.
    audit_recorder.record("admin_sync_push", det={"result": "requested"})
    worker.request_now()
    queue_flash(FLASH_KEY, "올리기를 시작했습니다")


def panel_title(health: SyncHealth) -> str:
    return f"DB 동기화 · {health.title}"


# 펼침 제목 끝 판정 표지 — 지금 CI/CD 를 눌러도 되는가(카드 p2-sync, 설계 규칙 UI-DAT-03 · UI-ACC-03
# — 색 + 낱말). 올릴 것이 없으면 눌러도 되고, 올리는 중 · 올릴 것이 있으면 기다리고, 실패 · 멈춤 ·
# 일꾼 없음이면 누르는 순간 이 서버의 저장을 잃는다. 멈춤을 푸는 단추는 두지 않는다(결정 C3 그대로).
CICD_VERDICTS: Final[dict[str, tuple[str, str]]] = {
    TITLE_CLEAN: ("green", "CI/CD 눌러도 됨"),
    TITLE_DIRTY: ("orange", "기다리세요"),
    TITLE_UPLOADING: ("orange", "기다리세요"),
    TITLE_FAILED: ("red", "누르면 저장 잃음"),
    TITLE_BLOCKED: ("red", "누르면 저장 잃음"),
}


def cicd_verdict(health: SyncHealth) -> tuple[str, str]:
    """(색, 낱말) — 모르는 판정은 기다리라고 한다."""
    return CICD_VERDICTS.get(health.title, ("orange", "기다리세요"))


def panel_label(health: SyncHealth) -> str:
    """펼침 제목 — 판정 제목 끝에 CI/CD 판정 배지(마크다운 지시문). 복사 글은 `panel_title` 평문 +
    판정 낱말이다."""
    color, word = cicd_verdict(health)
    return f"{panel_title(health)} :{color}-badge[{word}]"


def _is_uploading(status: WorkerStatus | None) -> bool:
    return status is not None and status.phase == object_sync_worker.PHASE_UPLOADING


def _render_body(status: WorkerStatus | None, health: SyncHealth) -> None:
    """값 줄과 그 글을 복사하는 단추 — 다시 그려도 복사 글이 화면과 같다."""
    lines = status_lines(status, health, now=time.monotonic())
    title = f"{panel_title(health)} · {cicd_verdict(health)[1]}"
    render_diagnostic_copy(diagnostic_text(title, plain_lines(lines)), key=COPY_KEY)
    st.caption("  \n".join(lines))


@st.fragment(run_every=REFRESH_SECONDS, key=LIVE_FRAGMENT_KEY)
def _render_live_body(drawn_label: str, drawn_uploading: bool) -> None:
    """펼침이 서 있는 동안 늘 값을 다시 그린다(접혀 있어도 — 제목 배지가 판정이다). 알림 표지는
    이 안에서 내지 않는다(AGENTS 9장).

    제목(CI/CD 판정 배지)과 「지금 올리기」 잠금은 앱 회차가 그린다. 그린 때와 판정 · 잠금이
    달라지면 — 다른 회차의 저장 · 올리기 시작과 끝 · 실패 — 앱 회차로 돌아가 함께 고친다. 그린
    순간 값에 머물면 연 채 둔 화면이 다른 회차의 저장 뒤에도 초록 「CI/CD 눌러도 됨」 을 보인다.
    """
    status, health = current_health()
    if panel_label(health) != drawn_label or _is_uploading(status) != drawn_uploading:
        st.rerun(scope="app")
    _render_body(status, health)


def render_object_sync_status() -> None:
    """Admin 「DB 동기화」 펼침. `managed` 가 아니면 아무것도 부르지 않는다(모듈 설명)."""
    if not sync_boot.is_managed():
        return
    status, health = current_health()
    uploading = _is_uploading(status)
    label = panel_label(health)
    with remembered_expander(label, icon=":material/cloud_sync:", key=EXPANDER_KEY):
        if _viewer_is_developer():
            st.button(
                "지금 올리기",
                icon=":material/cloud_upload:",
                key=UPLOAD_NOW_KEY,
                disabled=uploading,
                help=UPLOADING_WHY if uploading else None,
                on_click=_upload_now,
            )
        render_flash(FLASH_KEY)
        _render_live_body(label, uploading)
    # 이 페이지의 여닫기 · 팝업 열기가 시계를 멈추지 않게(`note_periodic_fragment`).
    note_periodic_fragment()
