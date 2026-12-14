# Purpose: 새 서버 Admin 「운영 탐침」 — C-DEP 새 입구에 지금 탐침 창구 · 상태 검사 감싸개를 붙이고
# 면 값 · 브라우저 재기 모듈 · 전달 묶음 칸 재료를 낸다.

"""Admin 「운영 탐침」(보드 답 MB-ADMIN ① — 지금 화면 탐침을 새 화면에도).

C-DEP 의 앞단(프록시 · 상태 검사 · CI/CD)이 이 서버를 어떻게 다루는지 담당에게 묻지 않고 운영 앱이
스스로 본다. 서버 몫(상태 검사 고리 · 창구 넷 · 이미지 사실)은 지금 화면과 **같은 모듈**
`ops_probe` 를 그대로 쓰고, 면 글 · 표 · 「복사」 글 · 한 줄 「검사」 칸은 지금 펼침
(`components/ops_probe_panel`)의 순수 함수를 처리기 안에서 늦게 들여 부른다(그 모듈은 머리에서
Streamlit 을 들인다 — 기동 길에는 들이지 않는다). 지금 앱 코드는 고치지 않는다.

- **붙이는 곳**: `host.build_host(probe=True)` — C-DEP 새 입구(`cdep_entry.build_app`)만 고른다
  (지금 `capa_server.py` 와 `app.py` 의 짝). 창구 넷(`ops_probe.probe_routes` — `/capa/diag/…`)은
  `/capa` 404 앞, 감사개(`ProbeRecorder`)는 미들웨어 맨 바깥(문지기의 302 · 401 · 503 까지 적음).
  세울 때마다 `mark_routed` 로 붙였는지를 적는다(시험 빌드 · 개발 PC 는 늘 거짓).
- **보임**: 붙인 서버의 실제 개발자(`admin_walls.real_developer` — 지금 `probe_visible` 의
  `gate_installed` · `viewer_is_developer` 짝)만. 그 밖은 `visible` 거짓이고 목록 줄이 서지 않는다.
- **`GET /admin/ops-probe`**: 관측 줄 · 이미지 줄 · 상태 검사 표(화면 꼴 — 보낸 곳 · UA 꼴 그대로)
  · 서버가 본 기다림 표 · 「복사」 글(보낸 곳 없음 · UA 는 알려진 이름 아니면 「기타」) · 브라우저
  재기 재료(모듈 주소 · 펼침 HTML · data — 지금 `_RUNNER` 에 넘기는 것과 같은 꼴, 경로 앞머리는
  새 화면 다른 `/capa` · `/auth` 물음처럼 뿌리).
- **`GET /admin/ops-probe/module/<지문>.js`**: 브라우저 재기 — 지금 펼침의 등록 js(`_JS` — 판정 ·
  재기 · 그리기 그대로)에 전달 묶음용 낱말 내보내기(`handoffTokens` — 이 탭의 재기 결과를 한 줄
  낱말 넷으로) 하나를 덧붙인 글. 같은 출처 모듈이라 CSP `'self'` 를 지난다(입장 화면 섬과 같은
  길). 값이 아니라 코드라 Admin 잠금만 본다. 지문 주소라 오래 두되 잠금 뒤 응답이라 브라우저만
  둔다(`private` — 앞단 공유 캐시가 잠금을 지나지 않은 요청에 내주지 않게).
- **전달 묶음**: `probe_line` — 화면이 보낸 낱말 넷(끊김 · 머리 · 유예 · 겹침)을 허용 꼴로 거른 뒤
  서버의 지금 「검사」 칸 · 이미지 조각과 이어 지금 「한 줄 복사」 와 같은 꼴 한 줄로 다시 짓는다.
  `bundle_lines` — 관측 · 이미지 · (경로, UA 꼴) 묶음 · 기다림 기록(보낸 곳 · UA 원문 · 머리 값은
  싣지 않음).
"""

from __future__ import annotations

import functools
import hashlib
import re
from collections.abc import Callable, Mapping
from typing import Any, Final

from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import BaseRoute, Route

VIEW: Final = "admin_area"
BLOCK: Final = f"{VIEW}/ops_probe"
TITLE: Final = "운영 탐침"
MODULE_CACHE_CONTROL: Final = "private, max-age=31536000, immutable"
# 전달 묶음 칸에 싣는 (경로, UA 꼴) 묶음 · 기다림 기록 수(많이 온 · 새것 차례).
BUNDLE_GROUPS: Final = 10
BUNDLE_WAITS: Final = 5

# 이 프로세스의 앱에 탐침을 붙였나 — 세울 때마다 고쳐 쓰는 등록부(시험은 모듈 · 시험 끝에 비운다 —
# `tests/conftest.py` 의 프로세스 등록부).
_ROUTED: dict[str, bool] = {}

# 전달 묶음용 낱말 내보내기 — 지금 등록 js 의 함수(shared · watchVerdict · cutToken …)로 이 탭의
# 재기 결과를 한 줄(`oneLine`) 의 낱말 넷으로 돌려준다. 지금 js 는 그대로 두고 뒤에 잇는다.
_TOKENS_EXPORT: Final = """
export function handoffTokens() {
  const G = shared(window)
  const verdict = watchVerdict(G.watch, cutSeconds(G.cut))
  return {
    cut: cutToken(G.cut, PLAN.length),
    head: headToken(G.head),
    grace: verdict.grace,
    overlap: overlapToken(verdict),
  }
}
"""


# --------------------------------------------------------------------------- 붙이기
def mark_routed(on: bool) -> None:
    """`host.build_host` 가 세울 때마다 — 이 프로세스의 앱에 탐침을 붙였나."""
    _ROUTED.clear()
    if on:
        _ROUTED["routed"] = True


def routed() -> bool:
    return _ROUTED.get("routed", False)


def probe_routes() -> list[BaseRoute]:
    """창구 넷 — 지금 진입 파일과 같은 `ops_probe.probe_routes`."""
    from capa_simulation import ops_probe

    return ops_probe.probe_routes()


def probe_middleware() -> list[Middleware]:
    """상태 검사 감싸개 — 지금 진입 파일과 같은 `ops_probe.probe_middleware`."""
    from capa_simulation import ops_probe

    return ops_probe.probe_middleware()


def visible() -> bool:
    """면이 서나 — 탐침을 붙인 서버의 실제 개발자(미리 보기를 따르지 않는 실제 판정)."""
    from capa_simulation.api import admin_walls

    return routed() and admin_walls.real_developer()


# --------------------------------------------------------------------------- 모듈
@functools.cache
def module_text() -> str:
    from capa_simulation.components import ops_probe_panel

    return ops_probe_panel._JS + _TOKENS_EXPORT


def module_digest() -> str:
    return hashlib.sha256(module_text().encode("utf-8")).hexdigest()[:16]


def module_path(digest: str) -> str:
    return f"/admin/ops-probe/module/{digest}.js"


# --------------------------------------------------------------------------- 면
def section() -> dict[str, Any]:
    """면 값 — 지금 `render_ops_probe` 와 같은 차례 · 같은 글."""
    if not visible():
        return {"visible": False}
    from capa_simulation import ops_probe
    from capa_simulation.api.admin_diag import _plain_table
    from capa_simulation.api.start_check_view import line_parts
    from capa_simulation.components import ops_probe_panel as screen

    found = ops_probe.hits()
    groups = ops_probe.summarize(found)
    records = ops_probe.wait_records()
    observed = screen.observed_seconds()
    host = ops_probe.host_fragment()
    return {
        "visible": True,
        "title": screen.TITLE,
        "copy": screen.copy_text(found, groups, records, observed, host),
        "observed": line_parts(screen.observed_line(ops_probe.total_hits(), observed)),
        "host": line_parts(screen.host_line(host)),
        "hits": _plain_table(screen.hit_table(found, groups, screen=True)) if groups else None,
        "no_check": None if groups else line_parts(screen.NO_CHECK_LINE),
        "waits": _plain_table(screen.wait_table(records)) if records else None,
        "runner": {
            "module": module_path(module_digest()),
            "html": screen._HTML,
            "data": {"prefix": "", "check": screen.check_fragment(groups, observed), "host": host},
        },
    }


def probe_view(request: Request) -> JSONResponse:
    """GET /admin/ops-probe — 면 값(보이지 않는 사람 · 서버는 `visible` 만)."""
    from capa_simulation.api import admin_area, read_gate
    from capa_simulation.api.app import envelope, refusal

    if read_gate.refused("admin.area"):
        return refusal(403, "admin_locked", admin_area._admin_only_text())
    return envelope({"blocks": {BLOCK: section()}})


def module_route(request: Request) -> Response:
    """GET /admin/ops-probe/module/<지문>.js — 브라우저 재기 모듈 글. 지금 지문이 아니면 404."""
    from capa_simulation.api import admin_area, read_gate
    from capa_simulation.api.app import refusal

    if read_gate.refused("admin.area"):
        return refusal(403, "admin_locked", admin_area._admin_only_text())
    if str(request.path_params["digest"]) != module_digest():
        return refusal(
            404, "stale_module", "지금 판의 운영 탐침 모듈이 아닙니다 — 화면을 새로 엽니다."
        )
    return Response(
        module_text(),
        media_type="text/javascript; charset=utf-8",
        headers={"Cache-Control": MODULE_CACHE_CONTROL},
    )


def routes() -> list[Route]:
    """`api/app.py` 묶음에 꽂는 창구 둘(`admin_diag.routes` 가 함께 꽂는다)."""
    return [
        Route("/admin/ops-probe", probe_view, methods=["GET"]),
        Route("/admin/ops-probe/module/{digest}.js", module_route, methods=["GET"]),
    ]


# --------------------------------------------------------------------------- 전달 묶음
_STEP: Final = r"(?:연결 끊김|다른 탭에서 재는 중|밀림 409|앞단 답 \d{1,3}|일찍 끝남|답 \d{1,3})"
CUT_FORMS: Final = (
    re.compile(r"안 잼"),
    re.compile(r"넘음\(\d{1,4}초까지\)"),
    re.compile(r"안 끊김\(\d{1,4}초까지 · 멈춤\)"),
    re.compile(r"모름\((?:다른 탭|밀림)\)"),
    re.compile(rf"\d{{1,5}}초\({_STEP}\)"),
)
# 머리 낱말 — 지금 js `headTokens` 가 짓는 이름(전달 머리 · Sec-Fetch · 신원 · Stage · 웹소켓)만.
HEAD_WORDS: Final = frozenset(
    {
        "XFF",
        "XFP",
        "XFH",
        "XFPort",
        "XFPrefix",
        "Forwarded",
        "XRealIP",
        "SF",
        "SF일부",
        "신원",
        "Stage",
        "WS",
        "WS머리",
    }
)
IDENTITY_WORDS: Final = frozenset(
    {
        "XFUser",
        "XFEmail",
        "XAuthUser",
        "XAuthEmail",
        "RemoteUser",
        "XRemoteUser",
        "Authorization",
    }
)
_HEAD_LIST: Final = re.compile(r"있음 (?P<present>\S+) 없음 (?P<absent>\S+)")
_HEAD_UNKNOWN: Final = re.compile(r"모름\((?:답 \d{1,3}|답 null|[A-Za-z]{1,40})\)")
GRACE_FORMS: Final = (
    re.compile(r"모름"),
    re.compile(r"모름\((?:다른 탭|신호 전 끝남|새 서버가 받음|기다림을 못 걺|앞단 끊김과 같음)\)"),
    re.compile(r"-?\d{1,6}초 넘음"),
    re.compile(r"약 -?\d{1,6}초"),
)
OVERLAP_FORMS: Final = (re.compile(r"모름|있음|없음"), re.compile(r"없음\(빈틈 \d{1,6}초\)"))
# 전달 묶음 칸 값 꼴 — glibc 판 · 응답 코드 모둠(`·` 로 이은 세 자리 수 · 「없음」).
_GLIBC: Final = re.compile(r"\d{1,3}\.\d{1,3}")
_CODES: Final = re.compile(r"(?:\d{3}|없음)(?:·(?:\d{3}|없음))*")
# 화면이 낱말을 보내지 않았을 때 — 지금 js 가 아무것도 재지 않은 탭에서 짓는 낱말.
UNMEASURED: Final[Mapping[str, str]] = {
    "cut": "안 잼",
    "head": "안 잼",
    "grace": "모름",
    "overlap": "모름",
}


def _head_word(word: str) -> bool:
    if word in HEAD_WORDS:
        return True
    if word.startswith("신원:"):
        names = word.removeprefix("신원:").split("+")
        return bool(names) and all(name in IDENTITY_WORDS for name in names)
    return False


def _head_ok(text: str) -> bool:
    if text == "안 잼" or _HEAD_UNKNOWN.fullmatch(text):
        return True
    found = _HEAD_LIST.fullmatch(text)
    if found is None:
        return False
    for listed in (found.group("present"), found.group("absent")):
        if listed != "-" and not all(_head_word(word) for word in listed.split("·")):
            return False
    return True


def _form_ok(text: str, forms: tuple[re.Pattern[str], ...]) -> bool:
    return any(form.fullmatch(text) for form in forms)


TOKEN_CHECKS: Final[Mapping[str, Callable[[str], bool]]] = {
    "cut": lambda text: _form_ok(text, CUT_FORMS),
    "head": _head_ok,
    "grace": lambda text: _form_ok(text, GRACE_FORMS),
    "overlap": lambda text: _form_ok(text, OVERLAP_FORMS),
}


def probe_tokens(sent: object, hide: Callable[[], str]) -> dict[str, str]:
    """화면이 보낸 낱말 넷 — 허용 꼴이 아니면 `hide()`(가림 · 센다). 없으면 재지 않은 낱말."""
    given = sent if isinstance(sent, Mapping) else {}
    tokens: dict[str, str] = {}
    for key, check in TOKEN_CHECKS.items():
        raw = given.get(key)
        if raw is None:
            tokens[key] = UNMEASURED[key]
            continue
        text = str(raw)
        tokens[key] = text if len(text) <= 200 and check(text) else hide()
    return tokens


def probe_line(tokens: Mapping[str, str]) -> str:
    """지금 「한 줄 복사」(js `oneLine`)와 같은 꼴 — 끊김 · 검사 · 머리 · 유예 · 겹침 · 이미지.
    검사 · 이미지는 서버의 지금 값이다."""
    from capa_simulation import ops_probe
    from capa_simulation.components import ops_probe_panel as screen

    groups = ops_probe.summarize(ops_probe.hits())
    check = screen.check_fragment(groups, screen.observed_seconds())
    parts = [
        f"탐침 끊김 {tokens['cut']}",
        check,
        f"머리 {tokens['head']}",
        f"유예 {tokens['grace']}",
        f"겹침 {tokens['overlap']}",
        ops_probe.host_fragment(),
    ]
    return "; ".join(part for part in parts if part)


def bundle_lines(
    hide: Callable[[], str], clock: Callable[[object], str], cells: Callable[..., str]
) -> tuple[str, ...]:
    """전달 묶음 「운영 탐침」 칸 — 관측 · 이미지 · (경로, UA 꼴) 묶음 · 기다림 기록. 경로는 검사
    경로 목록 · 「기타경로」, UA 꼴은 알려진 이름 · 「기타」, 응답은 세 자리 수 · 「없음」, 끝은
    정한 낱말만이다(그 밖은 `hide()`). 보낸 곳 · UA 원문 · 머리 값은 싣지 않는다."""
    from capa_simulation import ops_probe
    from capa_simulation.components import ops_probe_panel as screen

    found = ops_probe.hits()
    groups = ops_probe.summarize(found)
    records = ops_probe.wait_records()
    agents = {
        *ops_probe.PUBLIC_AGENTS,
        ops_probe.AGENT_NONE,
        ops_probe.AGENT_BROWSER,
        ops_probe.AGENT_OTHER,
    }
    glibc = ops_probe.glibc_version()
    cgroup = ops_probe.cgroup_version()
    if glibc is None:
        glibc_word = ops_probe.UNKNOWN
    else:
        glibc_word = glibc if _GLIBC.fullmatch(glibc) else hide()
    lines = [
        cells(
            f"관측 뜬뒤 {screen.observed_seconds():,}초",
            f"검사요청 {ops_probe.total_hits():,}건",
            f"실패 {ops_probe.total_failures():,}",
        ),
        cells(
            f"이미지 glibc {glibc_word}",
            "cgroup " + (cgroup if cgroup in ("v1", "v2") else ops_probe.UNKNOWN),
        ),
    ]
    for group in groups[:BUNDLE_GROUPS]:
        path = (
            "기타경로"
            if group.path == ops_probe.OTHER_PATH
            else group.path
            if group.path in ops_probe.HEALTH_PATHS
            else hide()
        )
        agent = ops_probe.public_agent(group.agent)
        codes = screen._codes(found, group)
        lines.append(
            cells(
                f"검사 {path}",
                f"횟수 {group.count:,}",
                f"간격 {screen.interval_text(group.interval)}",
                f"꼴 {agent if agent in agents else hide()}",
                f"응답 {codes if _CODES.fullmatch(codes) else hide()}",
                f"실패 {group.failures:,}",
            )
        )
    if not groups:
        lines.append("검사 안옴")
    labels = set(ops_probe.ENDED_LABELS.values())
    for record in list(reversed(records))[:BUNDLE_WAITS]:
        label = ops_probe.ENDED_LABELS.get(record.ended, "")
        lines.append(
            cells(
                f"기다림 {clock(record.at)}",
                f"청한 {record.asked:,}초",
                f"기다린 {record.waited:.0f}초",
                f"끝 {label.replace(' ', '') if label in labels else hide()}",
            )
        )
    if not records:
        lines.append("기다림 없음")
    return tuple(lines)
