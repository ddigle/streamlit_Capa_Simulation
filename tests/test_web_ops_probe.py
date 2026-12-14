# Purpose: 새 서버 Admin 「운영 탐침」 — C-DEP 새 입구에만 탐침이 붙고, 면 값 · 브라우저 재기 모듈 ·
# 전달 묶음 칸이 지금 탐침과 같은 뜻이며 보낸 곳 · 사내 검사기 이름 · 꼴 밖 낱말을 싣지 않는지 본다.

"""새 서버 「운영 탐침」(`api.ops_probe_view` — 보드 답 MB-ADMIN ①). 값은 모두 합성이다.

- 붙이기: `build_host(probe=True)`(C-DEP 새 입구 `cdep_entry.build_app`)만 창구 넷 · 상태 검사
  감싸개를 붙이고, 감싸개는 문지기 바깥이라 문지기의 답 코드를 적는다. 시험 빌드는 붙이지 않는다.
- 면: 붙인 서버의 실제 개발자만 `visible` — 표는 화면 꼴(보낸 곳 · UA 꼴 그대로), 「복사」 글 ·
  한 줄 「검사」 칸은 보낸 곳 없이 UA 를 알려진 이름 · 「기타」 로(지금 펼침 함수 그대로).
- 모듈: 지금 펼침 등록 js 그대로 + `handoffTokens` 하나. node 로 돌려 낸 낱말 넷을 서버가 받아 다시
  지은 한 줄이 지금 js `oneLine` 과 글자까지 같다.
- 전달 묶음: 낱말 넷은 정한 꼴만(어긋나면 가림), 운영 탐침 칸은 보낸 곳 · 사내 UA 이름이 없다.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from js_runner import run_js_json

from capa_simulation import ops_probe, settings
from capa_simulation.api import calc_entry, handoff_bundle, ops_probe_view, session_gate
from capa_simulation.api.host import build_host, create_host, prepare_host
from capa_simulation.auth import names

V = "/api/v1"
BLOCK = "admin_area/ops_probe"
SOURCE = "10.20.30.40"
INTERNAL_AGENT = "DemoWatch-Agent"


@pytest.fixture(autouse=True)
def _fresh_probe() -> Iterator[None]:
    ops_probe.reset()
    yield
    ops_probe.reset()
    ops_probe_view.mark_routed(False)


@pytest.fixture
def folder(tmp_path: Path) -> Iterator[Path]:
    from capa_simulation.persistence.cache import get_scenario_repository

    data = tmp_path / "db"
    data.mkdir()
    get_scenario_repository(str((data / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    yield data
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _plant_ring() -> None:
    """상태 검사 고리 — 보낸 곳(사내 주소 꼴)과 알려진 이름 밖 UA 를 심는다."""
    for moment, agent, status in (
        (1_000.0, "kube-probe", 200),
        (1_010.0, "kube-probe", 200),
        (1_020.0, INTERNAL_AGENT, 503),
    ):
        path = "/_stcore/health" if agent == "kube-probe" else ops_probe.OTHER_PATH
        hit = ops_probe.ProbeHit(moment, "GET", path, agent, None, SOURCE)
        ops_probe.note_hit(hit, status)
    ops_probe._note_wait(60, 60.2, ops_probe.ENDED_GONE)


# --------------------------------------------------------------------------- 붙이기
def test_only_the_probe_build_carries_the_four_routes_and_the_recorder(
    folder: Path, tmp_path: Path
) -> None:
    """C-DEP 새 입구 꼴(`probe=True`)은 창구 넷이 `/capa` 404 앞에 서고(꺼짐은 지금처럼 403), 상태
    검사 요청을 고리에 적는다. 시험 빌드는 404 이고 적지 않으며, 세울 때마다 붙였는지를 적는다."""
    plan = prepare_host(data_dir=folder)
    probed = build_host(plan, tmp_path / "www", probe=True)
    assert ops_probe_view.routed()
    answer = http(probed, "GET", ops_probe.INSTANCE_PATH)
    assert answer.status == 403 and answer.body == ops_probe.FORBIDDEN.encode()
    http(probed, "GET", names.HEALTH_PATH, headers={"user-agent": "kube-probe/1.29"})
    (hit,) = ops_probe.hits()
    assert (hit.path, hit.agent, hit.status) == (names.HEALTH_PATH, "kube-probe", 200)

    ops_probe.reset()
    plain = build_host(prepare_host(data_dir=folder), tmp_path / "www", probe=False)
    assert not ops_probe_view.routed()
    assert http(plain, "GET", ops_probe.INSTANCE_PATH).status == 404
    http(plain, "GET", names.HEALTH_PATH, headers={"user-agent": "kube-probe/1.29"})
    assert ops_probe.hits() == ()


def test_the_recorder_sits_outside_the_session_gate(folder: Path, tmp_path: Path) -> None:
    """통합인증 켜짐 — 감싸개가 문지기 바깥이라 쿠키 없는 검사의 `/` 는 문지기 답 코드(로그인 쪽)로
    적힌다(지금 진입 파일 차례와 같다)."""
    from sso_support import use_config

    use_config()
    try:
        plan = prepare_host(data_dir=folder, cdep=True)
        app = build_host(
            plan,
            tmp_path / "www",
            sso_routes=session_gate.sso_routes(),
            sso_middleware=session_gate.sso_middleware(),
            probe=True,
        )
        answer = http(app, "GET", "/", headers={"user-agent": "kube-probe/1.29"})
        (hit,) = ops_probe.hits()
        assert answer.status != 200 and hit.status == answer.status
    finally:
        from capa_simulation.auth import runtime

        runtime.reset()


def test_a_real_developer_cookie_opens_the_windows_the_pane_and_the_module(
    folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """통합인증 켜짐 · 개발자 쿠키만(탭 · 계정 머리 없이 — 브라우저 `import()` 와 탐침 fetch 꼴)으로
    새 입구 꼴 앱의 창구 넷 · 면 값 · 모듈이 모두 열린다. 개발자 아닌 쿠키는 창구 403 · 면 없음."""
    import asyncio
    import time

    from asgi_driver import websocket_connect
    from sso_support import LOGINID, OTHER_LOGINID, use_config

    from capa_simulation.auth import runtime
    from capa_simulation.auth.tokens import issue_session

    clock = [1000.0]

    async def _sleep(seconds: float) -> None:
        clock[0] += seconds
        await asyncio.sleep(0)

    monkeypatch.setattr(ops_probe, "_sleep", _sleep)
    monkeypatch.setattr(ops_probe, "_clock", lambda: clock[0])
    cfg = use_config()

    def cookie(loginid: str) -> dict[str, str]:
        token, _ = issue_session(cfg, loginid=loginid, name=None, dept=None, now=int(time.time()))
        return {"cookie": f"{cfg.session_cookie}={token}"}

    try:
        app = build_host(
            prepare_host(data_dir=folder, cdep=True),
            tmp_path / "www",
            sso_routes=session_gate.sso_routes(),
            sso_middleware=session_gate.sso_middleware(),
            probe=True,
        )
        dev, other = cookie(LOGINID), cookie(OTHER_LOGINID)
        for path in (ops_probe.INSTANCE_PATH, ops_probe.HEADERS_PATH):
            answer = http(app, "GET", path, headers=dev)
            assert answer.status == 200 and answer.header(ops_probe.MARK_HEADER) == "1", path
            assert http(app, "GET", path, headers=other).status == 403
        waited = http(app, "GET", f"{ops_probe.WAIT_PATH}?s=1&tab=tab0synthetic01", headers=dev)
        assert waited.status == 200 and json.loads(waited.body)["ended"] == "done"
        assert [record.asked for record in ops_probe.wait_records()] == [1]
        origin = {**dev, "origin": cfg.public_url.rstrip("/")}
        assert websocket_connect(app, ops_probe.SOCKET_PATH, headers=origin) == "accepted"

        pane = json.loads(http(app, "GET", V + "/admin/ops-probe", headers=dev).body)
        section = pane["data"]["blocks"][BLOCK]
        assert section["visible"] is True
        module = http(app, "GET", V + section["runner"]["module"], headers=dev)
        assert module.status == 200 and b"export function handoffTokens()" in module.body
        hidden = json.loads(http(app, "GET", V + "/admin/ops-probe", headers=other).body)
        assert hidden.get("data") is None or hidden["data"]["blocks"][BLOCK] == {"visible": False}
    finally:
        runtime.reset()


def test_the_cdep_entry_builds_with_the_probe() -> None:
    """새 입구 앱 세우기는 탐침을 고른다(시험 빌드 입구 `create_host` 는 고르지 않는다)."""
    import inspect

    from capa_simulation.api import cdep_entry

    assert "probe=True" in inspect.getsource(cdep_entry.build_app)
    assert "probe" not in inspect.signature(create_host).parameters


# --------------------------------------------------------------------------- 면
def test_the_pane_stands_only_for_a_real_developer_of_a_probed_server(
    folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.api import admin_walls

    app = create_host(tmp_path / "www", data_dir=folder)

    def shown() -> dict[str, Any]:
        answer = json.loads(http(app, "GET", V + "/admin/ops-probe").body)
        block: dict[str, Any] = answer["data"]["blocks"][BLOCK]
        return block

    assert shown() == {"visible": False}
    ops_probe_view.mark_routed(True)
    assert shown() == {"visible": False}
    monkeypatch.setattr(admin_walls, "real_developer", lambda: True)
    assert shown()["visible"] is True
    ops_probe_view.mark_routed(False)
    assert shown() == {"visible": False}


def test_the_pane_and_the_module_refuse_below_developer_with_admin_locked(
    folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """두 창구(면 값 · 모듈)는 Admin 잠금을 스스로 본다 — 열람 등급이면 면이 설 서버(보임 참)여도
    403 `admin_locked` 이고, 막힌 읽기마다 감사 한 줄(다른 Admin 읽기 거절과 같은 사건)."""
    from capa_simulation.audit import recorder
    from capa_simulation.auth import grades, request_context

    app = create_host(tmp_path / "www", data_dir=folder)
    monkeypatch.setattr(ops_probe_view, "visible", lambda: True)
    events: list[str] = []
    monkeypatch.setattr(recorder, "record", lambda ev, **_kw: events.append(ev))
    module = ops_probe_view.module_path(ops_probe_view.module_digest())
    grades.install_caller_source(lambda: grades.Caller(grades.VIEWER))
    try:
        for path in ("/admin/ops-probe", module):
            answer = http(app, "GET", V + path)
            assert answer.status == 403, path
            assert json.loads(answer.body)["error"] == "admin_locked", path
    finally:
        request_context.install_api_judge()
    assert events == ["authz_fail_grade"] * 2


def test_the_pane_carries_the_current_panel_texts_and_tables(
    folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """면 값 = 지금 펼침 함수 — 표는 화면 꼴(보낸 곳 · UA 그대로), 「복사」 글 · 한 줄 「검사」 칸은
    보낸 곳 없이 UA 를 「기타」 로. 브라우저 재기 재료는 지금 `_RUNNER` 와 같은 꼴(뿌리 경로)."""
    from capa_simulation.components import ops_probe_panel

    app = create_host(tmp_path / "www", data_dir=folder)
    monkeypatch.setattr(ops_probe_view, "visible", lambda: True)
    _plant_ring()
    section = json.loads(http(app, "GET", V + "/admin/ops-probe").body)["data"]["blocks"][BLOCK]
    assert section["visible"] is True and section["title"] == "운영 탐침"
    assert [part["text"] for part in section["observed"]][0] == "관측"
    assert [part["text"] for part in section["host"]][0] == "이미지"
    hits = section["hits"]
    assert [column["name"] for column in hits["columns"]][-1] == ops_probe_panel.SOURCE_COLUMN
    assert hits["rows"][0][-1] == SOURCE and INTERNAL_AGENT in [row[1] for row in hits["rows"]]
    assert section["no_check"] is None
    assert section["waits"]["rows"][0][-1] == "연결 끊김"
    for text in (section["copy"], section["runner"]["data"]["check"]):
        assert SOURCE not in text and "DemoWatch" not in text
    assert "기타" in section["copy"]
    runner = section["runner"]
    assert runner["html"] == ops_probe_panel._HTML
    assert runner["data"]["prefix"] == ""
    assert runner["data"]["host"] == ops_probe.host_fragment()
    assert runner["module"] == ops_probe_view.module_path(ops_probe_view.module_digest())


def test_the_module_is_the_current_runner_plus_one_export(folder: Path, tmp_path: Path) -> None:
    from capa_simulation.components import ops_probe_panel

    app = create_host(tmp_path / "www", data_dir=folder)
    path = ops_probe_view.module_path(ops_probe_view.module_digest())
    answer = http(app, "GET", V + path)
    assert answer.status == 200
    assert (answer.header("content-type") or "").startswith("text/javascript")
    # Admin 잠금 뒤 응답이라 앞단 공유 캐시가 두지 않는다(지문 주소라 브라우저에는 오래).
    assert answer.header("cache-control") == "private, max-age=31536000, immutable"
    text = answer.body.decode("utf-8")
    assert text.startswith(ops_probe_panel._JS)
    assert text.count("export default function") == 1
    assert "export function handoffTokens()" in text
    stale = http(app, "GET", V + ops_probe_view.module_path("0" * 16))
    assert stale.status == 404


# --------------------------------------------------------------------------- 한 줄 · 낱말
_TAB_STATE = {
    "cut": [
        {"asked": 30, "ms": 30030, "status": 200, "marked": True, "error": None},
        {"asked": 60, "ms": 60040, "status": 504, "marked": False, "error": None},
    ],
    "head": {
        "json": {"present": ["x-forwarded-for", "x-forwarded-user"], "absent": [], "other": []},
        "stage": True,
        "ws": {"opened": True, "present": ["upgrade", "connection"]},
    },
    "watch": {
        "t0": 0,
        "inst0": "a",
        "done": True,
        "samples": [[2000, "a", 200], [4000, "", 502], [42000, "b", 200], [44000, "b", 200]],
        "held": {"start": 0, "end": 33000, "status": None, "marked": False, "mark": None},
    },
}


def _tab_tokens(state: dict[str, Any] | None, check: str, host: str) -> dict[str, Any]:
    """모듈 글을 node 로 — 세션 저장소에 탭 상태를 두고 `handoffTokens` 와 지금 `oneLine` 을
    부른다."""
    source = ops_probe_view.module_text()
    source = source.replace("export default function (component)", "function __mount(component)")
    source = source.replace("export function handoffTokens()", "function handoffTokens()")
    saved = json.dumps(json.dumps(state)) if state is not None else "null"
    runner = f"""
const box = new Map()
const saved = {saved}
if (saved !== null) box.set('capaOpsProbe', saved)
const getItem = (key) => (box.has(key) ? box.get(key) : null)
globalThis.window = {{
  sessionStorage: {{ getItem, setItem: (key, value) => box.set(key, value) }},
  crypto: {{ getRandomValues: (bytes) => bytes.fill(7) }},
}}
const tokens = handoffTokens()
const composed = oneLine({json.dumps(check)}, shared(window), {json.dumps(host)})
process.stdout.write(JSON.stringify({{ tokens, line: composed }}))
"""
    return run_js_json(source + "\n" + runner, what="운영 탐침 낱말 넷")  # type: ignore[no-any-return]


def test_the_rebuilt_line_matches_the_current_one_line_letter_for_letter() -> None:
    """이 탭이 잰 것(끊김 · 머리 · 지켜보기)과 재지 않은 탭 — 낱말 넷을 서버가 받아(정한 꼴만) 다시
    지은 한 줄이 지금 js `oneLine` 과 같다."""
    _plant_ring()
    from capa_simulation.components import ops_probe_panel

    groups = ops_probe.summarize(ops_probe.hits())
    check = ops_probe_panel.check_fragment(groups, ops_probe_panel.observed_seconds())
    host = ops_probe.host_fragment()
    for state in (_TAB_STATE, None):
        out = _tab_tokens(state, check, host)
        hidden: list[str] = []

        def hide(hidden: list[str] = hidden) -> str:
            hidden.append("x")
            return "가림"

        tokens = ops_probe_view.probe_tokens(out["tokens"], hide)
        assert hidden == [], out["tokens"]
        assert ops_probe_view.probe_line(tokens) == out["line"]
    measured = _tab_tokens(_TAB_STATE, check, host)["tokens"]
    assert measured == {
        "cut": "60초(앞단 답 504)",
        "head": "있음 XFF·신원:XFUser·Stage·WS 없음 XFP·XFH·XFPort·XFPrefix·Forwarded·XRealIP·SF",
        "grace": "약 31초",
        "overlap": "없음(빈틈 40초)",
    }


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("cut", "DEMO_ /home/x"),
        ("cut", "60초(앞단 답 504) 10.20.30.40"),
        ("head", "있음 XFF·DEMO_HDR 없음 -"),
        ("head", "있음 신원:XFUser+demo.user 없음 -"),
        ("grace", "약 5초; secret"),
        ("overlap", "<script>"),
    ],
)
def test_a_token_off_the_known_forms_is_hidden(key: str, value: str) -> None:
    hidden: list[str] = []

    def hide() -> str:
        hidden.append("x")
        return "가림"

    tokens = ops_probe_view.probe_tokens({key: value}, hide)
    assert tokens[key] == "가림" and hidden == ["x"]
    assert value not in ops_probe_view.probe_line(tokens)


def test_unsent_tokens_read_as_an_unmeasured_tab() -> None:
    tokens = ops_probe_view.probe_tokens(None, lambda: "가림")
    assert tokens == dict(ops_probe_view.UNMEASURED)
    assert ops_probe_view.probe_line(tokens).startswith("탐침 끊김 안 잼; 검사 안 옴(관측 ")


# --------------------------------------------------------------------------- 배포 확인 · 전달 묶음
def test_the_deploy_check_probe_cell_follows_the_routed_mark(folder: Path, tmp_path: Path) -> None:
    from capa_simulation.api.start_check_view import deploy_check_now

    create_host(tmp_path / "www", data_dir=folder)
    assert "; 탐침 창구없음" in deploy_check_now()
    _plant_ring()
    ops_probe_view.mark_routed(True)
    line = deploy_check_now()
    assert "; 탐침 끊김 60초/60초, 검사 3건 실패 1;" in line, line


def test_the_bundle_carries_the_probe_section_and_line_without_sources(
    folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """면이 서는 사람 — 운영 탐침 칸(관측 · 이미지 · 묶음 · 기다림)과 압축 줄 둘째 줄(탐침 한 줄)이
    서고, 보낸 곳 · 사내 UA 이름 · 꼴 밖 낱말은 없다. 서지 않으면 `없음 이 서버에 없음`."""
    app = create_host(tmp_path / "www", data_dir=folder)

    def bundle(body: dict[str, Any]) -> str:
        response = http(
            app,
            "POST",
            V + "/admin/handoff",
            headers={"content-type": "application/json"},
            body=json.dumps(body).encode("utf-8"),
        )
        assert response.status == 200
        text: str = json.loads(response.body)["data"]["blocks"]["admin_area/handoff"]["text"]
        return text

    def section(text: str, name: str) -> list[str]:
        lines = text.split("\n")
        start = lines.index(f"[{name}]") + 1
        found: list[str] = []
        for line in lines[start:]:
            if line.startswith("[") or line.startswith(handoff_bundle.END_KEY):
                break
            found.append(line)
        return found

    _plant_ring()
    assert section(bundle({}), "운영 탐침") == ["없음 이 서버에 없음"]
    assert len(section(bundle({}), "압축 줄")) == 1

    monkeypatch.setattr(ops_probe_view, "visible", lambda: True)
    hostile = {"cut": "DEMO_ /home/x", "head": "있음 XFF 없음 -", "grace": "약 5초", "overlap": "x"}
    text = bundle({"probe": hostile})
    for secret in (SOURCE, "DemoWatch", "DEMO_", "/home"):
        assert secret not in text, secret
    compact = section(text, "압축 줄")
    assert len(compact) == 2
    assert compact[1].startswith("탐침 끊김 가림; 검사 /_stcore/health 10초 kube-probe 실패0, ")
    assert "; 머리 있음 XFF 없음 -; 유예 약 5초; 겹침 가림; glibc " in compact[1]
    probe = section(text, "운영 탐침")
    assert re.fullmatch(r"관측 뜬뒤 [\d,]+초; 검사요청 3건; 실패 1", probe[0]), probe[0]
    assert probe[1].startswith("이미지 glibc ")
    assert probe[2] == "검사 /_stcore/health; 횟수 2; 간격 10초; 꼴 kube-probe; 응답 200; 실패 0"
    assert probe[3] == "검사 기타경로; 횟수 1; 간격 모름; 꼴 기타; 응답 503; 실패 1"
    assert re.fullmatch(
        r"기다림 \d\d-\d\d \d\d:\d\d; 청한 60초; 기다린 60초; 끝 연결끊김", probe[4]
    )
    assert "운영탐침" not in text.split("\n")[0]
