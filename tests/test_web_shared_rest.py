# Purpose: 공용 점검 항목(묶음 쓰기 · 모듈 저장 벽 · 부분 붙여넣기 · 멈춤 판)을 새 서버로 본다.

"""공용 점검 항목을 새 서버로 다시 돌린다(4차 shared-rest).

지금 앱 시험(`test_equipment_grid_group_writes` · `test_space_module_group_save` ·
`test_equipment_partial_paste`)은 설비 마스터 탭(AppTest)에서 같은 장면을 본다. 새 서버는 같은
서비스 함수(`equipment_grid.apply_ops` · `module_layout_violations` · `build_import_review`)를
편집본 창구(`api.equipment_drafts` · `api.equipment_tables`) 뒤에서 부르므로, 같은 저장본(지금
시험의 합성 묶음 표 — `GRP-*` · `G*-*` 만)을 세워 같은 장면을 창구로 돌리고, 저장 뒤 저장소를 다시
읽어 지금
앱이 읽는 값과 같은지 본다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import pytest
from asgi_driver import http
from pandas.testing import assert_frame_equal
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.routing import Mount
from test_equipment_availability import _downtime
from test_equipment_partial_paste import _current
from test_space_module_group_save import _saved as group_saved
from test_space_module_group_save import _seed as group_seed

from capa_simulation import settings
from capa_simulation.api import equipment_drafts, equipment_tables
from capa_simulation.api.identity_gate import RequestIdentityGate
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.equipment_contract import empty_equipment_baseline
from capa_simulation.services.equipment_grid import MODULE_LOCK_REASON
from capa_simulation.services.equipment_validation import prepare_downtime_schedule
from capa_simulation.services.space_layout_edit import module_layout_message

G1 = ["G1-A", "G1-B", "G1-C", "G1-D"]


def _host(tmp_path: Path, database: Path) -> Any:
    from capa_simulation.api import app as api_app

    settings.EQUIPMENT_DUCKDB_PATH = database
    settings.DUCKDB_PATH = database.with_name(f"{database.stem}_simulation.duckdb")
    api_app.remember_data_dir(tmp_path)
    clear_equipment_repository()
    equipment_drafts.BOOK.clear()
    equipment_tables.clear()
    routes = [*equipment_drafts.ROUTES, *equipment_tables.ROUTES]
    return Starlette(
        routes=[Mount("/api/v1", app=Starlette(routes=routes))],
        middleware=[Middleware(RequestIdentityGate)],
    )


@pytest.fixture
def restore() -> Any:
    """DB 경로 · 편집본 책(설비 · Space — 프로세스 메모리)을 시험 뒤 되돌린다 — 남은 편집본이 뒤
    시험의 변경 목록(`shell_changes`)에 섞이지 않게."""
    from capa_simulation.api import app as api_app
    from capa_simulation.api.space_draft import STORE

    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH, api_app._SERVED["data_dir"])
    yield
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH, api_app._SERVED["data_dir"] = before
    clear_equipment_repository()
    equipment_drafts.BOOK.clear()
    equipment_tables.clear()
    STORE.clear()


def _call(app: Any, method: str, path: str, body: Any = None) -> tuple[int, dict[str, Any]]:
    raw = b"" if body is None else json.dumps(body).encode("utf-8")
    headers = {"content-type": "application/json", "x-capa-tab": "tabA"}
    response = http(app, method, "/api/v1" + path, headers=headers, body=raw)
    return response.status, json.loads(response.body)


def _ok(app: Any, method: str, path: str, body: Any = None) -> dict[str, Any]:
    status, reply = _call(app, method, path, body)
    assert status == 200, reply
    data: dict[str, Any] = reply["data"]
    return data


def _open(app: Any) -> dict[str, Any]:
    return _ok(app, "POST", "/equipment/drafts")


def _load(app: Any, draft: dict[str, Any], names: list[str]) -> dict[str, Any]:
    """불러오기 — 지금 시험 `grid_fake.load` 처럼 브라우저가 찾은 행 id 를 그 차례로 보낸다."""
    ids = [f"s:{name}" for name in names]
    return _ok(app, "POST", f"/equipment/drafts/{draft['draft_id']}/load", {"ids": ids})


def _cell(app: Any, draft: dict[str, Any], row: str, column: str, text: str) -> dict[str, Any]:
    op = {"op": "cell", "base": draft["base"], "id": row, "col": column, "text": text}
    return _ok(app, "POST", f"/equipment/drafts/{draft['draft_id']}/ops", {"ops": [op]})


def _save(app: Any, draft: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    return _call(app, "POST", f"/equipment/drafts/{draft['draft_id']}/save", {"note": "DEMO"})


def _fix_first(app: Any, draft: dict[str, Any]) -> list[str]:
    """「저장 전 변경」 고칠 것의 글 — 편집본 응답의 changes.errors 마지막 칸(지금 표 부품과 같은
    꼴)."""
    data = _ok(app, "GET", f"/equipment/drafts/{draft['draft_id']}")
    return [str(line[3]) for line in data["changes"]["errors"]]


def _paste(app: Any, draft: dict[str, Any], text: str) -> dict[str, Any]:
    """「엑셀·CSV로 한꺼번에」 설비 마스터 붙여넣기 → 미리보기 → 편집본에 넣기."""
    path = f"/equipment/drafts/{draft['draft_id']}/import"
    review = _ok(app, "POST", f"{path}/preview", {"target": "설비 마스터", "text": text})["review"]
    applied = _ok(
        app,
        "POST",
        f"{path}/apply",
        {"target": "설비 마스터", "text": text, "token": review["token"]},
    )
    assert applied["applied"] is True, applied
    return applied


def test_a_group_edit_in_the_master_tab_brings_its_siblings_in_and_says_one_line(
    tmp_path: Path, restore: Any
) -> None:
    """지금 `test_a_group_edit_in_the_master_tab_brings_its_siblings_in_and_says_one_line` — 모듈 한
    줄(G1-B)의 담당자를 바꾸면 형제 셋이 고친 줄 바로 아래에 끼어 오고(`inserted` 한 번), 알림 한
    줄이
    「GRP-1 묶음 4줄 담당자 담당B」, 저장 전 고칠 것이 없어 「리비전 저장」 이 새 리비전을 쓴다."""
    path = tmp_path / "equipment.duckdb"
    repository = group_seed(path, group_saved())
    app = _host(tmp_path, path)
    draft = _open(app)
    _load(app, draft, ["G1-B", "EQ-01"])

    reply = _cell(app, draft, "s:G1-B", "담당자", "담당B")

    assert reply["order"] == ["s:G1-B", "s:G1-A", "s:G1-C", "s:G1-D", "s:EQ-01"]
    assert reply["inserted"] == ["s:G1-A", "s:G1-C", "s:G1-D"]
    assert "GRP-1 묶음 4줄 담당자 담당B" in str(reply["toast"])
    assert reply["toastKind"] == "success"
    assert not _fix_first(app, draft)
    status, saved = _save(app, draft)
    assert status == 200 and saved["data"]["saved"] is True, saved
    assert len(repository.list_revisions()) == 2
    master = repository.load_snapshot(str(repository.latest_revision_id())).equipment
    assert master.set_index("설비명").loc[G1, "담당자"].tolist() == ["담당B"] * 4


def test_a_split_group_blocks_the_save_until_one_of_its_cells_is_put_again(
    tmp_path: Path, restore: Any
) -> None:
    """지금 `test_a_split_group_blocks_the_save_until_one_of_its_cells_is_put_again` — 담당자가 갈린
    옛 저장본 묶음은 「리비전 저장」 을 막고 고칠 것에 그 묶음 줄을 낸다. 묶음 한 줄에 그 값을 다시
    넣으면 형제가 맞춰져 저장된다."""
    path = tmp_path / "equipment.duckdb"
    repository = group_seed(path, group_saved())
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            "UPDATE equipment_ops.equipment_master_snapshot SET manager_name = '담당B' "
            "WHERE equipment_id = 'G2-A'"
        )
    app = _host(tmp_path, path)
    draft = _open(app)

    status, refused = _save(app, draft)
    assert status == 200 and refused["data"]["saved"] is False, refused
    assert refused["data"]["kind"] == "error"
    assert any(
        "같은 Main 설비의 모듈 행은 담당자 칸이 같아야 합니다" in line
        for line in _fix_first(app, draft)
    ), _fix_first(app, draft)
    assert len(repository.list_revisions()) == 1

    snapshot = repository.load_snapshot(str(repository.latest_revision_id())).equipment
    kept = str(snapshot.set_index("설비명").loc["G2-B", "담당자"])
    _load(app, draft, ["G2-B"])
    _cell(app, draft, "s:G2-B", "담당자", kept)
    status, saved = _save(app, draft)
    assert status == 200 and saved["data"]["saved"] is True, saved
    assert len(repository.list_revisions()) == 2
    master = repository.load_snapshot(str(repository.latest_revision_id())).equipment
    names = ["G2-A", "G2-B", "G2-C", "G2-D"]
    assert master.set_index("설비명").loc[names, "담당자"].tolist() == [kept] * 4


def test_the_master_tab_refuses_a_module_edit_and_takes_a_whole_group_move(
    tmp_path: Path, restore: Any
) -> None:
    """지금 `test_the_master_tab_refuses_a_module_edit_and_takes_a_whole_group_move` — 표의 모듈
    묶음 좌표 · 크기 칸은 잠겨 까닭이 「배치 편집기에서」 다. 모듈 하나를 옮긴 편집본(표 밖 길 —
    붙여넣기)은
    저장을 막아 리비전이 생기지 않고, 묶음째 옮긴 편집본은 저장된다."""
    path = tmp_path / "equipment.duckdb"
    repository = group_seed(path, group_saved())
    app = _host(tmp_path, path)
    draft = _open(app)
    assert draft["grid"]["lockReasons"]["module"] == MODULE_LOCK_REASON
    assert "배치 편집기" in MODULE_LOCK_REASON

    _paste(app, draft, "설비명\tX좌표\nG1-A\t52\n")
    message = module_layout_message(["GRP-1"])
    # 저장 전에 고칠 것 끝 줄로 알리고, 누르면 「고쳐야 저장됩니다」 로 막는다(쓰지 않음).
    assert message in _fix_first(app, draft)
    status, refused = _save(app, draft)
    assert status == 200 and refused["data"]["saved"] is False, refused
    assert refused["data"]["kind"] == "error" and "고쳐야 저장됩니다" in refused["data"]["message"]
    assert len(repository.list_revisions()) == 1

    shifted = "설비명\tX좌표\n" + "".join(
        f"{name}\t{x}\n" for name, x in zip(G1, (55, 65, 55, 65), strict=True)
    )
    _paste(app, draft, shifted)
    assert message not in _fix_first(app, draft)
    status, saved = _save(app, draft)
    assert status == 200 and saved["data"]["saved"] is True, saved
    assert len(repository.list_revisions()) == 2
    master = repository.load_snapshot(str(repository.latest_revision_id())).equipment
    assert master.set_index("설비명").loc[G1, "X좌표"].tolist() == [55.0, 65.0, 55.0, 65.0]


def test_a_paste_that_moves_one_module_is_refused_on_save_and_undone_in_one_step(
    tmp_path: Path, restore: Any
) -> None:
    """지금 `test_a_paste_that_moves_one_module_is_flagged_after_putting_and_refused_on_save` — 모듈
    하나를 옮긴 붙여넣기는 저장이 막히고, 「한 단계 되돌리기」 로 넣기를 거둔 뒤 안 바뀐 옛 묶음만
    고친 붙여넣기(GRP-2 담당자 넷 — 붙여넣기는 형제를 같이 바꾸지 않아 넷을 모두 붙인다)는
    저장된다."""
    path = tmp_path / "equipment.duckdb"
    repository = group_seed(path, group_saved())
    app = _host(tmp_path, path)
    draft = _open(app)
    _paste(app, draft, "설비명\tX좌표\nG1-B\t61\n")
    # 넣은 뒤 고칠 것이 되고(어느 묶음인지) 「리비전 저장」 이 막힌다.
    assert module_layout_message(["GRP-1"]) in _fix_first(app, draft)

    status, refused = _save(app, draft)
    assert status == 200 and refused["data"]["saved"] is False, refused
    assert "고쳐야 저장됩니다" in refused["data"]["message"]
    assert len(repository.list_revisions()) == 1

    undone = _ok(
        app, "POST", f"/equipment/drafts/{draft['draft_id']}/undo", {"base": draft["base"]}
    )
    assert undone["toast"] == "되돌림: 엑셀·CSV 넣기"
    _paste(app, draft, "설비명\t담당자\n" + "".join(f"G2-{m}\t담당B\n" for m in "ABCD"))
    status, saved = _save(app, draft)
    assert status == 200 and saved["data"]["saved"] is True, saved
    assert len(repository.list_revisions()) == 2
    master = repository.load_snapshot(str(repository.latest_revision_id())).equipment
    assert master.set_index("설비명").loc["G1-B", "X좌표"] != 61


def test_a_partial_paste_is_previewed_and_saved_leaving_the_other_columns_alone(
    tmp_path: Path, restore: Any
) -> None:
    """지금 `test_a_partial_paste_is_previewed_and_saved_leaving_the_other_columns_alone` — 저장본
    위에
    「설비명 + 설비이력」 만 붙여넣고 저장하면 새 리비전의 나머지 열은 저장본과 같다."""
    path = tmp_path / "equipment.duckdb"
    repository = DuckDBEquipmentRepository(path)
    repository.initialize()
    original = repository.save_snapshot(
        empty_equipment_baseline(),
        _current(),
        prepare_downtime_schedule(_downtime(), equipment=_current()),
        note="원본",
    )
    app = _host(tmp_path, path)
    draft = _open(app)
    text = "설비명\t설비이력\nEQ-01\t10월 점검\nEQ-02\t셋업 완료\n"
    review = _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft['draft_id']}/import/preview",
        {"target": "설비 마스터", "text": text},
    )["review"]
    changed = [row[1] for row in review["changes"]["rows"]]
    assert changed == ["설비이력", "설비이력"], review["changes"]
    notices = " ".join(str(item["full"]) for item in review["notices"])
    assert "붙여넣은 열 1개(설비이력)만 바꿉니다" in notices, notices
    _ok(
        app,
        "POST",
        f"/equipment/drafts/{draft['draft_id']}/import/apply",
        {"target": "설비 마스터", "text": text, "token": review["token"]},
    )
    status, saved = _save(app, draft)
    assert status == 200 and saved["data"]["saved"] is True, saved

    latest = repository.latest_revision_id()
    assert latest is not None and latest != original.revision.revision_id
    after = repository.load_snapshot(latest).equipment.set_index("설비명").sort_index()
    before = (
        repository.load_snapshot(original.revision.revision_id)
        .equipment.set_index("설비명")
        .sort_index()
    )
    assert after["설비이력"].tolist() == ["10월 점검", "셋업 완료"]
    assert_frame_equal(after.drop(columns=["설비이력"]), before.drop(columns=["설비이력"]))
    assert isinstance(after, pd.DataFrame)


# --------------------------------------------------------------------------- Space 배치 저장
def _space_api(
    tmp_path: Path, master: pd.DataFrame, *, with_master: bool = False
) -> tuple[Any, Path]:
    """지금 `_open_editor` 와 같은 저장본(C1 1F 바탕 묶음)을 세우고 Space 창구 묶음을 연다."""
    from starlette.routing import Mount as RouteMount
    from test_equipment_availability import _baseline

    from capa_simulation.api import app as api_app
    from capa_simulation.api import space_editor, space_status
    from capa_simulation.api.app import ApiHeaders
    from capa_simulation.api.space_draft import STORE

    database = tmp_path / "space_edit.duckdb"
    repository = DuckDBEquipmentRepository(database)
    repository.initialize()
    repository.save_snapshot(_baseline(), master, _downtime(), note="r1")
    settings.EQUIPMENT_DUCKDB_PATH = database
    settings.DUCKDB_PATH = database.with_name(f"{database.stem}_simulation.duckdb")
    api_app.remember_data_dir(tmp_path)
    clear_equipment_repository()
    STORE.clear()
    routes = [*space_editor.routes(), *space_status.routes()]
    if with_master:
        # 설비 마스터 창구도 같은 앱 · 같은 탭(머리 없음 — 「-」)으로 — 그 탭 설비 편집본이 한
        # 벌이다.
        equipment_drafts.BOOK.clear()
        equipment_tables.clear()
        routes += [*equipment_drafts.ROUTES, *equipment_tables.ROUTES]
        return (
            ApiHeaders(
                Starlette(
                    routes=[RouteMount("/api/v1", routes=routes)],
                    middleware=[Middleware(RequestIdentityGate)],
                )
            ),
            database,
        )
    return ApiHeaders(Starlette(routes=[RouteMount("/api/v1", routes=routes)])), database


def _space_send(app: Any, path: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    answer = http(
        app,
        "POST",
        f"/api/v1{path}",
        body=json.dumps(body).encode(),
        headers={"content-type": "application/json"},
    )
    parsed: dict[str, Any] = json.loads(answer.body)
    return answer.status, parsed.get("data", parsed)


def _space_get(app: Any, path: str) -> dict[str, Any]:
    answer = http(app, "GET", f"/api/v1{path}")
    assert answer.status == 200, answer.body
    data: dict[str, Any] = json.loads(answer.body)["data"]
    return data


def test_the_space_save_takes_an_editor_result_even_where_the_rawdata_rule_would_not(
    tmp_path: Path, restore: Any
) -> None:
    """지금 `test_the_space_save_takes_an_editor_result_even_where_the_rawdata_rule_would_not` —
    숨은
    모듈(레이아웃표시 N)이 든 묶음을 다른 층으로 보낸 편집기 적용은 숨은 모듈 좌표가 비어 RawData
    규칙으로는 바둑판이 아니지만 편집기 결과(적용 뒤 모양)라 「배치 저장」 이 새 리비전을 쓴다."""
    from test_space_layout_edit import _master as floor_master

    from capa_simulation.api.space_draft import STORE

    module = {"Main 설비": "GRP-1", "Xsize": 10, "Ysize": 7}
    master = floor_master(
        {**module, "설비명": "G1-A", "X좌표": 50.0, "Y좌표": 37.0},
        {**module, "설비명": "G1-B", "X좌표": 60.0, "Y좌표": 37.0, "레이아웃표시": "N"},
        {**module, "설비명": "G1-C", "X좌표": 50.0, "Y좌표": 30.0},
        {**module, "설비명": "G1-D", "X좌표": 60.0, "Y좌표": 30.0},
    )
    app, database = _space_api(tmp_path, master)
    data = _space_get(app, "/space/floors/C1-1F/editor")["editor"]["data"]
    body = {
        "epoch": data["epoch"],
        "cells": [],
        "changes": [
            {"id": "G1-A", "placed": True, "x": 50, "y": 37, "w": 10, "h": 7, "moveTo": "C2 2F"},
            {"id": "G1-C", "placed": True, "x": 50, "y": 30, "w": 10, "h": 7, "moveTo": "C2 2F"},
            {"id": "G1-D", "placed": True, "x": 60, "y": 30, "w": 10, "h": 7, "moveTo": "C2 2F"},
        ],
        "ghosts": [],
        "canvas": None,
        "marks": None,
    }
    status, applied = _space_send(app, "/space/floors/C1-1F/apply", body)
    assert status == 200 and applied["accepted"] is True, applied
    status, saved = _space_send(app, "/space/draft/save", {"note": "DEMO", "savedBy": "DEMO"})
    assert status == 200 and saved["saved"] is True, saved

    repository = DuckDBEquipmentRepository(database)
    assert len(repository.list_revisions()) == 2
    rows = repository.load_snapshot(str(repository.latest_revision_id())).equipment
    rows = rows.set_index("설비명").loc[G1]
    assert set(rows["층"]) == {"2F"} and pd.isna(rows.loc["G1-B", "X좌표"])
    STORE.clear()


# --------------------------------------------------------------------------- 화면 오류 멈춤 판
def _failure_post(payload: dict[str, Any]) -> dict[str, Any]:
    from capa_simulation.api.app import api_app

    answer = http(
        api_app(),
        "POST",
        "/shell/screen-failure",
        body=json.dumps(payload).encode(),
        headers={"content-type": "application/json"},
    )
    assert answer.status == 200, answer.body
    data: dict[str, Any] = json.loads(answer.body)["data"]
    return data


def test_a_screen_failure_is_recorded_with_a_reference_and_the_stop_panel_words(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """지금 `test_every_stop_panel_stands_in_one_order` 의 한 화면 오류 판 — 참고 줄은 「참고 <참고
    번호 8자> · <UTC 분> UTC · <오류 종류>」, 참고 번호는 `page_failures` 기록(`AD-22` · 서버 로그와
    같은 번호)이고, 띠 · 주 단추 · 문의 줄 글은 지금 상수다. 화면 이름 · 주소는 껍데기 선언에서
    고른다. 통합인증이 꺼진 시험 서버는 접힌 진단이 누구에게나 선다(지금
    `developer_notes_visible`)."""
    import re

    from capa_simulation import page_failures
    from capa_simulation.components import page_failure_card, stop_panel
    from capa_simulation.settings import APP_CONTACT_EMAIL_ENV

    monkeypatch.setenv(APP_CONTACT_EMAIL_ENV, "demo@example.com")
    data = _failure_post(
        {
            "screen": "process_capa_detail",
            "kind": "TypeError",
            "message": "DEMO 값 없음\n둘째 줄",
            "frames": ["in DemoPart", "in DemoScreen"],
        }
    )

    found = re.fullmatch(
        r"참고 (?P<code>[0-9A-F]{8}) · \d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC · (?P<kind>\w+)",
        data["reference"],
    )
    assert found is not None, data["reference"]
    failure = page_failures.recent_failures()[-1]
    assert (
        (found["code"], found["kind"]) == (failure.ref, "TypeError") == (data["ref"], "TypeError")
    )
    assert (failure.page, failure.href) == ("공정 Capa 상세", "process_capa_detail")
    assert data["headline"] == page_failure_card.HEADLINE
    assert data["retry"] == stop_panel.RETRY_LABEL
    assert data["contact"] == {"prefix": stop_panel.CONTACT_PREFIX, "email": "demo@example.com"}
    fold = data["fold"]
    assert fold is not None and fold["label"] == "개발자용 진단"
    assert fold["body"].splitlines()[0] == data["reference"]
    assert "오류 · TypeError: DEMO 값 없음" in fold["body"] and "  in DemoPart" in fold["body"]
    assert fold["text"].startswith(page_failure_card.HEADLINE)


def test_the_stop_panel_folds_away_the_diagnostic_outside_the_developer_and_without_a_mail(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from capa_simulation.auth import request_context
    from capa_simulation.settings import APP_CONTACT_EMAIL_ENV

    monkeypatch.delenv(APP_CONTACT_EMAIL_ENV, raising=False)
    monkeypatch.setattr(request_context, "screen_allowed", lambda action: action != "diag.full")
    data = _failure_post({"screen": "모르는화면", "kind": "<b>X</b>", "message": "", "frames": "x"})

    assert data["fold"] is None and data["contact"] is None
    # 알려진 오류 이름 밖(꾸민 글)은 「Error」 로 접는다(D6).
    assert data["reference"].endswith(" · Error")


def test_screen_failures_keep_a_bounded_record_whatever_the_browser_sends() -> None:
    """D6 — 선언되지 않은 화면 id · 모르는 오류 종류는 고정 글(「모듈 화면」 · 「Error」)로 적어
    실패 쌍(알림 지문)이 끝없이 늘지 않고, 같은 탭이 짧은 사이에 거듭 보내면 상한 뒤로는 새로 적지
    않고 마지막 참고 번호로 판을 세운다."""
    from capa_simulation import page_failures
    from capa_simulation.api import stop_panel_view

    stop_panel_view._BY_TAB.clear()
    pairs_before = set(page_failures.failure_pairs())
    count_before = page_failures.failure_count()
    refs = [
        _failure_post({"screen": f"가짜화면{index:03d}" * 4, "kind": f"Fake{index}Error"})["ref"]
        for index in range(stop_panel_view.WINDOW_LIMIT + 5)
    ]
    added = set(page_failures.failure_pairs()) - pairs_before
    assert added <= {(stop_panel_view.UNDECLARED_SCREEN, "Error")}, added
    assert page_failures.failure_count() - count_before == stop_panel_view.WINDOW_LIMIT
    assert len(set(refs)) == stop_panel_view.WINDOW_LIMIT
    assert refs[-1] == refs[stop_panel_view.WINDOW_LIMIT - 1]
    recent = page_failures.recent_failures()[-1]
    assert (recent.page, recent.href, recent.kind) == ("모듈 화면", "", "Error")
    stop_panel_view._BY_TAB.clear()


def _floor_apply(app: Any, body: dict[str, Any]) -> dict[str, Any]:
    data = _space_get(app, "/space/floors/C1-1F/editor")["editor"]["data"]
    payload = {"epoch": data["epoch"], "cells": [], "changes": [], "ghosts": [], **body}
    status, applied = _space_send(app, "/space/floors/C1-1F/apply", payload)
    assert status == 200 and applied["accepted"] is True, applied
    return applied


def test_a_space_save_without_master_changes_makes_no_revision(
    tmp_path: Path, restore: Any
) -> None:
    """지금 `test_a_space_save_without_master_changes_makes_no_revision` — 호기 자리를 바꾸지 않고
    캔버스 · 도면 요소만 넓힌 배치를 저장하면 새 리비전 없이 층 값만 쓴다(「새 리비전 없이」)."""
    from test_space_layout_edit import _master as floor_master

    app, database = _space_api(tmp_path, floor_master())
    _floor_apply(
        app,
        {
            "canvas": {"width": 130, "height": 60},
            "marks": [{"id": "MK-1", "kind": "column", "x": 1, "y": 1, "w": 1.5, "h": 1.5}],
        },
    )
    status, saved = _space_send(app, "/space/draft/save", {"note": "", "savedBy": "DEMO"})
    assert status == 200 and saved["saved"] is True, saved
    assert "새 리비전 없이" in saved["message"], saved["message"]

    repository = DuckDBEquipmentRepository(database)
    assert len(repository.list_revisions()) == 1
    assert repository.load_floor_layout_canvases()[("C1", "1F")] == (130.0, 60.0)
    assert [mark.mark_id for mark in repository.load_floor_layout_marks("C1", "1F")] == ["MK-1"]


def test_a_layout_staged_on_a_fresh_draft_survives_its_first_seeding(
    tmp_path: Path, restore: Any
) -> None:
    """지금 `test_a_layout_staged_before_the_first_seeding_survives` — 편집본이 서기 전에 대기시킨
    층 값을 처음 세우기가 지우면 안 된다. 새 서버는 적용 요청이 편집본을 꺼내거나 세운 뒤 싣는다 —
    빈 편집본 책에서 첫 쓰기가 적용이어도 그 캔버스가 대기분으로 남는다."""
    from test_space_layout_edit import _master as floor_master

    from capa_simulation.api.space_draft import STORE

    app, _database = _space_api(tmp_path, floor_master())
    STORE.clear()
    _floor_apply(app, {"canvas": {"width": 130, "height": 60}, "marks": None})
    summary = _space_get(app, "/space/draft")
    assert summary["pending"] is True, summary
    assert any("캔버스" in part for part in summary["parts"]), summary["parts"]


def test_calculation_frames_leave_out_the_units_unscheduled_in_the_requested_scenario(
    tmp_path: Path, restore: Any
) -> None:
    """지금 `test_calculation_drafts_leave_out_the_units_unscheduled_in_this_scenario` — 함께 넣기를
    끄고 「운영 일정」 에 넣은 새 호기는 「셋업 실무」 에서 일정 없음이다(F4). 그 쌍(X-Capa-Eq)으로
    연 설비 마스터 편집본(39칸)에는 남고, 새 서버가 계산에 넘기는 사본
    (`available_equipment_view.calculation_frames` 가 부르는 `snapshot.calculation_frames`)에서는
    그 호기와 그 비가동이 빠진다. 공식 쌍에서는 계산 사본에도 든다."""
    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.routing import Route
    from test_equipment_shared_drafts import _seeded

    from capa_simulation.api import space_editor
    from capa_simulation.api.equipment_scenarios import EquipmentPairGate
    from capa_simulation.persistence.equipment_repository import EquipmentSaveRequest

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

    def calc(_request: Request) -> JSONResponse:
        opened = space_editor.open_session(str(database))
        assert opened.snapshot is not None
        _, frame, stops = opened.snapshot.calculation_frames()
        return JSONResponse(
            {
                "units": sorted(frame["설비명"]),
                "downtime": sorted(set(stops["설비명"])),
                "unscheduled": sorted(opened.snapshot.unscheduled_units),
            }
        )

    routes = [Route("/calc", calc), *equipment_drafts.ROUTES]
    gate = EquipmentPairGate(Starlette(routes=[Mount("/api/v1", app=Starlette(routes=routes))]))
    middle = Middleware(RequestIdentityGate)
    app = middle.cls(gate, *middle.args, **middle.kwargs)
    pair = {"x-capa-eq": f"{setup.equipment_scenario_id}:"}

    seen = json.loads(http(app, "GET", "/api/v1/calc", headers=pair).body)
    assert seen["unscheduled"] == ["EQ-NEW"]
    assert "EQ-NEW" not in seen["units"] and "EQ-NEW" not in seen["downtime"]
    opened = http(
        app,
        "POST",
        "/api/v1/equipment/drafts",
        headers={**pair, "content-type": "application/json", "x-capa-tab": "tabA"},
        body=b"",
    )
    assert opened.status == 200, opened.body
    assert "EQ-NEW" in json.loads(opened.body)["data"]["loader"]["names"]
    official = json.loads(http(app, "GET", "/api/v1/calc").body)
    assert "EQ-NEW" in official["units"] and official["unscheduled"] == []


def test_a_space_save_carries_the_enlarged_canvas_and_the_unit_placed_in_it_at_once(
    tmp_path: Path, restore: Any
) -> None:
    """지금 `test_rawdata_save_carries_the_canvas_space_enlarged` 의 Space 쪽 — 캔버스를 넓히고 그
    넓힌 자리(110)에 호기를 옮긴 적용은 「배치 저장」 한 번이 넓힌 캔버스 · 도면 요소와 호기 자리를
    함께 쓴다(저장된 캔버스 100 으로 검증하면 막힐 자리)."""
    from test_space_layout_edit import _master as floor_master

    app, database = _space_api(tmp_path, floor_master())
    _enlarge_and_place(app)
    status, saved = _space_send(app, "/space/draft/save", {"note": "", "savedBy": "DEMO"})
    assert status == 200 and saved["saved"] is True, saved
    assert "도면 요소" in saved["message"], saved["message"]

    repository = DuckDBEquipmentRepository(database)
    assert len(repository.list_revisions()) == 2
    assert repository.load_floor_layout_canvases()[("C1", "1F")] == (130.0, 60.0)
    master = repository.load_snapshot(str(repository.latest_revision_id())).equipment
    assert float(master.loc[master["설비명"].eq("EQ-01"), "X좌표"].iloc[0]) == 110.0


def _enlarge_and_place(app: Any, *, stack: bool = False) -> list[str]:
    """C1 1F 캔버스를 130×60 으로 넓히고 도면 요소 하나를 두며 EQ-01 을 넓힌 자리(110)로 옮긴다.
    `stack` 이면 편집기 호기 차례를 뒤집은 겹친 순서도 함께 적용하고 그 차례를 돌려준다."""
    data = _space_get(app, "/space/floors/C1-1F/editor")["editor"]["data"]
    unit = next(item for item in data["items"] if item["id"] == "EQ-01")
    order = [str(item["id"]) for item in data["items"]][::-1]
    extra = {"stack": {"units": order, "raised": []}} if stack else {}
    _floor_apply(
        app,
        {
            **extra,
            "canvas": {"width": 130, "height": 60},
            "marks": [{"id": "MK-1", "kind": "column", "x": 1, "y": 1, "w": 1.5, "h": 1.5}],
            "changes": [
                {
                    "id": "EQ-01",
                    "placed": True,
                    "x": 110,
                    "y": unit["y"],
                    "w": unit["w"],
                    "h": unit["h"],
                }
            ],
        },
    )
    return order


def _bare(app: Any, method: str, path: str, body: Any = None) -> tuple[int, dict[str, Any]]:
    """탭 머리 없는 요청(`_space_send` · `_space_get` 와 같은 탭 「-」)."""
    raw = b"" if body is None else json.dumps(body).encode("utf-8")
    answer = http(
        app, method, f"/api/v1{path}", headers={"content-type": "application/json"}, body=raw
    )
    parsed: dict[str, Any] = json.loads(answer.body)
    return answer.status, parsed.get("data", parsed) if answer.status == 200 else parsed


def _grid_value(data: dict[str, Any], row_id: str, column: str) -> Any:
    columns = [item["name"] for item in data["grid"]["columns"]]
    row = next(item for item in data["grid"]["rows"] if item["id"] == row_id)
    return row["values"][columns.index(column)]


def test_a_space_edit_made_first_shows_in_the_master_grid_of_the_same_tab(
    tmp_path: Path, restore: Any
) -> None:
    """지금 `test_an_edit_made_in_space_first_survives_when_rawdata_seeds_later` — Space 에서 먼저
    옮긴 호기 배치는 뒤에 설비 마스터 편집본을 열어도 버려지지 않고, 한 편집본이라 설비 마스터 표에
    그 옮긴 자리(X좌표 55)가 바뀐 칸으로 선다(R2 (가) — 지금 한 버퍼)."""
    from test_space_layout_edit import _master as floor_master

    app, _database = _space_api(tmp_path, floor_master(), with_master=True)
    data = _space_get(app, "/space/floors/C1-1F/editor")["editor"]["data"]
    unit = next(item for item in data["items"] if item["id"] == "EQ-01")
    _floor_apply(
        app,
        {
            "changes": [
                {
                    "id": "EQ-01",
                    "placed": True,
                    "x": 55,
                    "y": unit["y"],
                    "w": unit["w"],
                    "h": unit["h"],
                }
            ]
        },
    )
    status, opened = _bare(app, "POST", "/equipment/drafts")
    assert status == 200, opened
    status, loaded = _bare(
        app, "POST", f"/equipment/drafts/{opened['draft_id']}/load", {"ids": ["s:EQ-01"]}
    )
    assert status == 200, loaded
    assert float(str(_grid_value(loaded, "s:EQ-01", "X좌표")).replace(",", "")) == 55.0
    assert loaded["summary"]["cells"] >= 1, loaded["summary"]
    summary = _space_get(app, "/space/draft")
    assert summary["pending"] is True and summary["parts"] == ["호기 배치 1건"], summary


def test_a_master_save_carries_the_canvas_space_enlarged(tmp_path: Path, restore: Any) -> None:
    """지금 `test_rawdata_save_carries_the_canvas_space_enlarged` — 설비 마스터 「리비전 저장」 도
    같은 편집본의 층 대기분(넓힌 캔버스 · 도면 요소)과 그 넓힌 자리(110)의 호기를 한 번에 쓴다. 표
    판정은 넓힌 캔버스로 본다(저장된 캔버스 100 이면 막힐 자리). 「저장 전 변경」 다른 것 줄이 층
    배치를 「함께 저장됩니다」 로 말한다."""
    from test_space_layout_edit import _master as floor_master

    app, database = _space_api(tmp_path, floor_master(), with_master=True)
    order = _enlarge_and_place(app, stack=True)
    status, opened = _bare(app, "POST", "/equipment/drafts")
    assert status == 200, opened
    others = opened["changes"]["others"]
    assert others == "층 배치(층 캔버스·도면 요소·겹친 순서) — 함께 저장됩니다", others
    status, saved = _bare(
        app, "POST", f"/equipment/drafts/{opened['draft_id']}/save", {"note": "DEMO"}
    )
    assert status == 200 and saved["saved"] is True, saved
    assert "r2" in saved["message"] and "도면 요소" in saved["message"], saved["message"]
    assert "겹친 순서" in saved["message"], saved["message"]
    repository = DuckDBEquipmentRepository(database)
    assert len(repository.list_revisions()) == 2
    assert repository.load_floor_layout_canvases()[("C1", "1F")] == (130.0, 60.0)
    assert [mark.mark_id for mark in repository.load_floor_layout_marks("C1", "1F")] == ["MK-1"]
    snapshot = repository.load_snapshot(str(repository.latest_revision_id()))
    master = snapshot.equipment
    assert float(master.set_index("설비명")["X좌표"].astype(float)["EQ-01"]) == 110.0
    keys = snapshot.unit_keys
    assert repository.load_floor_layout_stack("C1", "1F").units == tuple(keys[n] for n in order)
    summary = _space_get(app, "/space/draft")
    assert summary["pending"] is False and summary["rebuilt"] is None, summary


def test_a_canvas_saved_without_a_revision_is_the_master_canvas_of_the_same_draft(
    tmp_path: Path, restore: Any
) -> None:
    """층 값만 쓴 Space 저장(새 리비전 없음 — 저장본 토큰 그대로라 설비 마스터 표 번호도 그대로)
    뒤에도 설비 마스터 표 판정은 넓힌(이제 저장된) 캔버스로 본다 — 그 자리(110)로 옮긴 호기가 캔버스
    밖 오류로 「리비전 저장」 을 막지 않는다."""
    from test_space_layout_edit import _master as floor_master

    app, database = _space_api(tmp_path, floor_master(), with_master=True)
    status, opened = _bare(app, "POST", "/equipment/drafts")
    assert status == 200, opened
    _floor_apply(app, {"canvas": {"width": 130, "height": 60}})
    status, saved = _space_send(app, "/space/draft/save", {"note": "", "savedBy": "DEMO"})
    assert status == 200 and saved["saved"] is True and "새 리비전 없이" in saved["message"], saved
    data = _space_get(app, "/space/floors/C1-1F/editor")["editor"]["data"]
    unit = next(item for item in data["items"] if item["id"] == "EQ-01")
    move = {"id": "EQ-01", "placed": True, "x": 110, "y": unit["y"], "w": unit["w"], "h": unit["h"]}
    _floor_apply(app, {"changes": [move]})
    status, again = _bare(app, "POST", "/equipment/drafts")
    assert status == 200 and again["draft_id"] == opened["draft_id"], again
    assert again["changes"]["counts"]["errors"] == 0, again["changes"]["errors"]
    status, done = _bare(
        app, "POST", f"/equipment/drafts/{again['draft_id']}/save", {"note": "DEMO"}
    )
    assert status == 200 and done["saved"] is True, done
    master = DuckDBEquipmentRepository(database)
    snapshot = master.load_snapshot(str(master.latest_revision_id()))
    assert float(snapshot.equipment.set_index("설비명")["X좌표"].astype(float)["EQ-01"]) == 110.0


def test_the_space_save_refuses_a_module_edit_left_in_the_master_grid(
    tmp_path: Path, restore: Any
) -> None:
    """지금 `test_the_space_save_refuses_a_rawdata_module_edit_left_in_the_draft` — Space 배치
    저장도 편집본 전체를 저장하므로 설비 마스터에서 모듈 하나만 옮긴 저장 안 한 편집(붙여넣기)이
    남아 있으면 같은 문구(모듈 묶음 바둑판)로 거부한다. 묶음째 옮기면 저장된다."""
    app, database = _space_api(tmp_path, group_saved(), with_master=True)
    status, draft = _bare(app, "POST", "/equipment/drafts")
    assert status == 200, draft
    path = f"/equipment/drafts/{draft['draft_id']}/import"

    def paste(text: str) -> None:
        status, review = _bare(
            app, "POST", f"{path}/preview", {"target": "설비 마스터", "text": text}
        )
        assert status == 200, review
        token = review["review"]["token"]
        status, applied = _bare(
            app, "POST", f"{path}/apply", {"target": "설비 마스터", "text": text, "token": token}
        )
        assert status == 200 and applied["applied"] is True, applied

    paste("설비명\tX좌표\nG1-A\t52\n")
    status, refused = _space_send(app, "/space/draft/save", {"note": "", "savedBy": "DEMO"})
    assert status == 200 and refused["saved"] is False, refused
    assert module_layout_message(["GRP-1"]) in refused["message"], refused["message"]
    repository = DuckDBEquipmentRepository(database)
    assert len(repository.list_revisions()) == 1

    shifted = "설비명\tX좌표\n" + "".join(
        f"{name}\t{x}\n" for name, x in zip(G1, (55, 65, 55, 65), strict=True)
    )
    paste(shifted)
    status, saved = _space_send(app, "/space/draft/save", {"note": "", "savedBy": "DEMO"})
    assert status == 200 and saved["saved"] is True, saved
    assert len(repository.list_revisions()) == 2


def test_the_table_view_words_in_the_new_screen_are_the_current_constants() -> None:
    """「표 보기 ▾」 단추 글 · 표지 · 잠김 풍선 · 선택지 상한(`frontend/src/ui/tableView.ts`)은 지금
    `table_view_controls` 상수 그대로다 — 한쪽만 바뀌면 여기서 드러난다."""
    from capa_simulation.components import table_view_controls as tvc
    from capa_simulation.settings import PROJECT_ROOT

    source = (Path(PROJECT_ROOT) / "frontend/src/ui/tableView.ts").read_text(encoding="utf-8")
    assert f"label: '{tvc.VIEW_LABEL}'" in source
    assert f"mark: '{tvc.VIEW_FILTERED_MARK}'" in source
    assert f"'{tvc.FILTERED_NOTICE}'" in source
    assert f"maxOptions: {tvc.MAX_FILTER_OPTIONS}," in source
    assert "icon: 'view_column'" in source and tvc.VIEW_ICON == ":material/view_column:"
    assert (
        "filteredIcon: 'filter_alt'" in source and tvc.VIEW_FILTERED_ICON == ":material/filter_alt:"
    )
