# Purpose: 새 서버 시나리오 관리 · 사이드바 조건 팝업 창구의 읽기 · 쓰기 · 거절을 끝-끝으로 지킨다.

"""새 서버 시나리오 관리 창구(`api.scenario_mgmt` · `api.equipment_scenarios` ·
`api.condition_popups`).

- 창구는 빈 저장소에서 첫 계산 요청이 내장 시드를 공식버전으로 세운 뒤 끝까지 부른다(Static Capa
  창구 시험과 같은 바탕). 표 줄 · 글이 지금 앱과 같은지는 지문 대조(`scripts/fp_registry.json` 의
  `scenario_management` 덩이)가 합성 표본으로 견주고, 이 시험은 창구의 흐름(읽기 · 쓰기 ·
  거절)을 본다.
- 쓰기는 지금 저장소 함수를 부르므로 쓴 뒤 저장소를 직접 읽어 같은 결과인지 본다(지금 앱이 읽는
  자리).
- 공식 지정의 계산 검사 거절은 판정 함수를 거절로 바꿔 「쓰지 않고 그 글을 돌려준다」 를 본다.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, scenario_mgmt
from capa_simulation.api.host import create_host

PROJECT_ROOT = Path(__file__).resolve().parents[1]
VIEW = "/api/v1/views/scenario-management"


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("smgdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _get(app: Any, target: str) -> tuple[int, dict[str, Any]]:
    response = http(app, "GET", target)
    return response.status, json.loads(response.body)


def _load(app: Any, revision_id: str, tab: str) -> None:
    """그 탭이 리비전을 불러온다(화면 「불러오기」 의 확인 창구) — 복제는 올라와 있는 리비전을
    불러온 기록이 있는 탭만 선다."""
    response = http(
        app,
        "GET",
        f"/api/v1/scenario-mgmt/activation?revision={revision_id}",
        headers={"x-capa-tab": tab},
    )
    assert response.status == 200, response.body


def _post(
    app: Any,
    target: str,
    payload: dict[str, Any],
    key: str | None = None,
    tab: str | None = None,
) -> tuple[int, dict[str, Any]]:
    """쓰기 창구 — 사용자가 고칠 수 있는 거절은 200 + `data.refused` 다. 시험이 읽기 쉽게 그 거절을
    (상태, 봉투 꼴 `{error, message}`)로 펴서 돌려준다(꼴이 틀린 요청의 4xx 는 그대로). `key` 는
    요청 열쇠(`Idempotency-Key` — 화면은 누름마다 새로 싣는다), `tab` 은 브라우저 탭 머리."""
    headers = {"content-type": "application/json"}
    if key is not None:
        headers["idempotency-key"] = key
    if tab is not None:
        headers["x-capa-tab"] = tab
    response = http(app, "POST", target, headers=headers, body=json.dumps(payload).encode("utf-8"))
    body = json.loads(response.body)
    refused = (body.get("data") or {}).get("refused") if response.status == 200 else None
    if refused:
        assert response.status == 200, "고칠 수 있는 거절은 콘솔 오류가 남지 않게 200"
        return int(refused["status"]), {"error": refused["code"], "message": refused["message"]}
    return response.status, body


def _repository() -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    return get_scenario_repository(str(settings.DUCKDB_PATH.resolve()))


def test_the_view_serves_the_registry_blocks_and_grade_slots(host: Any) -> None:
    status, body = _get(host, VIEW)
    assert status == 200
    data = body["data"]
    blocks = data["blocks"]
    assert blocks["scenario_management/title"] == {"items": ["시나리오 관리"]}
    alerts = blocks["scenario_management/alerts"]["items"]
    assert [note["code"] for note in alerts] == ["SC-01"]
    assert alerts[0]["active"] is False  # 시드가 공식버전을 세웠다 — 해소 표지
    listed = blocks["scenario_management/list"]
    assert [column["name"] for column in listed["columns"]] == [
        "name",
        "latest",
        "official",
        "updated",
    ]
    assert len(listed["rows"]) == len(listed["ids"]) >= 1
    # 첫 진입은 올라와 있는 시나리오를 연다 — 오른쪽 칸이 빈 채 서지 않는다.
    loaded = data["loaded"]
    assert listed["open"] == loaded["scenario_id"]
    revisions = blocks["scenario_management/revisions"]
    assert revisions["owner"] == loaded["scenario_id"]
    assert revisions["picked"] == loaded["revision_id"]
    status_cell = revisions["rows"][revisions["ids"].index(loaded["revision_id"])][2]
    assert "올라와 있음" in status_cell["text"]
    ui = data["ui"]
    assert ui["modes"][:1] == ["목록 관리"]
    assert "상세" in ui["sides"] and "점검" in ui["sides"]
    assert {"list_edit", "official", "archive", "delete", "create"} <= set(ui["can"])


def test_screen_texts_come_from_the_current_screen_source() -> None:
    """상수가 없는 단추 글은 지금 조각 원문에 그대로 있어야 한다(두 벌의 그물)."""
    sources = "".join(
        (PROJECT_ROOT / "src" / "capa_simulation" / "components" / name).read_text(encoding="utf-8")
        for name in (
            "scenario_management.py",
            "scenario_input_check.py",
            "scenario_year_shift.py",
            "scenario_transform.py",
        )
    )
    texts = scenario_mgmt.screen_texts()
    for name in (
        "load",
        "official",
        "archive",
        "archive_run",
        "official_title",
        "official_submit",
        "official_confirm",
        "official_spinner",
        "clone_submit",
        "clone_spinner",
        "shift_before",
        "shift_after",
        "shift_compare",
        "derived_submit",
        "derived_name",
        "derived_note",
        "check_spinner",
    ):
        assert texts[name] in sources, name


def test_a_draft_is_reconciled_and_saved_through_the_repository(host: Any) -> None:
    _status, body = _get(host, VIEW)
    listed = body["data"]["blocks"]["scenario_management/list"]
    first = listed["ids"][0]
    name = listed["rows"][0][0]["text"]
    draft = {"scenarios": {first: {"seen": name, "text": f"  {name} · 고침  "}}}
    status, preview = _post(host, "/api/v1/scenario-mgmt/list", {"draft": draft})
    assert status == 200
    data = preview["data"]
    assert data["changes"]["counts"]["scenario"] == 1
    assert data["pending"] == 1
    marks = data["blocks"]["scenario_management/list"]["marks"]
    assert marks[0]["saved"] == name
    assert data["draft"]["scenarios"][first]["text"] == f"{name} · 고침"
    status, saved = _post(host, "/api/v1/scenario-mgmt/list/save", {"draft": data["draft"]})
    assert status == 200 and saved["data"]["saved"] is True
    assert saved["data"]["notices"][0]["kind"] == "success"
    assert "시나리오명 1건" in saved["data"]["notices"][0]["text"]
    stored = {item.scenario_id: item.scenario_name for item in _repository().list_scenarios()}
    assert stored[first] == f"{name} · 고침"
    # 남이 먼저 바꾼 이름(본 이름이 다름)은 거부하고 쓰지 않는다.
    stale = {"scenarios": {first: {"seen": name, "text": "다른 이름"}}}
    status, refused = _post(host, "/api/v1/scenario-mgmt/list/save", {"draft": stale})
    assert status == 200 and refused["data"]["saved"] is False
    assert refused["data"]["notices"][0]["kind"] == "error"
    stored = {item.scenario_id: item.scenario_name for item in _repository().list_scenarios()}
    assert stored[first] == f"{name} · 고침"


def test_official_preview_and_a_refused_calculation_writes_nothing(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.components import capacity_gate

    _status, body = _get(host, VIEW)
    loaded = body["data"]["loaded"]
    status, preview = _get(
        host,
        f"/api/v1/scenario-mgmt/official/preview?scenario={loaded['scenario_id']}"
        f"&revision={loaded['revision_id']}",
    )
    assert status == 200
    view = preview["data"]
    assert view["same"] is True  # 시드의 공식 리비전 그대로
    assert view["current"]["head"] == f"v{view['expected_latest_release_no']}"
    assert view["next"]["head"] == f"v{view['expected_latest_release_no'] + 1}"
    before = len(_repository().list_official_releases())

    def refuse(*_args: Any, **_kwargs: Any) -> Any:
        return capacity_gate.GateVerdict(False, "이 리비전은 Capa 계산이 실패해 막힘(시험)")

    monkeypatch.setattr(capacity_gate, "official_publish_verdict", refuse)
    status, refused = _post(
        host,
        "/api/v1/scenario-mgmt/official",
        {
            "scenario_id": loaded["scenario_id"],
            "revision_id": loaded["revision_id"],
            "release_name": "시험 공식안",
            "note": "",
            "expected_latest_release_no": view["expected_latest_release_no"],
        },
    )
    assert status == 409 and refused["error"] == "calculation_refused"
    assert "막힘(시험)" in refused["message"]
    assert len(_repository().list_official_releases()) == before


def test_official_publish_checks_the_seen_number_then_writes(host: Any) -> None:
    _status, body = _get(host, VIEW)
    loaded = body["data"]["loaded"]
    latest = _repository().latest_official_release()
    payload = {
        "scenario_id": loaded["scenario_id"],
        "revision_id": loaded["revision_id"],
        "release_name": "시험 공식안",
        "note": "끝-끝 시험",
        "expected_latest_release_no": latest.release_no + 5,
    }
    status, moved = _post(host, "/api/v1/scenario-mgmt/official", payload)
    assert status == 409 and moved["error"] == "official_moved"
    status, missing = _post(
        host, "/api/v1/scenario-mgmt/official", {**payload, "expected_latest_release_no": None}
    )
    assert status == 422 and missing["error"] == "seen_missing"
    payload["expected_latest_release_no"] = latest.release_no
    status, done = _post(host, "/api/v1/scenario-mgmt/official", payload)
    assert status == 200, done
    assert done["data"]["release_no"] == latest.release_no + 1
    assert done["data"]["notices"][0]["text"].startswith(f"공식 v{latest.release_no + 1} · ")
    assert _repository().latest_official_release().release_name == "시험 공식안"
    _status, history = _get(host, "/api/v1/scenario-mgmt/history")
    rows = history["data"]["blocks"]["scenario_management/history"]["rows"]
    assert rows[0][0]["text"] == f"v{latest.release_no + 1}"


def test_clone_shift_archive_restore_and_delete(host: Any) -> None:
    _status, body = _get(host, VIEW)
    loaded = body["data"]["loaded"]
    source = f"?source=revision:{loaded['revision_id']}"
    status, empty = _post(host, f"/api/v1/scenario-mgmt/clone{source}", {"scenario_name": ""})
    assert status == 422 and empty["error"] == "missing_fields"
    assert empty["message"].startswith("필수 칸이 비어 있습니다: 시나리오명")
    fields = {
        "scenario_name": "시험 복제본",
        "source_code": "DEMO-TEST-01",
        "source_name": "시험 원천",
        "revision_name": "초기 리비전",
        "note": "",
    }
    _load(host, loaded["revision_id"], "shifttab")
    status, cloned = _post(host, f"/api/v1/scenario-mgmt/clone{source}", fields, tab="shifttab")
    assert status == 200, cloned
    clone_id = cloned["data"]["scenario_id"]
    assert cloned["data"]["notices"][0]["text"] == "시험 복제본을 저장했습니다."
    assert clone_id in {item.scenario_id for item in _repository().list_scenarios()}
    # 같은 이름의 다른 본문은 새 쓰기라 저장소의 이름 유일이 받는다.
    other = {**fields, "revision_name": "다른 초기 리비전"}
    _load(host, loaded["revision_id"], "shifttab")
    status, again = _post(host, f"/api/v1/scenario-mgmt/clone{source}", other, tab="shifttab")
    assert status == 409 and again["error"] == "create_refused"
    # 새 시나리오의 초기 리비전을 불러올 수 있다(막힘 없음 · 프리셋 조회기간).
    status, activation = _get(
        host,
        f"/api/v1/scenario-mgmt/activation?scenario={clone_id}"
        f"&revision={cloned['data']['revision_id']}",
    )
    assert status == 200 and len(activation["data"]["period"]) == 2
    assert activation["data"]["notices"][0]["text"].endswith("불러왔습니다.")

    status, preview = _get(
        host, f"/api/v1/scenario-mgmt/shift/preview?revision={loaded['revision_id']}&years=1"
    )
    assert status == 200
    shift = preview["data"]
    assert shift["before"] != shift["after"] and shift["default_name"].endswith("+1년 Shift")
    assert len(shift["table"]["rows"]) == 12
    status, zero = _post(
        host, "/api/v1/scenario-mgmt/shift", {"revision_id": loaded["revision_id"], "years": 0}
    )
    assert status == 422 and zero["error"] == "zero_shift"
    status, shifted = _post(
        host,
        "/api/v1/scenario-mgmt/shift",
        {"revision_id": loaded["revision_id"], "years": 1, "name": "시험 Shift", "note": ""},
    )
    assert status == 200, shifted
    assert shifted["data"]["saved_help"]
    names = {item.scenario_name for item in _repository().list_scenarios()}
    assert {"시험 복제본", "시험 Shift"} <= names

    status, unconfirmed = _post(host, "/api/v1/scenario-mgmt/archive", {"scenario_id": clone_id})
    assert status == 422
    status, archived = _post(
        host, "/api/v1/scenario-mgmt/archive", {"scenario_id": clone_id, "confirmed": True}
    )
    assert status == 200 and archived["data"]["notices"][0]["text"].endswith("보관했습니다.")
    status, box = _get(host, f"/api/v1/scenario-mgmt/archived?scenario={clone_id}")
    assert clone_id in {item["id"] for item in box["data"]["items"]}
    assert box["data"]["confirm"] == "확인: 「시험 복제본」을 그대로 입력하세요"
    assert re.search(r"리비전 \d+개", box["data"]["scope"])
    status, restored = _post(host, "/api/v1/scenario-mgmt/restore", {"scenario_id": clone_id})
    assert status == 200 and restored["data"]["notices"][0]["text"].endswith("되살렸습니다.")
    _post(host, "/api/v1/scenario-mgmt/archive", {"scenario_id": clone_id, "confirmed": True})
    status, wrong = _post(
        host, "/api/v1/scenario-mgmt/delete", {"scenario_id": clone_id, "typed": "아님"}
    )
    assert status == 422
    status, deleted = _post(
        host, "/api/v1/scenario-mgmt/delete", {"scenario_id": clone_id, "typed": "시험 복제본"}
    )
    assert status == 200 and deleted["data"]["notices"][0]["text"].endswith("영구 삭제했습니다.")
    every = {item.scenario_id for item in _repository().list_scenarios(include_archived=True)}
    assert clone_id not in every


def test_the_latest_official_scenario_cannot_be_archived(host: Any) -> None:
    latest = _repository().latest_official_release()
    _status, body = _get(host, VIEW)
    assert body["data"]["official_lock"]["scenario_id"] == latest.scenario_id
    assert f"v{latest.release_no}" in body["data"]["official_lock"]["help"]
    status, refused = _post(
        host,
        "/api/v1/scenario-mgmt/archive",
        {"scenario_id": latest.scenario_id, "confirmed": True},
    )
    assert status == 409 and refused["message"]


def test_input_check_and_its_wide_rows_and_csv(host: Any) -> None:
    _status, body = _get(host, VIEW)
    loaded = body["data"]["loaded"]
    target = f"scenario={loaded['scenario_id']}&revision={loaded['revision_id']}"
    status, check = _get(host, f"/api/v1/scenario-mgmt/input-check?{target}")
    assert status == 200
    data = check["data"]
    assert data["head"].startswith(f"r{loaded['revision_no']}")
    assert data["calculation"]["tone"] in ("check", "error", "done")
    assert data["groups"] and all("count_text" in group for group in data["groups"])
    with_rows = next((group for group in data["groups"] if group["tables"]), None)
    if with_rows is not None:
        table = with_rows["tables"][0]["index"]
        status, wide = _get(
            host,
            f"/api/v1/scenario-mgmt/input-check/wide?{target}&group={with_rows['key']}"
            f"&table={table}",
        )
        assert status == 200 and wide["data"]["caption"].startswith(f"r{loaded['revision_no']}")
        response = http(
            host,
            "GET",
            f"/api/v1/scenario-mgmt/input-check.csv?{target}&group={with_rows['key']}"
            f"&table={table}",
        )
        assert response.status == 200 and response.body.startswith(b"\xef\xbb\xbf")
    status, missing = _get(host, f"/api/v1/scenario-mgmt/input-check?{target}x")
    assert status == 404 and missing["error"] == "pick_moved"


def test_sidebar_popups_list_revisions_and_month_bounds(host: Any) -> None:
    status, picker = _get(host, "/api/v1/shell/scenario-picker")
    assert status == 200
    data = picker["data"]
    assert data["title"] == "시나리오·리비전" and data["head"]["text"].startswith("올라와 있음 · ")
    assert data["seed"] in {item["id"] for item in data["revisions"]}
    assert all(item["caption"].split(" · ")[0].endswith("저장") for item in data["revisions"])
    status, bounds = _get(host, "/api/v1/shell/period-bounds")
    low, high = bounds["data"]["bounds"]
    assert status == 200 and low <= high and 1 <= high % 100 <= 12


def test_the_equipment_tab_answers_without_scenarios(host: Any) -> None:
    status, body = _get(host, f"{VIEW}/equipment")
    assert status == 200
    data = body["data"]
    alerts = data["blocks"]["scenario_management@설비 시나리오/alerts"]["items"]
    assert [note["code"] for note in alerts] == ["SB-20", "SC-03"]
    if not data["scenarios"]:
        assert data["empty"] == "설비 시나리오가 없습니다."
    status, bad = _get(host, f"{VIEW}/equipment?eq=a%20b")
    assert status == 422 and bad["error"] == "bad_pair"


@pytest.mark.parametrize(
    ("target", "status", "error"),
    [
        ("/api/v1/scenario-mgmt/activation", 422, "missing_revision"),
        ("/api/v1/scenario-mgmt/activation?revision=nope", 404, "revision_not_found"),
        ("/api/v1/scenario-mgmt/official/preview?scenario=a", 422, "missing_target"),
        ("/api/v1/scenario-mgmt/revisions", 422, "missing_scenario"),
        ("/api/v1/scenario-mgmt/shift/preview?revision=x&years=z", 422, "bad_years"),
    ],
)
def test_requests_are_refused_with_a_readable_reason(
    host: Any, target: str, status: int, error: str
) -> None:
    got, body = _get(host, target)
    assert (got, body["error"]) == (status, error)
    assert body["message"]


def test_a_malformed_draft_is_refused(host: Any) -> None:
    status, body = _post(host, "/api/v1/scenario-mgmt/list", {"draft": {"scenarios": [1]}})
    assert status == 422 and body["error"] == "bad_draft"
    response = http(
        host,
        "POST",
        "/api/v1/scenario-mgmt/list",
        headers={"content-type": "application/json"},
        body=b"[",
    )
    assert response.status == 422


def test_order_and_revision_names_are_written_by_one_save(host: Any) -> None:
    """끌기 · Alt+↑↓ 로 쌓인 차례(처음 옮길 때 본 차례와 함께)와 리비전명 고침을 「변경 저장」 한
    번으로 쓴다 — 남이 그 사이 차례를 바꾸면 차례만 거부하고 아무것도 쓰지 않는다."""
    repository = _repository()
    order = [item.scenario_id for item in repository.list_scenarios()]
    assert len(order) >= 2
    moved = [order[-1], *order[:-1]]
    stale = {"order": moved, "order_base": list(reversed(order))}
    status, refused = _post(host, "/api/v1/scenario-mgmt/list/save", {"draft": stale})
    assert status == 200 and refused["data"]["saved"] is False
    assert refused["data"]["draft"]["order"] is None, "거부된 차례만 뺀다"
    assert [item.scenario_id for item in _repository().list_scenarios()] == order
    revision = repository.list_revisions(order[0])[0]
    draft = {
        "order": moved,
        "order_base": order,
        "revisions": {
            revision.revision_id: {"seen": revision.revision_name, "text": "브라우저 리비전명"}
        },
    }
    status, preview = _post(host, "/api/v1/scenario-mgmt/list", {"draft": draft})
    counts = preview["data"]["changes"]["counts"]
    assert counts["order"] >= 1 and counts["revision"] == 1
    status, saved = _post(host, "/api/v1/scenario-mgmt/list/save", {"draft": draft})
    assert status == 200 and saved["data"]["saved"] is True
    assert saved["data"]["notices"][0]["text"] == "누적 순서 · 리비전명 1건을 저장했습니다."
    assert [item.scenario_id for item in _repository().list_scenarios()] == moved
    renamed = {
        item.revision_id: item.revision_name for item in _repository().list_revisions(order[0])
    }
    assert renamed[revision.revision_id] == "브라우저 리비전명"


def test_store_wall_refusals_come_back_as_a_403_with_the_grade_text(host: Any) -> None:
    """쓰기 일곱은 등급 벽을 저장소 `@audited` 에 맡긴다 — 그 벽의 거절이 500 이 아니라 다른 쓰기
    창구와 같은 403 봉투 · 거절 글(「실무자부터 …」 · 로그인 끝남 글)로 오고 DB 는 그대로다. 거절
    글은 지금 앱과 함께 쓰는 글이라 보관함 단추는 새 화면 이름(「되살릴」)이다."""
    from capa_simulation.api.react_words import react_words
    from capa_simulation.auth import grades, request_context

    _status, body = _get(host, VIEW)
    loaded = body["data"]["loaded"]
    scenario_id = loaded["scenario_id"]
    before_rows = sorted(
        (item.scenario_id, item.scenario_name, item.status)
        for item in _repository().list_scenarios(include_archived=True)
    )
    held = grades.caller_source()
    try:
        grades.install_caller_source(lambda: grades.Caller(grades.VIEWER))
        cases = [
            (
                "/api/v1/scenario-mgmt/archive",
                {"scenario_id": scenario_id, "confirmed": True},
                "scenario.archive",
            ),
            (
                f"/api/v1/scenario-mgmt/clone?source=revision:{loaded['revision_id']}",
                {
                    "scenario_name": "등급 시험 복제",
                    "source_code": "DEMO-GRADE-01",
                    "source_name": "시험 원천",
                    "revision_name": "초기",
                    "note": "",
                },
                "scenario.create",
            ),
            (
                "/api/v1/scenario-mgmt/shift",
                {"revision_id": loaded["revision_id"], "years": 1, "name": "등급 시험", "note": ""},
                "scenario.create",
            ),
        ]
        told: dict[str, str] = {}
        for path, payload, action in cases:
            status, refused = _post(host, path, payload)
            assert status == 403, (path, refused)
            assert refused["error"] == "grade"
            assert refused["message"] == react_words(grades.refusal_text(action))
            told[action] = refused["message"]
        assert "되돌릴" in grades.refusal_text("scenario.archive")
        assert told["scenario.archive"] == "실무자부터 시나리오를 보관하거나 되살릴 수 있습니다"
        grades.install_caller_source(lambda: grades.Caller(grades.VIEWER, ended="expired"))
        status, ended = _post(host, cases[0][0], cases[0][1])
        assert status == 403 and ended["error"] == "signed_out"
        assert ended["message"] == grades.SIGNED_OUT_TEXT
    finally:
        grades.install_caller_source(held or request_context.api_caller)
    after_rows = sorted(
        (item.scenario_id, item.scenario_name, item.status)
        for item in _repository().list_scenarios(include_archived=True)
    )
    assert after_rows == before_rows


def test_a_second_request_with_another_key_writes_once_or_is_refused(host: Any) -> None:
    """화면(`frontend/src/api/scenarioMgmt.ts` 의 `postJson`)은 누름마다 새 요청 열쇠를 싣는다 —
    같은 열쇠 거름(write_gate)은 이 창구들의 둘째 요청을 거르지 않는다. 장부
    (`test_write_entry_points.LEDGER`)에 적은 거름이 같은 본문의 둘째 요청을 막는다: 같은 본문
    (복제 · 연도 Shift — 첫 성공 답을 그대로 받는다), 버전 대조(목록 저장 · 공식 지정), 상태
    바꾸기(보관 · 되살리기 · 영구 삭제). 저장소는 한 번만 바뀐다. 같은 이름의 다른 본문은 새 쓰기라
    이름 유일이 받고, 다른 이름은 따로 선다."""
    repository = _repository()
    _status, body = _get(host, VIEW)
    loaded = body["data"]["loaded"]

    def named(name: str) -> int:
        return sum(
            1
            for item in repository.list_scenarios(include_archived=True)
            if item.scenario_name == name
        )

    # 같은 본문 — 복제 · 연도 Shift. 둘째는 첫 성공 답, 같은 이름의 다른 본문은 이름 유일.
    clone = {
        "scenario_name": "두 번 누른 복제본",
        "source_code": "DEMO-PRESS-01",
        "source_name": "시험 원천",
        "revision_name": "초기 리비전",
        "note": "",
    }
    target = f"/api/v1/scenario-mgmt/clone?source=revision:{loaded['revision_id']}"
    tab = "presstab"
    _load(host, loaded["revision_id"], tab)
    status, first = _post(host, target, clone, key="press-clone-1", tab=tab)
    assert status == 200, first
    clone_id = first["data"]["scenario_id"]
    status, again = _post(host, target, clone, key="press-clone-2", tab=tab)
    assert status == 200 and again == first, again
    assert named("두 번 누른 복제본") == 1
    # 복제는 탭을 새 시나리오로 옮긴다 — 같은 원본을 다시 복제하려면 다시 불러온다.
    _load(host, loaded["revision_id"], tab)
    renoted = {**clone, "note": "고친 메모"}
    status, again = _post(host, target, renoted, key="press-clone-3", tab=tab)
    assert (status, again["error"]) == (409, "create_refused")
    renamed = {**clone, "scenario_name": "다른 이름 복제본"}
    status, other = _post(host, target, renamed, key="press-clone-4", tab=tab)
    assert status == 200 and other["data"]["scenario_id"] != clone_id, other
    assert named("두 번 누른 복제본") == 1 and named("다른 이름 복제본") == 1
    shift = {"revision_id": loaded["revision_id"], "years": 1, "name": "두 번 누른 Shift"}
    status, first = _post(host, "/api/v1/scenario-mgmt/shift", shift, key="press-shift-1")
    assert status == 200, first
    status, again = _post(host, "/api/v1/scenario-mgmt/shift", shift, key="press-shift-2")
    assert status == 200 and again == first, again
    status, again = _post(
        host, "/api/v1/scenario-mgmt/shift", {**shift, "note": "고친 메모"}, key="press-shift-3"
    )
    assert (status, again["error"]) == (409, "create_refused")
    assert named("두 번 누른 Shift") == 1

    # 버전 대조 — 목록 저장(본 이름) · 공식 지정(본 공식 번호).
    draft = {"scenarios": {clone_id: {"seen": "두 번 누른 복제본", "text": "두 번 고친 이름"}}}
    _status, preview = _post(host, "/api/v1/scenario-mgmt/list", {"draft": draft})
    reconciled = {"draft": preview["data"]["draft"]}
    status, first = _post(host, "/api/v1/scenario-mgmt/list/save", reconciled, key="press-list-1")
    assert status == 200 and first["data"]["saved"] is True, first
    status, again = _post(host, "/api/v1/scenario-mgmt/list/save", reconciled, key="press-list-2")
    assert status == 200 and again["data"]["saved"] is False, again
    assert named("두 번 고친 이름") == 1 and named("두 번 누른 복제본") == 0
    latest = repository.latest_official_release()
    official = {
        "scenario_id": loaded["scenario_id"],
        "revision_id": loaded["revision_id"],
        "release_name": "두 번 누른 공식안",
        "note": "",
        "expected_latest_release_no": latest.release_no,
    }
    status, first = _post(host, "/api/v1/scenario-mgmt/official", official, key="press-off-1")
    assert status == 200, first
    status, again = _post(host, "/api/v1/scenario-mgmt/official", official, key="press-off-2")
    assert (status, again["error"]) == (409, "official_moved")
    assert repository.latest_official_release().release_no == latest.release_no + 1

    # 상태 바꾸기 — 보관 · 되살리기 · 영구 삭제(이미 바뀐 대상은 「없음」 거절).
    archive = {"scenario_id": clone_id, "confirmed": True}
    restore = {"scenario_id": clone_id}
    delete = {"scenario_id": clone_id, "typed": "두 번 고친 이름"}
    for step, (path, payload, code) in enumerate(
        (
            ("archive", archive, "scenario_gone"),
            ("restore", restore, "archived_gone"),
            ("archive", archive, "scenario_gone"),
            ("delete", delete, "archived_gone"),
        )
    ):
        target = f"/api/v1/scenario-mgmt/{path}"
        status, first = _post(host, target, payload, key=f"press-{step}-1")
        assert status == 200, (path, first)
        status, again = _post(host, target, payload, key=f"press-{step}-2")
        assert (status, again["error"]) == (409, code), path
    assert named("두 번 고친 이름") == 0


def test_a_clone_of_another_source_with_the_same_body_is_its_own_write(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """같은 본문 거름의 칸에는 질의도 든다 — 원천(`source` 질의)만 다른 같은 본문의 복제는 창
    안이어도 첫 복제 답을 받지 않고 따로 처리된다(같은 이름이라 저장소의 이름 유일이 받는다)."""
    from capa_simulation.api import write_gate

    monkeypatch.setattr(write_gate.SAME_BODY, "keep_seconds", 60.0)
    _status, body = _get(host, VIEW)
    loaded = body["data"]["loaded"]
    clone = {
        "scenario_name": "원천만 다른 복제본",
        "source_code": "DEMO-SOURCE-01",
        "source_name": "시험 원천",
        "revision_name": "초기 리비전",
        "note": "",
    }
    target = "/api/v1/scenario-mgmt/clone?source=revision:"
    tab = "sourcetab"
    _load(host, loaded["revision_id"], tab)
    origin = target + loaded["revision_id"]
    status, first = _post(host, origin, clone, key="source-clone-1", tab=tab)
    assert status == 200, first
    status, again = _post(host, origin, clone, key="source-clone-2", tab=tab)
    assert status == 200 and again == first, again
    cloned = first["data"]["revision_id"]
    status, other = _post(host, target + cloned, clone, key="source-clone-3", tab=tab)
    assert (status, other["error"]) == (409, "create_refused"), other
    names = [item.scenario_name for item in _repository().list_scenarios(include_archived=True)]
    assert names.count("원천만 다른 복제본") == 1


def test_a_clone_made_again_after_its_tab_deleted_it_is_written_again(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """복제 → 같은 탭이 그 복제본을 보관 · 영구 삭제 → 창 안 같은 본문 복제는 첫 답(지운 복제본)을
    받지 않고 다시 쓴다 — 같은 탭의 보관 · 삭제(덧붙인 것을 없애는 쓰기)가 그 탭의 같은 본문 칸을
    비운다(`tab_wrote`). 그 사이 쓰기가 없으면 둘째 복제는 첫 답을 받는다."""
    from capa_simulation.api import write_gate

    monkeypatch.setattr(write_gate.SAME_BODY, "keep_seconds", 60.0)
    _status, body = _get(host, VIEW)
    loaded = body["data"]["loaded"]
    clone = {
        "scenario_name": "지운 뒤 다시 복제",
        "source_code": "DEMO-SOURCE-01",
        "source_name": "시험 원천",
        "revision_name": "초기 리비전",
        "note": "",
    }
    target = "/api/v1/scenario-mgmt/clone?source=revision:" + loaded["revision_id"]

    def send(path: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        headers = {"content-type": "application/json", "x-capa-tab": "clonetab"}
        response = http(host, "POST", path, headers=headers, body=json.dumps(payload).encode())
        return response.status, json.loads(response.body)

    _load(host, loaded["revision_id"], "clonetab")
    status, first = send(target, clone)
    assert status == 200 and not first["data"].get("refused"), first
    clone_id = first["data"]["scenario_id"]
    status, again = send(target, clone)
    assert status == 200 and again == first, again
    for path, payload in (
        ("archive", {"scenario_id": clone_id, "confirmed": True}),
        ("delete", {"scenario_id": clone_id, "typed": clone["scenario_name"]}),
    ):
        status, answer = send("/api/v1/scenario-mgmt/" + path, payload)
        assert status == 200 and not answer["data"].get("refused"), (path, answer)
    # 지운 복제본에 서 있던 탭은 원본을 다시 불러와 복제한다.
    _load(host, loaded["revision_id"], "clonetab")
    status, remade = send(target, clone)
    assert status == 200 and remade["data"]["scenario_id"] != clone_id, remade
    names = [item.scenario_name for item in _repository().list_scenarios(include_archived=True)]
    assert names.count("지운 뒤 다시 복제") == 1
