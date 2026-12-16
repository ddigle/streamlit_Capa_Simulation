# Purpose: 새 서버 커뮤니티(텃밭마을) 허브 — 메모리 마을 · 웹소켓 · 폴링 · 저장 창구 · 끄개 · 셈.

"""커뮤니티 허브(새 서버만).

**짜임.** 마을은 프로세스 메모리 한 벌(`Hub`)이다 — DB · 파일 · 스레드 없이 이벤트 루프에서만 돈다
(일꾼 1 · 한 프로세스 전제, `scripts/run_web_server.py`). 마을 셈은 동기 메서드이고 시계를 주입한다
(`Hub(clock=…)`) — 시험이 틱(`Hub.tick`)을 손으로 민다. asyncio 는 웹소켓 처리기(연결마다 읽기 ·
쓰기 작업 하나씩)와 틱 작업에만 있다. 틱 작업은 첫 웹소켓 연결 때 서고 열린 웹소켓이 없으면 멈춘다.
게임 저장 하나만 마을 밖이다 — 사람마다의 판과 별명은 저장 허브(`community_store.Shelf` —
`Hub.shelf`, 마을과 수명이 같다)가 쥐고 S3 에 올린다(S3 부르기는 스레드 풀).
폴링 세션의 만료는 창구를 부를 때 · 틱 때 본다(틱이 없어도 선다).

**경로**(`routes` — `host.build_host` 가 창구 묶음 `Mount(API_PREFIX)` 앞에 두고 창구 공통 머리
`ApiHeaders` 로만 감싼다 — 창구 묶음 안 감싸개(편집본 수명 · 설비 쌍 · 무거운 계산 문)를 지나지
않는다). 바깥 미들웨어(통합인증 문지기 · 쓰기 표지 · 신원 칸 · 계정 바뀜 409)는 그대로 지난다.

- `GET …/status` → `{enabled, online, full, instance}`.
- `POST …/join` `{name, key?, via, fellback, caps?, blk?, off?, turn?}` → `{session, instance, me,
  v, peers}` (+ `caps` · `build` — 아래 기능 이름표).
- `POST …/sync` `{session, since, patch?, out?}` → `{instance, v, joined, updated, left}`
  (+ `in` — 아래 봉투). 차례는 `patch` → `out` → 바뀐 것 · `in` 이다.
- `POST …/leave` `{session}` → `{}`(없는 세션도 성공).
- `POST …/open` `{turn?}` → `{store:true, turn, same, name, rev, now}`(`same` 이 거짓이면 + `made` ·
  `save`) 또는 `{store:false}`. `POST …/save` `{turn, rev?, made?, save?, last?}` →
  `{rev, held, now}` — 아래 저장(`now` 는 서버 시각, UTC 밀리초).
- `WS …/ws` — 첫 말 `join`(5초 — 칸은 폴링 join 과 같다), 그 뒤 `p`(presence 고침) · `ping` ·
  `x`(`k:"full"` — 아래 바뀐 칸의 전부 다시 청함, 그 밖의 `k` 는 아래 봉투). 허브는
  `welcome`(폴링 join 답과 같은 칸) · `refuse`(뒤 4001) · `peers`(100ms 틱 묶음) · `pong` ·
  `moved`(뒤 4002)를 보낸다. 주소에 질의를 쓰지 않는다. 들어온 뒤 90초 동안 말이 없으면 1008, 틀
  상한을 넘는 말은 1009 로 닫는다. 통합인증 켜짐에서 한 사람이 함께 쥐는 연결은 넷까지다(넘으면
  받기 전에 닫음).

**기능 이름표.** 판 신호는 판 번호가 아니라 기능 이름(`CAPS` — 허브가 아는 것, 차례가 곧 목록
차례)이다. 손님은 join 에 `caps`(그 화면이 아는 기능 이름 목록)를 싣는다. 목록을 낸 손님(이름표
손님)은 welcome · join 답 끝에 `caps`(허브가 아는 것)와 `build`(허브가 아는 게임 파일 이름 —
`host.build_host` 가 결과물 이름표 `.vite/manifest.json` 의 `village.html` 에서 한 번 읽어
`use_build` 로 넘김, 없으면 `null`)를 더 받고, 그 손님에게 가는 Peer 에는 `sid` 뒤에 `cp`(그 사람이
낸 이름표 가운데 허브가 아는 것 — 이름표 없는 사람은 빈 목록)가 붙는다. `caps` 칸이 없거나 목록이
아니면 이름표 없는 손님(12-14 판 등)이다 — 그 손님에게 가는 join 답 · welcome · sync 답 · peers 는
이름표 앞 판과 바이트까지 같다(`tests/fixtures/community/hub_unlabeled.json`). `cp` 는 presence
밖이라 차례(`v`)를 올리지 않는다.

**봉투.** 한 사람에게 가는 말(1:1 · 막기 · 받지 않기 · 놀이)은 봉투 하나로 오간다 — 손님은
`{t:"x", i, k, to?, b?}` 를 웹소켓 말로(폴링은 `sync` 의 `out` 목록으로) 보내고, 허브는 받음
확인과 남이 보낸 말을 `in` 목록으로 준다(웹소켓은 100ms 틱의 `peers` 틀 끝 칸, 폴링은 `sync` 답 끝
칸 — 실을 것이 없으면 칸이 없다). 말 꼴 · 까닭 코드 · 통 · 막은 목록 · 크기의 정본은
`api/community_relay.py` 머리 글, 놀이 말(청하기 · 판)의 정본은 `api/community_rooms.py` 머리
글이고, 이 모듈은 사람 · 세션의 오고감 · 훑기 · 나르기만 잇는다. 그 기능 이름표를 내지 않은 화면은
`in` 을 받지 않는다. 누가 놀고 있나는 presence 에 찍지 않는다 — 차례(`v`)도 남의 화면도 그대로다.

**바뀐 칸.** 고침(`updated`)의 꼴은 받는 손님마다 셋이다.

- 이름표에 `delta` 를 낸 손님 — 원소가 `{peer, presence}` 이고 presence 는 `since`
  (웹소켓은 그 소켓이 마지막으로 받은 차례, 폴링은 손님이 보낸 `since`) 뒤 바뀐 칸만이다.
  지운 칸은 `null` 이다. `by` · `name` · `sid` · `cp` 는 한 세션 동안 바뀌지 않아 싣지 않는다.
  새로 온 사람(`joined`)과 바닥 아래 `since` 는 전부(이름표 꼴)다. 세션마다 칸별로
  바뀐 차례(`marks` — 지운 칸 포함)를 쥐고, 지운 칸 표지는 `GONE_KEEP` 개까지만 둔다 — 걷은
  표지보다 옛 `since` 에는 그 사람을 전부(`joined`)로 낸다. 틱은 같은 `seen_v` 의 이런 소켓에
  한 글을 함께 보낸다(받는 사람 제 것도 실린다 — 통로가 거른다). 폴링 답에는 제 것을 싣지
  않는다. 손님이 모르는 사람의 바뀐 칸을 받으면 웹소켓은 `{t:"x", k:"full"}` 을 보내고(사람마다
  `FULL_GAP_SECONDS` 에 한 번 — 넘는 청함은 버림), 허브는 그 소켓을 차례 0 부터 보게 해 다음
  틱(마을이 조용해도)에 모두를 `joined` 로 낸다. 폴링은 `since` 0 이면 전부다. 떠남 기록
  (`LEFT_KEEP_SECONDS`)이 걷힌 뒤의 전부는 그 사이 떠난 사람을 `left` 로 낼 수 없어, 말 · 답 끝에
  `whole: true`(`joined` 가 전체 목록)를 붙인다 — 통로는 그 목록에 없는 사람을 떠난 것으로 걷는다.
- 이름표 없는 손님 — presence 를 12-14 판 칸 열셋(`LEGACY_FIELDS` — 얼린 목록)만 넣은 차례
  그대로 전부 싣는다. 열셋 밖 칸만 바뀐 사람은 고침으로 보내지 않는다(새 칸이 늘어도 옛 탭이
  받는 양은 열셋 크기 그대로).
- `delta` 를 내지 않은 이름표 손님 — 전부(모든 칸) + `cp`.

**저장.** 통합인증이 켜져 있고 동기화 모드가 `managed` 인 서버에서만 선다. 서지 않는 서버(와 꼴
밖의 loginid)는 `open` 에 `{store:false}` 로 답하고 손님은 브라우저에 저장한다. 켜짐인데 설정이
어긋나면 `unread` 다 — 이미 옮긴 사람이 옛 브라우저 농장으로 떨어지지 않게. `open` 이 주는
차례표(`turn`)를 쥔 창만 `save` 할 수 있고, 손님은 그 차례표를 join 에 싣는다. 이미 다른 창의 것이
된 차례표는 `moved`, 허브가 모르는 차례표는 `reopen` 이다. 차례표를 싣지 않은 손님(12-14 판)은 그
사람의 차례표를 쥔 세션이 살아 있는 동안 `moved` 이고, 그 밖에는 앞과 같이 들어온다. 아이디 겹침은
이 프로세스의 표와 저장 허브의 이름 표(꺼져 있는 사람 포함)를 함께 본다. 두 창구는 본문을 읽기
앞에 사람과 빈도를 본다(`save` 본문 상한 `MAX_SAVE_BODY`). 저장 규칙의 정본은 `community_store` 머리
글이다.

거절 봉투는 창구 꼴(`error` · `message`)이고 상태는 `name_invalid` 400 · `name_taken` 409 · `full`
503 · `no_session` 410 · `moved` 409 · `off` 404 · `bad_request` 400 · `too_large` 413 · `reopen`
410 · `unread` 503 · `broken` 409 · `rate_limited` 429 다.
끄개는 `CAPA_COMMUNITY` 칸 하나다(`_switch` — 부를 때마다 읽음, 앞뒤 공백 · 대소문자 무시). 값 `off`
면 모두 끔 — 창구는 모두 404 `off`, 웹소켓은 받기 전에 닫고 열린 것은 틱이 1008 로 닫는다. 값
`village` 면 마을만 켬 — 허브가 아는 이름표(`hub_caps`)에서 `dm` · `play` 가 빠지고 봉투 말은 모두
까닭 `off` 로 답한다(저장은 그대로 선다). 칸이 없거나 그 밖의 값이면 모두 켬이다.

**사람.** 사람 열쇠는 허브만 안다 — 통합인증 켜짐은 문지기 신원(`identity_gate.gate_identity`,
http · 웹소켓 모두 처리기가 직접 — 신원 칸 미들웨어는 웹소켓을 보지 않는다), 꺼짐은 손님 기기 열쇠
(`community_rules.device_key`)다. 꺼짐은 문지기가 출처를 보지 않으므로 웹소켓 · 쓰기의 Origin 이
요청 Host(또는 공개 주소)와 같아야 한다. 열쇠는 해시로만 쥔다. 손님에게 가는 것은 세션마다 새
`peer`, 사람마다 프로세스 수명 동안 같은 무작위 `by`, 세션마다 농장 번호 `sid`, 확인한 아이디
`name` 과 presence 뿐이다. 농장 번호는 우편함 자리일 뿐이다(장면 열쇠는 `by`, 농장 · 집 저장은 손님
쪽 저장 열쇠) — 지금 들어와 있는 세션끼리 0~15 를 나누고 세션이 끝나면 풀린다. 들어올 때 그 사람이
앞서 받은 번호가 비어 있으면 그것, 아니면 가장 작은 빈 번호, 다 찼으면 -1 이다. 한 세션 동안은
번호가 그대로다(-1 인 사람은 다시 들어올 때 빈 번호를 받는다). 한 사람 한 세션 — 같은 사람이 다시
들어오면 앞 세션은 `moved`. 아이디는 프로세스 수명 동안 그 사람 몫으로 잡아 둔다. 고침 빈도 통 ·
새 말 통 · 봉투와 놀이의 통도 사람에게 두어 다시 들어오기로 새로 차지 않는다. 켜짐의 사람 열쇠는
정규화한 loginid 에서 셈해 대소문자만 다르게 와도 한 사람이다.

**남기지 않는 것.** 채팅 · 1:1 글 · 이름 · 사람 열쇠 · 차례표 · 게임 판은 로그 · 감사 · 통합인증
사건에 쓰지 않는다. 처리 못 한 오류는 종류 이름과 이 저장소 안 마지막 자리만 서버 로그에 적는다(오류
글은 손님 값을 품을 수 있다).
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import secrets
import time
import traceback
from collections import Counter, OrderedDict, deque
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Final, Literal
from urllib.parse import urlsplit

from starlette.requests import ClientDisconnect, Request
from starlette.responses import Response
from starlette.routing import BaseRoute, Route, WebSocketRoute
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from capa_simulation.api import community_store, identity_gate
from capa_simulation.api.community_relay import OUT_LIMIT, RELAY_CAPS, Desk, Relay, Tray
from capa_simulation.api.community_rooms import Player, Rooms
from capa_simulation.api.community_rules import (
    NAME_RESERVED,
    Bucket,
    SayGate,
    apply_patch,
    check_name,
    compact_json,
    device_key,
    name_fold,
    parse_json,
    patch_bucket,
    say_bucket,
)
from capa_simulation.api.community_store import (
    BROKEN,
    MAX_SAVE_BODY,
    RATE_LIMITED,
    REOPEN,
    UNREAD,
    Live,
    Shelf,
)
from capa_simulation.auth import runtime
from capa_simulation.auth.access import normalize_loginid
from capa_simulation.auth.config import SsoConfig, SsoMode
from capa_simulation.auth.gate import request_headers
from capa_simulation.auth.web import origin_allowed
from capa_simulation.io.village_saves import valid_ticket

_LOGGER = logging.getLogger(__name__)

# 기능 이름표(모듈 설명) — 허브가 아는 기능 이름. 기능을 짓는 단계가 그 이름을 더한다.
CAPS: Final[tuple[str, ...]] = ("delta", "dm", "play")
# 바뀐 칸(모듈 설명) — 기능 이름 · 이름표 없는 손님이 받는 presence 칸(12-14 판 게임의 열셋 — 얼린
# 목록, 다시 늘리지 않는다) · 세션마다 쥐는 지운 칸 표지 수 · 전부 다시 청함과 그 사이(사람마다).
DELTA: Final = "delta"
LEGACY_FIELDS: Final = frozenset(
    {"v", "sid", "lk", "sc", "x", "y", "d", "m", "fa", "ho", "sy", "em", "ac"}
)
GONE_KEEP: Final = 32
FULL_ASK: Final = "full"
FULL_GAP_SECONDS: Final = 10.0

# 끄개(모듈 설명) — 칸이 없으면 모두 켬, `off` 모두 끔, `village` 마을만 켬(1:1 · 놀이 끔).
COMMUNITY_SWITCH_ENV: Final = "CAPA_COMMUNITY"
SWITCH_OFF: Final = "off"
SWITCH_VILLAGE: Final = "village"

# 창구 앞머리(`api.app.API_PREFIX` 아래 — 시험이 맞댄다. 그 모듈은 머리에서 들이지 않는다).
BASE_PATH: Final = "/api/v1/community"
STATUS_PATH: Final = f"{BASE_PATH}/status"
JOIN_PATH: Final = f"{BASE_PATH}/join"
SYNC_PATH: Final = f"{BASE_PATH}/sync"
LEAVE_PATH: Final = f"{BASE_PATH}/leave"
OPEN_PATH: Final = f"{BASE_PATH}/open"
SAVE_PATH: Final = f"{BASE_PATH}/save"
SOCKET_PATH: Final = f"{BASE_PATH}/ws"
# 화면이 거듭 묻는 경로 — 「화면 응답」 부하 표본 밖(`start_check_view.UNTIMED_PATHS`). 저장 둘은
# 잦고(`save`) S3 를 기다려(`open`) 업무 화면의 값을 흐린다.
POLLED_PATHS: Final = frozenset({STATUS_PATH, SYNC_PATH, OPEN_PATH, SAVE_PATH})

# 세션 상한(웹소켓 + 폴링, 넘으면 `full`) — 모두가 10Hz 로 움직이는 최악에서도 같은
# 프로세스의 업무 창구 응답이 눈에 띄게 늘지 않는 선.
MAX_SESSIONS: Final = 60
# 농장 번호(우편함 자리) 수 — 지금 들어와 있는 세션끼리 나눈다. 부를 때마다 모듈 이름을 읽는다.
FARM_SLOTS: Final = 16
NO_FARM: Final = -1
TICK_SECONDS: Final = 0.1
JOIN_WAIT_SECONDS: Final = 5.0
POLL_EXPIRY_SECONDS: Final = 15.0
MAX_FRAME_BYTES: Final = 8192
MAX_BODY_BYTES: Final = 8192
# 느린 손님 — 보내지 못하고 쌓인 말이 이만큼이면(틱 2초어치) 그 연결을 끊는다.
OUTBOX_LIMIT: Final = 20
# 받기 전 연결까지 센 열린 웹소켓 상한 — 넘으면 받기 전에 닫는다.
SOCKET_LIMIT: Final = MAX_SESSIONS + 40
# 한 사람(통합인증 켜짐 — 손잡기 때 사람 열쇠를 안다)이 함께 쥘 수 있는 열린 웹소켓 — 창 둘 · 다시
# 붙는 사이 겹침을 넉넉히 두고, 한 사람이 받기 전 상한을 다 쥐지 못하게.
PERSON_SOCKET_LIMIT: Final = 4
# 들어온 웹소켓이 아무 말 없이 있을 수 있는 시간 — 손님은 20초마다 ping 을 보낸다(숨은 탭의 타이머가
# 1분 남짓으로 늦춰져도 끊지 않게 넉넉히). 넘으면 닫는다 — 신원 재확인(손님 말마다)이 늘 돌게.
SILENT_SECONDS: Final = 90.0
LEFT_KEEP_SECONDS: Final = 60.0
LEFT_KEEP_MAX: Final = 4096
MOVED_KEEP_SECONDS: Final = 60.0
MOVED_KEEP_MAX: Final = 512
PERSON_LIMIT: Final = 4096

CLOSE_NORMAL: Final = 1000
CLOSE_POLICY: Final = 1008
CLOSE_REFUSED: Final = 4001
CLOSE_MOVED: Final = 4002
CLOSE_FAILED: Final = 1011
CLOSE_TOO_BIG: Final = 1009
# 셈에서 갈래로 세는 닫힘 코드(재기 셈 `snapshot`) — 그 밖은 「기타」.
COUNTED_CLOSES: Final = (1000, 1001, 1006, 1008, 1011, 1012, 4001, 4002)

NAME_INVALID: Final = "name_invalid"
NAME_TAKEN: Final = "name_taken"
FULL: Final = "full"
OFF: Final = "off"
NO_SESSION: Final = "no_session"
MOVED: Final = "moved"
BAD_REQUEST: Final = "bad_request"
TOO_LARGE: Final = "too_large"
METHOD_REFUSED: Final = "method_not_allowed"
CROSS_ORIGIN: Final = "cross_origin"
LOGIN_REQUIRED: Final = "login_required"
UNAVAILABLE: Final = "sso_unavailable"
FAILED: Final = "failed"

MESSAGES: Final[Mapping[str, str]] = {
    NAME_INVALID: "아이디는 2~12자 한글 · 영문 · 숫자 · _ · - 로 지어 주세요",
    NAME_RESERVED: "이 아이디는 쓸 수 없어요",
    NAME_TAKEN: "다른 사람이 쓰고 있는 아이디예요",
    FULL: "마을이 꽉 찼어요",
    OFF: "커뮤니티가 꺼져 있어요",
    NO_SESSION: "마을에 다시 들어와 주세요",
    MOVED: "다른 창에서 들어왔어요",
    BAD_REQUEST: "요청 꼴이 맞지 않아요",
    TOO_LARGE: "요청이 너무 커요",
    METHOD_REFUSED: "이 주소는 그 방법으로 부르지 않아요",
    CROSS_ORIGIN: "이 앱 화면에서 보낸 요청이 아니라 받지 않았어요",
    LOGIN_REQUIRED: "다시 로그인해야 합니다",
    UNAVAILABLE: "통합인증 설정이 끝나지 않았어요",
    REOPEN: "저장을 다시 열어 주세요",
    UNREAD: "저장된 판을 아직 읽지 못했어요",
    BROKEN: "저장된 판의 꼴이 맞지 않아요",
    RATE_LIMITED: "요청이 너무 잦아요",
    FAILED: "커뮤니티 창구가 처리하지 못했어요",
}
STATUSES: Final[Mapping[str, int]] = {
    NAME_INVALID: 400,
    NAME_TAKEN: 409,
    FULL: 503,
    OFF: 404,
    NO_SESSION: 410,
    MOVED: 409,
    BAD_REQUEST: 400,
    TOO_LARGE: 413,
    METHOD_REFUSED: 405,
    CROSS_ORIGIN: 403,
    LOGIN_REQUIRED: 401,
    UNAVAILABLE: 503,
    REOPEN: 410,
    UNREAD: 503,
    BROKEN: 409,
    RATE_LIMITED: 429,
    FAILED: 500,
}
_PONG: Final = '{"t":"pong"}'
_MOVED_SAY: Final = '{"t":"moved"}'

Clock = Callable[[], float]
Sleep = Callable[[float], Awaitable[None]]
Reply = tuple[int, str]


def _switch() -> str:
    """끄개 칸의 값(모듈 설명) — 부를 때마다 환경을 읽는다."""
    return os.environ.get(COMMUNITY_SWITCH_ENV, "").strip().lower()


def community_enabled() -> bool:
    """마을이 켜졌나."""
    return _switch() != SWITCH_OFF


def relay_enabled() -> bool:
    """봉투(1:1 · 놀이)가 켜졌나 — 마을이 꺼졌거나 마을만 켜면 거짓."""
    return _switch() not in (SWITCH_OFF, SWITCH_VILLAGE)


def hub_caps() -> tuple[str, ...]:
    """지금 허브가 아는 기능 이름 — 봉투가 꺼지면 그 기능을 뺀다."""
    return CAPS if relay_enabled() else tuple(cap for cap in CAPS if cap not in RELAY_CAPS)


def _nothing() -> None:
    return None


def _caps_of(raw: object) -> tuple[str, ...] | None:
    """손님이 낸 이름표 — 목록이 아니면 이름표 없는 손님(None), 목록이면 허브가 아는 것만
    허브 차례로."""
    if not isinstance(raw, list):
        return None
    named = {item for item in raw if isinstance(item, str)}
    return tuple(cap for cap in hub_caps() if cap in named)


# 게임 파일 이름(판 표지 — 모듈 설명). 부를 때마다 읽는다.
_BUILD: str | None = None


def use_build(name: str | None) -> None:
    """이름표 손님의 welcome · join 답에 실을 게임 파일 이름을 둔다(`host.build_host` 가 한 번)."""
    global _BUILD
    _BUILD = name


def build_name() -> str | None:
    """지금 둔 게임 파일 이름(없으면 None — 개발 · 결과물 이름표 없음)."""
    return _BUILD


_MISSING: Final = object()


def _changed_keys(
    before: Mapping[str, Any], after: Mapping[str, Any], patch: Mapping[str, Any]
) -> list[str]:
    """고침이 실제로 바꾼 칸(지운 칸 포함) — 고침에 든 칸만 본다. 값은 JSON 글로 견준다(1 과 true 를
    가른다)."""
    changed: list[str] = []
    for key in patch:
        old, new = before.get(key, _MISSING), after.get(key, _MISSING)
        if old is _MISSING and new is _MISSING:
            continue
        if old is _MISSING or new is _MISSING or compact_json(old) != compact_json(new):
            changed.append(key)
    return changed


def _person_key(kind: str, raw: str) -> str:
    """사람 열쇠 — 갈래(`id` · `dev`) + 해시(원값을 쥐지 않는다)."""
    if kind == "id" and normalize_loginid(raw) is not None:
        return community_store.person_key(raw)
    return f"{kind}:{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:32]}"


def _data(text: str) -> str:
    return '{"data":' + text + ',"alerts":[],"versions":{}}'


def _ok(text: str) -> Reply:
    return 200, _data(text)


def _no(code: str, message_key: str | None = None) -> Reply:
    body: dict[str, Any] = {
        "data": None,
        "alerts": [],
        "versions": {},
        "error": code,
        "message": MESSAGES[message_key or code],
    }
    return STATUSES[code], compact_json(body)


def _log_failure(where: str, error: BaseException) -> None:
    """처리 못 한 오류 — 종류 이름과 이 저장소 안 마지막 자리만(오류 글 · 값은 적지 않는다)."""
    frames = [
        frame
        for frame in traceback.extract_tb(error.__traceback__)
        if "capa_simulation" in frame.filename
    ]
    spot = f"{os.path.basename(frames[-1].filename)}:{frames[-1].lineno}" if frames else "?"
    _LOGGER.error("커뮤니티 %s 오류 — %s @ %s", where, type(error).__name__, spot)


# --------------------------------------------------------------------------- 마을
@dataclass(eq=False)
class _Person:
    """사람 하나 — 고침 빈도 통 · 새 말 통은 사람에게 둔다(새 세션이 서도 통은 이어진다). `farm` 은
    마지막으로 받은 농장 번호다(다시 들어올 때 비어 있으면 그 번호를 먼저 준다 — 다른 화면 탭에
    다녀와도 우편함이 그대로)."""

    key: str
    by: str
    farm: int = NO_FARM
    name: str | None = None
    session: _Session | None = None
    patches: Bucket = field(default_factory=patch_bucket)
    say_tokens: Bucket = field(default_factory=say_bucket)
    # 전부 다시 청함을 마지막으로 받은 때(모듈 설명 바뀐 칸).
    full_at: float = float("-inf")
    # 봉투의 사람 몫(통 · 막은 목록 · 받지 않기) — `community_relay` 가 세우고 걷는다.
    desk: Desk | None = None
    # 놀이의 사람 몫(통 · 앉은 판 · 청하기 · 보상 기록) — `community_rooms` 가 세우고 걷는다.
    player: Player | None = None


@dataclass(eq=False)
class _Session:
    peer: str
    person: _Person
    kind: Literal["ws", "poll"]
    started: float
    seen: float
    sid: int = NO_FARM
    joined_v: int = 0
    changed_v: int = 0
    token: str | None = None
    # 들어올 때 실은 저장 차례표(모듈 설명 저장) — 싣지 않은 손님은 None.
    turn: str | None = None
    presence: dict[str, Any] = field(default_factory=dict)
    says: SayGate = field(default_factory=SayGate)
    # 낸 이름표(허브가 아는 것만) — None 이면 이름표 없는 손님(모듈 설명 기능 이름표).
    caps: tuple[str, ...] | None = None
    cached: str | None = None
    cached_cp: str | None = None
    # 칸마다 마지막으로 바뀐 차례(지운 칸 포함 — 바뀐 차례 순) · 걷은 지운 칸 표지의 가장 큰 차례 ·
    # 열셋(`LEGACY_FIELDS`) 안 칸이 마지막으로 바뀐 차례.
    marks: dict[str, int] = field(default_factory=dict)
    cut_v: int = 0
    legacy_v: int = 0
    # 봉투의 세션 몫(받은 줄 · 받음 확인 · 가장 큰 번호).
    tray: Tray = field(default_factory=Tray)

    def knows(self, cap: str) -> bool:
        """이 세션 화면이 그 기능을 아는가."""
        return self.caps is not None and cap in self.caps

    def mark(self, keys: list[str], v: int) -> None:
        """바뀐 칸을 그 차례로 찍고, 지운 칸 표지는 `GONE_KEEP` 개만 남긴다(오래된 것부터 걷음)."""
        for key in keys:
            self.marks.pop(key, None)
            self.marks[key] = v
            if key in LEGACY_FIELDS:
                self.legacy_v = v
        gone = [key for key in self.marks if key not in self.presence]
        for key in gone[: max(0, len(gone) - GONE_KEEP)]:
            self.cut_v = max(self.cut_v, self.marks.pop(key))

    def whole_since(self, since: int) -> bool:
        """since 뒤를 바뀐 칸만으로는 맞출 수 없나(걷은 지운 칸 표지) — 그러면 전부로 낸다."""
        return since < self.cut_v

    def legacy_since(self, since: int) -> bool:
        """since 뒤 열셋 안 칸이 바뀌었나 — 이름표 없는 손님에게 고침을 보낼 까닭."""
        return self.legacy_v > since

    def delta_json(self, since: int) -> str:
        """바뀐 칸 원소 — since 뒤 바뀐 칸만(지운 칸은 null)."""
        changed = {key: self.presence.get(key) for key, v in self.marks.items() if v > since}
        return f'{{"peer":"{self.peer}","presence":{compact_json(changed)}}}'

    def peer_json(self, labeled: bool = False) -> str:
        """Peer 글 — `labeled` 면 이름표 손님에게 가는 꼴(`sid` 뒤 `cp`)."""
        if labeled:
            if self.cached_cp is None:
                self.cached_cp = compact_json(self._peer(list(self.caps or ())))
            return self.cached_cp
        if self.cached is None:
            self.cached = compact_json(self._peer(None))
        return self.cached

    def _peer(self, cp: list[str] | None) -> dict[str, Any]:
        peer: dict[str, Any] = {
            "peer": self.peer,
            "by": self.person.by,
            "name": self.person.name,
            "sid": self.sid,
        }
        if cp is not None:
            peer["cp"] = cp
            peer["presence"] = self.presence
        else:
            peer["presence"] = {k: v for k, v in self.presence.items() if k in LEGACY_FIELDS}
        return peer


@dataclass(frozen=True)
class _Left:
    v: int
    at: float
    peer: str
    text: str


@dataclass(frozen=True)
class _Refusal:
    code: str
    message_key: str | None = None


class _Socket:
    """웹소켓 한 연결의 허브 쪽 몫 — 보낼 말 줄 · 닫을 코드. 처리기가 깨우기(`wake`) · 끊기
    (`abort`)를 꽂는다(그 처리기의 이벤트 루프 안에서만 산다)."""

    def __init__(self, person: str | None, opened: float) -> None:
        self.person = person
        self.opened = opened
        self.heard = opened
        self.session: _Session | None = None
        self.outbox: deque[str] = deque()
        self.seen_v = 0
        self.close_code: int | None = None
        self.slow = False
        self.wake: Callable[[], None] = _nothing
        self.abort: Callable[[], object] = _nothing

    @property
    def open(self) -> bool:
        return self.close_code is None and not self.slow

    def offer(self, text: str) -> None:
        """말 하나를 줄에 — 줄이 넘치면(느린 손님) 그 연결을 끊는다."""
        if not self.open:
            return
        if len(self.outbox) >= OUTBOX_LIMIT:
            self.slow = True
            self.outbox.clear()
            self.abort()
            return
        self.outbox.append(text)
        self.wake()

    def finish(self, code: int, last: str | None = None) -> None:
        """(마지막 말 하나를 보낸 뒤) 그 코드로 닫는다."""
        if not self.open:
            return
        if last is not None:
            self.outbox.append(last)
        self.close_code = code
        self.wake()


@dataclass
class _Tally:
    peak: int = 0
    full: int = 0
    fellback: int = 0
    slow: int = 0
    expired: int = 0
    dropped: int = 0
    says_dropped: int = 0
    overflow: int = 0
    longest: float = 0.0
    closes: Counter[int] = field(default_factory=Counter)


@dataclass
class _Parts:
    joined: list[_Session]
    updated: list[_Session]
    left: list[_Left]
    # 바닥 아래(또는 앞선) 차례라 `joined` 가 전체 목록이고 떠난 사람은 실리지 않았나
    reset: bool


class Hub:
    """마을 하나(모듈 설명). 메서드는 동기이고 시계는 `clock` 이다 — 틱 작업만 asyncio."""

    def __init__(
        self,
        *,
        clock: Clock = time.monotonic,
        sleep: Sleep = asyncio.sleep,
        autotick: bool = True,
    ) -> None:
        self._clock = clock
        self._sleep = sleep
        self.autotick = autotick
        self.instance = secrets.token_hex(8)
        self.v = 0
        self._tick_v = 0
        self._floor = 0
        self._persons: OrderedDict[str, _Person] = OrderedDict()
        self._names: dict[str, str] = {}
        self._sessions: dict[str, _Session] = {}
        self._tokens: dict[str, _Session] = {}
        self._moved: OrderedDict[str, float] = OrderedDict()
        self._left: deque[_Left] = deque()
        self._sockets: set[_Socket] = set()
        self._ticker: asyncio.Task[None] | None = None
        self.tally = _Tally()
        self.relay = Relay(
            persons=self._persons,
            names=self._names,
            sessions=self._sessions,
            enabled=relay_enabled,
            failed=_log_failure,
        )
        self.rooms = Rooms(self.relay, enabled=relay_enabled, failed=_log_failure)
        self.shelf = Shelf(
            clock=clock,
            sleep=sleep,
            wall=community_store.utc_now,
            place=community_store.s3_place,
            live=self.live_turn,
            send_off=self.send_off,
            autostep=autotick,
        )

    def now(self) -> float:
        return self._clock()

    # ----------------------------------------------------------------- 사람 · 세션
    def _person(self, key: str, now: float) -> _Person:
        person = self._persons.get(key)
        if person is not None:
            self._persons.move_to_end(key)
            return person
        if len(self._persons) >= PERSON_LIMIT:
            self._evict(now)
        person = _Person(key=key, by=secrets.token_hex(6))
        self._persons[key] = person
        self.relay.meet(person)
        return person

    def _evict(self, now: float) -> None:
        for key, person in self._persons.items():
            if person.session is None:
                del self._persons[key]
                if person.name is not None:
                    self._names.pop(name_fold(person.name), None)
                self.rooms.forget(person, now)
                self.relay.forget(person)
                return

    def live_turn(self, key: str) -> Live:
        """그 사람의 지금 세션과 그것이 실은 차례표 — 끊긴 지 만료만큼 지난 폴링은 없는 것이다(틱이
        돌지 않는 마을에서도)."""
        person = self._persons.get(key)
        session = person.session if person is not None else None
        if session is None or self._expired(session, self.now()):
            return Live(False, None)
        return Live(True, session.turn)

    def send_off(self, key: str) -> None:
        """그 사람의 지금 세션을 `moved` 로 끝낸다."""
        person = self._persons.get(key)
        if person is not None and person.session is not None:
            self._replace(person.session, self.now())

    @staticmethod
    def _expired(session: _Session, now: float) -> bool:
        return session.kind == "poll" and now - session.seen > POLL_EXPIRY_SECONDS

    def _farm_for(self, person: _Person) -> int:
        """지금 세션이 쥐지 않은 농장 번호 — 앞서 받은 번호가 비었으면 그것, 아니면 가장 작은 것."""
        taken = {session.sid for session in self._sessions.values()}
        if 0 <= person.farm < FARM_SLOTS and person.farm not in taken:
            return person.farm
        return next((number for number in range(FARM_SLOTS) if number not in taken), NO_FARM)

    def _join(
        self, key: str, kind: Literal["ws", "poll"], hello: Mapping[str, Any], now: float
    ) -> _Session | _Refusal:
        """들어옴 하나 — `hello` 는 손님이 보낸 join 칸들이다(웹소켓 첫 말 · 폴링 본문)."""
        turn = hello.get("turn")
        barred = self.shelf.may_join(key, turn)
        if barred is not None:
            return _Refusal(barred)
        checked = check_name(hello.get("name"))
        if checked.name is None:
            reserved = checked.problem == NAME_RESERVED
            return _Refusal(NAME_INVALID, NAME_RESERVED if reserved else None)
        fold = name_fold(checked.name)
        holder = self._names.get(fold)
        if (holder is not None and holder != key) or self.shelf.name_taken(key, fold):
            return _Refusal(NAME_TAKEN)
        known = self._persons.get(key)
        live = known.session if known is not None else None
        if len(self._sessions) - (1 if live is not None else 0) >= MAX_SESSIONS:
            self.tally.full += 1
            return _Refusal(FULL)
        person = self._person(key, now)
        if live is not None:
            self._replace(live, now)
        if person.name is not None and name_fold(person.name) != fold:
            self._names.pop(name_fold(person.name), None)
        person.name = checked.name
        self._names[fold] = key
        if hello.get("fellback") is True:
            self.tally.fellback += 1
        sid = self._farm_for(person)
        if sid != NO_FARM:
            person.farm = sid
        session = _Session(
            peer=secrets.token_hex(8),
            person=person,
            kind=kind,
            started=now,
            seen=now,
            sid=sid,
            says=SayGate(bucket=person.say_tokens),
            caps=_caps_of(hello.get("caps")),
        )
        self.v += 1
        session.joined_v = session.changed_v = self.v
        person.session = session
        self._sessions[session.peer] = session
        self.tally.peak = max(self.tally.peak, len(self._sessions))
        if isinstance(turn, str):
            session.turn = turn
            self.shelf.joined(key, turn, checked.name)
        self.relay.enter(session, hello.get("blk"), hello.get("off"))
        self.rooms.enter(session, now)
        return session

    def _replace(self, old: _Session, now: float) -> None:
        """같은 사람의 앞 세션을 `moved` 로 끝낸다."""
        if old.kind == "ws":
            for sock in self._sockets:
                if sock.session is old:
                    sock.finish(CLOSE_MOVED, _MOVED_SAY)
        elif old.token is not None:
            self._moved[old.token] = now + MOVED_KEEP_SECONDS
            while len(self._moved) > MOVED_KEEP_MAX:
                self._moved.popitem(last=False)
        self._remove(old, now)

    def _remove(self, session: _Session, now: float) -> None:
        if self._sessions.get(session.peer) is not session:
            return
        del self._sessions[session.peer]
        if session.token is not None:
            self._tokens.pop(session.token, None)
        person = session.person
        if person.session is session:
            person.session = None
            self.relay.leave(session)
            self.rooms.leave(session, now)
        self.v += 1
        gone = {"peer": session.peer, "by": person.by, "name": person.name, "sid": session.sid}
        self._left.append(_Left(self.v, now, session.peer, compact_json({**gone, "presence": {}})))

    def _patch(self, session: _Session, patch: object, now: float) -> None:
        if not session.person.patches.take(now):
            self.tally.dropped += 1
            return
        result = apply_patch(session.presence, patch, sid=session.sid, says=session.says, now=now)
        self.tally.says_dropped += result.says_dropped
        if result.presence is None:
            self.tally.dropped += 1
            return
        if not result.changed or not isinstance(patch, dict):
            return
        before = session.presence
        session.presence = result.presence
        session.cached = session.cached_cp = None
        self.v += 1
        session.changed_v = self.v
        session.mark(_changed_keys(before, result.presence, patch), self.v)

    def _sweep(self, now: float) -> None:
        """폴링 만료 · 첫 말 기다림 · 말 없는 웹소켓 · 옛 표지 걷기 · 놀이의 시간."""
        for session in list(self._sessions.values()):
            if self._expired(session, now):
                self._remove(session, now)
                self.tally.expired += 1
        for sock in self._sockets:
            if not sock.open:
                continue
            if sock.session is None and now - sock.opened > JOIN_WAIT_SECONDS:
                sock.finish(CLOSE_NORMAL)
            elif sock.session is not None and now - sock.heard > SILENT_SECONDS:
                sock.finish(CLOSE_POLICY)
        while self._moved and next(iter(self._moved.values())) < now:
            self._moved.popitem(last=False)
        while self._left and (
            now - self._left[0].at > LEFT_KEEP_SECONDS or len(self._left) > LEFT_KEEP_MAX
        ):
            self._floor = self._left.popleft().v
        self.relay.sweep(now)
        self.rooms.sweep(now)

    # ----------------------------------------------------------------- 차이
    def _parts(self, since: int) -> _Parts:
        if since < self._floor or since > self.v:
            return _Parts(list(self._sessions.values()), [], [], True)
        joined: list[_Session] = []
        updated: list[_Session] = []
        for session in self._sessions.values():
            if session.joined_v > since:
                joined.append(session)
            elif session.changed_v > since:
                updated.append(session)
        left = [item for item in self._left if item.v > since]
        return _Parts(joined, updated, left, False)

    @staticmethod
    def _lists(parts: _Parts, me: _Session, since: int) -> tuple[str, str, str]:
        """바뀐 칸을 모르는 손님 몫 글 셋 — Peer 꼴은 이름표 손님인지로 가르고, 이름표 없는
        손님은 열셋 안 칸이 바뀐 사람만 고침으로 받는다(떠남 글은 같다)."""
        labeled = me.caps is not None
        joined = ",".join(s.peer_json(labeled) for s in parts.joined if s is not me)
        updated = ",".join(
            s.peer_json(labeled)
            for s in parts.updated
            if s is not me and (labeled or s.legacy_since(since))
        )
        left = ",".join(item.text for item in parts.left if item.peer != me.peer)
        return joined, updated, left

    @staticmethod
    def _delta_lists(parts: _Parts, since: int, skip: _Session | None) -> tuple[str, str, str]:
        """바뀐 칸 손님 몫 글 셋 — 새로 온 사람 · 걷은 표지보다 옛 since 는 전부(이름표 꼴),
        그 밖은 since 뒤 바뀐 칸만. `skip` 이 None 이면 모두 싣는다(틱이 같은 seen_v 소켓에
        함께 보낸다)."""
        whole = [s for s in parts.joined if s is not skip]
        changed: list[str] = []
        for s in parts.updated:
            if s is skip:
                continue
            if s.whole_since(since):
                whole.append(s)
            else:
                changed.append(s.delta_json(since))
        left = ",".join(item.text for item in parts.left if skip is None or item.peer != skip.peer)
        return ",".join(s.peer_json(True) for s in whole), ",".join(changed), left

    def _peers_say(self, lists: tuple[str, str, str], tail: str = "") -> str | None:
        """틱 묶음 말 — 실을 것이 없으면 None."""
        joined, updated, left = lists
        if not (joined or updated or left):
            return None
        return (
            f'{{"t":"peers","v":{self.v},"joined":[{joined}],'
            f'"updated":[{updated}],"left":[{left}]{tail}}}'
        )

    @staticmethod
    def _whole_tail(parts: _Parts) -> str:
        """바뀐 칸 손님 몫 끝 칸 — `joined` 가 전체 목록일 때만 `whole`."""
        return ',"whole":true' if parts.reset else ""

    def _others(self, me: _Session) -> str:
        labeled = me.caps is not None
        return ",".join(s.peer_json(labeled) for s in self._sessions.values() if s is not me)

    @staticmethod
    def _hello_tail(me: _Session) -> str:
        """welcome · join 답 끝 칸 — 이름표 손님만 `caps` · `build` 를 더 받는다."""
        if me.caps is None:
            return ""
        return f',"caps":{compact_json(list(hub_caps()))},"build":{compact_json(build_name())}'

    # ----------------------------------------------------------------- 틱
    def tick(self) -> None:
        """틱 한 번 — 만료를 걷고 웹소켓마다 바뀐 것과 봉투의 `in` 을 한 말로 묶어 보낸다(없으면 안
        보냄). 바뀐 칸 소켓은 같은 seen_v 끼리 한 글을 함께 쓰고, `in` 은 소켓마다 그 끝에
        붙인다."""
        now = self.now()
        if not community_enabled():
            self._shut(CLOSE_POLICY)
            return
        self._sweep(now)
        if self.v == self._tick_v and not self.relay.waiting():
            return
        cache: dict[int, _Parts] = {}
        shared: dict[int, str | None] = {}
        for sock in list(self._sockets):
            me = sock.session
            if me is None or not sock.open:
                continue
            say = None if sock.seen_v >= self.v else self._tick_say(me, sock.seen_v, cache, shared)
            sock.seen_v = self.v
            say = self._with_mail(say, self.relay.drain(me, now))
            if say is not None:
                sock.offer(say)
        self._tick_v = self.v

    def _tick_say(
        self, me: _Session, since: int, cache: dict[int, _Parts], shared: dict[int, str | None]
    ) -> str | None:
        """그 소켓 몫의 사람 바뀜 글 — 사람 목록과 바뀐 칸 글은 같은 since 끼리 나눠 쥔다."""
        parts = cache.get(since)
        if parts is None:
            parts = cache[since] = self._parts(since)
        if not me.knows(DELTA):
            return self._peers_say(self._lists(parts, me, since))
        if since not in shared:
            lists = self._delta_lists(parts, since, None)
            shared[since] = self._peers_say(lists, self._whole_tail(parts))
        return shared[since]

    def _with_mail(self, say: str | None, mail: str) -> str | None:
        """틱 묶음 끝에 `in` 을 붙인 글 — 사람 바뀜이 없으면 `in` 만 실은 틀, 줄도 없으면 그대로."""
        if not mail:
            return say
        head = f'{{"t":"peers","v":{self.v}' if say is None else say[:-1]
        return f'{head},"in":[{mail}]}}'

    def _shut(self, code: int) -> None:
        self.rooms.close()
        for sock in self._sockets:
            sock.finish(code)
        for session in list(self._sessions.values()):
            self._remove(session, self.now())

    def ensure_ticker(self) -> None:
        """틱 작업을 세운다(이미 이 루프에서 돌면 그대로) — `autotick` 이 거짓이면 세우지 않는다."""
        if not self.autotick:
            return
        loop = asyncio.get_running_loop()
        task = self._ticker
        if task is not None and not task.done() and task.get_loop() is loop:
            return
        self._ticker = loop.create_task(self._run_ticks())

    async def _run_ticks(self) -> None:
        while self._sockets:
            await self._sleep(TICK_SECONDS)
            try:
                self.tick()
            except Exception as error:  # noqa: BLE001 — 틱 하나가 넘어져도 마을은 선다
                _log_failure("틱", error)

    # ----------------------------------------------------------------- 웹소켓
    def open_socket(self, person: str | None) -> _Socket | None:
        """받기 전 연결 하나 — 열린 것이 상한이거나 그 사람이 쥔 것이 사람 상한이면 None(받기 전에
        닫는다)."""
        held = 0
        if person is not None:
            held = sum(1 for sock in self._sockets if sock.person == person and sock.open)
        if len(self._sockets) >= SOCKET_LIMIT or held >= PERSON_SOCKET_LIMIT:
            self.tally.overflow += 1
            return None
        sock = _Socket(person, self.now())
        self._sockets.add(sock)
        return sock

    def socket_message(self, sock: _Socket, text: str) -> None:
        """손님이 보낸 말 하나."""
        if not sock.open:
            return
        now = self.now()
        sock.heard = now
        if len(text) > MAX_FRAME_BYTES or len(text.encode("utf-8", "replace")) > MAX_FRAME_BYTES:
            # 손님 게임은 이 크기를 넘지 않는다 — 넘는 틀은 그 연결을 닫는다(다시 붙어야 또 보낸다).
            self.tally.dropped += 1
            sock.finish(CLOSE_TOO_BIG)
            return
        try:
            message = parse_json(text)
        except (ValueError, RecursionError):
            message = None
        if not isinstance(message, dict):
            if sock.session is None:
                self._refuse(sock, _Refusal(BAD_REQUEST))
            else:
                self.tally.dropped += 1
            return
        kind = message.get("t")
        session = sock.session
        if session is None:
            if kind == "join":
                self._socket_join(sock, message, now)
            else:
                self._refuse(sock, _Refusal(BAD_REQUEST))
            return
        if kind == "p":
            self._patch(session, message.get("patch"), now)
        elif kind == "ping":
            sock.offer(_PONG)
        elif kind == "x" and message.get("k") == FULL_ASK:
            self._ask_full(sock, session, now)
        elif kind != "x" or not self.relay.take(session, message, now):
            self.tally.dropped += 1

    def _ask_full(self, sock: _Socket, session: _Session, now: float) -> None:
        """전부 다시 청함(모듈 설명 바뀐 칸) — 그 소켓을 차례 0 부터 보게 하고 다음 틱이 조용한
        마을에서도 돌게 한다. 사람마다 `FULL_GAP_SECONDS` 에 한 번."""
        person = session.person
        if now - person.full_at < FULL_GAP_SECONDS:
            self.tally.dropped += 1
            return
        person.full_at = now
        sock.seen_v = 0
        self._tick_v = -1

    def _refuse(self, sock: _Socket, refusal: _Refusal) -> None:
        say = {
            "t": "refuse",
            "code": refusal.code,
            "message": MESSAGES[refusal.message_key or refusal.code],
        }
        sock.finish(CLOSE_REFUSED, compact_json(say))

    def _socket_join(self, sock: _Socket, message: Mapping[str, Any], now: float) -> None:
        key = sock.person
        if key is None:
            device = device_key(message.get("key"))
            if device is None:
                self._refuse(sock, _Refusal(BAD_REQUEST))
                return
            key = _person_key("dev", device)
        self._sweep(now)
        if not sock.open:
            return
        result = self._join(key, "ws", message, now)
        if isinstance(result, _Refusal):
            self._refuse(sock, result)
            return
        sock.session = result
        sock.seen_v = self.v
        me = result.peer_json(result.caps is not None)
        sock.offer(
            f'{{"t":"welcome","instance":"{self.instance}","me":{me},'
            f'"v":{self.v},"peers":[{self._others(result)}]{self._hello_tail(result)}}}'
        )

    def socket_closed(self, sock: _Socket, code: int | None) -> None:
        """연결 끝 — 셈을 적고 그 세션을 내보낸다(`left`)."""
        if sock not in self._sockets:
            return
        self._sockets.discard(sock)
        now = self.now()
        if sock.slow:
            self.tally.slow += 1
        else:
            closed = sock.close_code if sock.close_code is not None else code
            self.tally.closes[closed if closed is not None else 1006] += 1
        if sock.session is not None:
            self.tally.longest = max(self.tally.longest, now - sock.opened)
            self._remove(sock.session, now)

    # ----------------------------------------------------------------- 폴링
    def status(self) -> str:
        self._sweep(self.now())
        online = len(self._sessions)
        return compact_json(
            {
                "enabled": True,
                "online": online,
                "full": online >= MAX_SESSIONS,
                "instance": self.instance,
            }
        )

    def join_poll(self, key: str, body: Mapping[str, Any]) -> Reply:
        now = self.now()
        self._sweep(now)
        result = self._join(key, "poll", body, now)
        if isinstance(result, _Refusal):
            return _no(result.code, result.message_key)
        token = secrets.token_urlsafe(24)
        result.token = token
        self._tokens[token] = result
        me = result.peer_json(result.caps is not None)
        return _ok(
            f'{{"session":"{token}","instance":"{self.instance}","me":{me},'
            f'"v":{self.v},"peers":[{self._others(result)}]{self._hello_tail(result)}}}'
        )

    def _poll_session(self, key: str | None, token: object) -> _Session | _Refusal:
        if not isinstance(token, str):
            return _Refusal(NO_SESSION)
        session = self._tokens.get(token)
        if session is None:
            return _Refusal(MOVED if token in self._moved else NO_SESSION)
        if key is not None and session.person.key != key:
            return _Refusal(NO_SESSION)
        return session

    def sync(self, key: str | None, body: Mapping[str, Any]) -> Reply:
        now = self.now()
        self._sweep(now)
        session = self._poll_session(key, body.get("session"))
        if isinstance(session, _Refusal):
            return _no(session.code)
        session.seen = now
        if body.get("patch") is not None:
            self._patch(session, body.get("patch"), now)
        self._take_out(session, body.get("out"), now)
        raw = body.get("since")
        since = raw if isinstance(raw, int) and not isinstance(raw, bool) else -1
        parts = self._parts(since)
        tail = ""
        if session.knows(DELTA):
            joined, updated, left = self._delta_lists(parts, since, session)
            tail = self._whole_tail(parts)
        else:
            joined, updated, left = self._lists(parts, session, since)
        mail = self.relay.drain(session, now)
        if mail:
            tail += f',"in":[{mail}]'
        return _ok(
            f'{{"instance":"{self.instance}","v":{self.v},"joined":[{joined}],'
            f'"updated":[{updated}],"left":[{left}]{tail}}}'
        )

    def _take_out(self, session: _Session, out: object, now: float) -> None:
        """폴링이 실어 보낸 봉투 말들 — 앞에서 `OUT_LIMIT` 개까지."""
        if not isinstance(out, list):
            return
        taken = sum(self.relay.take(session, item, now) for item in out[:OUT_LIMIT])
        self.tally.dropped += len(out) - taken

    def leave(self, key: str | None, body: Mapping[str, Any]) -> Reply:
        now = self.now()
        session = self._poll_session(key, body.get("session"))
        if isinstance(session, _Session):
            self._remove(session, now)
        token = body.get("session")
        if isinstance(token, str):
            self._moved.pop(token, None)
        return _ok("{}")

    # ----------------------------------------------------------------- 셈
    def snapshot(self) -> dict[str, Any]:
        """재기 셈 — 낱말 · 수 · 초만(이름 · 주소 · 사람 열쇠 없음)."""
        # 다른 스레드(동기 처리기)에서 불려도 되게 살아 있는 표는 먼저 떠 둔다.
        now = self.now()
        sessions = list(self._sessions.values())
        sockets = list(self._sockets)
        tallied = dict(self.tally.closes)
        ws = sum(1 for s in sessions if s.kind == "ws")
        living = [now - sock.opened for sock in sockets if sock.session is not None]
        closes = {str(code): tallied.get(code, 0) for code in COUNTED_CLOSES}
        other = sum(n for code, n in tallied.items() if code not in COUNTED_CLOSES)
        return {
            "enabled": community_enabled(),
            "ws": ws,
            "poll": len(sessions) - ws,
            "peak": self.tally.peak,
            "full": self.tally.full,
            "fellback": self.tally.fellback,
            "closes": closes,
            "other_closes": other,
            "slow": self.tally.slow,
            "expired": self.tally.expired,
            "dropped": self.tally.dropped,
            "says_dropped": self.tally.says_dropped,
            "overflow": self.tally.overflow,
            "longest_ws_seconds": int(max([self.tally.longest, *living])),
            **self.relay.snapshot(),
            **self.rooms.snapshot(),
            "store": self.shelf.snapshot(),
        }


_HUB: Hub = Hub()


def current() -> Hub:
    """이 프로세스의 마을."""
    return _HUB


def reset(
    *, clock: Clock = time.monotonic, sleep: Sleep = asyncio.sleep, autotick: bool = True
) -> Hub:
    """마을을 새로 세운다(시험 · 시계 주입) — 게임 파일 이름도 걷는다(`use_build`)."""
    global _HUB
    _HUB = Hub(clock=clock, sleep=sleep, autotick=autotick)
    use_build(None)
    return _HUB


# --------------------------------------------------------------------------- 신원
def _same_origin(headers: Mapping[str, str], cfg: SsoConfig) -> bool:
    """Origin 이 요청 Host(또는 공개 주소)와 같은가 — 통합인증 꺼짐의 출처 확인."""
    origin = headers.get("origin")
    if not origin:
        return False
    if origin_allowed(origin, cfg):
        return True
    host = (headers.get("host") or "").strip().lower()
    try:
        parts = urlsplit(origin)
    except ValueError:
        return False
    return bool(host) and parts.scheme in ("http", "https") and parts.netloc.lower() == host


@dataclass(frozen=True)
class _Who:
    key: str | None
    refusal: str | None = None
    loginid: str | None = field(default=None, repr=False)


def _who(scope: Scope, body: Mapping[str, Any] | None, *, write: bool) -> _Who:
    """창구 요청의 사람 — 켜짐은 문지기 신원, 꺼짐은 출처 확인 + (들어올 때) 기기 열쇠."""
    cfg = runtime.config()
    if cfg.mode is SsoMode.ON:
        identity = identity_gate.gate_identity(scope)
        if identity is None:
            return _Who(None, LOGIN_REQUIRED)
        return _Who(_person_key("id", identity.loginid), loginid=identity.loginid)
    if cfg.mode is not SsoMode.OFF:
        return _Who(None, UNAVAILABLE)
    if write and not _same_origin(request_headers(scope), cfg):
        return _Who(None, CROSS_ORIGIN)
    if body is None:
        return _Who(None)
    device = device_key(body.get("key"))
    if device is None:
        return _Who(None, BAD_REQUEST)
    return _Who(_person_key("dev", device))


def _socket_person(scope: Scope) -> tuple[str | None, bool]:
    """웹소켓 손님 — (켜짐의 사람 열쇠 또는 None, 받을 수 있나)."""
    cfg = runtime.config()
    if cfg.mode is SsoMode.ON:
        identity = identity_gate.gate_identity(scope)
        if identity is None:
            return None, False
        return _person_key("id", identity.loginid), True
    if cfg.mode is SsoMode.OFF:
        return None, _same_origin(request_headers(scope), cfg)
    return None, False


# --------------------------------------------------------------------------- 창구
async def _read_body(request: Request, limit: int = MAX_BODY_BYTES) -> Mapping[str, Any] | str:
    """본문 JSON 칸 — 꼴이 어긋나면 거절 코드."""
    declared = request.headers.get("content-length")
    if declared is not None and declared.strip().isdigit() and int(declared) > limit:
        return TOO_LARGE
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            return TOO_LARGE
        chunks.append(chunk)
    try:
        body = parse_json(b"".join(chunks).decode("utf-8"))
    except (ValueError, RecursionError):
        return BAD_REQUEST
    return body if isinstance(body, dict) else BAD_REQUEST


def _response(reply: Reply) -> Response:
    status, text = reply
    return Response(text, status_code=status, media_type="application/json")


async def _status(request: Request) -> Reply:
    if request.method not in ("GET", "HEAD"):
        return _no(METHOD_REFUSED)
    if not community_enabled():
        return _no(OFF)
    return _ok(current().status())


async def _post(request: Request, kind: Literal["join", "sync", "leave"]) -> Reply:
    if request.method != "POST":
        return _no(METHOD_REFUSED)
    if not community_enabled():
        return _no(OFF)
    body = await _read_body(request)
    if isinstance(body, str):
        return _no(body)
    who = _who(request.scope, body if kind == "join" else None, write=True)
    if who.refusal is not None:
        return _no(who.refusal)
    hub = current()
    if kind == "join":
        assert who.key is not None
        return hub.join_poll(who.key, body)
    if kind == "sync":
        return hub.sync(who.key, body)
    return hub.leave(who.key, body)


async def _join_endpoint(request: Request) -> Reply:
    return await _post(request, "join")


async def _sync_endpoint(request: Request) -> Reply:
    return await _post(request, "sync")


async def _leave_endpoint(request: Request) -> Reply:
    return await _post(request, "leave")


async def _store(request: Request, kind: Literal["open", "save"]) -> Reply:
    """저장 창구 둘(모듈 설명 저장) — 본문을 읽기 앞에 사람 · 켜짐 · 빈도를 먼저 본다."""
    if request.method != "POST":
        return _no(METHOD_REFUSED)
    if not community_enabled():
        return _no(OFF)
    who = _who(request.scope, None, write=True)
    if who.refusal is not None:
        return _no(who.refusal)
    shelf = current().shelf
    if who.key is None or who.loginid is None or shelf.off_for(who.loginid):
        return _ok('{"store":false}') if kind == "open" else _no(REOPEN)
    barred = shelf.admit(who.key, kind)
    if barred is not None:
        return _no(barred)
    body = await _read_body(request, MAX_SAVE_BODY if kind == "save" else MAX_BODY_BYTES)
    if isinstance(body, str):
        return _no(body)
    if kind == "save":
        saved = shelf.save(who.key, body)
        return _no(saved) if isinstance(saved, str) else _ok(saved.json(shelf.server_now()))
    turn = body.get("turn")
    if turn is not None and not valid_ticket(turn):
        return _no(BAD_REQUEST)
    opened = await shelf.open(who.loginid, turn)
    return _no(opened) if isinstance(opened, str) else _ok(opened.json(shelf.server_now()))


async def _open_endpoint(request: Request) -> Reply:
    return await _store(request, "open")


async def _save_endpoint(request: Request) -> Reply:
    return await _store(request, "save")


class _Endpoint:
    """http 처리기 하나(순수 ASGI — 경로 표가 함수로 오해하지 않게 객체로 둔다)."""

    def __init__(self, handler: Callable[[Request], Awaitable[Reply]]) -> None:
        self.handler = handler

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        request = Request(scope, receive)
        try:
            reply = await self.handler(request)
        except ClientDisconnect:
            return
        except Exception as error:  # noqa: BLE001 — 손님 값이 든 오류 글을 내보내지 않는다
            _log_failure("창구", error)
            reply = _no(FAILED)
        await _response(reply)(scope, receive, send)


async def _close_before_accept(send: Send) -> None:
    await send({"type": "websocket.close", "code": CLOSE_POLICY, "reason": ""})


async def _read_socket(hub: Hub, sock: _Socket, receive: Receive) -> int:
    while True:
        message = await receive()
        kind = message.get("type")
        if kind == "websocket.disconnect":
            code = message.get("code")
            return code if isinstance(code, int) else 1005
        if kind != "websocket.receive":
            continue
        text = message.get("text")
        if not isinstance(text, str):
            try:
                text = bytes(message.get("bytes") or b"").decode("utf-8")
            except UnicodeDecodeError:
                hub.tally.dropped += 1
                continue
        hub.socket_message(sock, text)


async def _write_socket(sock: _Socket, wake: asyncio.Event, send: Send) -> None:
    while True:
        while sock.outbox:
            await send({"type": "websocket.send", "text": sock.outbox.popleft()})
        if sock.close_code is not None:
            await send({"type": "websocket.close", "code": sock.close_code, "reason": ""})
            return
        wake.clear()
        await wake.wait()


class _SocketEndpoint:
    """웹소켓 처리기(순수 ASGI) — 받기 전 확인(끄개 · 신원 · 출처 · 상한) 뒤 읽기 · 쓰기 작업 둘."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        hub = current()
        if not community_enabled():
            await _close_before_accept(send)
            return
        person, allowed = _socket_person(scope)
        sock = hub.open_socket(person) if allowed else None
        if sock is None:
            await _close_before_accept(send)
            return
        code: int | None = None
        try:
            code = await self._serve(hub, sock, receive, send)
        finally:
            hub.socket_closed(sock, code)

    @staticmethod
    async def _serve(hub: Hub, sock: _Socket, receive: Receive, send: Send) -> int | None:
        first: Message = await receive()
        if first.get("type") != "websocket.connect":
            return 1006
        await send({"type": "websocket.accept"})
        wake = asyncio.Event()
        reader = asyncio.ensure_future(_read_socket(hub, sock, receive))
        writer = asyncio.ensure_future(_write_socket(sock, wake, send))
        sock.wake = wake.set
        sock.abort = writer.cancel
        hub.ensure_ticker()
        try:
            await asyncio.wait({reader, writer}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            sock.wake = _nothing
            sock.abort = _nothing
            reader.cancel()
            writer.cancel()
            results = await asyncio.gather(reader, writer, return_exceptions=True)
        code, written = results
        # 쓰기가 끊긴 연결(손님이 먼저 떠남 — OSError)은 오류가 아니다. 읽기 쪽 오류는 결함이다.
        for result in (code, None if isinstance(written, OSError) else written):
            if isinstance(result, Exception):
                _log_failure("웹소켓", result)
                if sock.open:
                    sock.close_code = CLOSE_FAILED
        return code if isinstance(code, int) else None


def routes(wrap: Callable[[ASGIApp], ASGIApp]) -> list[BaseRoute]:
    """커뮤니티 경로 일곱(http 여섯 · 웹소켓 하나) — `wrap` 은 창구 공통 머리(`ApiHeaders`)."""
    return [
        Route(STATUS_PATH, wrap(_Endpoint(_status))),
        Route(JOIN_PATH, wrap(_Endpoint(_join_endpoint))),
        Route(SYNC_PATH, wrap(_Endpoint(_sync_endpoint))),
        Route(LEAVE_PATH, wrap(_Endpoint(_leave_endpoint))),
        Route(OPEN_PATH, wrap(_Endpoint(_open_endpoint))),
        Route(SAVE_PATH, wrap(_Endpoint(_save_endpoint))),
        WebSocketRoute(SOCKET_PATH, wrap(_SocketEndpoint())),
    ]
