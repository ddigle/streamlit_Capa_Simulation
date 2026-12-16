# Purpose: 새 서버 시나리오 관리 「Capa 시나리오」 탭 창구 — 목록 · 공식 지정 · 점검 · 파생을 낸다.

"""시나리오 관리 › Capa 시나리오 창구(React 판 시험 빌드 — 결정 1 · 4 · 7 · 9).

지금 화면(`components/scenario_management.py` — 화면 조각)은 판정 · 저장 흐름을 회차 안에 둔다. 새
서버는 **같은 저장소 · 서비스 함수**를 부르고(지금 화면에 다시 잇지 않는다 — 결정 1), 글은 지금
함수 · 상수를 그대로 쓴다(두 벌을 두지 않는다 — 결정 4). 화면 조각의 순수 함수(`_scenario_facts` ·
`_short_time` · `_parent_label` · 글 함수)는 그 모듈에서 들여 쓴다 — 그 모듈은 들일 때
그리지 않는다.

- **연 시나리오 · 고른 리비전 · 목록 초안은 브라우저 값**이다(결정 7 · 아침 물음 Q2 권장 「가」). 이
  창구는 초안을 받아 지금 저장본에 맞추고(`reconcile`) 막힘 · 수 · 표 줄을 짓는다 — 서버는 초안을
  들지 않는다.
- **올라와 있는 리비전**은 요청 `source` 다(`calc_entry` — 빈 값 = 최신 공식버전). 「불러오기」 는
  쓰기가 아니라 브라우저가 고른 리비전을 바꾸는 일이고, 이 창구는 그 전에 막힘 까닭
  (`revision_block_reason`) · 프리셋 조회기간을 준다(`/scenario-mgmt/activation`).
- **쓰기**(공식 지정 · 목록 저장 · 복제 · 연도 Shift · 보관 · 되살리기)는 지금 화면이 부르는 저장소
  함수 그대로다. 등급 벽은 저장소 감사 표지(`@audited`)가 실제 등급으로 선다 — 화면 등급
  칸(`ui.can`)은 단추를 숨길 뿐이다. 뒤처리는 지금 화면이 비우는 프로세스 캐시를 같이
  비운다(세션 칸 비우기는
  브라우저 몫).
- 계산에 닿는 판정(공식 지정 · 복제 · 연도 Shift · 점검)은 지금 판정 함수(`capacity_gate`)를 처리기
  안에서 들여 부른다 — 세션 없이 돈다(`calc_entry` 머리말의 Streamlit 몫과 같은 사정).

**시험 빌드의 가정**(반환 assumptions 와 같음): 서버 편집본이 아직 없어 「복제」 의 원본은 올라와
있는 리비전 그대로(미저장 편집 없음), 「변경을 버리고 불러오기」 확인은 서지 않는다(버릴
편집이 없다).
요청 번호(겹침 막기)는 단추를 누르는 동안 잠그는 것으로 갈음한다(1-3 표 「요청 번호」 는 다음 판).
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from capa_simulation.api.write_gate import idempotent, once_per_body, tab_wrote

if TYPE_CHECKING:
    from capa_simulation.persistence.models import (
        OfficialReleaseSummary,
        RevisionSummary,
        ScenarioSummary,
    )
    from capa_simulation.persistence.repository import DuckDBScenarioRepository
    from capa_simulation.services.scenario_list_edits import ListDraft, SavedList

VIEW: Final = "scenario_management"
TITLE: Final = "시나리오 관리"
CAPA_TAB: Final = "Capa 시나리오"

# 목록 표 · 리비전 표 칸(지금 브라우저 표 `list.js` 머리 그대로 — 차례 · 이름).
LIST_COLUMNS: Final = (
    ("name", "시나리오명"),
    ("latest", "최신"),
    ("official", "공식버전"),
    ("updated", "최근 수정"),
)
REVISION_COLUMNS: Final = (
    ("no", "r"),
    ("name", "리비전명"),
    ("status", "상태"),
    ("memo", "메모"),
    ("created", "만든 때"),
    ("parent", "부모"),
)
HISTORY_COLUMNS: Final = (
    ("release_no", "공식버전"),
    ("scenario", "시나리오"),
    ("revision", "리비전"),
    ("published_at", "지정시각"),
    ("release_name", "공식버전명"),
)
MAX_DRAFT_BYTES: Final = 256_000


class Refused(Exception):
    """창구 거절 — 상태 코드 · 코드 · 사람이 읽는 글(지금 화면 글)."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


# --------------------------------------------------------------------------- 바탕
def _database() -> str:
    from capa_simulation.api import app

    return app.database()


def _repository() -> DuckDBScenarioRepository:
    from capa_simulation.persistence.cache import get_scenario_repository

    return get_scenario_repository(_database())


def _envelope(data: Any, *, status: int = 200) -> JSONResponse:
    from capa_simulation.api import app

    return app.envelope(data, status=status)


def _refusal(status: int, code: str, message: str) -> JSONResponse:
    from capa_simulation.api import app

    return app.refusal(status, code, message)


def _loaded(request: Request) -> Any:
    """요청 `source` 의 올라와 있는 리비전(`calc_entry.CalcSource`) — 공식버전이 없으면 None."""
    from capa_simulation.api import calc_entry

    ref = calc_entry.parse_source(request.query_params.get("source"))
    try:
        return calc_entry.open_source(_database(), ref)
    except calc_entry.NoRevision:
        return None


def _handled(handler: Any) -> Any:
    """처리기 감싸기 — 거절 · 등급 벽 거절(403) · 계산 입구 오류 · 저장소 준비 오류를 봉투
    거절로."""

    def run(request: Request) -> Response:
        from capa_simulation.api import calc_entry
        from capa_simulation.api.react_words import react_words
        from capa_simulation.api.write_gate import refusal_parts
        from capa_simulation.auth import grades
        from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message

        try:
            result: Response = handler(request)
            return result
        except Refused as error:
            return _refusal(error.status, error.code, error.message)
        except grades.REFUSALS as error:
            # 저장소 벽(`@audited`)의 거절 — 감사 줄은 벽이 남겼다. 다른 쓰기 창구처럼 403 봉투로.
            # 등급 거절 글은 지금 앱과 함께 쓴다 — 보관함 단추를 새 화면 이름으로.
            code, message = refusal_parts(error)
            return _refusal(403, code, react_words(message))
        except calc_entry.SourceError as error:
            return _refusal(error.status, error.code, error.message)
        except BOOTSTRAP_ERRORS as error:
            return _refusal(503, "store_unavailable", bootstrap_error_message(error))

    run.__name__ = getattr(handler, "__name__", "handler")
    return run


async def _body(request: Request) -> dict[str, Any]:
    raw = await request.body()
    if len(raw) > MAX_DRAFT_BYTES:
        raise Refused(413, "too_large", "보낸 값이 너무 큽니다.")
    try:
        parsed = json.loads(raw or b"{}")
    except ValueError as error:
        raise Refused(422, "bad_json", "JSON 이 아닙니다.") from error
    if not isinstance(parsed, dict):
        raise Refused(422, "bad_json", "JSON 객체가 아닙니다.")
    return parsed


def _posting(handler: Any) -> Any:
    """쓰기 · 초안 창구 — 본문을 읽고 처리는 스레드 풀 일꾼 하나에서(스레드 로컬이 섞이지 않게 —
    `api/app.py` 머리말)."""
    from starlette.concurrency import run_in_threadpool

    async def route(request: Request) -> Response:
        try:
            body = await _body(request)
        except Refused as error:
            return _refusal(error.status, error.code, error.message)

        def call(inner: Request) -> Response:
            # 사용자가 고칠 수 있는 거절(빈 칸 · 계산 검사 · 남이 먼저 바꿈 · 겹친 이름)은 200 과
            # 함께 `refused` 로 돌려준다 — 화면이 그 글을 곁 거부로 그리고, 브라우저 콘솔에 「요청
            # 실패」 가 남지 않는다. 꼴이 틀린 요청(JSON 아님 · 너무 큼)만 4xx 다.
            try:
                result: Response = handler(inner, body)
            except Refused as error:
                return _envelope(
                    {
                        "refused": {
                            "code": error.code,
                            "message": error.message,
                            "status": error.status,
                        }
                    }
                )
            return result

        answer: Response = await run_in_threadpool(_handled(call), request)
        return answer

    route.__name__ = getattr(handler, "__name__", "route")
    # 같은 열쇠의 둘째 요청은 쓰지 않고 첫 답을 받는다(`write_gate.idempotent` — 복제 · 지우기 ·
    # 공식 지정 등 쓰기의 빠른 두 번 누름).
    return idempotent(route)


def _text(body: Mapping[str, Any], name: str, *, required: bool = False) -> str:
    value = body.get(name, "")
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise Refused(422, f"bad_{name}", f"{name} 칸은 글이어야 합니다.")
    if required and not value:
        raise Refused(422, f"missing_{name}", f"{name} 칸이 없습니다.")
    return value


def _can(action: str) -> bool:
    from capa_simulation.auth import request_context

    return request_context.screen_allowed(action)


def _notice(kind: str, text: str, **extra: Any) -> dict[str, Any]:
    """동작 결과 한 줄 — 화면이 알림창(사건 알림)으로 낸다(UI-NTF-03). 글은 서버가 짓는다."""
    return {"kind": kind, "text": text, **extra}


def _plain(markdown: str) -> str:
    """지금 화면은 마크다운 원문을 알림창에 낸다 — 새 화면은 평문이라 막은 글자(`\\~` 따위)를
    푼다(`alerts.plain_text` 와 같은 규칙)."""
    from capa_simulation import alerts

    lines = [alerts.plain_text(line) for line in markdown.splitlines()]
    return "\n".join(line for line in lines if line)


# --------------------------------------------------------------------------- 표 줄
def scenario_facts(
    scenarios: Sequence[ScenarioSummary], releases: Sequence[OfficialReleaseSummary]
) -> Mapping[str, Any]:
    """목록 표 값 칸 — 지금 화면 함수 그대로(`_scenario_facts`)."""
    from capa_simulation.components.scenario_management import _scenario_facts

    return _scenario_facts(scenarios, releases)


def revision_facts(
    repository: DuckDBScenarioRepository,
    revisions: Sequence[RevisionSummary],
    releases: Sequence[OfficialReleaseSummary],
    *,
    loaded_revision_id: str | None,
) -> list[Any]:
    """리비전 표 줄 — 지금 화면 `_revision_facts` 와 같은 규칙. 「올라와 있음」 은 세션 대신 요청이
    고른 리비전으로 본다."""
    from capa_simulation.components.scenario_management import _parent_label, _short_time
    from capa_simulation.services.scenario_list_edits import RevisionFacts, revision_status_label

    number_by_id = {revision.revision_id: revision.revision_no for revision in revisions}
    release_by_revision: dict[str, int] = {}
    for release in releases:
        release_by_revision.setdefault(release.revision_id, release.release_no)
    virtual_counts = repository.count_virtual_products(list(number_by_id))
    return [
        RevisionFacts(
            revision_id=revision.revision_id,
            no=revision.revision_no,
            name=revision.revision_name,
            status=revision_status_label(
                release_by_revision.get(revision.revision_id),
                loaded=revision.revision_id == loaded_revision_id,
                virtual_count=virtual_counts.get(revision.revision_id, 0),
            ),
            memo=(revision.note or "").replace("\n", " "),
            created=_short_time(revision.created_at),
            parent=_parent_label(revision.parent_revision_id, number_by_id),
        )
        for revision in revisions
    ]


def seed_pick(
    opened: str,
    picked: str | None,
    revision_ids: Sequence[str],
    *,
    loaded: tuple[str, str] | None,
) -> str | None:
    """리비전 표의 고름 씨앗(`_seed_revision_pick` 의 규칙 — 회차 기록 칸 없이).

    지금 보는 시나리오(올라와 있는 시나리오)면 올라와 있는 리비전이, 다른 시나리오는 최신 리비전이
    처음 골라진다. 브라우저가 고른 리비전(`picked`)이 그 시나리오의 리비전이면 그대로다 — 「올라와
    있는 리비전이 바뀌면 다시 고른다」 는 브라우저가 고름을 지우는 것으로 한다(불러오기 뒤)."""
    if picked in revision_ids:
        return picked
    if loaded is not None and loaded[0] == opened and loaded[1] in revision_ids:
        return loaded[1]
    return revision_ids[0] if revision_ids else None


def _cells(row: Mapping[str, Any], columns: Sequence[tuple[str, str]]) -> list[dict[str, Any]]:
    return [
        {"value": row.get(name, ""), "text": str(row.get(name, "") or "")} for name, _ in columns
    ]


def _table(rows: Sequence[Mapping[str, Any]], columns: Sequence[tuple[str, str]]) -> dict[str, Any]:
    return {
        "columns": [{"name": name, "label": label} for name, label in columns],
        "rows": [_cells(row, columns) for row in rows],
    }


def saved_list(
    repository: DuckDBScenarioRepository,
    scenarios: Sequence[ScenarioSummary],
    releases: Sequence[OfficialReleaseSummary],
    draft: ListDraft,
) -> SavedList:
    """지금 저장본 — 지금 화면 `_read_saved` 그대로."""
    from capa_simulation.components.scenario_management import _read_saved

    return _read_saved(repository, scenarios, releases, draft)


def parse_draft(raw: object) -> ListDraft:
    """브라우저가 든 목록 초안(이름 고침 · 차례 · 연 줄 · 고른 리비전) → `ListDraft`.

    꼴: `{scenarios: {id: {seen, text}}, revisions: {id: {seen, text}}, order: [id]|null,
    order_base: [id]|null, opened, picked}`. 새 이름은 앞뒤 공백을 뗀다(`fold_ops` 와 같다)."""
    from capa_simulation.services.scenario_list_edits import ListDraft, NameEdit

    if raw is None:
        return ListDraft()
    if not isinstance(raw, Mapping):
        raise Refused(422, "bad_draft", "목록 초안 꼴이 아닙니다.")

    def names(value: object) -> dict[str, NameEdit]:
        if value is None:
            return {}
        if not isinstance(value, Mapping):
            raise Refused(422, "bad_draft", "이름 고침 꼴이 아닙니다.")
        out: dict[str, NameEdit] = {}
        for key, edit in value.items():
            if not isinstance(edit, Mapping):
                raise Refused(422, "bad_draft", "이름 고침 꼴이 아닙니다.")
            seen, text = edit.get("seen"), edit.get("text")
            if not isinstance(seen, str) or not isinstance(text, str):
                raise Refused(422, "bad_draft", "이름 고침 꼴이 아닙니다.")
            out[str(key)] = NameEdit(seen=seen, text=text.strip())
        return out

    def ids(value: object) -> tuple[str, ...] | None:
        if value is None:
            return None
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise Refused(422, "bad_draft", "차례 꼴이 아닙니다.")
        return tuple(value)

    opened = raw.get("opened")
    picked = raw.get("picked")
    return ListDraft(
        scenarios=names(raw.get("scenarios")),
        revisions=names(raw.get("revisions")),
        order=ids(raw.get("order")),
        order_base=ids(raw.get("order_base")),
        opened=opened if isinstance(opened, str) else None,
        picked=picked if isinstance(picked, str) else None,
    )


def draft_json(draft: ListDraft) -> dict[str, Any]:
    """맞춘 초안을 브라우저 꼴로 돌려준다(`parse_draft` 의 짝)."""
    return {
        "scenarios": {k: {"seen": v.seen, "text": v.text} for k, v in draft.scenarios.items()},
        "revisions": {k: {"seen": v.seen, "text": v.text} for k, v in draft.revisions.items()},
        "order": None if draft.order is None else list(draft.order),
        "order_base": None if draft.order_base is None else list(draft.order_base),
        "opened": draft.opened,
        "picked": draft.picked,
    }


def list_payload(
    repository: DuckDBScenarioRepository,
    draft: ListDraft,
    *,
    loaded: tuple[str, str] | None,
) -> dict[str, Any]:
    """목록 관리 재료 한 벌 — 맞춘 초안 · 시나리오 표 · 연 시나리오의 리비전 표 · 저장 전 변경 · 수.

    지금 화면 `_settle_list_draft` · `_render_list_management` · `_render_detail` 이 회차마다 짓는
    것과 같은 함수 차례다. 덩이 이름은 지문 등록표 id 다."""
    from capa_simulation.components.scenario_management import LIST_RULES, _short_time
    from capa_simulation.services.korean_particle import object_particle
    from capa_simulation.services.scenario_list_edits import (
        change_counts,
        changes_payload,
        list_problems,
        reconcile,
        revisions_payload,
        scenarios_payload,
    )

    scenarios = repository.list_scenarios()
    releases = repository.list_official_releases()
    saved = saved_list(repository, scenarios, releases, draft)
    fitted = reconcile(draft, saved, preferred_open=None if loaded is None else loaded[0])
    settled = fitted.draft
    revisions: list[RevisionSummary] = []
    summary = next((item for item in scenarios if item.scenario_id == settled.opened), None)
    if summary is not None:
        revisions = list(repository.list_revisions(summary.scenario_id))
        picked = seed_pick(
            summary.scenario_id,
            settled.picked,
            [item.revision_id for item in revisions],
            loaded=loaded,
        )
        settled = replace(settled, picked=picked)
    problems = list_problems(settled, saved, LIST_RULES)
    counts = change_counts(settled, saved, problems)
    facts = scenario_facts(scenarios, releases)
    listed = scenarios_payload(settled, saved, problems, facts)
    blocks: dict[str, Any] = {
        f"{VIEW}/list": {
            **_table(listed["rows"], LIST_COLUMNS),
            "ids": [row["id"] for row in listed["rows"]],
            "marks": [
                {key: row[key] for key in ("saved", "place", "problem") if key in row}
                for row in listed["rows"]
            ],
            "codes": {item.scenario_id: item.source_simulation_code for item in scenarios},
            "orderToken": listed["orderToken"],
            "open": listed["open"],
        }
    }
    if summary is not None:
        payload = revisions_payload(
            settled,
            owner=summary.scenario_id,
            title=summary.scenario_name,
            sub=f"{summary.source_simulation_code} · {_short_time(summary.updated_at)}",
            facts=revision_facts(
                repository,
                revisions,
                releases,
                loaded_revision_id=None if loaded is None else loaded[1],
            ),
            problems=problems,
        )
        blocks[f"{VIEW}/revisions"] = {
            **_table(payload["rows"], REVISION_COLUMNS),
            "ids": [row["id"] for row in payload["rows"]],
            "marks": [
                {key: row[key] for key in ("saved", "problem") if key in row}
                for row in payload["rows"]
            ],
            "owner": payload["owner"],
            "title": payload["title"],
            "sub": payload["sub"],
            "picked": payload["picked"],
            # 보관 확인 체크 글(지금 `_render_archive` — 「이름」을 보관합니다).
            "archive_confirm": f"{summary.scenario_name}"
            f"{object_particle(summary.scenario_name)} 보관합니다",
        }
    latest = releases[0] if releases else None
    return {
        "blocks": blocks,
        # 최신 공식버전의 시나리오는 보관을 잠근다 — 그린 때의 최신 공식으로 미리 말한다
        # (`_render_archive`).
        "official_lock": None
        if latest is None
        else {
            "scenario_id": latest.scenario_id,
            "help": f"지금 최신 공식버전(v{latest.release_no})의 시나리오라 보관할 수 없습니다.",
        },
        "draft": draft_json(settled),
        "gone": fitted.gone,
        "changes": changes_payload(settled, saved, problems, counts),
        "pending": counts.scenario + counts.order + counts.revision,
        "official": releases[0].release_no if releases else 0,
        "active_count": len(scenarios),
    }


# --------------------------------------------------------------------------- 화면 값 묶음
def screen_texts() -> dict[str, Any]:
    """화면 글 — 지금 화면 상수 그대로(결정 4). 상수가 없는 단추 글은 화면 조각의 글을 옮겨 적고
    시험이 그 글이 조각 원문에 있는지 맞댄다(`tests/test_web_scenario_mgmt.py`)."""
    from capa_simulation.api.react_words import ARCHIVE_RESTORE_LABEL
    from capa_simulation.api.scenario_derive import derive_texts
    from capa_simulation.components import scenario_management as sm
    from capa_simulation.components.scenario_input_check import (
        EMPTY_REVISIONS,
        GO_LOADS_HELP,
        RULES_EMPTY_HELP,
        WIDE_TITLE,
    )
    from capa_simulation.components.scenario_transform import DERIVED_SAVE_HELP
    from capa_simulation.components.scenario_year_shift import YEARS_HELP, ZERO_SHIFT_HELP

    return {
        "load": "선택한 리비전 불러오기",
        "official": "공식으로 지정…",
        "archive": "보관…",
        "archive_run": "보관 실행",
        "archive_locked": ":material/block: 공식버전이라 보관 막힘",
        "revision_pick_help": sm.REVISION_PICK_HELP,
        "archive_effect_help": sm.ARCHIVE_EFFECT_HELP,
        "archive_lock_help": sm.ARCHIVE_LOCK_HELP,
        "delete_lock_help": sm.DELETE_LOCK_HELP,
        "delete_run": sm.DELETE_BUTTON_LABEL,
        "restore": ARCHIVE_RESTORE_LABEL,
        "archived_label": "보관본",
        "archived_empty": "보관된 시나리오가 없습니다.",
        "list_empty": "저장된 시나리오가 없습니다.",
        "no_revisions": "이 시나리오에 저장된 리비전이 없습니다.",
        "official_title": "공식버전 지정",
        "official_now": "지금 공식",
        "official_next": "새 공식",
        "official_none": "없음",
        "official_name": "공식버전명",
        "official_note": "공식 지정 메모",
        "official_submit": "선택 리비전을 공식버전으로 지정",
        "official_confirm": "가상 제품이 포함된 것을 확인했습니다",
        "official_confirm_help": sm.OFFICIAL_CONFIRM_HELP,
        "same_as_official": sm.SAME_AS_OFFICIAL_LINE,
        "same_as_official_help": sm.SAME_AS_OFFICIAL_HELP,
        "official_spinner": "공식버전으로 지정할 수 있는지 Capa 계산을 확인하는 중입니다...",
        "discard": sm.DISCARD_LABEL,
        "save_changes": "변경 저장",
        "clone_fields": {
            "name": "시나리오명",
            "source_code": "원천 시뮬레이션 코드",
            "source_name": "원천 시뮬레이션명",
            "revision_name": "초기 리비전명",
            "note": "메모",
        },
        "clone_source_help": sm.CLONE_SOURCE_NOTE,
        "clone_revision_default": sm.CLONE_REVISION_NAME_DEFAULT,
        "clone_submit": "신규 시나리오 저장",
        "clone_spinner": "지금 편집본을 새 시나리오로 복제하는 중입니다...",
        "shift_years": "이동할 연수",
        "shift_years_help": YEARS_HELP,
        "shift_zero_help": ZERO_SHIFT_HELP,
        "shift_before": "이동 전 월 범위",
        "shift_after": "이동 후 월 범위",
        "shift_compare": "12개 월표 전후 비교",
        "derived_name": "새 시나리오 이름",
        "derived_note": "추가 메모",
        "derived_submit": "새 시나리오로 저장",
        "derived_help": DERIVED_SAVE_HELP,
        "derived_provenance": "저장될 출처 메모",
        "derived_spinner": "저장 전에 결과의 Capa 계산을 검사하는 중입니다...",
        "source_scenario": "이동할 시나리오",
        "source_revision": "이동할 리비전",
        "source_placeholder": "저장된 시나리오 선택",
        "source_revision_help": (
            "지금 올라와 있는 시나리오는 올라와 있는 리비전, 나머지는 최신 리비전을 먼저 "
            "고릅니다. 저장하지 않은 편집은 들어가지 않습니다."
        ),
        "check_empty": EMPTY_REVISIONS,
        "check_go_loads_help": GO_LOADS_HELP,
        "check_rules_empty_help": RULES_EMPTY_HELP,
        "check_wide": WIDE_TITLE,
        "check_spinner": "고른 리비전의 전체 기간 계산을 점검하는 중입니다...",
        "next_wave": "이 작업은 다음 웨이브에서 옮깁니다.",
        **derive_texts(),
    }


def page_alerts(repository: DuckDBScenarioRepository, *, active_count: int) -> list[dict[str, Any]]:
    """탭 머리 상태 알림 — 공식버전 없음(`SC-01`, 지금 화면 `_report_missing_official` 와 같은
    갈래)."""
    from capa_simulation.api.react_words import react_note
    from capa_simulation.page_bootstrap import missing_official_note

    official = repository.latest_official_release()
    missing: Any = None
    if official is None:
        missing = "none"
        if active_count == 0:
            listed = bool(repository.list_scenarios(include_archived=True))
            missing = "archived_only" if listed else "empty"
    # 보관본만 남은 갈래의 글은 지금 앱과 함께 쓴다 — 보관함 단추를 새 화면 이름으로.
    note = dict(react_note(missing_official_note(missing)))
    note["page"], note["href"] = TITLE, "scenario_management"
    return [note]


def _modes(repository: DuckDBScenarioRepository) -> list[str]:
    from capa_simulation.components.scenario_extra_overlay import EXTRA_OVERLAY_MODE
    from capa_simulation.components.scenario_management import (
        CLONE_MODE,
        MODES,
        _has_active_extra_process,
    )

    has_extra = _has_active_extra_process(repository)
    return [
        mode
        for mode in MODES
        if (mode != CLONE_MODE or _can("scenario.create"))
        and (mode != EXTRA_OVERLAY_MODE or has_extra)
    ]


def _ui(repository: DuckDBScenarioRepository) -> dict[str, Any]:
    from capa_simulation.components.scenario_management import SIDE_CHANGES, SIDES
    from capa_simulation.components.scenario_management_tabs import (
        AUTO_UPDATE_TAB,
        CAPA_SCENARIO_TAB,
        EQUIPMENT_SCENARIO_TAB,
        QUERY_TAB,
    )

    tabs = [CAPA_SCENARIO_TAB, EQUIPMENT_SCENARIO_TAB]
    if _can("scenario.db_register"):
        tabs.append(QUERY_TAB)
    if _can("auto_update.view"):
        tabs.append(AUTO_UPDATE_TAB)
    return {
        "tabs": tabs,
        "modes": _modes(repository),
        "sides": [side for side in SIDES if side != SIDE_CHANGES or _can("scenario.list_edit")],
        "can": {
            "list_edit": _can("scenario.list_edit"),
            "official": _can("official.publish"),
            "archive": _can("scenario.archive"),
            "delete": _can("scenario.delete"),
            "create": _can("scenario.create"),
        },
        "texts": screen_texts(),
    }


def view_route(request: Request) -> Response:
    """시나리오 관리 화면 값 묶음 — 제목 · 탭 알림 · 목록 표 · 연 시나리오의 리비전 표 · 등급 칸.

    질의 `opened` · `picked` 는 브라우저가 연 줄 · 고른 리비전(빈 값이면 올라와 있는 시나리오 · 씨앗
    규칙). 목록 초안(이름 · 차례 고침)은 `POST /scenario-mgmt/list` 가 받는다 — 이 창구는 고친 것
    없는 그림이다(첫 진입 · 지문 대조)."""
    from capa_simulation.api import app
    from capa_simulation.services.scenario_list_edits import ListDraft

    loaded_source = _loaded(request)
    loaded = (
        None if loaded_source is None else (loaded_source.scenario_id, loaded_source.revision_id)
    )
    repository = _repository()
    query = request.query_params
    draft = ListDraft(opened=query.get("opened") or None, picked=query.get("picked") or None)
    listed = list_payload(repository, draft, loaded=loaded)
    blocks = {
        f"{VIEW}/title": {"items": [TITLE]},
        f"{VIEW}/alerts": {"items": page_alerts(repository, active_count=listed["active_count"])},
        **listed["blocks"],
    }
    data = {
        "blocks": blocks,
        "draft": listed["draft"],
        "changes": listed["changes"],
        "pending": listed["pending"],
        "official_lock": listed["official_lock"],
        "ui": _ui(repository),
        "loaded": None
        if loaded_source is None
        else {
            "scenario_id": loaded_source.scenario_id,
            "revision_id": loaded_source.revision_id,
            "scenario_name": loaded_source.scenario_name,
            "revision_no": loaded_source.revision_no,
        },
        "meta": {**app.served_meta(), "revision": None if loaded is None else loaded[1]},
    }
    return _envelope(data)


def list_route(request: Request, body: Mapping[str, Any]) -> Response:
    """목록 초안 맞추기(`POST /scenario-mgmt/list`) — 상태 없는 읽기. 받은 초안을 지금 저장본에
    맞추고 표 줄 · 막힘 · 수 · 「저장 전 변경」 을 돌려준다."""
    loaded_source = _loaded(request)
    loaded = (
        None if loaded_source is None else (loaded_source.scenario_id, loaded_source.revision_id)
    )
    listed = list_payload(_repository(), parse_draft(body.get("draft")), loaded=loaded)
    return _envelope(
        {
            "blocks": listed["blocks"],
            "draft": listed["draft"],
            "changes": listed["changes"],
            "pending": listed["pending"],
            "gone": listed["gone"],
            "official_lock": listed["official_lock"],
        }
    )


# --------------------------------------------------------------------------- 목록 저장
def list_save_route(request: Request, body: Mapping[str, Any]) -> Response:
    """「변경 저장」 — 시나리오명 · 차례 · 리비전명을 한 트랜잭션으로(지금 `_save_list_edits`
    차례)."""
    from capa_simulation.components.scenario_management import (
        _refused_lines,
        list_saved_message,
        refused_edits_message,
    )
    from capa_simulation.persistence.repository import BatchEditRefused
    from capa_simulation.services.scenario_list_edits import (
        cleared,
        has_edits,
        reconcile,
        save_plan,
        without_edits,
    )

    draft = parse_draft(body.get("draft"))
    if not has_edits(draft):
        return _envelope({"saved": False, "notices": [_notice("info", "고친 것이 없습니다.")]})
    repository = _repository()
    saved = saved_list(repository, repository.list_scenarios(), (), draft)
    settled = reconcile(draft, saved)
    plan = save_plan(settled.draft, saved)
    if not plan.writes:
        return _envelope(
            {
                "saved": False,
                "draft": draft_json(cleared(draft)),
                "notices": [_notice("info", "고친 것이 없습니다.")],
            }
        )
    try:
        repository.apply_scenario_list_edits(
            plan.scenario_renames,
            plan.order,
            expected_order=plan.order_base,
            revision_renames=plan.revision_renames,
        )
        tab_wrote()
    except BatchEditRefused as exc:
        kept = without_edits(draft, exc.moved_names)
        if any(row_id is None for row_id, _ in exc.problems):
            kept = replace(kept, order=None, order_base=None)
        message = refused_edits_message(
            _refused_lines(exc, settled.draft, saved), reloaded=bool(exc.moved_names)
        )
        return _envelope(
            {
                "saved": False,
                "draft": draft_json(kept),
                "notices": [_notice("error", _plain(message), place="beside")],
            }
        )
    _after_list_save(plan)
    message = list_saved_message(
        len(plan.scenario_names()),
        reordered=plan.order is not None,
        revision_count=len(plan.revision_names()),
    )
    return _envelope(
        {
            "saved": True,
            "draft": draft_json(cleared(draft)),
            "notices": [_notice("success", _plain(message), place="beside")],
        }
    )


def _after_list_save(plan: Any) -> None:
    """저장 뒤 프로세스 캐시 — 지금 `_after_list_save` 의 프로세스 몫(세션 이름표는 브라우저)."""
    from capa_simulation.persistence.cache import (
        clear_global_comparison_scenario_cache,
        clear_global_main_cases_cache,
        clear_scenario_snapshot_cache,
    )

    if plan.scenario_names() or plan.revision_names():
        clear_scenario_snapshot_cache()
        clear_global_main_cases_cache()
    if plan.scenario_names():
        clear_global_comparison_scenario_cache()
    _forget_rechecks()


def _forget_rechecks() -> None:
    """계산 입구의 30초 칸(공식버전 · 최신 번호)을 비운다 — 이 서버의 쓰기는 다음 요청이 곧바로
    본다(지금 화면이 쓰기 뒤 `forget_intro_summary_check` 로 하는 일과 같은 뜻)."""
    from capa_simulation.api import calc_entry

    calc_entry._RECHECK.forget()


# --------------------------------------------------------------------------- 리비전 · 불러오기
@_handled
def revisions_route(request: Request) -> Response:
    """연 시나리오의 리비전 표(`GET /scenario-mgmt/revisions?scenario=&picked=`)."""
    from capa_simulation.services.scenario_list_edits import ListDraft

    loaded_source = _loaded(request)
    loaded = (
        None if loaded_source is None else (loaded_source.scenario_id, loaded_source.revision_id)
    )
    query = request.query_params
    scenario = query.get("scenario") or ""
    if not scenario:
        raise Refused(422, "missing_scenario", "시나리오를 고르세요.")
    draft = ListDraft(opened=scenario, picked=query.get("picked") or None)
    listed = list_payload(_repository(), draft, loaded=loaded)
    block = listed["blocks"].get(f"{VIEW}/revisions")
    if block is None or block["owner"] != scenario:
        from capa_simulation.components.scenario_management import ARCHIVE_GONE_MESSAGE

        raise Refused(404, "scenario_gone", ARCHIVE_GONE_MESSAGE)
    return _envelope({"blocks": {f"{VIEW}/revisions": block}, "draft": listed["draft"]})


# 확인 없이 누른 불러오기(지금 `_load_picked_revision` 의 거부 글).
DISCARD_REFUSAL: Final = (
    "저장하지 않은 편집이 있습니다 — 「변경을 버리고 불러오기」를 체크해야 불러옵니다."
)


@_handled
def activation_route(request: Request) -> Response:
    """「불러오기」 전 확인(`GET /scenario-mgmt/activation?scenario=&revision=&discard=`) — 쓰기
    없음.

    지금 `_load_picked_revision` 차례: 확인 없이 누른 불러오기 → 목록에 아직 있는가 → 소속 →
    막힘 까닭(활성화 **전에**). 통과하면 브라우저가 고른 리비전 · 프리셋 조회기간으로 바꾸고, 성공
    글은 이 창구가 짓는다. 그 탭이 버리면 사라지는 편집(`scenario_save.has_work` — 팝업 확인과 같은
    판정)을 쥐었는데 「변경을 버리고 불러오기」 확인(`discard=1`)이 없으면 거절한다 — 화면이 낡은
    상태로 확인을 건너뛰어도 리비전만 바뀌어 편집 화면이 409 에 멈추지 않게."""
    from capa_simulation.api import scenario_save

    query = request.query_params
    if query.get("discard") != "1" and scenario_save.tab_has_work():
        raise Refused(409, "unsaved_edits", DISCARD_REFUSAL)
    return _envelope(activation_payload(query.get("scenario") or "", query.get("revision") or ""))


def activation_payload(scenario: str, revision: str, *, note: bool = True) -> dict[str, Any]:
    """불러오기 확인 몫(사이드바 팝업 · 시나리오 관리 · HOME 주요 Case 칩이 함께 쓴다). 막히면
    `Refused`. 통과하면 화면이 그 리비전으로 서므로 요청한 탭의 「불러올 때 본 최신」 을 스냅샷
    머리(열 때 새로 읽음)로 적는다(`scenario_edits.note_loaded` — 지금
    `activate_persisted_snapshot`). 화면이 통과해도 리비전을 바꾸지 않는 부름(편집을 쥔 탭의 HOME
    칩 — 팝업으로 돌림)은 `note=False` 로 적지 않는다."""
    from capa_simulation.components.literal_markdown import literal_markdown
    from capa_simulation.components.scenario_management import (
        ARCHIVE_GONE_MESSAGE,
        OPENED_MOVED_MESSAGE,
    )
    from capa_simulation.persistence.cache import load_scenario_snapshot_for_activation
    from capa_simulation.services.korean_particle import object_particle
    from capa_simulation.services.revision_compatibility import revision_block_reason

    if not revision:
        raise Refused(422, "missing_revision", "불러올 리비전을 표에서 고르세요.")
    repository = _repository()
    if scenario and scenario not in {item.scenario_id for item in repository.list_scenarios()}:
        raise Refused(409, "scenario_gone", ARCHIVE_GONE_MESSAGE)
    try:
        snapshot = load_scenario_snapshot_for_activation(_database(), revision)
    except (LookupError, ValueError) as error:
        raise Refused(404, "revision_not_found", "그 리비전을 찾지 못했습니다.") from error
    if scenario and snapshot.scenario.scenario_id != scenario:
        raise Refused(409, "opened_moved", OPENED_MOVED_MESSAGE)
    blocked = revision_block_reason(snapshot.tables)
    if blocked is not None:
        raise Refused(409, "revision_blocked", blocked)
    from capa_simulation.api import calc_entry

    source = calc_entry.open_source(_database(), calc_entry.SourceRef("revision", revision))
    period = calc_entry.selected_period(source, None, None)
    if note:
        _note_loaded(snapshot)
    name = snapshot.scenario.scenario_name
    no = snapshot.revision.revision_no
    message = f"{literal_markdown(name)} r{no}{object_particle(str(no))} 불러왔습니다."
    return {
        "scenario_id": snapshot.scenario.scenario_id,
        "revision_id": snapshot.revision.revision_id,
        "period": list(period),
        "notices": [_notice("success", _plain(message))],
    }


def _note_loaded(snapshot: Any) -> None:
    """화면이 `snapshot` 의 리비전으로 선다(불러오기 · 복제 · 등록) — 요청한 탭의 「불러올 때 본
    최신」 을 그 스냅샷 머리의 최신으로 적는다."""
    from capa_simulation.api import scenario_edits

    scenario_edits.note_loaded(
        _database(),
        snapshot.scenario.scenario_id,
        snapshot.revision.revision_id,
        str(snapshot.scenario.active_revision_id),
    )


# --------------------------------------------------------------------------- 공식 이력 · 보관함
@_handled
def history_route(request: Request) -> Response:
    """「공식 이력」 칸 — 최근 20건(지금 `_render_official_history` 의 칸 · 시각 꼴 · 칸 폭 — 폭을
    정하지 않은 공식버전명 칸은 남는 폭을 쓴다)."""
    from capa_simulation.components.scenario_management import (
        HISTORY_LIMIT,
        HISTORY_REVISION_WIDTH_PX,
        HISTORY_SCENARIO_WIDTH_PX,
        HISTORY_TIME_WIDTH_PX,
        HISTORY_VERSION_WIDTH_PX,
    )

    releases = _repository().list_official_releases()[:HISTORY_LIMIT]
    rows = [
        {
            "release_no": f"v{release.release_no}",
            "scenario": release.scenario_name,
            "revision": f"r{release.revision_no}",
            "published_at": release.published_at.strftime("%y.%m.%d %H:%M"),
            "release_name": release.release_name,
        }
        for release in releases
    ]
    table = _table(rows, HISTORY_COLUMNS)
    widths = (
        HISTORY_VERSION_WIDTH_PX,
        HISTORY_SCENARIO_WIDTH_PX,
        HISTORY_REVISION_WIDTH_PX,
        HISTORY_TIME_WIDTH_PX,
    )
    for column, width in zip(table["columns"], widths, strict=False):
        column["px"] = width
    for row, release in zip(table["rows"], releases, strict=True):
        row[3]["value"] = release.published_at.isoformat()
    import pandas as pd

    from capa_simulation.api.table_csv import offer

    # 표 도구 막대 CSV — 지금 `_render_official_history` 가 넘기는 프레임(지정시각은 시각 값).
    frame = pd.DataFrame(
        [
            {
                "공식버전": f"v{release.release_no}",
                "시나리오": release.scenario_name,
                "리비전": f"r{release.revision_no}",
                "지정시각": release.published_at,
                "공식버전명": release.release_name,
            }
            for release in releases
        ],
        columns=["공식버전", "시나리오", "리비전", "지정시각", "공식버전명"],
    )
    return _envelope({"blocks": {f"{VIEW}/history": offer({**table, "height": "content"}, frame)}})


@_handled
def archived_route(request: Request) -> Response:
    """「보관함」 칸 — 보관본 목록 · 고른 보관본의 지워질 양 한 줄."""
    from capa_simulation.components.scenario_management import delete_scope_warning

    repository = _repository()
    archived = [
        item for item in repository.list_scenarios(include_archived=True) if item.status != "ACTIVE"
    ]
    chosen = request.query_params.get("scenario") or (archived[0].scenario_id if archived else "")
    scope: str | None = None
    confirm: str | None = None
    picked = next((item for item in archived if item.scenario_id == chosen), None)
    if picked is not None:
        from capa_simulation.services.korean_particle import object_particle

        name = picked.scenario_name
        confirm = f"확인: 「{name}」{object_particle(name)} 그대로 입력하세요"
    if chosen and any(item.scenario_id == chosen for item in archived):
        scope = _plain(
            delete_scope_warning(
                len(repository.list_revisions(chosen)),
                repository.count_official_releases(chosen),
            )
        )
    return _envelope(
        {
            "items": [{"id": item.scenario_id, "name": item.scenario_name} for item in archived],
            "chosen": chosen or None,
            "scope": scope,
            "confirm": confirm,
        }
    )


def archive_route(request: Request, body: Mapping[str, Any]) -> Response:
    """「보관 실행」(`POST /scenario-mgmt/archive {scenario_id, confirmed}`)."""
    from capa_simulation.components.literal_markdown import literal_markdown
    from capa_simulation.components.scenario_management import ARCHIVE_GONE_MESSAGE
    from capa_simulation.services.korean_particle import object_particle

    scenario_id = _text(body, "scenario_id", required=True)
    if body.get("confirmed") is not True:
        raise Refused(422, "not_confirmed", "보관 확인을 체크하세요.")
    repository = _repository()
    summary = next(
        (item for item in repository.list_scenarios() if item.scenario_id == scenario_id),
        None,
    )
    if summary is None:
        raise Refused(409, "scenario_gone", ARCHIVE_GONE_MESSAGE)
    try:
        repository.archive_scenario(scenario_id)
        tab_wrote()
    except KeyError as error:
        raise Refused(409, "scenario_gone", ARCHIVE_GONE_MESSAGE) from error
    except ValueError as error:
        raise Refused(409, "archive_refused", str(error)) from error
    _after_archive()
    name = summary.scenario_name
    message = f"{literal_markdown(name)}{object_particle(name)} 보관했습니다."
    return _envelope({"notices": [_notice("success", _plain(message))]})


def restore_route(request: Request, body: Mapping[str, Any]) -> Response:
    """보관함 「되살리기」(`POST /scenario-mgmt/restore {scenario_id}`)."""
    from capa_simulation.api.react_words import react_words
    from capa_simulation.components.literal_markdown import literal_markdown
    from capa_simulation.components.scenario_management import ARCHIVED_GONE_MESSAGE
    from capa_simulation.services.korean_particle import object_particle

    scenario_id = _text(body, "scenario_id", required=True)
    repository = _repository()
    summary = next(
        (
            item
            for item in repository.list_scenarios(include_archived=True)
            if item.scenario_id == scenario_id and item.status != "ACTIVE"
        ),
        None,
    )
    if summary is None:
        raise Refused(409, "archived_gone", react_words(ARCHIVED_GONE_MESSAGE))
    try:
        repository.restore_scenario(scenario_id)
        tab_wrote()
    except KeyError as error:
        raise Refused(409, "archived_gone", react_words(ARCHIVED_GONE_MESSAGE)) from error
    _after_archive()
    name = summary.scenario_name
    message = f"{literal_markdown(name)}{object_particle(name)} 되살렸습니다."
    return _envelope({"notices": [_notice("success", _plain(message))]})


def delete_route(request: Request, body: Mapping[str, Any]) -> Response:
    """보관함 「영구 삭제 실행」(`POST /scenario-mgmt/delete {scenario_id, typed}`) — 이름을 그대로
    적어야 연다(지금 `_render_delete`). 보관본만 지운다."""
    from capa_simulation.api.react_words import react_words
    from capa_simulation.components.literal_markdown import literal_markdown
    from capa_simulation.components.scenario_management import ARCHIVED_GONE_MESSAGE
    from capa_simulation.services.korean_particle import object_particle

    scenario_id = _text(body, "scenario_id", required=True)
    typed = _text(body, "typed")
    repository = _repository()
    summary = next(
        (
            item
            for item in repository.list_scenarios(include_archived=True)
            if item.scenario_id == scenario_id and item.status != "ACTIVE"
        ),
        None,
    )
    if summary is None:
        raise Refused(409, "archived_gone", react_words(ARCHIVED_GONE_MESSAGE))
    if typed.strip() != summary.scenario_name:
        from capa_simulation.components.scenario_management import DELETE_LOCK_HELP

        raise Refused(422, "not_confirmed", DELETE_LOCK_HELP)
    try:
        repository.delete_scenario(scenario_id)
        tab_wrote()
    except KeyError as error:
        raise Refused(409, "archived_gone", react_words(ARCHIVED_GONE_MESSAGE)) from error
    _after_archive()
    name = summary.scenario_name
    message = f"{literal_markdown(name)}{object_particle(name)} 영구 삭제했습니다."
    return _envelope({"notices": [_notice("success", _plain(message))]})


def _after_archive() -> None:
    """보관 · 되살리기 뒤 프로세스 캐시 — 지금 화면이 비우는 것과 같다."""
    from capa_simulation.persistence.cache import (
        clear_global_comparison_scenario_cache,
        clear_global_main_cases_cache,
        clear_global_securement_threshold_cache,
        clear_scenario_snapshot_cache,
    )

    clear_scenario_snapshot_cache()
    clear_global_comparison_scenario_cache()
    clear_global_main_cases_cache()
    clear_global_securement_threshold_cache()
    _forget_rechecks()


# --------------------------------------------------------------------------- 공식 지정
def official_view(scenario_id: str, revision_id: str) -> dict[str, Any]:
    """공식 지정 팝업이 그릴 대상(`_read_official_view` 와 같은 읽기) — 보이는 글은 서버가
    짓는다."""
    from capa_simulation.components.revision_label import revision_label
    from capa_simulation.components.scenario_management import (
        _read_official_view,
        official_virtual_product_warning,
    )

    view = _read_official_view(_repository(), scenario_id, revision_id)
    if view is None:
        from capa_simulation.components.scenario_management import OPENED_MOVED_MESSAGE

        raise Refused(404, "opened_moved", OPENED_MOVED_MESSAGE)
    if view.summary.status != "ACTIVE":
        from capa_simulation.components.scenario_management import OPENED_MOVED_MESSAGE

        raise Refused(409, "opened_moved", OPENED_MOVED_MESSAGE)
    latest = view.latest
    next_no = (latest.release_no if latest is not None else 0) + 1
    return {
        "scenario_id": view.summary.scenario_id,
        "revision_id": view.revision.revision_id,
        "current": None
        if latest is None
        else {
            "head": f"v{latest.release_no}",
            "line": f"{latest.scenario_name} r{latest.revision_no}",
            "name": latest.release_name,
        },
        "next": {
            "head": f"v{next_no}",
            "line": f"{view.summary.scenario_name} {revision_label(view.revision)}",
        },
        "same": latest is not None and latest.revision_id == view.revision.revision_id,
        "virtual_warning": (
            _plain(official_virtual_product_warning(view.virtual_products))
            if view.virtual_products
            else None
        ),
        "default_name": f"{view.summary.scenario_name} 공식안",
        "expected_latest_release_no": latest.release_no if latest is not None else 0,
    }


@_handled
def official_preview_route(request: Request) -> Response:
    query = request.query_params
    scenario = query.get("scenario") or ""
    revision = query.get("revision") or ""
    if not scenario or not revision:
        raise Refused(422, "missing_target", "시나리오 · 리비전을 고르세요.")
    return _envelope(official_view(scenario, revision))


def official_route(request: Request, body: Mapping[str, Any]) -> Response:
    """「선택 리비전을 공식버전으로 지정」 — 계산 검사 판정(`official_publish_verdict`)이 먼저다.

    거절(계산 실패)은 쓰지 않고 그 글을 팝업 안 거부로 돌려준다(지금 `st.error`). 팝업이 연
    순간 받은
    「지금 공식」 번호(`expected_latest_release_no`)를 저장소에 넘겨 남의 지정을 덮지 않는다."""
    from capa_simulation.components.capacity_gate import official_publish_verdict
    from capa_simulation.components.literal_markdown import literal_markdown
    from capa_simulation.components.process_labels import get_process_labels
    from capa_simulation.components.required_exclusion_notice import REQUIRED_TAB_GOTO
    from capa_simulation.components.scenario_management import official_moved_message
    from capa_simulation.page_bootstrap import route_exceptions_of
    from capa_simulation.persistence.cache import clear_global_securement_threshold_cache
    from capa_simulation.persistence.repository import OfficialReleaseMoved
    from capa_simulation.services.korean_particle import object_particle

    scenario_id = _text(body, "scenario_id", required=True)
    revision_id = _text(body, "revision_id", required=True)
    release_name = _text(body, "release_name")
    note = _text(body, "note")
    expected = body.get("expected_latest_release_no")
    if not isinstance(expected, int) or isinstance(expected, bool):
        from capa_simulation.components.write_guard import SEEN_MISSING_MESSAGE

        raise Refused(422, "seen_missing", SEEN_MISSING_MESSAGE)
    view = official_view(scenario_id, revision_id)
    if view["virtual_warning"] and body.get("confirmed") is not True:
        raise Refused(
            422,
            "not_confirmed",
            "가상 제품이 포함된 것을 확인해야 공식버전으로 지정할 수 있습니다.",
        )
    database = _database()
    verdict = official_publish_verdict(
        database,
        revision_id,
        route_exceptions=route_exceptions_of(database).declaration,
        labels=get_process_labels,
    )
    if not verdict.allowed:
        raise Refused(409, "calculation_refused", _plain(verdict.message or ""))
    try:
        release = _repository().publish_official_revision(
            scenario_id,
            revision_id,
            release_name=release_name,
            note=note,
            expected_latest_release_no=expected,
        )
        tab_wrote()
    except OfficialReleaseMoved as exc:
        raise Refused(409, "official_moved", _plain(official_moved_message(exc.current))) from exc
    clear_global_securement_threshold_cache()
    _forget_rechecks()
    notices = [
        _notice(
            "success",
            _plain(
                f"공식 v{release.release_no} · {literal_markdown(release.release_name)}"
                f"{object_particle(release.release_name)} 지정했습니다."
            ),
        )
    ]
    if verdict.message:
        notices.append(
            _notice(
                "warning",
                _plain(verdict.message),
                goto=list(REQUIRED_TAB_GOTO) if verdict.exclusion else None,
                target=[scenario_id, revision_id] if verdict.exclusion else None,
            )
        )
    return _envelope({"release_no": release.release_no, "notices": notices})


# --------------------------------------------------------------------------- 점검
def _cell_text(value: Any) -> str:
    import pandas as pd

    if value is None:
        return ""
    try:
        if bool(pd.isna(value)):
            return ""
    except (TypeError, ValueError):
        pass
    if isinstance(value, float) and value.is_integer():
        return f"{int(value):,}"
    if isinstance(value, int) and not isinstance(value, bool):
        return f"{value:,}"
    return str(value)


def _frame_table(frame: Any) -> dict[str, Any]:
    """표 하나를 보일 글 칸으로 — 「년월」 머리는 지금 칸 설정(`_COLUMN_LABELS`)과 같다. 표 도구
    막대 CSV 는 이 프레임(지금 점검 칸이 `st.dataframe` 에 넘기는 `display_frame`)으로 짓는다."""
    from capa_simulation.api.table_csv import offer
    from capa_simulation.components.scenario_input_check import _COLUMN_LABELS

    columns = [str(column) for column in frame.columns]
    block = {
        "columns": [{"name": name, "label": _COLUMN_LABELS.get(name, name)} for name in columns],
        "rows": [
            [{"value": _cell_text(value), "text": _cell_text(value)} for value in row]
            for row in frame.itertuples(index=False, name=None)
        ],
    }
    return offer(block, frame)


def _check(scenario_id: str, revision_id: str) -> Any:
    from capa_simulation.components.capacity_gate import input_check_verdict
    from capa_simulation.page_bootstrap import route_exceptions_of

    database = _database()
    return input_check_verdict(
        database,
        scenario_id,
        revision_id,
        route_exceptions=route_exceptions_of(database).declaration,
    )


def input_check(scenario_id: str, revision_id: str, *, number: str) -> dict[str, Any]:
    """「점검」 칸 — 고른 저장 리비전의 묶음 줄(지금 `render_input_check_panel` 이 그리는 값).

    셈은 지금 판정 함수(`capacity_gate.input_check_verdict` — 요약 칸 캐시)이고, 부제 ·
    「그 화면으로」
    갈 곳 · 「계산」 칸 · 펼친 표 사본은 지금 조각의 함수(`_subtitle` · `arrival_for` ·
    `calculation_cell` · `display_frame`)를 그대로 부른다. 화면 이동은 지금 화면 주소 · 탭 이름표로
    돌려주고 새 화면이 그 탭을 연다."""
    from capa_simulation.components.scenario_input_check import (
        PREVIEW_ROWS,
        _subtitle,
        arrival_for,
        calculation_cell,
        display_frame,
    )
    from capa_simulation.services.revision_input_check import GROUP_RULES, LEVEL_LABELS

    check = _check(scenario_id, revision_id)
    labels = _process_labels(_database())
    groups = []
    for group in check.groups:
        arrival = arrival_for(group, check)
        tables = []
        for index, table in enumerate(group.tables):
            if table.frame.empty:
                continue
            head = table.frame.head(PREVIEW_ROWS)
            preview = display_frame(table, head.loc[:, table.preview_columns], labels)
            tables.append(
                {
                    "index": index,
                    "title": table.title,
                    **_frame_table(preview),
                    "shown": int(len(head)),
                    "total": int(len(table.frame)),
                }
            )
        subtitle, tip = _subtitle(group, check, number=number, labels=labels)
        groups.append(
            {
                "key": group.key,
                "level": group.level,
                "level_label": LEVEL_LABELS.get(group.level),
                "title": group.title,
                "count": group.count,
                "count_text": group.count_text,
                "subtitle": _plain(subtitle) if subtitle else "",
                "tip": _plain(tip) if tip else None,
                "rules": group.key == GROUP_RULES,
                "has_rows": bool(group.count) and any(not t.frame.empty for t in group.tables),
                "tables": tables,
                "arrival": None
                if arrival is None
                else {
                    "path": arrival.path,
                    "key": arrival.key,
                    "value": arrival.value,
                    "tab": arrival.tab,
                },
            }
        )
    text, tone = calculation_cell(check)
    return {
        "scenario_id": scenario_id,
        "revision_id": revision_id,
        "head": f"{number} · 전체 기간 {check.period_label}" if check.period_label else number,
        "calculation": {"text": text, "tone": tone},
        "stopped": check.stopped,
        "groups": groups,
    }


def _process_labels(database: str) -> Any:
    from capa_simulation.api.static_capa_view import process_labels

    return process_labels(database)


def _number(scenario_id: str, revision_id: str) -> str:
    revision = next(
        (
            item
            for item in _repository().list_revisions(scenario_id)
            if item.revision_id == revision_id
        ),
        None,
    )
    if revision is None:
        from capa_simulation.components.scenario_input_check import PICK_MOVED_MESSAGE

        raise Refused(404, "pick_moved", PICK_MOVED_MESSAGE)
    return f"r{revision.revision_no}"


def _target(request: Request) -> tuple[str, str]:
    query = request.query_params
    scenario = query.get("scenario") or ""
    revision = query.get("revision") or ""
    if not scenario or not revision:
        raise Refused(422, "missing_target", "시나리오 · 리비전을 고르세요.")
    return scenario, revision


@_handled
def input_check_route(request: Request) -> Response:
    scenario, revision = _target(request)
    return _envelope(input_check(scenario, revision, number=_number(scenario, revision)))


def _group_table(request: Request) -> tuple[Any, Any, str]:
    """「넓게 보기」 · CSV 의 표 — 묶음 id · 표 차례(`group` · `table`)."""
    scenario, revision = _target(request)
    number = _number(scenario, revision)
    check = _check(scenario, revision)
    group = check.group(request.query_params.get("group") or "")
    raw = request.query_params.get("table") or "0"
    index = int(raw) if raw.isdigit() else 0
    if group is None or index >= len(group.tables):
        raise Refused(404, "no_rows", "보일 행이 없습니다.")
    return group, group.tables[index], number


@_handled
def input_check_wide_route(request: Request) -> Response:
    """「넓게 보기」 — 그 묶음 표의 모든 칸 · 모든 행(화면 글은 표시명 — `render_wide_body`)."""
    from capa_simulation.components.scenario_input_check import display_frame

    group, table, number = _group_table(request)
    title = group.title if len(group.tables) == 1 else f"{group.title} · {table.title}"
    shown = display_frame(table, table.frame, _process_labels(_database()))
    return _envelope(
        {
            "caption": f"{number} · {title} · 전체 {len(table.frame):,}행",
            "table": {**_frame_table(shown), "height": 560},
        }
    )


@_handled
def input_check_csv_route(request: Request) -> Response:
    """묶음 CSV — 원본 값(UI-DAT-10), 파일 이름은 지금 화면과 같다."""
    from capa_simulation.services.excel_csv import excel_csv_bytes

    group, table, number = _group_table(request)
    raw = request.query_params.get("table") or "0"
    index = int(raw) if raw.isdigit() else 0
    name = f"Capa_Input_Check_{group.key}_{index + 1}_{number}.csv"
    return Response(
        excel_csv_bytes(table.frame),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


# --------------------------------------------------------------------------- 복제
def clone_route(request: Request, body: Mapping[str, Any]) -> Response:
    """「신규 시나리오 저장」(복제) — 원본은 요청 `source`(올라와 있는 리비전)에 이 탭이 그 위에
    쥔 저장 안 한 편집본(`scenario_save.drafts_on`)을 얹은 것. 지금 `_render_clone` 차례: 빈 필수 칸
    한 번에 → 계산 검사(`revision_save_verdict`) → 저장 → 실은 편집본 버림. 그 탭이 그 리비전을
    불러온 기록이 없으면(`scenario_save.load_forgotten` — 서버가 다시 섰다 · 수명이 편집을 버렸다)
    쓰지 않고 사이드바 저장과 같은 글로 거절한다 — 얹을 편집본이 사라졌을 수 있어 서면 편집이 저장된
    줄 안다."""
    from capa_simulation.api import scenario_edits, scenario_save
    from capa_simulation.api.production_plan import PlanError
    from capa_simulation.auth import grades
    from capa_simulation.components.capacity_gate import revision_save_verdict
    from capa_simulation.components.literal_markdown import literal_markdown
    from capa_simulation.components.process_labels import get_process_labels
    from capa_simulation.components.required_exclusion_notice import REQUIRED_TAB_GOTO
    from capa_simulation.components.scenario_management import (
        CLONE_PIPELINE_VERSION,
        _compatible_preset,
        virtual_product_save_notice,
    )
    from capa_simulation.page_bootstrap import route_exceptions_of
    from capa_simulation.persistence.models import ScenarioCreate
    from capa_simulation.persistence.repository import REVISION_TABLES
    from capa_simulation.scenario_state import ActiveScenario
    from capa_simulation.services.korean_particle import object_particle
    from capa_simulation.services.scenario_virtual_products import (
        inherit_virtual_product_records,
        virtual_product_records,
    )

    source = _loaded(request)
    if source is None:
        raise Refused(409, "no_source", "올라와 있는 리비전이 없어 복제할 것이 없습니다.")
    fields = {
        name: _text(body, name)
        for name in ("scenario_name", "source_code", "source_name", "revision_name", "note")
    }
    missing = [
        label
        for label, value in (
            ("시나리오명", fields["scenario_name"]),
            ("원천 시뮬레이션 코드", fields["source_code"]),
            ("원천 시뮬레이션명", fields["source_name"]),
            ("초기 리비전명", fields["revision_name"]),
        )
        if not value.strip()
    ]
    if missing:
        raise Refused(422, "missing_fields", f"필수 칸이 비어 있습니다: {', '.join(missing)}")
    if scenario_save.load_forgotten(source):
        # 등급 벽이 먼저다(열람에게 「다시 불러온 뒤」 가 아니라 등급 거절 — `scenario_save.save`).
        grades.require("scenario.create")
        raise Refused(409, "seen_missing", scenario_edits.SEEN_MISSING_TEXT)
    database = _database()
    repository = _repository()
    # 이 탭이 그 리비전 위에 쥔 저장 안 한 편집(생산 계획 · 기준 정보)도 싣는다(지금
    # `_current_reference_context` → `ensure_active_scenario`).
    plan, edit = scenario_save.drafts_on(source)
    try:
        active = scenario_save.carried_active(source, plan, edit)
    except PlanError as error:
        raise Refused(error.status, error.code, error.message) from error
    reference_tables = dict(source.reference_tables)
    # 판정은 `ActiveScenario` 꼴을 받는다 — 활성 dict 의 네 칸을 그 꼴로 옮겨 넘긴다(표는 같은 것).
    verdict = revision_save_verdict(
        source.reference_version,
        ActiveScenario(
            reference_version=active["reference_version"],
            revision=active["revision"],
            content_token=active["content_token"],
            tables=active["tables"],
        ),
        reference_tables,
        route_exceptions=route_exceptions_of(database).declaration,
        labels=get_process_labels,
    )
    if not verdict.allowed:
        raise Refused(409, "calculation_refused", _plain(verdict.message or ""))
    revision_source = {
        name: active["tables"][name] for name in REVISION_TABLES if name in active["tables"]
    }
    period = _period(request, source)
    preset = _compatible_preset(
        replace(source.preset, start_month=period[0], end_month=period[1]), revision_source
    )
    records = virtual_product_records(repository.list_virtual_products(source.revision_id))
    if plan is not None and plan.virtual:
        records = inherit_virtual_product_records(records, tuple(plan.virtual), revision_source)
    virtual = [
        {
            "product": record.product,
            "stack": record.stack,
            "source_product": record.source_product,
            "source_stack": record.source_stack,
        }
        for record in records
    ]
    request_create = ScenarioCreate(
        scenario_name=fields["scenario_name"],
        source_simulation_code=fields["source_code"],
        source_simulation_name=fields["source_name"],
        source_type="DUCKDB_SCENARIO_CLONE",
        pipeline_version=CLONE_PIPELINE_VERSION,
        source_registered_at=None,
    )
    try:
        snapshot = repository.create_scenario(
            request_create,
            reference_tables,
            preset,
            source_data=None,
            revision_tables=revision_source,
            revision_name=fields["revision_name"],
            note=fields["note"].strip() or None,
            virtual_products=virtual,
            extra_process=repository.load_scenario_extra_process(source.scenario_id),
        )
    except ValueError as error:
        raise Refused(409, "create_refused", str(error)) from error
    scenario_save.forget_carried(plan, edit)
    _forget_rechecks()
    # 화면은 새 시나리오의 초기 리비전으로 선다(지금 활성화).
    _note_loaded(snapshot)
    name = snapshot.scenario.scenario_name
    notices = [
        _notice(
            "success",
            _plain(
                f"{literal_markdown(name)}{object_particle(name)} 저장했습니다."
                + virtual_product_save_notice(len(virtual))
            ),
        )
    ]
    if verdict.message:
        notices.append(
            _notice(
                "warning",
                _plain(verdict.message),
                goto=list(REQUIRED_TAB_GOTO) if verdict.exclusion else None,
                target=[snapshot.scenario.scenario_id, snapshot.revision.revision_id]
                if verdict.exclusion
                else None,
            )
        )
    return _envelope(
        {
            "scenario_id": snapshot.scenario.scenario_id,
            "revision_id": snapshot.revision.revision_id,
            "period": [int(snapshot.preset.start_month), int(snapshot.preset.end_month)],
            "notices": notices,
        }
    )


def _period(request: Request, source: Any) -> tuple[int, int]:
    from capa_simulation.api import calc_entry

    query = request.query_params
    return calc_entry.selected_period(source, query.get("from"), query.get("to"))


def clone_caption(source: Any) -> str:
    """「복제 대상 · 「이름」 rN」 — 지금 `clone_target_caption` 의 글(미저장 편집 배지는
    편집본이 서면)."""
    if source is None:
        return "복제 대상 · 올라와 있는 편집본"
    return f"복제 대상 · 「{source.scenario_name}」 r{source.revision_no}"


@_handled
def clone_form_route(request: Request) -> Response:
    return _envelope({"caption": clone_caption(_loaded(request))})


# --------------------------------------------------------------------------- 연도 Shift
def _source_options(repository: DuckDBScenarioRepository) -> list[dict[str, str]]:
    return [
        {"id": item.scenario_id, "name": item.scenario_name} for item in repository.list_scenarios()
    ]


def shift_preview(revision_id: str, years: int) -> dict[str, Any]:
    """연도 Shift 미리보기 — 지금 `_render_shift` 의 값(전후 월 범위 · 12개 월표 비교 ·
    출처 메모)."""
    from capa_simulation.components.scenario_transform import (
        month_table_summary,
        source_description,
    )
    from capa_simulation.persistence.cache import load_scenario_snapshot
    from capa_simulation.services.scenario_transform import (
        copy_scenario_tables,
        format_month_range,
        scenario_months,
    )
    from capa_simulation.services.scenario_virtual_products import virtual_product_records
    from capa_simulation.services.scenario_year_shift import shift_scenario_years

    database = _database()
    snapshot = load_scenario_snapshot(database, revision_id, apply_global_display_order=False)
    original = copy_scenario_tables(snapshot.tables)
    try:
        shifted = shift_scenario_years(original, years)
    except ValueError as error:
        raise Refused(422, "shift_refused", str(error)) from error
    from capa_simulation.api.table_csv import offer

    preview = month_table_summary(original, label="이동 전").merge(
        month_table_summary(shifted, label="이동 후"), on="표", validate="one_to_one"
    )
    columns = [str(column) for column in preview.columns]
    rows = [
        [
            {
                "value": _jsonable(value),
                "text": f"{value:,}" if isinstance(value, int) else str(value),
            }
            for value in row
        ]
        for row in preview.itertuples(index=False, name=None)
    ]
    virtual = virtual_product_records(_repository().list_virtual_products(revision_id))
    provenance = (
        f"연도 Shift\n원본: {source_description(snapshot)}\n이동 연수: {years:+d}년\n"
        f"이동 전: {format_month_range(scenario_months(original))}\n"
        f"이동 후: {format_month_range(scenario_months(shifted))}\n"
        "변경: 12개 표의 생산계획년월 연도만 이동\n월 없는 4표 및 나머지 값: 원본 유지\n"
        f"가상제품 복제 이력: 원본 {len(virtual)}건 보존"
    )
    return {
        "revision_id": revision_id,
        "years": years,
        "before": format_month_range(scenario_months(original)),
        "after": format_month_range(scenario_months(shifted)),
        # 표 도구 막대 CSV — 지금 「12개 월표 전후 비교」 가 넘기는 `preview` 프레임.
        "table": offer(
            {"columns": [{"name": name, "label": name} for name in columns], "rows": rows},
            preview,
        ),
        "provenance": provenance,
        "default_name": f"{snapshot.scenario.scenario_name} · {years:+d}년 Shift",
        "virtual_count": len(virtual),
    }


def _jsonable(value: Any) -> Any:
    if hasattr(value, "item"):
        return value.item()
    return value


def _years(raw: object) -> int:
    try:
        years = int(str(raw))
    except (TypeError, ValueError) as error:
        raise Refused(422, "bad_years", "이동할 연수는 정수입니다.") from error
    if not -9998 <= years <= 9998:
        raise Refused(422, "bad_years", "이동할 연수는 -9998 ~ 9998 입니다.")
    return years


@_handled
def shift_sources_route(request: Request) -> Response:
    """연도 Shift 원본 고르기 — 시나리오 목록 · 고른 시나리오의 리비전(씨앗: 올라와 있으면
    그 리비전)."""
    from capa_simulation.components.revision_label import revision_label

    repository = _repository()
    scenario = request.query_params.get("scenario") or ""
    revisions: list[dict[str, str]] = []
    seed: str | None = None
    if scenario:
        listed = repository.list_revisions(scenario)
        revisions = [{"id": item.revision_id, "label": revision_label(item)} for item in listed]
        loaded = _loaded(request)
        ids = [item["id"] for item in revisions]
        if loaded is not None and loaded.scenario_id == scenario and loaded.revision_id in ids:
            seed = loaded.revision_id
        elif ids:
            seed = ids[0]
    return _envelope(
        {"scenarios": _source_options(repository), "revisions": revisions, "seed": seed}
    )


@_handled
def shift_preview_route(request: Request) -> Response:
    query = request.query_params
    revision = query.get("revision") or ""
    if not revision:
        raise Refused(422, "missing_revision", "이동할 리비전을 고르세요.")
    return _envelope(shift_preview(revision, _years(query.get("years", "0"))))


def shift_save_route(request: Request, body: Mapping[str, Any]) -> Response:
    """연도 Shift 「새 시나리오로 저장」 — 지금 `render_derived_save` 차례(막힘 → 계산 검사 →
    저장)."""
    from uuid import uuid4

    from capa_simulation.components.capacity_gate import derived_save_verdict
    from capa_simulation.components.process_labels import get_process_labels
    from capa_simulation.components.scenario_transform import (
        carried_extra_process,
        derived_saved_message,
        saved_button_help,
    )
    from capa_simulation.page_bootstrap import route_exceptions_of
    from capa_simulation.persistence.cache import load_scenario_snapshot
    from capa_simulation.persistence.models import ScenarioCreate
    from capa_simulation.services.extra_process_merge import YEAR_SHIFT_NOTE
    from capa_simulation.services.revision_compatibility import revision_block_reason
    from capa_simulation.services.scenario_transform import copy_scenario_tables, scenario_months
    from capa_simulation.services.scenario_virtual_products import virtual_product_records
    from capa_simulation.services.scenario_year_shift import shift_scenario_years

    revision_id = _text(body, "revision_id", required=True)
    years = _years(body.get("years"))
    if years == 0:
        from capa_simulation.components.scenario_year_shift import ZERO_SHIFT_HELP

        raise Refused(422, "zero_shift", ZERO_SHIFT_HELP)
    name = _text(body, "name")
    note = _text(body, "note")
    database = _database()
    repository = _repository()
    snapshot = load_scenario_snapshot(database, revision_id, apply_global_display_order=False)
    tables = shift_scenario_years(copy_scenario_tables(snapshot.tables), years)
    blocked = revision_block_reason(tables)
    if blocked:
        raise Refused(409, "revision_blocked", blocked)
    months = scenario_months(tables)
    if not months:
        raise Refused(409, "no_months", "저장할 월 데이터가 없습니다.")
    verdict = derived_save_verdict(
        tables,
        (snapshot,),
        route_exceptions=route_exceptions_of(database).declaration,
        labels=get_process_labels,
    )
    if not verdict.allowed:
        raise Refused(409, "calculation_refused", _plain(verdict.message or ""))
    preview = shift_preview(revision_id, years)
    preset = replace(
        snapshot.preset,
        start_month=months[0],
        end_month=months[-1],
        included_processes=tuple(sorted(tables["RQ_REQB"]["공정"].dropna().astype(str).unique())),
        standard_target_processes=(),
        standard_target_start_date=None,
        standard_target_end_date=None,
        standard_target_show_detail=False,
    )
    operation = "SCENARIO_YEAR_SHIFT"
    created = ScenarioCreate(
        scenario_name=name,
        source_simulation_code=f"{operation}-{uuid4().hex[:12]}",
        source_simulation_name=snapshot.scenario.scenario_name,
        source_type=operation,
        pipeline_version="scenario-transform-v1",
    )
    full_note = preview["provenance"] + (f"\n사용자 메모: {note.strip()}" if note.strip() else "")
    from dataclasses import asdict

    virtual = virtual_product_records(repository.list_virtual_products(revision_id))
    try:
        made = repository.create_scenario(
            created,
            tables,
            preset,
            revision_name="초기 리비전",
            note=full_note,
            virtual_products=[asdict(record) for record in virtual],
            extra_process=carried_extra_process(
                repository, ((snapshot, f"{YEAR_SHIFT_NOTE} {years:+d}년"),)
            ),
        )
    except ValueError as error:
        raise Refused(409, "create_refused", str(error)) from error
    _forget_rechecks()
    saved_name = made.scenario.scenario_name
    notices = [_notice("success", _plain(derived_saved_message(saved_name)))]
    if verdict.message:
        from capa_simulation.components.required_exclusion_notice import REQUIRED_TAB_GOTO

        # 소요대수에 들지 않은 수요는 새 시나리오의 리비전을 고른 목록 관리 「점검」 칸으로
        # 간다(지금 scenario_transform — 파생 저장 검사는 지금 그 경고를 내지 않지만 길은 같다).
        notices.append(
            _notice(
                "warning",
                _plain(verdict.message),
                goto=list(REQUIRED_TAB_GOTO) if verdict.exclusion else None,
                target=[made.scenario.scenario_id, made.revision.revision_id]
                if verdict.exclusion
                else None,
            )
        )
    return _envelope(
        {
            "scenario_id": made.scenario.scenario_id,
            "revision_id": made.revision.revision_id,
            # 같은 요청으로 이미 저장해 잠근 단추의 풍선(지금 `saved_button_help`).
            "saved_help": _plain(saved_button_help(saved_name)),
            "notices": notices,
        }
    )


def routes() -> list[Route]:
    """`/api/v1` 아래에 꽂는 경로 — `api_app()` 의 끝 `/{rest:path}` 보다 **앞에** 둔다. 설비
    시나리오 탭(`equipment_scenarios`)과 사이드바 조건 팝업(`condition_popups`)도 함께 싣는다 — 공용
    등록 자리(`api/app.py`)에 줄 하나만 더하려고."""
    from capa_simulation.api import (
        auto_update_view,
        condition_popups,
        equipment_scenarios,
        scenario_derive,
        scenario_register,
    )

    return [
        *equipment_scenarios.routes(),
        *condition_popups.routes(),
        *scenario_register.routes(),
        *auto_update_view.routes(),
        *scenario_derive.routes(),
        Route("/views/scenario-management", _handled(view_route), methods=["GET"]),
        Route("/scenario-mgmt/list", _posting(list_route), methods=["POST"]),
        Route("/scenario-mgmt/list/save", _posting(list_save_route), methods=["POST"]),
        Route("/scenario-mgmt/revisions", revisions_route, methods=["GET"]),
        Route("/scenario-mgmt/activation", activation_route, methods=["GET"]),
        Route("/scenario-mgmt/history", history_route, methods=["GET"]),
        Route("/scenario-mgmt/archived", archived_route, methods=["GET"]),
        Route("/scenario-mgmt/archive", _posting(archive_route), methods=["POST"]),
        Route("/scenario-mgmt/restore", _posting(restore_route), methods=["POST"]),
        Route("/scenario-mgmt/delete", _posting(delete_route), methods=["POST"]),
        Route("/scenario-mgmt/official/preview", official_preview_route, methods=["GET"]),
        Route("/scenario-mgmt/official", _posting(official_route), methods=["POST"]),
        Route("/scenario-mgmt/input-check", input_check_route, methods=["GET"]),
        Route("/scenario-mgmt/input-check/wide", input_check_wide_route, methods=["GET"]),
        Route("/scenario-mgmt/input-check.csv", input_check_csv_route, methods=["GET"]),
        Route("/scenario-mgmt/clone", clone_form_route, methods=["GET"]),
        # 덧붙이는 쓰기(새 시나리오) — 같은 본문의 둘째 요청은 첫 답을 받는다(`once_per_body`).
        Route(
            "/scenario-mgmt/clone",
            once_per_body(_posting(clone_route), limit=MAX_DRAFT_BYTES),
            methods=["POST"],
        ),
        Route("/scenario-mgmt/shift/sources", shift_sources_route, methods=["GET"]),
        Route("/scenario-mgmt/shift/preview", shift_preview_route, methods=["GET"]),
        Route(
            "/scenario-mgmt/shift",
            once_per_body(_posting(shift_save_route), limit=MAX_DRAFT_BYTES),
            methods=["POST"],
        ),
    ]
