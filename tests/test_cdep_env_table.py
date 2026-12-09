# Purpose: C-DEP 환경변수 표의 칸마다 두 입구가 같은 뜻으로 읽는지와 받지 않는 칸을 지킨다.

"""C-DEP 환경변수 표(장부 B6 — 입구 칸을 `react` 로 바꾸기 전에 볼 것).

표(`TABLE`)는 칸 이름 → (갈래, 읽는 자리, 한 줄). 갈래는 다섯이다.

- **같은 함수** — 두 입구가 같은 공용 함수(또는 입구를 고르기 전의 시작 스크립트)로 읽는다. 공용
  함수의 모듈은 새 서버 꾸러미(`capa_simulation.api`)의 import 닫힘 안이어야 한다.
- **시작 스크립트만** — 시작 스크립트(`scripts/container_start.py` · `container_stage.py`)가 입구를
  고르기 전에 읽는다(앱은 읽지 않음). 두 입구에 같다.
- **라이브러리** — 우리 코드는 읽지 않고 라이브러리가 읽는다. 시작 스크립트가 두 입구에 같은 환경
  (`app_environment`)을 넘긴다.
- **새 서버만** — 새 서버 꾸러미만 읽는다(운영 표에 넣을 수 있는 새 칸).
- **운영 표에 넣지 않음** — 시험 · 개발 칸이거나 시작 스크립트가 덮거나 빼는 칸.

닫힌 세계 — 앱 코드의 문자열 리터럴과 운영 문서 넷의 이름을 모은 것(겉보기만 닮은 이름
`LOOKALIKES` 를 뺌)이 표 열쇠와 같아야 한다. 읽는 자리는 AST 로 훑는다(`environ.get` · `pop` ·
첨자 · `in` · `os.getenv` · 도우미 `value` · `_memory_share_enabled`) — 새 서버에 다른 뜻으로 읽는
자리가 생기면 빨강이다. 입구 칸이 두 입구에 같은 환경을 넘기는 것은 `test_container_start.py` 가,
기동 차례가 같은 함수인 것은 `test_cdep_entry.py` 가 지킨다.
"""

from __future__ import annotations

import ast
import inspect
import json
import re
import sys
from collections import defaultdict
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any, NamedTuple

import pytest
from asgi_driver import http

from capa_simulation import module_registry, navigation, settings
from capa_simulation.api import (
    cdep_entry,
    internal_modules_view,
    scenario_register,
    shortening_view,
    space_editor,
    write_gate,
)
from capa_simulation.api.host import create_host
from capa_simulation.auth import names as sso_names
from capa_simulation.components import bigdataquery_registration
from capa_simulation.io import bdq_login, bdq_login_child, company_bigdataquery_adapter
from capa_simulation.io.container_start_report import APP_WITHHELD_ENVIRONMENT

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PACKAGE = PROJECT_ROOT / "src" / "capa_simulation"
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import container_start  # noqa: E402

FIXTURE_MODULES = PROJECT_ROOT / "tests" / "fixtures" / "modules"

SAME = "같은 함수"
START = "시작 스크립트만"
LIBRARY = "라이브러리"
NEW = "새 서버만"
OFF = "운영 표에 넣지 않음"
KINDS = (SAME, START, LIBRARY, NEW, OFF)

# 환경변수처럼 보이는 이름의 꼴(끝이 `_` 인 머리 글자 — `CAPA_S3_` 같은 묶음 이름 — 는 뺀다).
_NAME = re.compile(
    r"^(CAPA_[A-Z0-9_]*[A-Z0-9]|ADFS_[A-Z0-9_]*[A-Z0-9]|JWT_SECRET_KEY|APP_ENV|HTTPS?_PROXY|NO_PROXY)$"
)
_DOC_NAME = re.compile(
    r"\b(CAPA_[A-Z0-9_]*[A-Z0-9]|ADFS_[A-Z0-9_]*[A-Z0-9]|JWT_SECRET_KEY|APP_ENV|HTTPS?_PROXY|NO_PROXY)\b"
)
# 겉보기만 닮은 이름 — 환경변수가 아니다.
LOOKALIKES = {
    "CAPA_RUN_RATE": "기준정보 열 이름(Core_Data 계약)",
    "CAPA_SCENARIO_TAB": "시나리오 관리 탭 key 상수",
}
# 운영 문서 넷 — 사내 운영자가 C-DEP 환경변수 표를 채울 때 보는 곳.
OPS_DOCS = (
    "docs/internal_update_runbook.md",
    "docs/sso_setup.md",
    "docs/objectstore_setup.md",
    "docs/bigdataquery_webide_setup.md",
)
# 읽는 자리를 훑는 앱 파일 — 공용 꾸러미 · 두 입구 · 시작 스크립트 · 지금 화면 파일.
START_SCRIPTS = ("scripts/container_start.py", "scripts/container_stage.py")
ENTRY_FILES = ("capa_server.py", "app.py", "scripts/run_web_server.py")
# 읽기로 치는 부름 — 매핑 읽기 · 지우기와 도우미(`auth.config.load_config` 의 `value`,
# `settings._memory_share_enabled`).
_READ_CALLS = frozenset({"get", "pop", "getenv", "setdefault", "value", "_memory_share_enabled"})


class Row(NamedTuple):
    kind: str
    readers: tuple[str, ...]
    note: str


def _sso(*readers: str, note: str = "start_sso → auth.config") -> Row:
    return Row(SAME, ("auth/config.py::load_config", *readers), note)


_S3_CHECK = "auth/config.py::_check_access_s3"
_S3_LOAD = "io/object_storage.py::load_settings"
_ADAPTER = "io/company_bigdataquery_adapter.py"

TABLE: dict[str, Row] = {
    # 통합인증(`auth.names.SSO_ENVIRONMENT`) — 두 입구 모두 첫 기동 단계 `start_sso` 가 읽는다.
    "ADFS_CLIENT_ID": _sso(),
    "JWT_SECRET_KEY": _sso(),
    "APP_ENV": _sso(
        "components/grid_shared.py::batch_ms",
        note="start_sso → auth.config · 편집기 묶음 쉼(운영이면 개발 덮어쓰기를 안 읽음)",
    ),
    "ADFS_AUTHORIZE_URL": _sso(),
    "ADFS_ISSUER": _sso(),
    "ADFS_SIGNING_CERT": _sso(),
    "CAPA_PUBLIC_URL": _sso(
        "scripts/container_start.py::open_start_stage", note="start_sso · 시작 임시 응답"
    ),
    "CAPA_SSO_SESSION_HOURS": _sso(),
    "CAPA_SSO_SESSION_MAX_HOURS": _sso(),
    "CAPA_SSO": _sso(),
    "ADFS_SCOPE": _sso(),
    "ADFS_RESOURCE": _sso(),
    "ADFS_CLAIM_LOGINID": _sso(),
    "ADFS_CLAIM_USERNAME": _sso(),
    "ADFS_CLAIM_DEPTNAME": _sso(),
    "ADFS_LOGOUT_URL": _sso(),
    "CAPA_ACCESS_ADMINS": _sso(),
    "CAPA_ACCESS_USERS": _sso(),
    "CAPA_ACCESS_CONTACT": _sso(
        "scripts/container_stage.py::contact_of", note="start_sso · 시작 임시 응답"
    ),
    "CAPA_S3_ACCESS_KEY": Row(SAME, (_S3_CHECK,), "start_sso → 접속 명단 S3"),
    "CAPA_S3_SECRET_KEY": Row(SAME, (_S3_CHECK,), "start_sso → 접속 명단 S3"),
    "CAPA_S3_ENDPOINT_URL": Row(SAME, (_S3_CHECK, _S3_LOAD), "start_sso · start_object_sync"),
    "CAPA_S3_BUCKET": Row(SAME, (_S3_CHECK, _S3_LOAD), "start_sso · start_object_sync"),
    "CAPA_S3_REGION": Row(SAME, (_S3_CHECK, _S3_LOAD), "start_sso · start_object_sync"),
    "CAPA_ACCESS_S3_OBJECT": Row(SAME, (_S3_CHECK,), "start_sso → 접속 명단 S3"),
    # 그 밖의 같은 함수.
    "CAPA_S3_PROFILE": Row(SAME, (_S3_LOAD,), "start_object_sync → object_storage"),
    "CAPA_S3_SYNC_MODE": Row(
        SAME, (_S3_LOAD, "scripts/container_start.py::plan_sync"), "시작 동기화 · start_object_sync"
    ),
    "CAPA_S3_KEY_EXPIRES": Row(
        SAME, ("components/object_sync_status.py::key_expiry",), "알림 · Admin 시작 점검"
    ),
    "CAPA_APP_CONTACT_EMAIL": Row(SAME, ("settings.py::app_contact_email",), "문의 메일 칸"),
    "CAPA_AUTO_OFFICIAL_UPDATE": Row(
        SAME, ("auto_update_scheduler.py::scheduler_opted_in",), "자동 갱신 예약 허락"
    ),
    "CAPA_BDQ_CUSTOM_SOURCE": Row(
        SAME,
        (f"{_ADAPTER}::_custom_source_setting", f"{_ADAPTER}::custom_source_on"),
        "끄개 — CUSTOM 원천",
    ),
    "CAPA_BDQ_CUSTOM_TABLE": Row(
        SAME,
        (
            f"{_ADAPTER}::_custom_source_setting",
            f"{_ADAPTER}::_custom_table_text",
            f"{_ADAPTER}::custom_source_problem",
            f"{_ADAPTER}::fetch",
        ),
        "CUSTOM 원천 표 이름",
    ),
    "CAPA_BDQ_LOGIN_LIGHT": Row(
        SAME, ("io/bdq_login_child.py::light_switch_on",), "끄개 — 자동 로그인 가벼운 길"
    ),
    "CAPA_BDQ_SECRET_KEY": Row(
        SAME,
        (
            "io/bdq_login_store.py::_key_text",
            "io/bdq_login_store.py::take_secret_key",
            "scripts/container_start.py::from_environ",
        ),
        "start_bdq_login(기동 때 읽고 환경에서 뺌)",
    ),
    "CAPA_BDQ_USER_NAME": Row(
        SAME,
        (
            "io/bdq_login_store.py::account_of",
            f"{_ADAPTER}::_texts_to_hide",
            f"{_ADAPTER}::resolve_user_name",
            "scripts/container_start.py::collect_report",
            "scripts/container_start.py::from_environ",
            "scripts/container_start.py::runtime_facts",
            "scripts/container_start.py::token_step",
            "scripts/container_start.py::user_name_step",
        ),
        "조회 계정 · 시작 토큰 단계",
    ),
    "CAPA_DUCKDB_MEMORY_LIMIT": Row(
        SAME, ("persistence/duckdb_memory.py::memory_limit_setting",), "DuckDB 메모리 상한"
    ),
    "CAPA_MODULES_DISABLED": Row(
        SAME,
        ("module_registry.py::discovered", "api/internal_modules_view.py::root_identity"),
        "끄개 — 모듈(판정은 module_registry · 새 서버 쪽은 지문 머리 요약값)",
    ),
    "CAPA_MODULES_ROOT": Row(
        SAME,
        (
            "components/module_status.py::environment_caption",
            "module_registry.py::discovered",
            "module_registry.py::modules_root",
        ),
        "모듈 뿌리",
    ),
    "CAPA_SHARE_SESSION_TABLES": Row(
        SAME, ("settings.py::share_session_tables_enabled",), "끄개 — 세션 표 공유"
    ),
    "CAPA_SHARE_STRINGS": Row(SAME, ("settings.py::share_strings_enabled",), "끄개 — 글자 칸 공유"),
    # 시작 스크립트만.
    "CAPA_FRONTEND": Row(START, ("scripts/container_start.py::choose_entry",), "입구 칸"),
    "CAPA_ARTIFACTORY_USER": Row(
        START,
        ("scripts/container_start.py::from_environ", "scripts/container_start.py::install_step"),
        "패키지 설치",
    ),
    "CAPA_ARTIFACTORY_TOKEN": Row(
        START,
        ("scripts/container_start.py::from_environ", "scripts/container_start.py::install_step"),
        "패키지 설치(앱에 넘기지 않음)",
    ),
    "CAPA_BDQ_TOKEN": Row(
        START, ("scripts/container_start.py::token_step",), "토큰 파일(앱에 넘기지 않음)"
    ),
    "CAPA_COMPANY_INDEX_URL": Row(START, (), "pip 이 requirements-company.txt 의 ${…} 로 읽음"),
    # 라이브러리.
    "HTTP_PROXY": Row(LIBRARY, (), "프록시"),
    "HTTPS_PROXY": Row(LIBRARY, (), "프록시"),
    "NO_PROXY": Row(LIBRARY, (), "프록시"),
    # 새 서버만.
    "CAPA_WEB_HEAVY_LIMIT": Row(NEW, ("api/heavy_gate.py::from_env",), "무거운 요청 동시 수"),
    "CAPA_WEB_HEAVY_WAIT_SECONDS": Row(NEW, ("api/heavy_gate.py::from_env",), "무거운 요청 대기"),
    "CAPA_WEB_DRAFT_TTL_HOURS": Row(NEW, ("api/draft_life.py::ttl_seconds",), "편집본 수명"),
    # 끄개 — 편집기 묶음 쉼은 두 입구 같은 함수(새 화면은 Space 층 편집기 「호기 정보」 창 칸),
    # Streamlit 구역 감싸기 몫은 새 화면에 없다.
    "CAPA_EDITOR_SCOPES": Row(
        SAME,
        ("settings.py::editor_scopes_enabled",),
        "끄개 — 편집기 묶음 쉼(구역 감싸기는 지금 화면만)",
    ),
    # 운영 표에 넣지 않음.
    "CAPA_WEB_DATA_DIR": Row(
        OFF,
        ("api/host.py::create_host_from_env", "scripts/run_web_server.py::main"),
        "시험 빌드 입구 사본 폴더 — C-DEP 입구는 받지 않음",
    ),
    "CAPA_WEB_TODAY_QUERY": Row(
        OFF,
        (
            "api/shortening_view.py::parse_ask",
            "api/shortening_view.py::request_today",
            "api/space_editor.py::_requested_today",
        ),
        "시험 판 스위치 — C-DEP 입구가 기동 때 뺌",
    ),
    "CAPA_CDEP_CONTAINER": Row(
        OFF,
        ("api/data_place.py::on_cdep", "auth/config.py::load_config"),
        "시작 스크립트가 늘 세움(표 값은 덮음)",
    ),
    "CAPA_BDQ_REFRESH_TOKEN": Row(OFF, (), "걷은 옛 칸 — 시작 스크립트가 앱에 넘기지 않음"),
    "CAPA_MODULES_DATA_ROOT": Row(OFF, ("module_registry.py::data_root",), "시험 칸"),
    "CAPA_MODULES_TEST_RUN": Row(OFF, ("module_helpers.py::in_module_test_run",), "시험 칸"),
    "CAPA_DEV_BATCH_MS": Row(
        OFF, ("components/grid_shared.py::batch_ms",), "개발 측정 칸(운영 APP_ENV 면 안 읽음)"
    ),
    "CAPA_USAGE_LOG": Row(OFF, (), "지금 읽지 않음(사용 기록 스위치 자리)"),
}

# 같은 함수 갈래에 끼어 있어도 되는 자리 — 까닭.
EXTRA_READERS = {
    "api/internal_modules_view.py::root_identity": "지문 머리 — 값은 요약값으로만 싣는다",
}
# 끄개 여섯(운영 런북 「끄개」) — 아래 끄개 시험이 하나씩 맞댄다.
TOGGLES = (
    "CAPA_BDQ_CUSTOM_SOURCE",
    "CAPA_EDITOR_SCOPES",
    "CAPA_SHARE_SESSION_TABLES",
    "CAPA_SHARE_STRINGS",
    "CAPA_BDQ_LOGIN_LIGHT",
    "CAPA_MODULES_DISABLED",
)
# Streamlit 구역 감싸기 — 새 서버 꾸러미 · 입구가 부르지 않는다(`CAPA_EDITOR_SCOPES` 의 그 몫은 새
# 화면에 없다).
SCOPE_WRAPPERS = frozenset({"fragment_scope", "editor_scopes_enabled"})


def _app_files() -> list[Path]:
    files = sorted(PACKAGE.rglob("*.py")) + sorted((PROJECT_ROOT / "app_pages").rglob("*.py"))
    files += [PROJECT_ROOT / name for name in (*ENTRY_FILES, *START_SCRIPTS)]
    return files


def _label(path: Path) -> str:
    try:
        return path.relative_to(PACKAGE).as_posix()
    except ValueError:
        return path.relative_to(PROJECT_ROOT).as_posix()


def _trees() -> dict[str, ast.Module]:
    return {
        _label(path): ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for path in _app_files()
    }


def _constants(trees: dict[str, ast.Module]) -> dict[str, set[str]]:
    """모듈 수준 이름 → 환경변수 글 — 다른 이름으로 다시 든 것
    (`SECRET_KEY_ENV = BDQ_SECRET_KEY_ENV`)도 푼다."""
    found: dict[str, set[str]] = defaultdict(set)
    for _round in range(3):
        for tree in trees.values():
            for node in tree.body:
                if not isinstance(node, (ast.Assign, ast.AnnAssign)) or node.value is None:
                    continue
                target = node.targets[0] if isinstance(node, ast.Assign) else node.target
                text = _literal(node.value, found)
                if text is not None and isinstance(target, ast.Name):
                    found[target.id].add(text)
    return found


def _literal(node: ast.AST, constants: dict[str, set[str]]) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value if _NAME.match(node.value) and node.value not in LOOKALIKES else None
    name = (
        node.id
        if isinstance(node, ast.Name)
        else node.attr
        if isinstance(node, ast.Attribute)
        else None
    )
    if name is not None and len(constants.get(name, ())) == 1:
        return next(iter(constants[name]))
    return None


def _read_sites(trees: dict[str, ast.Module]) -> dict[str, set[str]]:
    constants = _constants(trees)
    sites: dict[str, set[str]] = defaultdict(set)

    def visit(label: str, node: ast.AST, scope: str | None) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            scope = node.name if scope is None else f"{scope}.{node.name}"
        key: ast.AST | None = None
        if isinstance(node, ast.Call) and node.args:
            func = node.func
            called = (
                func.attr
                if isinstance(func, ast.Attribute)
                else func.id
                if isinstance(func, ast.Name)
                else ""
            )
            key = node.args[0] if called in _READ_CALLS else None
        elif isinstance(node, ast.Subscript) and not isinstance(node.ctx, ast.Store):
            key = node.slice
        elif isinstance(node, ast.Compare) and any(
            isinstance(op, (ast.In, ast.NotIn)) for op in node.ops
        ):
            key = node.left
        text = None if key is None else _literal(key, constants)
        if text is not None:
            sites[text].add(f"{label}::{scope}")
        for child in ast.iter_child_nodes(node):
            visit(label, child, scope)

    for label, tree in trees.items():
        visit(label, tree, None)
    return sites


def _zone(reader: str) -> str:
    place = reader.split("::", 1)[0]
    if place.startswith("api/"):
        return "api"
    if place in START_SCRIPTS:
        return "start"
    if place in ENTRY_FILES or place.startswith("app_pages/"):
        return "entry"
    return "shared"


def _module_files() -> dict[str, Path]:
    found: dict[str, Path] = {}
    for path in PACKAGE.rglob("*.py"):
        parts = list(path.relative_to(PACKAGE.parent).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        found[".".join(parts)] = path
    return found


def _new_server_closure() -> set[str]:
    """새 서버 꾸러미(`capa_simulation.api`)에서 닿는 앱 모듈 — 함수 안 import 를 포함한
    정적 닫힘."""
    files = _module_files()

    def imports(name: str, path: Path) -> set[str]:
        package = name if path.name == "__init__.py" else name.rpartition(".")[0]
        out: set[str] = set()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                out.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                if node.level:
                    anchor = package.split(".")[: len(package.split(".")) - (node.level - 1)]
                    base = ".".join([*anchor, base] if base else anchor)
                out.add(base)
                out.update(f"{base}.{alias.name}" for alias in node.names)
        return {module for module in out if module in files}

    seen: set[str] = set()
    todo = [name for name in files if name.startswith("capa_simulation.api")]
    while todo:
        name = todo.pop()
        if name not in seen:
            seen.add(name)
            todo.extend(imports(name, files[name]) - seen)
    return seen


def _new_server_names() -> set[str]:
    """새 서버 꾸러미 · 입구 파일이 쓰는 이름(Name · 속성 · import 한 이름)."""
    seen: set[str] = set()
    paths = [*sorted((PACKAGE / "api").rglob("*.py")), PROJECT_ROOT / "scripts/run_web_server.py"]
    for path in paths:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Name):
                seen.add(node.id)
            elif isinstance(node, ast.Attribute):
                seen.add(node.attr)
            elif isinstance(node, ast.ImportFrom):
                seen.update((node.module or "").split("."))
                seen.update(alias.name for alias in node.names)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    seen.update(alias.name.split("."))
    return seen


@pytest.fixture(scope="module")
def sites() -> dict[str, set[str]]:
    return _read_sites(_trees())


def test_the_table_covers_every_name_the_app_and_the_ops_docs_carry() -> None:
    trees = _trees()
    in_code = {
        node.value
        for tree in trees.values()
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and _NAME.match(node.value)
    }
    in_docs: set[str] = set()
    for doc in OPS_DOCS:
        in_docs |= set(_DOC_NAME.findall((PROJECT_ROOT / doc).read_text(encoding="utf-8")))
    universe = (in_code | in_docs) - set(LOOKALIKES)
    assert sorted(universe - set(TABLE)) == [], "표에 없는 칸 — 갈래를 정해 TABLE 에 넣는다"
    assert sorted(set(TABLE) - universe) == [], "코드 · 운영 문서에 없는 칸이 표에 남음"
    assert {row.kind for row in TABLE.values()} <= set(KINDS)
    assert set(sso_names.SSO_ENVIRONMENT) <= set(TABLE)
    assert all(TABLE[name].kind == SAME for name in sso_names.SSO_ENVIRONMENT)


def test_every_read_site_is_the_one_the_table_names(sites: dict[str, set[str]]) -> None:
    """칸마다 읽는 함수가 표와 같다 — 새 서버에 사사로운 읽기가 생기거나 읽는 함수가 옮겨 가면
    빨강이다(어느 입구가 그 함수에 닿는지는 아래 갈래 시험)."""
    constants = _constants(_trees())
    clashes = {name: sorted(texts) for name, texts in constants.items() if len(texts) > 1}
    assert clashes == {}, "같은 상수 이름이 다른 칸을 가리키면 읽는 자리를 풀 수 없다"
    mismatched = {
        name: (sorted(sites.get(name, ())), sorted(row.readers))
        for name, row in TABLE.items()
        if set(sites.get(name, ())) != set(row.readers)
    }
    assert mismatched == {}
    assert sorted(set(sites) - set(TABLE)) == []


def test_same_function_names_are_read_by_shared_code_the_new_server_reaches() -> None:
    reached = _new_server_closure()
    for name, row in TABLE.items():
        if row.kind != SAME:
            continue
        zones = {reader: _zone(reader) for reader in row.readers if reader not in EXTRA_READERS}
        assert set(zones.values()) <= {"shared", "start"}, name
        assert "shared" in zones.values(), name
        for reader, zone in zones.items():
            if zone != "shared":
                continue
            module = "capa_simulation." + reader.split("::", 1)[0].removesuffix(".py").replace(
                "/", "."
            )
            assert module in reached, f"{name}: 새 서버가 {module} 에 닿지 않음"


def test_start_library_and_new_server_names_stay_on_their_side() -> None:
    for name, row in TABLE.items():
        zones = {_zone(reader) for reader in row.readers}
        if row.kind == START:
            assert zones <= {"start"}, name
        elif row.kind == LIBRARY:
            assert zones == set(), name
        elif row.kind == NEW:
            assert zones == {"api"}, name


def test_the_start_script_hands_both_entries_the_whole_table_alike() -> None:
    """입구 칸과 상관없이 같은 환경 — 표의 칸은 그대로 가고 비밀 셋만 빠지고 C-DEP 표지는 덮인다."""
    table = {name: f"demo-{index}" for index, name in enumerate(sorted(TABLE))}
    for entry in ("", "react", "streamlit"):
        environ = {**table, "CAPA_FRONTEND": entry} if entry else dict(table)
        handed = container_start.app_environment(environ)
        expected = {k: v for k, v in environ.items() if k not in APP_WITHHELD_ENVIRONMENT}
        expected[sso_names.ENV_CDEP_CONTAINER] = sso_names.CDEP_CONTAINER_VALUE
        assert handed == expected
    assert set(APP_WITHHELD_ENVIRONMENT) == {
        "CAPA_ARTIFACTORY_TOKEN",
        "CAPA_BDQ_TOKEN",
        "CAPA_BDQ_REFRESH_TOKEN",
    }


def test_the_today_query_switch_is_dropped_by_the_cdep_entry_even_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """장부 B6 — `APP_ENV=prod` + `CAPA_WEB_TODAY_QUERY=1` 이어도 새 입구에서는 질의 today 가
    먹지 않는다(입구가 기동 맨 앞에서 칸을 뺀다)."""
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("CAPA_WEB_TODAY_QUERY", "1")
    asked = date(2026, 1, 15)
    sentinel = date(2030, 6, 1)
    monkeypatch.setattr("capa_simulation.api.app.business_today", lambda: sentinel)
    assert space_editor._requested_today(asked.isoformat()) == asked
    assert shortening_view.request_today({"today": asked.isoformat()}) == asked
    calls = {name: (lambda *args: None) for name in cdep_entry.BOOT_ORDER}
    assert cdep_entry.start_services(calls) == []
    assert space_editor._requested_today(asked.isoformat()) is None
    assert shortening_view.request_today({"today": asked.isoformat()}) == sentinel
    assert cdep_entry.TEST_ONLY_ENVIRONMENT == ("CAPA_WEB_TODAY_QUERY",)


def test_the_cdep_entry_takes_no_copy_folder() -> None:
    marked = {sso_names.ENV_CDEP_CONTAINER: sso_names.CDEP_CONTAINER_VALUE}
    plain = cdep_entry.data_place(marked)
    copied = cdep_entry.data_place({**marked, "CAPA_WEB_DATA_DIR": "/elsewhere/copy"})
    assert copied == plain
    assert TABLE["CAPA_WEB_DATA_DIR"].kind == OFF


def test_the_editor_scope_switch_reaches_the_new_floor_editor_through_the_same_wait(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`CAPA_EDITOR_SCOPES` — 지금 화면의 두 몫 가운데 편집기 묶음 쉼(`grid_shared.batch_ms`)은
    새 서버도 같은 함수다: 새 서버 Space 층 편집기 data 는 `render_space_layout_editor` 를 부품
    대역으로 불러 받은 것(`sheetSendMs` 포함)이고 새 화면이 같은 등록 글(`editor.js`)로 그린다.
    Streamlit 구역 감싸기 몫은 새 서버가 부르지 않는다. `CAPA_DEV_BATCH_MS` 는 같은 함수의 개발
    덮어쓰기이고 운영(`APP_ENV=prod`)이면 읽지 않는다."""
    from capa_simulation.components import grid_shared, space_layout_editor

    floor_editor = inspect.getsource(space_editor.floor_editor)
    assert "_captured(\n        render_space_layout_editor," in floor_editor
    assert '"sheetSendMs": grid_shared.batch_ms(SHEET_SEND_MS)' in inspect.getsource(
        space_layout_editor.render_space_layout_editor
    )
    script = PACKAGE / "components" / "space_layout_editor_assets" / "editor.js"
    assert "data.sheetSendMs" in script.read_text(encoding="utf-8")
    wait = space_layout_editor.SHEET_SEND_MS
    low, _high = grid_shared.BATCH_OVERRIDE_RANGE
    assert grid_shared.batch_ms(wait) == wait
    monkeypatch.setenv("CAPA_EDITOR_SCOPES", "off")
    assert grid_shared.batch_ms(wait) == grid_shared.ORDINARY_SEND_MS != wait
    monkeypatch.delenv("CAPA_EDITOR_SCOPES")
    monkeypatch.setenv(grid_shared.BATCH_OVERRIDE_ENV, str(low))
    assert grid_shared.batch_ms(wait) == low != wait
    monkeypatch.setenv("APP_ENV", "prod")
    assert grid_shared.batch_ms(wait) == wait
    assert sorted(SCOPE_WRAPPERS & _new_server_names()) == []
    # 새 화면 자체 편집 표는 묶음 쉼 data 를 받지 않는다(이 끄개는 위 Space 층 편집기 한 곳만).
    carried = re.compile(r"\b(sendMs|sheetSendMs)\b")
    own = [
        path.relative_to(PROJECT_ROOT).as_posix()
        for path in sorted((PROJECT_ROOT / "frontend" / "src").rglob("*.ts*"))
        if carried.search(path.read_text(encoding="utf-8"))
    ]
    assert own == []


def test_the_custom_source_toggle_means_the_same_on_the_new_window(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 지금 화면 「DB 등록」 탭이 들인 판정 함수가 새 창구의 것과 같은 객체다.
    shown = vars(bigdataquery_registration)["custom_source_problem"]
    assert shown is company_bigdataquery_adapter.custom_source_problem
    monkeypatch.delenv(company_bigdataquery_adapter.BDQ_CUSTOM_TABLE_ENV, raising=False)
    problem = company_bigdataquery_adapter.custom_source_problem()
    assert problem is not None
    assert scenario_register.configuration()["custom_problem"] == problem
    monkeypatch.setenv(company_bigdataquery_adapter.BDQ_CUSTOM_SOURCE_ENV, "off")
    assert company_bigdataquery_adapter.custom_source_problem() is None
    assert scenario_register.configuration()["custom_problem"] is None


@pytest.fixture
def host(tmp_path: Path) -> Iterator[Any]:
    from capa_simulation.persistence.cache import get_scenario_repository

    write_gate.BOOK.clear()
    folder = tmp_path / "webdb"
    folder.mkdir()
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    internal_modules_view._IDENTITY.clear()
    try:
        yield create_host(tmp_path / "www", data_dir=folder)
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
        internal_modules_view._IDENTITY.clear()
        module_registry.clear_discovery_cache()


def _module_box(app: Any) -> Any:
    response = http(app, "GET", "/api/v1/shell/modules")
    assert response.status == 200
    return json.loads(response.body)["data"]["box"]


def test_the_modules_switch_closes_the_new_box_like_the_current_index(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(module_registry.ROOT_ENV_VAR, str(FIXTURE_MODULES))
    module_registry.clear_discovery_cache()
    assert navigation.module_scan().active
    assert _module_box(host) is not None
    monkeypatch.setenv(module_registry.DISABLED_ENV_VAR, "*")
    module_registry.clear_discovery_cache()
    assert navigation.module_scan().active == ()
    assert _module_box(host) is None


def test_the_light_and_share_switches_are_one_function_for_both_entries() -> None:
    """가벼운 길 · 메모리 공유 끄개 — 두 입구가 같은 기동 단계(`start_bdq_login`)와 같은 공용 모듈
    (persistence · reference_cache)을 거치므로 함수 하나의 판정이 곧 두 입구의 판정이다."""
    assert cdep_entry.default_calls()["start_bdq_login"] is bdq_login.start_in_app
    light = bdq_login_child.LIGHT_SWITCH_ENV
    assert bdq_login_child.light_switch_on({}) is True
    assert bdq_login_child.light_switch_on({light: " OFF "}) is False
    for name, switch in (
        ("CAPA_SHARE_STRINGS", settings.share_strings_enabled),
        ("CAPA_SHARE_SESSION_TABLES", settings.share_session_tables_enabled),
        ("CAPA_EDITOR_SCOPES", settings.editor_scopes_enabled),
    ):
        assert switch({}) is True and switch({name: "off"}) is False, name
    assert set(TOGGLES) <= set(TABLE)
    assert {TABLE[name].kind for name in TOGGLES} == {SAME}
