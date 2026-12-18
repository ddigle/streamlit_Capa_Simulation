# Purpose: 새 서버 「이 등급으로 보기」 의 자격 · 화면 판정 · 실제 등급 벽 · 나 · 카드 줄을 본다.

"""새 서버 「이 등급으로 보기」(R4 — 지금 앱처럼).

지금 앱(`sso_identity.preview_grade` · `screen_grade` · `viewer_can` · `real_caller`)과 같은 두 층을
본다.

- **화면 판정은 보는 등급** — 운영 + 통합인증 켜짐의 실제 개발자가 머리(`X-Capa-Preview-Grade`)로
  실은 등급(열람 · 실무자 · 관리자)을 `request_context.screen_allowed`(화면 고르기 · 숨김 · 등급 밖
  누름 버림)가 따른다. 사이드바 목록에서 Admin Area · 구현 중 화면이 빠지고 Admin Area 는 잠긴다.
  자격이 없으면(개발자 아님 · 운영 아님 · 꺼짐) 머리를 실어도 없는 것이다 — 늘 낮추기만 한다.
- **쓰는 순간의 벽은 실제 등급** — `grades.require` 는 미리 보기를 보지 않는다(「저장은 내 실제
  등급」). 미리 보기로만 막힌 누름은 감사 줄 없이 보는 등급의 글로 거절한다(지금
  `refuse_out_of_grade`).

이 시험 빌드는 통합인증 켜짐 · 운영 설정으로 뜨지 않으므로(`host._check_startable`) 기동 뒤
설정을 켜짐 운영으로 바꾸고, 문지기가 넘길 신원 자리(`identity_gate.gate_identity`)를 바꿔 끼운다.
"""

from __future__ import annotations

import ast
import json
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from sso_support import LOGINID, OTHER_LOGINID, use_config
from test_web_equipment_tables import app  # noqa: F401 — 합성 fleet 사본의 설비 편집본 창구 앱
from test_web_shared_rest import restore  # noqa: F401 — DB 경로 · 편집본 책 되돌림

from capa_simulation import navigation, settings
from capa_simulation.api import calc_entry, grade_preview, identity_gate, shell_manifest, write_gate
from capa_simulation.api.host import create_host
from capa_simulation.audit import recorder
from capa_simulation.auth import grades, request_context, runtime
from capa_simulation.auth.identity import Identity

V = "/api/v1"
SUPPORT_BOX = "production_support"
PREVIEW = identity_gate.PREVIEW_HEADER


def _identity(loginid: str) -> Identity:
    now = int(time.time())
    return Identity(
        loginid=loginid,
        name="개발 사용자",
        dept="개발부서",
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

    folder = tmp_path_factory.mktemp("previewdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    runtime.reset()
    built = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield built
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


@pytest.fixture
def signed_in(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """기동 뒤 운영 + 통합인증 켜짐으로 바꾸고 문지기가 넘길 신원을 고른다(기본 실제 개발자)."""
    who = [LOGINID]
    use_config()
    monkeypatch.setattr(identity_gate, "gate_identity", lambda scope: _identity(who[0]))
    yield who


def _get(served: Any, target: str, preview: str | None = None) -> tuple[int, dict[str, Any]]:
    headers = {"x-capa-tab": "tab-preview"}
    if preview is not None:
        headers[PREVIEW] = preview
    response = http(served, "GET", V + target, headers=headers)
    return response.status, json.loads(response.body)


# --------------------------------------------------------------------------- 판정(칸 단위)
def test_only_a_real_developer_on_the_operational_sso_server_previews() -> None:
    """자격은 지금 `preview_available` — 운영 + 켜짐의 실제 개발자. 개발 PC 는 제한이 없어 서지
    않는다."""
    developer = request_context.RequestIdentity(_identity(LOGINID), preview=grades.EDITOR)
    with request_context.bound(developer):
        assert not request_context.preview_available()
        assert request_context.preview_grade() is None
        assert request_context.screen_caller().unrestricted, "개발 PC 는 제한 없음 그대로"
    use_config()
    with request_context.bound(developer):
        assert request_context.preview_available()
        assert request_context.preview_grade() == grades.EDITOR
        assert request_context.screen_caller() == grades.Caller(grades.EDITOR)
        assert grades.caller() == grades.Caller(grades.DEVELOPER), "실제 등급은 그대로"
    other = request_context.RequestIdentity(_identity(OTHER_LOGINID), preview=grades.MANAGER)
    with request_context.bound(other):
        assert not request_context.preview_available()
        assert request_context.preview_grade() is None
        assert request_context.screen_caller() == grades.Caller(grades.VIEWER), (
            "머리로 올라가지 않는다"
        )


def test_the_header_keeps_only_the_three_lower_grades() -> None:
    assert identity_gate.preview_mark(" editor ") == grades.EDITOR
    for raw in (None, "", "developer", "admin", "EDITOR", "viewer;x"):
        assert identity_gate.preview_mark(raw) is None, raw
    assert request_context.PREVIEW_GRADES == (grades.VIEWER, grades.EDITOR, grades.MANAGER)


def test_the_screen_judge_follows_the_preview_but_the_wall_stays_real(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """미리 보기 동안 화면 판정(`screen_allowed`)은 보는 등급, 쓰는 순간의 벽(`require`)은 실제
    등급이다(지금 앱 `grades.allowed` 도 실제 등급 그대로).
    미리 보기로만 막힌 누름은 감사 줄 없이 보는 등급의 글로 거절하고(`screen_refusal`), 실제로도
    모자란 사람의 막힌 누름은 감사 한 줄이다(지금 `refuse_out_of_grade`)."""
    lines: list[tuple[str, dict[str, Any]]] = []
    monkeypatch.setattr(recorder, "record", lambda ev, **kw: lines.append((ev, kw)))
    use_config()
    previewing = request_context.RequestIdentity(_identity(LOGINID), preview=grades.VIEWER)
    with request_context.bound(previewing):
        assert not request_context.screen_allowed("equipment.save")
        assert not request_context.screen_allowed("admin.area")
        assert request_context.screen_allowed("voc.post")
        assert grades.allowed("equipment.save") and grades.allowed("admin.area")
        grades.require("equipment.save")
        grades.require("admin.area")
        assert write_gate.grade_refusal("equipment.save") is None
        assert write_gate.screen_refusal("equipment.save") == (
            "grade",
            grades.refusal_text("equipment.save"),
        )
    assert lines == [], "막힌 사람이 없다 — 감사 줄 없음"
    with request_context.bound(request_context.RequestIdentity(_identity(OTHER_LOGINID))):
        assert write_gate.screen_refusal("equipment.save") == (
            "grade",
            grades.refusal_text("equipment.save"),
        )
    assert [event for event, _ in lines] == ["authz_fail_grade"]
    assert lines[0][1]["det"] == {"action": "equipment.save", "need": "manager", "have": "viewer"}


def test_installing_the_judges_installs_the_screen_judge_too() -> None:
    request_context.install_api_judge()
    assert grades.caller_source() is request_context.api_caller
    assert request_context.screen_source() is request_context.api_screen_caller


def test_without_a_screen_judge_allowed_is_the_real_grade() -> None:
    """화면 판정기를 빼면 `screen_allowed` 는 실제 등급 그대로다(지금 앱 `grades.allowed` 와 같은
    답)."""
    request_context.install_screen_source(None)
    grades.install_caller_source(lambda: grades.Caller(grades.EDITOR))
    for action in ("scenario.revision_save", "official.publish"):
        assert request_context.screen_allowed(action) is grades.allowed(action), action
    assert request_context.screen_allowed("scenario.revision_save")
    assert not request_context.screen_allowed("official.publish")


# 새 서버 창구가 지금 앱 `grades.allowed`(늘 실제 등급)를 화면 판정에 쓰는 남은 자리 — Admin 창구
# 주인 갈래가 꽂을 줄(`request_context.screen_allowed`)을 넣을 때 이 목록도 비운다(남겨 두면 빨강).
PENDING_PLUG: dict[str, int] = {}


def test_the_new_server_routes_judge_screens_with_the_screen_seam_only() -> None:
    """화면 판정(미리 보기를 따름)은 `request_context.screen_allowed` 다 — 창구가
    `grades.allowed` 를 부르면 그 자리는 「이 등급으로 보기」 를 따르지 않는다(지금 앱 파일은
    고치지 않는다 — 보드 6)."""
    root = Path(__file__).resolve().parents[1]
    found: dict[str, int] = {}
    for path in sorted((root / "src" / "capa_simulation" / "api").rglob("*.py")):
        count = sum(
            1
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
            if isinstance(node, ast.Attribute)
            and node.attr == "allowed"
            and isinstance(node.value, ast.Name)
            and node.value.id == "grades"
        )
        if count:
            found[path.relative_to(root).as_posix()] = count
    assert found == PENDING_PLUG


def test_a_falling_screen_judge_reads_as_viewer() -> None:
    def broken() -> grades.Caller:
        raise RuntimeError("화면 판정기 넘어짐")

    request_context.install_screen_source(broken)
    assert request_context.screen_caller() == grades.Caller(grades.VIEWER)
    assert not request_context.screen_allowed("voc.manage")


# --------------------------------------------------------------------------- 창구
def test_me_carries_the_preview_material_only_for_a_real_developer(
    host: Any, signed_in: list[str]
) -> None:
    status, body = _get(host, "/me", preview=grades.EDITOR)
    data = body["data"]
    assert status == 200
    assert data["grade"] == grades.DEVELOPER, "실제 등급"
    assert data["screen_grade"] == grades.EDITOR and data["screen_grade_label"] == "실무자"
    assert data["real_developer"] is True
    preview = data["preview"]
    assert preview["available"] is True and preview["grade"] == grades.EDITOR
    assert [item["label"] for item in preview["options"]] == ["열람", "실무자", "관리자"]
    assert preview["texts"] == grade_preview.preview_texts()

    status, body = _get(host, "/me")
    assert body["data"]["screen_grade"] == grades.DEVELOPER
    assert body["data"]["preview"]["grade"] is None

    signed_in[0] = OTHER_LOGINID
    status, body = _get(host, "/me", preview=grades.MANAGER)
    data = body["data"]
    assert data["grade"] == grades.VIEWER and data["screen_grade"] == grades.VIEWER
    assert data["preview"]["available"] is False and data["preview"]["grade"] is None


def test_me_off_the_operational_server_has_no_preview(host: Any) -> None:
    """개발 PC(이 시험 빌드)는 제한이 없어 「이 등급으로 보기」 가 서지 않는다 — 머리를 실어도."""
    status, body = _get(host, "/me", preview=grades.VIEWER)
    data = body["data"]
    assert status == 200 and data["unrestricted"] is True
    assert data["screen_grade"] == grades.DEVELOPER
    assert data["preview"]["available"] is False and data["preview"]["grade"] is None


def test_the_menu_drops_admin_and_unfinished_screens_while_previewing(
    host: Any, signed_in: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """지금 `test_a_preview_hides_the_unfinished_screens_too` — 보는 등급의 사이드바(구현 중 화면 ·
    Admin Area 가 빠짐), 머리를 거두면(끝내기) 다시 선다. 새 화면 상자 「생산 지원」 은 모두에게
    연 판이라 보는 등급마다 상자 · 화면이 모두 선다(운영의 실무자 · 관리자 · 열람). 상자 판정(저장
    자리)은 열어 두어 구현 중 거름만 보게 한다."""
    monkeypatch.setattr(shell_manifest, "gate_open", lambda gate: True)
    _status, body = _get(host, "/shell/manifest")
    assert body["data"]["admin_locked"] is False and body["data"]["hide_unfinished"] is False
    assert SUPPORT_BOX in [group["slug"] for group in body["data"]["react_groups"]]
    for grade in request_context.PREVIEW_GRADES:
        _status, body = _get(host, "/shell/manifest", preview=grade)
        data = body["data"]
        assert data["admin_locked"] is True and data["hide_unfinished"] is True, grade
        labels = [item[0] for item in data["blocks"]["shell/menu"]["items"]]
        assert "Admin Area" not in labels
        boxes = {group["slug"]: group for group in data["react_groups"]}
        assert SUPPORT_BOX in boxes, grade
        stems = [Path(spec.path).stem for spec in navigation.REACT_SPECS]
        assert boxes[SUPPORT_BOX]["pages"] == stems, grade
    _status, body = _get(host, "/shell/manifest")
    assert body["data"]["admin_locked"] is False


def test_the_admin_area_locks_itself_while_previewing(host: Any, signed_in: list[str]) -> None:
    """지금 `test_the_preview_shows_the_chosen_grade_screen_and_ends_from_the_card` — 보는 동안
    Admin Area 는 스스로 잠긴다(화면 · Guide · 진단 모두 403 「개발자만 여는 화면입니다」)."""
    status, _body = _get(host, "/admin/diag")
    assert status == 200
    for target in ("/views/admin-area", "/admin/diag", "/guides/admin_area"):
        status, body = _get(host, target, preview=grades.MANAGER)
        assert status == 403 and body["error"] == "admin_locked", target
    status, body = _get(host, "/views/admin-area", preview=grades.MANAGER)
    assert body["message"] == "개발자만 여는 화면입니다"
    # 화면은 보는 동안 창구를 묻지 않고 나(`/me`)의 잠김 글로 잠김 판을 세운다 — 같은 글이다.
    status, me = _get(host, "/me", preview=grades.MANAGER)
    assert me["data"]["preview"]["texts"]["locked"] == body["message"]


def test_the_audit_tab_hides_while_previewing(
    signed_in: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """접속 · 작업 기록은 감사 기록이 켜진 서버의 실제 개발자이고 미리 보기 중이 아닐 때만(지금
    `viewer_can_audit`)."""
    from capa_simulation.api import admin_diag

    monkeypatch.setattr(recorder, "enabled", lambda: True)
    with request_context.bound(request_context.RequestIdentity(_identity(LOGINID))):
        assert admin_diag.audit_visible()
    previewing = request_context.RequestIdentity(_identity(LOGINID), preview=grades.MANAGER)
    with request_context.bound(previewing):
        assert not admin_diag.audit_visible()


def test_the_card_line_marks_the_preview_and_offers_the_end(
    host: Any, signed_in: list[str]
) -> None:
    """앱 정보 카드 셋째 줄 — 미리 보기 동안 「실무자 화면으로 보는 중」 과 「끝내기」, 끝내면
    개발자는 표지 없음(지금 `card_grade_mark` · `render_app_credits`)."""
    status, body = _get(host, "/shell/status", preview=grades.EDITOR)
    assert status == 200, body
    line = body["data"]["credits_sso"]
    assert line["parts"] == ["개발 사용자", "개발부서", "실무자 화면으로 보는 중"]
    assert line["end"] == "끝내기"
    assert line["logout"]["label"] == "로그아웃"
    assert line["logout"]["href"].endswith("/auth/sso/logout")
    assert line["suffix"] is None
    assert len(body["data"]["credits"]) == 2

    _status, body = _get(host, "/shell/status")
    line = body["data"]["credits_sso"]
    assert line["parts"] == ["개발 사용자", "개발부서"] and line["end"] is None

    signed_in[0] = OTHER_LOGINID
    _status, body = _get(host, "/shell/status", preview=grades.MANAGER)
    line = body["data"]["credits_sso"]
    assert line["parts"] == ["개발 사용자", "개발부서", "열람"] and line["end"] is None


def test_the_card_line_is_absent_off_sso(host: Any) -> None:
    status, body = _get(host, "/shell/status", preview=grades.EDITOR)
    assert status == 200 and body["data"]["credits_sso"] is None


def test_the_card_line_warns_near_the_end_like_the_current_card(signed_in: list[str]) -> None:
    held = request_context.RequestIdentity(_identity(LOGINID))
    cfg = runtime.config()
    with request_context.bound(held):
        start = held.identity.auth_time if held.identity else 0
        near = start + cfg.session_max_seconds - 5 * 60
        line = grade_preview.card_line(now=near)
    assert line is not None and line["suffix"] is not None
    assert line["suffix"].startswith(" · 로그인")


def test_screen_texts_and_the_diagnostic_fold_follow_the_preview(signed_in: list[str]) -> None:
    """화면 판정을 쓰는 서버 글도 보는 등급을 따른다 — 적용 알림의 「신규 리비전 저장」 꼬리(지금
    `with_revision_save_tail` — `viewer_can`)와 멈춤 판 「개발자용 진단」(지금
    `developer_notes_visible` — 「진단 글은 미리 보기를 따른다」)."""
    from capa_simulation.api import production_plan, stop_panel_view
    from capa_simulation.components.scenario_edit_bar import REVISION_SAVE_TAIL

    with request_context.bound(request_context.RequestIdentity(_identity(LOGINID))):
        assert production_plan._revision_tail("적용했습니다.").endswith(REVISION_SAVE_TAIL)
        assert stop_panel_view.fold_visible()
    previewing = request_context.RequestIdentity(_identity(LOGINID), preview=grades.VIEWER)
    with request_context.bound(previewing):
        assert production_plan._revision_tail("적용했습니다.") == "적용했습니다."
        assert not stop_panel_view.fold_visible()
    editing = request_context.RequestIdentity(_identity(LOGINID), preview=grades.EDITOR)
    with request_context.bound(editing):
        assert production_plan._revision_tail("적용했습니다.").endswith(REVISION_SAVE_TAIL)


def test_the_teaser_is_gone_for_every_grade_and_preview(host: Any, signed_in: list[str]) -> None:
    """지금 입장 화면은 40초 티저를 걷었다(Introduce 는 바탕 영상 — 운영 서버에서도
    누구에게나) — 운영 서버의 개발자도 「이 등급으로 보기」 동안도 티저 칸 · 창구가 없다
    (없는 길)."""
    for preview in (None, grades.MANAGER):
        _status, body = _get(host, "/intro/summary", preview=preview)
        assert "teaser" not in body["data"]
    shown = http(host, "GET", V + "/intro/teaser", headers={"x-capa-tab": "tab-preview"})
    assert shown.status == 404 and json.loads(shown.body)["error"] == "not_found"
    hidden = http(
        host, "GET", V + "/intro/teaser", headers={"x-capa-tab": "tab-preview", PREVIEW: "manager"}
    )
    assert hidden.status == 404 and json.loads(hidden.body)["error"] == "not_found"


def test_a_master_op_refused_only_by_the_preview_leaves_no_audit_line(
    app: Any,  # noqa: F811 — 들인 픽스처
    signed_in: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """지금 `test_a_grid_edit_refused_only_by_the_preview_leaves_no_audit_line` — 「이 등급으로
    보기」 로만 막힌 설비 마스터 표 누름(실제 등급은 개발자)은 보는 등급의 거절 글(403)이고 감사
    줄이 없다. 「한 단계 되돌리기」 만 보낸 것은 받는다. 미리 보기를 끄면 같은 누름이 얹힌다."""
    events: list[str] = []
    monkeypatch.setattr(recorder, "record", lambda ev, **kw: events.append(ev))

    def call(path: str, body: Any, preview: str | None) -> tuple[int, dict[str, Any]]:
        headers = {"content-type": "application/json", "x-capa-tab": "tabPreview"}
        if preview is not None:
            headers[PREVIEW] = preview
        raw = b"" if body is None else json.dumps(body).encode("utf-8")
        response = http(app, "POST", V + path, headers=headers, body=raw)
        return response.status, json.loads(response.body)

    status, opened = call("/equipment/drafts", None, None)
    assert status == 200, opened
    draft = opened["data"]
    path = f"/equipment/drafts/{draft['draft_id']}/ops"
    cell = [{"op": "cell", "base": draft["base"], "id": "s:없음", "col": "비고", "text": "A"}]
    for grade in (grades.EDITOR, grades.VIEWER):
        status, body = call(path, {"ops": cell}, grade)
        assert status == 403 and body["error"] == "grade", body
        assert body["message"] == grades.refusal_text("equipment.save")
        status, body = call(path, {"ops": [{"op": "undo", "base": draft["base"]}]}, grade)
        assert status == 200, body
    assert events == [], "막힌 사람이 없다 — 감사 줄 없음"
    status, body = call(path, {"ops": cell}, None)
    assert status == 200, body


def _table_call(
    served: Any, method: str, path: str, body: Any, preview: str | None, extra: dict[str, str]
) -> tuple[int, dict[str, Any]]:
    headers = {"content-type": "application/json", "x-capa-tab": "tabPreview", **extra}
    if preview is not None:
        headers[PREVIEW] = preview
    raw = b"" if body is None else json.dumps(body).encode("utf-8")
    response = http(served, method, V + path, headers=headers, body=raw)
    return response.status, json.loads(response.body)


def _downtime_rows(served: Any, extra: dict[str, str]) -> tuple[str, dict[str, Any]]:
    """편집본을 열고(미리 보기 없이) 비가동 일정 작은 편집표를 읽는다 — (편집본 번호, 표)."""
    status, opened = _table_call(served, "POST", "/equipment/drafts", None, None, extra)
    assert status == 200, opened
    draft_id = str(opened["data"]["draft_id"])
    path = f"/equipment/drafts/{draft_id}/tables/downtime"
    status, read = _table_call(served, "GET", path, None, None, extra)
    assert status == 200, read
    return draft_id, read["data"]["table"]


def test_a_small_table_put_refused_only_by_the_preview_is_refused_without_an_audit_line(
    app: Any,  # noqa: F811 — 들인 픽스처
    signed_in: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """지금 `_grade_kept` · `refuse_out_of_grade` — 열람으로 보는 실제 개발자의 비가동 일정
    「편집본에 적용」 은 걷히고 보는 등급의 거절 글이 선다(말없이 200 · changed:false 가 아니다).
    막힌 사람이 없어 감사 줄이 없고, 편집본은 그대로다. 실무자로 보면 비가동 일정은 그 등급 몫이라
    든다."""
    events: list[str] = []
    monkeypatch.setattr(recorder, "record", lambda ev, **kw: events.append(ev))
    draft_id, table = _downtime_rows(app, {})
    path = f"/equipment/drafts/{draft_id}/tables/downtime"
    edited: list[dict[str, Any]] = [
        {"at": index, "cells": [str(cell) for cell in row]}
        for index, row in enumerate(table["rows"])
    ]
    cells = list(edited[0]["cells"])
    cells[-1] = "미리 보기 탐침"
    edited[0] = {"at": 0, "cells": cells}
    body = {"rows": edited, "version": table["version"]}

    status, reply = _table_call(app, "PUT", path, body, grades.VIEWER, {})
    assert status == 403 and reply["error"] == "grade", reply
    assert reply["message"] == grades.refusal_text("equipment.downtime")
    assert events == [], "막힌 사람이 없다 — 감사 줄 없음"
    status, read = _table_call(app, "GET", path, None, None, {})
    assert read["data"]["table"]["rows"] == table["rows"], "편집본은 그대로다"

    status, reply = _table_call(app, "PUT", path, body, grades.EDITOR, {})
    assert status == 200 and reply["data"]["changed"] is True, reply
    assert events == []


def _unscheduled_world(tmp_path: Path) -> tuple[Any, dict[str, str]]:
    """`test_web_shared_rest` 의 EQ-NEW 세계 — 함께 넣기를 끄고 「운영 일정」 에만 넣은 새 호기는
    「셋업 실무」 에서 일정 없음이다. (앱, 그 쌍 머리)."""
    import pandas as pd
    from starlette.applications import Starlette
    from starlette.middleware import Middleware
    from starlette.routing import Mount
    from test_equipment_shared_drafts import _seeded
    from test_web_shared_rest import _host

    from capa_simulation.api import equipment_drafts, equipment_tables
    from capa_simulation.api.equipment_scenarios import EquipmentPairGate
    from capa_simulation.api.identity_gate import RequestIdentityGate
    from capa_simulation.persistence.equipment_repository import (
        DuckDBEquipmentRepository,
        EquipmentSaveRequest,
    )

    database = tmp_path / "equipment.duckdb"
    _seeded(database)
    repository = DuckDBEquipmentRepository(database)
    release = repository.latest_equipment_release()
    assert release is not None
    repository.clone_equipment_scenario(
        release.schedule_revision_id, name="셋업 실무", created_by=None
    )
    session = repository.load_official_snapshot()
    assert session is not None and session.schedule is not None
    records = session.equipment.to_dict("records")
    new_unit = {**records[0], "설비명": "EQ-NEW", "X좌표": 80.0}
    equipment = pd.DataFrame([*records, new_unit], columns=session.equipment.columns)
    downtime = pd.concat(
        [
            session.downtime,
            pd.DataFrame(
                {
                    "설비명": ["EQ-NEW"],
                    "비가동유형": ["고장"],
                    "시작일": [pd.Timestamp("2026-09-01")],
                    "종료일": [pd.Timestamp("2026-09-03")],
                    "상세사유": [None],
                    "비고": [None],
                }
            ),
        ],
        ignore_index=True,
    )
    repository.save_equipment(
        EquipmentSaveRequest(
            baseline=session.baseline,
            equipment=equipment,
            downtime=downtime,
            equipment_scenario_id="operations",
            base_common_revision_id=session.revision.revision_id,
            base_schedule_revision_id=session.schedule.schedule_revision_id,
            propagate_new_units=False,
        )
    )
    setup = next(
        item for item in repository.list_equipment_scenarios() if item.scenario_name == "셋업 실무"
    )
    _host(tmp_path, database)
    routes = [*equipment_drafts.ROUTES, *equipment_tables.ROUTES]
    served = EquipmentPairGate(Starlette(routes=[Mount(V, app=Starlette(routes=routes))]))
    middle = Middleware(RequestIdentityGate)
    return middle.cls(served, *middle.args, **middle.kwargs), {
        "x-capa-eq": f"{setup.equipment_scenario_id}:"
    }


def test_downtime_for_an_unscheduled_unit_follows_the_screen_grade(
    tmp_path: Path,
    restore: Any,  # noqa: F811 — 들인 픽스처
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """지금 `_grade_kept` 의 일정 없는 호기 몫(`_pulls_unscheduled`) — 실무자로 보는 실제 개발자가
    그 시나리오의 일정 없는 호기(EQ-NEW)에 비가동을 넣는 적용은 화면 등급으로 걷혀 보는 등급의
    관리자 거절 글(감사 없음)이고 편집본에 들지 않는다. 실제 실무자는 같은 글에 감사 한 줄, 미리
    보기를 끈 실제 개발자는 든다."""
    from capa_simulation.api import equipment_drafts, equipment_tables
    from capa_simulation.api.space_draft import STORE
    from capa_simulation.auth import grade_store

    events: list[str] = []
    monkeypatch.setattr(recorder, "record", lambda ev, **kw: events.append(ev))
    real_grade_of = grade_store.grade_of
    monkeypatch.setattr(
        grade_store,
        "grade_of",
        lambda cfg, loginid: (
            grades.EDITOR if loginid == OTHER_LOGINID else real_grade_of(cfg, loginid)
        ),
    )
    # 세계(저장소 씨앗 · 저장)는 켜짐 운영으로 바꾸기 전에 세운다(바꾼 뒤면 신원 없는 열람).
    served, pair = _unscheduled_world(tmp_path)
    signed_in = [LOGINID]
    use_config()
    monkeypatch.setattr(identity_gate, "gate_identity", lambda scope: _identity(signed_in[0]))
    master_text = grades.refusal_text("equipment.save")

    def attempt(login: str, preview: str | None) -> tuple[int, dict[str, Any], list[list[str]]]:
        signed_in[0] = login
        equipment_drafts.BOOK.clear()
        equipment_tables.clear()
        STORE.clear()
        draft_id, table = _downtime_rows(served, pair)
        assert table["readOnly"] is None
        path = f"/equipment/drafts/{draft_id}/tables/downtime"
        rows = [{"at": index, "cells": list(row)} for index, row in enumerate(table["rows"])]
        rows.append({"at": None, "cells": ["EQ-NEW", "고장", "2026-10-01", "2026-10-02", "", ""]})
        body = {"rows": rows, "version": table["version"]}
        status, reply = _table_call(served, "PUT", path, body, preview, pair)
        _status, read = _table_call(served, "GET", path, None, None, pair)
        return status, reply, read["data"]["table"]["rows"]

    status, reply, rows = attempt(LOGINID, grades.EDITOR)
    assert status == 403 and reply["error"] == "grade", reply
    assert reply["message"] == master_text
    assert events == [], "미리 보기로만 막혔다 — 감사 줄 없음"
    assert not any(row[0] == "EQ-NEW" for row in rows), "편집본에 들지 않는다"

    status, reply, rows = attempt(OTHER_LOGINID, None)
    assert status == 403 and reply["message"] == master_text, reply
    assert events == ["authz_fail_grade"], "실제 등급이 모자란 누름 — 감사 한 줄"
    assert not any(row[0] == "EQ-NEW" for row in rows)

    status, reply, rows = attempt(LOGINID, None)
    assert status == 200 and reply["data"]["changed"] is True, reply
    assert any(row[0] == "EQ-NEW" for row in rows)
    assert events == ["authz_fail_grade"]


# --------------------------------------------------------------------------- 글 묶기
def test_the_texts_are_the_current_screen_texts() -> None:
    """서버가 다시 지은 글은 지금 화면 조각의 같은 글과 묶는다(두 벌의 그물)."""
    from capa_simulation.components import access_list_admin, sso_identity

    assert grade_preview.PREVIEW_LABEL == access_list_admin.PREVIEW_LABEL
    assert grade_preview.PREVIEW_HELP == access_list_admin.PREVIEW_HELP
    assert grade_preview.PREVIEW_START_LABEL == access_list_admin.PREVIEW_START_LABEL
    assert grade_preview.PREVIEW_MARK == sso_identity.PREVIEW_MARK
    assert grade_preview.PREVIEW_END_LABEL == sso_identity.PREVIEW_END_LABEL
    assert grade_preview.CARD_GRADES == sso_identity.CARD_GRADES
    assert grade_preview.LOGOUT_LABEL == sso_identity.LOGOUT_LABEL
    assert grade_preview.EXPIRY_WARNING_SECONDS == sso_identity.EXPIRY_WARNING_SECONDS
    assert grade_preview.CAP_WARNING_SUFFIX == sso_identity.CAP_WARNING_SUFFIX
    assert grade_preview.IDLE_WARNING_SUFFIX == sso_identity.IDLE_WARNING_SUFFIX
    assert request_context.PREVIEW_GRADES == sso_identity.PREVIEW_GRADES
    source = Path(access_list_admin.__file__).read_text(encoding="utf-8")
    assert 'icon=":material/visibility:"' in source
