# Purpose: 새 서버에서 「이 등급으로 보기」 화면 재료(나 창구 몫 · 카드 셋째 줄)를 짓는다.

"""「이 등급으로 보기」 화면 재료(지금 `access_list_admin.render_grade_preview` ·
`app_credits.render_app_credits` · `sso_identity.sso_credit_line` 의 짝).

판정은 `auth/request_context` 가 한다 — 머리(`X-Capa-Preview-Grade`)의 등급을 운영 + 통합인증 켜짐의
실제 개발자일 때만 화면 판정(`request_context.screen_allowed`)에 쓰고, 쓰는 순간의 벽은 늘 실제
등급이다. 이 모듈은 그 결과로 화면이 그릴 재료만 짓는다(결정 4 — 글은 서버가 짓는다).

- **나 창구 몫**(`me_fields`) — 화면 등급 · 미리 보기 자격 · 지금 보는 등급 · 고를 등급 · 팝오버 글.
  Streamlit 없이 선다(`/me`). 글은 지금 화면 조각의 같은 값이고 시험이 묶는다.
- **앱 정보 카드 셋째 줄**(`card_line`) — 통합인증이 켜져 신원이 있을 때만(꺼짐 · 이 시험 빌드는
  없음). 「이름 · 부서 · (등급 표지) · 로그아웃」 과 끝 시각이 30분 안이면 남은 시간 꼬리, 미리 보기
  동안은 표지가 「실무자 화면으로 보는 중」 이고 카드 안 「끝내기」 단추가 선다(미리 보기 동안
  Admin Area 가 잠겨 끄는 자리가 여기다). 로그아웃 주소의 `?next=`(지금 화면 경로)는 브라우저가
  붙인다 — 서버는 브라우저 주소를 모른다(로그아웃 화면이 다시 정화한다).
"""

from __future__ import annotations

import math
import time
from typing import Any, Final

from capa_simulation.auth import grade_store, grades, names, request_context, runtime
from capa_simulation.auth.config import SsoMode

# 팝오버 글 — 지금 `access_list_admin.PREVIEW_*` 와 같은 값(시험이 묶는다).
PREVIEW_LABEL: Final = "이 등급으로 보기"
PREVIEW_ICON: Final = "visibility"
PREVIEW_START_LABEL: Final = "보기"
PREVIEW_HELP: Final = (
    "이 창만 고른 등급의 화면으로 봅니다 — 저장은 내 실제 등급이고, 창을 닫거나 앱 정보 카드의 "
    "「끝내기」 로 끝납니다"
)
# 카드 표지 · 끝내기 — 지금 `sso_identity.PREVIEW_MARK` · `PREVIEW_END_LABEL` · `CARD_GRADES` ·
# `LOGOUT_LABEL` · 남은 시간 꼬리 둘 · 경고 시작 때와 같은 값(시험이 묶는다).
PREVIEW_MARK: Final = "{grade} 화면으로 보는 중"
PREVIEW_END_LABEL: Final = "끝내기"
CARD_GRADES: Final = (grades.VIEWER, grades.EDITOR)
LOGOUT_LABEL: Final = "로그아웃"
EXPIRY_WARNING_SECONDS: Final = 30 * 60
CAP_WARNING_SUFFIX: Final = " · 로그인 최대 시간까지 {minutes}분"
IDLE_WARNING_SUFFIX: Final = " · 로그인 {minutes}분 남음"


def _now() -> int:
    return int(time.time())


def preview_texts() -> dict[str, str]:
    """팝오버 단추 · 풍선 · 시작 단추 · 카드 끝내기 글과 보는 동안의 Admin Area 잠김 글(`locked` —
    Admin 창구 잠금 글 그대로). 보는 등급은 늘 개발자 아래라 화면이 그 창구를 다시 묻지 않고(보는
    등급으로 물으면 403) 이 글로 잠김 판을 바로 세운다."""
    from capa_simulation.api.admin_area import _admin_only_text

    return {
        "label": PREVIEW_LABEL,
        "icon": PREVIEW_ICON,
        "help": PREVIEW_HELP,
        "start": PREVIEW_START_LABEL,
        "end": PREVIEW_END_LABEL,
        "locked": _admin_only_text(),
    }


def me_fields() -> dict[str, Any]:
    """`/me` 에 더할 칸 — 화면 등급(미리 보기를 따른다)과 미리 보기 재료.

    `preview.available` 이 거짓이면(운영 아님 · 통합인증 꺼짐 · 실제 개발자 아님) 화면은 팝오버를
    세우지 않는다. `preview.grade` 는 서버가 이 요청에서 따른 등급이다 — 브라우저가 머리를 실었어도
    자격이 없으면 비어 있다."""
    screen = request_context.screen_caller()
    return {
        "screen_grade": screen.grade,
        "screen_grade_label": grades.label_of(screen.grade),
        "real_developer": request_context.real_developer(),
        "preview": {
            "available": request_context.preview_available(),
            "grade": request_context.preview_grade(),
            "options": [
                {"value": grade, "label": grades.label_of(grade)}
                for grade in request_context.PREVIEW_GRADES
            ],
            "texts": preview_texts(),
        },
    }


def card_mark() -> str | None:
    """카드 셋째 줄의 등급 표지 — 미리 보기 중이면 「실무자 화면으로 보는 중」, 열람 · 실무자면 등급
    이름, 관리자 · 개발자 · 운영 아님은 없음(지금 `sso_identity.card_grade_mark`)."""
    preview = request_context.preview_grade()
    if preview is not None:
        return PREVIEW_MARK.format(grade=grades.label_of(preview))
    cfg = runtime.config()
    held = request_context.current()
    if not (cfg.operational and cfg.mode is SsoMode.ON) or held is None or held.identity is None:
        return None
    grade = grade_store.grade_of(cfg, held.identity.loginid)
    return grades.label_of(grade) if grade in CARD_GRADES else None


def card_line(*, now: int | None = None) -> dict[str, Any] | None:
    """앱 정보 카드 셋째 줄 재료 — 통합인증 켜짐에 신원이 있을 때만(아니면 None).

    `parts` 는 「이름 · 부서 · 표지」 차례의 글(사람 글은 화면이 글로만 그린다), `logout` 은 같은
    탭에서 여는 로그아웃 주소(바탕 `CAPA_PUBLIC_URL`), `suffix` 는 남은 시간 꼬리, `end` 는 미리
    보기 동안만 서는 「끝내기」 글이다."""
    from capa_simulation.auth.identity import session_end_of
    from capa_simulation.auth.web import public_link

    cfg = runtime.config()
    held = request_context.current()
    if cfg.mode is not SsoMode.ON or held is None or held.identity is None:
        return None
    identity = held.identity
    parts = [identity.display_name]
    if identity.dept:
        parts.append(identity.dept)
    mark = card_mark()
    if mark is not None:
        parts.append(mark)
    moment = _now() if now is None else now
    end, capped = session_end_of(identity, cfg, moment, renewals=held.renewals)
    left = end - moment
    suffix = None
    if left <= EXPIRY_WARNING_SECONDS:
        minutes = max(1, math.ceil(left / 60))
        suffix = (CAP_WARNING_SUFFIX if capped else IDLE_WARNING_SUFFIX).format(minutes=minutes)
    return {
        "parts": parts,
        "logout": {"label": LOGOUT_LABEL, "href": public_link(cfg, names.LOGOUT_PATH)},
        "suffix": suffix,
        "end": PREVIEW_END_LABEL if request_context.preview_grade() is not None else None,
    }
