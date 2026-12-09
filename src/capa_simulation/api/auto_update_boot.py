# Purpose: 새 서버가 공식버전 자동 갱신 예약을 지금 앱과 같은 조건 · 같은 때(부트스트랩 뒤) 세운다.

"""새 서버의 공식버전 자동 갱신 예약 자리(장부 K1 — 지금 동작 흉내).

지금 앱은 회차마다 첫 공식버전 부트스트랩 **뒤**에
`auto_update_scheduler.ensure_auto_update_scheduler` 를 부른다(`app.py`). 실행 줄 허락
(`CAPA_AUTO_OFFICIAL_UPDATE=1`)이 없으면 환경변수만 보고 돌아가고, 있으면 스레드 이름으로
프로세스에 하나를 처음 한 번 세운다 — 세우다 넘어지면 다음 회차가 다시 해 본다. 새 서버에는
회차가 없어 같은 일을 부트스트랩 한 자리(`calc_entry._ensure_bootstrapped` — 지난 부름마다 끝에서)가
부르고, 아래 두 창구 자리가 그 부트스트랩을 지난다.

- **계산 입구의 부트스트랩**(입장 요약 · 계산 요청마다, 처음 저장소를 연 결과를 남긴 바로 뒤). 첫
  접속이 예약을 세우는 것은 지금과 같다 — 서버 시작 때(기동 차례 · 수명 훅) 세우지 않는다(켜는 꼴
  바꿈은 Q16 답 뒤).
- **「자동 갱신」 탭 값**(`auto_update_view.tab_route`) — 「스레드 없음」(`AU-02`)을 읽기 전에 같은
  부트스트랩을 지난다. 지금 앱은 탭을 그리는 그 회차에 부트스트랩 뒤 이미 불렀으므로, 탭 값이 다른
  요청보다 먼저 와도 같은 답이 선다. 부트스트랩이 넘어지면 이 자리도 예약을 세우지 않는다.

두 입구가 한 DB 로 함께 세우는 일은 없다 — 시작 스크립트가 입구 하나만 띄우고(`os.execvpe`), 한
프로세스 안은 스레드 이름과 잠금(`ensure_auto_update_scheduler`)이 하나를 지킨다. 화면 확인 도구의
자식 앱(지금 · 새 화면 판 모두 `check_deploy_screens.app_environment`)은 허락 칸을 빼고 띄운다.

예약 모듈은 부를 때 들인다 — 그 모듈이 `persistence.cache`(Streamlit)를 들이므로 껍데기 창구가
Streamlit 없이 선다(`calc_entry` 와 같은 까닭). 어떤 실패도 올리지 않는다 — 예약이 서지 않아도
응답은 그대로이고 탭이 「스레드 없음」 을 보인다. 스레드 안의 행위자 · 등급은 기록기 · 판정기가
스레드 이름으로 먼저 가른다(`recorder.SYSTEM_THREADS` · `request_context.api_caller`).
"""

from __future__ import annotations

import logging

_LOGGER = logging.getLogger(__name__)


def ensure_scheduler(database: str) -> None:
    """지금 앱 회차의 그 한 줄 — 허락이 있으면 이 프로세스의 예약을 (없을 때만) 세운다."""
    try:
        from capa_simulation.auto_update_scheduler import ensure_auto_update_scheduler

        ensure_auto_update_scheduler(database)
    except Exception:  # noqa: BLE001 — 예약이 서지 않아도 응답은 그대로다
        _LOGGER.exception("공식버전 자동 갱신 예약을 세우지 못했습니다.")
