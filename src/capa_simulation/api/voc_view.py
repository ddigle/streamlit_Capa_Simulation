# Purpose: 새 서버 VOC 창구 — 글 목록 · 거르기와 글 · 답변 · 완료 · 지우기를 저장소 함수로 낸다.

"""VOC 창구(K01 ~ K05 — 설계 `screens-shell.md` 8장).

- **읽기** `GET /views/voc?category=…&open_only=1&q=…` — 지금 화면(`app_pages/voc.py`)과 같은 저장소
  함수(`list_voc_posts` · `list_voc_replies` — 캐시 없음)로 읽고, 같은 거르기 규칙(`filtered_posts`
  —
  화면 파일의 `_filtered_posts` 와 같은 판정, 시험이 두 벌을 맞댄다)으로 고른다(결정 4 — 거르기는
  서버). 화면은 덩이(`voc/…` — 지문 등록표 id)와 글 줄(`posts`)을 그리기만 한다.
- **쓰기** 넷은 지금 화면 콜백이 부르는 같은 저장소 함수(`create_voc_post` · `create_voc_reply` ·
  `set_voc_post_resolved` · `remove_voc_post` — 모두 `@audited`, 등급 벽은 그 안)를 부른다(결정 1).
  등급은 처리기가 먼저 실제 등급으로 본다(`voc.post` 열람부터 · `voc.manage` 개발자만). 빠른 두 번
  누름은 `Idempotency-Key`(`write_gate`)가 거른다 — 지금 `write_once` 의 몫.
- **거절 자리**는 지금 화면 규칙 그대로다 — 새 글 · 답변의 입력 거절은 그 폼 곁 한 줄(`beside`) +
  FL-04, 그 사이 지운 글은 알림창 · Alarm 만(FL-03), 답변 상자가 서지 않는 거절(거르기에서 빠짐 ·
  목록을 못 읽음)은 FL-04 + 「적어 둔 답변」(`kept` — 화면이 맨 위 칸에 「닫기」 까지 둔다).
- 작성자는 로그인 이름이 아니라 직접 적는 이름이다(지금 화면 그대로 — 통합인증 이름으로 바꾸는 일은
  열린 일).

화면 글은 지금 화면 파일의 글자 그대로를 옮겨 둔 것이다(`TEXTS` — 화면 파일은 import 하면 화면을
그린다). 같은 글인지는 시험(`tests/test_web_voc.py`)이 화면 파일 원문과 맞댄다.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Final, cast

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from capa_simulation.api import write_gate

if TYPE_CHECKING:
    import pandas as pd

VIEW: Final = "voc"
ERROR_CODE: Final = "VO-01"
ERROR_TEXT: Final = "VOC 글을 읽지 못했습니다(시뮬레이션 DB)"

# 화면 글 — 지금 `app_pages/voc.py` 의 글자 그대로(시험이 원문과 맞댄다).
TEXTS: Final[dict[str, str]] = {
    "title": "VOC",
    "new_post": "새 글 쓰기",
    "author": "작성자",
    "author_placeholder": "예: 홍길동 / 제조기술",
    "author_help": (
        "작성자 칸은 로그인과 이어지지 않습니다. 답을 돌려줄 수 있을 만큼만 적어 주세요."
    ),
    "category": "분류",
    "post_title": "제목",
    "post_title_placeholder": "한 줄로 요약해 주세요",
    "post_body": "내용",
    "post_body_placeholder": (
        "어떤 화면에서 무엇을 하려다 무엇이 막혔는지 적어 주시면 답이 빨라집니다."
    ),
    "submit_post": "글 올리기",
    "filter_card": "VOC 필터",
    "filter_category_placeholder": "미선택 시 전체",
    "search": "검색",
    "search_placeholder": "제목·내용·작성자",
    "open_only": "미답변만",
    "no_posts": "아직 올라온 글이 없습니다.",
    "no_match": "조건에 맞는 글이 없습니다.",
    "resolved_badge": "답변 완료",
    "open_badge": "미답변",
    "reply": "답변",
    "reply_placeholder": "답변을 적어 주세요.",
    "submit_reply": "답변 남기기",
    "resolve": "답변 완료로 표시",
    "unresolve": "미답변으로 되돌리기",
    "delete_confirm": "삭제 확인 · 답글까지 함께 사라지며 되돌릴 수 없습니다",
    "delete": "글 삭제",
    "kept_caption": "적어 둔 답변",
    "kept_close": "닫기",
    "kept_close_help": "적어 둔 답변을 지웁니다. 되돌릴 수 없습니다.",
}
# 알림 글 — 같은 화면 파일의 상수 그대로.
POSTED_MESSAGE: Final = "글을 올렸습니다."
REPLIED_MESSAGE: Final = "답변을 남겼습니다."
RESOLVED_MESSAGE: Final = "답변 완료로 표시했습니다."
UNRESOLVED_MESSAGE: Final = "미답변으로 되돌렸습니다."
DELETED_MESSAGE: Final = "글을 지웠습니다."
KEPT_REPLY_WHERE: Final = "적어 둔 답변은 화면 맨 위에 둡니다."
REPLY_NOT_LEFT: Final = "답변을 남기지 못했습니다."
# 입력 칸 길이 · 높이(지금 화면의 `max_chars` · `height`).
LIMITS: Final = {"author": 40, "title": 120, "body": 4000, "reply": 4000}
HEIGHTS: Final = {"body": 140, "reply": 100}


def deleted_message(reply_count: int) -> str:
    """지운 글의 알림 — 지금 `_delete_post` 그대로(누른 화면에서 센 답글 수)."""
    return DELETED_MESSAGE if not reply_count else f"글과 답글 {reply_count}건을 지웠습니다."


def summary_line(total: int, open_count: int, visible: int) -> str:
    return f"전체 {total:,}건 · 미답변 {open_count:,}건 · 지금 보는 글 {visible:,}건"


# --------------------------------------------------------------------------- 거르기 · 줄 짓기
def filtered_posts(
    posts: pd.DataFrame, categories: list[str], open_only: bool, keyword: str
) -> pd.DataFrame:
    """VOC 필터에 드는 글 — 지금 화면 `_filtered_posts` 와 같은 판정(분류 · 미답변만 · 찾기)."""
    visible = posts.copy()
    if categories and not visible.empty:
        visible = visible.loc[visible["category"].isin(categories)]
    if open_only and not visible.empty:
        visible = visible.loc[~visible["resolved"].astype(bool)]
    keyword = keyword.strip()
    if keyword and not visible.empty:
        haystack = (
            visible["title"].astype("string").fillna("")
            + "\n"
            + visible["body"].astype("string").fillna("")
            + "\n"
            + visible["author"].astype("string").fillna("")
        )
        visible = visible.loc[haystack.str.contains(keyword, case=False, regex=False)]
    return visible


def timestamp(value: object) -> str:
    """DuckDB 시각 한 칸 — 지금 화면 `_timestamp` 와 같은 꼴(결측이면 대시 하나)."""
    import pandas as pd

    moment = pd.Timestamp(cast(Any, value))
    if pd.isna(moment):
        return "-"
    return f"{moment:%Y-%m-%d %H:%M}"


def _replies_by_post(replies: pd.DataFrame) -> dict[str, pd.DataFrame]:
    if replies.empty:
        return {}
    return {str(key): frame for key, frame in replies.groupby("post_id", sort=False)}


def post_rows(visible: pd.DataFrame, replies: pd.DataFrame) -> list[dict[str, Any]]:
    """화면이 그릴 글 줄 — 접힌 줄 글(지금 상자 라벨과 같은 차례 · 꼴, 사람이 적은 글은 글자 그대로)
    · 상태 배지 · 본문 · 답글."""
    by_post = _replies_by_post(replies)
    rows: list[dict[str, Any]] = []
    for _, row in visible.iterrows():
        post_id = str(row["post_id"])
        own = by_post.get(post_id, replies.iloc[0:0])
        answered = bool(row["resolved"])
        summary = (
            f"[{row['category']}] {row['title']} · {row['author']} · "
            f"{timestamp(row['created_at'])} · 답변 {len(own)}"
        )
        rows.append(
            {
                "id": post_id,
                "summary": summary,
                "category": str(row["category"]),
                "title": str(row["title"]),
                "author": str(row["author"]),
                "created": timestamp(row["created_at"]),
                "resolved": answered,
                "badge": {
                    "text": TEXTS["resolved_badge"] if answered else TEXTS["open_badge"],
                    "color": "green" if answered else "orange",
                },
                "body": str(row["body"]),
                "replies": [
                    {
                        "id": str(reply["reply_id"]),
                        "author": str(reply["author"]),
                        "created": timestamp(reply["created_at"]),
                        "body": str(reply["body"]),
                    }
                    for _, reply in own.iterrows()
                ],
            }
        )
    return rows


def _filter_of(query: Mapping[str, Any]) -> tuple[list[str], bool, str]:
    from capa_simulation.services.voc_board import VOC_CATEGORIES

    raw = query.get("category")
    picked = raw if isinstance(raw, list) else ([] if raw in (None, "") else [raw])
    categories = [str(item) for item in picked if str(item) in VOC_CATEGORIES]
    open_only = str(query.get("open_only") or "").lower() in ("1", "true", "yes")
    keyword = str(query.get("q") or "")
    return categories, open_only, keyword


def _repository() -> Any:
    from capa_simulation.api.app import database
    from capa_simulation.persistence.cache import get_scenario_repository

    return get_scenario_repository(database())


def board(query: Mapping[str, Any]) -> dict[str, Any]:
    """화면 값 묶음 한 벌 — 덩이 · 글 줄 · 글 · 할 수 있는 동작."""
    from capa_simulation.auth import request_context
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT, data_error_note
    from capa_simulation.components.voc_draft_keeper import (
        DRAFT_STORAGE_KEY,
        RESTORED_ALERT_CODE,
        RESTORED_NOTE,
        RESTORED_SHORT,
    )
    from capa_simulation.components.write_guard import TRAILING_PRESS_SECONDS
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.services.voc_board import VOC_CATEGORIES

    categories, open_only, keyword = _filter_of(query)
    blocks: dict[str, Any] = {f"{VIEW}/title": {"items": [TEXTS["title"]]}}
    data: dict[str, Any] = {
        "texts": TEXTS,
        "limits": LIMITS,
        "heights": HEIGHTS,
        "categories": list(VOC_CATEGORIES),
        # 답변 완료 표시 직후 같은 자리 반대 단추에 닿은 누름을 더블클릭의 둘째로 보는 창(지금
        # `write_guard.pressed_on_replacement`).
        "trailing_press_ms": round(TRAILING_PRESS_SECONDS * 1000),
        "can": {
            "post": request_context.screen_allowed("voc.post"),
            "manage": request_context.screen_allowed("voc.manage"),
        },
        "draft": {
            "storage_key": DRAFT_STORAGE_KEY,
            "restored": {
                "code": RESTORED_ALERT_CODE,
                "kind": "event",
                "level": "info",
                "short": RESTORED_SHORT,
                "full": RESTORED_NOTE,
            },
        },
        "filter": {"category": categories, "open_only": open_only, "q": keyword},
        "posts": [],
        "error": None,
    }
    try:
        repository = _repository()
        posts = repository.list_voc_posts()
        replies = repository.list_voc_replies()
    except BOOTSTRAP_ERRORS as exc:
        message = bootstrap_error_message(exc, markdown=False)
        note = data_error_note(message, code=ERROR_CODE, text=ERROR_TEXT)
        blocks[f"{VIEW}/alerts"] = {"items": [dict(note)]}
        data["error"] = {"code": ERROR_CODE, "mark": MARK_LABEL, "next": MARK_NEXT}
        data["blocks"] = blocks
        return data
    visible = filtered_posts(posts, categories, open_only, keyword)
    open_count = 0 if posts.empty else int((~posts["resolved"].astype(bool)).sum())
    summary = summary_line(len(posts), open_count, len(visible))
    rows = post_rows(visible, replies)
    # 수 한 줄과 빈 목록 한 줄(지금 화면의 상자 밖 캡션 두 줄 — 지문은 둘을 한 덩이로 견준다).
    blocks[f"{VIEW}/summary"] = {"items": [summary]}
    if posts.empty:
        blocks[f"{VIEW}/empty"] = {"items": [TEXTS["no_posts"]]}
        blocks[f"{VIEW}/summary"] = {"items": [summary, TEXTS["no_posts"]]}
    elif visible.empty:
        blocks[f"{VIEW}/empty"] = {"items": [TEXTS["no_match"]]}
        blocks[f"{VIEW}/summary"] = {"items": [summary, TEXTS["no_match"]]}
    else:
        blocks[f"{VIEW}/posts"] = {
            "items": [[row["summary"], row["badge"]["text"]] for row in rows]
        }
    blocks[f"{VIEW}/alerts"] = {"items": []}
    blocks[f"{VIEW}/card.filter"] = {"items": [TEXTS["filter_card"]]}
    data["posts"] = rows
    data["blocks"] = blocks
    return data


# --------------------------------------------------------------------------- 쓰기
def _grade_refusal(action: str, exc: Exception) -> tuple[int, dict[str, Any]]:
    from capa_simulation.auth import grades

    text = (
        grades.SIGNED_OUT_TEXT
        if isinstance(exc, grades.SignInEnded)
        else (grades.refusal_text(action))
    )
    return 403, {
        "error": "grade",
        "message": text,
        "notices": [write_gate.notice("warning", text)],
    }


def _ok(message: str, **extra: Any) -> tuple[int, dict[str, Any]]:
    return 200, {"notices": [write_gate.notice("success", message)], "beside": None, **extra}


def _gone(message: str, kept: str = "") -> tuple[int, dict[str, Any]]:
    """그 사이 지운 글 — 알림창 · Alarm 만(FL-03), 적은 답변은 맨 위 칸에(`_refuse_gone_press`)."""
    text = f"{message} {KEPT_REPLY_WHERE}" if kept.strip() else message
    return 409, {
        "error": "gone",
        "message": text,
        "notices": [write_gate.notice("warning", text)],
        "beside": None,
        "kept": kept if kept.strip() else None,
    }


# 업무 규칙 거절(입력 검증 · 저장소가 받지 않은 글)은 HTTP 오류가 아니라 200 응답의 `refusal`
# 칸이다(생산 계획 · 필요 단축 일정과 같은 꼴 — 지금 화면도 그 자리 글 · 알림창 글일 뿐 화면 오류가
# 아니다). 그 사이 지운 글(409 `gone` — 남의 동작과 겹침) · 요청 꼴(422 `bad_body`) · 등급(403)은
# 4xx 그대로다.
REFUSED: Final = "refused"


def _refusal(text: str) -> dict[str, str]:
    return {"code": REFUSED, "text": text}


def _beside(message: str) -> tuple[int, dict[str, Any]]:
    """그 자리 곁 한 줄 + FL-04(지금 `queue_flash(…, kind="error")` — 칸이 서는 거절)."""
    return 200, {
        "refusal": _refusal(message),
        "notices": [write_gate.notice("error", message)],
        "beside": {"kind": "error", "text": message},
    }


def _boxless(cause: str, reply: str) -> tuple[int, dict[str, Any]]:
    """글은 있는데 답변 상자가 서지 않는 거절 — FL-04 만, 적은 답변은 맨 위 칸
    (`_refuse_boxless_reply`)."""
    place = f" {KEPT_REPLY_WHERE}" if reply.strip() else ""
    text = f"{REPLY_NOT_LEFT}{place} {cause}"
    return 200, {
        "refusal": _refusal(text),
        "notices": [write_gate.notice("error", text)],
        "beside": None,
        "kept": reply if reply.strip() else None,
    }


def _text(body: Mapping[str, Any], name: str) -> str:
    value = body.get(name)
    return value if isinstance(value, str) else ""


def create_post(body: Mapping[str, Any]) -> tuple[int, dict[str, Any]]:
    from capa_simulation.auth import grades
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message

    try:
        grades.require("voc.post")
        post_id = _repository().create_voc_post(
            category=_text(body, "category"),
            title=_text(body, "title"),
            body=_text(body, "body"),
            author=_text(body, "author"),
        )
        write_gate.tab_wrote()
    except grades.REFUSALS as exc:
        return _grade_refusal("voc.post", exc)
    except BOOTSTRAP_ERRORS as exc:
        return _beside(bootstrap_error_message(exc, markdown=False))
    return _ok(POSTED_MESSAGE, post_id=post_id)


def create_reply(post_id: str, body: Mapping[str, Any]) -> tuple[int, dict[str, Any]]:
    from capa_simulation.auth import grades
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.services.voc_board import VocPostGoneError

    reply = _text(body, "body")
    try:
        grades.require("voc.post")
        reply_id = _repository().create_voc_reply(
            post_id=post_id, body=reply, author=_text(body, "author")
        )
        write_gate.tab_wrote()
    except grades.REFUSALS as exc:
        return _grade_refusal("voc.post", exc)
    except VocPostGoneError as exc:
        return _gone(bootstrap_error_message(exc, markdown=False), reply)
    except BOOTSTRAP_ERRORS as exc:
        return _refused_reply(post_id, exc, reply, body.get("filter"))
    return _ok(REPLIED_MESSAGE, reply_id=reply_id)


def _refused_reply(
    post_id: str, refused: Exception, reply: str, view_filter: object
) -> tuple[int, dict[str, Any]]:
    """남지 못한 답변의 자리 — 지금 `_refuse_reply`: 글이 없으면 지운 글, 거르기 안이면 상자 곁,
    밖이거나 목록을 못 읽으면 맨 위 칸."""
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.services.voc_board import VocPostGoneError

    cause = bootstrap_error_message(refused, markdown=False)
    try:
        listed = _repository().list_voc_posts()
    except BOOTSTRAP_ERRORS:
        return _boxless(cause, reply)
    if post_id not in set(listed["post_id"].astype(str)):
        return _gone(bootstrap_error_message(VocPostGoneError(), markdown=False), reply)
    categories, open_only, keyword = _filter_of(
        view_filter if isinstance(view_filter, Mapping) else {}
    )
    shown = filtered_posts(listed, categories, open_only, keyword)
    if post_id in set(shown["post_id"].astype(str)):
        return _beside(cause)
    return _boxless(cause, reply)


def set_resolved(post_id: str, body: Mapping[str, Any]) -> tuple[int, dict[str, Any]]:
    from capa_simulation.auth import grades
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.services.voc_board import VocPostGoneError

    resolved = body.get("resolved")
    if not isinstance(resolved, bool):
        return 422, {"error": "bad_body", "message": "resolved 는 참 · 거짓입니다.", "notices": []}
    try:
        grades.require("voc.manage")
        _repository().set_voc_post_resolved(post_id, resolved=resolved)
        write_gate.tab_wrote()
    except grades.REFUSALS as exc:
        return _grade_refusal("voc.manage", exc)
    except VocPostGoneError as exc:
        return _gone(bootstrap_error_message(exc, markdown=False))
    except BOOTSTRAP_ERRORS as exc:
        return _beside(bootstrap_error_message(exc, markdown=False))
    return _ok(RESOLVED_MESSAGE if resolved else UNRESOLVED_MESSAGE, resolved=resolved)


def delete_post(post_id: str, reply_count: int) -> tuple[int, dict[str, Any]]:
    from capa_simulation.auth import grades
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.services.voc_board import VOC_POST_GONE_ON_DELETE

    try:
        grades.require("voc.manage")
        removed = _repository().remove_voc_post(post_id)
        write_gate.tab_wrote()
    except grades.REFUSALS as exc:
        return _grade_refusal("voc.manage", exc)
    except BOOTSTRAP_ERRORS as exc:
        return _beside(bootstrap_error_message(exc, markdown=False))
    if not removed:
        return _gone(VOC_POST_GONE_ON_DELETE)
    return _ok(deleted_message(reply_count), deleted=True)


# --------------------------------------------------------------------------- 경로
def _query(request: Request) -> dict[str, Any]:
    params = request.query_params
    return {
        "category": params.getlist("category"),
        "open_only": params.get("open_only"),
        "q": params.get("q"),
    }


def view_route(request: Request) -> JSONResponse:
    """GET /views/voc — 화면 값 묶음(DB 폴더가 없으면 503)."""
    from capa_simulation.api import app as api_app
    from capa_simulation.api import calc_entry

    try:
        api_app.database()
    except calc_entry.SourceError as error:
        return api_app.refusal(error.status, error.code, error.message)
    data = board(_query(request))
    data["meta"] = api_app.served_meta()
    return api_app.envelope(data)


async def _write(request: Request, work: Any) -> JSONResponse:
    from capa_simulation.api import app as api_app
    from capa_simulation.api import calc_entry

    try:
        api_app.database()
        body = await write_gate.json_body(request)
    except calc_entry.SourceError as error:
        return api_app.refusal(error.status, error.code, error.message)
    except write_gate.BodyError as error:
        return api_app.refusal(error.status, error.code, error.message)
    status, payload, replayed = await run_in_threadpool(
        write_gate.BOOK.run,
        write_gate.caller_scope(request),
        write_gate.idempotency_key(request),
        lambda: work(body),
    )
    payload = dict(payload)
    payload["replayed"] = replayed
    error_code = payload.pop("error", None)
    message = payload.pop("message", None)
    return write_gate.answer(status, payload, error=error_code, message=message)


async def post_route(request: Request) -> JSONResponse:
    """POST /voc/posts {category, title, body, author}."""
    return await _write(request, create_post)


async def reply_route(request: Request) -> JSONResponse:
    """POST /voc/posts/{id}/replies {body, author, filter}."""
    post_id = str(request.path_params["post_id"])
    return await _write(request, lambda body: create_reply(post_id, body))


async def resolve_route(request: Request) -> JSONResponse:
    """PATCH /voc/posts/{id} {resolved}."""
    post_id = str(request.path_params["post_id"])
    return await _write(request, lambda body: set_resolved(post_id, body))


async def delete_route(request: Request) -> JSONResponse:
    """DELETE /voc/posts/{id}?reply_count=n — 답글 수는 누른 화면이 센 값(알림 글에만 쓴다)."""
    post_id = str(request.path_params["post_id"])
    raw = request.query_params.get("reply_count", "0")
    count = int(raw) if raw.isdigit() else 0
    return await _write(request, lambda _body: delete_post(post_id, count))


ROUTES: Final = [
    Route("/views/voc", view_route, methods=["GET"]),
    Route("/voc/posts", post_route, methods=["POST"]),
    Route("/voc/posts/{post_id}/replies", reply_route, methods=["POST"]),
    Route("/voc/posts/{post_id}", resolve_route, methods=["PATCH"]),
    Route("/voc/posts/{post_id}", delete_route, methods=["DELETE"]),
]
