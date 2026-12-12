# Purpose: Admin 「배포 확인」 펼침 — 「서버 시작 점검」 바로 아래에 이 프로세스의 배포 뒤 상태
# 한 줄과 「한 줄 복사」 를 편 동안만 지어 그린다.

"""Admin Area 「배포 확인」(지금 화면 — 새 화면은 `api/start_check_view.deploy_check_view`).

보임 · 권한은 「서버 시작 점검」 과 같다 — 결과 파일이 있거나 CD 전용 환경변수가 앱에 들어온
서버(`container_start_check.start_check_alert_possible`)에서, 잠기지 않은 Admin 회차에만 선다(잠금은
화면 머리 `admin_area_locked` 가 먼저 멈춘다). 그 밖(개발 PC · 사내 PC)에서는 Streamlit 호출이 없다.

펼침 안은 한 줄 칸과 「한 줄 복사」 뿐이다 — 칸 뜻과 읽는 법은 Guide 「배포 확인」 몫이고 자리에
설명 글을 두지 않는다(설계 규칙 UI-TXT-01). 줄은 `deploy_check.deploy_check_line` 이 짓는다(입구
`streamlit` · 동기화는 `sync_boot.is_managed` · 탐침 창구는 문지기가 붙은 진입 파일 서버
`runtime.gate_installed`).

**편 동안만 짓는다.** 줄은 부대공정 판 이력을 읽느라 DuckDB 를 한 번 여는데, Admin 은 위젯 하나를
만질 때마다 회차가 돈다 — 접힌 회차에도 지으면 C-DEP 에서 잦은 회차마다 DB 를 연다(「부대공정」 탭이
닫힌 회차에 읽지 않는 것과 같은 약속). 그래서 펼침을 키 붙은 프래그먼트(`FRAGMENT_KEY`) 안
`remembered_expander(lazy=True)` 로 두어, 여닫기는 이 프래그먼트만 돌고(앱 전체는 돌지 않는다 —
UI-PRF-01) 편 회차에만 줄을 짓는다. 편 채로 두면 회차마다 지금 값으로 다시 짓는다.
"""

from __future__ import annotations

from typing import Final

import streamlit as st

from capa_simulation import deploy_check, settings, sync_boot
from capa_simulation.auth import runtime
from capa_simulation.components.container_start_check import start_check_alert_possible
from capa_simulation.components.diagnostic_copy import render_line_copy
from capa_simulation.sidebar_status import remembered_expander

FRAGMENT_KEY: Final = "admin_area_deploy_check_fragment"


def current_line() -> str:
    """지금 화면 입구의 「배포 확인」 한 줄."""
    return deploy_check.deploy_check_line(
        "streamlit",
        simulation_db=str(settings.DUCKDB_PATH.resolve()),
        sync_managed=sync_boot.is_managed(),
        probe_routed=runtime.gate_installed(),
    )


def render_deploy_check() -> None:
    """「배포 확인」 펼침. 보일 서버가 아니면 아무것도 부르지 않는다."""
    if not start_check_alert_possible():
        return
    _render_deploy_check_box()


@st.fragment(key=FRAGMENT_KEY)
def _render_deploy_check_box() -> None:
    """펼침과, 편 회차에만 한 줄 칸 · 「한 줄 복사」."""
    box = remembered_expander(
        deploy_check.TITLE,
        icon=f":material/{deploy_check.ICON}:",
        key=deploy_check.EXPANDER_KEY,
        lazy=True,
    )
    with box:
        if getattr(box, "open", False):
            render_line_copy(current_line(), key=deploy_check.COPY_KEY)
