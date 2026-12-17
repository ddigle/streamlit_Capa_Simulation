# Purpose: 알림 등록부(코드·단계·갈래·글)와 사건·상태 알림을 알림 칸에 보내는 표지 API 를 둔다.

"""알림 한 꼴(2026-11-03 결정 보드 D1 ~ D6 — 검수표 home-06 · home-08 · home-09).

알림은 **사건 · 상태 · 자리 글** 셋으로 가른다. 사건과 상태는 오른쪽 아래 알림창 한 꼴로 뜨고 머리
툴바 `Alarm` 패널에 쌓인다(`components/alert_center.py` — 이 브라우저 탭의 `sessionStorage`, 200줄 ·
12시간). 자리 글(빈 상태 · 잠금 까닭 · 폼 안 검증 · 확인 창)은 알림이 아니라 화면의 일부라 이 모듈을
지나지 않는다.

**단계 넷**(`LEVELS`): 알림(`info` — 알리기만) · 확인 필요(`check` — 결과를 믿기 전에 볼 것) · 조치
필요(`action` — 사용자가 무엇을 해야 풀린다) · 오류(`error` — 동작 · 계산 실패). 색은
`tokens.ALERT_*` 이고 단계는 색만으로 가르지 않는다 — 알림창 맨 앞에 단계 이름
글자(`LEVEL_LABELS`)가 붙는다.

**등록부**(`SPECS` → `REGISTRY`). 한 줄이 알림 하나다 — 코드 · 단계 · 갈래(사건 · 상태) · 이름 ·
기본 짧은 글 · 기본 전문. 코드는 `AB-01` 꼴(영문 대문자 2 ~ 4자 + 두 자리 수)의 짧은 고정 id 이고
**한 번 쓴 번호는 다시 쓰지 않는다**(지운 알림의 번호도 비워 둔다 — 분석 기록이 코드로 센다).
겹치거나 꼴이 어긋나면 이 모듈을 읽는 순간 멈춘다. 2단계(상태 알림 옮기기)는 `SPECS` 끝에 줄을
더하고 그 코드로 `state(...)` 를 부른다.

**보내는 길 — 표지.** 페이지가 `st.stop()` 하면 그 뒤에 만든 요소는 브라우저에 닿지 않아(AGENTS 9장)
알림 칸이 회차 끝에 모아 보낼 수 없다. 그래서 알림을 내는 자리가 **스타일만 든 `st.html`** 한
칸(`<style data-capa-alerts="…">` — 본문 자리를 먹지 않는 이벤트 칸 요소)에 알림을 JSON 으로 싣고,
알림 칸 JS 가 회차가 끝날 때(`stApp` 의 `data-test-script-state`) 문서의 표지를 한 번 훑는다.
**표지를 쓰는 함수(`state` · `flush` · `flash.render_flash`)는 부를 때마다 이벤트 칸에 정확히 한
자리를 쓴다** — 알릴 것이 없어도 빈 `<style></style>` 를 쓴다. 팝업(`st.dialog`) 본문 안에서는
이벤트 칸을 쓰지 않고 그 자리 칸 안에 숨은 표지(`<span hidden data-capa-alerts>`)를 그린다(`emit`).
프래그먼트 · 팝업 본문은 이벤트 칸에 갈래와 상관없이 같은 수만 써야 하므로(AGENTS 9장 「프래그먼트 ·
이벤트 칸」) 이 함수들을 갈래 안에서 부르지 말고 늘 같은 자리에서 부른다.

**사건 알림**(`event`) — 한 번 일어난 일(동작 결과 · 남의 저장 · 세션 이동 · 탭 상한 · 공식 복귀).
담기만 하고 그리지 않는다. 같은 회차의 다음 표지 자리(`render_flash` · `state` · `flush`)나 다음 앱
전체 회차의 알림 칸 data 가 보낸다. id 가 붙어 브라우저가 한 번만 띄운다. 같은 코드 + 같은 짧은 글이
앞 알림창이 떠 있는 동안이나 사라진 뒤 `REPEAT_WINDOW_SECONDS` 안에 다시 나면 새 칸을 쌓지 않고 앞
칸에 「×n」 을 붙여 시선을 끈다(D4). 버튼 곁 결과 알림(`queue_flash`)은 `render_flash` 가 사건
알림으로 바꿔 보낸다 — 성공 · 안내는 알림창으로만, 경고 · 오류는 버튼 곁에도 남는다(D3).

**상태 알림**(`state`) — 조건이 남아 있는 동안 회차마다 다시 그리던 경고. 그 자리를 그리는
회차마다(조건이 없어도 `active=False` 로) 부른다. 알림창은 **지문이 바뀔 때만** 뜨고, 자리에는
아무것도 그리지 않는다(D2 (나) — Alarm 에만 둔다). 조건이 사라지면(`active=False`) Alarm 줄에 「해소
hh:mm」 이 서고, 같은 코드가 다른 범위로 오면 앞 범위 줄은 「범위 바뀜 hh:mm」 으로 닫힌다(조건이
사라진 것이 아니다 — 2026-11-08 사용자 답 a3).

- **지문 = 코드 + 범위 + 내용**(`fingerprint`). 범위는 그 알림이 무엇에 대한 것인지다 — 시뮬레이션
  알림은 활성 리비전 `content_token` + 조회기간(`{"token": …, "period": [시작, 끝]}`), 설비 알림은
  (공통 대장 리비전, 일정 리비전) 쌍, 껍데기 알림은 없음(None). 시나리오나 조회기간을 바꾸면 수가
  같아도 새 알림이다. 내용은 글이 아니라 **구조 값**(건수 · 이름 목록)을 쓴다 — 문구만 고친 배포가
  같은 조건을 다시 띄우지 않게. 구조 값이 없으면 글을 쓴다.
- 판정은 브라우저 탭 하나가 한다(`sessionStorage` 의 「코드 + 범위 → 마지막 지문」 표) — 새로고침 ·
  테마 전환(새 세션)에도 같은 내용이 다시 뜨지 않는다. 화면이 달라도 같은 코드 + 범위 + 내용이면
  다시 띄우지 않는다.
- 닫힌 탭 · 접힌 펼침 안의 조건은 보일 때 부른다(그 탭이 열린 회차 — `stateful_tabs` 의 지금 탭
  라벨로 가른다).

**분석 기록(L2)은 아직 없다**(D6 (가) — usage-log 1단계와 함께). 붙일 자리는 `record_server_event`
하나와 스위치 `ALERT_LOG_SWITCH` 이고 지금은 아무것도 쓰지 않는다(`docs/TODO.md` 2장).

예 — 버튼 곁에 늘 그리던 상태 경고를 옮기는 꼴(2단계):

```python
# 전: 회차마다 큰 상자
if dropped:
    st.warning(f"소요대수에 들지 않은 수요가 있습니다 — {len(dropped)}건 …")
# 뒤: 회차마다 한 번(조건이 없어도) 부르고 자리에는 그리지 않는다
alerts.state(
    "ST-01",
    scope={"token": active.content_token, "period": [start, end]},
    content=sorted(dropped),
    active=bool(dropped),
    text=f"소요대수에 들지 않은 수요 {len(dropped)}건",
    full=f"소요대수에 들지 않은 수요가 있습니다 — {len(dropped)}건 …",
    scope_label=f"{scenario_name} · r{revision_no} · {start}–{end}",
)
```
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import time
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final, Literal, TypedDict, cast, get_args

import streamlit as st
from streamlit.delta_generator import DeltaGenerator
from streamlit.delta_generator_singletons import get_last_dg_added_to_context_stack

Level = Literal["info", "check", "action", "error"]
Kind = Literal["event", "state"]
_NoteText = Literal["cause", "detail", "origin", "tab", "scope_label"]

LEVELS: Final[tuple[Level, ...]] = get_args(Level)
# 단계 이름 글자 — 알림창 맨 앞 · Alarm 패널 줄 · 거르기 단추가 같은 글을 쓴다.
LEVEL_LABELS: Final[Mapping[Level, str]] = {
    "info": "알림",
    "check": "확인 필요",
    "action": "조치 필요",
    "error": "오류",
}
# 알림창이 떠 있는 시간(초). 알림은 짧게, 나머지는 읽고 손댈 시간을 둔다(기본값 — 설계 7장 끝).
POPUP_SECONDS: Final[Mapping[Level, int]] = {"info": 8, "check": 15, "action": 15, "error": 15}
# 알림창은 이만큼까지 쌓는다 — 넘치면 단계가 가장 낮은 칸을 걷는다(같은 단계면 가장 오래된 칸 —
# 알림 칸 JS `overflowVictim`). 낮은 단계 알림 여럿이 더 높은 단계 칸을 밀어내지 않는다. 방금 누른
# 동작의 결과 칸(`flash` 를 실은 사건)은 그 넘침에서 걷지 않고 제 시간 동안 이 위 한 칸(넷째)으로
# 선다(알림 칸 JS `showPopup` — 2026-11-24 사용자 「권장대로」).
POPUP_LIMIT: Final = 3
# 같은 사건 알림(코드 + 짧은 글)이 앞 알림창이 떠 있거나 사라진 뒤 이 안에 다시 나면 시선을
# 끈다(D4).
REPEAT_WINDOW_SECONDS: Final = 60
# 시선 끌기 — 창 가장자리 테두리가 이 시간 동안 easeOutQuad 로 알림창에 모인다(D4 A 한 겹).
# 닿으면 그 둘레가 빛 고리로 `ATTENTION_HIT_MS` 머물고 테두리는 `ATTENTION_FADE_MS` 에
# 걷힌다. 움직임 줄이기 설정이면 움직이지 않는 윤곽이 `ATTENTION_STILL_MS` 선다(설계 규칙
# UI-NAV-02). 알림 칸과 Space 도면의 「호기 정보」 창 강조가 이 값을 `attention_payload` 로
# 함께 받는다 — JS 에 같은 수를 두지 않는다.
ATTENTION_MS: Final = 450
ATTENTION_EASING: Final = "cubic-bezier(0.5, 1, 0.89, 1)"
ATTENTION_HIT_MS: Final = 900
ATTENTION_FADE_MS: Final = 160
ATTENTION_STILL_MS: Final = 1600
# Alarm 기록 보관 — 이 브라우저 탭에 이 줄 수 또는 이 시간 가운데 먼저 닿는 쪽까지(D1 (가)).
HISTORY_ROWS: Final = 200
HISTORY_HOURS: Final = 12
# 알림창 글(짧은 글)은 이 글자 수 안팎이다 — 36rem 에서 두 줄. 넘치면 말줄임하고 전문은 패널 ·
# 로그에 둔다.
SHORT_LIMIT: Final = 60
# 표지를 다시 보내는 창(초). 표지를 그린 회차가 브라우저가 훑기 전에 다음 회차에 끊기면(아주 빠른 두
# 번 누름) 그 표지가 덮여 알림창이 뜨지 않는다 — 같은 자리를 이 안에 다시 그리는 회차가 같은 id 로
# 한 번 더 보낸다 (`again` — 브라우저는 id 로 한 번만 띄운다).
RESEND_SECONDS: Final = 3.0
# 알림에 딸린 표(`AlertTable`)에 싣는 행 수의 끝. 표지는 그 알림을 내는 회차마다 가고 기록은 이
# 브라우저 탭 `sessionStorage`(대개 5MB)에 쌓이므로 끝을 둔다 — 넘는 표는 화면이 본문 목록을 그대로
# 두거나 앞부분만 싣고 전체를 CSV 단추로 둔다(`components/state_alerts.alert_table` 의 `clip`).
TABLE_ROW_LIMIT: Final = 2000

# 표지 속성 이름 — 알림 칸 JS 가 `style[data-capa-alerts]` 로 훑는다.
MARKER_ATTRIBUTE: Final = "data-capa-alerts"
# 분석 기록(L2 — 서버 익명 사건 줄)의 스위치 이름. usage-log 1단계가 같은 이름으로 켠다(D6 (가)).
# 지금은 읽지 않는다.
ALERT_LOG_SWITCH: Final = "CAPA_USAGE_LOG"

# 그리지 못한 오류의 로그 「계기」 — 누른 동작의 결과가 아니라 화면을 그리다 난 일이다.
PAGE_ERROR_CAUSE: Final = "데이터 때문에 화면을 그리지 못함"
# 서버 재시작 알림의 코드와 로그 「계기」(`server_restart_note`).
SERVER_RESTART_CODE: Final = "GL-07"
SERVER_RESTART_CAUSE: Final = "이 탭을 연 뒤 서버가 다시 시작됨"
# 세션만 사라진 탭 알림의 코드와 로그 「계기」(`session_lost_note`).
SESSION_LOST_CODE: Final = "GL-08"
SESSION_LOST_CAUSE: Final = "연결이 끊긴 사이 이 탭의 세션이 사라짐"

_CODE_PATTERN: Final = re.compile(r"^[A-Z]{2,4}-\d{2}$")
# 세션 칸. 이름은 알림 칸(`components/alert_center.py`)과 시험만 읽는다.
OUTBOX_KEY: Final = "alerts_outbox_v1"
PAGE_KEY: Final = "alerts_page_v1"
RECENT_KEY: Final = "alerts_recent_v1"


@dataclass(frozen=True)
class AlertSpec:
    """등록부 한 줄 — 코드 · 단계 · 갈래 · 이름 · 기본 짧은 글 · 기본 전문.

    `title` 은 그 알림이 무엇인지 한 줄(로그의 「갈래」 옆 · 시험이 읽는다)이다. `short`·`full` 은
    부르는 쪽이 글을 주지 않을 때 쓴다 — 글이 그때그때 다르면 비워 두고 부를 때 준다.
    """

    code: str
    level: Level
    kind: Kind
    title: str
    short: str = ""
    full: str = ""


# 등록부. **끝에만 더한다** — 차례는 뜻이 없지만 번호를 다시 쓰지 않는 규칙을 눈으로 보기 쉽다.
# - `FL-*` — 버튼 곁 결과 알림(`components/flash.queue_flash`)의 종류별 기본 코드. 칸마다 코드를
#   따로 두려면 `queue_flash(…, alert="XX-01")` 로 등록부의 사건 코드를 준다.
# - `TAB-*` — 화면 탭 줄 JS 가 내는 알림(`page_tabs.js`). 글은 `page_tabs.TEXT` 다.
SPECS: Final[tuple[AlertSpec, ...]] = (
    AlertSpec("FL-01", "info", "event", "동작 결과 — 성공"),
    AlertSpec("FL-02", "info", "event", "동작 결과 — 안내"),
    AlertSpec("FL-03", "check", "event", "동작 결과 — 경고"),
    AlertSpec("FL-04", "error", "event", "동작 결과 — 실패"),
    AlertSpec("TAB-01", "action", "event", "탭 상한 — 안 쓰는 탭을 닫아야 열린다"),
    AlertSpec("TAB-02", "check", "event", "새로고침 뒤 설비 시나리오가 공식으로 돌아옴"),
    AlertSpec("TAB-03", "check", "event", "테마 전환 뒤 설비 시나리오가 공식으로 돌아옴"),
    # 2단계 a — Static 계산 화면(`ST-*`) · HOME(`HM-*`) · 사이드바(`SB-*`) · 껍데기(`GL-*`). 번호는
    # 알림 자리 목록(설계 인벤토리)의 id 를 잇고, 같은 자리를 둘로 가른 것만 새 번호다.
    AlertSpec("ST-01", "check", "state", "소요대수에 들지 않은 수요 — 계획 쪽(조회기간)"),
    AlertSpec("ST-04", "check", "state", "PKG PLAN 적용 뒤 소요대수에 들지 않은 수요(전체 기간)"),
    AlertSpec("ST-05", "check", "state", "환산에서 빠진 계획 — 기준정보 없음 · 빈 생산수량"),
    AlertSpec("ST-06", "action", "state", "수율 표에서 값을 뺀 원천 행 — 빈 값 · 범위 밖"),
    AlertSpec("ST-09", "action", "event", "공용 표시순서가 바뀌어 적용 전 편집을 버림"),
    AlertSpec("ST-14", "check", "state", "대당 Capa 산출에서 뺀 기준(제외 기준정보)"),
    AlertSpec("ST-15", "check", "state", "대당 Capa 가 없어 소요대수 산출에서 뺀 경로"),
    AlertSpec("ST-17", "check", "state", "가용대수가 없어 빈칸인 공정 · 주차(표준 목표)"),
    AlertSpec("ST-20", "error", "event", "계산 화면을 그리지 못함 — 같은 글이면 한 번"),
    AlertSpec("ST-21", "info", "state", "소요기준 PKG 의 Buffer 밖 행 — 규칙대로 세지 않음"),
    AlertSpec("ST-22", "check", "state", "부하 예외 바탕이 없어 소요대수 산출에서 뺀 경로"),
    AlertSpec("HM-01", "error", "event", "HOME 을 그리지 못함 — 같은 글이면 한 번"),
    AlertSpec("HM-02", "check", "state", "측정률 행이 없어 중립값 1.0 으로 계산한 경로"),
    AlertSpec("HM-04", "check", "state", "선행 B/O 반영 계획이 0 이하라 적용하지 못한 달"),
    AlertSpec("SB-14", "action", "event", "설비 시나리오를 합칠 수 없어 다른 리비전으로 옮겨 엶"),
    AlertSpec("SB-19", "action", "state", "옛 배포 설비 리비전이 있어 설비 저장이 막힘"),
    AlertSpec("SB-20", "action", "state", "옛 배포 공통 대장이 일정과 합쳐지지 않아 일정 없이 엶"),
    AlertSpec("GL-02", "check", "state", "시뮬레이션 DB 가 이 코드보다 새 버전"),
    AlertSpec("GL-06", "check", "state", "설비 DB 가 이 코드보다 새 버전"),
    # 2단계 b — 설비 · Space(`EQ-*`) · 실행 관리(`PD-*` · `RS-*` · `CS-*`) · Dynamic
    # 재공(`WIP-*`) · 시나리오 관리(`SC-*`) · 자동 갱신(`AU-*`) · Admin(`AD-*`) · 모듈(`MO-*`) ·
    # VOC(`VO-*`)(설계 6장 2 · 3). 화면을 그리지 못한 오류(「… 그리지 못함」)는 자리에 「데이터
    # Error」 마크만 세우고 글은 같은 글이면 한 번만 뜨는 사건 알림으로만 낸다
    # (`components/data_error_mark.render_data_error` — ST-20 과 같은 꼴).
    AlertSpec("EQ-04", "check", "state", "이 설비 시나리오에 일정이 없는 호기"),
    AlertSpec("EQ-05", "check", "event", "남의 저장이 내 설비 편집을 버림"),
    AlertSpec("EQ-06", "check", "state", "Static 대비 일정 — 두 쪽 공정명이 맞지 않음"),
    AlertSpec(
        "EQ-07", "action", "state", "Static 대비 일정 — Cut-off 에 견줘 조회기간 시작이 늦음"
    ),
    AlertSpec("EQ-08", "error", "state", "Static 대비 일정 — Static 가용대수를 읽지 못함"),
    AlertSpec("EQ-09", "error", "event", "가용설비 현황을 그리지 못함 — 같은 글이면 한 번"),
    AlertSpec("EQ-10", "error", "event", "Space 현황을 그리지 못함 — 같은 글이면 한 번"),
    AlertSpec("EQ-12", "action", "state", "Cut-off 를 적지 않은 공정 — 가용대수 산출에서 빠짐"),
    AlertSpec("PD-01", "error", "event", "공정 Capa 상세를 그리지 못함 — 같은 글이면 한 번"),
    AlertSpec("PD-02", "check", "event", "넘겨받은 공정이 시나리오 · 조회기간에 없음"),
    AlertSpec("PD-03", "info", "event", "넘겨받은 달이 화면 기간 밖"),
    AlertSpec("RS-01", "error", "event", "필요 단축 일정을 그리지 못함 — 같은 글이면 한 번"),
    AlertSpec("RS-02", "check", "state", "필요 단축 일정 · Space 필요 단축 — 맞대지 못해 뺀 공정"),
    AlertSpec("CS-01", "error", "event", "제약 시뮬레이션을 그리지 못함 — 같은 글이면 한 번"),
    AlertSpec("CS-02", "check", "event", "넘겨받은 공정이 시나리오 · 조회기간에 없음"),
    AlertSpec("WIP-01", "error", "event", "재공 현황을 그리지 못함 — 같은 글이면 한 번"),
    AlertSpec(
        "WIP-04", "action", "state", "재공 현황 — 가용대수가 없어 기준선을 못 그린 공정 · 주차"
    ),
    AlertSpec("SC-01", "check", "state", "공식버전이 없음"),
    AlertSpec("SC-02", "error", "event", "시나리오 관리를 그리지 못함 — 같은 글이면 한 번"),
    AlertSpec("AU-01", "action", "state", "자동 갱신 예약이 멈춘 것 같음"),
    AlertSpec("AU-02", "action", "state", "자동 갱신 예약 스레드가 서 있지 않음"),
    AlertSpec("AD-01", "action", "state", "서버 시작 점검 결과 없음 · 못 읽음 · 실패한 단계"),
    AlertSpec("AD-02", "action", "state", "운영인데 통합인증이 꺼짐"),
    AlertSpec("AD-03", "action", "state", "통합인증 서명 인증서 만료 임박"),
    AlertSpec("AD-04", "action", "state", "BigDataQuery 조회 SQL · CUSTOM 원천 표 · 패키지 없음"),
    AlertSpec("AD-05", "action", "state", "표시순서 분류값이 대소문자 · 공백만 달라 겹침"),
    AlertSpec("AD-06", "check", "state", "공정 표시명이 다른 공정의 원본명과 같음"),
    AlertSpec("AD-07", "error", "event", "Admin Area 를 그리지 못함 — 같은 글이면 한 번"),
    AlertSpec("MO-01", "error", "state", "모듈 전체 폴더를 읽지 못함"),
    AlertSpec("MO-02", "action", "state", "모듈이 접두 없는 세션 키를 건드림"),
    AlertSpec("VO-01", "error", "event", "VOC 를 그리지 못함 — 같은 글이면 한 번"),
    AlertSpec(
        "SC-03", "check", "state", "옛 판이 저장해 가정 배치가 빠진 리비전이 있는 설비 시나리오"
    ),
    # 사이드바 「Space 도면」 상자 끝에 서던 배치 줄을 상태 알림으로(화면에 상태 문장을 달지
    # 않는다). 같은 상자의 일정 없는 호기 줄은 가용설비 현황과 같은 `EQ-04` 다.
    AlertSpec(
        "EQ-13", "info", "state", "Space — 가정 배치가 공식과 다름(호기 · 도면 요소 · Main 설비명)"
    ),
    AlertSpec(
        "EQ-14", "action", "state", "Space — 공식에서 모듈 구성이 바뀐 묶음의 모듈이 자리를 잃음"
    ),
    AlertSpec("AD-08", "action", "state", "접속 명단을 S3 에서 읽지 못함"),
    # 저장 안 한 배치 상자에 서던 겹침 · 중복 블록 줄을 상태 알림으로(저장은 늘 같은 동작이다 — 설계
    # 규칙 UI-NTF-02 · UI-NTF-09).
    AlertSpec("EQ-17", "check", "state", "Space — 편집본의 겹친 호기 · 가린 요소 · 중복 층 블록"),
    AlertSpec("EQ-15", "info", "state", "Space — 공통 대장에서 지운 호기의 배치 차이를 버림"),
    # Space 층 화면 맨 위에 서던 캔버스 밖 호기 상자를 상태 알림으로 — 전 층을 훑어 고른 층에 기대지
    # 않는다(설계 규칙 UI-NTF-02 · UI-TXT-04). `EQ-16` 은 비워 둔 번호다(다시 쓰지 않는다).
    AlertSpec("EQ-18", "action", "state", "Space — 저장된 캔버스를 벗어난 호기(전 층)"),
    # 공정 Capa 상세 정리 줄에 늘 서던 「사용기준 제외 n대」 를 상태 알림으로(화면에 내역을 늘 두지
    # 않는다 — 설계 규칙 UI-TXT-04 · UI-NTF-02).
    AlertSpec(
        "PD-04", "info", "state", "공정 Capa 상세 — 사용기준이 HBM·EDP 가 아니어서 뺀 이 공정 호기"
    ),
    # 제약 시뮬레이션 맨 위에 서던 「설비는 세션의 「…」 기준입니다」 줄을 상태 알림으로(화면에 상태
    # 문장을 달지 않는다 — 설계 규칙 UI-NTF-02).
    AlertSpec(
        "CS-03", "check", "state", "제약 시뮬레이션 — 공식 고정 상세에서 왔는데 설비가 세션 기준"
    ),
    # VOC 새 글 초안 보관 JS(`components/voc_draft_keeper.py`)가 빈 폼에 되살린 회차에 낸다 —
    # 폼 아래 제 꼴의 줄 대신(설계 규칙 UI-NTF-01).
    AlertSpec("VO-02", "info", "event", "VOC 새 글 — 이 브라우저 탭에 보관한 초안을 되살림"),
    # 사이드바 시나리오 · 설비 시나리오 팝업은 어느 화면에서나 열려 화면 코드가 없다.
    AlertSpec(
        "SB-21", "error", "event", "사이드바 시나리오 팝업을 그리지 못함 — 같은 글이면 한 번"
    ),
    # 붙여넣기 · 양식 창을 연 회차의 알림(`components/paste_form.announce_on_open`) — 덮어쓰기 ·
    # 되돌릴 수 없음을 창 안 글 대신 알린다(2026-11-05 검수 static-37).
    AlertSpec("PA-01", "check", "event", "붙여넣기 · 확인 창 — 적용하면 무엇이 바뀌는지"),
    # DB 등록 저장 뒤의 충돌 보고 — 요약 · 상세는 그 Alarm 줄의 표다
    # (`bigdataquery_registration._queue_reference_conflict_report`).
    AlertSpec("SC-04", "check", "event", "DB 등록 — 기준정보 업무 키 값 충돌을 임시 처리함"),
    # DB 등록 저장 뒤 CUSTOM 원천 표와 본 표의 칸 행 수 대조 — 표 「CUSTOM 대조」 는 그 Alarm 줄의
    # 표다(`bigdataquery_registration._queue_custom_source_check`, 2,000행을 넘으면 표 없이 수만).
    AlertSpec(
        "SC-05", "check", "event", "DB 등록 — CUSTOM 원천 표와 행 수가 다른 칸이 있음(등록함)"
    ),
    # 끄개(`CAPA_BDQ_CUSTOM_SOURCE=off`)로 CUSTOM 원천 표를 묻지 않고 부품 구분 없이 등록함 — 표
    # 없음, 전문 끝에 끄개 이름 · 코드(`bigdataquery_registration._queue_custom_source_check`).
    AlertSpec("SC-06", "check", "event", "DB 등록 — CUSTOM 원천 끄개로 부품 구분 없이 등록함"),
    # 정본 버킷 동기화(`components/object_sync_status.py`). 값 없이 갈래 낱말만 싣는다.
    AlertSpec("SY-01", "action", "state", "동기화 꺼짐 — 설정 오류"),
    AlertSpec("SY-02", "error", "state", "저장이 정본에 올라가지 못함"),
    AlertSpec("SY-03", "error", "state", "올리기가 멈춤 — 원격 어긋남"),
    AlertSpec("SY-04", "check", "state", "이 DB 는 정본을 넘긴 사본"),
    AlertSpec("SY-05", "error", "state", "버킷의 정본을 받지 않은 서버 — 모드 칸이 managed 아님"),
    # 접속 명단 파일이 아직 없어 환경변수 목록을 첫 버전으로 쓰는 동안(`auth/access_store.py`).
    AlertSpec("AD-09", "check", "state", "접속 명단이 환경변수 첫 버전 — S3 파일 없음"),
    # 알림 칸이 data 에 미리 싣고 JS 가 이 탭의 앞 부트 표지와 다를 때만 띄운다
    # (`server_restart_note`).
    AlertSpec(
        "GL-07",
        "check",
        "event",
        "열어 둔 탭 — 서버가 다시 시작돼 화면을 처음으로 돌림",
        short=(
            "서버가 다시 시작돼 화면을 처음으로 돌렸습니다. "
            "저장하지 않은 고침과 입력은 사라졌습니다."
        ),
    ),
    # 같은 길이다. JS 가 이 문서의 앞 data 와 세션 표지를 견주고, 잃은 것이 있던 탭에만 띄운다
    # (`session_lost_note`).
    AlertSpec(
        "GL-08",
        "check",
        "event",
        "열어 둔 탭 — 연결이 오래 끊겨 세션이 사라짐",
        short="연결이 오래 끊겨 저장하지 않은 고침이 사라졌습니다.",
    ),
    # 설비 마스터 위에 서던 남의 저장 상자를 머리 줄 표지 + 풍선 · 상태 알림으로(Space 잠금과 같은
    # 꼴 — 설계 규칙 UI-NTF-02).
    AlertSpec(
        "EQ-19", "check", "state", "설비 마스터 — 다른 사용자가 일정을 저장해 최신 리비전이 있음"
    ),
    # 필요 단축 일정의 일정 미정 · 사용기준 밖 · 입력 비가동 반영 — 자리에 그리지 않고 상태
    # 알림만이다(화면에 상태 문장 · 표지를 달지 않는다 — 설계 규칙 UI-NTF-02 · UI-TXT-07).
    AlertSpec("RS-03", "check", "state", "필요 단축 일정 — 일정 미정 호기"),
    AlertSpec("RS-04", "info", "state", "필요 단축 일정 — 사용기준(HBM · EDP) 밖 호기를 셈에서 뺌"),
    AlertSpec("RS-05", "check", "state", "필요 단축 일정 — 입력 비가동 반영 · 가용 넘침"),
    # 제약 시뮬레이션 개조 창 · 신규 대기의 첫날이 오늘보다 앞 — 그래프 · 계산표가 「제때
    # 시작했다면」 의 값이라는 가정(설계 규칙 UI-NTF-05). 자리에는 그리지 않는다.
    AlertSpec(
        "CS-04", "check", "state", "제약 시뮬레이션 — 첫날이 지난 개조 · 신규 대기(제때 시작한 값)"
    ),
    # 제약 시뮬레이션 두 모드의 입력 비가동 반영 · 가용 넘침 — 필요 단축 일정 `RS-05` 와 같은 꼴이고
    # 자리(머리 줄 · 출처 띠)에는 그리지 않는다(2026-11-10 보드 Q-4, 설계 규칙 UI-NTF-02).
    AlertSpec("CS-05", "check", "state", "제약 시뮬레이션 — 입력 비가동 반영 · 가용 넘침"),
    # 가용설비 현황 Summary 숫자 곁 조건 — 자리에 표지 줄을 세우지 않는 상태 알림(페이지 상단
    # 문구 최소화 — 2026-11-09 상단 띠 재고, 설계 규칙 UI-TXT-04 · UI-NTF-02). Main · Static 대비
    # 일정이 같은 코드 · 범위다.
    AlertSpec(
        "EQ-20", "check", "state", "가용설비 Summary — 반입 · Qual 일정이 빈 호기(일정 미정)"
    ),
    AlertSpec("EQ-21", "check", "state", "가용설비 Main — 일정이 지났는데 실적이 빈 호기(미확인)"),
    AlertSpec("EQ-22", "info", "state", "가용설비 Summary — 사용기준이 HBM · EDP 밖이라 뺀 호기"),
    AlertSpec("EQ-23", "info", "state", "Static 대비 일정 — 입력 비가동을 일정기준 가용에서 뺌"),
    # Space 「필요 단축」 보기 — 「도면에서 보기」 로 온 공정이 공용 공정 거름에 걸려 그 단축 호기가
    # 도면에 서지 않음. 도면 위 표지 줄 대신 도착한 회차에 한 번 뜬다(2026-11-09 사용자 보드 T10).
    AlertSpec("EQ-24", "info", "event", "Space — 「도면에서 보기」 로 온 공정이 공정 필터 밖"),
    # 제약 시뮬레이션 두 모드가 세션의 UPEH 가정을 걸지 않는다는 것 — 입력 비가동 `CS-05` 와 같은
    # 꼴이고 자리(머리 줄)에는 그리지 않는다(2차 보드 Q2-13, 설계 규칙 UI-NTF-02).
    AlertSpec(
        "CS-06", "check", "state", "제약 시뮬레이션 — UPEH 가정을 켠 세션인데 공식 소요로 셈"
    ),
    # 필요 단축 일정 「진척 비교」 에서 보던 기준선이 다른 곳(다른 사용자 · 다른 탭)에서 지워져
    # 「비교 안 함」 으로 돌린 회차에 한 번 — 화면 자리에는 글을 달지 않는다(남은 물음 보드 D4
    # (나)).
    AlertSpec("RS-06", "info", "event", "필요 단축 일정 — 보던 기준선이 지워져 진척 비교를 끔"),
    # 필요 단축 일정 · Space 필요 단축 — Static 기준 현재 일정의 역산 상태(호기 부족 · 마감 지남 ·
    # 남는 호기). 자리에는 그리지 않는다(2026-11-20 사용자 보드 답 Q10 · Q11 · Q12, 설계 규칙
    # UI-NTF-02).
    AlertSpec(
        "RS-07",
        "check",
        "state",
        "필요 단축 일정 · Space 필요 단축 — Static 역산 상태(호기 부족 · 마감 지남 · 남는 호기)",
    ),
    # 필요 단축 일정 「진척 보고」 — 넣기 스냅숏(설비 DB)을 못 읽는 동안. 통은 기록만으로
    # 짓는다(넣기 주가 「손으로 적음」, 「지난 주 대비」 견주지 않음). 자리에는 그리지 않는다(설계
    # 규칙 UI-NTF-02).
    AlertSpec(
        "RS-08",
        "check",
        "state",
        "필요 단축 일정 — 넣기 스냅숏을 못 읽어 진척 보고를 기록만으로 지음",
    ),
    # BigDataQuery 로그인 토큰 실패 — 조회가 토큰 갈래로 실패했거나 서버 시작 점검 토큰 줄이 실패인
    # C-DEP 서버에서 개발자의 모든 화면 회차에 낸다(`container_start_check.render_token_alert`,
    # 리뷰 202611111500 보드 N8 (가)). 토큰을 새로 넣어야 풀린다.
    AlertSpec("AD-10", "action", "state", "BigDataQuery 로그인 토큰 실패 — 조회가 막힘"),
    # 정본 버킷 동기화 — 빈 CD 환경변수(주소 · 버킷 · 프로필) 때문에 시작 점검이 버킷 목록을 보지
    # 못해 `SY-05` 를 가리지 못한 서버(`components/object_sync_status.py`). 이름만 싣는다.
    AlertSpec("SY-06", "action", "state", "정본을 받았는지 점검하지 못한 서버 — CD 환경변수 없음"),
    # Space 배치 편집 「호기 정보」 창에서 고친 칸이 설비 마스터 잠금 · 다듬기 · 규칙에 걸려 막힘 —
    # 창에는 그 칸의 빨강 + 까닭 풍선만 서고 글은 여기로만 간다(2026-11-12 Space 시안 보드 답 5-6
    # 메모 「즉시 막고, 알람으로」).
    AlertSpec(
        "EQ-25", "check", "event", "Space 「호기 정보」 창 — 고친 칸이 설비 마스터 규칙에 걸려 막힘"
    ),
    # BigDataQuery 로그인 토큰 만료 1시간 전(지난 것 포함) — 토큰에서 만료 시각을 읽은 C-DEP 서버의
    # 개발자 회차(`bdq_token_admin.expiry_alert_note`, 2026-11-12 사용자 결정). 새 토큰을 넣으면
    # 풀린다.
    AlertSpec("AD-11", "action", "state", "BigDataQuery 로그인 토큰 만료 1시간 전 · 지남"),
    # 접속 · 작업 감사 기록(`audit/`) — 개발자 회차에만 선다. 기록이 버킷에 보관되지 않음
    # (동기화 아님 · 올리기 없음 · 기록 못 한 줄 · 올리기 밀림 · 시계 차이)과 기록 사슬 이상(1판은
    # 14일 넘게 늦은 조각).
    AlertSpec("AD-12", "action", "state", "접속 · 작업 기록이 버킷에 보관되지 않음"),
    AlertSpec("AD-13", "error", "state", "접속 · 작업 기록 사슬 이상 — 너무 늦게 온 조각"),
    # `AD-14` ~ `AD-16` 은 접속 · 작업 기록 2판 몫으로 비워 둔다. `AD-17`(BigDataQuery 토큰 자동
    # 갱신 멈춤 · 실패)과 `AD-18`(갱신 토큰 80일)은 걷은 번호라 비워 둔다(다시 쓰지 않는다).
    # 거절 화면 「접속 권한 신청」 으로 스스로 등록한 사람 — 개발자 회차에만 · 개수만 · 새 등록이
    # 있을 때만 뜬다(지문은 고친 기록의 가장 새 스스로 등록 시각). 「그 화면으로」 가 Admin 「접속
    # 명단」 펼침을 연다(2026-11-14 보드 p0-admin-list).
    AlertSpec("AD-19", "check", "state", "접속 명단 — 새 스스로 등록(최근 30일)"),
    # 통합인증 로그인 최대 시간 10분 전 — 그 로그인의 첫 회차에 한 번(`components/sso_expiry.py`,
    # 2026-11-13 「앱 대신 뜨는 화면」 보드 카드 p1-expiry). 쓰는 중에도 늘지 않는 끝이라 저장해
    # 두라고 알린다. 글은 남은 분을 부를 때 준다.
    AlertSpec("AD-20", "action", "event", "로그인 최대 시간 10분 전 — 저장해 두기"),
    # 로그인 갱신이 출처 · 머리 검사에서만 거절되는 서버 — 개발자 회차에만(`components/
    # sso_refresh_alert.py`, 같은 보드 카드 p2-rare). 그대로면 쓰는 중에도 유지 시간 뒤 끊긴다.
    AlertSpec("AD-21", "action", "state", "로그인 갱신이 출처 · 머리 검사에서 거절됨"),
    # 코어 화면의 처리 못 한 오류 — 프로세스 기록(`page_failures`)에서 개발자 몫 회차에 낸다(참고
    # 번호 · 「그 화면으로」 그 화면, `components/page_failure_card`).
    AlertSpec("AD-22", "error", "state", "코어 화면의 처리 못 한 오류(참고 번호)"),
    # BigDataQuery 자동 로그인 멈춤 — 저장된 계정의 로그인이 거절돼(시작 · 조회 중) 다시 시도하지
    # 않고 멈춘 C-DEP 서버의 개발자 회차(`container_start_check.render_token_alert`, 2026-11-16
    # 사용자 결정 D3 · D4). Admin Area 「BDQ 자동 로그인」 에서 계정을 다시 넣어 로그인이 성공하면
    # 풀린다. 하위 프로세스가 결과 표지 없이 끝난 멈춤은 짧은 글이 「로그인 확인 못 함」 이다
    # (`bdq_login.UNCONFIRMED_REJECT_REASONS` — 비밀번호를 의심하게 하지 않는다).
    AlertSpec("AD-23", "action", "state", "BigDataQuery 자동 로그인 멈춤 — 계정을 다시 넣기"),
    # BigDataQuery 자동 로그인이 멈추지 않은 채 서지 못함 — 시작 때 · 조회 중 자동 로그인이 서버에
    # 닿지 못했거나 · 로그인을 확인하지 못했거나 · 시도하지 못한 C-DEP 서버의 개발자
    # 회차(`container_start_check.render_token_alert`, 2026-11-16 사용자 결정 D6 「알림만」). 다음
    # 자동 시도가 성공하거나 멈추거나 Admin Area 「BDQ 자동 로그인」 에서 다시 넣으면 걷힌다 — 성공
    # 없이 이어지면 `AD-23`(멈춤)으로 넘어간다.
    AlertSpec("AD-24", "action", "state", "BigDataQuery 자동 로그인이 서지 못함 — 다시 시도 대기"),
    # 접속 등급 파일(명단 곁의 `grades.json`)을 읽지 못함 — 못 읽은 동안 개발자 말고 모두 열람으로
    # 읽고, 한 번 읽은 뒤의 실패는 기억해 둔 등급으로 잇는다. 개발자 회차에만 서고 「그 화면으로」
    # 가 Admin 「접속 명단」 펼침을 연다(「다시 읽기」 — 2026-11-18 접속 등급 결정 14).
    AlertSpec("AD-25", "action", "state", "접속 등급 파일을 읽지 못함 — 다시 읽기"),
    # 부대공정(BDQ 밖) 생산성 기준정보(설계 A8 — 머리 `EP`). 02(가져오지 않은 새 S3 파일)와
    # 05(「새 판으로」 뒤 S3 를 덮지 못함)는 2단계 몫이라 등록부 끝에 더했다. 가져오기 실패는 그
    # 원천(S3 Drive 낱장 여섯 — C-DEP 진입 파일이 꽂음)이 쓴다(없음 · 놓는 중은 실패가 아니라 안내).
    # 뺌 · BDQ 에 생김은 최신 공식버전 데이터셋의 출처 표로 판정하는 상태 알림이다 — 자동 갱신(화면
    # 없음)이 뺀 것도 잡는다. Admin 「부대공정」 탭이 열린 회차에 낸다
    # (`components/extra_process_admin.py`). 등록 · 얹기의 결과 알림창은 버튼 곁
    # 결과(`components/extra_process_notice.py`)다.
    AlertSpec("EP-01", "error", "event", "부대공정 판을 가져오지 못함 — 지난 판으로 계속"),
    AlertSpec("EP-03", "action", "state", "최신 공식버전에서 뺀 부대공정 — 판을 고쳐 다시 놓기"),
    AlertSpec("EP-04", "check", "state", "BDQ 에 같은 이름이 생겨 건너뛴 부대공정 — 판에서 지우기"),
    # 개발자가 보낸 공지(`notice_board` — 프로세스 메모리, 끝 시각까지 · 2026-11-17 공지 보드 답).
    # 서 있는 동안이 조건이라 새로 들어온 탭에도 한 번 뜨고, 새 공지는 「내용 바뀜」 · 거둠 · 끝남 ·
    # 재시작 뒤는 「해소」 다. 어느 화면의 일도 아니라 화면 없는 표지를 알림 칸 data 가 싣는다(물음
    # 경로도 같은 표지 — `notice_board.payload`). 글은 부를 때 준다.
    AlertSpec("GL-09", "info", "state", "공지"),
    # 서버 부하가 신호표 문턱(화면 응답 느린 쪽 3초 · CPU 5분 평균 0.7코어 · 연결 25)을 넘음 —
    # 시작 점검 알림과 같은 판정의 서버에서 개발자 회차에만
    # (`container_start_check.render_load_alert`, `docs/TODO.md` 2장 「Streamlit 에 남는 조건 셋」
    # ②). 지문은 넘은 문턱 이름뿐이고 「그 화면으로」 는 Admin 「서버 시작 점검」 펼침까지다. 글은
    # 부를 때 준다(값이 든다).
    AlertSpec("AD-26", "check", "state", "서버 부하 신호 — 화면 응답 · CPU · 동시 세션 문턱 넘음"),
    # 부대공정 2단계(설계 A8 — 위에서 비워 둔 번호). Admin 「부대공정」 탭이 열린 회차에 낸다.
    # 05 는 내보내기 자리(`extra_process_intake.install_sink` — 지금 판은 시험만 꽂는다)가 꽂혀
    # 있을 때만 — 「이 리비전 값을 새 판으로」 로 만든 활성 판을 S3 Drive 에 아직 쓰지 못함(덮지
    # 않음 · 실패 · 쓴 적 없음 — 「S3 에 다시 쓰기」). 02 는 가져오기 원천이 꽂혀 있을 때 — S3
    # Drive 의 파일이 적용한 · 앱이 쓴 파일과 다름(원천의 머리 보기 — 5분에 한 번).
    AlertSpec("EP-05", "action", "state", "새 판을 S3 Drive 에 쓰지 못함 — S3 에 다시 쓰기"),
    AlertSpec("EP-02", "check", "state", "S3 Drive 에 가져오지 않은 부대공정 파일 — 가져와 검사"),
    # 부대공정 판 어긋남(2026-11-19 보드 답 m19-extra2-newfile (가) — 가져오기를 붙인 날). 가져오기
    # 원천(S3 Drive 낱장 여섯 — `extra_process_drive`)은 꽂혔고 내보내기는 없는 동안, 「이 리비전
    # 값을 새 판으로」 로 만든 활성 판이 S3 Drive 에 없다. 사람이 양식 내려받기로 받은 새 판을 놓고
    # 가져오면(「놓인 파일 같음」) 풀린다. Admin 「부대공정」 탭이 열린 회차에 낸다.
    AlertSpec("EP-06", "action", "state", "S3 Drive 파일이 활성 판보다 앞 판 — 양식 받아 놓기"),
    # 정본 버킷 동기화 — 올리기가 이어서 「저장소가 거절」(`SY-02` 의 그 갈래)인 서버의 개발자
    # 회차(`components/object_sync_status.py`). 키가 끝났거나 바뀌었을 수 있고, C-DEP 환경변수 표를
    # 고치면 pod 가 다시 떠 올리지 못한 저장이 사라지므로 표를 고치기 전 할 차례를 전문에 싣는다.
    AlertSpec("SY-07", "action", "state", "올리기가 이어서 저장소에 거절됨 — 키 만료 의심"),
    # 정본 버킷 동기화 — C-DEP 표에 적어 둔 S3 키 기한(`CAPA_S3_KEY_EXPIRES`)까지 며칠 남았거나 지난
    # 서버의 개발자 회차(`components/object_sync_status.py`). 지문에 남은 날이 들어 하루에 한 번 새
    # 줄이 선다.
    AlertSpec("SY-08", "action", "state", "S3 키 기한이 가까움 · 지남 — 새 키로 바꿀 차례"),
    # 설비 마스터 탭 — 저장본에서 Main 설비로 묶은 모듈 행의 환산비 합이 1(± 허용 오차)이 아닌
    # 묶음(`equipment_units.module_ratio_sum_groups`). 계산은 적힌 값 그대로이고 알리기만 한다 —
    # 환산비 칸을 고쳐 저장하면 풀린다. 묶음 목록은 그 Alarm 줄의 표다.
    AlertSpec("EQ-26", "check", "state", "설비 마스터 — 모듈 환산비 합이 1 이 아닌 Main 설비 묶음"),
    # 정본 버킷 동기화 — 올리기가 멈춘(`SY-03`) 동안 저장한 DB 가 있다(저장은 받는다). 버킷에 오르지
    # 않았거나, 게시하지 못한 세대에 담겨 정본에 들지 않았을 수 있다(되돌리기로 그 세대를 고르면
    # 든다). 누구에게나 서고 내용은 그 DB 이름 목록이다 — 새 DB 가 더해지면 다시 뜬다. 새 서버만
    # 낸다(`api/ops_alerts.py`).
    AlertSpec("SY-09", "error", "state", "올리기가 멈춘 동안의 저장 — 다음 배포에 없을 수 있음"),
    # 개선 카드 창구(`api/improve_gate`) · 화면의 사건 알림 — 글은 부를 때 준다.
    AlertSpec("IM-01", "error", "event", "개선 사진 거절 — HEIC"),
    AlertSpec("IM-02", "error", "event", "개선 사진 거절 — JPG · PNG 로 읽히지 않음(DRM · 깨짐)"),
    AlertSpec("IM-03", "error", "event", "개선 사진 거절 — 크기 · 화소 상한 넘음"),
    AlertSpec("IM-04", "error", "event", "개선 카드 날짜 거절"),
    AlertSpec("IM-05", "info", "event", "개선 카드 저장 결과"),
    AlertSpec("IM-06", "check", "event", "개선 사진 일부를 올리지 못함"),
    AlertSpec("IM-07", "check", "event", "개선 카드 — 그 사이 다른 사람이 고침"),
    AlertSpec("IM-08", "error", "event", "개선 카드 저장소를 읽지 못함"),
    AlertSpec("IM-09", "check", "event", "개선 사진 받기 일시 실패 — 다시 시도"),
    AlertSpec("IM-10", "check", "event", "개선 보고 — 읽지 못한 사진을 마크로 찍음"),
    # 개선 지도 — 저장 자리가 없는 서버(운영 아님 · 잠긴 빈 지도)의 상태 한 줄. 글은 서버 `can.why`
    # 를 화면이 싣고, 자리가 서면 같은 열쇠로 해소한다(화면 자리에는 아무것도 두지 않는다).
    AlertSpec("IM-11", "check", "state", "개선 카드 저장소 없음"),
)


def _registry(specs: Sequence[AlertSpec]) -> dict[str, AlertSpec]:
    """코드 → 줄. 꼴이 어긋나거나 겹치는 코드 · 모르는 단계 · 갈래는 읽는 순간 멈춘다."""
    registry: dict[str, AlertSpec] = {}
    for spec in specs:
        if not _CODE_PATTERN.match(spec.code):
            raise ValueError(f"알림 코드 꼴이 아닙니다(AB-01): {spec.code}")
        if spec.code in registry:
            raise ValueError(f"알림 코드가 겹칩니다: {spec.code}")
        if spec.level not in LEVELS or spec.kind not in get_args(Kind):
            raise ValueError(f"알림 단계 · 갈래가 어긋납니다: {spec.code}")
        registry[spec.code] = spec
    return registry


REGISTRY: Final[Mapping[str, AlertSpec]] = _registry(SPECS)

# `flash` 종류 → 기본 코드.
FLASH_CODES: Final[Mapping[str, str]] = {
    "success": "FL-01",
    "info": "FL-02",
    "warning": "FL-03",
    "error": "FL-04",
}


class _AlertTableFields(TypedDict):
    """알림에 딸린 표의 늘 있는 칸(`AlertTable` 의 바탕)."""

    title: str
    columns: list[str]
    rows: list[list[str | int | float | None]]
    total: int
    file: str
    shown: dict[str, dict[str, str]]
    help: dict[str, str]


class AlertTable(_AlertTableFields, total=False):
    """알림에 딸린 표 — Alarm 줄의 표 단추가 펼쳐 보이고 CSV 로 내려받는다(조건의 내역을 화면 본문
    접힘에 두지 않는다 — 산출 결과 대당 Capa 「제외 기준정보」 2026-11-02, 소요대수 탭 · 표준 목표 ·
    생산 계획 · 필요 단축 일정의 목록 2026-11-05 사용자 요청(검수표)).

    - `title` 단추 · 표 머리 글, `columns` 칸 이름, `rows` 행 값(JSON 값 — 수 · 글 · None),
    - `total` 원래 행 수(`rows` 보다 크면 앞 `TABLE_ROW_LIMIT` 행만 실은 것), `file` CSV 파일 이름,
    - `shown` 화면 표에서만 바꿔 보일 값(칸 → {원본: 표시명} — 공정 표시명. CSV 는 원본이다),
    - `help` 칸 머리 풍선(칸 → 글 — 그 칸의 값을 어디서 고치는지 · 무슨 뜻인지),
    - `csv` 거짓이면 그 표의 「CSV 내려받기」 를 세우지 않는다 — 설비 표가 실린 Alarm 표를 관리자
      아래 등급이 띄웠을 때(2026-11-18 접속 등급 결정 26). 표지가 표와 함께 Alarm 에 남아 다른
      화면으로도 따라간다. 없으면 참이다.
    """

    csv: bool


class GotoTarget(TypedDict):
    """「그 화면으로」 가 그 화면 · 탭에 닿았을 때 서버에 보내는 대상 — 줄이 들고 다니고 누를 때만
    간다(2026-11-11 다음 배포 물음 보드 F4 뒤 (a)). `kind` 는 받는 쪽 이름이고 알림 칸이 아는
    종류만 받는다(`components/alert_center.py` `GOTO_RECEIVERS` — JS 도 data `goto_kinds` 로 그
    종류만 들고 가고, 모르는 종류는 대상 없는 줄처럼 탭 길 마지막 칸을 누른다). 「소요대수에 들지
    않은 수요」 경고가 든 리비전(`scenario_list_state.CHECK_TARGET_KIND`)과, 개발자 알림이
    가리키는 Admin 펼침(「서버 시작 점검」 · 「DB 동기화」 · 「통합인증 점검」 · 「접속 명단」 —
    나머지 두 칸은 쓰지 않는다)이다."""

    kind: str
    scenario: str
    revision: str


# 대상 칸 하나의 글자 수 끝 — id 는 uuid(36자)라 넉넉하다. 값은 브라우저 탭 저장소에서 오므로 본다.
GOTO_TARGET_LIMIT: Final = 80


def goto_target(value: object) -> GotoTarget | None:
    """트리거 · 표지에 실린 값을 대상으로 읽는다. 세 칸이 모두 비지 않은 글(각 `GOTO_TARGET_LIMIT`
    자 안)일 때만 — 그 밖은 None(브라우저 탭 저장소에서 온 값이라 꼴을 본다)."""
    if not isinstance(value, Mapping):
        return None
    parts = [value.get(name) for name in ("kind", "scenario", "revision")]
    if not all(isinstance(part, str) and 0 < len(part) <= GOTO_TARGET_LIMIT for part in parts):
        return None
    kind, scenario, revision = (str(part) for part in parts)
    return GotoTarget(kind=kind, scenario=scenario, revision=revision)


class AlertNote(TypedDict, total=False):
    """표지 한 칸에 싣는 알림 하나(JSON). 알림 칸 JS 가 읽는 계약이다.

    - 사건: `id`(브라우저가 한 번만 띄운다) · `code` · `kind="event"` · `level` · `short` · `full`.
    - 상태: `kind="state"` · `scope`(지문 범위의 짧은 해시) · `fp`(지문) · `active` · 글.
    - 둘 다: `page`·`href`(그 화면 이름 · 주소 — 「그 화면으로」) · `tab`(그 화면 안 탭 이름 —
      「그 화면으로」 가 그 탭을 연다) · `target`(그 화면 · 탭에 닿았을 때 서버에 보낼 대상 —
      `GotoTarget`, 사건 알림 `flash.queue_flash(target=)` 와 상태 알림 `state(target=)` 가 싣는다)
      · `scope_label`(로그의 범위 줄) · `cause`(계기) ·
      `detail`(원본 오류) · `tables`(딸린 표들 — `AlertTable`) · `origin`(버튼 곁 칸의 세션 key) ·
      `flash`(버튼 곁 결과의 종류 — 알림 칸 JS 는 이 칸이 있는 사건을 넘침에서 걷지 않는 결과 칸으로
      본다) · `markdown` · `icon`(버튼 곁 원문 · 아이콘 — 시험 · 화면 확인이
      읽는다) · `again`(다시 보냄) · `keep`(자리에 마크만 남은 오류 — Alarm 줄이 전문의 유일한
      자리라, 같은 글이 다시 와도 알림창은 띄우지 않되 그 줄이 없으면 다시 세운다).
    """

    id: str
    code: str
    kind: Kind
    level: Level
    short: str
    full: str
    page: str
    href: str
    tab: str
    target: GotoTarget
    scope: str
    scope_label: str
    fp: str
    active: bool
    cause: str
    detail: str
    tables: list[AlertTable]
    origin: str
    flash: str
    markdown: str
    icon: str
    again: bool
    keep: bool


def spec(code: str) -> AlertSpec:
    """등록부의 줄. 없는 코드는 `KeyError` — 등록하지 않은 코드로 알리지 않는다."""
    return REGISTRY[code]


def new_id() -> str:
    """사건 알림 id — 브라우저가 이 값으로 한 번만 띄운다."""
    return uuid.uuid4().hex[:16]


def attention_payload() -> dict[str, int | str]:
    """시선 끌기 값(설계 규칙 UI-NAV-02) — 알림 칸 data `limits` 와 Space 도면 data `attention` 이
    같은 사전을 받는다. 키는 JS 가 읽는 이름이다: 모이는 시간 · 곡선, 닿은 뒤 빛 고리 · 테두리 걷기
    시간, 움직임 줄이기의 윤곽 시간(모두 ms)."""
    return {
        "attention_ms": ATTENTION_MS,
        "easing": ATTENTION_EASING,
        "hit_ms": ATTENTION_HIT_MS,
        "fade_ms": ATTENTION_FADE_MS,
        "still_ms": ATTENTION_STILL_MS,
    }


def short_text(text: str, limit: int = SHORT_LIMIT) -> str:
    """알림창 글 — 줄바꿈을 한 칸으로 접고 `limit` 자를 넘으면 말줄임한다."""
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1].rstrip() + "…"


_MATERIAL_ICON: Final = re.compile(r":material/[a-z0-9_]+:")
_DIRECTIVE: Final = re.compile(r":[a-z]+(?:-[a-z]+)?\[([^\]]*)\]")
_CODE_SPAN: Final = re.compile(r"`([^`]*)`")
_STRONG: Final = re.compile(r"(\*\*|__)(.+?)\1")
_EMPHASIS: Final = re.compile(r"(?<![\\\w*])\*(?![\s*])(.+?)(?<![\s\\])\*")
_ESCAPED: Final = re.compile(r"\\([!-/:-@\[-`{-~])")


def plain_text(markdown: str) -> str:
    """마크다운 알림 글(버튼 곁 `st.success` 따위의 인자)을 알림창 · 패널의 평문으로 —
    아이콘(`:material/…:`) · 색 지시문(`:orange-badge[…]` → 안 글) · 코드 · 굵게 · 기울임 표지와
    구두점 막음(`literal_markdown` 의 `\\`)을 걷는다. 알림창은 글을 `textContent` 로 넣어 꾸밈이
    글자로 보이지 않게 한다."""
    text = _MATERIAL_ICON.sub("", markdown)
    text = _DIRECTIVE.sub(r"\1", text)
    text = _CODE_SPAN.sub(r"\1", text)
    text = _STRONG.sub(r"\2", text)
    text = _EMPHASIS.sub(r"\1", text)
    text = _ESCAPED.sub(r"\1", text)
    return " ".join(text.split())


def _digest(value: object) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def fingerprint(code: str, scope: object, content: object) -> str:
    """상태 알림의 지문 — 코드 + 범위 + 내용(구조 값). JSON 으로 고정해 해시한다(키 차례 무관)."""
    return _digest([code, scope, content])


def note_page(title: str, href: str) -> None:
    """이번 회차의 화면(이름 · 주소). `app.py` 가 앱 전체 회차마다 페이지 앞에서 부른다 — 표지가
    「화면」 · 「그 화면으로」 를 이 값으로 단다. 프래그먼트 회차는 앞 앱 전체 회차의 값을 그대로
    쓴다(같은 화면)."""
    st.session_state[PAGE_KEY] = {"page": title, "href": href}


def current_page() -> tuple[str, str]:
    value = st.session_state.get(PAGE_KEY)
    if not isinstance(value, dict):
        return "", ""
    page, href = value.get("page"), value.get("href")
    return (page if isinstance(page, str) else ""), (href if isinstance(href, str) else "")


def _base(
    code: str,
    level: Level | None,
    text: str | None,
    full: str | None,
    *,
    pageless: bool = False,
) -> AlertNote:
    """표지 한 칸의 머리 — `pageless` 면 화면 · 주소를 싣지 않고 세션도 읽지 않는다."""
    entry = spec(code)
    long_text = full or text or entry.full or entry.short or entry.title
    note = AlertNote(
        code=code,
        kind=entry.kind,
        level=level or entry.level,
        short=short_text(text or entry.short or long_text),
        full=long_text,
    )
    if not pageless:
        note["page"], note["href"] = current_page()
    return note


def event_note(
    code: str,
    *,
    text: str | None = None,
    full: str | None = None,
    level: Level | None = None,
    cause: str = "",
    detail: str = "",
    origin: str = "",
    alert_id: str | None = None,
    tab: str = "",
    keep: bool = False,
) -> AlertNote:
    """사건 알림 표지 한 칸(그리지 않는다). `flash.render_flash` 와 `event` 가 쓴다.

    `alert_id` 를 고정 값(같은 글이면 같은 id — `fingerprint`)으로 주면 브라우저 탭이 그 알림을 한
    번만 띄운다 — 회차마다 다시 그리는 데이터 오류(`page_error_note`)가 그 꼴이다. `keep` 은
    `AlertNote` 설명이다."""
    note = _base(code, level, text, full)
    note["id"] = alert_id or new_id()
    fields: tuple[tuple[_NoteText, str], ...] = (
        ("cause", cause),
        ("detail", detail),
        ("origin", origin),
        ("tab", tab),
    )
    for name, value in fields:
        if value:
            note[name] = value
    if keep:
        note["keep"] = True
    return note


def page_error_note(
    message: str,
    *,
    code: str,
    tab: str = "",
    text: str | None = None,
    goto: tuple[str, str] | None = None,
) -> AlertNote:
    """데이터 때문에 화면 · 구획을 그리지 못한 오류의 사건 알림 표지 한 칸(그리지 않는다) — 자리에는
    마크만 서고 글은 여기로만 간다(`components/data_error_mark`).

    같은 코드 + 같은 글이면 같은 id 라 이 브라우저 탭에 알림창이 한 번만 뜬다(회차마다 다시 그려도
    거듭 뜨지 않는다). 해소 줄은 없다 — 화면이 다시 서면 마크가 사라진다. `text` 는 알림창 짧은
    글(무엇을 그리지 못했는지 — 없으면 오류 글 첫 문단)이고 전문은 늘 오류 글 전체다. `goto` 는 채울
    입력이 **다른 화면**에 있을 때 그 화면의 (이름, 주소)다 — 줄의 화면 칸과 「그 화면으로」 가 이번
    화면 대신 그 화면이다(`state` 의 `goto` 와 같다)."""
    plain = plain_text(message)
    lead = text or plain_text(message.split("\n\n", 1)[0]) or plain
    note = event_note(
        code,
        text=lead,
        full=plain,
        tab=tab,
        cause=PAGE_ERROR_CAUSE,
        alert_id="page-" + fingerprint(code, None, plain),
        keep=True,
    )
    if goto is not None:
        note["page"], note["href"] = goto
    return note


def _open_tab_note(code: str, *, cause: str, alert_id: str) -> AlertNote:
    """열어 둔 탭에 띄울 알림 표지 한 칸(그리지 않는다) — 어느 화면의 일도 아니라 화면 · 주소를 싣지
    않는다(「그 화면으로」 가 서지 않는다). 알림 칸이 data 에 미리 실으므로 값이 회차마다 같아야
    한다 — 그래야 data 가 같으면 JS 가 다시 불리지 않는다는 약속이 깨지지 않는다."""
    note = event_note(code, cause=cause, alert_id=alert_id)
    note.pop("page", None)
    note.pop("href", None)
    return note


def server_restart_note(boot_mark: str, *, last_save: str = "") -> AlertNote:
    """서버 재시작 알림 표지 — JS 가 이 탭의 앞 부트 표지와 다를 때만 띄운다
    (`components/alert_center.py`). id 가 표지에서 나와 한 프로세스 안에서는 어느 세션 · 회차 ·
    화면이든 값이 같다. `last_save` 는 전문 끝 한 줄 「마지막으로 정본에 올라간 저장 ○시 ○분」
    (정본을 받는 서버만 — 프로세스에 한 번 정한 값이라 회차마다 같다)."""
    note = _open_tab_note(
        SERVER_RESTART_CODE, cause=SERVER_RESTART_CAUSE, alert_id=f"restart-{boot_mark}"
    )
    if last_save:
        note["full"] = f"{note['full']}\n{last_save}"
    return note


def session_lost_note(session_mark: str) -> AlertNote:
    """세션만 사라진 탭의 알림 표지 — JS 가 이 문서의 앞 data 와 세션 표지가 다르고 잃은 것이
    있었던 탭에만 띄운다(`components/alert_center.py`). id 가 표지에서 나와 한 세션 안에서는 어느
    회차 · 화면이든 값이 같다."""
    return _open_tab_note(
        SESSION_LOST_CODE, cause=SESSION_LOST_CAUSE, alert_id=f"session-{session_mark}"
    )


def event(
    code: str,
    *,
    text: str | None = None,
    full: str | None = None,
    level: Level | None = None,
    cause: str = "",
    detail: str = "",
    tab: str = "",
    alert_id: str | None = None,
    pageless: bool = False,
) -> None:
    """사건 알림 하나를 담는다 — **그리지 않는다**(이벤트 칸을 쓰지 않으니 어느 갈래에서 불러도
    된다).

    같은 회차의 다음 표지 자리(`render_flash` · `state` · `flush`)가 보내고, 그런 자리가 없으면 다음
    앱 전체 회차의 알림 칸 data 가 보낸다(콜백에서 담은 것은 바로 그 회차다). `text` 는 알림창 짧은
    글(60자 안팎), `full` 은 패널 · 로그의 전문, `cause` 는 로그의 계기(「「저장」 누름」), `detail`
    은 원본 오류 글, `tab` 은 그 화면 안 탭 이름(「그 화면으로」 가 그 탭을 연다)이다. `alert_id` 를
    고정 값으로 주면 이 브라우저 탭이 그 알림을 한 번만 띄운다(새로고침 · 테마 전환의 새 세션에도 —
    `event_note`). `pageless` 는 어느 화면의 일도 아닌 알림이다 — 화면 · 주소를 싣지 않아 줄의 화면
    칸이 비고 「그 화면으로」 가 서지 않는다(`_open_tab_note` 와 같다).
    """
    note = event_note(
        code,
        text=text,
        full=full,
        level=level,
        cause=cause,
        detail=detail,
        tab=tab,
        alert_id=alert_id,
    )
    if pageless:
        note.pop("page", None)
        note.pop("href", None)
    outbox = st.session_state.get(OUTBOX_KEY)
    st.session_state[OUTBOX_KEY] = [*outbox, note] if isinstance(outbox, list) else [note]


def drain_outbox() -> list[AlertNote]:
    """담아 둔 사건 알림을 꺼내 비운다."""
    outbox = st.session_state.pop(OUTBOX_KEY, None)
    if not isinstance(outbox, list):
        return []
    return [cast(AlertNote, note) for note in outbox if isinstance(note, dict)]


def state(
    code: str,
    *,
    scope: object,
    content: object,
    active: bool,
    text: str | None = None,
    full: str | None = None,
    level: Level | None = None,
    scope_label: str = "",
    cause: str = "",
    detail: str = "",
    tab: str = "",
    tables: Sequence[AlertTable | None] = (),
    goto: tuple[str, str] | None = None,
    target: GotoTarget | None = None,
) -> None:
    """상태 알림 — 그 조건을 보는 회차마다(없어도 `active=False`) 부른다. **이벤트 칸에 늘 한 자리를
    쓴다.**

    `target` 은 「그 화면으로」 가 그 화면에 닿은 뒤 서버에 보낼 대상이다(`GotoTarget` — 받는 쪽이
    그 화면 안 자리를 연다, 조건이 있을 때만 싣는다).

    `scope` · `content` 는 지문 재료(구조 값 — 모듈 설명), `text` · `full` 은 조건이 있을 때의 짧은
    글 · 전문, `scope_label` 은 로그의 범위 줄(「시나리오 · rN · 조회기간」)이다. `tab` 은 그 화면
    안 탭 이름(아이콘 없이 — 「그 화면으로」 가 그 탭을 열고 줄의 화면 칸이 「화면 › 탭」 이다),
    `tables` 는 Alarm 줄에서 펼쳐 볼 표들(`AlertTable` — 조건이 있을 때만 싣는다. 싣기에 커서 None
    인 칸은 뺀다)이다. `goto` 는 고칠
    자리가 **다른 화면**일 때 그 화면의 (이름, 주소)다 — 줄의 화면 칸과 「그 화면으로」 가 이번
    화면 대신 그 화면이다(두 화면이 같은 조건을 내면 어느 화면이 먼저 내도 줄이 같다 — 일정 없는
    호기 `EQ-04`). 자리에는 아무것도 그리지 않는다(D2 (나)).
    """
    emit(
        [
            state_note(
                code,
                scope=scope,
                content=content,
                active=active,
                text=text,
                full=full,
                level=level,
                scope_label=scope_label,
                cause=cause,
                detail=detail,
                tab=tab,
                tables=tables,
                goto=goto,
                target=target,
            )
        ]
    )


def state_note(
    code: str,
    *,
    scope: object,
    content: object,
    active: bool,
    text: str | None = None,
    full: str | None = None,
    level: Level | None = None,
    scope_label: str = "",
    cause: str = "",
    detail: str = "",
    tab: str = "",
    tables: Sequence[AlertTable | None] = (),
    goto: tuple[str, str] | None = None,
    target: GotoTarget | None = None,
    pageless: bool = False,
) -> AlertNote:
    """상태 알림 표지 한 칸(그리지 않는다) — 인자는 `state` 와 같다. 이벤트 칸을 쓰지 않는
    자리(「데이터 Error」 마크 칸의 숨은 표지 · 알림 칸 data)가 상태 알림을 실을 때 쓴다.

    `pageless` 는 어느 화면의 일도 아닌 알림이다 — 화면 · 주소를 싣지 않아 「그 화면으로」 가 서지
    않고, 세션을 읽지 않아 Streamlit 실행 문맥 밖(문지기 쪽 물음 처리기)에서도 같은 값을 짓는다(공지
    `GL-09` — `notice_board.payload`)."""
    note = _base(code, level, text, full, pageless=pageless)
    if goto is not None:
        note["page"], note["href"] = goto
    note["kind"] = "state"
    note["scope"] = _digest([code, scope])
    note["fp"] = fingerprint(code, scope, content) if active else ""
    note["active"] = active
    fields: tuple[tuple[_NoteText, str], ...] = (
        ("scope_label", scope_label),
        ("cause", cause),
        ("detail", detail),
        ("tab", tab),
    )
    for name, value in fields:
        if value:
            note[name] = value
    carried = [table for table in tables if table is not None]
    if active and carried:
        note["tables"] = carried
    if active and target is not None:
        note["target"] = target
    return note


def flush() -> None:
    """담아 둔 사건 알림을 지금 보낸다 — 이벤트 칸에 늘 한 자리를 쓴다(없으면 빈 칸)."""
    emit([])


def emit(
    notes: Sequence[AlertNote], *, slot: DeltaGenerator | None = None, drain: bool = True
) -> None:
    """표지 한 칸 — 담아 둔 사건 알림과 `notes` 를 한 표지에 싣는다.

    - 보통은 스타일만 든 `st.html`(이벤트 칸 한 자리)이다. 알릴 것이 없으면 빈 `<style></style>` 를
      쓴다 — 갈래와 상관없이 부를 때마다 정확히 한 자리다.
    - **팝업(`st.dialog`) 본문 안에서는 이벤트 칸을 쓰지 않는다.** 팝업 호스트는 열렸든 닫혔든
      이벤트 칸에 정확히 한 자리(팝업 블록 또는 빈 스타일)를 써야 하는데(AGENTS 9장), 본문이 스타일
      표지를 더 쓰면 연 회차만 한 자리가 는다. 그때는 `slot`(없으면 이 자리에 세운 칸) 안에 숨은
      표지(`<span hidden data-capa-alerts>`)를 그린다 — 알릴 것이 없으면 그리지 않는다(칸은 늘
      선다).
    - `drain` 이 거짓이면 담아 둔 사건 알림을 꺼내지 않는다 — 회차 끝의 다시 내기(토큰 알림
      `container_start_check.render_token_alert_late`)가 사건 알림이 닿는 회차를 바꾸지 않게.
    """
    sending = [*(drain_outbox() if drain else []), *notes]
    if in_dialog(slot):
        holder = slot if slot is not None else st.container()
        if sending:
            holder.html(hidden_marker(sending))
        return
    if not sending:
        st.html("<style></style>")
        return
    payload = html.escape(json.dumps(sending, ensure_ascii=False), quote=True)
    st.html(f'<style {MARKER_ATTRIBUTE}="{payload}"></style>')


def hidden_marker(notes: Sequence[AlertNote]) -> str:
    """숨은 표지 — 보이는 HTML 과 한 `st.html` 에 싣거나 팝업 칸에 그린다. 그 자리 칸에 서므로
    이벤트 칸을 쓰지 않는다(프래그먼트 · 팝업 본문에서도 갈래마다 자리 수가 그대로다)."""
    payload = html.escape(json.dumps(list(notes), ensure_ascii=False), quote=True)
    return f'<span hidden {MARKER_ATTRIBUTE}="{payload}"></span>'


def in_dialog(target: DeltaGenerator | None = None) -> bool:
    """지금 그리는 자리가 팝업(`st.dialog`) 본문 안인가 — `target`(없으면 지금 문맥의 마지막 칸)의
    조상 블록에 `dialog` 가 있는가. Streamlit 1.63 의 비공식 속성(`_ancestor_block_types` — 팝업
    겹침 검사가 쓰는 것)이라 못 읽으면 밖으로 본다."""
    dg = target if target is not None else get_last_dg_added_to_context_stack()
    if dg is None:
        return False
    try:
        return "dialog" in set(dg._ancestor_block_types)
    except AttributeError:
        return False


def remember_sent(key: str, note: AlertNote) -> None:
    """`key` 칸이 방금 보낸 사건 알림을 적는다 — 그 칸을 `RESEND_SECONDS` 안에 다시 그리는 회차가
    같은 id 로 한 번 더 보낸다(`recent_again`)."""
    recent = st.session_state.get(RECENT_KEY)
    marks = recent if isinstance(recent, dict) else {}
    marks[key] = (dict(note), time.monotonic())
    st.session_state[RECENT_KEY] = marks


def recent_sent(key: str) -> AlertNote | None:
    """`key` 칸이 `RESEND_SECONDS` 안에 보낸 사건 알림(없거나 지났으면 None)."""
    recent = st.session_state.get(RECENT_KEY)
    entry = recent.get(key) if isinstance(recent, dict) else None
    if not (isinstance(entry, tuple) and len(entry) == 2 and isinstance(entry[0], dict)):
        return None
    note, moment = entry
    if not isinstance(moment, float) or time.monotonic() - moment >= RESEND_SECONDS:
        return None
    return cast(AlertNote, dict(note))


def recent_again(key: str) -> AlertNote | None:
    """`recent_sent` 의 다시 보내는 꼴(`again`) — 브라우저는 같은 id 를 다시 띄우지 않는다."""
    note = recent_sent(key)
    if note is None:
        return None
    again = cast(AlertNote, dict(note))
    again["again"] = True
    return again


def marker_notes(body: str) -> list[dict[str, Any]]:
    """표지 HTML 한 칸에서 알림 목록을 읽는다(시험 · 화면 확인 도우미). 표지가 아니면 빈 목록."""
    match = re.search(rf'{MARKER_ATTRIBUTE}="([^"]*)"', body)
    if match is None:
        return []
    value = json.loads(html.unescape(match.group(1)))
    return [note for note in value if isinstance(note, dict)] if isinstance(value, list) else []


def record_server_event(note: Mapping[str, object]) -> None:
    """분석 기록(L2 — 서버 익명 사건 줄)을 붙일 자리. **지금은 아무것도 하지 않는다**(D6 (가) —
    usage-log 1단계와 함께 만든다). 그때 `ALERT_LOG_SWITCH` 실행 줄 환경변수가 켜졌을 때만 코드 ·
    단계 · 화면 코드 · 분 단위 시각 · 배포 번호 · 세션 표지 · 갈래(new · change · resolved · event ·
    repeat)를 한 줄 덧붙이고 글 · 이름 · 값 · 지문 · 오류 원문 · loginid 는 남기지 않는다(설계
    3-4)."""
    return None
