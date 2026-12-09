# Purpose: 새 서버 `/m` 아래에 모듈 화면만 싣는 Streamlit 손님을 늦게 붙이고 창 문서를 맞춘다.

"""모듈 창(R1 — 2026-12-01 「모듈 화면만 새 앱 안 창」, 12-02 R5 (가)).

설계 근거는 modules.md 4장 「가 — 같은 프로세스 · 하위 경로 · 창」 이다. 새 서버(Streamlit 없이
서는 Starlette 앱)가 주인이고, 모듈 화면만 싣는 Streamlit 앱(`st.App(module_window_page.py)`)이
`/m` 아래 손님이다 — 한 프로세스 · 한 포트 그대로(별도 프로세스는 쓰지 않는다, 아침 물음 m1 (a)).

- **늦게 붙인다.** 새 서버의 껍데기 · 창구는 Streamlit 없이 선다(`tests/test_web_server.py`). 이
  파일은 머리에서 Streamlit 을 들이지 않고, `/m` 의 첫 요청 때 `guest_app` 이 처음 들인다.
  Streamlit 런타임은 `st.App` 이 첫 http · websocket 요청에서 띄운다(붙인 앱의 자동 시작 —
  Streamlit 1.63 `starlette_app.App.__call__`).
- **창 문서에 뿌리 주소를 심는다.** Streamlit 프런트는 창 주소(`/m/mod-<id>-<slug>`)에서 서버
  뿌리를 어림해 `…/mod-<id>-<slug>/_stcore/health` 부터 두드린다(404 — 콘솔 오류 두 줄). 그래서
  모듈 화면 주소의 GET 은 Streamlit `index.html` 에 `window.__streamlit`(`BACKEND_BASE_URL` ·
  `MAIN_PAGE_BASE_URL` = 이 출처 + `/m`)을 심어 낸다. 창 안(부모가 있을 때)에서는 Streamlit 이
  화면을 바꿀 때 쓰는 `history.pushState` 를 `replaceState` 로 바꿔 둔다 — 창 안 기록이 브라우저
  탭 기록에 쌓이면 「뒤로」 한 번이 창만 되돌려 탭 줄과 어긋난다(기록은 새 화면 탭 줄이 맡는다).
  둘 다 문서에 없는 길이라 판올림마다 다시 본다(`streamlit>=1.63,<1.64`).
- **숨은 창은 자동 새로 고침을 멈춘다(C24 (가)).** `st.fragment(run_every=…)` 는 서버 시계가 아니라
  Streamlit 프런트의 `setInterval` 이 그 프래그먼트 회차를 청한다(1.63 `App.handleAutoRerun`).
  창 안에서는 그 시계(콜백이 `AUTO_RERUN_MARK` 를 부르는 것)만 감싸(`PAUSE_SCRIPT`), 창 요소가 숨은
  동안(`frameElement.hidden` — 새 화면이 탭을 떠나거나 그 모듈의 마지막 탭을 닫으면 단다) 회차를
  청하지 않고 거른 것만 적어 둔다. 창이 다시 보이면 새 화면이 `capaShown()` 을 불러 거른
  시계마다 한 번 바로 청하고, 그 뒤로는 제 간격대로 돈다 — 지금 앱이 떠난 화면을 돌리지 않다가
  돌아온 회차에서 이어 세는 것과 같은 값이다. 세션 · 연결 · 창 문서는 그대로라 숨겨 둔 값(C21)을
  잃지 않는다. 다른 시계는 건드리지 않는다. 이것도 문서에 없는 길이라 판올림마다 그 콜백 글을
  다시 본다(`tests/test_web_module_window.py`).
- **host-config 를 덮는다.** Streamlit 프런트는 `/_stcore/host-config` 의 `allowedOrigins` 에 든
  출처의 부모 메시지만 듣는다. 기본값은 Streamlit Cloud 출처 목록이다 — 새 서버는
  `/m/_stcore/host-config` 를 먼저 맞춰 **이 요청의 출처 하나**만 싣는다(부모가 화면 바꾸기
  `REQUEST_PAGE_CHANGE` 를 보낸다). Streamlit 설정 글이 권하는 길(「플랫폼이 host-config 경로를
  덮는다」)이다.
- **글꼴.** 서체 스타일의 상대 주소 `app/static/fonts/…` 는 창 문서 기준 `/m/app/static/…` 로
  풀린다 — 새 서버가 같은 저장소 `static/` 을 그 자리에도 내준다(`api.host`).
- **설정은 지금 입구와 같은 차례다**(`load_guest_settings` — 손님을 세우기 전에 한 번). 지금 입구
  (`streamlit run capa_server.py`)는 설정 칸 환경변수(이미지의 `STREAMLIT_*` — 오류 꼴 · 파일
  감시)를 CLI 가 옵션으로 바꿔 넘기고, 진입 파일 폴더(저장소 뿌리)의 `.streamlit/config.toml` 을
  읽는다. 새 서버는 CLI 를 거치지 않으므로 같은 `streamlit run` 명령의 옵션 해석으로 값을 받고 진입
  파일 자리를 지금 입구의 것으로 둔다 — 띄운 폴더와 상관없이 같은 값이다. 어두운 테마는 창 주소
  `embed_options=dark_theme` 이 `[theme.dark]` 를 쓴다.

창 안 모양 — `WINDOW_STYLE` 은 창 문서의 본문 칸 여백을 새 화면 칸(`.capa-screen`)과 같게 둔다.
그 밖(위젯 · 색 · 글꼴)은 지금 앱과 같은 Streamlit 이 그린다.

**운영 꼴(통합인증 켜짐 — 장부 I1).** 손님은 새 서버와 같은 프로세스 · 같은 포트라 따로 문을 달지
않는다.

- **문지기는 바깥 하나다.** 통합인증 문지기(`auth.gate.SsoGate`)는 새 서버 앱 전체를 감싸므로
  `/m` 아래 http(화면 문서 · host-config · 정적 · `_stcore`)와 websocket(`/m/_stcore/stream`)을
  함께 덮는다. 공개 경로는 `/_stcore/health` 정확 일치뿐이라 `/m/_stcore/*` 도 쿠키가 있어야
  지나고, 창은 같은 출처라 쿠키가 실린다. 문지기가 websocket 메시지마다 신원을 다시 보므로 손님에
  둘째 벽을 두지 않는다(`tests/test_module_window_ops.py` 가 문지기를 감싼 꼴로 잰다).
- **손님 회차의 감사 행위자**(`guest_actor`). 새 서버의 행위자 해석기는 요청 칸(`ContextVar`)을
  읽는데, 손님 회차는 Streamlit 스크립트 스레드라 그 칸이 비어 모듈 올리기 · 조회 줄의 「누가」
  가 빈다. 손님 회차일 때만 지금 앱 해석기(`components/audit_actor.resolve` — 이 연결의 쿠키를
  지금 다시 검증)를 부른다. 새 서버가 꽂는 해석기를 `with_guest` 로 감싸면 된다 — 요청 칸이
  먼저다. Streamlit 이 아직 서지 않았으면(손님이 뜨기 전) 아무것도 들이지 않고 None 이다.
- **세션 시작 줄은 창마다 남기지 않는다.** 창(iframe)마다 Streamlit 세션이 서지만 그 창은 바깥 탭
  안이다 — 「세션 시작」 은 바깥 탭이 한 번 남긴다. 지금 앱도 모듈 화면은 앱 세션 하나 안이라 줄이
  하나다.
- **띠는 바깥 틀 하나다.** host-config 의 `blockErrorDialogs` 를 켜 창 안 Streamlit 이 제 오류
  창(영어 「Connection error」 등)을 띄우지 않고 부모에게 알리게 한다(`CLIENT_ERROR_DIALOG` ·
  연결 끊김 · 다시 붙음 메시지). 바깥 틀이 그것을 받아 제 띠로 넘긴다(`ModuleWindows.tsx`).
- **창 안 입력도 로그인 연장에 센다.** 창 문서의 사람 입력은 부모 문서까지 오르지 않는다 — 바깥
  틀이 창 문서의 입력을 듣고 제 연장 판정에 넘긴다(`ModuleWindows.tsx` `MODULE_INPUT_EVENT`).
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Callable
from pathlib import Path, PurePath
from typing import TYPE_CHECKING, Any, Final

from starlette.responses import HTMLResponse
from starlette.types import Receive, Scope, Send

from capa_simulation import settings

if TYPE_CHECKING:
    from capa_simulation.audit.recorder import Actor

PREFIX: Final = "/m"
SCRIPT: Final = settings.PROJECT_ROOT / "src" / "capa_simulation" / "module_window_page.py"
# 지금 입구의 진입 파일(시작 스크립트 `APP_ENTRY` 와 같은 파일 — 시험이 맞댄다). 손님 설정은 이
# 파일 폴더의 `.streamlit/` 을 진입 파일 자리 설정으로 본다.
CURRENT_ENTRY: Final = settings.PROJECT_ROOT / "capa_server.py"
EMPTY_TEXT: Final = "켜진 모듈이 없습니다."
EMPTY_PATH: Final = "empty"
# 모듈 화면 주소 꼴 — `module_registry.page_url_path`(`mod-<id>-<slug>`)와 같은 낱말 규칙.
_WORD: Final = r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*"
PAGE_ADDRESS: Final = re.compile(rf"mod-{_WORD}-{_WORD}")
# 창 문서 안 본문 칸 — 새 화면 칸(`frontend/src/styles/shell.css` `.capa-screen`)과 같은 여백 ·
# 폭 상한 없음. 좁은 창(768px 미만)은 새 화면 칸과 같은 12px 16px 32px.
WINDOW_STYLE: Final = (
    "<style>"
    '[data-testid="stMainBlockContainer"]{padding:16px 20px 40px;max-width:none}'
    "@media (max-width:767.98px){"
    '[data-testid="stMainBlockContainer"]{padding:12px 16px 32px}}'
    "</style>"
)
# 자동 새로 고침 시계 표지 — Streamlit 1.63 `App.handleAutoRerun` 이 `setInterval` 에 넘기는
# 콜백이 부르는 이름(`this.widgetMgr.sendUpdateWidgetsMessage(<프래그먼트>, true)`).
AUTO_RERUN_MARK: Final = "sendUpdateWidgetsMessage("
# 창이 숨은 동안 자동 새로 고침 시계만 거르는 감싸기(C24) — 숨은 동안 거른 시계는 창이 다시 보일 때
# 부모가 부르는 `capaShown()` 이 한 번씩 바로 돌린다. 다른 `setInterval` 은 그대로 넘긴다.
PAUSE_SCRIPT: Final = (
    "var w=window,si=w.setInterval,ci=w.clearInterval,beats={};"
    "w.setInterval=function(fn,ms){"
    "if(typeof fn!=='function'||String(fn).indexOf(" + json.dumps(AUTO_RERUN_MARK) + ")<0)"
    "return si.apply(w,arguments);"
    "var beat={fn:fn,missed:false},id=si(function(){var e=w.frameElement;"
    "if(e&&e.hidden){beat.missed=true;return}beat.missed=false;fn()},ms);"
    "beats[id]=beat;return id};"
    "w.clearInterval=function(id){delete beats[id];return ci.apply(w,arguments)};"
    "w.capaShown=function(){for(var id in beats){var b=beats[id];"
    "if(b.missed){b.missed=false;b.fn()}}};"
)
# 창 문서 `<head>` 맨 앞에 심는 글 — 뿌리 주소(출처는 브라우저가 채운다), 창 안(부모가 있을 때)
# 기록 막기와 숨은 동안 자동 새로 고침 거르기.
BASE_SCRIPT: Final = (
    "<script>(function(){var b=location.origin+" + json.dumps(PREFIX) + ";"
    "window.__streamlit={BACKEND_BASE_URL:b,MAIN_PAGE_BASE_URL:b};"
    "if(window.parent!==window){var h=window.history;"
    "h.pushState=function(s,t,u){return h.replaceState(s,t,u)};" + PAUSE_SCRIPT + "}})()</script>"
)

_GUEST: dict[str, Any] = {}


def ensure_modules_importable() -> None:
    """저장소 뿌리를 `sys.path` 끝에 둔다(없을 때만) — 모듈 도움 코드는 `from modules.<id> import …`
    로 들인다(지침서 3장). 지금 앱은 주 스크립트 폴더(저장소 뿌리)를 Streamlit 이 `sys.path` 에 넣어
    그 이름이 풀린다. 손님 주 스크립트는 `src/capa_simulation/` 에 있고 새 서버 진입은 `scripts/`
    라 따로 넣는다 — 끝에 붙여 다른 이름을 가리지 않는다."""
    import sys

    root = str(settings.PROJECT_ROOT)
    if root not in sys.path:
        sys.path.append(root)


def rooted_page(page: object) -> object:
    """모듈 코드가 `st.page_link` 에 준 저장소 상대 경로(`modules/<id>/…`)를 저장소 뿌리 기준 절대
    경로로 — 주소(`http…`) · 뿌리가 붙은 경로 · 경로가 아닌 값은 그대로다.

    뿌리가 붙었는지는 저장소 뿌리와 같은 꼴의 경로로 읽은 `anchor` 로 본다. Windows 에서
    `/abs/page.py` 는 드라이브가 없어 `is_absolute()` 가 거짓이라 뿌리 쪽 드라이브(`D:\\abs\\…`)로
    옮겨 붙었다 — 저장소 상대 경로가 아니므로 Streamlit 이 푸는 대로 둔다."""
    root: PurePath = settings.PROJECT_ROOT
    if isinstance(page, PurePath):
        page = str(page)
    if not isinstance(page, str) or "://" in page or type(root)(page).anchor:
        return page
    return str(root / page)


def _guest_run() -> bool:
    """지금 회차가 손님 주 스크립트(`SCRIPT`)의 회차인가 — 같은 프로세스의 다른 Streamlit
    회차(시험의 지금 앱 `app.py` 등)는 감싸기를 지나친다."""
    from streamlit.runtime.scriptrunner_utils.script_run_context import get_script_run_ctx

    ctx = get_script_run_ctx(suppress_warning=True)
    return ctx is not None and Path(ctx.main_script_path).resolve() == SCRIPT.resolve()


def root_page_links() -> None:
    """손님 회차의 `st.page_link` · 칸(`DeltaGenerator`)의 `page_link` 가 저장소 상대 경로를 저장소
    뿌리 기준으로 풀게 감싼다(한 번만 — 감싸기는 프로세스에 남지만 손님 회차에서만 경로를 바꾼다).
    지금 앱은 주 스크립트(`app.py`) 폴더가 저장소 뿌리라 그대로 풀리고, 손님 주 스크립트는
    `src/capa_simulation/` 에 있어 「Could not find page」 로 죽었다. 화면 등록은
    `module_window_page._absolute` 가 같은 뿌리로 하므로 모듈 화면 사이 링크가 선다.
    `st.switch_page` 는 지침서 M05 오류라 모듈이 쓰지 않는다(`st.page_link` 는 M05 경고)."""
    import streamlit as st
    from streamlit.delta_generator import DeltaGenerator

    original: Any = DeltaGenerator.page_link
    if getattr(original, "_capa_rooted", False):
        return

    def page_link(self: DeltaGenerator, page: Any, *args: Any, **kwargs: Any) -> Any:
        return original(self, rooted_page(page) if _guest_run() else page, *args, **kwargs)

    setattr(page_link, "_capa_rooted", True)  # noqa: B010 — 함수에 표지 칸
    setattr(DeltaGenerator, "page_link", page_link)  # noqa: B010 — 손님 회차의 칸 page_link
    st.page_link = st._main.page_link  # 모듈이 부르는 st.page_link 는 주 칸에 묶인 메서드다


def load_guest_settings(entry: Path = CURRENT_ENTRY) -> None:
    """손님 Streamlit 설정을 지금 입구(`streamlit run <entry>`)와 같은 차례로 세운다.

    설정 칸 환경변수(`STREAMLIT_<칸>` — 비밀 칸 밖)는 Streamlit 설정 모듈이 읽지 않고
    `streamlit run` 의 click 옵션(`envvar`)이 옵션 값으로 바꿔 넘긴다. 그래서 같은 명령의 문맥을
    세워(명령은 돌리지 않는다) 옵션 값을 받고, CLI 와 같은 `bootstrap.load_config_options` 로 다시
    읽는다 — 기본값 → `~/.streamlit` → 띄운 폴더 → 진입 파일 폴더의 `config.toml` → 비밀 칸
    환경변수 → 옵션(환경변수). 진입 파일 자리(`config._main_script_path`)는 `entry` 다 — `st.App`
    이 손님 주 스크립트 폴더(`src/capa_simulation/`)로 잡기 전에 둔다. CLI 줄의 `--server.port` 는
    손님에 뜻이 없어 싣지 않는다(포트는 새 서버 uvicorn 몫). click 은 코어 직접 의존이 아니라
    `click` 을 들이지 않고 Streamlit CLI 객체가 쥔 문맥 꼴(`context_class`)과 칸 종류
    (`param_type_name`)로 같은 일을 한다."""
    from streamlit import config
    from streamlit.web import bootstrap, cli

    config._main_script_path = str(entry)
    group = cli.main.context_class(cli.main, info_name="streamlit", **cli.main.context_settings)
    run = cli.main_run
    context = run.make_context("run", [str(entry)], parent=group)
    options = {param.name for param in run.params if param.param_type_name == "option"}
    bootstrap.load_config_options({k: v for k, v in context.params.items() if k in options})


def guest_app() -> Any:
    """모듈 창 손님 — 프로세스에 하나(`st.App` 은 한 프로세스에 주 스크립트 하나). 처음 부를 때
    Streamlit 을 들인다."""
    held = _GUEST.get("app")
    if held is None:
        import streamlit as st
        from streamlit import config

        # 설정을 먼저 다시 읽는다(앞서 세운 값을 걷으므로 아래 덮기보다 앞).
        load_guest_settings()
        # 저장소 `static/` 은 새 서버가 `/m/app/static` 에 내준다 — 손님 스크립트 옆에는 `static/`
        # 이 없어 Streamlit 정적 서빙을 켜 두면 기동 때 경고만 남는다.
        config.set_option("server.enableStaticServing", False, where_defined=__name__)
        ensure_modules_importable()
        held = st.App(str(SCRIPT))
        _GUEST["app"] = held
    return held


def page_document() -> str:
    """Streamlit `index.html` 의 `<head>` 맨 앞에 `BASE_SCRIPT` 를 심은 글(한 번 읽어 둔다)."""
    held = _GUEST.get("document")
    if held is None:
        import streamlit

        index = Path(streamlit.__file__).parent / "static" / "index.html"
        held = index.read_text(encoding="utf-8").replace("<head>", "<head>" + BASE_SCRIPT, 1)
        _GUEST["document"] = held
    return str(held)


def is_page_path(path: str) -> bool:
    """`/m` 뒤 한 마디가 모듈 화면 주소(또는 빈 자리 화면 · 뿌리)인가 — 그 GET 만 심은 문서를
    낸다."""
    rest = path.removeprefix(PREFIX).strip("/")
    return rest in ("", EMPTY_PATH) or PAGE_ADDRESS.fullmatch(rest) is not None


class Guest:
    """`/m` 붙임 자리 — 화면 주소 GET 은 심은 문서, 나머지(정적 · `_stcore` · websocket)는 손님."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            return
        # Starlette 붙임(`Mount`)은 `path` 를 온 주소 그대로 두고 `root_path` 만 늘린다.
        if (
            scope["type"] == "http"
            and scope["method"] in ("GET", "HEAD")
            and is_page_path(str(scope["path"]))
        ):
            response = HTMLResponse(page_document(), headers={"Cache-Control": "no-cache"})
            await response(scope, receive, send)
            return
        await guest_app()(scope, receive, send)


def host_config(origin: str) -> dict[str, Any]:
    """손님 host-config 답 — 지금 Streamlit 답의 칸 그대로에 출처만 `origin` 하나로 좁히고, 창 안
    오류 창은 띄우지 않고 부모에게 알린다(`blockErrorDialogs` — 띠는 바깥 틀 하나)."""
    return {
        "allowedOrigins": [origin],
        "useExternalAuthToken": False,
        "enableCustomParentMessages": False,
        "enforceDownloadInNewTab": False,
        "metricsUrl": "",
        "blockErrorDialogs": True,
        "resourceCrossOriginMode": None,
    }


def guest_actor() -> Actor | None:
    """손님 회차(모듈 화면 본문 · 콜백)의 감사 행위자 — 이 연결의 쿠키를 지금 다시 검증한 사람.

    손님 회차가 아니면(요청 처리 · 배경 스레드 · 같은 프로세스의 다른 Streamlit 회차) None 이다.
    Streamlit 이 아직 들어오지 않았으면 손님 회차도 없으므로 아무것도 들이지 않고 None 이다 — 새
    서버 껍데기 · 창구는 Streamlit 없이 선다. 검증은 지금 앱 해석기
    (`components/audit_actor.resolve`) 그대로다(통합인증 켜짐이 아니거나 쿠키가 유효하지 않으면
    None)."""
    if "streamlit" not in sys.modules or not _guest_run():
        return None
    from capa_simulation.components import audit_actor

    return audit_actor.resolve()


def with_guest(resolver: Callable[[], Actor | None]) -> Callable[[], Actor | None]:
    """새 서버 해석기 `resolver`(요청 칸)에 손님 회차 행위자를 잇는다 — `resolver` 가 None 일 때만
    `guest_actor` 를 묻는다. 감사 기록기에 꽂는 자리(`recorder.set_resolver`)는 새 서버 기동이다."""

    def resolve() -> Actor | None:
        found = resolver()
        return found if found is not None else guest_actor()

    return resolve
