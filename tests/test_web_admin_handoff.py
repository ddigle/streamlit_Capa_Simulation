# Purpose: 새 서버 Admin 「전달 묶음」 창구가 칸 열둘 · 한 덩이 꼴 · 상한 · 끝 줄 셈을 지키고,
# 원천마다 심은 비밀 꼴 값을 싣지 않는지 본다.

"""Admin 「전달 묶음」(`api.handoff_bundle` — `POST /api/v1/admin/handoff`, 보드 답 D4-C).

- 줄 1 늘 전부: 칸은 늘 열둘이고 이 서버에 없는 칸은 `없음 <까닭>` 이다. 압축 줄은 「배포 확인」 의
  「한 줄 복사」 와 글자까지 같다.
- 줄 2 꼴: 머리 줄 → `[칸]` 마다 줄 → 끝 줄 `끝 전달묶음; 칸 n/N; 줄 n; 글자 n` — 줄 · 글자는 끝 줄
  위 글의 수다. 상한 150줄 · 12,000자를 넘으면 긴 칸부터 덜고 `남김 n줄`.
- 줄 3 거름(보안 몫): 원천마다 합성 비밀 꼴 값(계정 · pod · 경로 · 주소 · 토큰 · 모듈 id · 공정명 ·
  변경 메모 · 공지 본문 · 알림 글)을 심고 묶음에 하나도 없음을 본다. 빈칸 · `/` · `@` 없는
  낱말(호스트 이름 · 계정 · 표 이름 꼴)도 심어 꼴만 보는 길이 없음을 함께 본다. 거름이 칸 짓개의
  허용 꼴에서 나온다는 것은 반대 시험(심은 글을 그대로 싣는 짓개는 그 글이 묶음에 남음)으로 함께
  본다.
"""

from __future__ import annotations

import json
import re
import types
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from typing import Any

import pandas as pd
import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, handoff_bundle
from capa_simulation.api.host import create_host
from capa_simulation.auth import grades, request_context

V = "/api/v1"
BLOCK = "admin_area/handoff"
# 심는 비밀 꼴 값 — 어느 것도 묶음에 남으면 안 된다.
SECRETS = (
    "DEMO_",
    "ABCDEF123SECRETVALUE",
    "demo",
    "secret",
    "/home",
    "://",
    "@",
    "de***",
    "rm -rf",
    "<script",
    "gildong",
    "corp.example",
    "PKG_TABLE",
)
KEYBOARD = re.compile(r"[0-9A-Za-z가-힣 .,;:()/?_\-=+%·→—\[\]~]+")


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Any]:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("handoffdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _post(app: Any, body: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
    response = http(
        app,
        "POST",
        V + "/admin/handoff",
        headers={"content-type": "application/json"},
        body=json.dumps(body or {}).encode("utf-8"),
    )
    return response.status, json.loads(response.body)


def _bundle(app: Any, body: dict[str, Any] | None = None) -> dict[str, Any]:
    status, answer = _post(app, body)
    assert status == 200, answer
    block: dict[str, Any] = answer["data"]["blocks"][BLOCK]
    return block


def _section(text: str, name: str) -> list[str]:
    """`[name]` 다음부터 다음 `[` 칸 · 끝 줄 앞까지의 줄."""
    lines = text.split("\n")
    start = lines.index(f"[{name}]") + 1
    found: list[str] = []
    for line in lines[start:]:
        if line.startswith("[") or line.startswith(handoff_bundle.END_KEY):
            break
        found.append(line)
    return found


def _end_counts(text: str) -> tuple[int, int]:
    *above, end = text.split("\n")
    match = re.fullmatch(r"끝 전달묶음; 칸 \d+/12; 줄 (\d+); 글자 ([\d,]+)", end)
    assert match, end
    assert int(match.group(1)) == len(above)
    assert int(match.group(2).replace(",", "")) == len("\n".join(above))
    return len(above), len("\n".join(above))


# --------------------------------------------------------------------------- 꼴 · 늘 전부
def test_the_bundle_always_carries_twelve_sections_in_order_and_names_the_absent(
    host: Any,
) -> None:
    """개발 서버(운영 칸이 서지 않음)에서도 칸 열둘이 차례대로 서고, 없는 칸은 까닭 낱말과 함께
    `없음`."""
    block = _bundle(host)
    text = block["text"]
    lines = text.split("\n")
    assert lines[0].startswith("전달묶음 1; 판 ")
    assert "; 입구 새화면; 서버 개발; 지음 " in lines[0]
    heads = [line[1:-1] for line in lines if line.startswith("[") and line.endswith("]")]
    assert heads == list(handoff_bundle.SECTIONS)
    assert [item["name"] for item in block["sections"]] == list(handoff_bundle.SECTIONS)
    assert block["total"] == 12
    for name in (
        "서버 시작 점검",
        "DB 동기화",
        "BDQ 자동 로그인",
        "통합인증",
        "접속 명단",
        "작업 기록",
    ):
        assert _section(text, name) == ["없음 이 서버에 없음"], name
    assert _section(text, "운영 탐침") == ["없음 이 서버에 없음"]
    absent = [item["name"] for item in block["sections"] if not item["present"]]
    assert f"칸 {12 - len(absent)}/12(없음 " in lines[0]
    assert _section(text, "알림") == ["열린 0 = 확인 0 + 조치 0 + 오류 0"]
    assert _section(text, "공지") == ["지금 없음"]
    settings_lines = _section(text, "공용 설정")
    assert settings_lines[0].startswith("표시명 ")
    assert "부대공정 " in settings_lines[1]
    above, chars = _end_counts(text)
    # 면 제목 줄의 셈은 끝 줄과 같은 정의(끝 줄 위 글) — 한 화면에 두 수가 서지 않는다.
    assert (block["lines"], block["chars"]) == (above, chars)
    assert len(text) == chars + 1 + len(text.split("\n")[-1])
    for line in lines:
        assert KEYBOARD.fullmatch(line), line
    assert block["file"].startswith("전달묶음_") and block["file"].endswith(".txt")


def test_the_compact_line_is_the_one_line_copy_of_deploy_check_letter_for_letter(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """압축 줄 = 「배포 확인」 펼침의 「한 줄 복사」 글(같은 함수 `deploy_check_now`)."""
    from capa_simulation.components import container_start_check

    monkeypatch.setattr(container_start_check, "start_check_alert_possible", lambda: True)
    response = http(host, "GET", V + "/admin/deploy-check")
    line = json.loads(response.body)["data"]["blocks"]["admin_area/deploy_check"]["line"]
    text = _bundle(host)["text"]
    assert _section(text, "압축 줄") == [line]


def test_a_viewer_cannot_build_the_bundle(host: Any) -> None:
    grades.install_caller_source(lambda: grades.Caller(grades.VIEWER))
    try:
        status, answer = _post(host)
    finally:
        request_context.install_api_judge()
    assert status == 403 and answer["error"] == "admin_locked"


# --------------------------------------------------------------------------- 상한
def test_a_long_section_is_cut_from_its_end_under_the_caps_with_what_was_left(
    host: Any,
) -> None:
    """칸 하나가 300줄이면 그 칸 끝을 덜어 150줄 · 12,000자 안에 들고 `남김 n줄` 을 단다 — 압축 줄은
    덜지 않고 끝 줄 셈은 끝 줄 위 글과 맞는다."""
    long = tuple(f"모듈 줄 {index:03d}; 켜짐" for index in range(300))
    facts = handoff_bundle.Facts(
        builders={handoff_bundle.MODULES: lambda _s: handoff_bundle.Part("모듈", long)}
    )
    bundle = handoff_bundle.build(facts)
    above, chars = _end_counts(bundle.text)
    assert above + 1 <= handoff_bundle.LINE_LIMIT
    assert len(bundle.text) <= handoff_bundle.CHAR_LIMIT
    kept = _section(bundle.text, "모듈")
    left = bundle.left["모듈"]
    assert kept[-1] == f"남김 {left}줄" and len(kept) - 1 + left == 300
    assert kept[0] == long[0]
    assert len(_section(bundle.text, "압축 줄")) == 1
    assert chars == len("\n".join(bundle.text.split("\n")[:-1]))

    wide = tuple("가" * 4000 for _ in range(5))
    facts = handoff_bundle.Facts(
        builders={handoff_bundle.SETTINGS: lambda _s: handoff_bundle.Part("공용 설정", wide)}
    )
    bundle = handoff_bundle.build(facts)
    assert len(bundle.text) <= handoff_bundle.CHAR_LIMIT
    assert _section(bundle.text, "공용 설정")[-1].startswith("남김 ")
    _end_counts(bundle.text)


# --------------------------------------------------------------------------- 거름
class _Step:
    def __init__(self, status: str, reason: str) -> None:
        self.status = status
        self.reason = reason


def _planted_report() -> Any:
    return types.SimpleNamespace(
        written_at="2026-12-13T09:00:00+09:00",
        bigdataquery_version="2.5.0; rm -rf /home/demo",
        token_file_exists=True,
        token_file_path="/home/demo-user/.bdq/token",
        user_name_masked="de***",
        os_user_masked="de***",
        home_masked="/home/de***",
        missing_environment=("CAPA_FRONTEND", "DEMO_MISSING_ENV", "bad value /home/x"),
        pip_tail=("https://demo.example.invalid/simple DEMO_PIP",),
        sso_environment={
            "ADFS_CLIENT_ID": True,
            "demo lower https://x": False,
            "DEMO_SSO_SECRET_NAME": True,
        },
        sync=types.SimpleNamespace(
            pod="demo-secret-pod-7f9c",
            pull_seconds=2.4,
            started_at_utc="DEMO /home/x",
            duckdb_memory_limit="800.0 MiB",
            duckdb_threads="demo-prod-db01",
        ),
    )


@pytest.fixture
def planted(monkeypatch: pytest.MonkeyPatch, host: Any) -> Iterator[None]:
    """원천마다 비밀 꼴 값을 심는다 — 칸이 모두 서는 운영 서버 꼴."""
    from capa_simulation import deploy_check, notice_board, object_sync_worker, server_life
    from capa_simulation.api import admin_access, admin_diag, data_place
    from capa_simulation.audit import read, spool
    from capa_simulation.auth import access_store, grade_store, runtime
    from capa_simulation.auth.config import SsoMode
    from capa_simulation.components import container_start_check, object_sync_status, sso_status
    from capa_simulation.io import container_start_report
    from capa_simulation.module_registry import ModuleRecord, ModuleScan
    from capa_simulation.persistence.cache import (
        clear_global_process_rename_cache,
        get_scenario_repository,
    )

    # 서버 시작 점검
    monkeypatch.setattr(container_start_check, "start_check_alert_possible", lambda: True)
    monkeypatch.setattr(container_start_report, "read_container_start_report", _planted_report)
    monkeypatch.setattr(container_start_check, "start_verdict", lambda _r: "실패 있음")
    monkeypatch.setattr(
        handoff_bundle,
        "_start_steps",
        lambda _r: [
            (
                "bigdataquery 설치",
                "실패",
                "DEMO_INSTALL_REASON /home/demo-user/.local 에 깔 수 없음",
            ),
            ("로그인 토큰 파일", "건너뜀", "자동 로그인 사용"),
            (
                "CUSTOM 원천 표",
                "실패",
                "CUSTOM 원천 표 환경변수(CAPA_BDQ_CUSTOM_TABLE)가 없습니다 — DuckDB 기본",
            ),
            ("시각대", "실패", "pod demo-secret-pod-7f9c 의 시각대 모름"),
            ("S3 키 기한", "실패", "키 값 ABCDEF123SECRETVALUE 가 틀림"),
            ("demo-secret-step", "정상", ""),
            ("요청자 계정", "demo secret status", "de*** 계정"),
        ],
    )
    monkeypatch.setattr(
        server_life,
        "current",
        lambda: server_life.LifeState(
            server_life.PreviousEnd("demo-secret-kind"), "2026-12-13T00:00:00Z", True
        ),
    )
    # DB 동기화
    status = object_sync_worker.WorkerStatus(
        alive=True,
        phase="idle",
        last_tick=0.0,
        seq=18,
        last_success_utc="DEMO_TIME /home/x",
        failure_kind="demo-prod-db01.corp.example",
        failures=2,
    )
    health = object_sync_worker.SyncHealth(object_sync_worker.TITLE_FAILED, blocked="demo.gildong")
    monkeypatch.setattr(data_place, "sync_panel_applies", lambda: True)
    monkeypatch.setattr(object_sync_status, "current_health", lambda: (status, health))
    # BDQ 자동 로그인
    monkeypatch.setattr(admin_diag, "bdq_section", lambda: {"visible": True})
    monkeypatch.setattr(
        deploy_check,
        "collect_login",
        lambda: deploy_check.login_cell(
            deploy_check.LoginFacts(state="stopped", stop_reason="demo secret /home/x")
        ),
    )
    # 통합인증
    cert = types.SimpleNamespace(
        not_after=datetime.now(timezone.utc) + timedelta(days=212, hours=12),
        x5t="DEMO_X5T_SECRET",
        sha256="DEMO_SHA256_SECRET",
        key_bits=2048,
    )
    cfg = types.SimpleNamespace(
        mode=SsoMode.ON,
        prod=True,
        claim_loginid="loginid",
        problems=(),
        readiness=(),
        signing_certs=(cert,),
    )
    monkeypatch.setattr(runtime, "config", lambda: cfg)
    monkeypatch.setattr(sso_status, "sso_verdict", lambda _c: "켜짐")
    monkeypatch.setattr(
        sso_status,
        "environment_table",
        lambda _c: pd.DataFrame(
            [
                ["ADFS_CLIENT_ID", "정상", ""],
                ["demo https://idp.example.invalid", "있음", "DEMO"],
                ["DEMO_TABLE_SECRET", "정상", ""],
            ],
            columns=["환경변수", "상태", "까닭"],
        ),
    )
    monkeypatch.setattr(runtime, "login_flow_counts", lambda: (3, 2))
    monkeypatch.setattr(runtime, "refresh_counts", lambda: {"renewed": 4, "demo_secret": 1})
    monkeypatch.setattr(
        runtime,
        "last_login_claims",
        lambda: ("loginid", "groups", "demo.user@example", "DEMO_PKG_TABLE_X"),
    )
    monkeypatch.setattr(
        runtime,
        "anonymous_failure_counts",
        lambda: {
            "login_fail:state_mismatch": 2,
            "idp_error:demo_pkg_table_x": 1,
            "demo.gildong": 1,
            "DEMO /home": 1,
        },
    )
    monkeypatch.setattr(runtime, "denied_total", lambda: 3)
    monkeypatch.setattr(runtime, "denied_accounts", lambda *_a: ["demo.secret.a", "demo.b"])
    # 접속 명단
    monkeypatch.setattr(access_store, "is_on", lambda _c: True)
    monkeypatch.setattr(admin_access, "_developer", lambda _c: object())
    document = types.SimpleNamespace(entries=(), revision=4)
    monkeypatch.setattr(runtime, "access_source", lambda: types.SimpleNamespace(document=document))
    monkeypatch.setattr(
        admin_access,
        "_listed",
        lambda _c, _d: ({"demo.secret.dev": "developer", "demo.viewer": "viewer"}, {}),
    )
    monkeypatch.setattr(grade_store, "read_problem", lambda _c: None)
    # 모듈
    record = ModuleRecord(
        folder_name="demo_secret_module",
        path=settings.DATA_DIR / "demo_secret_module",
        state="failed",
        reason="DEMO_FAIL /home/x",
        manifest=None,
    )
    scan = ModuleScan(
        root=settings.DATA_DIR,
        root_exists=True,
        records=(record,),
        disabled_value="demo_secret_module",
        unknown_disabled=(),
        root_error="/home/demo/modules 를 읽지 못함",
    )
    import capa_simulation.navigation as navigation

    monkeypatch.setattr(navigation, "module_scan", lambda: scan)
    # 작업 기록
    monkeypatch.setattr(admin_diag, "audit_visible", lambda: True)
    now = datetime.now(timezone.utc)
    lines = [
        {"ts": now.isoformat(), "ev": "login", "actor": "demo.secret.user", "target": "DEMO_TARGET"}
    ]
    monkeypatch.setattr(read, "load_lines", lambda *_a: lines)
    monkeypatch.setattr(spool, "unsent_count", lambda: 0)
    # 공지
    until = notice_board.now_kst() + timedelta(hours=2)
    notice = notice_board.Notice(
        id="n1", text="DEMO_NOTICE_TEXT https://x", sent_at=notice_board.now_kst(), until=until
    )
    monkeypatch.setattr(notice_board, "current", lambda *_a: notice)
    # 공용 설정 — 변경 메모 · 공정명을 실은 판
    database = str(settings.DUCKDB_PATH.resolve())
    repository = get_scenario_repository(database)
    rules = pd.DataFrame({"공정": ["DEMO_SECRET_PROCESS"], "표시명": ["demo 비밀 공정"]})
    from capa_simulation.services.process_rename import prepare_process_rename_rules

    repository.replace_global_process_rename(
        prepare_process_rename_rules(rules), source="DEMO_MEMO 공정 바꿈 /home/x"
    )
    clear_global_process_rename_cache()
    # 운영 탐침 — 면이 서는 사람 꼴, 고리에 보낸 곳(사내 주소 꼴)과 알려진 이름 밖 UA 를 심는다.
    from capa_simulation import ops_probe
    from capa_simulation.api import ops_probe_view

    monkeypatch.setattr(ops_probe_view, "visible", lambda: True)
    ops_probe.reset()
    for agent in ("kube-probe", "DemoWatch-Agent"):
        hit = ops_probe.ProbeHit(1_000.0, "GET", ops_probe.OTHER_PATH, agent, None, "10.20.30.40")
        ops_probe.note_hit(hit, 200)
    yield
    ops_probe.reset()
    clear_global_process_rename_cache()


ALARMS = [
    {
        "code": "AD-06",
        "kind": "state",
        "level": "check",
        "first": 1_765_600_000_000,
        "last": 1_765_603_600_000,
        "n": 3,
        "page": "Admin Area",
        "resolved": False,
        "short": "DEMO_SHORT_TEXT",
        "full": "DEMO_FULL_TEXT /home/x",
    },
    {
        "code": "<script>",
        "kind": "state",
        "level": "action",
        "first": "DEMO",
        "last": None,
        "n": "many",
        "page": "demo_secret_module 화면",
        "resolved": False,
    },
    {"code": "AD-26", "kind": "state", "level": "check", "resolved": True, "page": "HOME"},
    {"code": "FL-04", "kind": "event", "level": "error", "resolved": False, "page": "HOME"},
]


def test_secret_shaped_values_planted_at_every_source_never_reach_the_bundle(
    host: Any, planted: None
) -> None:
    """칸 열하나가 모두 서는 운영 꼴에서, 원천마다 심은 계정 · pod · 경로 · 주소 · 토큰 자리 · 모듈
    id · 공정명 · 변경 메모 · 공지 본문 · 알림 글이 하나도 묶음에 없고, 가린 수가 머리 줄에 선다."""
    probe = {"cut": "DEMO_CUT /home/x", "head": "있음 XFF·DEMO_HDR 없음 -", "grace": "약 3초"}
    block = _bundle(host, {"alarms": ALARMS, "probe": probe})
    text = block["text"]
    for secret in (*SECRETS, "10.20.30.40", "DemoWatch"):
        assert secret not in text, (secret, text)
    for line in text.split("\n"):
        assert KEYBOARD.fullmatch(line), line
    absent = [item["name"] for item in block["sections"] if not item["present"]]
    assert absent == []
    compact = _section(text, "압축 줄")
    assert compact[1].startswith(
        "탐침 끊김 가림; 검사 기타경로 모름 기타 실패0, 기타경로 모름 kube-probe 실패0; "
    )
    assert "; 머리 가림; 유예 약 3초; 겹침 모름; " in compact[1]
    assert "검사 기타경로; 횟수 1; 간격 모름; 꼴 기타; 응답 200; 실패 0" in _section(
        text, "운영 탐침"
    )
    assert block["hidden"] > 0 and f"; 가림 {block['hidden']}" in text.split("\n")[0]
    start = _section(text, "서버 시작 점검")
    assert start[0] == "판정 실패있음"
    assert (
        "bigdataquery 실패(까닭 가림)" in start[1]
        and "토큰 건너뜀(까닭 자동 로그인 사용)" in start[1]
    )
    custom = "CUSTOM 원천 표 환경변수(CAPA_BDQ_CUSTOM_TABLE)가 없습니다 — DuckDB 기본"
    assert f"CUSTOM원천 실패(까닭 {custom})" in start[1]
    assert "시각대 실패(까닭 가림)" in start[1]
    assert "판 bigdataquery 가림" in start[2] and "요청자계정 있음" in start[2]
    assert any(line.startswith("비었던CD환경변수 CAPA_FRONTEND, 가림, 가림;") for line in start)
    assert "S3키기한 실패(까닭 가림)" in start[1]
    assert start[3].startswith("시작 12-13 09:00; 뜬지 ")
    assert start[3].endswith("; DuckDB기본값 memory_limit 800.0 MiB, threads 가림")
    assert any(line.startswith("통합인증환경변수 ADFS_CLIENT_ID 있음, 가림 없음") for line in start)
    assert _section(text, "모듈") == [
        "모듈상태 1 = 켜짐 0 + 꺼짐 0 + 실패 1",
        "꺼짐 없음; 실패 m1; 뿌리 못읽음",
    ]
    assert _section(text, "접속 명단") == [
        "명단 2; 등급 개발자 1, 관리자 0, 실무자 0, 열람 1; 등급읽기 정상"
    ]
    assert _section(text, "공용 설정")[0].startswith("표시명 판 ")
    assert ", 가림; 표시순서 " in _section(text, "공용 설정")[0]
    alarms = _section(text, "알림")
    assert alarms[0] == "열린 2 = 확인 1 + 조치 1 + 오류 0"
    assert alarms[1].startswith("AD-06 확인; 처음 ") and alarms[1].endswith(
        "; 횟수 3; 화면 Admin Area"
    )
    assert alarms[2] == "가림 조치; 처음 가림; 마지막 모름; 횟수 모름; 화면 가림"
    sso = _section(text, "통합인증")
    assert sso[0] == "결론 켜짐; 준비 됨; 서명인증서 남은날 212"
    assert sso[1] == "환경변수 ADFS_CLIENT_ID 정상, 가림 있음, 가림 정상"
    assert "클레임이름 loginid, groups, 가림, 가림" in sso
    assert "로그인전실패 login_fail:state_mismatch 2, 가림 1, 가림 1, 가림 1" in sso
    sync = _section(text, "DB 동기화")
    assert sync[2].startswith("연속실패 2; 실패갈래 가림; 멈춘까닭 가림"), sync
    assert _section(text, "공지")[0].startswith("지금 있음; 끝 ")


def test_the_start_section_carries_the_shared_cells_and_the_five_minute_cpu(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """견본에 있던 칸(보드 답 MB-ADMIN ②) — 「서버 시작 점검」 의 공용 칸 줄(스냅샷 리비전 읽음 ·
    같은 리비전 다시 읽음 · HOME 그림)과 CPU 줄(5분 평균 · 기동 뒤 최고 — 화면과 같은 코어 단위).
    못 잰 값은 「모름」."""
    from capa_simulation import load_metrics
    from capa_simulation.components import memory_diagnostic

    monkeypatch.setattr(memory_diagnostic, "snapshot_reads", lambda: (3, 0))
    monkeypatch.setattr(memory_diagnostic, "figure_bytes", lambda: 12 * 1024**2)
    monkeypatch.setattr(
        load_metrics,
        "cpu_view",
        lambda: load_metrics.CpuView(cores=0.2234, peak_cores=0.71, peak_at=0.0),
    )
    memory = handoff_bundle._memory_lines(handoff_bundle.Scrub())
    assert memory[-1] == "공용칸 스냅샷리비전읽음 3; 같은리비전다시읽음 0; HOME그림 12MiB"
    load = handoff_bundle._load_lines(handoff_bundle.Scrub())
    assert load[1].startswith("CPU 5분평균 0.22코어; 기동뒤최고 0.71코어; 동시탭 지금 ")

    monkeypatch.setattr(memory_diagnostic, "snapshot_reads", lambda: None)
    monkeypatch.setattr(memory_diagnostic, "figure_bytes", lambda: None)
    monkeypatch.setattr(
        load_metrics,
        "cpu_view",
        lambda: load_metrics.CpuView(cores=None, peak_cores=None, peak_at=None),
    )
    memory = handoff_bundle._memory_lines(handoff_bundle.Scrub())
    assert memory[-1] == "공용칸 스냅샷리비전읽음 모름; 같은리비전다시읽음 모름; HOME그림 모름"
    load = handoff_bundle._load_lines(handoff_bundle.Scrub())
    assert load[1].startswith("CPU 5분평균 모름; 기동뒤최고 모름; ")


def test_the_sso_section_says_ready_and_the_certificate_days_left() -> None:
    """견본에 있던 칸 — 「준비」 는 그 모드가 막히는 문제(켜짐 · 막힘 `problems` · 꺼짐 「켜면 막힐
    문제」 `readiness`)가 없는가의 수만, 인증서는 남은 날(알림 `AD-03` 과 같은 30일 문턱 안이면
    「만료 30일 안」). 지문 · 까닭 글은 싣지 않는다."""
    from capa_simulation.auth.config import SsoMode

    now = datetime(2026, 12, 14, tzinfo=timezone.utc)
    on = types.SimpleNamespace(mode=SsoMode.ON, problems=(), readiness=("x",))
    broken = types.SimpleNamespace(mode=SsoMode.BROKEN, problems=("a", "b"), readiness=())
    off = types.SimpleNamespace(mode=SsoMode.OFF, problems=(), readiness=("a",))
    assert handoff_bundle.readiness_cell(on) == "준비 됨"
    assert handoff_bundle.readiness_cell(broken) == "준비 안됨(문제 2)"
    assert handoff_bundle.readiness_cell(off) == "준비 안됨(문제 1)"
    certs = types.SimpleNamespace(
        signing_certs=(
            types.SimpleNamespace(not_after=now + timedelta(days=212, hours=3), x5t="DEMO_X5T"),
            types.SimpleNamespace(not_after=now + timedelta(days=12), x5t="DEMO_X5T_2"),
        )
    )
    assert handoff_bundle.cert_cell(certs, now) == "서명인증서 남은날 212, 12(만료 30일 안)"
    # 문턱 경계 — 알림 AD-03(`sso_status._expiring_certs` 의 `<=`)과 같은 날에 갈린다.
    edge = types.SimpleNamespace(
        signing_certs=(
            types.SimpleNamespace(not_after=now + timedelta(days=30, hours=3), x5t="DEMO_X5T"),
            types.SimpleNamespace(not_after=now + timedelta(days=31), x5t="DEMO_X5T_2"),
        )
    )
    assert handoff_bundle.cert_cell(edge, now) == "서명인증서 남은날 30(만료 30일 안), 31"
    assert handoff_bundle.cert_cell(types.SimpleNamespace(signing_certs=()), now) == (
        "서명인증서 없음"
    )


# 빈칸 · `/` · `@` 없는 낱말 — 꼴만 보는 거름(영문 · 수 · `._-`)이면 그대로 지나는 값들.
BARE_WORDS = (
    "demo.gildong",
    "demo-prod-db01.corp.example",
    "DEMO_PKG_TABLE_X",
    "demo-bucket-name-prod",
    "10.1.2.3",
)


@pytest.mark.parametrize("word", BARE_WORDS)
def test_bare_words_pass_no_value_cell_on_their_shape_alone(word: str) -> None:
    """열거가 있는 칸(실패 갈래 · 멈춘 까닭 · 로그인 전 실패 사유 · 클레임 이름)은 목록으로만, 판 ·
    크기 · 수는 좁은 꼴로만 받는다 — 빈칸 없는 호스트 · 계정 · 표 · 버킷 이름 꼴 낱말은 어느 칸도
    지나지 못한다. 꼴만 보는 길(`code`)은 없다."""
    from capa_simulation.components.object_sync_status import BLOCKED_LABELS
    from capa_simulation.services.object_storage_manifest import FAILURE_LABELS

    cfg = types.SimpleNamespace(claim_loginid="loginid")
    scrub = handoff_bundle.Scrub()
    assert not hasattr(scrub, "code")
    allowed = (
        FAILURE_LABELS,
        BLOCKED_LABELS,
        handoff_bundle.anonymous_keys(cfg),
        handoff_bundle.KNOWN_CLAIMS,
    )
    for names in allowed:
        assert scrub.listed(word, names) == handoff_bundle.HIDDEN
    patterns = (handoff_bundle._VERSION, handoff_bundle._SIZE, handoff_bundle._DIGITS)
    for pattern in patterns:
        assert scrub.form(word, pattern) == handoff_bundle.HIDDEN
    assert scrub.hidden == len(allowed) + len(patterns)


def test_the_codes_the_app_itself_writes_still_pass() -> None:
    """반대 쪽 — 앱이 정한 코드 · 판 · 크기는 그대로 싣는다(목록 · 좁은 꼴이 정상 값을 가리지
    않음)."""
    from capa_simulation.components.object_sync_status import BLOCKED_LABELS
    from capa_simulation.services.object_storage_manifest import FAILURE_LABELS, FAILURE_TIMEOUT

    cfg = types.SimpleNamespace(claim_loginid="loginid")
    scrub = handoff_bundle.Scrub()
    blocked = next(iter(BLOCKED_LABELS))
    assert scrub.listed(FAILURE_TIMEOUT, FAILURE_LABELS) == FAILURE_TIMEOUT
    assert scrub.listed(blocked, BLOCKED_LABELS) == blocked
    keys = handoff_bundle.anonymous_keys(cfg)
    for key in ("login_fail:state_mismatch", "login_fail:no_cookies", "idp_error:access_denied"):
        assert scrub.listed(key, keys) == key
    assert scrub.listed("idp_error:unknown", keys) == "idp_error:unknown"
    assert scrub.listed("groups", handoff_bundle.KNOWN_CLAIMS) == "groups"
    assert scrub.form("2.5.0", handoff_bundle._VERSION) == "2.5.0"
    assert scrub.form("800.0 MiB", handoff_bundle._SIZE) == "800.0 MiB"
    assert scrub.form("4GB", handoff_bundle._SIZE) == "4GB"
    assert scrub.form("8", handoff_bundle._DIGITS) == "8"
    assert scrub.hidden == 0


def test_the_filter_comes_from_the_section_builders_not_from_luck(host: Any) -> None:
    """반대 시험 — 심은 글을 그대로 싣는 짓개(지금 「복사」 글을 잇는 꼴)는 그 낱말을 묶음에 남긴다.
    그래서 위 시험이 통과하는 까닭은 칸 짓개의 허용 꼴이다. 마지막 그물은 경로 · 주소 · 메일 꼴 줄만
    따로 잡는다."""
    leaky = handoff_bundle.Part("공용 설정", ("메모 DEMO_MEMO_TEXT 공정 바꿈",))
    paths = handoff_bundle.Part(
        "모듈", ("뿌리 /home/demo/modules", "주소 https://x.invalid", "메일 a@b", "IP 10.1.2.3")
    )
    facts = handoff_bundle.Facts(
        builders={
            handoff_bundle.SETTINGS: lambda _s: leaky,
            handoff_bundle.MODULES: lambda _s: paths,
        }
    )
    bundle = handoff_bundle.build(facts)
    assert "DEMO_MEMO_TEXT" in bundle.text
    assert _section(bundle.text, "모듈") == ["뿌리 가림", "주소 가림", "메일 가림", "IP 가림"]
    assert bundle.hidden == 4


def test_a_section_that_breaks_stands_as_unknown(host: Any) -> None:
    def boom(_scrub: handoff_bundle.Scrub) -> handoff_bundle.Part:
        raise RuntimeError("DEMO_SECRET /home/x")

    bundle = handoff_bundle.build(handoff_bundle.Facts(builders={handoff_bundle.NOTICE: boom}))
    assert _section(bundle.text, "공지") == ["공지 모름"]
    assert "DEMO_SECRET" not in bundle.text


def test_the_sync_head_carries_the_audit_aware_cicd_verdict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """묶음의 DB 동기화 판정은 새 화면 「DB 동기화」 와 같은 셈이다 — 감사 줄이 30분 넘게 밀리면
    DB 가 「올릴 것 없음」 이어도 「누르면 감사 기록 잃음」 이고, 그 낱말은 가리지 않는다."""
    import time as clock

    from capa_simulation import object_sync_worker
    from capa_simulation.api import data_place
    from capa_simulation.audit import recorder, shipper
    from capa_simulation.components import object_sync_status

    status = object_sync_worker.WorkerStatus(alive=True, phase="idle", last_tick=0.0, seq=4)
    health = object_sync_worker.SyncHealth(object_sync_worker.TITLE_CLEAN)
    late = shipper.AuditHealth(worker=True, unshipped_since=clock.monotonic() - 3_600.0)
    monkeypatch.setattr(data_place, "sync_panel_applies", lambda: True)
    monkeypatch.setattr(object_sync_status, "current_health", lambda: (status, health))
    monkeypatch.setattr(recorder, "enabled", lambda: True)
    monkeypatch.setattr(shipper, "health", lambda: late)
    scrub = handoff_bundle.Scrub()

    part = handoff_bundle.sync_part(scrub)

    assert part.lines is not None
    assert part.lines[0] == "판정 올릴것없음 · 누르면감사기록잃음"
    assert scrub.hidden == 0
