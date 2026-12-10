# Purpose: 새 서버 웨이브 A 창구가 지금 화면과 같은 글 · 규칙 · 쓰기 · 막힘을 내는지 지킨다.

"""웨이브 A 창구(`api.voc_view` · `api.execution_management_view` · `api.internal_modules_view` ·
`api.pending_view` · `api.write_gate`).

- **두 벌의 그물** — 화면 파일(`app_pages/…` — import 하면 화면을 그림)의 글 · 상수 · 거르기 함수를
  AST 로 떼어 새 서버가 옮겨 둔 글 · 판정과 맞댄다. 실적 셋 · 연결 대기 풍선은 지금 부품을 붙잡아
  견준다.
- **쓰기** — 빈 저장소(첫 쓰기에 스키마를 세움)에서 VOC 쓰기 넷을 끝까지 부른다: 같은 열쇠는 한 번만
  쓰고, 거절 자리(곁 한 줄 · 지운 글 · 적어 둔 답변)와 등급 벽(답변 완료 · 지우기는 개발자만)을
  본다.
- **막힘** — 운영 서버의 개발자가 아니면 구현 중 화면 값을 내지 않고(403 + 멈춤 글) 실행 관리
  목차 · 점선 자리를 걷는다. Admin 「모듈 상태」 는 Admin Area 벽이다.
"""

from __future__ import annotations

import ast
import inspect
import json
import threading
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from asgi_driver import http

from capa_simulation import module_registry
from capa_simulation.api import (
    execution_management_view,
    internal_modules_view,
    pending_view,
    voc_view,
    write_gate,
)
from capa_simulation.api.host import create_host
from capa_simulation.auth import grades, request_context

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PAGES = PROJECT_ROOT / "app_pages"
FIXTURE_MODULES = PROJECT_ROOT / "tests" / "fixtures" / "modules"


def _tree(name: str) -> ast.Module:
    return ast.parse((PAGES / name).read_text(encoding="utf-8"))


def _constants(tree: ast.Module) -> dict[str, Any]:
    """모듈 맨 위 `이름 = 글자 그대로 값` 들."""
    found: dict[str, Any] = {}
    for node in tree.body:
        targets: list[ast.expr] = []
        value: ast.expr | None = None
        if isinstance(node, ast.Assign):
            targets, value = list(node.targets), node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        for target in targets:
            if isinstance(target, ast.Name) and value is not None:
                try:
                    found[target.id] = ast.literal_eval(value)
                except ValueError:
                    continue
    return found


def _strings(tree: ast.Module) -> set[str]:
    return {
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }


# --------------------------------------------------------------------------- 글 그물
def test_voc_texts_are_the_page_literals() -> None:
    tree = _tree("voc.py")
    literals = _strings(tree)
    for name, text in voc_view.TEXTS.items():
        # 머리 · 배지 글은 마크다운 지시문(`#### :material/…:` · `:green-badge[…]`) 안에 있다.
        assert any(text in literal for literal in literals), (
            f"{name}: 「{text}」 가 화면 파일에 없다"
        )
    constants = _constants(tree)
    for name in (
        "POSTED_MESSAGE",
        "REPLIED_MESSAGE",
        "RESOLVED_MESSAGE",
        "UNRESOLVED_MESSAGE",
        "KEPT_REPLY_WHERE",
        "REPLY_NOT_LEFT",
    ):
        assert getattr(voc_view, name) == constants[name]
    assert "글을 지웠습니다." in literals
    source = (PAGES / "voc.py").read_text(encoding="utf-8")
    assert 'f"글과 답글 {reply_count}건을 지웠습니다."' in source
    assert voc_view.deleted_message(3) == "글과 답글 3건을 지웠습니다."
    assert (
        'f"전체 {len(posts):,}건 · 미답변 {open_count:,}건 · 지금 보는 글 {len(visible):,}건"'
        in source
    )
    for key, value in voc_view.LIMITS.items():
        assert f"max_chars={value}" in source, key
    for key, value in voc_view.HEIGHTS.items():
        assert f"height={value}" in source, key


class _FakeState(dict[str, Any]):
    pass


class _FakeSt:
    def __init__(self, state: dict[str, Any]) -> None:
        self.session_state = _FakeState(state)


def _page_filter(categories: list[str], open_only: bool, keyword: str) -> Any:
    tree = _tree("voc.py")
    node = next(
        item
        for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == "_filtered_posts"
    )
    constants = _constants(tree)
    namespace: dict[str, Any] = {
        "pd": pd,
        "st": _FakeSt(
            {
                constants["CATEGORY_FILTER_KEY"]: categories,
                constants["OPEN_ONLY_KEY"]: open_only,
                constants["SEARCH_KEY"]: keyword,
            }
        ),
        "CATEGORY_FILTER_KEY": constants["CATEGORY_FILTER_KEY"],
        "OPEN_ONLY_KEY": constants["OPEN_ONLY_KEY"],
        "SEARCH_KEY": constants["SEARCH_KEY"],
    }
    exec(compile(ast.Module(body=[node], type_ignores=[]), "voc.py", "exec"), namespace)
    return namespace["_filtered_posts"]


@pytest.mark.parametrize(
    ("categories", "open_only", "keyword"),
    [
        ([], False, ""),
        (["질문"], False, ""),
        (["질문", "공지"], True, ""),
        ([], True, "합성"),
        ([], False, "B/D"),
        ([], False, "  공정 "),
        (["오류 신고"], False, "없는말"),
    ],
)
def test_voc_filter_is_the_page_rule(categories: list[str], open_only: bool, keyword: str) -> None:
    posts = pd.DataFrame(
        {
            "post_id": ["a", "b", "c", "d"],
            "category": ["질문", "공지", "오류 신고", "질문"],
            "title": ["Pre B/D 문의", "공지 하나", "공정 필터", "합성 질문"],
            "body": ["본문", "공정 안내", "자동 off", None],
            "author": ["합성 A", "합성 관리자", "합성 B", "DEMO"],
            "resolved": [False, True, False, True],
        }
    )
    expected = _page_filter(categories, open_only, keyword)(posts)
    got = voc_view.filtered_posts(posts, categories, open_only, keyword)
    assert list(got["post_id"]) == list(expected["post_id"])


def test_execution_management_texts_are_the_page_constants() -> None:
    tree = _tree("execution_management.py")
    constants = _constants(tree)
    areas = next(
        node.value
        for node in tree.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "AREAS"
        and node.value is not None
    )
    assert isinstance(areas, ast.Tuple)
    names = {"STATIC_CAPA": "static_capa", "EXECUTION_MANAGEMENT": "execution_management"}
    names["DYNAMIC_CAPA"] = "reference_integrity"
    page_areas = []
    for item in areas.elts:
        assert isinstance(item, ast.Tuple)
        spec, word, line = item.elts
        assert isinstance(spec, ast.Name)
        page_areas.append((names[spec.id], ast.literal_eval(word), ast.literal_eval(line)))
    assert tuple(page_areas) == execution_management_view.AREAS
    assert execution_management_view.SUBPAGES_HEADING["help"] == constants["SUBPAGES_HELP"]
    assert execution_management_view.DASHBOARD_SLOT == {
        "title": constants["DASHBOARD_SLOT_TITLE"],
        "text": constants["DASHBOARD_SLOT_TEXT"],
        "min_height": constants["DASHBOARD_SLOT_MIN_HEIGHT"],
        "print_min_height": constants["DASHBOARD_SLOT_MIN_HEIGHT"],
    }
    assert execution_management_view.COLUMNS_PER_ROW == constants["COLUMNS_PER_ROW"]
    literals = _strings(tree)
    for text in ("#### :material/account_tree: 세 영역", ":material/my_location: 지금 여기"):
        assert text in literals
    assert "#### :material/list_alt: 이 영역의 화면" in literals


def test_module_texts_are_the_page_constants() -> None:
    from capa_simulation.components import module_slot

    constants = _constants(_tree("internal_modules.py"))
    assert internal_modules_view.OFF_FAILED_HELP == constants["OFF_FAILED_HELP"]
    assert internal_modules_view.EMPTY_TEXT in _strings(_tree("internal_modules.py"))
    assert pending_view.MODULE_SLOT == {
        "title": module_slot.MODULE_SLOT_TITLE,
        "text": module_slot.MODULE_SLOT_TEXT,
        "min_height": module_slot.MODULE_SLOT_MIN_HEIGHT,
        "print_min_height": inspect.signature(module_slot.slot_html)
        .parameters["print_min_height"]
        .default,
    }


def _pending_call(name: str) -> dict[str, Any]:
    """화면 파일의 `render_pending_source(…)` 인자를 맨 위 상수로 푼다."""
    tree = _tree(name)
    constants = _constants(tree)
    call = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "render_pending_source"
    )
    values: dict[str, Any] = {"more_help": ""}
    for keyword in call.keywords:
        assert keyword.arg is not None
        node = keyword.value
        values[keyword.arg] = (
            constants[node.id] if isinstance(node, ast.Name) else ast.literal_eval(node)
        )
    return values


@pytest.mark.parametrize(
    ("screen", "page"),
    [
        ("capa_chatbot", "capa_chatbot.py"),
        ("reference_integrity", "reference_integrity.py"),
        ("wip_status", "wip_status.py"),
    ],
)
def test_pending_sources_are_the_page_calls(screen: str, page: str) -> None:
    call = _pending_call(page)
    subject, source, expects, more_help = pending_view._PAGE_SOURCES[screen]
    assert (subject, source, tuple(expects), more_help) == (
        call["subject"],
        call["source"],
        tuple(call["expects"]),
        call["more_help"],
    )


def _captured_pending(monkeypatch: pytest.MonkeyPatch, call: dict[str, Any]) -> dict[str, str]:
    """지금 `render_pending_source` 가 그리는 제목 풍선 · 점선 자리 글을 붙잡는다."""
    import streamlit as st

    from capa_simulation.components import sample_data

    seen: dict[str, str] = {}

    def markdown(body: str, help: str | None = None, **_kw: Any) -> None:
        seen["heading"], seen["help"] = body, help or ""

    def html(body: str, **_kw: Any) -> None:
        seen["html"] = body

    monkeypatch.setattr(st, "markdown", markdown)
    monkeypatch.setattr(st, "html", html)
    sample_data.render_pending_source(**call)
    return seen


@pytest.mark.parametrize("screen", [*pending_view.PENDING_SCREENS])
def test_pending_payload_matches_the_current_placeholder(
    monkeypatch: pytest.MonkeyPatch, screen: str
) -> None:
    from capa_simulation.components import performance_actual_screen
    from capa_simulation.services import performance_actuals

    if screen in pending_view._METRIC_SCREENS:
        got: dict[str, Any] = {}
        monkeypatch.setattr(
            performance_actual_screen, "render_pending_source", lambda **kw: got.update(kw)
        )
        metric = getattr(performance_actuals, pending_view._METRIC_SCREENS[screen])
        performance_actual_screen._render_pending_screen(metric)
        call = {**got, "expects": tuple(got["expects"])}
        assert pending_view._metric_source(screen) == (
            call["subject"],
            call["source"],
            call["expects"],
            call.get("more_help", ""),
        )
    else:
        subject, source, expects, more_help = pending_view._PAGE_SOURCES[screen]
        call = {"subject": subject, "source": source, "expects": expects, "more_help": more_help}
    seen = _captured_pending(monkeypatch, call)
    data = pending_view.payload(screen)
    assert seen["heading"] == f"#### :material/pending: {data['heading']['text']}"
    assert seen["help"] == data["heading"]["help"]
    assert f"<strong>{data['slot']['title']}</strong>" in seen["html"]
    # 점선 자리 높이 · 인쇄 높이도 지금 자리 그대로(`render_pending_source` 의 `slot_html` 인자).
    assert f"min-height:{data['slot']['min_height']};" in seen["html"]
    printed = data["slot"]["print_min_height"]
    assert f"@media print{{.pending-source-slot{{min-height:{printed}}}}}" in seen["html"]


# --------------------------------------------------------------------------- 창구
@pytest.fixture
def app(tmp_path: Path) -> Any:
    """빈 저장소(스키마만 세운 DB) — 설정 DB 자리는 시험 뒤 되돌린다."""
    from capa_simulation import settings
    from capa_simulation.persistence.cache import get_scenario_repository

    write_gate.BOOK.clear()
    folder = tmp_path / "webdb"
    folder.mkdir()
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    yield create_host(tmp_path / "www", data_dir=folder)
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before


def _get(app: Any, target: str) -> tuple[int, dict[str, Any]]:
    response = http(app, "GET", target)
    assert response.header("x-capa-api") == "1"
    return response.status, json.loads(response.body)


def _send(
    app: Any, method: str, target: str, body: Any = None, key: str | None = None
) -> tuple[int, dict[str, Any]]:
    headers = {"content-type": "application/json", "x-capa-tab": "tabwavea"}
    if key is not None:
        headers["idempotency-key"] = key
    payload = b"" if body is None else json.dumps(body).encode("utf-8")
    response = http(app, method, target, headers=headers, body=payload)
    assert response.header("x-capa-api") == "1"
    return response.status, json.loads(response.body)


POST = {"category": "질문", "title": "합성 제목", "body": "합성 내용", "author": "합성 작성자"}


def test_voc_writes_end_to_end(app: Any) -> None:
    status, body = _get(app, "/api/v1/views/voc")
    assert status == 200
    blocks = body["data"]["blocks"]
    assert blocks["voc/summary"]["items"] == [
        "전체 0건 · 미답변 0건 · 지금 보는 글 0건",
        "아직 올라온 글이 없습니다.",
    ]
    assert "voc/posts" not in blocks
    # 같은 열쇠는 한 번만 쓴다 — 둘째는 첫 답을 그대로 받는다.
    status, first = _send(app, "POST", "/api/v1/voc/posts", POST, key="voc-post-0-aaaa")
    status2, second = _send(app, "POST", "/api/v1/voc/posts", POST, key="voc-post-0-aaaa")
    assert status == status2 == 200
    assert first["data"]["notices"][0]["code"] == "FL-01"
    assert first["data"]["notices"][0]["full"] == voc_view.POSTED_MESSAGE
    assert second["data"]["replayed"] is True
    assert second["data"]["post_id"] == first["data"]["post_id"]
    post_id = first["data"]["post_id"]
    _status, body = _get(app, "/api/v1/views/voc")
    assert body["data"]["blocks"]["voc/summary"]["items"] == [
        "전체 1건 · 미답변 1건 · 지금 보는 글 1건"
    ]
    [row] = body["data"]["posts"]
    assert row["summary"].startswith("[질문] 합성 제목 · 합성 작성자 · ")
    assert row["summary"].endswith(" · 답변 0")
    # 작성자 빈칸 — 곁 한 줄 + FL-04, 다시 고쳐 보낸 같은 열쇠는 새로 본다(거절은 남기지 않는다).
    empty = {**POST, "author": " "}
    status, refused = _send(app, "POST", "/api/v1/voc/posts", empty, key="voc-post-1-bbbb")
    # 업무 규칙 거절은 200 답의 refusal 칸(4xx 아님 — 생산 계획 · 필요 단축 일정과 같은 꼴).
    assert status == 200 and "error" not in refused
    assert refused["data"]["refusal"] == {"code": "refused", "text": "작성자를 입력하세요."}
    assert refused["data"]["beside"] == {"kind": "error", "text": "작성자를 입력하세요."}
    assert refused["data"]["notices"][0]["code"] == "FL-04"
    # 답변 · 답변 완료 · 되돌리기
    reply = {"body": "확인했습니다.", "author": "합성 답변자", "filter": {}}
    status, answered = _send(
        app, "POST", f"/api/v1/voc/posts/{post_id}/replies", reply, key="voc-reply-0-cccc"
    )
    assert status == 200 and answered["data"]["notices"][0]["full"] == voc_view.REPLIED_MESSAGE
    status, resolved = _send(
        app, "PATCH", f"/api/v1/voc/posts/{post_id}", {"resolved": True}, key="voc-res-0-dddd"
    )
    assert status == 200 and resolved["data"]["notices"][0]["full"] == voc_view.RESOLVED_MESSAGE
    _status, body = _get(app, "/api/v1/views/voc?open_only=1")
    assert body["data"]["blocks"]["voc/summary"]["items"] == [
        "전체 1건 · 미답변 0건 · 지금 보는 글 0건",
        "조건에 맞는 글이 없습니다.",
    ]
    _status, body = _get(app, "/api/v1/views/voc")
    assert body["data"]["blocks"]["voc/posts"]["items"][0][1] == "답변 완료"
    assert body["data"]["posts"][0]["replies"][0]["body"] == "확인했습니다."
    # 지우기 — 누른 화면이 센 답글 수로 알리고, 그 사이 지운 글은 FL-03 + 적어 둔 답변.
    status, deleted = _send(
        app, "DELETE", f"/api/v1/voc/posts/{post_id}?reply_count=1", key="voc-del-0-eeee"
    )
    assert status == 200
    assert deleted["data"]["notices"][0]["full"] == "글과 답글 1건을 지웠습니다."
    status, again = _send(
        app, "DELETE", f"/api/v1/voc/posts/{post_id}?reply_count=1", key="voc-del-1-ffff"
    )
    assert status == 409 and again["error"] == "gone"
    from capa_simulation.services.voc_board import VOC_POST_GONE_ON_DELETE

    assert again["data"]["notices"][0]["full"] == VOC_POST_GONE_ON_DELETE
    status, gone = _send(
        app, "PATCH", f"/api/v1/voc/posts/{post_id}", {"resolved": False}, key="voc-res-1-gone"
    )
    assert status == 409 and gone["data"]["notices"][0]["code"] == "FL-03"
    assert gone["data"]["notices"][0]["full"].startswith("그 사이 지운 글입니다")
    # 지운 글 · 입력 거절(작성자 빈칸)이 겹쳐도 「그 사이 지운 글」 이다(저장소는 입력을 먼저 본다).
    status, both = _send(
        app,
        "POST",
        f"/api/v1/voc/posts/{post_id}/replies",
        {**reply, "author": ""},
        key="voc-reply-1-both",
    )
    assert status == 409 and both["data"]["kept"] == "확인했습니다."
    status, late = _send(
        app, "POST", f"/api/v1/voc/posts/{post_id}/replies", reply, key="voc-reply-1-gggg"
    )
    assert status == 409 and late["data"]["kept"] == "확인했습니다."
    assert late["data"]["notices"][0]["code"] == "FL-03"
    assert late["data"]["notices"][0]["full"].endswith(voc_view.KEPT_REPLY_WHERE)


def test_a_reply_refused_on_a_post_the_filter_drops_goes_to_the_top(app: Any) -> None:
    _status, first = _send(app, "POST", "/api/v1/voc/posts", POST, key="voc-post-0-hhhh")
    post_id = first["data"]["post_id"]
    reply = {"body": "필터 밖 답변", "author": "", "filter": {"category": ["공지"]}}
    status, refused = _send(
        app, "POST", f"/api/v1/voc/posts/{post_id}/replies", reply, key="voc-reply-0-iiii"
    )
    assert status == 200 and refused["data"]["beside"] is None
    assert refused["data"]["refusal"]["code"] == "refused"
    assert refused["data"]["kept"] == "필터 밖 답변"
    assert refused["data"]["notices"][0]["full"].startswith(voc_view.REPLY_NOT_LEFT)
    inside = {**reply, "filter": {"category": ["질문"]}}
    status, beside = _send(
        app, "POST", f"/api/v1/voc/posts/{post_id}/replies", inside, key="voc-reply-0-jjjj"
    )
    assert status == 200 and beside["data"]["beside"]["text"] == "작성자를 입력하세요."
    assert beside["data"].get("kept") is None


def test_manage_writes_are_the_developers(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    _status, first = _send(app, "POST", "/api/v1/voc/posts", POST, key="voc-post-0-kkkk")
    post_id = first["data"]["post_id"]
    monkeypatch.setattr(grades, "caller", lambda: grades.Caller(grades.VIEWER))
    _status, view = _get(app, "/api/v1/views/voc")
    assert view["data"]["can"] == {"post": True, "manage": False}
    status, refused = _send(
        app, "PATCH", f"/api/v1/voc/posts/{post_id}", {"resolved": True}, key="voc-res-0-llll"
    )
    assert status == 403 and refused["message"] == grades.refusal_text("voc.manage")
    status, _ = _send(app, "DELETE", f"/api/v1/voc/posts/{post_id}", key="voc-del-0-mmmm")
    assert status == 403
    status, _ = _send(app, "POST", "/api/v1/voc/posts", POST, key="voc-post-1-nnnn")
    assert status == 200


def test_a_double_press_running_together_writes_once(app: Any) -> None:
    book = write_gate.IdempotencyBook()
    calls: list[int] = []
    gate = threading.Event()

    def work() -> tuple[int, Any]:
        calls.append(1)
        gate.wait(2)
        return 200, {"ok": True}

    results: list[tuple[int, Any, bool]] = []
    threads = [
        threading.Thread(target=lambda: results.append(book.run("s", "key-12345678", work)))
        for _ in range(2)
    ]
    for thread in threads:
        thread.start()
    gate.set()
    for thread in threads:
        thread.join(5)
    assert len(calls) == 1
    assert sorted(replayed for _s, _p, replayed in results) == [False, True]


def _answer(data: dict[str, Any]) -> Any:
    from starlette.responses import JSONResponse

    return JSONResponse({"data": data, "alerts": [], "versions": {}})


def test_the_key_books_keep_only_written_answers() -> None:
    """요청 열쇠 거름은 쓴 답만 남긴다 — 200 답이라도 업무 거절(`refusal` · `refused`)이면 열쇠를
    지워 같은 열쇠로 다시 보낸 요청(「변경 버림」 체크 뒤 등)은 다시 시도한다. `"refused": 0` ·
    `"refusal": None` 처럼 거절이 아닌 칸은 쓴 답이다."""
    import asyncio

    assert write_gate.refused_answer(200, {"refusal": {"code": "pending", "text": "x"}})
    assert write_gate.refused_answer(200, _answer({"refused": {"code": "c", "message": "m"}}))
    assert write_gate.refused_answer(200, _answer({"refusal": "글 거절"}))
    assert write_gate.refused_answer(409, {"ok": True})
    assert not write_gate.refused_answer(200, _answer({"refused": 0, "refusal": None}))
    assert not write_gate.refused_answer(200, {"post_id": "p1"})

    def retried(refusal: Any) -> tuple[int, Any, Any]:
        book = write_gate.IdempotencyBook()
        answers = iter([refusal, {"ok": True}])
        calls: list[int] = []

        def work() -> tuple[int, Any]:
            calls.append(1)
            return 200, next(answers)

        book.run("s", "key-12345678", work)
        again = book.run("s", "key-12345678", work)
        replay = book.run("s", "key-12345678", work)
        return len(calls), again, replay

    for refusal in (
        {"refusal": {"code": "pending", "text": "적용 전 편집"}},
        _answer({"refused": {"code": "pending", "message": "적용 전 편집", "status": 409}}),
    ):
        calls, again, replay = retried(refusal)
        assert calls == 2 and again == (200, {"ok": True}, False)
        assert replay == (200, {"ok": True}, True)

    async def keyed() -> list[Any]:
        book = write_gate.AsyncIdempotency()
        calls: list[int] = []

        async def work() -> Any:
            calls.append(1)
            refused = {"refusal": {"code": "seen_missing", "text": "x"}}
            return _answer(refused if len(calls) == 1 else {"saved": True})

        slot = ("s", "key-12345678")
        answers = [await book.run(slot, work) for _ in range(3)]
        return [len(calls), *(json.loads(bytes(item.body))["data"] for item in answers)]

    calls, *bodies = asyncio.run(keyed())
    assert calls == 2 and bodies[1] == bodies[2] == {"saved": True}


# 덧붙이는 쓰기의 쓴 답 꼴 — 새 리비전 id 를 싣는다(`write_gate.WRITTEN_FIELDS`).
WROTE: dict[str, Any] = {"saved": True, "revision_id": "rev-demo"}


def test_the_same_body_book_writes_a_body_once_and_retries_a_refusal() -> None:
    """같은 본문 거름 — 같은 칸 둘째 요청은 처리기를 부르지 않고 첫 성공 답을 받고(겹치면 기다림),
    다른 본문은 따로 쓰고, 거절 답 · 창이 지난 칸은 다시 시도한다."""
    import asyncio
    import time

    book = write_gate.SameBody()
    calls: list[str] = []

    def worker(name: str, answer: dict[str, Any], hold: float = 0.0) -> Any:
        async def work() -> Any:
            calls.append(name)
            await asyncio.sleep(hold)
            return _answer(answer)

        return work

    async def both() -> tuple[Any, Any]:
        first = asyncio.create_task(book.run(("s", "a"), worker("a", WROTE, 0.2)))
        await asyncio.sleep(0.05)
        second = asyncio.create_task(book.run(("s", "a"), worker("a2", WROTE)))
        return await first, await second

    first, second = asyncio.run(both())
    assert calls == ["a"] and second is first
    again = asyncio.run(book.run(("s", "a"), worker("a3", WROTE)))
    assert calls == ["a"] and again is first
    asyncio.run(book.run(("s", "b"), worker("b", WROTE)))
    assert calls == ["a", "b"]
    refused = {"refusal": {"code": "name_taken", "text": "같은 이름"}}
    asyncio.run(book.run(("s", "c"), worker("c", refused)))
    asyncio.run(book.run(("s", "c"), worker("c2", WROTE)))
    assert calls == ["a", "b", "c", "c2"]
    book.keep_seconds = 0.01
    time.sleep(0.05)
    asyncio.run(book.run(("s", "a"), worker("a4", WROTE)))
    assert calls == ["a", "b", "c", "c2", "a4"]


def test_the_same_body_book_keeps_only_an_answer_that_wrote() -> None:
    """같은 본문 거름은 쓴 답(새 리비전 id · 기준선을 실은 답)만 남긴다 — 「바뀐 것 없음」
    (`"saved": False`) 답 뒤 창 안에 온 같은 본문은 처리기를 다시 부르고(그 사이 적용한 편집을
    쓴다), 쓴 답 뒤에는 첫 답을 받는다."""
    import asyncio

    unchanged = {"saved": False, "notice": {"text": "바뀐 것이 없습니다"}}
    baseline = {"result": "saved", "message": "기준선을 저장했습니다", "baseline": {"id": "b-1"}}
    assert not write_gate.written_answer(200, _answer(unchanged))
    assert not write_gate.written_answer(200, {"saved": True})
    assert not write_gate.written_answer(409, {"revision_id": "rev-x"})
    assert not write_gate.written_answer(200, {"refused": {"code": "c"}, "revision_id": "rev-x"})
    assert write_gate.written_answer(200, _answer(WROTE))
    assert write_gate.written_answer(200, _answer(baseline))

    book = write_gate.SameBody(keep_seconds=60.0)
    answers = iter([unchanged, WROTE, unchanged])
    calls: list[int] = []

    async def work() -> Any:
        calls.append(1)
        return _answer(next(answers))

    async def press() -> dict[str, Any]:
        response = await book.run(("s", "same"), work)
        data: dict[str, Any] = json.loads(bytes(response.body))["data"]
        return data

    assert asyncio.run(press()) == unchanged
    assert asyncio.run(press()) == WROTE and len(calls) == 2
    assert asyncio.run(press()) == WROTE and len(calls) == 2


def _demo_person(scope: Any) -> Any:
    """머리 `x-demo-who` 의 합성 신원(없으면 없음) — 문지기 신원 자리(`gate_identity`)에 끼운다."""
    from capa_simulation.auth.identity import Identity

    who = dict(scope["headers"]).get(b"x-demo-who", b"").decode()
    if not who:
        return None
    return Identity(
        loginid=who,
        name=None,
        dept=None,
        iat=1_700_000_000,
        exp=1_700_086_400,
        jti=f"jti-{who}",
        sid=f"sid-{who}",
        auth_time=1_700_000_000,
    )


def _same_body_app(calls: list[str]) -> Any:
    """같은 본문 거름을 지나는 쓰기 창구 둘(머지 · 덧씌우기처럼 같은 본문이 다른 경로로 온다)과 거름
    밖 쓰기 창구 하나(`demo-delete` — 지우기처럼 쓴 뒤 `tab_wrote`) — 신원 칸은 진짜 문지기
    자리(`RequestIdentityGate`)가 담는다(탭 머리 · 바꿔 끼운 신원)."""
    from starlette.applications import Starlette
    from starlette.middleware import Middleware
    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    from capa_simulation.api import identity_gate

    async def write(request: Request) -> JSONResponse:
        route = request.url.path.removeprefix("/api/v1/")
        calls.append(f"{request.headers.get('x-demo-who', '')}|{route}|{request.url.query}")
        return JSONResponse({"data": {"saved": True, "revision_id": f"rev-{len(calls)}"}})

    async def delete(request: Request) -> JSONResponse:
        write_gate.tab_wrote()
        return JSONResponse({"data": {"result": "deleted"}})

    return Starlette(
        routes=[
            *(
                Route(
                    f"/api/v1/{route}",
                    write_gate.once_per_body(write, limit=write_gate.BODY_LIMIT),
                    methods=["POST"],
                )
                for route in ("demo-write", "demo-other")
            ),
            Route("/api/v1/demo-delete", delete, methods=["POST"]),
        ],
        middleware=[Middleware(identity_gate.RequestIdentityGate)],
    )


def test_the_same_body_gate_keeps_people_tabs_paths_and_queries_apart(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """같은 본문 거름의 칸은 (사람 · 탭 · 경로, 질의 + 본문)이다 — 다른 사람 · 다른 탭이 창 안에
    같은 본문을 보내도, 같은 사람 · 탭이 다른 경로(창구)로 보내도, 질의(복제의 원천 등)만 다른 같은
    본문도 첫 답을 받지 않고 각자 쓴다. 같은 칸만 첫 답을 받는다."""
    from capa_simulation.api import identity_gate

    monkeypatch.setattr(identity_gate, "gate_identity", _demo_person)
    monkeypatch.setattr(write_gate.SAME_BODY, "keep_seconds", 60.0)
    calls: list[str] = []
    app = _same_body_app(calls)
    body = json.dumps({"name": "같은 본문", "note": ""}).encode("utf-8")

    def send(who: str, tab: str, query: str = "", route: str = "demo-write") -> dict[str, Any]:
        headers = {"content-type": "application/json", "x-capa-tab": tab, "x-demo-who": who}
        target = f"/api/v1/{route}" + (f"?{query}" if query else "")
        response = http(app, "POST", target, headers=headers, body=body)
        assert response.status == 200, response.body
        data: dict[str, Any] = json.loads(response.body)["data"]
        return data

    first = send("demo.a", "tab-one")
    assert send("demo.a", "tab-one") == first and len(calls) == 1
    assert send("demo.a", "tab-two")["revision_id"] == "rev-2"
    assert send("demo.b", "tab-one")["revision_id"] == "rev-3"
    assert send("demo.a", "tab-one", "source=revision:r2")["revision_id"] == "rev-4"
    assert send("demo.a", "tab-one", route="demo-other")["revision_id"] == "rev-5"
    assert send("demo.a", "tab-one") == first
    assert calls == [
        "demo.a|demo-write|",
        "demo.a|demo-write|",
        "demo.b|demo-write|",
        "demo.a|demo-write|source=revision:r2",
        "demo.a|demo-other|",
    ]


def test_another_write_of_the_same_tab_empties_its_same_body_slots(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """같은 사람 · 탭의 다른 쓰기(`tab_wrote` — 지우기 · 이름 바꾸기 · 보관 · 다른 저장)가 끝나면
    그 탭의 끝난 같은 본문 칸이 빈다 — 창 안이라도 다음 같은 본문은 새로 쓴다(지금 앱은 쓰기 뒤 폼
    세대를 올려 그 뒤 누름은 새 쓰기다). 다른 탭 · 다른 사람의 쓰기는 그 칸을 비우지 않는다."""
    from capa_simulation.api import identity_gate

    monkeypatch.setattr(identity_gate, "gate_identity", _demo_person)
    monkeypatch.setattr(write_gate.SAME_BODY, "keep_seconds", 60.0)
    calls: list[str] = []
    app = _same_body_app(calls)
    body = json.dumps({"name": "같은 본문", "note": ""}).encode("utf-8")

    def send(who: str, tab: str, route: str = "demo-write") -> dict[str, Any]:
        headers = {"content-type": "application/json", "x-capa-tab": tab, "x-demo-who": who}
        response = http(app, "POST", f"/api/v1/{route}", headers=headers, body=body)
        assert response.status == 200, response.body
        data: dict[str, Any] = json.loads(response.body)["data"]
        return data

    first = send("demo.a", "tab-one")
    assert send("demo.a", "tab-one") == first
    assert send("demo.a", "tab-two", route="demo-delete") == {"result": "deleted"}
    assert send("demo.b", "tab-one", route="demo-delete") == {"result": "deleted"}
    assert send("demo.a", "tab-one") == first and len(calls) == 1
    send("demo.a", "tab-one", route="demo-delete")
    again = send("demo.a", "tab-one")
    assert again["revision_id"] == "rev-2"
    assert send("demo.a", "tab-one") == again and len(calls) == 2


def test_a_tab_write_keeps_a_same_body_slot_that_is_still_running() -> None:
    """다른 쓰기가 끝날 때 아직 도는 같은 본문 칸은 그대로다 — 겹친 둘째 요청은 여전히 첫 답을
    기다려 받는다(비우면 둘째가 첫 요청과 함께 쓴다). 끝난 뒤의 다른 쓰기는 그 칸을 비운다."""
    import asyncio

    book = write_gate.SameBody(keep_seconds=60.0)
    owner = ("demo.a", "tab-one")
    calls: list[str] = []

    def worker(name: str, hold: float = 0.0) -> Any:
        async def work() -> Any:
            calls.append(name)
            await asyncio.sleep(hold)
            return _answer(WROTE)

        return work

    async def overlap() -> tuple[Any, Any]:
        first = asyncio.create_task(book.run(("s", "a"), worker("first", 0.2), owner=owner))
        await asyncio.sleep(0.05)
        book.forget_done(owner)
        second = await book.run(("s", "a"), worker("second"), owner=owner)
        return await first, second

    first, second = asyncio.run(overlap())
    assert calls == ["first"] and second is first
    book.forget_done(("demo.a", "tab-two"))
    assert asyncio.run(book.run(("s", "a"), worker("third"), owner=owner)) is first
    book.forget_done(owner)
    asyncio.run(book.run(("s", "a"), worker("fourth"), owner=owner))
    assert calls == ["first", "fourth"]


def test_waiting_for_the_first_answer_holds_no_worker_thread() -> None:
    """같은 본문 둘째 요청은 첫 요청이 끝나기를 이벤트 루프 위에서 기다린다 — 스레드 풀 칸을 쥐지
    않아, 같은 본문이 풀 칸 수(40 — 실 서버 28)보다 많이 겹쳐도 다른 창구의 일꾼 일(대부분의
    창구)이 첫 쓰기가 끝나기를 기다리지 않는다. 모두 첫 답을 받고 처리기는 한 번 불린다."""
    import asyncio

    from starlette.concurrency import run_in_threadpool

    book = write_gate.SameBody(keep_seconds=60.0)
    calls: list[str] = []

    async def scene() -> tuple[bool, list[Any]]:
        release = asyncio.Event()

        async def slow() -> Any:
            calls.append("first")
            await release.wait()
            return _answer(WROTE)

        async def again() -> Any:
            calls.append("again")
            return _answer(WROTE)

        first = asyncio.create_task(book.run(("s", "a"), slow))
        await asyncio.sleep(0.05)
        waiters = [asyncio.create_task(book.run(("s", "a"), again)) for _ in range(60)]
        await asyncio.sleep(0.2)
        try:
            other = await asyncio.wait_for(run_in_threadpool(lambda: True), timeout=3)
        except asyncio.TimeoutError:
            other = False
        finally:
            release.set()
        return other, await asyncio.gather(first, *waiters)

    other_ran, answers = asyncio.run(scene())
    assert other_ran
    assert calls == ["first"] and all(answer is answers[0] for answer in answers)


def test_the_same_body_gate_prints_one_body_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    """같은 본문 지문은 한 이벤트 루프에서 하나씩 뜬다(`write_gate.PRINT_SLOTS`) — 큰 본문이
    한꺼번에 와도 풀린 JSON 이 요청 수만큼 함께 살지 않는다(지문을 루프 위에서 하나씩 뜨던 때와 같은
    메모리 몫). 기다리는 요청은 루프 위에서 차례를 기다리고, 모두 답한다."""
    import asyncio
    import threading
    import time

    import asgi_driver

    from capa_simulation.api import identity_gate

    monkeypatch.setattr(identity_gate, "gate_identity", _demo_person)
    lock = threading.Lock()
    inside: list[int] = [0]
    most: list[int] = [0]
    original = write_gate.body_print

    def counted(request: Any, raw: bytes) -> str:
        with lock:
            inside[0] += 1
            most[0] = max(most[0], inside[0])
        try:
            time.sleep(0.05)
            return original(request, raw)
        finally:
            with lock:
                inside[0] -= 1

    monkeypatch.setattr(write_gate, "body_print", counted)
    calls: list[str] = []
    app = _same_body_app(calls)

    async def burst() -> list[Any]:
        sends = [
            asgi_driver._http(
                app,
                "POST",
                "/api/v1/demo-write",
                {"content-type": "application/json", "x-capa-tab": f"tab-{number}"},
                [json.dumps({"name": f"본문 {number}"}).encode("utf-8")],
            )
            for number in range(8)
        ]
        return list(await asyncio.gather(*sends))

    answers = asyncio.run(burst())
    assert [answer.status for answer in answers] == [200] * 8
    assert len(calls) == 8 and most[0] == write_gate.PRINT_SLOTS == 1


def test_the_same_body_book_holds_at_most_256_answers(monkeypatch: pytest.MonkeyPatch) -> None:
    """같은 본문 장부(`write_gate.SAME_BODY`)는 끝난 답을 256개까지 든다 — 넘치면 오래된 칸부터
    걷어(다음 부름 머리에서) 그 본문은 다시 쓴다. 창이 길어도 메모리가 늘지 않는다."""
    import asyncio

    book = write_gate.SAME_BODY
    monkeypatch.setattr(book, "keep_seconds", 600.0)
    calls: list[str] = []

    def work(name: str) -> Any:
        async def run() -> Any:
            calls.append(name)
            return _answer(WROTE)

        return run

    async def press(name: str) -> None:
        await book.run(("s", name), work(name))

    async def fill() -> None:
        for number in range(256):
            await press(str(number))

    asyncio.run(fill())
    assert len(calls) == 256
    asyncio.run(press("0"))
    assert len(calls) == 256  # 256 칸은 모두 든다
    asyncio.run(press("256"))
    asyncio.run(press("256"))
    assert calls[-1] == "256" and len(calls) == 257
    asyncio.run(press("0"))
    assert calls[-1] == "0" and len(calls) == 258  # 257 번째가 들어 맨 앞 칸을 걷었다


def test_execution_management_hides_unfinished_cards_for_a_non_developer(
    app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _status, open_body = _get(app, "/api/v1/views/execution-management")
    data = open_body["data"]
    assert [item["screen"] for item in data["areas"]] == [
        "static_capa",
        "execution_management",
        "reference_integrity",
    ]
    assert len(data["subpages"]) == 8 and data["slot"] is not None
    monkeypatch.setattr(
        request_context, "screen_allowed", lambda action: action != "screen.unfinished"
    )
    _status, closed = _get(app, "/api/v1/views/execution-management")
    data = closed["data"]
    assert len(data["subpages"]) == 5 and data["slot"] is None
    dynamic = data["areas"][2]
    assert dynamic["link"] is None and dynamic["help"]


def test_hidden_unfinished_screens_are_refused_by_the_server(
    app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    status, body = _get(app, "/api/v1/views/pending/capa_chatbot")
    assert status == 200 and body["data"]["kind"] == "pending_source"
    status, _ = _get(app, "/api/v1/views/pending/voc")
    assert status == 404
    monkeypatch.setattr(
        request_context, "screen_allowed", lambda action: action != "screen.unfinished"
    )
    for screen in (*pending_view.PENDING_SCREENS, *pending_view.MODULE_SLOT_SCREENS):
        status, body = _get(app, f"/api/v1/views/pending/{screen}")
        assert status == 403, screen
        assert body["message"] == grades.stop_text("screen.unfinished", place="page")
        assert body["data"]["stop"]["home"] == "HOME 으로"


def test_module_routes_follow_the_module_scan(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    _status, body = _get(app, "/api/v1/shell/modules")
    assert body["data"]["box"] is None
    _status, body = _get(app, "/api/v1/views/internal-modules")
    assert body["data"]["blocks"]["internal_modules/body"]["items"] == ["켜진 모듈이 없습니다."]
    monkeypatch.setenv(module_registry.ROOT_ENV_VAR, str(FIXTURE_MODULES))
    module_registry.clear_discovery_cache()
    _status, body = _get(app, "/api/v1/shell/modules")
    box = body["data"]["box"]
    assert box["main"] == "internal_modules" and box["label"] == "현황 요약"
    hrefs = [page["href"] for page in box["pages"]]
    assert "mod-demo_ok-main" in hrefs
    _status, body = _get(app, "/api/v1/views/internal-modules")
    data = body["data"]
    demo = next(item for item in data["modules"] if item["id"] == "demo_ok")
    assert demo["line"] == "데모 모듈 · L0 Lab · 담당 데모 담당"
    assert data["counts"]["help"] == internal_modules_view.OFF_FAILED_HELP
    status, body = _get(app, "/api/v1/admin/modules")
    assert status == 200 and body["data"]["title"].startswith("모듈 상태 · 켜짐 ")
    assert body["data"]["columns"][0] == "모듈"
    monkeypatch.setattr(request_context, "screen_allowed", lambda action: action != "admin.area")
    status, body = _get(app, "/api/v1/admin/modules")
    assert status == 403 and body["error"] == "admin_locked"


def test_the_admin_module_popover_body_carries_the_current_column_form(
    app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """J21 팝오버 몸 — 지금 `status_column_config` 꼴(까닭 넓게 · 마지막 오류 중간 · 회차 시간
    숫자 칸 쉼표)과 환경변수 줄 조각(코드 · `literal_markdown` 막음을 푼 글) · 풍선 · 복사 글."""
    from capa_simulation.components import module_status

    monkeypatch.setenv(module_registry.ROOT_ENV_VAR, str(FIXTURE_MODULES))
    module_registry.clear_discovery_cache()
    status, body = _get(app, "/api/v1/admin/modules")
    assert status == 200
    data = body["data"]
    table = data["table"]
    by_name = {column["name"]: column for column in table["columns"]}
    assert [column["name"] for column in table["columns"]] == list(module_status.COLUMNS)
    assert by_name["까닭"]["width"] == "large" and by_name["마지막 오류"]["width"] == "medium"
    run_time = by_name[module_status.RUN_TIME_COLUMN]
    assert run_time["kind"] == "number" and run_time["align"] == "right"
    index = list(module_status.COLUMNS).index(module_status.RUN_TIME_COLUMN)
    for row in table["rows"]:
        cell = row[index]
        assert cell["text"] == ("" if cell["value"] is None else f"{cell['value']:,}")
    assert len(table["rows"]) == len(data["rows"])
    parts = data["environment_parts"]
    # 막음을 푼 글은 경로를 적은 그대로 싣는다 — Windows 경로의 역슬래시는 나눔이라 남는다.
    assert parts == [
        {"kind": "code", "text": module_registry.ROOT_ENV_VAR},
        {"kind": "text", "text": f" {FIXTURE_MODULES} · "},
        {"kind": "code", "text": module_registry.DISABLED_ENV_VAR},
        {"kind": "text", "text": " 없음"},
    ]
    notice = "".join(part["text"] for part in data["restart_notice_parts"])
    assert notice == "module.json·환경변수를 바꾼 것은 앱을 다시 띄운 뒤 보입니다."
    assert data["copy"].startswith(data["title"])


def test_the_environment_parts_keep_a_windows_module_root_as_written(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """환경변수 줄 조각(지금 팝오버 캡션 `environment_caption` → `inline_parts`)이
    `literal_markdown` 막음만 풀고 Windows 꼴 뿌리(`D:\\a\\_temp\\…` — 역슬래시 · 쌍점 · 밑줄)를
    적은 그대로 싣는다. 리눅스 경로에는 역슬래시가 없어 그 꼴을 흉내 낸다."""
    from types import SimpleNamespace

    from capa_simulation.api.internal_modules_view import inline_parts
    from capa_simulation.components.module_status import environment_caption

    root = r"D:\a\_temp\repo\tests\fixtures\modules"
    monkeypatch.setenv(module_registry.ROOT_ENV_VAR, root)
    scan: Any = SimpleNamespace(disabled_value="demo_off", unknown_disabled=())

    assert inline_parts(environment_caption(scan)) == [
        {"kind": "code", "text": module_registry.ROOT_ENV_VAR},
        {"kind": "text", "text": f" {root} · "},
        {"kind": "code", "text": module_registry.DISABLED_ENV_VAR},
        {"kind": "text", "text": " demo_off"},
    ]


def _registry_blocks(path: str) -> set[str]:
    """지문 등록표에서 이 창구가 내는 덩이 이름(`api.block`)."""
    registry = json.loads((PROJECT_ROOT / "scripts" / "fp_registry.json").read_text("utf-8"))
    return {
        block["api"]["block"]
        for screen in registry["screens"]
        for block in screen["blocks"]
        if (block.get("api") or {}).get("path") == path
    }


def test_module_routes_carry_the_fingerprint_blocks_and_the_module_identity(
    app: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """모듈 켬 회차(F5) — 모듈 창구 셋이 등록표 덩이(사이드바 상자 링크 · Admin 팝오버 표 · 캡션)를
    싣고 머리에 모듈 판 정체(`modules`)를 단다. 모듈 하나를 뺀 뿌리 · 끄는 스위치는 정체가 바뀌고,
    안 켠 판은 정체가 없고 덩이도 없다. 닫힌 단추 글(`/admin/diag` modules.title)도 머리를 단다."""
    import shutil

    status, body = _get(app, "/api/v1/shell/modules")
    assert body["data"]["blocks"] == {} and body["data"]["meta"]["modules"] is None
    monkeypatch.setenv(module_registry.ROOT_ENV_VAR, str(FIXTURE_MODULES))
    monkeypatch.delenv(module_registry.DISABLED_ENV_VAR, raising=False)
    module_registry.clear_discovery_cache()

    _status, body = _get(app, "/api/v1/shell/modules")
    data = body["data"]
    identity = data["meta"]["modules"]
    assert identity == internal_modules_view.root_identity() and identity is not None
    assert set(data["blocks"]) == _registry_blocks("/api/v1/shell/modules")
    links = data["blocks"]["internal_modules/menu.box"]["items"]
    box = data["box"]
    assert links == [
        [box["label"], box["main"]],
        *([page["title"], page["href"]] for page in box["pages"]),
    ]
    _status, body = _get(app, "/api/v1/admin/modules")
    data = body["data"]
    assert data["meta"]["modules"] == identity
    assert set(data["blocks"]) == _registry_blocks("/api/v1/admin/modules")
    assert data["blocks"]["admin_area/modules.table"] == data["table"]
    captions = data["blocks"]["admin_area/modules.captions"]["items"]
    assert captions == [
        "".join(part["text"] for part in data["environment_parts"]),
        "".join(part["text"] for part in data["restart_notice_parts"]),
    ]
    _status, body = _get(app, "/api/v1/views/internal-modules")
    assert body["data"]["meta"]["modules"] == identity
    _status, body = _get(app, "/api/v1/admin/diag")
    assert {"today", "input"} <= set(body["data"]["meta"])
    assert body["data"]["blocks"]["admin_area/diag"]["modules"]["title"] == data["title"]

    # 모듈 하나를 뺀 뿌리 — 정체가 바뀌고 상자 링크에서 그 모듈 화면이 빠진다.
    fewer = tmp_path / "fewer"
    shutil.copytree(FIXTURE_MODULES, fewer, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.rmtree(fewer / "demo_ok")
    monkeypatch.setenv(module_registry.ROOT_ENV_VAR, str(fewer))
    module_registry.clear_discovery_cache()
    _status, body = _get(app, "/api/v1/shell/modules")
    assert body["data"]["meta"]["modules"] not in (None, identity)
    hrefs = [item[1] for item in body["data"]["blocks"]["internal_modules/menu.box"]["items"]]
    assert not [href for href in hrefs if href.startswith("mod-demo_ok-")]

    # 같은 뿌리에 끄는 스위치 — 정체가 바뀐다(사이드바에서 그 모듈이 빠짐).
    monkeypatch.setenv(module_registry.ROOT_ENV_VAR, str(FIXTURE_MODULES))
    monkeypatch.setenv(module_registry.DISABLED_ENV_VAR, "demo_ok")
    module_registry.clear_discovery_cache()
    _status, body = _get(app, "/api/v1/shell/modules")
    assert body["data"]["meta"]["modules"] not in (None, identity)

    # 모두 끈 판 — 상자 · 상자 덩이 없음, Admin 팝오버는 서서 모두 꺼짐을 말한다.
    monkeypatch.setenv(module_registry.DISABLED_ENV_VAR, "*")
    module_registry.clear_discovery_cache()
    _status, body = _get(app, "/api/v1/shell/modules")
    assert body["data"]["box"] is None and body["data"]["blocks"] == {}
    _status, body = _get(app, "/api/v1/admin/modules")
    assert body["data"]["blocks"]["admin_area/modules.table"]["rows"]
    module_registry.clear_discovery_cache()
