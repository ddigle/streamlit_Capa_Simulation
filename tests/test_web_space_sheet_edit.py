# Purpose: Space 「호기 정보」 창 칸 고치기가 지금 화면과 같은지 서버 창구로 본다.

"""새 서버 Space 층 배치 편집기의 「호기 정보」 창 칸 고치기(12-05 아침 답 SP3 (가)).

지금 화면 시험(`test_space_layout_editor_page` 의 「호기 정보」 창 칸 고치기 절)이 세우는 장면을
같은 합성 저장소 두 벌 — 지금 화면(AppTest) 벌 · 새 서버 벌 — 로 세워 글 · 판정 · 저장 상자 머리 ·
저장 결과를 견준다.

- 칸만 고친 적용도 편집본에 들고 「배치 저장」 이 켜진다 — 상자 머리 「호기 정보 칸 n건」, 그 칸은
  「설비 마스터 다른 편집」 으로 다시 세지 않는다. 한 번 저장이 그 칸을 쓴다.
- 모듈 한 줄의 같이 바뀌는 칸은 숨은 모듈(레이아웃표시 N)까지 따라간다(「묶음 형제 n줄도 함께」).
- 막힌 칸은 적용 전체를 받지 않는다 — `FL-04` 없이 `EQ-25` 와 막힌 칸 판정(`sheetRefused`)만,
  편집기는 같은 epoch 로 막힌 칸을 짚는다.
- 칸 「확인만」(`sheet-check`)은 판정을 돌려주고 새로 막힌 칸만 알린다 — 같은 마운트의 다시 보낸 ·
  앞 seq 는 다시 판정하지 않고, `base` 뒤 판정만 「이미 알린 칸」 으로 쓴다.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from alert_marks import events, successes
from space_editor_js import install_fake_editor
from streamlit.testing.v1 import AppTest
from test_equipment_availability import _equipment
from test_equipment_pages import PROJECT_ROOT
from test_space_layout_editor_page import (
    FAKE_APPLY_KEY,
    _cell_apply,
    _open_editor,
    _save_row,
)
from test_web_space_overlay import Api

from capa_simulation.api.space_draft import STORE, plain_text
from capa_simulation.components.equipment_data_workspace import BUFFER_KEY
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository

# 지금 화면 벌이 도는 화면(`_open_editor` 가 이 화면을 AppTest 로 연다).
PAGE = PROJECT_ROOT / "app_pages" / "space_status.py"
FLOOR = "C1-1F"
HEAD = "저장 안 한 배치 변경"


@pytest.fixture(autouse=True)
def _fresh(tmp_path: Path) -> Any:
    from capa_simulation.api import app

    STORE.clear()
    clear_equipment_repository()
    before = app._SERVED["data_dir"]
    app.remember_data_dir(tmp_path)
    yield
    app._SERVED["data_dir"] = before
    STORE.clear()
    clear_equipment_repository()


@pytest.fixture
def editor_calls(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    return install_fake_editor(monkeypatch, FAKE_APPLY_KEY)


def _pair(tmp_path: Path, equipment: pd.DataFrame | None = None) -> tuple[AppTest, Path, Api]:
    """지금 화면 벌(배치 편집을 켠 C1 1F) · 새 서버 벌(같은 저장본을 복사한 DB)."""
    page_dir, api_dir = tmp_path / "page", tmp_path / "api"
    page_dir.mkdir()
    api_dir.mkdir()
    app, database = _open_editor(page_dir, equipment)
    copied = api_dir / database.name
    shutil.copy(database, copied)
    return app, database, Api(copied)


def _head_parts(app: AppTest) -> list[str] | None:
    """지금 화면 저장 상자 머리 「**…저장 안 한 배치 변경** — a · b」 의 건수 조각."""
    head = [item.value for item in app.markdown if HEAD in item.value]
    if not head:
        return None
    return head[0].split(" — ", 1)[1].split(" · ")


def _cells(*cells: tuple[str, str, str]) -> list[dict[str, str]]:
    return [{"id": unit, "col": column, "text": text} for unit, column, text in cells]


def _check(
    api: Api,
    seq: int,
    *cells: tuple[str, str, str],
    base: int = 0,
    mount: str | None = None,
    epoch: str | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "epoch": epoch if epoch is not None else api.editor(FLOOR)["epoch"],
        "seq": seq,
        "base": base,
        "cells": _cells(*cells),
    }
    if mount is not None:
        body["mount"] = mount
    status, answer = api.post(f"/space/floors/{FLOOR}/sheet-check", body)
    assert status == 200, answer
    return answer


def _saved_cell(database: Path, unit: str, column: str) -> object:
    repository = DuckDBEquipmentRepository(database)
    saved = repository.load_snapshot(str(repository.latest_revision_id()))
    return saved.equipment.set_index("설비명").loc[unit, column]


def test_a_cells_only_apply_lights_the_save_and_one_save_writes_the_cell(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """칸만 고친 적용 → 지금 화면과 같은 성공 글 · 새 epoch · 상자 머리 「호기 정보 칸 1건」(「다른
    편집」 없음) · 「배치 저장」 켜짐 → 한 번 저장이 그 칸을 쓰고 창 칸 표지를 걷는다."""
    app, page_db, api = _pair(tmp_path)
    _cell_apply(app, editor_calls, ("EQ-01", "반입상태", "확정"))
    (page_flash,) = [item.value for item in successes(app) if "편집본에 적용했습니다" in item.value]
    page_parts = _head_parts(app)
    assert page_parts == ["호기 정보 칸 1건"] and _save_row(app) == {"save_locked": False}

    before = api.editor(FLOOR)["epoch"]
    answer = api.apply(FLOOR, cells=_cells(("EQ-01", "반입상태", "확정")))

    assert answer["accepted"] is True, answer
    assert answer["message"] == plain_text(page_flash)
    assert answer["message"].startswith("C1 1F 「호기 정보」 칸 1개를 편집본에 적용했습니다.")
    assert api.editor(FLOOR)["epoch"] != before
    summary = api.get("/space/draft")
    assert summary["pending"] is True and summary["parts"] == page_parts
    assert summary["saveDisabled"] is False and summary["fabOnly"] is False

    app.button(key="space_layout_save").click().run()
    assert not app.exception, [item.message for item in app.exception]
    _, saved = api.post("/space/draft/save", {"note": ""})

    assert saved["saved"] is True, saved
    assert _saved_cell(page_db, "EQ-01", "반입상태") == "확정"
    assert _saved_cell(api.database, "EQ-01", "반입상태") == "확정"
    assert api.get("/space/draft")["pending"] is False
    held = [draft for draft in STORE._by_key.values() if draft.sheet_cells]
    assert not held


def test_a_window_cell_on_a_module_follows_its_siblings_on_apply(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """모듈 한 줄의 같이 바뀌는 칸(투자구분)을 고치면 숨은 모듈(레이아웃표시 N)까지 따라간다 —
    「묶음 형제 2줄도 함께」, 상자 머리는 따라간 칸까지 센다. 저장본에도 셋 모두 쓰이고 숨은 모듈은
    N 그대로다."""
    fleet = _equipment()
    module = fleet.iloc[[0, 0, 0]].copy()
    module["설비명"] = ["M-A", "M-B", "M-C"]
    module["Main 설비"] = "M"
    module["X좌표"], module["Y좌표"] = [50, 56, 50], [30, 30, 33.5]
    module["Xsize"], module["Ysize"] = 6, 3.5
    module["레이아웃표시"] = ["Y", "Y", "N"]
    app, _, api = _pair(tmp_path, pd.concat([fleet, module], ignore_index=True))
    _cell_apply(app, editor_calls, ("M-A", "투자구분", "개발"))
    buffer = app.session_state[BUFFER_KEY][1].set_index("설비명")
    assert list(buffer.loc[["M-A", "M-B", "M-C"], "투자구분"]) == ["개발"] * 3
    (page_flash,) = [item.value for item in successes(app) if "묶음 형제" in item.value]

    answer = api.apply(FLOOR, cells=_cells(("M-A", "투자구분", "개발")))

    assert answer["accepted"] is True, answer
    assert answer["message"] == plain_text(page_flash)
    assert (
        "「호기 정보」 칸 1개를 편집본에 적용했습니다. 묶음 형제 2줄도 함께 바뀝니다."
        in (answer["message"])
    )
    assert api.get("/space/draft")["parts"] == _head_parts(app) == ["호기 정보 칸 3건"]
    _, saved = api.post("/space/draft/save", {"note": ""})
    assert saved["saved"] is True, saved
    repository = DuckDBEquipmentRepository(api.database)
    stored = repository.load_snapshot(str(repository.latest_revision_id())).equipment
    stored = stored.set_index("설비명")
    assert list(stored.loc[["M-A", "M-B", "M-C"], "투자구분"]) == ["개발"] * 3
    assert stored.loc["M-C", "레이아웃표시"] == "N"


def test_a_blocked_cell_refuses_the_apply_into_the_alarm_and_marks_the_cell(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """반입일정을 물류일정보다 앞으로 넣은 적용은 받지 않는다 — 적용 거부 글(`FL-04`) 없이 지금
    화면과 같은 `EQ-25` 와 막힌 칸 판정(`sheetRefused`)만. 편집기는 같은 epoch 로 그 판정을 싣고
    편집본 · 상자는 그대로다."""
    app, _, api = _pair(tmp_path)
    _cell_apply(app, editor_calls, ("EQ-01", "반입일정", "2026-08-01"))
    (page_event,) = events(app, "EQ-25")
    page_refused = editor_calls[-1]["sheetRefused"]

    before = api.editor(FLOOR)["epoch"]
    answer = api.apply(FLOOR, cells=_cells(("EQ-01", "반입일정", "2026-08-01")))

    assert answer["accepted"] is False and answer["message"] == "" and answer["draft"] is None
    refused = answer["sheetRefused"]
    assert refused["epoch"] == before and refused["nonce"]
    assert refused["blocked"] == page_refused["blocked"]
    assert [(item["id"], item["col"], item["rule"]) for item in refused["blocked"]] == [
        ("EQ-01", "반입일정", "schedule_order")
    ]
    (note,) = answer["alerts"]
    assert note["code"] == "EQ-25" and note["kind"] == "event"
    for name in ("short", "full", "cause", "detail", "level"):
        assert note[name] == page_event[name], name
    assert note["short"].startswith("EQ-01 반입일정 2026-08-01 — ")
    data = api.editor(FLOOR)
    assert data["epoch"] == before
    assert data["sheetRefused"] == refused
    assert api.get("/space/draft")["pending"] is False


def test_each_window_check_is_judged_and_new_blocks_alarm(tmp_path: Path) -> None:
    """칸 「확인만」 마다 판정이 돌아(편집본은 그대로) 답 · 다음 편집기 data `sheetVerdict`(같은
    seq)로 막힌 칸을 짚고, **새로** 막힌 칸만 `EQ-25` 로 낸다. 같은 칸 · 같은 글이 다시 막히면 다시
    알리지 않고, 물류를 함께 미뤄 마지막 상태가 맞으면 풀린다."""
    _, _, api = _pair(tmp_path)
    blocked = ("EQ-01", "반입일정", "2026-08-01")

    first = _check(api, 1, blocked)

    verdict = first["verdict"]
    assert verdict["seq"] == 1 and verdict["epoch"] == api.editor(FLOOR)["epoch"]
    assert [(item["id"], item["col"]) for item in verdict["blocked"]] == [("EQ-01", "반입일정")]
    (note,) = first["alerts"]
    assert note["code"] == "EQ-25" and note["cause"] == "「호기 정보」 칸 확정"
    assert note["short"].startswith("EQ-01 반입일정 2026-08-01 — ")
    assert api.editor(FLOOR)["sheetVerdict"] == verdict
    assert api.get("/space/draft")["pending"] is False

    second = _check(api, 2, blocked, ("EQ-01", "투자구분", "개발"))
    assert second["verdict"]["seq"] == 2 and not second["alerts"]

    third = _check(
        api,
        3,
        ("EQ-01", "제진대일정", "2026-07-25"),
        ("EQ-01", "물류일정", "2026-07-30"),
        ("EQ-01", "반입일정", "2026-08-01"),
    )
    assert third["verdict"]["blocked"] == [] and not third["alerts"]


def test_a_check_after_the_window_emptied_alarms_the_same_blocked_cell_again(
    tmp_path: Path,
) -> None:
    """칸이 0개가 된 자리(`base`)보다 뒤의 판정만 「이미 알린 칸」 이다 — 비운 뒤 같은 막힌 값을
    다시 치면 다시 알리고, 잇달아 친 확인(같은 base)은 두 번 알리지 않는다."""
    _, _, api = _pair(tmp_path)
    blocked = ("EQ-01", "반입일정", "2026-08-01")
    fine = ("EQ-01", "투자구분", "개발")

    assert len(_check(api, 1, blocked)["alerts"]) == 1
    assert not _check(api, 2, blocked, fine)["alerts"]
    again = _check(api, 4, blocked, base=3)
    assert len(again["alerts"]) == 1 and again["verdict"]["seq"] == 4
    assert not _check(api, 5, blocked, fine, base=3)["alerts"]


def test_a_resent_or_older_check_from_the_same_mount_is_dropped_by_seq(tmp_path: Path) -> None:
    """같은 마운트에서 이미 받은 seq(다시 보냄)와 앞 seq(늦게 온 옛 요청)는 다시 판정 · 알리지 않고
    쥔 판정을 돌려준다. 다시 선 편집기(새 마운트)는 seq 가 작아도 받고 앞 마운트 판정을 「이미 알린
    칸」 으로 쓰지 않는다. 옛 epoch 요청은 버린다(판정 None)."""
    _, _, api = _pair(tmp_path)
    blocked = ("EQ-01", "반입일정", "2026-08-01")
    fine = ("EQ-01", "투자구분", "개발")

    first = _check(api, 3, blocked, mount="m1")
    assert len(first["alerts"]) == 1
    verdict = first["verdict"]
    assert verdict["mount"] == "m1" and verdict["seq"] == 3

    for seq in (3, 2):
        resent = _check(api, seq, fine, mount="m1")
        assert resent["verdict"] == verdict and not resent["alerts"]

    again = _check(api, 2, blocked, mount="m2")
    assert len(again["alerts"]) == 1
    assert again["verdict"]["mount"] == "m2" and again["verdict"]["seq"] == 2
    later = _check(api, 4, fine, mount="m2")
    assert later["verdict"]["seq"] == 4 and later["verdict"]["blocked"] == []
    assert not later["alerts"]

    old = _check(api, 9, blocked, mount="m2", epoch="old")
    assert old == {"verdict": None, "alerts": []}
    bad = _check(api, 10, ("NO-SUCH", "투자구분", "개발"), mount="m2")
    assert bad["verdict"] == later["verdict"] and not bad["alerts"]


def test_a_check_after_an_apply_is_dropped_by_the_new_epoch(
    tmp_path: Path,
) -> None:
    """그린 편집본 세대 뒤에 적용이 들어오면(편집기가 새 epoch 로 다시 선다) 옛 epoch 의 확인은
    판정하지 않는다 — 판정 · 알림 없음(지금 화면 「다른 편집본 세대의 확인은 버림」)."""
    _, _, api = _pair(tmp_path)
    drawn = api.editor(FLOOR)["epoch"]
    assert api.apply(FLOOR, cells=_cells(("EQ-01", "투자구분", "개발")))["accepted"] is True

    answer = _check(api, 1, ("EQ-01", "반입일정", "2026-08-01"), epoch=drawn)

    assert answer == {"verdict": None, "alerts": []}
    assert api.editor(FLOOR).get("sheetVerdict") is None


def test_a_cell_and_a_rename_in_one_apply_count_once_each_in_the_save_box(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """한 적용에 창 칸(옛 이름)과 그 호기의 이름 바꿈이 함께 오면 상자는 「이름 바꿈 1건」 · 「호기
    정보 칸 1건」 으로 따로 세고 「다른 편집」 으로 다시 세지 않는다. 알림 글도 지금 화면과 같다."""
    app, _, api = _pair(tmp_path)
    values = {
        "renames": [{"kind": "unit", "from": "EQ-01", "to": "EQ-01X"}],
        "cells": _cells(("EQ-01", "반입상태", "확정")),
    }
    app.session_state[FAKE_APPLY_KEY] = {
        "epoch": editor_calls[-1]["epoch"],
        "changes": [],
        **values,
    }
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    (page_flash,) = [item.value for item in successes(app) if "편집본에 적용했습니다" in item.value]

    answer = api.apply(FLOOR, **values)

    assert answer["accepted"] is True, answer
    assert answer["message"] == plain_text(page_flash)
    parts = api.get("/space/draft")["parts"]
    assert parts == _head_parts(app)
    assert "이름 바꿈 1건" in parts and "호기 정보 칸 1건" in parts
    assert not any("다른 편집" in part for part in parts)


def _apply_held(
    api: Api, held: tuple[str, int] | None, *cells: tuple[str, str, str]
) -> dict[str, Any]:
    """적용 — `held` 는 화면이 그 답을 기다리며 알림을 붙든 칸 확인(마운트, seq)이다(`heldSeq` ·
    `heldMount`)."""
    body: dict[str, Any] = {
        "epoch": api.editor(FLOOR)["epoch"],
        "cells": _cells(*cells),
        "changes": [],
        "ghosts": [],
        "renames": [],
        "canvas": None,
        "marks": None,
        "groupLabels": [],
        "stack": None,
    }
    query = f"?heldSeq={held[1]}&heldMount={held[0]}" if held is not None else ""
    status, answer = api.post(f"/space/floors/{FLOOR}/apply{query}", body)
    assert status == 200, answer
    return answer


def test_an_apply_that_waited_on_a_check_alarms_the_blocked_cell_as_the_apply_press(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """판정이 닿기 전에 누른 「적용」 — 화면이 확인 답을 기다리며 그 알림을 붙들고(`held`) 적용을
    보내면, 막힌 칸 거부가 그 확인이 처음 알린 칸을 지금 화면 거부와 같은 `EQ-25`(계기 「「적용」
    누름」)로 싣는다 (지금 화면은 한 회차에 합쳐 확인 트리거가 사라지고 적용 거부가 알림 — 두 앱
    장면 w11-sp3 after-refused). 붙들지 않은 적용(확인 답이 먼저 섬)은 이미 알린 칸을 다시 알리지
    않는다. 앞 확인이 알린 칸은 붙든 확인이 아니라 다시 싣지 않는다."""
    app, _, api = _pair(tmp_path)
    blocked = ("EQ-01", "반입일정", "2026-08-01")
    _cell_apply(app, editor_calls, blocked)
    (page_event,) = events(app, "EQ-25")
    assert page_event["cause"] == "「적용」 누름"

    first = _check(api, 1, blocked, mount="m1")
    assert [note["cause"] for note in first["alerts"]] == ["「호기 정보」 칸 확정"]
    answer = _apply_held(api, ("m1", 1), blocked)

    assert answer["accepted"] is False and answer["sheetRefused"]["blocked"]
    (note,) = answer["alerts"]
    for name in ("code", "short", "full", "cause", "detail", "level"):
        assert note[name] == page_event[name], name

    # 붙들지 않은 적용 — 확인이 이미 알린 칸이라 거부는 알리지 않는다(앞 차례 그대로).
    assert not _apply_held(api, None, blocked)["alerts"]
    # 다른 seq 를 붙든 적용(그 확인이 알린 칸이 아님) — 다시 싣지 않는다.
    assert not _check(api, 2, blocked, ("EQ-01", "투자구분", "개발"), mount="m1")["alerts"]
    assert not _apply_held(api, ("m1", 2), blocked)["alerts"]


def test_a_late_check_from_before_a_refused_apply_does_not_alarm_the_cell_again(
    tmp_path: Path,
) -> None:
    """서버만 보아도 — 막힌 칸 적용 거부가 알린 칸은 그 거부 앞에 보냈으나 늦게 닿은 확인(같은 epoch
    · 마운트, 거부가 기억한 seq 뒤 · 칸을 비운 자리 `base` 앞)이 다시 알리지 않는다(지금 화면은
    브라우저가 「적용」 때의 seq 까지 확인 기다림을 걷음). 칸을 비운 뒤(거부 뒤 base) 다시 친 같은
    막힌 값은 다시 알린다."""
    _, _, api = _pair(tmp_path)
    blocked = ("EQ-01", "반입일정", "2026-08-01")
    fine = ("EQ-01", "투자구분", "개발")

    assert not _check(api, 1, fine, mount="m1")["alerts"]
    refused = _apply_held(api, None, fine, blocked)
    assert [note["cause"] for note in refused["alerts"]] == ["「적용」 누름"]

    late = _check(api, 2, fine, blocked, mount="m1")
    assert late["verdict"]["blocked"] and not late["alerts"]
    again = _check(api, 4, blocked, base=3, mount="m1")
    assert [note["cause"] for note in again["alerts"]] == ["「호기 정보」 칸 확정"]
