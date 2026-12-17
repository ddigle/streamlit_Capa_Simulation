# Purpose: 새 서버 비 GET 창구가 모두 열람에게 막히거나 「열람에게 열린 목록」 에 있는지 본다.

"""창구 등급 그물 — 장부 C7(route-grades 실측 `probe.py` · 깊이 훑기 `scan_deep.py` 를 시험으로).

운영 + 통합인증 켜짐에서 문지기를 꽂은 새 서버에 **열람 계정의 서명 쿠키**(실제 신원 길)로 모든 비
GET 창구를 빈 본문(`{}`)으로 부른다.

- 등급 거절(403 `grade` · `admin_locked` · `not_admin` · `locked`)이 아니면 `VIEWER_OPEN` 에 그
  종류와 함께 있어야 한다. 목록과 실측은 **같아야** 한다 — 창구가 늘어 벽 없는 쓰기가 생기면 이
  시험이 그 창구를 이름으로 내민다(종류를 정해 목록에 적거나 벽을 단다).
- 열람으로 모두 부른 뒤에도 두 DB 파일이 그대로다.
- 종류마다 정적 근거(처리기에서 `capa_simulation` 안 함수를 깊이 `DEPTH` 까지 따라감 — 클로저 · 이름
  부름 · 모듈 속성 · 함수 안 import):
  - `편집본` · `POST 읽기` · `로그` — 저장소 표지 메서드(감사 사건 · 등급 표지)도 파일 · SQL · S3
    쓰기 흔적도 없다(그 사람 · 그 탭의 메모리 편집본만 바꾸거나 읽기만).
  - `열람 허용` · `저장소 벽` — 벽 표지(`grades.require` · 앞 벽 · 읽기 벽 · 화면 판정)나 저장소
    표지 메서드가 있다(빈 본문이라 벽 앞의 본문 검사에서 끝났을 뿐 쓰는 길에는 벽이 있다).

빈 본문 · 없는 id 라 대부분 벽 앞에서 끝난다는 한계는 route-grades 와 같다 — 그래서 정적 근거를 함께
본다. 등급 값 자체(창구마다 지금 앱과 같은 등급)는 route-grades 표 · `test_grade_*` 의 몫이다.
"""

from __future__ import annotations

import ast
import functools
import hashlib
import inspect
import json
import re
import textwrap
import types
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, Final

import pytest
from asgi_driver import http
from grade_support import GRADE_ACCOUNTS
from starlette.routing import Route
from web_sso_support import (
    API,
    api_headers,
    plugged,
    session_cookie,
    start_operational,
    warm,
    write_www,
)

from capa_simulation import settings
from capa_simulation.api import calc_entry, shell_texts
from capa_simulation.api.app import api_app
from capa_simulation.api.host import create_host
from capa_simulation.auth import grades, runtime

DRAFT: Final = "편집본"
POST_READ: Final = "POST 읽기"
LOG: Final = "로그"
VIEWER_ALLOWED: Final = "열람 허용"
STORE_WALL: Final = "저장소 벽"

# 열람이 빈 본문으로 등급 거절을 받지 않는 비 GET 창구 — (방법, 경로) → 종류.
VIEWER_OPEN: Final[dict[tuple[str, str], str]] = {
    ("POST", "/shell/screen-failure"): LOG,
    ("POST", "/grid-drafts"): DRAFT,
    ("DELETE", "/grid-drafts/{draft_id}"): DRAFT,
    ("POST", "/grid-drafts/{draft_id}/ops"): DRAFT,
    ("POST", "/grid-drafts/{draft_id}/undo"): DRAFT,
    ("POST", "/grid-drafts/{draft_id}/redo"): DRAFT,
    ("POST", "/grid-drafts/{draft_id}/discard"): DRAFT,
    ("POST", "/grid-drafts/{draft_id}/apply"): DRAFT,
    ("POST", "/space/fab/apply"): DRAFT,
    ("POST", "/space/floors/{floor}/apply"): DRAFT,
    ("POST", "/space/floors/{floor}/print-note"): POST_READ,
    ("POST", "/space/floors/{floor}/sheet-check"): POST_READ,
    ("POST", "/space/draft/save"): STORE_WALL,
    ("POST", "/space/draft/discard"): DRAFT,
    ("POST", "/voc/posts"): VIEWER_ALLOWED,
    ("POST", "/voc/posts/{post_id}/replies"): VIEWER_ALLOWED,
    ("PATCH", "/voc/posts/{post_id}"): STORE_WALL,
    ("POST", "/improve/cards"): VIEWER_ALLOWED,
    ("PATCH", "/improve/cards/{no:int}"): VIEWER_ALLOWED,
    ("POST", "/improve/cards/{no:int}/hide"): VIEWER_ALLOWED,
    ("POST", "/improve/cards/{no:int}/photos"): VIEWER_ALLOWED,
    ("DELETE", "/improve/cards/{no:int}/photos/{pid:int}"): VIEWER_ALLOWED,
    ("POST", "/views/standard-target/availability"): STORE_WALL,
    ("POST", "/tools/qual-deadline"): POST_READ,
    ("PUT", "/shortening/filter-profile"): STORE_WALL,
    ("POST", "/reference-data/grids"): DRAFT,
    ("POST", "/reference-data/grids/{draft_id}/apply"): DRAFT,
    ("POST", "/reference-data/grids/{draft_id}/undo-apply"): DRAFT,
    ("POST", "/reference-data/paste/{table}"): DRAFT,
    ("POST", "/reference-data/steps"): DRAFT,
    ("POST", "/plan/workspaces"): DRAFT,
    ("POST", "/plan/workspaces/{ws}/grids/{table}"): DRAFT,
    ("POST", "/plan/workspaces/{ws}/grids/{table}/apply"): DRAFT,
    ("POST", "/plan/workspaces/{ws}/grids/{table}/discard"): DRAFT,
    ("POST", "/plan/workspaces/{ws}/grids/{table}/undo-apply"): DRAFT,
    ("POST", "/plan/workspaces/{ws}/paste/{table}"): DRAFT,
    ("POST", "/plan/workspaces/{ws}/virtual-product"): DRAFT,
    ("POST", "/plan/workspaces/{ws}/revision"): STORE_WALL,
    ("POST", "/scenario-edits/discard"): DRAFT,
    ("POST", "/equipment-scenarios/edits/discard"): DRAFT,
    ("POST", "/scenario-mgmt/register/csv/drop"): DRAFT,
    ("POST", "/scenario-mgmt/register/catalog/drop"): DRAFT,
    ("POST", "/scenario-mgmt/list"): POST_READ,
    ("POST", "/scenario-mgmt/list/save"): STORE_WALL,
    ("POST", "/scenario-mgmt/archive"): STORE_WALL,
    ("POST", "/scenario-mgmt/restore"): STORE_WALL,
    ("POST", "/scenario-mgmt/delete"): STORE_WALL,
    ("POST", "/scenario-mgmt/official"): STORE_WALL,
    ("POST", "/scenario-mgmt/clone"): STORE_WALL,
    ("POST", "/scenario-mgmt/shift"): STORE_WALL,
    ("POST", "/scenario-mgmt/merge"): STORE_WALL,
    ("POST", "/scenario-mgmt/extra"): STORE_WALL,
    ("POST", "/equipment/manual-downtime/draft"): DRAFT,
    ("POST", "/equipment/drafts"): DRAFT,
    ("POST", "/equipment/drafts/{draft_id}/load"): DRAFT,
    ("POST", "/equipment/drafts/{draft_id}/ops"): DRAFT,
    ("POST", "/equipment/drafts/{draft_id}/discard"): DRAFT,
    ("POST", "/equipment/drafts/{draft_id}/save"): STORE_WALL,
    ("POST", "/equipment/drafts/{draft_id}/new-unit/check"): POST_READ,
    ("POST", "/equipment/drafts/{draft_id}/new-unit/copy"): DRAFT,
    ("PUT", "/equipment/drafts/{draft_id}/tables/baseline"): DRAFT,
    ("POST", "/equipment/drafts/{draft_id}/tables/baseline/examples"): DRAFT,
    ("PUT", "/equipment/drafts/{draft_id}/tables/downtime"): DRAFT,
    ("POST", "/equipment/drafts/{draft_id}/tables/downtime/delete"): DRAFT,
    ("POST", "/equipment/drafts/{draft_id}/undo"): DRAFT,
    ("POST", "/equipment/drafts/{draft_id}/import/preview"): POST_READ,
    ("POST", "/equipment/drafts/{draft_id}/import/apply"): DRAFT,
}
GRADE_CODES: Final = frozenset({"grade", "admin_locked", "not_admin", "locked"})
FILL: Final = {
    "draft_id": "d-nope",
    "screen": "home",
    "name": "x",
    "floor": "1",
    "digest": "abc",
    "key": "x",
    "baseline_id": "1",
    "week": "2026-W01",
    "post_id": "1",
    "no": "1",
    "pid": "1",
    "case_no": "1",
    "dataset": "x",
    "table": "x",
    "ws": "w",
    "index": "0",
    "row_id": "x",
    "revision_id": "x",
}
DEPTH: Final = 5
# 저장 · 적용 · 버리기 창구의 주소 끝 낱말 — 정적 근거(`_evidence`)가 저장소 부름을 못 보는 저장
# 창구도 「다시 시도하세요」 목록(`shell_texts.READ_POSTS`)에 들지 못하게 한다.
WRITE_WORDS: Final = frozenset(
    {"save", "revision", "apply", "undo-apply", "ops", "undo", "redo", "discard", "drop", "delete"}
)
WALL_MARK: Final = re.compile(
    r"grades\.require\(|require_all\(|grade_refusal\(|screen_refusal\(|read_gate\.refused\("
    r"|grades\.allowed\(|outer_wall\("
)
DIRECT_WRITE: Final = re.compile(
    r"write_text\(|write_bytes\(|open\([^)]*['\"][wa]b?['\"]|\.unlink\(|shutil\.(copy|move|rmtree)"
    r"|INSERT INTO|UPDATE \w+ SET|DELETE FROM|put_object|upload_|os\.replace\("
)


def _api_routes() -> list[Route]:
    node: Any = api_app()
    while not hasattr(node, "routes"):
        node = node.app
    return [route for route in node.routes if isinstance(route, Route)]


def _writes() -> list[tuple[str, str, Route]]:
    found: list[tuple[str, str, Route]] = []
    for route in _api_routes():
        if route.path == "/{rest:path}":
            continue
        for method in sorted(route.methods or ()):
            if method not in ("GET", "HEAD"):
                found.append((method, route.path, route))
    return found


@pytest.fixture(scope="module")
def served(tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[Any, Path]]:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("netdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    runtime.reset()
    built = plugged(create_host(write_www(tmp_path_factory.mktemp("www")), data_dir=folder))
    warm(built)
    yield built, folder
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _snapshot(folder: Path) -> dict[str, str]:
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(folder.glob("*.duckdb"))
    }


def test_every_write_is_walled_for_a_viewer_or_listed_with_its_kind(
    served: tuple[Any, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    app, folder = served
    cfg = start_operational(monkeypatch)
    cookie = session_cookie(cfg, GRADE_ACCOUNTS[grades.VIEWER])
    before = _snapshot(folder)

    open_now: dict[tuple[str, str], tuple[int, Any]] = {}
    for index, (method, path, _route) in enumerate(_writes()):
        target = API + re.sub(r"\{(\w+)(?::\w+)?\}", lambda m: FILL.get(str(m.group(1)), "x"), path)
        headers = {**api_headers(cookie), "idempotency-key": f"net-viewer-{index:04d}"}
        response = http(app, method, target, headers=headers, body=b"{}")
        try:
            code = json.loads(response.body).get("error")
        except ValueError:
            code = None
        assert response.status not in (401, 500), (method, path, response.status, code)
        if not (response.status == 403 and code in GRADE_CODES):
            open_now[(method, path)] = (response.status, code)

    unlisted = {key: got for key, got in open_now.items() if key not in VIEWER_OPEN}
    assert unlisted == {}, "열람에게 벽 없이 열린 쓰기 창구 — 종류를 정해 목록에 적거나 벽을 단다"
    stale = sorted(set(VIEWER_OPEN) - set(open_now))
    assert stale == [], "목록에 있으나 열람에게 막힌(또는 사라진) 창구 — 목록에서 뺀다"
    assert _snapshot(folder) == before, "열람으로 부른 쓰기 창구가 DB 파일을 바꿨다"


# --------------------------------------------------------------------------- 정적 근거
@functools.cache
def _gated_methods() -> frozenset[str]:
    from capa_simulation.audit import work
    from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    names: set[str] = set()
    for owner in (DuckDBScenarioRepository, DuckDBEquipmentRepository):
        for name, member in inspect.getmembers(owner):
            if callable(member) and (
                getattr(member, work.EVENT_ATTRIBUTE, None)
                or getattr(member, grades.GATE_ATTRIBUTE, None)
            ):
                names.add(name)
    return frozenset(names)


def _source(function: types.FunctionType) -> str:
    try:
        return inspect.getsource(function)
    except (OSError, TypeError):
        return ""


def _closure_functions(function: types.FunctionType) -> list[types.FunctionType]:
    found: list[types.FunctionType] = []
    for cell in function.__closure__ or ():
        try:
            value = cell.cell_contents
        except ValueError:
            continue
        if isinstance(value, types.FunctionType):
            found.append(value)
    return found


def _ours(value: object) -> bool:
    return isinstance(value, types.FunctionType) and str(value.__module__ or "").startswith(
        "capa_simulation"
    )


def _referenced(function: types.FunctionType) -> tuple[list[types.FunctionType], set[str]]:
    """함수 원문이 가리키는 `capa_simulation` 함수 · 속성 이름."""
    text = _source(function)
    if not text:
        return [], set()
    try:
        tree = ast.parse(textwrap.dedent(text))
    except SyntaxError:
        return [], set()
    space = function.__globals__
    found: list[types.FunctionType] = []
    attributes: set[str] = set()
    for node in ast.walk(tree):
        target: object = None
        if isinstance(node, ast.Name):
            target = space.get(node.id)
        elif isinstance(node, ast.Attribute):
            attributes.add(node.attr)
            if isinstance(node.value, ast.Name):
                owner = space.get(node.value.id)
                if isinstance(owner, types.ModuleType):
                    target = getattr(owner, node.attr, None)
        elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith("capa_simulation"):
            module = __import__(str(node.module), fromlist=[alias.name for alias in node.names])
            for alias in node.names:
                value = getattr(module, alias.name, None)
                if _ours(value):
                    found.append(value)  # type: ignore[arg-type]
        if _ours(target):
            found.append(target)  # type: ignore[arg-type]
    return found, attributes


def _evidence(endpoint: Callable[..., Any]) -> dict[str, bool]:
    """처리기에서 깊이 `DEPTH` 까지 — 벽 표지 · 저장소 표지 메서드 · 직접 쓰기 흔적이 있나."""
    seen: set[int] = set()
    stack: list[tuple[Any, int]] = [(endpoint, 0)]
    wall = repo = direct = False
    gated = _gated_methods()
    while stack:
        function, depth = stack.pop()
        if not isinstance(function, types.FunctionType) or id(function) in seen:
            continue
        seen.add(id(function))
        stack.extend((inner, depth) for inner in _closure_functions(function))
        found, attributes = _referenced(function)
        text = _source(function)
        wall = wall or bool(WALL_MARK.search(text))
        direct = direct or bool(DIRECT_WRITE.search(text))
        repo = repo or bool(attributes & gated)
        if depth < DEPTH:
            stack.extend((inner, depth + 1) for inner in found)
    return {"wall": wall, "repo": repo, "direct": direct}


def test_each_open_kind_has_its_static_evidence() -> None:
    routes = {(method, path): route for method, path, route in _writes()}
    wrong: dict[tuple[str, str], tuple[str, dict[str, bool]]] = {}
    for key, kind in VIEWER_OPEN.items():
        route = routes.get(key)
        assert route is not None, key
        found = _evidence(route.endpoint)
        if kind in (DRAFT, POST_READ, LOG):
            fine = not found["repo"] and not found["direct"]
        else:
            fine = found["wall"] or found["repo"]
        if not fine:
            wrong[key] = (kind, found)
    assert wrong == {}


def test_posts_that_tell_the_reader_to_retry_write_nothing() -> None:
    """서버 답을 받지 못한 POST 가운데 「잠시 뒤 다시 시도하세요」(`lostRead`)로 말하는 창구
    (`shell_texts.READ_POSTS`)는 실제로 있는 POST 이고 저장소 · 파일 쓰기 흔적이 없으며 주소 끝이
    저장 · 적용 · 버리기 낱말이 아니고 저장하는 종류(저장소 벽 · 열람 허용)도 아니다 — 저장됐을 수
    있는 쓰기를 다시 누르라고 하지 않는다. 읽기만 하는 POST 는 모두 그 목록에 있다."""
    routes = {path: route for method, path, route in _writes() if method == "POST"}
    assert set(shell_texts.READ_POSTS) <= set(routes)
    assert {path for (_method, path), kind in VIEWER_OPEN.items() if kind == POST_READ} <= set(
        shell_texts.READ_POSTS
    )
    assert [p for p in shell_texts.READ_POSTS if p.rsplit("/", 1)[-1] in WRITE_WORDS] == []
    saving = (STORE_WALL, VIEWER_ALLOWED)
    saves = {path for (_method, path), kind in VIEWER_OPEN.items() if kind in saving}
    assert saves & set(shell_texts.READ_POSTS) == set()
    found = {path: _evidence(routes[path].endpoint) for path in shell_texts.READ_POSTS}
    assert {path: marks for path, marks in found.items() if marks["repo"] or marks["direct"]} == {}
