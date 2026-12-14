# Purpose: 새 서버의 경로 표 · 기동 확인 · 진입 값 · 편집본 손잡이 · Streamlit 없음을 지킨다.

"""새 서버(`capa_simulation.api`) 시험.

포트 · 브라우저 없이 ASGI 를 직접 부른다(`asgi_driver`). 빌드 결과물은 저장소에 커밋하지 않으므로
(시험 빌드) 시험마다 `tmp_path` 에 가짜 결과물을 둔다.
"""

from __future__ import annotations

import asyncio
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from asgi_driver import AsgiResponse, _http, http
from child_env import narrow_child_env
from sso_support import use_config

from capa_simulation.api import host
from capa_simulation.api.app import API_PREFIX
from capa_simulation.api.drafts import FAMILIES, DraftHandles, DraftKey
from capa_simulation.api.identity_gate import tab_mark
from capa_simulation.auth import grades, request_context

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import run_web_server  # noqa: E402

RUNBOOK = PROJECT_ROOT / "docs" / "internal_update_runbook.md"
INDEX = "<!doctype html><title>Capa</title><div id=root></div>"


@pytest.fixture
def www(tmp_path: Path) -> Path:
    root = tmp_path / "release"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text(INDEX, encoding="utf-8")
    (root / "assets" / "index-abc123.js").write_text("console.log(1)", encoding="utf-8")
    (root / ".vite").mkdir()
    (root / ".vite" / "manifest.json").write_text("{}", encoding="utf-8")
    (root / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    return root


def _get(app: object, target: str, **headers: str) -> AsgiResponse:
    return http(app, "GET", target, headers=headers)  # type: ignore[arg-type]


@pytest.mark.parametrize("path", [host.HEALTH_PATH, host.SCRIPT_HEALTH_PATH])
def test_health_answers_ok_without_the_stage_header(www: Path, path: str) -> None:
    app = host.create_host(www)
    for method in ("GET", "HEAD"):
        response = http(app, method, path)
        assert response.status == 200
        assert response.header("x-capa-stage") is None
    assert _get(app, path).text == "ok"


# 상태 검사가 물을 만한 경로 가운데 화면 껍데기가 답하는 것 — 지금 앱(Streamlit, 저장소 설정 ·
# 통합인증 꺼짐)은 모두 200 이다. 입구 칸을 넣은 뒤에도 같은 코드여야 C-DEP 가 다시 띄우기를
# 되풀이하지 않는다.
HEALTH_LIKE_SCREEN_PATHS = (
    "/",
    "/healthz",
    "/health",
    "/readyz",
    "/livez",
    "/ready",
    "/live",
    "/ping",
    "/status",
)


@pytest.mark.parametrize("path", HEALTH_LIKE_SCREEN_PATHS)
def test_health_like_paths_answer_200_like_the_current_app(www: Path, path: str) -> None:
    app = host.create_host(www)
    for method in ("GET", "HEAD"):
        response = http(app, method, path)
        assert response.status == 200, (method, path)
        assert response.header("x-capa-stage") is None


def test_only_the_two_health_paths_open_under_stcore(www: Path) -> None:
    """상태 검사 두 주소만 정확히 열린다 — 꼬리 · 비슷한 이름은 `/_stcore/…` 404 그대로."""
    app = host.create_host(www)
    for target in (
        f"{host.SCRIPT_HEALTH_PATH}/",
        f"{host.SCRIPT_HEALTH_PATH}/x",
        "/_stcore/script-health",
        f"{host.HEALTH_PATH}z",
    ):
        response = _get(app, target)
        assert response.status == 404, target
        assert response.text != INDEX, target


def test_health_is_answered_on_the_event_loop() -> None:
    """스레드 풀이 찼어도 상태 검사가 밀리지 않는다 — 메모리만 보는 처리기라 `async def` 다."""
    assert asyncio.iscoroutinefunction(host.health)


def test_screen_addresses_fall_back_to_the_shell(www: Path) -> None:
    app = host.create_host(www)
    for target in ("/", "/static_capa", "/dynamic_capa", "/mod-demo_tool-first_page", "/home?x=1"):
        response = _get(app, target)
        assert response.status == 200, target
        assert response.text == INDEX, target
        assert response.header("cache-control") == "no-cache", target


def test_fingerprinted_assets_are_cached_and_missing_ones_are_real_404(www: Path) -> None:
    app = host.create_host(www)

    found = _get(app, "/assets/index-abc123.js")
    assert found.status == 200
    assert found.header("cache-control") == host.ASSET_CACHE
    missing = _get(app, "/assets/index-gone.js")
    assert missing.status == 404 and missing.text != INDEX


@pytest.mark.parametrize(
    "target",
    [
        "/_stcore/stream",
        "/_stcore/host-config",
        "/auth/login",
        "/capa/notice",
        "/app/static/none.txt",
        "/.vite/manifest.json",
        "/.vite",
        "/missing.js",
        "/api",
        "/api/v2/anything",
    ],
)
def test_reserved_prefixes_and_files_never_fall_back_to_the_shell(www: Path, target: str) -> None:
    response = _get(host.create_host(www), target)

    assert response.status == 404, target
    assert response.text != INDEX


# `/.vite` 로 돌아오는 주소 꼴 — 대문자(Windows 는 같은 폴더) · 점 조각 · 퍼센트 점 · 퍼센트 빗금 ·
# 겹친 빗금(날 주소의 앞머리는 `/.vite` 가 아니다). 실 포트 꼴은 `test_web_real_port.py`.
DOT_SEGMENT_TARGETS = (
    "/.VITE/manifest.json",
    "/assets/../.vite/manifest.json",
    "/./.vite/manifest.json",
    "/assets/%2e%2e/.vite/manifest.json",
    "/assets/..%2F.vite/manifest.json",
    "//.vite/manifest.json",
    "/favicon.svg/../.vite/manifest.json",
    "/./.vite",
    "/./.vite/",
)


@pytest.mark.parametrize("target", DOT_SEGMENT_TARGETS)
def test_dot_segments_never_reach_the_build_label_folder(www: Path, target: str) -> None:
    """고른 실제 파일이 `www/.vite` 아래면 GET · HEAD · 조건부 GET(그 파일의 ETag — 막지 않으면
    304) 모두 404 — 이름표 글도 「있음」 도 나가지 않는다."""
    from starlette.staticfiles import StaticFiles

    app = host.create_host(www)
    etag = _get(StaticFiles(directory=www), "/.vite/manifest.json").header("etag")
    assert etag, "막지 않은 내주기는 이름표 파일을 낸다(견줄 ETag)"

    for response in (
        _get(app, target),
        http(app, "HEAD", target),
        _get(app, target, **{"if-none-match": etag}),
    ):
        assert response.status == 404, (target, response.status)
        assert response.body in (b"", b"Not Found"), target


def test_dot_segments_inside_the_build_still_serve_and_cache_by_the_clean_path(www: Path) -> None:
    """`.vite` 밖으로 정리되는 점 조각은 그대로 내준다 — 캐시 머리는 정리된 경로가 정한다(1년 캐시는
    진짜 `assets/` 파일만)."""
    app = host.create_host(www)

    shell = _get(app, "/assets/../favicon.svg")
    assert shell.status == 200 and shell.text == "<svg/>"
    assert shell.header("cache-control") == "no-cache"
    asset = _get(app, "/./assets/index-abc123.js")
    assert asset.status == 200 and asset.header("cache-control") == host.ASSET_CACHE
    # 날 앞머리가 `/assets/` 가 아니어 화면 껍데기로 떨어진 주소 — 정리하면 `assets/…` 라도 껍데기는
    # 1년 캐시를 받지 않는다.
    for target in ("//assets/nothing", "/./assets/nothing"):
        fallen = _get(app, target)
        assert fallen.status == 200 and fallen.text == INDEX, target
        assert fallen.header("cache-control") == "no-cache", target


def test_every_no_fallback_prefix_is_pinned() -> None:
    assert host.NO_FALLBACK_PREFIXES == (
        "/_stcore/",
        "/auth/",
        "/capa/",
        "/api/",
        "/app/static/",
        "/assets/",
        "/.vite/",
        "/m/",
    )


def test_unknown_api_paths_answer_json_404_with_api_headers(www: Path) -> None:
    app = host.create_host(www)
    inside = _get(app, f"{API_PREFIX}/nothing/here")
    outside = _get(app, "/api/other")

    assert inside.status == 404 and json.loads(inside.text)["error"] == "not_found"
    assert inside.header("x-capa-api") == "1"
    assert inside.header("cache-control") == "no-store"
    assert outside.status == 404 and json.loads(outside.text)["error"] == "not_found"
    post = http(app, "POST", f"{API_PREFIX}/nothing")
    assert post.status == 404


# 등급 없이 누구나 닿는 창구 쓰기(화면 오류 한 줄).
OPEN_WRITE = f"{API_PREFIX}/shell/screen-failure"
ELSEWHERE = (
    {"origin": "https://evil.example", "content-type": "text/plain"},
    {"origin": "null", "content-type": "application/x-www-form-urlencoded"},
    {"sec-fetch-site": "cross-site", "content-type": "text/plain"},
    {"origin": "https://evil.example", "sec-fetch-site": "cross-site", "x-capa-tab": "tab-w1"},
)


@pytest.mark.parametrize("headers", ELSEWHERE)
def test_browser_writes_without_the_tab_mark_are_refused_without_the_gate(
    www: Path, headers: dict[str, str]
) -> None:
    """문지기 없는 입구(시험 빌드 · 사본 서버 — 통합인증 꺼짐)도 다른 사이트 페이지가 보낸 창구
    쓰기(탭 표지 없음 · 교차 출처)를 403 봉투로 돌려보낸다(`session_gate.WriteMarkGate`)."""
    app = host.create_host(www)

    for method in ("POST", "PUT", "PATCH", "DELETE"):
        refused = http(app, method, OPEN_WRITE, headers=headers, body=b"{}")
        assert refused.status == 403, (method, headers, refused.text)
        assert refused.header("x-capa-api") == "1"
        assert json.loads(refused.text)["error"] == "cross_origin"
    read = _get(app, f"{API_PREFIX}/me", **headers)
    assert read.status == 200, "읽기는 이 판정 밖"


def test_same_origin_and_tool_writes_pass_without_the_gate(www: Path) -> None:
    """새 화면의 쓰기(탭 표지 + 같은 출처 머리)와 머리 없는 손님(시험 · 재기 도구)은 지난다."""
    app = host.create_host(www)
    screen = {
        "x-capa-tab": "tab-w2",
        "origin": "http://127.0.0.1:8781",
        "sec-fetch-site": "same-origin",
        "content-type": "application/json",
    }

    for headers in (screen, {"content-type": "application/json"}, {}):
        passed = http(app, "POST", OPEN_WRITE, headers=headers, body=b"{}")
        assert passed.status == 200, (headers, passed.text)


def test_me_reports_the_development_path_and_the_tab_mark(www: Path) -> None:
    app = host.create_host(www)
    response = _get(app, f"{API_PREFIX}/me", **{"x-capa-tab": "tab-a1"})
    body = json.loads(response.text)

    assert response.status == 200
    assert response.header("x-content-type-options") == "nosniff"
    assert set(body) == {"data", "alerts", "versions"}
    data = body["data"]
    assert data["signed_in"] is False and data["loginid"] is None
    assert data["grade"] == grades.DEVELOPER and data["unrestricted"] is True
    assert data["sso"] == "off" and data["operational"] is False
    assert data["tab"] == "tab-a1"
    assert request_context.current() is None


def test_overlapping_requests_keep_their_own_tab_marks(www: Path) -> None:
    app = host.create_host(www)

    async def many() -> list[AsgiResponse]:
        return list(
            await asyncio.gather(
                *(
                    _http(app, "GET", f"{API_PREFIX}/me", {"x-capa-tab": f"tab-{i}"}, [b""])
                    for i in range(20)
                )
            )
        )

    tabs = [json.loads(response.text)["data"]["tab"] for response in asyncio.run(many())]
    assert tabs == [f"tab-{i}" for i in range(20)]


def test_tab_marks_outside_the_shape_are_dropped() -> None:
    assert tab_mark("abc-DEF_12") == "abc-DEF_12"
    for raw in (None, "", "a b", "x" * 65, "탭", "a;b"):
        assert tab_mark(raw) is None


def test_the_judge_is_installed_when_the_host_starts(www: Path) -> None:
    assert grades.caller_source() is None
    host.create_host(www)

    assert grades.caller_source() is request_context.api_caller


def test_the_host_refuses_to_start_when_sso_is_on(www: Path) -> None:
    use_config()

    with pytest.raises(host.HostStartError, match="CAPA_SSO=off"):
        host.create_host(www)
    assert grades.caller_source() is None


def test_the_host_refuses_an_operational_setting_even_with_sso_off(
    www: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """통합인증 꺼짐 + 운영(APP_ENV)이면 모두 관리자 판정에 문지기도 없다 — 시험 빌드는 띄우지
    않는다(D12)."""
    from capa_simulation.auth import names, runtime

    monkeypatch.setenv(names.ENV_APP_ENV, "prod")
    monkeypatch.setenv(names.ENV_SSO, "off")
    runtime.reset()
    with pytest.raises(host.HostStartError, match="운영 설정"):
        host.create_host(www)
    assert grades.caller_source() is None


def test_the_host_never_shares_the_current_apps_db_folder(
    www: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """결정 1 — 지금 앱과 같은 DB 를 함께 쓰지 않는다(D6). 진입 스크립트 · 지문 입구는 DB 폴더
    없이 뜨지 않고, 지금 앱의 `data/` 는 거절하며, 폴더 없이 지은 앱의 DB 창구는 503 이다."""
    from capa_simulation import settings

    monkeypatch.delenv(host.DATA_DIR_ENV, raising=False)
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    try:
        assert run_web_server.main(["--port", "8765", "--www", str(www)]) == 2
        assert "DB 폴더를 주지 않았습니다" in capsys.readouterr().err
        with pytest.raises(host.HostStartError, match="DB 폴더를 주지 않았습니다"):
            host.create_host_from_env()
        with pytest.raises(host.HostStartError, match="지금 앱과 같은 DB 폴더"):
            host.create_host(www, data_dir=settings.DATA_DIR)
        assert (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH) == before
        app = host.create_host(www)
        for target in ("/views/static-capa", "/shell/status"):
            response = _get(app, f"{API_PREFIX}{target}")
            assert response.status == 503, target
            assert json.loads(response.body)["error"] == "no_data_dir"
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before


def _empty_store(folder: Path) -> Path:
    """빈 시뮬레이션 DB 하나만 든 폴더(설비 DB 없음) — 마이그레이션 · 시드 전의 새 디스크."""
    import duckdb

    folder.mkdir(parents=True, exist_ok=True)
    duckdb.connect(str(folder / host.SIMULATION_DB_NAME)).close()
    return folder


def test_the_host_migrates_both_databases_at_start_and_seeds_on_the_first_ask(
    www: Path, tmp_path: Path
) -> None:
    """L38 권장 — 두 DB 마이그레이션은 서버 시작 때(첫 계산 요청 때가 아니다). 첫 시나리오 올리기(빈
    저장소의 내장 시드 · 공식버전)는 화면이 처음 물을 때 계산 입구가 한 번 한다. 뒤 요청의 저장소가
    다시 불러도 적용할 마이그레이션이 없다."""
    from capa_simulation import settings
    from capa_simulation.api import calc_entry
    from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    folder = _empty_store(tmp_path / "db")
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    try:
        app = host.create_host(www, data_dir=folder)
        simulation = DuckDBScenarioRepository(folder / host.SIMULATION_DB_NAME)
        assert (folder / host.EQUIPMENT_DB_NAME).is_file()
        assert simulation.initialize() == ()
        assert DuckDBEquipmentRepository(folder / host.EQUIPMENT_DB_NAME).initialize() == ()
        assert simulation.list_scenarios(include_archived=True) == []
        assert simulation.latest_official_release() is None

        assert _get(app, f"{API_PREFIX}/views/static-capa").status == 200
        assert simulation.latest_official_release() is not None
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
        calc_entry.forget_rechecks()


def test_the_start_refusal_lines_are_the_boot_stop_lines() -> None:
    """시작 거절의 까닭 한 줄은 지금 앱 시작 실패 판(`boot_stop`)의 글과 같다 — 새 서버는 그 판을
    들이지 않으므로(Streamlit) 글을 맞댄다."""
    from capa_simulation.components import boot_stop

    assert host.START_LOCKED_LINE == boot_stop.HELD_LINE
    assert host.START_UPDATE_LINE == boot_stop.UPDATE_LINE
    assert host.START_ORIGINAL_LIMIT == boot_stop.ORIGINAL_LIMIT


@pytest.mark.parametrize("kind", ["changed_migration", "held_lock"])
def test_a_failed_migration_refuses_the_start_with_a_readable_line(
    www: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    kind: str,
) -> None:
    """마이그레이션이 멈추면 띄우지 않는다 — 연결을 받기 전이라 등급 판정기도 꽂지 않고, DB 자리 ·
    입력 정체를 되돌리며, 진입 스크립트는 까닭 한 줄과 함께 2 로 끝난다."""
    import duckdb

    from capa_simulation import settings
    from capa_simulation.persistence._migration_core import MigrationChanged
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    error: Exception
    if kind == "changed_migration":
        error, line = MigrationChanged("이미 적용된 0042 가 바뀌었습니다"), host.START_UPDATE_LINE
    else:
        error = duckdb.IOException('Could not set lock on file "x": lock held (PID 4242)')
        line = host.START_LOCKED_LINE

    def refuse(self: object) -> tuple[int, ...]:
        raise error

    monkeypatch.setattr(DuckDBScenarioRepository, "initialize", refuse)
    folder = _empty_store(tmp_path / "db")
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)

    with pytest.raises(host.HostStartError, match="마이그레이션에서 멈춰") as caught:
        host.create_host(www, data_dir=folder)
    assert line in str(caught.value)
    assert type(error).__name__ in str(caught.value)
    assert (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH) == before
    assert grades.caller_source() is None
    assert not (folder / host.EQUIPMENT_DB_NAME).exists()

    code = run_web_server.main(["--port", "8765", "--www", str(www), "--data-dir", str(folder)])
    assert code == 2
    assert line in capsys.readouterr().err


# 런북 7장이 새 화면 사본 서버를 띄우는 펜스의 머리 — 런북 6-2 「새 화면 판 · 지문 도구」 가 정한다.
# 7장은 배포마다 새로 쓰므로 그 판의 7장이 그 머리 · 펜스를 싣지 않으면 건너뛴다.
COPY_LAUNCH_PLACE = "**새 화면 사본 서버 띄우기**"


def _runbook_copy_launch_fence() -> list[str]:
    """런북 7장 새 화면 사본 서버 펜스의 줄 — 그 판의 7장에 없으면 건너뛴다(6-2 는 머리 이름만
    부르므로 7장 안에서만 찾는다)."""
    text = RUNBOOK.read_text(encoding="utf-8")
    seven = text.split("\n## 7. ", 1)[1].split("\n## 8. ", 1)[0]
    if COPY_LAUNCH_PLACE not in seven:
        pytest.skip("이번 7장은 새 화면 사본 서버를 띄우지 않는다")
    return _runbook_fence(seven, COPY_LAUNCH_PLACE)


def _runbook_fence(text: str, start: str) -> list[str]:
    """글의 그 머리 뒤 다음 절 머리(`###` · `####`) 앞까지 첫 PowerShell 펜스의 줄(빈 줄 뺌)."""
    begin = text.index(start)
    ends = [at for at in (text.find("\n### ", begin), text.find("\n#### ", begin)) if at > 0]
    part = text[begin : min(ends, default=len(text))]
    fence = part.split("```powershell\n", 1)[1].split("```", 1)[0]
    return [line.strip() for line in fence.splitlines() if line.strip()]


def test_the_runbook_copy_launch_gives_a_folder_outside_the_launching_trees_data(
    www: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """런북 7장의 새 화면 사본 서버 펜스(7-43 B 머리 — 앞 판은 7-46 ② L1) — 사본 트리의 코드로
    띄우면(`PYTHONPATH` = 사본 `src`) `settings.DATA_DIR` 이
    그 트리의 `data\\` 라 그 폴더를 `--data-dir` 로 주면 늘 거절된다. 펜스는 DB 를 `data\\` 밖 형제
    폴더로 한 번 더 복사해 준다 — 그 폴더는 받아 포트를 열 차례까지 간다. 거절 줄은 폴더 경로를
    실으므로 런북은 첫 `(` · ` — ` 앞 앞머리만 옮기게 하고, 5장 자가 점검 패턴이 홈 경로 꼴을
    잡는다."""
    import shutil

    from capa_simulation import settings
    from capa_simulation.api import app as api_app
    from capa_simulation.auth import names

    lines = _runbook_copy_launch_fence()
    [call] = [line for line in lines if line.startswith("& $py scripts\\run_web_server.py")]
    given = re.search(r'--data-dir "?\$(\w+)"?', call)
    assert given is not None, call
    [made] = [line for line in lines if line.startswith(f"${given.group(1)} = ")]
    copy = re.match(rf'\${given.group(1)} = "\$e2e\\(\w+)";', made)
    assert copy is not None and copy.group(1) != "data", made
    assert f'Copy-Item "$e2e\\data\\*.duckdb" "${given.group(1)}\\"' in made

    # 사본 트리(6-3 1)) — PYTHONPATH 가 그 트리의 src 면 settings 의 뿌리가 그 트리다.
    assert settings.DATA_DIR == settings.PROJECT_ROOT / "data"
    tree = tmp_path / "e2e_copy" / "202612100900"
    data = _empty_store(tree / "data")
    target = tree / copy.group(1)
    target.mkdir()
    for database in data.glob("*.duckdb"):
        shutil.copy2(database, target / database.name)
    (tree / "empty").mkdir()
    monkeypatch.setattr(settings, "DATA_DIR", data)
    monkeypatch.setattr(settings, "DUCKDB_PATH", settings.DUCKDB_PATH)
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", settings.EQUIPMENT_DUCKDB_PATH)
    for key in ("data_dir", "input"):
        monkeypatch.setitem(api_app._SERVED, key, api_app._SERVED[key])
    monkeypatch.delenv(names.ENV_CDEP_CONTAINER, raising=False)
    monkeypatch.delenv(host.DATA_DIR_ENV, raising=False)
    served: list[Path] = []
    monkeypatch.setattr(
        run_web_server, "run_server", lambda app, args, serve: served.append(args.data_dir)
    )
    argv = ["--port", "8552", "--www", str(www), "--data-dir"]
    text = RUNBOOK.read_text(encoding="utf-8")
    self_check = text[text.index("**커밋 전에 스스로 한 번 돌린다.**") :]
    pattern = re.search(r"-Pattern '([^']+)'", self_check)
    assert pattern is not None
    net = re.compile(pattern.group(1), re.IGNORECASE)  # Select-String 은 대소문자를 가리지 않는다

    for folder, expected in (
        (data, "지금 앱과 같은 DB 폴더"),
        (tree / "empty", "DB 폴더에 시뮬레이션 DB 파일이 없습니다"),
    ):
        assert run_web_server.main([*argv, str(folder)]) == 2
        refusal = capsys.readouterr().err.strip()
        head = re.split(r"\(| — ", refusal, maxsplit=1)[0]
        assert head == expected and str(folder.resolve()) in refusal
        in_house = refusal.replace(str(tree.resolve()), "C:\\Users\\someone\\e2e_copy\\1")
        assert net.search(in_house) and net.search(json.dumps(in_house)), in_house
        assert not net.search(f"새화면사본 거절 {head}")
    assert served == []

    assert run_web_server.main([*argv, str(target)]) == 0
    assert served == [target]


def test_a_missing_build_is_a_plain_503_not_a_crash(tmp_path: Path) -> None:
    app = host.create_host(tmp_path / "no-build")

    response = _get(app, "/static_capa")
    assert response.status == 503
    assert _get(app, host.HEALTH_PATH).status == 200
    assert _get(app, f"{API_PREFIX}/me").status == 200


def test_large_shell_responses_are_compressed(www: Path) -> None:
    (www / "index.html").write_text(INDEX + "<!--" + "x" * 2000 + "-->", encoding="utf-8")
    response = _get(host.create_host(www), "/", **{"accept-encoding": "gzip"})

    assert response.header("content-encoding") == "gzip"


def test_the_runner_pins_host_workers_and_access_log() -> None:
    args = run_web_server.build_parser().parse_args(["--port", "8765"])
    options = run_web_server.uvicorn_options(args)

    assert options["host"] == "127.0.0.1"
    assert options["port"] == 8765
    assert options["workers"] == 1
    assert options["access_log"] is False
    assert options["timeout_graceful_shutdown"] > 0
    public = run_web_server.build_parser().parse_args(["--port", "8080", "--host", "0.0.0.0"])
    assert run_web_server.uvicorn_options(public)["host"] == "0.0.0.0"
    with pytest.raises(SystemExit):
        run_web_server.build_parser().parse_args([])


def test_the_runner_stops_with_a_readable_reason_when_sso_is_on(
    capsys: pytest.CaptureFixture[str], www: Path
) -> None:
    use_config()

    assert run_web_server.main(["--port", "8765", "--www", str(www)]) == 2
    assert "CAPA_SSO=off" in capsys.readouterr().err


def test_draft_handles_are_one_per_key_and_owner_only() -> None:
    handles = DraftHandles()
    key = DraftKey(user="", tab="tab-1", family="scenario", target="scenario-demo")
    first = handles.open(key, base="rev-1", now=1.0)
    again = handles.open(key, base="rev-1", now=2.0)

    assert again.draft_id == first.draft_id and again.touched_at == 2.0
    other = handles.open(DraftKey("", "tab-2", "scenario", "scenario-demo"), base="rev-1", now=3.0)
    assert other.draft_id != first.draft_id
    assert handles.get(first.draft_id, user="") == again
    assert handles.get(first.draft_id, user="someone") is None
    assert handles.close(first.draft_id, user="someone") is False
    assert handles.close(first.draft_id, user="") is True
    assert handles.get(first.draft_id, user="") is None
    assert set(FAMILIES) == {"scenario", "equipment", "extra_process", "manual_downtime", "upload"}
    with pytest.raises(ValueError):
        handles.open(DraftKey("", "t", "nope", "x"), base="", now=0.0)  # type: ignore[arg-type]


_GUARD = """
import importlib.util, pathlib, sys
sys.path.insert(0, sys.argv[1])
from asgi_driver import http
from capa_simulation.api.host import create_host
www = pathlib.Path(sys.argv[2])
app = create_host(www)
for method, target in [
    ("GET", "/_stcore/health"), ("HEAD", "/_stcore/health"), ("GET", "/api/v1/me"),
    ("GET", "/api/v1/none"), ("POST", "/api/v1/none"), ("GET", "/api/x"), ("GET", "/"),
    ("GET", "/static_capa"), ("GET", "/assets/index-abc123.js"), ("GET", "/app/static/x"),
    ("GET", "/.vite/manifest.json"), ("GET", "/auth/login"),
]:
    http(app, method, target)
spec = importlib.util.spec_from_file_location("run_web_server", sys.argv[3])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.uvicorn_options(module.build_parser().parse_args(["--port", "8765"]))
import capa_simulation.screen_links, capa_simulation.api.drafts
loaded = sorted(name for name in sys.modules if name.split(".")[0] == "streamlit")
print(",".join(loaded[:5]))
raise SystemExit(1 if loaded else 0)
"""


def test_the_shell_routes_run_without_streamlit(www: Path) -> None:
    """앱을 세우고 껍데기 경로(계산에 닿지 않는 것 — 상태 검사 · 나 · 없는 경로 · 결과물)를 불러 본
    뒤에도 Streamlit 이 없다. 계산 창구는 Streamlit 을 라이브러리로 들이고(준비 13 전), 세션 칸을
    건드리지 않는 것은 `test_web_static_capa` 의 그물이 지킨다."""
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            _GUARD,
            str(PROJECT_ROOT / "tests"),
            str(www),
            str(PROJECT_ROOT / "scripts" / "run_web_server.py"),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=120,
        env=narrow_child_env({"PYTHONPATH": str(PROJECT_ROOT / "src")}),
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_the_new_server_sources_never_import_streamlit() -> None:
    sources = [
        *sorted((PROJECT_ROOT / "src" / "capa_simulation" / "api").glob("*.py")),
        PROJECT_ROOT / "src" / "capa_simulation" / "auth" / "request_context.py",
        PROJECT_ROOT / "src" / "capa_simulation" / "screen_links.py",
        PROJECT_ROOT / "scripts" / "run_web_server.py",
    ]
    for path in sources:
        text = path.read_text(encoding="utf-8")
        assert "import streamlit" not in text and "from streamlit" not in text, path
