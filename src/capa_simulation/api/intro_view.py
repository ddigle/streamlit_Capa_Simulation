# Purpose: 입장 화면 · Summary · 티저 섬(intro.js 통째로 얹기)의 창구 — 등록 글 · 요약 · 티저.

"""입장 화면 섬 창구(설계 shell S10 · 13장 Q5 (가) — 「지금 `intro.js` 를 바닐라 JS 섬으로 얹고
Streamlit 에
닿는 자리만 바꿈」, 11-30 보드 답 권장).

새 화면은 입장 화면(심볼 · 단계 막대 · Detail · Summary · Introduce)을 **다시 짓지 않는다**. 지금
부품
(`components/intro_overlay` 의 `intro.js` · html · css · 부분 글꼴 둘)을 그대로 얹고, Streamlit 에
닿던 열
자리 가운데 넷(「다 그렸다」 신호 · 앱 바탕색 · 앱 뿌리 inert · 진행 막대)은 새 화면 껍데기가 같은
이름의
자리(`[data-testid="stApp"]` 의 `data-test-script-state` · `#root`)를 세워 받고, 셋(요약 다시 받기 ·
티저 달라기 · 받은 값)은 이 창구 부름으로 바뀌며, 셋(덮개 밑 Streamlit 팝업 닫기 · 「Page not
found」 거름 ·
테마 새로고침 예측)은 React 에 없어 걷힌다 — 테마 예측은 data 의 `theme` 칸을 비워 끈다(React 테마
단추는
새로고침하지 않는다).

- `GET /intro/shell` — 모듈 주소(지문 붙음) · 입장 화면 data(`intro_overlay._data` 와 같은 꼴 — 착지
  초점
  선택자 · 테마 칸만 새 화면 몫) · 사이드바 앱 이름 라벨 조각(심볼 · 두 줄 이름 · Summary 단추 그림
  · 두 테마
  서식 — `intro_summary.summary_label_script` 가 끼워 넣던 것과 같은 글).
- `GET /intro/module/<지문>.js` — 등록 js. 지금 등록 글(`intro_overlay._registered_js`)에서
  Streamlit
  전용 머리 둘(브라우저 기록 지킴이 · 테마 키 규칙)을 뺀 것 — 네 상수(html · css · 부분 글꼴 둘) +
  `intro.js`.
- `GET /intro/summary` — 최신 공식버전 요약(`intro_summary._look_up` — 지금 화면이 첫 회차에 보내는
  값과
  같은 함수 · 같은 서버 캐시, GAP 까지 미루지 않고 짓는다) + 티저 칸(`teaser.available`). 지문 덩이
  `home/intro.summary` 는 그 값에서 서버 날짜에 기대는 기본 창 첫 달(`start`)을 뺀
  칸들이다(`SUMMARY_PICK`).
- `GET /intro/teaser` — 40초 티저 본문(`text/html`). 운영 서버에서는 화면 등급 개발자에게만(지금
  `intro_summary.teaser_payload` — 구현 중 화면 숨김과 같은 동작 `screen.unfinished`). 없거나 못
  읽으면 404.

**Streamlit 몫.** 요약 재료가 `st.cache_data` · 세션 조각 때문에 Streamlit 을 import 하므로(계산
입구
`calc_entry` 머리말과 같은 사정) 무거운 import 는 함수 안에 둔다. 세션 칸(30초 확인 · 「준비 중」
몫)은
쓰지 않는다 — 새 서버는 요청마다 서버 캐시에서 꺼낸다(요약 한 벌은 서버에 하나 —
`get_intro_summary_payload`).
"""

from __future__ import annotations

import base64
import functools
import hashlib
import json
from typing import Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

# 지문 대조 덩이 id — 입장 화면 Summary 값(HOME 첫 회차에 함께 뜨는 부품 data).
SUMMARY_BLOCK: Final = "home/intro.summary"
# 지문에 싣는 요약 칸 — 서버 날짜로 정하는 기본 창 첫 달(`start` — 설계 shell S10 ⑩ 「기본 창 첫
# 달은 서버 날짜에
# 달려 뺌」)과 티저 칸은 뺀다. 등록표 `home/intro.summary` 의 지금 앱 쪽 `pick` 과 같은
# 목록이다(시험이 맞댄다).
SUMMARY_PICK: Final = (
    "available",
    "bn",
    "count",
    "density",
    "mix",
    "months",
    "past",
    "period",
    "products",
    "release",
    "scenario",
    "secure",
    "secure_label",
    "toggles",
    "wafer",
    "warning",
    "warning_label",
    "window",
)
# 착지 초점 — 연 단추가 없는 입장(처음 입장 화면 · 거기서 연 Summary · 티저)에서 앱으로 들어가면
# 화면 탭 줄의
# 지금 탭에 초점을 둔다(지금 `intro_overlay.LANDING_FOCUS` 와 같은 뜻 — 새 화면 탭 줄은 그림자 DOM
# 이 아니라
# `tabs` · `current` 를 비우고 `heading` 자리에 지금 탭 선택자를 둔다. intro.js 는 그 자리를 그대로
# 고른다).
LANDING_FOCUS: Final = {
    "tabs": None,
    "current": None,
    "heading": '.capa-page-tab-list [role="tab"][aria-selected="true"]',
}
# 사이드바 머리칸 자리 — 지금 `theme_toggle.SIDEBAR_HEADER_SLOT`(Streamlit 사이드바 머리) 대신 새
# 화면 사이드바의
# 앱 이름 줄(`shell/Sidebar.tsx` 의 `.capa-sidebar-brand`). 라벨 서식의 컨테이너 질의가 이 자리에
# 걸린다.
LABEL_SLOT: Final = ".capa-sidebar-brand"
# 지문 붙은 주소의 글은 바뀌지 않는다 — 브라우저가 오래 쥔다(창구 기본 `no-store` 대신).
MODULE_CACHE_CONTROL: Final = "public, max-age=31536000, immutable"


@functools.cache
def module_text() -> str:
    """등록 js — 네 상수(intro.html · intro.css · 부분 글꼴 둘 base64) + `intro.js`.

    지금 `intro_overlay._registered_js` 의 차례 그대로이되 Streamlit 전용 머리 둘은 싣지 않는다:
    브라우저
    기록 지킴이(Streamlit 이 같은 경로로 기록을 쌓는 것을 고치는 조각 — 새 화면 라우터는 경로마다 한
    칸)와
    테마 키 규칙 `capaTheme`(테마 새로고침 예측 — 새 화면은 새로고침하지 않고 data `theme` 칸도
    비운다.
    intro.js 는 `typeof capaTheme` 로 지나친다)."""
    from capa_simulation.components import intro_overlay as io

    font = base64.b64encode((io._ASSETS / "archivo-capa.woff2").read_bytes()).decode("ascii")
    number = base64.b64encode((io._ASSETS / "archivo-capa-number.woff2").read_bytes()).decode(
        "ascii"
    )
    prelude = (
        f"const OVERLAY_HTML = {json.dumps(io._asset_text('intro.html'))};",
        f"const OVERLAY_CSS = {json.dumps(io._asset_text('intro.css'))};",
        f'const FONT_DATA = "{font}";',
        f'const NUMBER_FONT_DATA = "{number}";',
    )
    return "\n".join((*prelude, io._asset_text("intro.js")))


def module_digest() -> str:
    return hashlib.sha256(module_text().encode("utf-8")).hexdigest()[:16]


def module_path(digest: str) -> str:
    """등록 js 를 내는 같은 출처 주소(`/api/v1` 아래) — 지문이 주소에 들어 판이 바뀌면 주소도
    바뀐다."""
    return f"/intro/module/{digest}.js"


def overlay_data() -> dict[str, Any]:
    """입장 화면 data — 지금 `intro_overlay._data()` 그대로에 새 화면 몫 둘(착지 초점 선택자 ·
    테마 칸)."""
    from capa_simulation.components import intro_overlay as io

    data = io._data()
    data["landing"] = dict(LANDING_FOCUS)
    # 테마 새로고침 예측을 끈다 — intro.js `themeReloadPending` 이 param 이 없으면 기다리지 않고
    # 곧장 시작한다.
    data["theme"] = {"param": None, "button_id": None}
    return data


def label_parts() -> dict[str, Any]:
    """사이드바 앱 이름 라벨 — 지금 `intro_summary.summary_label_script` 가 끼워 넣던 단추의 조각과
    두 테마 서식.

    서식은 지금 `_label_css` 글 그대로에서 사이드바 머리칸 자리만 새 화면 자리(`LABEL_SLOT`)로
    바꾼다."""
    from capa_simulation.components import intro_summary as isum
    from capa_simulation.components.intro_overlay import (
        BRAND,
        BRAND_SUBTITLE,
        SUMMARY_LABEL_ARIA,
        SUMMARY_LABEL_ID,
        SUMMARY_LABEL_WAITING,
    )
    from capa_simulation.components.theme_toggle import SIDEBAR_HEADER_SLOT

    def css(mode: str) -> str:
        return isum._label_css(mode).replace(SIDEBAR_HEADER_SLOT, LABEL_SLOT)

    return {
        "id": SUMMARY_LABEL_ID,
        "brand": BRAND,
        "subtitle": BRAND_SUBTITLE,
        "aria": SUMMARY_LABEL_ARIA,
        "waiting": SUMMARY_LABEL_WAITING,
        "icon": isum._label_icon(),
        "hint": isum._HINT_ICON,
        "css": {"light": css("light"), "dark": css("dark")},
    }


def teaser_available() -> bool:
    """티저가 있는가 — 운영 서버에서는 화면 등급 개발자에게만(지금 `teaser_payload` 의 판정)."""
    from capa_simulation.auth import grades
    from capa_simulation.components.intro_overlay import INTRODUCE_TEASER_PATH

    return grades.allowed("screen.unfinished") and INTRODUCE_TEASER_PATH.is_file()


def summary_payload(database: str) -> dict[str, Any]:
    """최신 공식버전 요약 — 지금 화면이 첫 회차(이 세션이 요약을 아직 받지 않은 때)에 보내는 값과
    같은 함수.

    어떤 실패도 화면을 멈추지 않는다 — 일시적 실패도 `available: false` 와 까닭으로 낸다(지금 화면은
    들고 있던
    값을 쓰지만 새 서버에는 세션 칸이 없다)."""
    from capa_simulation.components import intro_summary as isum

    try:
        payload, _identity, _pending = isum._look_up(database, defer=False)
    except isum._Transient as exc:
        payload = isum._unavailable(f"공식버전을 읽지 못했습니다: {exc}")
    return dict(payload)


def fingerprint_block(payload: dict[str, Any]) -> dict[str, Any]:
    """지문 덩이 — 고른 칸만(없는 칸은 null — 지금 앱 쪽 `pick` 과 같은 꼴)."""
    return {key: payload.get(key) for key in SUMMARY_PICK}


# --------------------------------------------------------------------------- 창구
def shell_route(request: Request) -> JSONResponse:
    from capa_simulation.api.app import envelope, served_meta

    digest = module_digest()
    return envelope(
        {
            "digest": digest,
            "module": module_path(digest),
            "data": overlay_data(),
            "label": label_parts(),
            "meta": served_meta(),
        }
    )


def module_route(request: Request) -> Response:
    """등록 js(모듈 글) — 같은 출처 `text/javascript`. 지금 지문이 아니면 404(옛 주소)."""
    from capa_simulation.api.app import refusal

    if str(request.path_params["digest"]) != module_digest():
        return refusal(
            404, "stale_module", "지금 판의 입장 화면 모듈이 아닙니다 — 화면을 새로 엽니다."
        )
    return Response(
        module_text(),
        media_type="text/javascript; charset=utf-8",
        headers={"Cache-Control": MODULE_CACHE_CONTROL},
    )


def summary_route(request: Request) -> JSONResponse:
    from capa_simulation.api import calc_entry
    from capa_simulation.api.app import database, envelope, refusal, served_meta

    try:
        path = database()
        calc_entry._ensure_bootstrapped(path)
    except calc_entry.SourceError as error:
        return refusal(error.status, error.code, error.message)
    payload = summary_payload(path)
    data = {
        "summary": payload,
        "teaser": {"available": teaser_available()},
        "blocks": {SUMMARY_BLOCK: fingerprint_block(payload)},
        "meta": {**served_meta(), "period": None, "revision": None, "source": None},
    }
    return envelope(data)


def teaser_route(request: Request) -> Response:
    """티저 본문 — 지금 화면이 `teaser` trigger 로 달라고 한 회차에 싣던 글 그대로(`text/html`)."""
    from capa_simulation.api import read_gate
    from capa_simulation.api.app import refusal
    from capa_simulation.components.intro_overlay import INTRODUCE_TEASER_PATH

    # 등급으로 막힌 읽기는 감사 한 줄(`read_gate` — 끝 검토 R6). 답은 앞 판 그대로 404 다(있는지도
    # 말하지 않음). 화면은 `teaser.available` 일 때만 부르므로 주소를 친 때에만 선다.
    if read_gate.refused("screen.unfinished") or not INTRODUCE_TEASER_PATH.is_file():
        return refusal(404, "no_teaser", "소개 자료가 없습니다.")
    try:
        text = INTRODUCE_TEASER_PATH.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return refusal(404, "no_teaser", "소개 자료가 없습니다.")
    return Response(text, media_type="text/html; charset=utf-8")


def routes() -> list[Route]:
    """`/api/v1` 묶음에 꽂을 경로(통합 단계가 `api_app()` 의 `/{rest:path}` 앞에 붙인다)."""
    return [
        Route("/intro/shell", shell_route, methods=["GET"]),
        Route("/intro/module/{digest}.js", module_route, methods=["GET"]),
        Route("/intro/summary", summary_route, methods=["GET"]),
        Route("/intro/teaser", teaser_route, methods=["GET"]),
    ]
