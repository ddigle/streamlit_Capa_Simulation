# Purpose: 새 서버 모듈 창(R1) — `/m` 손님 경로 · 창 문서 · 상자 답 · 손님 본문을 지금 앱과 맞댄다.

"""모듈 창(R1 — 모듈 화면만 새 앱 안 창, 12-02 R5 (가)).

- 새 서버는 `/m` 아래에 모듈 화면만 싣는 Streamlit 손님(`module_window`)을 붙인다. 껍데기를 세우고
  손님 앞 경로(host-config)를 불러도 Streamlit 을 들이지 않는다(손님은 첫 손님 요청에 선다).
- 모듈 화면 주소의 GET 은 Streamlit `index.html` 에 뿌리 주소 · 창 안 기록 막기를 심은 문서다.
- 창 안에서는 창 요소가 숨은 동안 자동 새로 고침(`st.fragment(run_every)`) 시계만 거르고, 다시
  보일 때 거른 시계를 한 번 바로 돌린다(C24 (가)) — 감싸기의 거동은 node 로, 그 시계를 고르는 표지가
  지금 Streamlit 결과물의 `handleAutoRerun` 콜백에 그대로 있는지는 결과물 글로 본다(판올림 때 깨짐).
- 사이드바 「모듈」 상자(머리 「현황 요약」 = 모듈 색인 `app_pages/internal_modules.py`) 답은 창
  뿌리(`/m`)와 꺼진 모듈 주소 알림 글(지금 `missing_page` 함수 그대로)을 싣는다. 모듈 화면은 그
  상자 아래 화면이라 점검표에서는 모듈 색인 화면 몫이다.
- **지문 맞댐 몫**: 견본 모듈 화면 다섯(`tests/fixtures/modules` — demo_ok 둘 · demo_crash 둘 ·
  demo_keys 하나)을 지금 `app.py` 와 손님 스크립트(`module_window_page.py`)로 각각 돌려 본문
  요소(종류 · 글)와 키 알림(MO-02)이 같은지 본다 — 화면 값 창구가 아니라 같은 Streamlit 이 그리므로
  지문 등록표 대신 이 맞댐이 그 몫이다. `app.py` 를 먼저 돌려 오류 카드 복사 단추(Components v2)가
  다른 런타임에서 먼저 선언된 순서도 함께 본다(새 서버는 손님보다 먼저 같은 모듈을 들일 수 있다).
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from alert_marks import states
from asgi_driver import http
from child_env import narrow_child_env
from js_runner import run_js_json
from streamlit.testing.v1 import AppTest

from capa_simulation import module_registry, module_window, settings
from capa_simulation.api import host, internal_modules_view
from capa_simulation.components import diagnostic_copy

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = PROJECT_ROOT / "tests" / "fixtures" / "modules"
GUEST_SCRIPT = PROJECT_ROOT / "src" / "capa_simulation" / "module_window_page.py"
PAGES = {
    "mod-demo_ok-main": "tests/fixtures/modules/demo_ok/demo_ok_page.py",
    "mod-demo_ok-second": "tests/fixtures/modules/demo_ok/demo_ok_second.py",
    "mod-demo_crash-main": "tests/fixtures/modules/demo_crash/demo_crash_page.py",
    "mod-demo_crash-import": "tests/fixtures/modules/demo_crash/demo_crash_import.py",
    "mod-demo_keys-main": "tests/fixtures/modules/demo_keys/demo_keys_page.py",
}
INDEX = "<!doctype html><title>Capa</title><div id=root></div>"
# 진짜 복사 단추 — conftest 가 시험마다 대역으로 바꾸기 전(모듈을 읽는 때)의 것.
_REAL_COPY = diagnostic_copy._COPY


@pytest.fixture
def _fixtures(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv(module_registry.ROOT_ENV_VAR, str(FIXTURES))
    module_registry.clear_discovery_cache()
    yield
    module_registry.clear_discovery_cache()


@pytest.fixture
def www(tmp_path: Path) -> Path:
    root = tmp_path / "release"
    root.mkdir()
    (root / "index.html").write_text(INDEX, encoding="utf-8")
    return root


# ------------------------------------------------------------------ 경로


def test_the_guest_routes_stand_after_the_shell_and_before_the_screen_files(www: Path) -> None:
    app = host.create_host(www)
    paths = [getattr(route, "path", "") for route in app.routes]

    host_config = paths.index("/m/_stcore/host-config")
    assert paths.index("/m/app/static") > host_config
    assert paths.index("/m") > paths.index("/m/app/static")
    assert paths[-1] == ""  # 화면 결과물(`/`)이 맨 끝 — 손님 주소는 화면 껍데기로 떨어지지 않는다
    assert "/m/" in host.NO_FALLBACK_PREFIXES


def test_host_config_names_only_this_origin(www: Path) -> None:
    response = http(host.create_host(www), "GET", "/m/_stcore/host-config")

    assert response.status == 200
    assert response.header("cache-control") == "no-cache"
    body = json.loads(response.body)
    assert body["allowedOrigins"] == ["http://127.0.0.1:8581"]
    assert body["enableCustomParentMessages"] is False


def test_a_module_page_address_gets_the_streamlit_document_with_the_base_script(
    www: Path,
) -> None:
    response = http(host.create_host(www), "GET", "/m/mod-demo_ok-main?embed=true")

    assert response.status == 200
    assert response.header("cache-control") == "no-cache"
    document = response.text
    head = document.index("<head>")
    assert document.index(module_window.BASE_SCRIPT) == head + len("<head>")
    assert "BACKEND_BASE_URL:b,MAIN_PAGE_BASE_URL:b" in module_window.BASE_SCRIPT
    assert "h.pushState=function(s,t,u){return h.replaceState(s,t,u)}" in module_window.BASE_SCRIPT
    assert "./static/js/index." in document  # Streamlit 결과물은 창 문서 기준 상대 주소


# 창 문서 감싸기를 가짜 창(시계는 손으로 돌림)에서 돌리는 러너 — 표준 출력에 거동 줄을 JSON 으로.
_PAUSE_RUNNER = r"""
const timers = new Map(); let next = 1
const frame = { hidden: false }
const win = {
  location: { origin: 'http://127.0.0.1:8581' },
  history: { pushState() { return 'push' }, replaceState() { return 'replace' } },
  setInterval(fn, ms) { const id = next++; timers.set(id, fn); return id },
  clearInterval(id) { timers.delete(id) },
  frameElement: frame,
  parent: {},
}
win.window = win
new Function('window', 'location', SOURCE)(win, win.location)
let auto = 0, other = 0
const app = { widgetMgr: { sendUpdateWidgetsMessage() { auto++ } } }
const autoId = win.setInterval(() => { app.widgetMgr.sendUpdateWidgetsMessage('f', !0) }, 1000)
win.setInterval(() => { other++ }, 200)
const fire = () => { for (const fn of [...timers.values()]) fn() }
const out = []
fire(); fire(); out.push(['visible', auto, other])
frame.hidden = true; fire(); fire(); fire(); out.push(['hidden', auto, other])
frame.hidden = false; win.capaShown(); out.push(['shown', auto, other])
win.capaShown(); out.push(['shown again', auto, other])
fire(); out.push(['next tick', auto, other])
win.clearInterval(autoId); frame.hidden = true; fire(); frame.hidden = false; win.capaShown()
out.push(['cleared', auto, timers.size])
out.push(['history', win.history.pushState(null, '', '/x')])
process.stdout.write(JSON.stringify(out))
"""


def test_a_hidden_window_skips_only_the_auto_rerun_clock_and_runs_it_once_when_shown() -> None:
    """창 요소가 숨은 동안(`frameElement.hidden`) 자동 새로 고침 시계(콜백이 `AUTO_RERUN_MARK` 를
    부르는 것)는 회차를 청하지 않고, 다른 시계는 그대로 돈다. 다시 보이면 `capaShown()` 이 거른
    시계를 한 번만 바로 돌리고 그 뒤로는 제 간격대로다. 걷은 시계는 다시 돌리지 않는다."""
    source = module_window.BASE_SCRIPT.removeprefix("<script>").removesuffix("</script>")
    out = run_js_json(
        _PAUSE_RUNNER.replace("SOURCE", json.dumps(source)),
        what="test_a_hidden_window_skips_only_the_auto_rerun_clock_and_runs_it_once_when_shown",
    )

    assert out == [
        ["visible", 2, 2],
        ["hidden", 2, 5],
        ["shown", 3, 5],
        ["shown again", 3, 5],
        ["next tick", 4, 6],
        ["cleared", 4, 1],
        ["history", "replace"],
    ]
    # 감싸기는 창 안(부모가 있을 때)에서만 — 기록 막기와 같은 자리.
    inside = module_window.BASE_SCRIPT.index("if(window.parent!==window){")
    assert module_window.BASE_SCRIPT.index(module_window.PAUSE_SCRIPT) > inside


def test_the_streamlit_bundle_still_drives_run_every_with_the_marked_interval_callback() -> None:
    """감싸기는 Streamlit 1.63 결과물의 `handleAutoRerun` 이 `setInterval` 에 넘기는 콜백 글로 그
    시계를 고른다 — 그 콜백만 표지를 부르고(다른 `setInterval` 콜백에는 없다) 프래그먼트 회차를
    청하는 꼴이 그대로인지 본다. 판올림으로 깨지면 숨은 창이 다시 돈다(C24) — 감싸기를 다시 본다."""
    import streamlit

    js = Path(streamlit.__file__).parent / "static" / "static" / "js"
    bundles = sorted(js.glob("index.*.js"))
    text = "".join(path.read_text(encoding="utf-8") for path in bundles)
    callbacks = re.findall(r"setInterval\(\(\)=>\{([^{}]*)\}", text)
    marked = [body for body in callbacks if module_window.AUTO_RERUN_MARK in body]
    assert len(marked) == 1, marked
    # 프래그먼트 회차를 자동 새로 고침(isAutoRerun = !0)으로 청한다.
    assert re.search(re.escape(module_window.AUTO_RERUN_MARK) + r"\w+,!0\)$", marked[0]), marked
    handler = text.index("this.handleAutoRerun=")
    assert handler < text.index(marked[0]) < handler + 400


@pytest.mark.parametrize(
    ("path", "page"),
    [
        ("/m", True),
        ("/m/", True),
        ("/m/empty", True),
        ("/m/mod-demo_ok-main", True),
        ("/m/mod-demo_crash-import", True),
        ("/m/static/js/index.js", False),
        ("/m/_stcore/health", False),
        ("/m/favicon.png", False),
        ("/m/mod-Demo-main", False),
        ("/m/mod-demo_ok", False),
    ],
)
def test_only_page_addresses_get_the_planted_document(path: str, page: bool) -> None:
    assert module_window.is_page_path(path) is page


_GUARD = r"""
import sys
sys.path.insert(0, sys.argv[1])
from asgi_driver import http
from capa_simulation.api.host import create_host
app = create_host(__import__("pathlib").Path(sys.argv[2]))
for target in ("/m/_stcore/host-config", "/_stcore/health", "/api/v1/me"):
    http(app, "GET", target)
import capa_simulation.module_window
loaded = sorted(name for name in sys.modules if name.split(".")[0] == "streamlit")
print(",".join(loaded[:5]))
raise SystemExit(1 if loaded else 0)
"""


def test_the_guest_is_attached_without_streamlit_until_a_guest_request(www: Path) -> None:
    """껍데기를 세우고 host-config 덮개까지 불러도 Streamlit 이 없다 — 손님 문서 · 손님만 들인다."""
    result = subprocess.run(
        [sys.executable, "-c", _GUARD, str(PROJECT_ROOT / "tests"), str(www)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=120,
        env=narrow_child_env({"PYTHONPATH": str(PROJECT_ROOT / "src")}),
    )

    assert result.returncode == 0, result.stdout + result.stderr


_LIMITER = r"""
import asyncio
import sys
from pathlib import Path

from anyio import to_thread

sys.path.insert(0, sys.argv[2])
from capa_simulation.api.host import create_host
from run_web_server import thread_limit


async def call(app, path):
    sent = []
    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET",
        "scheme": "http", "path": path, "raw_path": path.encode(), "root_path": "",
        "query_string": b"", "headers": [(b"host", b"127.0.0.1:8799")],
        "client": ("127.0.0.1", 1), "server": ("127.0.0.1", 8799),
    }

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    await app(scope, receive, send)
    return next(m["status"] for m in sent if m["type"] == "http.response.start")


async def main():
    app = create_host(Path(sys.argv[1]), lifespan=thread_limit)
    seen = []
    async with app.router.lifespan_context(app):
        seen.append(to_thread.current_default_thread_limiter().total_tokens)
        assert await call(app, "/api/v1/me") == 200
        seen.append(to_thread.current_default_thread_limiter().total_tokens)
        assert await call(app, "/m/_stcore/health") == 200
        seen.append(to_thread.current_default_thread_limiter().total_tokens)
    print(",".join(str(value) for value in seen))


asyncio.run(main())
"""


def test_the_first_guest_request_leaves_the_core_thread_limit_alone(www: Path) -> None:
    """새 서버 진입(`run_web_server`)은 기동 때 스레드 풀 상한(anyio 기본 limiter)을
    `THREAD_TOKENS` 로 정하고(수명 훅), 모듈 창 손님(Streamlit)이 처음 뜨며 다시 세우는 값도 그것과
    같다 — 코어 창구의 동시 처리 폭이 「기동 뒤 누가 모듈 창을 열었는가」 에 기대지 않는다(지금
    Streamlit 앱과 같은 값)."""
    from streamlit.web.server.starlette.starlette_server_config import (
        ANYIO_STATIC_FILE_THREAD_TOKENS,
    )

    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
    import run_web_server

    assert run_web_server.THREAD_TOKENS == ANYIO_STATIC_FILE_THREAD_TOKENS
    result = subprocess.run(
        [sys.executable, "-c", _LIMITER, str(www), str(PROJECT_ROOT / "scripts")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=180,
        env=narrow_child_env({"PYTHONPATH": str(PROJECT_ROOT / "src")}),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    tokens = str(run_web_server.THREAD_TOKENS)
    assert result.stdout.strip().splitlines()[-1] == ",".join([tokens] * 3), result.stdout


def test_module_page_links_resolve_from_the_repository_root(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """손님 회차의 `st.page_link` · 칸 `page_link` 는 저장소 상대 경로를 저장소 뿌리 기준으로 푼다 —
    지금 앱(주 스크립트가 저장소 뿌리)과 같은 링크가 손님에서도 선다. 주소 · 절대 경로는 그대로다.
    손님 스크립트가 회차마다 이 감싸기를 건다."""
    import streamlit as st
    from streamlit.delta_generator import DeltaGenerator

    seen: list[object] = []
    guest = [True]
    monkeypatch.setattr(st, "page_link", st.page_link)
    monkeypatch.setattr(
        DeltaGenerator, "page_link", lambda self, page, *args, **kwargs: seen.append(page)
    )
    monkeypatch.setattr(module_window, "_guest_run", lambda: guest[0])
    module_window.root_page_links()
    module_window.root_page_links()
    st.page_link("modules/demo_ok/demo_ok_second.py", label="둘째")
    st.page_link(Path("modules/demo_ok/demo_ok_page.py"))
    st.page_link("https://example.com/x", label="밖")
    st.page_link("/abs/page.py")
    # 손님이 아닌 회차(같은 프로세스의 지금 앱 시험 등)는 그대로 넘긴다.
    guest[0] = False
    st.page_link("app_pages/home.py")
    root = PROJECT_ROOT
    assert seen == [
        str(root / "modules/demo_ok/demo_ok_second.py"),
        str(root / "modules/demo_ok/demo_ok_page.py"),
        "https://example.com/x",
        "/abs/page.py",
        "app_pages/home.py",
    ]
    assert "root_page_links()" in GUEST_SCRIPT.read_text(encoding="utf-8")


def test_rooted_page_leaves_windows_anchored_paths_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    """Windows 꼴 저장소 뿌리(`D:\\…`)에서 — 저장소 상대 경로(나눔 `/` · `\\` 둘 다)만 뿌리에 붙이고
    뿌리가 붙은 경로(`/abs` · `\\abs` · 드라이브 · UNC)와 주소는 그대로 둔다. Windows 의
    `Path("/abs/page.py").is_absolute()` 는 드라이브가 없어 거짓이다 — 리눅스에서 그 꼴을
    흉내 낸다."""
    from pathlib import PureWindowsPath

    monkeypatch.setattr(settings, "PROJECT_ROOT", PureWindowsPath("D:/a/_temp/repo"))
    anchored = [
        "/abs/page.py",
        r"\abs\page.py",
        r"C:\other\page.py",
        "C:page.py",
        r"\\server\share\page.py",
        "https://example.com/x",
    ]
    assert [module_window.rooted_page(page) for page in anchored] == anchored
    pages = r"D:\a\_temp\repo\modules\demo_ok"
    assert module_window.rooted_page("modules/demo_ok/demo_ok_second.py") == (
        pages + r"\demo_ok_second.py"
    )
    assert module_window.rooted_page(r"modules\demo_ok\demo_ok_page.py") == (
        pages + r"\demo_ok_page.py"
    )
    assert module_window.rooted_page(PureWindowsPath("modules/demo_ok/demo_ok_page.py")) == (
        pages + r"\demo_ok_page.py"
    )


# ------------------------------------------------------------------ 모듈 상자 답


def test_the_module_box_carries_the_window_base_and_the_off_module_texts(_fixtures: None) -> None:
    from capa_simulation.components.missing_page import missing_text

    box = internal_modules_view.shell_box()

    assert box["window"] == {"base": "/m"}
    assert [page["href"] for page in box["box"]["pages"]] == list(PAGES)
    assert {page["wip_title"] for page in box["box"]["pages"]} == {"구현 중"}
    # 탭 이름 · 아이콘은 지금 탭 줄과 같다 — 「 (구현중)」 을 뗀 이름(구현 중은 곁 표지가
    # 말함) · extension(지금 page_tabs.tab_label · tab_icon — test_page_tabs 의 모듈 탭 단언, B1).
    from capa_simulation.components.page_tabs import tab_icon
    from capa_simulation.navigation import module_page_specs
    from capa_simulation.page_tabs_state import tab_label

    specs = {spec.href: spec for spec in module_page_specs()}
    for page in box["box"]["pages"]:
        spec = specs[page["href"]]
        assert (page["tab_label"], page["icon"]) == (tab_label(spec), tab_icon(spec))
        assert "(구현중)" not in page["tab_label"]
    off = box["off"]
    assert set(off) == {"demo_off", "demo_future_api"}
    for module_id, texts in off.items():
        address = f"mod-{module_id}-main"
        short, full = missing_text(address)
        assert texts["short"] == short
        assert texts["full"].replace("{path}", address) == full


def test_every_module_switched_off_hides_the_box_and_every_address_tells_its_module(
    monkeypatch: pytest.MonkeyPatch, _fixtures: None
) -> None:
    from capa_simulation.components.missing_page import missing_text

    monkeypatch.setenv(module_registry.DISABLED_ENV_VAR, "*")
    module_registry.clear_discovery_cache()
    box = internal_modules_view.shell_box()

    assert box["box"] is None and box["window"] == {"base": "/m"}
    assert set(box["off"]) == {"demo_ok", "demo_crash", "demo_keys", "demo_off", "demo_future_api"}
    assert box["off"]["demo_ok"]["short"] == missing_text("mod-demo_ok-main")[0]


def test_the_repository_root_is_appended_once_for_module_helper_imports(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    before = [entry for entry in sys.path if entry != str(PROJECT_ROOT)]
    monkeypatch.setattr(sys, "path", list(before))

    module_window.ensure_modules_importable()
    module_window.ensure_modules_importable()

    assert sys.path == [*before, str(PROJECT_ROOT)]


def test_without_modules_the_box_is_absent_but_the_window_base_stays(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv(module_registry.ROOT_ENV_VAR, str(tmp_path / "none"))
    module_registry.clear_discovery_cache()
    try:
        assert internal_modules_view.shell_box() == {
            "box": None,
            "window": {"base": "/m"},
            "off": {},
            "blocks": {},
        }
    finally:
        module_registry.clear_discovery_cache()


# ------------------------------------------------------------------ 손님 화면 본문 = 지금 앱


@pytest.fixture
def _current_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AppTest:
    """빈 DuckDB 를 보는 지금 `app.py`(`test_module_runtime._app` 과 같은 대역)."""
    import capa_simulation.components.horizontal_scrollbar as horizontal_scrollbar
    import capa_simulation.components.intro_overlay as intro_overlay
    import capa_simulation.components.intro_summary as intro_summary
    import capa_simulation.components.month_range_picker as month_range_picker
    import capa_simulation.settings as settings

    monkeypatch.setattr(settings, "DUCKDB_PATH", tmp_path / "scenario.duckdb")
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", tmp_path / "equipment.duckdb")
    monkeypatch.setattr(horizontal_scrollbar, "render_horizontal_scrollbar", lambda *a, **k: None)
    monkeypatch.setattr(intro_overlay, "render_intro_overlay", lambda: None)
    monkeypatch.setattr(intro_summary, "_SUMMARY", lambda **kwargs: None)
    monkeypatch.setattr(
        month_range_picker, "_MONTH_RANGE_APPLY", lambda **kwargs: SimpleNamespace(apply=None)
    )
    return AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=300)


def _body(node: Any, out: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """본문 요소 차례 — (종류, 글). 칸 · 껍데기 스타일 · 컴포넌트 같은 글 없는 요소는 건너뛴다."""
    for child in getattr(node, "children", {}).values():
        kind = type(child).__name__
        text = None
        for name in ("value", "label"):
            value = getattr(child, name, None)
            if isinstance(value, str | int | float):
                text = str(value)
                break
        if kind not in ("Block", "UnknownElement", "Column") and text is not None:
            out.append((kind, text))
        _body(child, out)
    return out


def _key_alerts(app: AppTest) -> list[tuple[str, str]]:
    return [
        (str(note.get("full")), str(note.get("href")))
        for note in states(app, "MO-02")
        if note.get("active")
    ]


def test_every_demo_page_draws_the_same_body_in_the_window_as_in_the_current_app(
    _current_app: AppTest, _fixtures: None
) -> None:
    """견본 모듈 화면 다섯을 지금 `app.py` 와 손님 스크립트로 돌리면 본문 요소(종류 · 글)와 키
    알림(MO-02)이 같고, 손님 첫 화면은 빈 자리 한 줄이다. 「하나 더」 를 누르면 두 쪽 모두 1 이
    선다."""
    current = _current_app.run()
    assert not current.exception
    guest = AppTest.from_file(str(GUEST_SCRIPT), default_timeout=120).run()
    assert not guest.exception
    assert [str(caption.value) for caption in guest.caption] == [module_window.EMPTY_TEXT]

    for address, page in PAGES.items():
        current.switch_page(page).run()
        guest.switch_page(str(PROJECT_ROOT / page)).run()
        assert not current.exception and not guest.exception, address
        want = _body(current.main, [])
        assert want, address
        assert _body(guest.main, []) == want, address
        assert _key_alerts(guest) == _key_alerts(current), address

    # 손님 화면도 같은 세션 칸을 쓴다 — 단추를 누르면 같은 수가 오른다.
    for app, page in (
        (current, PAGES["mod-demo_ok-main"]),
        (guest, str(FIXTURES / "demo_ok" / "demo_ok_page.py")),
    ):
        app.switch_page(page).run()
        next(button for button in app.button if button.label == "하나 더").click().run()
        assert [str(metric.value) for metric in app.metric] == ["1"]


def test_the_failure_card_and_the_key_alert_stand_in_the_window(_fixtures: None) -> None:
    """창 안에서도 패키지가 없는 화면은 오류 카드(「담당자용 진단」 에 ModuleNotFoundError · 패키지
    이름)로 서고, 접두 없는 키를 만든 화면은 그 화면 주소를 단 MO-02 알림 표지를 낸다."""
    from capa_simulation.components.module_failure_card import DIAGNOSTIC_LABEL

    guest = AppTest.from_file(str(GUEST_SCRIPT), default_timeout=120).run()
    guest.switch_page(str(FIXTURES / "demo_crash" / "demo_crash_import.py")).run()

    assert not guest.exception
    assert any("화면에 오류가 났습니다" in str(error.value) for error in guest.error)
    diagnostics = "\n".join(
        str(code.value)
        for box in guest.expander
        if box.label == DIAGNOSTIC_LABEL
        for code in box.code
    )
    assert "ModuleNotFoundError" in diagnostics and "demo_not_installed_package" in diagnostics

    guest.switch_page(str(FIXTURES / "demo_keys" / "demo_keys_page.py")).run()
    alerts = _key_alerts(guest)
    assert len(alerts) == 1 and "plain_key" in alerts[0][0]
    assert alerts[0][1] == "mod-demo_keys-main"


def test_the_copy_button_declared_before_the_guest_runtime_still_stands_in_the_window(
    monkeypatch: pytest.MonkeyPatch, _fixtures: None
) -> None:
    """복사 단추 모듈은 이 시험 프로세스에서 손님 런타임보다 먼저 들였다(새 서버가 Admin · 멈춤 판
    창구로 먼저 들이는 꼴) — 손님이 제 등록부에 다시 선언하지 않으면 「not registered」 로 카드째
    넘어진다."""
    monkeypatch.setattr(diagnostic_copy, "_COPY", _REAL_COPY)
    guest = AppTest.from_file(str(GUEST_SCRIPT), default_timeout=120).run()
    guest.switch_page(str(FIXTURES / "demo_crash" / "demo_crash_page.py")).run()

    assert not guest.exception, [element.message for element in guest.exception]
    assert any("화면에 오류가 났습니다" in str(error.value) for error in guest.error)


def _module_level_registration(path: Path, target: str | None = None) -> ast.Call:
    """`path` 머리의 Components v2 등록 대입 하나(`X = st.components.v2.component(…)`) — `target` 을
    주면 그 이름에 대입한 것만 센다(주인 파일에는 손님이 다시 선언하지 않는 등록도 있다)."""
    found = [
        statement.value
        for statement in ast.parse(path.read_text(encoding="utf-8")).body
        if isinstance(statement, ast.Assign)
        and isinstance(statement.value, ast.Call)
        and ast.unparse(statement.value.func).endswith("components.v2.component")
        and (target is None or [ast.unparse(name) for name in statement.targets] == [target])
    ]
    assert len(found) == 1, path
    return found[0]


def test_the_guest_redeclares_the_copy_button_under_the_owner_name_and_text() -> None:
    """손님 스크립트의 복사 단추 다시 선언은 주인(`components/diagnostic_copy.py` 머리 등록)과 같은
    이름 · 같은 글이다 — 이름이 갈리면 먼저 들인 쪽 단추가 손님 등록부에서 제 이름을 찾지 못한다(위
    시험이 그 거동을 본다). 이름 글자는 두 벌이라 여기서 맞댄다 — 주인이 이름 상수를 내주면 손님이
    그것을 읽고 이 맞댐은 걷는다."""
    owner = _module_level_registration(Path(diagnostic_copy.__file__), "_COPY")
    guest_tree = ast.parse(GUEST_SCRIPT.read_text(encoding="utf-8"))
    guest = _module_level_registration(GUEST_SCRIPT)
    names = {
        statement.target.id: statement.value
        for statement in guest_tree.body
        if isinstance(statement, ast.AnnAssign)
        and isinstance(statement.target, ast.Name)
        and statement.value is not None
    }
    guest_name = guest.args[0]
    if isinstance(guest_name, ast.Name):
        guest_name = names[guest_name.id]

    assert isinstance(owner.args[0], ast.Constant) and isinstance(guest_name, ast.Constant)
    assert guest_name.value == owner.args[0].value
    texts = {keyword.arg: ast.unparse(keyword.value) for keyword in guest.keywords}
    assert texts == {part: f"diagnostic_copy._{part.upper()}" for part in ("html", "css", "js")}
    assert {keyword.arg: ast.unparse(keyword.value) for keyword in owner.keywords} == {
        part: f"_{part.upper()}" for part in ("html", "css", "js")
    }
