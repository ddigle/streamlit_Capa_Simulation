# Purpose: 새 서버 Admin 「통합인증 점검」 창구와 접속 운영 틀 알림 표지가 지금 펼침 · 알림과 같은
# 값을 비밀값 없이 싣는지 본다.

"""새 서버 「통합인증 점검」(`api.admin_access` — 장부 E2 go-blocker).

- 펼침 값은 지금 `components/sso_status.py` 의 같은 함수가 짓는다 — 보임 판정(꺼짐 + 개발이면
  없음) · 결론 · 표 · 사실 줄 · 사건 고리 · 감사가 켜진 서버의 갈래를 본다.
- 응답 어디에도 비밀값 · client id · 계정 원문 · 인증서 바이트가 없다(「복사」 글에는 포털
  등록값도 없다).
- 틀 알림 표지(`shell_notes`)는 지금 `render_access_alerts` · `render_refresh_alert` 가 그리는
  표지와 같은 값이다 — 개발자 회차에만 글이 서고, 다른 회차는 글 없는 해소 표지다. 하나만 다르다 —
  기억한 명단으로 파일을 다시 만들 수 있는 동안 `AD-08` 전문 끝이 새 화면에만 있는 그 단추를 잇는다.
- 이 시험 빌드는 통합인증 켜짐 설정으로 뜨지 않으므로(`host._check_startable`) 꺼짐으로 띄운 뒤
  설정을 바꾸고 문지기가 넘길 신원 자리(`identity_gate.gate_identity`)를 바꿔 끼운다.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import os
import subprocess
import sys
import time
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from grade_support import (
    ADDED_AT,
    DEMO_DEVELOPER,
    DEMO_EDITOR,
    S3_ENVIRON,
    current_world,
    install_fake_bucket,
    operational_grades,
)
from sso_support import CLIENT_ID, LOGINID, OTHER_LOGINID, signing, sso_secret, use_config

from capa_simulation import alerts, settings
from capa_simulation.api import admin_access, calc_entry, identity_gate
from capa_simulation.api.host import create_host
from capa_simulation.auth import access_store, names, request_context, runtime
from capa_simulation.auth.identity import Identity

V = "/api/v1"
ROOT = Path(__file__).resolve().parents[1]


def _identity(loginid: str) -> Identity:
    now = int(time.time())
    return Identity(
        loginid=loginid,
        name=None,
        dept=None,
        iat=now - 10,
        exp=now + 3_600,
        jti="jti-demo",
        sid="sid-demo",
        auth_time=now - 10,
    )


@pytest.fixture(autouse=True)
def _judges() -> Iterator[None]:
    runtime.reset()
    request_context.install_api_judge()
    yield
    runtime.reset()
    request_context.install_api_judge()


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Any]:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("ssodb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    runtime.reset()
    built = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield built
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _as(monkeypatch: pytest.MonkeyPatch, loginid: str) -> None:
    monkeypatch.setattr(identity_gate, "gate_identity", lambda scope: _identity(loginid))


def _get(served: Any, target: str) -> tuple[int, dict[str, Any], str]:
    response = http(served, "GET", V + target, headers={"x-capa-tab": "tab-sso"})
    raw = response.body.decode("utf-8")
    return response.status, json.loads(raw), raw


def _section(served: Any) -> tuple[dict[str, Any], str]:
    status, body, raw = _get(served, "/admin/sso-status")
    assert status == 200, body
    return body["data"]["blocks"][admin_access.SSO_BLOCK], raw


def _secrets() -> list[str]:
    return [sso_secret(), CLIENT_ID, signing().der_b64[:40]]


# --------------------------------------------------------------------------- 보임 · 잠금
def test_off_in_development_serves_nothing_but_an_invisible_mark(host: Any) -> None:
    """개발 PC · 이 시험 빌드(꺼짐 + 운영 아님)는 지금처럼 펼침이 없다."""
    section, _raw = _section(host)

    assert section == {"visible": False}


def test_below_developer_the_read_is_locked_with_one_audit_line(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    use_config()
    _as(monkeypatch, OTHER_LOGINID)
    lines: list[str] = []
    monkeypatch.setattr("capa_simulation.audit.recorder.record", lambda ev, **_kw: lines.append(ev))

    status, body, raw = _get(host, "/admin/sso-status")

    assert status == 403 and body["error"] == "admin_locked"
    assert len(lines) == 1, lines
    assert "통합인증 점검" not in raw


# --------------------------------------------------------------------------- 펼침 값
def test_off_in_production_says_who_gets_in_and_what_would_block(host: Any) -> None:
    """꺼진 운영 서버에는 개발자 신원이 없어 Admin Area 가 모두에게 잠긴다(지금과 같다 — 그 서버의
    알림은 `AD-02`) — 펼침 값 자체는 지금 펼침과 같은 결론 · 「켜면 막힐 문제」 다."""
    from capa_simulation.components import sso_status

    runtime.start({names.ENV_APP_ENV: "prod", names.ENV_PUBLIC_URL: "http://capa.example.invalid"})
    status, _body, _raw = _get(host, "/admin/sso-status")
    assert status == 403

    section = admin_access.sso_section()

    assert section["visible"] and section["title"] == "통합인증 점검 · 꺼짐(운영)"
    assert section["conclusion"] == {
        "kind": "caption",
        "icon": "lock_open",
        "text": sso_status.OFF_IN_PRODUCTION_CONCLUSION,
        "help": sso_status.OFF_IN_PRODUCTION_HELP,
    }
    assert section["readiness"].startswith("**켜면 막힐 문제** · ")
    assert f"`{names.ENV_ISSUER}` — 값이 없음" in section["readiness"]
    assert section["flow"] is None and section["refresh"] is None and section["claims"] is None


@pytest.mark.parametrize(
    ("mode", "verdict", "tone"),
    [("on", "켜짐", "ok"), ("broken", "막힘", "bad"), ("off_prod", "꺼짐(운영)", "wait")],
)
def test_the_list_row_carries_the_title_verdict_and_its_tone(
    mode: str, verdict: str, tone: str
) -> None:
    """Admin 목록 줄 둘째 줄(보드 답 D4-A) — 펼침 제목 끝 판정 낱말 그대로와 그 점(켜짐 정상 ·
    막힘 · 꺼진 운영 서버는 볼 것)."""
    if mode == "on":
        use_config()
    elif mode == "broken":
        use_config(drop=[names.ENV_ISSUER])
    else:
        runtime.start(
            {names.ENV_APP_ENV: "prod", names.ENV_PUBLIC_URL: "http://capa.example.invalid"}
        )

    section = admin_access.sso_section()

    assert section["title"] == f"통합인증 점검 · {verdict}"
    assert (section["verdict"], section["tone"]) == (verdict, tone)


def test_on_serves_the_facts_and_the_event_ring_without_any_secret(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.components import sso_status

    cfg = use_config()
    runtime.mark_gate_installed()
    _as(monkeypatch, LOGINID)
    runtime.record_event("login_ok", loginid=LOGINID, hours="12", jti="abcdefgh")
    runtime.record_event(
        "login_fail", level=logging.WARNING, reason="aud_mismatch", loginid=LOGINID
    )

    section, raw = _section(host)

    for secret in (*_secrets(), LOGINID):
        assert secret not in raw, secret
    assert section["title"] == "통합인증 점검 · 켜짐"
    assert section["conclusion"] == {"kind": "caption", "text": sso_status.ON_CAPTION_LISTED}
    environment = section["environment"]
    names_column = [row[0] for row in environment["rows"]]
    assert names_column[: len(names.SSO_ENVIRONMENT)] == list(names.SSO_ENVIRONMENT)
    secret_row = next(row for row in environment["rows"] if row[0] == names.ENV_SECRET)
    assert secret_row[1:] == ["있음", sso_status.SECRET_CHECKS_PASSED]
    widths = {column["name"]: column["px"] for column in environment["columns"]}
    assert widths == admin_access.ENVIRONMENT_WIDTHS
    assert section["redirect"]["text"].startswith("**redirect\\_uri** · ")
    assert section["redirect"]["help"] == sso_status.REDIRECT_HELP
    expected_redirect, *expected_facts = sso_status.fact_lines(cfg)
    assert section["redirect"]["text"] == expected_redirect
    assert section["facts"] == expected_facts
    assert section["flow"] == {
        "text": sso_status.login_flow_line(),
        "help": sso_status.LOGIN_FLOW_HELP,
    }
    assert section["refresh"]["help"] == sso_status.REFRESH_HELP
    assert section["claims"] == sso_status.last_claims_line()
    events = section["events"]
    assert events["caption"] == "최근 사건(새것 먼저)" and events["empty"] is None
    rows = events["table"]["rows"]
    assert [row[1] for row in rows] == ["login_fail", "login_ok", "config"]
    assert rows[0][2] == "aud_mismatch"
    assert {row[3] for row in rows[:2]} == {"de***"}
    assert section["boot"] is None


def test_the_environment_table_downloads_through_the_table_csv_path(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """새 창구의 표도 표 도구 막대 CSV 길(`/tables/csv` — 화면 값 창구를 다시 불러 원본 프레임을
    잡음)로 내려받는다 — 칸 머리는 프레임 열 이름, 값에 비밀값이 없다."""
    from urllib.parse import quote, urlencode

    use_config()
    _as(monkeypatch, LOGINID)
    section, _raw = _section(host)
    assert section["environment"]["csv"] is True
    pointer = "/blocks/" + admin_access.SSO_BLOCK.replace("/", "~1") + "/environment"
    target = f"{V}/tables/csv?" + urlencode(
        {"src": "/admin/sso-status", "ptr": pointer}, quote_via=quote
    )

    response = http(host, "GET", target, headers={"x-capa-tab": "tab-sso"})

    body = json.loads(response.body)
    assert response.status == 200, body
    data = body["data"]
    assert data["head"].lstrip("\ufeff").startswith("환경변수,상태,까닭")
    joined = "\n".join(data["rows"])
    assert names.ENV_SECRET in joined
    for secret in _secrets():
        assert secret not in joined


def test_the_copy_text_is_the_status_text_without_the_portal_values(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.components import sso_status

    cfg = use_config()
    _as(monkeypatch, LOGINID)
    now = dt.datetime.now(dt.timezone.utc)

    section = admin_access.sso_section(now)

    assert section["copy"] == sso_status.status_text(section["title"], cfg, now=now)
    for value in (*_secrets(), cfg.redirect_uri, cfg.issuer, signing().x5t):
        assert value and value not in section["copy"], value


def test_with_the_audit_log_on_the_ring_moves_to_the_record_tab_but_boot_failures_stay(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.audit import recorder
    from capa_simulation.components import sso_status

    use_config()
    runtime.mark_gate_installed()
    recorder.start(env="cdep", version="test", inst="b0b0b0b0b0b0")
    _as(monkeypatch, LOGINID)
    runtime.record_event(runtime.DENIED_EVENT, level=logging.WARNING, loginid="demo.gone")
    assert runtime.note_boot_failure("db_locked", "IOException")
    for _ in range(3):
        runtime.record_event("idp_error", level=logging.WARNING, error="access_denied")

    section, raw = _section(host)

    assert section["events"] is None, "사람 단위 사건 표는 「접속 · 작업 기록」 탭이 보인다"
    assert section["boot"] == sso_status.boot_failure_line()
    assert section["boot"].startswith(sso_status.BOOT_FAILURE_LABEL)
    assert section["denied"]["text"] == sso_status.denied_account_line()
    assert section["denied"]["table"] is None
    anonymous = section["anonymous"]
    assert anonymous["text"] == sso_status.anonymous_failure_line()
    assert anonymous["help"] == sso_status.ANONYMOUS_HELP
    assert anonymous["table"]["rows"], "로그인 전 실패 표는 늘 그린다"
    assert "demo.gone" not in raw


def test_without_the_audit_log_no_events_is_one_caption(monkeypatch: pytest.MonkeyPatch) -> None:
    """사건 고리가 빈 회차 — 지금 「최근 사건 없음」 캡션 한 줄의 짝(표 없음)."""
    from capa_simulation.components import sso_status

    runtime.start({names.ENV_APP_ENV: "prod", names.ENV_PUBLIC_URL: "http://capa.example.invalid"})
    monkeypatch.setattr(runtime, "recent_events", lambda *_args, **_kwargs: [])
    assert sso_status.recent_event_table().empty

    section = admin_access.sso_section()

    assert section["events"] == {"empty": "최근 사건 없음", "caption": None, "table": None}


# --------------------------------------------------------------------------- 틀 알림
def _captured_access_states(monkeypatch: pytest.MonkeyPatch, *, admin: bool) -> list[Any]:
    """지금 `render_access_alerts` 가 그릴 표지(그리지 않고 모은다)."""
    from capa_simulation.components import sso_status

    captured: list[Any] = []
    monkeypatch.setattr(
        alerts,
        "state",
        lambda code, **kwargs: captured.append(alerts.state_note(code, **kwargs)),
    )
    monkeypatch.setattr(sso_status, "_viewer_is_developer", lambda: admin)
    sso_status.render_access_alerts()
    return captured


def _strip(note: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in note.items() if key not in {"page", "href"}}


def _scene(monkeypatch: pytest.MonkeyPatch, scene: str) -> None:
    """접속 명단 알림이 서는 장면 여섯(가짜 버킷 · 합성 명단).

    - `held` — 한 번 읽은 뒤 명단 · 등급 파일 읽기 실패(`AD-08` 지난 명단 · `AD-25` 기억해 둔 등급)
    - `gone` — 한 번 읽은 뒤 명단 파일이 사라짐(`AD-08` 지난 명단 — 파일을 다시 만들 수 있다)
    - `unread` — 기동 첫 읽기부터 명단 실패(`AD-08` 개발자만 들어옴)
    - `lost` — 사라진 채 다시 뜬 서버(표지만 있음 · `AD-08` 개발자만 들어옴 — 기억한 명단이 없다)
    - `seeded` — 명단 파일 · 표지 없음(`AD-09` 환경변수 첫 버전)
    - `self` — 최근 30일 스스로 등록해 명단에 있는 사람(`AD-19`)
    """
    from capa_simulation.auth import grade_store
    from capa_simulation.auth.access import VIA_SELF, ListChange, ListDocument, ListEntry

    if scene == "held":
        cfg = operational_grades(monkeypatch)
        world = current_world()
        assert world is not None
        world.bucket.fail("get", cfg.access_object_key)
        world.bucket.fail("get", grade_store.object_key(cfg))
        access_store.read_at_start(cfg, now=int(time.time()))
        grade_store.read_at_start(cfg, now=int(time.time()))
        return
    if scene == "gone":
        cfg = operational_grades(monkeypatch)
        world = current_world()
        assert world is not None
        del world.bucket.objects[cfg.access_object_key]
        access_store.read_at_start(cfg, now=int(time.time()))
        return
    bucket = install_fake_bucket(monkeypatch)
    cfg = use_config(
        {
            names.ENV_ACCESS_ADMINS: DEMO_DEVELOPER,
            names.ENV_ACCESS_USERS: DEMO_EDITOR,
            **S3_ENVIRON,
        }
    )
    runtime.mark_gate_installed()
    if scene == "unread":
        bucket.fail("get", cfg.access_object_key)
    elif scene == "lost":
        bucket.put(None, names.ACCESS_SEEDED_OBJECT, b'{"format": 1}')
    elif scene == "self":
        moment = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=2)
        stamp = moment.strftime("%Y-%m-%dT%H:%M:%SZ")
        document = ListDocument(
            revision=3,
            entries=(
                ListEntry(DEMO_DEVELOPER, DEMO_DEVELOPER, ADDED_AT),
                ListEntry(DEMO_EDITOR, DEMO_EDITOR, stamp, via=VIA_SELF),
            ),
            changes=(ListChange(DEMO_EDITOR, stamp, access_store.CHANGE_SELF, DEMO_EDITOR),),
        )
        bucket.put(None, cfg.access_object_key, access_store.render_document(document))
    access_store.read_at_start(cfg, now=int(time.time()))
    grade_store.read_at_start(cfg, now=int(time.time()))


SCENES = {
    "held": {"AD-08", "AD-25"},
    "gone": {"AD-08"},
    "unread": {"AD-08"},
    "lost": {"AD-08"},
    "seeded": {"AD-09"},
    "self": {"AD-19"},
}


@pytest.mark.parametrize("admin", [True, False])
@pytest.mark.parametrize("scene", sorted(SCENES))
def test_the_access_list_notes_are_the_current_alerts(
    monkeypatch: pytest.MonkeyPatch, scene: str, admin: bool
) -> None:
    """S3 명단이 켜진 서버의 장면마다 지금 `render_access_alerts` 가 그릴 표지와 같다 — 개발자
    회차는 그 장면의 알림이 글과 함께 서고(헛통과 막음 — 선 코드를 단언), 그 밖은 글 없는 해소
    표지다. 파일을 다시 만들 수 있는 장면(`gone`)만 `AD-08` 전문 끝에 새 화면의 단추가 더 붙는다."""
    _scene(monkeypatch, scene)
    request_context.install_api_judge()
    now = int(time.time())

    mine = admin_access.access_notes(admin=admin, now=now)
    current = _captured_access_states(monkeypatch, admin=admin)

    assert [note["code"] for note in mine] == ["AD-08", "AD-09", "AD-19", "AD-25"]
    expected = [_strip(note) for note in current]
    if admin and scene == "gone":
        assert f"「{admin_access.RESTORE_LABEL}」" in admin_access.RESTORE_ALERT_STEP
        expected[0]["full"] += f" {admin_access.RESTORE_ALERT_STEP}"
    assert [_strip(note) for note in mine] == expected
    assert all(note["page"] == "Admin Area" and note["href"] == "admin_area" for note in mine)
    active = {note["code"] for note in mine if note["active"]}
    if admin:
        assert active == SCENES[scene]
        assert all(
            note["target"]["kind"] == admin_access.ACCESS_LIST_TARGET_KIND
            for note in mine
            if note["active"]
        )
        texts = " ".join(str(note.get("short", "")) for note in mine if note["active"])
        if scene == "unread":
            assert "개발자만 들어옵니다" in texts
        if scene == "held":
            assert "지난 명단으로 판정합니다" in texts
        for account in (DEMO_DEVELOPER, DEMO_EDITOR):
            assert account not in json.dumps(mine, ensure_ascii=False), "알림에는 개수 · 까닭만"
    else:
        assert active == set()


def test_the_refresh_note_is_the_current_alert(monkeypatch: pytest.MonkeyPatch) -> None:
    from capa_simulation.components import sso_refresh_alert

    cfg = use_config()
    runtime.count_refresh("forbidden")
    assert sso_refresh_alert.refresh_refused(), "헛통과 막음 — 조건이 선 장면"
    captured: list[Any] = []
    monkeypatch.setattr(
        alerts,
        "state",
        lambda code, **kwargs: captured.append(alerts.state_note(code, **kwargs)),
    )
    monkeypatch.setattr(sso_refresh_alert, "developer_alerts_visible", lambda: True)
    sso_refresh_alert.render_refresh_alert()

    (mine,) = admin_access.refresh_note(admin=True)

    assert mine["active"] and _strip(mine) == _strip(captured[0])
    assert mine["full"] == sso_refresh_alert.FULL_TEXT.format(hours=cfg.session_seconds // 3600)
    assert mine["target"]["kind"] == admin_access.SSO_STATUS_TARGET_KIND
    (resolved,) = admin_access.refresh_note(admin=False)
    assert not resolved["active"] and sso_refresh_alert.SHORT_TEXT not in json.dumps(
        resolved, ensure_ascii=False
    )


def test_shell_notes_follow_the_real_developer(monkeypatch: pytest.MonkeyPatch) -> None:
    from capa_simulation.components import sso_refresh_alert

    operational_grades(monkeypatch)
    request_context.install_api_judge()
    monkeypatch.setattr(sso_refresh_alert, "refresh_refused", lambda: True)

    def notes_of(loginid: str) -> list[Any]:
        held = request_context.RequestIdentity(_identity(loginid))
        with request_context.bound(held):
            return admin_access.shell_notes()

    developer, editor = notes_of(DEMO_DEVELOPER), notes_of(DEMO_EDITOR)

    assert [note["code"] for note in developer] == ["AD-08", "AD-09", "AD-19", "AD-25", "AD-21"]
    assert [note["active"] for note in developer][-1] is True
    assert not any(note["active"] for note in editor)
    assert sso_refresh_alert.SHORT_TEXT not in json.dumps(editor, ensure_ascii=False)


def test_shell_notes_are_empty_where_sso_is_off() -> None:
    assert admin_access.shell_notes() == []
    runtime.start({names.ENV_APP_ENV: "prod"})
    assert admin_access.shell_notes() == []


def test_the_target_kinds_are_the_current_receivers() -> None:
    from capa_simulation.components import access_list_admin, sso_status

    assert admin_access.SSO_STATUS_TARGET_KIND == sso_status.SSO_STATUS_TARGET_KIND
    assert admin_access.ACCESS_LIST_TARGET_KIND == access_list_admin.ACCESS_LIST_TARGET_KIND
    widths = {
        name: column["width"] for name, column in sso_status.environment_column_config().items()
    }
    assert widths == admin_access.ENVIRONMENT_WIDTHS


# --------------------------------------------------------------------------- 들임 경계
def test_the_module_head_brings_in_no_streamlit() -> None:
    """새 창구 모듈 머리는 Streamlit 을 들이지 않는다(처리기 안에서 들인다). 지금 Streamlit 입구가
    새 서버를 들이지 않는지는 `test_cdep_entry` 가 하나로 본다."""
    probe = (
        "import sys\n"
        "import capa_simulation.api.admin_access\n"
        "assert 'streamlit' not in sys.modules, 'admin_access'\n"
    )
    # 통합인증 · 명단 환경변수는 빼서 꺼짐 기동(지금 `test_extra_process_drive` 의 진입 파일 시험과
    # 같은 꼴 — 물려받은 환경 · `os.pathsep` 라 사내 관문(Windows)에서도 같다).
    env = {
        key: value for key, value in os.environ.items() if not key.startswith(("CAPA_", "ADFS_"))
    }
    env["PYTHONPATH"] = os.pathsep.join([str(ROOT / "src"), str(ROOT)])
    env["PYTHONIOENCODING"] = "utf-8"
    for code in (probe,):
        done = subprocess.run(
            [sys.executable, "-c", code],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
            check=False,
        )
        assert done.returncode == 0, done.stderr[-2000:]
