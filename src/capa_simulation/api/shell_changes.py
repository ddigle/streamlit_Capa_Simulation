# Purpose: 변경 칩 · 탭 점 · 떠나기 확인이 읽는 「이 탭의 변경」 목록을 편집본과 실은 값으로 짓는다.

"""이 탭의 변경(`GET /api/v1/shell/changes`) — 지금 앱 머리 변경
칩(`change_summary.session_changes`)과 화면 탭 주황 점(`page_tabs.page_unsaved_marks`)의 새 판.

지금 앱은 둘 다 세션 칸만 읽는다. 새 판은 편집본을 서버가 사람 · 브라우저 탭마다 들고(결정 7),
브라우저만 아는 값 몇 가지는 브라우저가 질의로 싣는다. 그래서 이 창구는 그 둘을 모아 같은 글 · 같은
차례의 목록을 짓는다(결정 4 — 문장은 서버가 짓는다).

- **서버가 든 것** — 생산 계획 편집본(`plan_workspace` — 적용 후 저장 안 함 · 바닥 편집 표 적용 전
  칸 · 붙여넣기 대기), 기준 정보 편집본(`scenario_edits` — 적용 후 저장 안 함 · 편집 표 적용 전 칸),
  설비 마스터 편집본(`equipment_drafts`), Space 편집본(`space_draft` — 설비 버퍼 · 층 값 대기 · FAB
  배치 대기), 가용설비 Preference 입력 비가동 초안(`grid_drafts` 바닥의 그 탭 입력 비가동 표 — 고친
  칸이 있을 때만, 지금 `manual_downtime_draft_pending`), 요청이 실은 설비 시나리오 쌍(`X-Capa-Eq` —
  공식이 아닌 가정).
- **브라우저가 싣는 것**(질의) — `kept`(VOC 적어 둔 답변 수 — 탭 저장소), `upeh`(UPEH 가정 % — 화면
  값 칸), `floor`(Space 층 사용 편집 초안이 있나 — 화면 값 칸, 있나 없나만), `past`(HOME 설정 Past
  Data 붙여넣기 대기가 있나 — 탭 저장소), `list`(시나리오 관리 목록 이름 · 차례 고침이 있나 — 화면
  값 칸).
- **넣지 않는 것** — 「화면을 떠나면 사라짐」 묶음은 새 판에 없다(탭을 살려 두어 화면을 떠나도
  편집이 남는다 — 편집 표 적용 전 칸도 서버 편집본이라 「저장 안 함」 이다). Admin 「부대공정」 앱
  작성 초안은 새 앱에 편집기가 없어(진입 단추가 잠김 — 쓰기는 C-DEP 운영 자리 몫) 서지 않는다.

글 · 차례는 `change_summary` · `page_tabs` 와 같다 — 같은지는 `tests/test_web_shell_changes.py` 가
지금 앱 함수를 대역 세션으로 돌려 견준다.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

# 묶음 — 차례와 판 머리 글(`change_summary.GROUPS`).
LOSE: Final = "lose"
KEEP: Final = "keep"
ASSUME: Final = "assume"
# 판 한 줄 · 칩 맨 위 글이 넘으면 말줄임(`change_summary._NAME_LIMIT`).
NAME_LIMIT: Final = 16
UPEH_DEFAULT_PERCENT: Final = 100.0

# 화면 id — 껍데기 목록의 화면 id(지금 앱 페이지 파일 이름).
LOAD_CONVERSION: Final = "load_conversion"
REFERENCE_DATA: Final = "reference_data"
EQUIPMENT: Final = "available_equipment_status"
HOME: Final = "home"
SCENARIO_MANAGEMENT: Final = "scenario_management"
SPACE: Final = "space_status"
VOC: Final = "voc"
PROCESS_DETAIL: Final = "process_capa_detail"
# 줄이 가리키는 그 화면 안 탭 이름(지금 `state_alerts.tab_name` 꼴 — 아이콘을 뗀 탭 단추 글).
EQUIPMENT_PREFERENCE_TAB: Final = "Preference"
CAPA_SCENARIO_TAB: Final = "Capa 시나리오"


@dataclass(frozen=True)
class PageDrafts:
    """화면 하나의 적용 전 편집 — 지금 `scenario_edit_bar.PageEdits` 의 표 초안 · 붙여넣기 대기
    몫(이름은 「제목 · 이름」)."""

    screen: str
    title: str
    drafts: tuple[str, ...] = ()
    staged: tuple[str, ...] = ()

    @property
    def labels(self) -> tuple[str, ...]:
        return (*self.drafts, *self.staged)


@dataclass(frozen=True)
class Facts:
    """변경 판정 재료 — 서버 편집본에서 모은 것과 브라우저가 실은 것."""

    # 적용 후 저장 안 한 시나리오의 리비전 번호(없으면 None — 적용한 것이 없음). 번호를 모르면 0.
    scenario_revision: int | None = None
    equipment_unsaved: bool = False
    fab_pending: bool = False
    pages: tuple[PageDrafts, ...] = ()
    kept: int = 0
    # Space 층 사용 편집 초안이 있나(브라우저 화면 값 — 지금 `floor_state_draft_pending`).
    floor_draft: bool = False
    # 가용설비 Preference 입력 비가동 초안에 고친 칸이 있나(지금 `manual_downtime_draft_pending`).
    manual_downtime: bool = False
    # HOME 설정 Past Data 붙여넣기 대기가 있나(브라우저 탭 저장소 — 지금 `past_data_has_pending`).
    past_data: bool = False
    # 시나리오 관리 목록 이름 · 차례 고침이 있나(브라우저 화면 값 — 지금 `list_has_edits`).
    list_edits: bool = False
    # 공식이 아닌 설비 시나리오(라벨 dict — `scenario_name` · `revision_no`). 공식이면 None.
    equipment_label: Mapping[str, Any] | None = None
    upeh_percent: float | None = None
    titles: Mapping[str, str] = field(default_factory=dict)
    hrefs: Mapping[str, str] = field(default_factory=dict)


def _short(name: str, limit: int = NAME_LIMIT) -> str:
    return name if len(name) <= limit else name[: limit - 1] + "…"


def _strip_title(title: str, label: str) -> str:
    prefix = f"{title} · "
    return label[len(prefix) :] if label.startswith(prefix) else label


def _edits_text(title: str, labels: tuple[str, ...]) -> str:
    return "적용 전 편집 · " + ", ".join(_strip_title(title, label) for label in labels)


def _percent_text(percent: float) -> str:
    """파이썬 `f"{percent:g}"` 꼴(100.0 → 100 · 92.5 → 92.5)."""
    return f"{percent:g}"


def change_items(facts: Facts) -> list[dict[str, Any]]:
    """변경 칩 판 줄(차례대로) — 지금 `change_summary.session_changes` 와 같은 글 · 차례."""

    def item(
        group: str, screen: str | None, page: str, text: str, top: str, *, tab: str = ""
    ) -> dict[str, Any]:
        href = None if screen is None else facts.hrefs.get(screen)
        return {"group": group, "page": page, "text": text, "top": top, "href": href, "tab": tab}

    title = facts.titles.get
    keep: list[dict[str, Any]] = []
    if facts.scenario_revision is not None:
        revision = f" · r{facts.scenario_revision}" if facts.scenario_revision else ""
        keep.append(
            item(KEEP, None, "시나리오", f"적용 후 저장 안 함{revision}", "시나리오 미저장")
        )
    if facts.equipment_unsaved:
        keep.append(
            item(KEEP, EQUIPMENT, "가용설비 · Space", "설비 편집 저장 안 함", "설비 미저장")
        )
    if facts.fab_pending:
        keep.append(item(KEEP, SPACE, title(SPACE, SPACE), "FAB 배치 저장 안 함", "설비 미저장"))
    # 층 사용 편집 초안은 층 수를 싣지 않는다 — 있나 없나만(지금 change_summary 와 같은 자리 · 글).
    if facts.floor_draft:
        keep.append(
            item(KEEP, SPACE, title(SPACE, SPACE), "층 사용 편집 저장 안 함", "층 사용 미저장")
        )
    if facts.manual_downtime:
        keep.append(
            item(
                KEEP,
                EQUIPMENT,
                title(EQUIPMENT, EQUIPMENT),
                "입력 비가동 저장 안 함",
                "입력 비가동 미저장",
                tab=EQUIPMENT_PREFERENCE_TAB,
            )
        )
    for page in facts.pages:
        name = title(page.screen, page.title)
        if page.drafts:
            keep.append(
                item(
                    KEEP, page.screen, name, _edits_text(page.title, page.drafts), f"{name} 적용 전"
                )
            )
        if page.staged:
            keep.append(item(KEEP, page.screen, name, "올린 붙여넣기 적용 대기", "붙여넣기 대기"))
    if facts.past_data:
        keep.append(item(KEEP, HOME, title(HOME, HOME), "Past Data 저장 안 함", "Past Data 미저장"))
    if facts.list_edits:
        keep.append(
            item(
                KEEP,
                SCENARIO_MANAGEMENT,
                title(SCENARIO_MANAGEMENT, SCENARIO_MANAGEMENT),
                "목록 편집 저장 안 함",
                "목록 미저장",
                tab=CAPA_SCENARIO_TAB,
            )
        )
    if facts.kept:
        keep.append(item(KEEP, VOC, "VOC", f"적어 둔 답변 {facts.kept:,}건", "VOC 적어 둔 답변"))

    assume: list[dict[str, Any]] = []
    label = facts.equipment_label
    if label:
        scenario_name = label.get("scenario_name")
        revision_no = label.get("revision_no")
        named = (
            f"「{_short(scenario_name.strip())}」"
            if isinstance(scenario_name, str) and scenario_name.strip()
            else ""
        )
        number = f" r{revision_no}" if isinstance(revision_no, int) else ""
        assume.append(
            item(ASSUME, EQUIPMENT, "설비 시나리오", f"가정 {named}{number}".strip(), "설비 가정")
        )
    percent = facts.upeh_percent
    if percent is not None and percent != UPEH_DEFAULT_PERCENT:
        assume.append(
            item(
                ASSUME,
                PROCESS_DETAIL,
                title(PROCESS_DETAIL, PROCESS_DETAIL),
                f"UPEH 가정 {_percent_text(percent)}%",
                "UPEH 가정",
            )
        )
    return [*keep, *assume]


def tab_marks(facts: Facts) -> dict[str, str]:
    """점을 찍을 화면(화면 id → 풍선 꼬리 글) — 지금 `page_tabs.page_unsaved_marks` 와 같은
    글 · 차례.
    풍선 전체는 「<화면 제목> — <꼬리>」 다(화면이 붙인다)."""
    marks: dict[str, list[str]] = {}

    def mark(screen: str, note: str) -> None:
        marks.setdefault(screen, []).append(note)

    for page in facts.pages:
        mark(page.screen, "적용 전 편집: " + ", ".join(page.labels))
    if facts.equipment_unsaved or facts.fab_pending:
        for screen in (EQUIPMENT, SPACE):
            mark(screen, "저장하지 않은 설비 편집")
    if facts.manual_downtime:
        mark(EQUIPMENT, "저장하지 않은 입력 비가동")
    if facts.past_data:
        mark(HOME, "저장하지 않은 Past Data")
    if facts.list_edits:
        mark(SCENARIO_MANAGEMENT, "저장하지 않은 목록 편집")
    if facts.kept:
        mark(VOC, f"적어 둔 답변 {facts.kept:,}건")
    if facts.floor_draft:
        mark(SPACE, "저장하지 않은 층 사용 편집")
    return {screen: " · ".join(notes) for screen, notes in marks.items()}


def payload(facts: Facts) -> dict[str, Any]:
    """창구 응답 — 판 줄 · 탭 점 · 떠날 때 물을까(가정 묶음 밖 줄이 있으면)."""
    items = change_items(facts)
    return {
        "items": items,
        "marks": tab_marks(facts),
        "leave": any(item["group"] != ASSUME for item in items),
    }


# ------------------------------------------------------------------ 서버 편집본에서 모으기


def _who() -> tuple[str, str]:
    from capa_simulation.api import scenario_edits

    return scenario_edits.request_who()


def _plan_facts(user: str, tab: str) -> tuple[int | None, PageDrafts | None]:
    """생산 계획 편집본 — (적용 후 저장 안 함이면 리비전 번호, 적용 전 편집)."""
    from capa_simulation.api import plan_workspace as pw
    from capa_simulation.api import production_plan
    from capa_simulation.api import production_plan_view as view

    plan = pw.BOOK.slot_item(user, tab)
    if plan is None:
        return None, None
    revision = int(plan.base.revision_no or 0) if plan.unsaved else None
    counts = production_plan.pending_counts(plan)
    drafts = tuple(
        f"{view.TITLE} · {view.TABLE_TITLES[table]}" for table, cells in counts.items() if cells
    )
    staged = (f"{view.TITLE} · PKG PLAN 붙여넣기",) if plan.staged is not None else ()
    page = PageDrafts(LOAD_CONVERSION, view.TITLE, drafts, staged) if drafts or staged else None
    return revision, page


def _reference_facts(user: str, tab: str) -> tuple[int | None, PageDrafts | None]:
    """기준 정보 편집본 — (적용 후 저장 안 함이면 리비전 번호, 적용 전 편집)."""
    from capa_simulation.api import reference_data, scenario_edits
    from capa_simulation.api.scenario_save import REFERENCE_PAGE, reference_counts

    revision: int | None = None
    names: list[str] = []
    rules = reference_data.rules()
    for edit in scenario_edits.EDITS.held(user=user, tab=tab):
        if edit.changed and revision is None:
            revision = int(edit.base.revision_no or 0)
        for table, cells in reference_counts(edit).items():
            if cells and table in rules:
                label = f"{REFERENCE_PAGE} · {rules[table].title}"
                if label not in names:
                    names.append(label)
    page = PageDrafts(REFERENCE_DATA, REFERENCE_PAGE, tuple(names)) if names else None
    return revision, page


def _equipment_facts(user: str, tab: str) -> tuple[bool, bool]:
    """(설비 편집 저장 안 함, FAB 배치 대기) — 그 탭 설비 편집본 한 벌(설비 마스터 · Space 배치 —
    `space_draft.unsaved_state`, 미저장 배지 · 쌍 바꿈 거절과 같은 셈). 요청 쌍의 저장본으로 보아
    남의 저장으로 다음 요청에 버려질 편집은 세지 않는다(설비 DB 를 못 읽으면 편집본 그대로 센다)."""
    from capa_simulation.api import shell_status, space_draft

    if space_draft.peek(user, tab) is None:
        return False, False
    try:
        session = shell_status.equipment_session()
    except Exception:  # noqa: BLE001 — 설비 DB 를 못 읽으면 편집본 그대로 센다
        session = None
    count, fab = space_draft.unsaved_state(user, tab, session)
    return count > 0, fab


def _manual_downtime_facts(user: str, tab: str) -> bool:
    """그 탭 입력 비가동 초안에 고친 칸이 있나 — 지금 `manual_downtime_draft_pending`(초안 칸 수
    > 0). Preference 를 열기만 한 초안(고친 칸 0)은 세지 않는다."""
    from capa_simulation.api import grid_drafts
    from capa_simulation.api.available_equipment_view import MANUAL_TABLE
    from capa_simulation.services.edit_grid import change_counts

    item = grid_drafts.BOOK.held(user, tab, MANUAL_TABLE)
    if item is None:
        return False
    with item.lock:
        return int(change_counts(item.draft)[0]) > 0


def _equipment_assumption() -> Mapping[str, Any] | None:
    """요청이 실은 설비 시나리오 쌍이 공식이 아니면 그 라벨(지금 `remembered_equipment_label` 의
    가정 조건 — 공식 시나리오도 아니고 합치지 않은 쌍도 아님). 쌍을 싣지 않은 요청(새 세션 기본값 =
    공식 발행)은 열지 않는다."""
    from capa_simulation.api import shell_status
    from capa_simulation.api.equipment_scenarios import requested_pair

    if requested_pair() is None:
        return None
    session = shell_status.equipment_session()
    if session is None:
        return None
    label = session.label()
    if label.get("official_scenario") or label.get("unmerged"):
        return None
    return dict(label)


def _number(query: Mapping[str, str], name: str) -> float | None:
    raw = query.get(name)
    if raw is None or raw == "":
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def gather(query: Mapping[str, str]) -> Facts:
    """이 요청(사람 · 탭)의 재료를 모은다."""
    from capa_simulation.api import shell_manifest

    user, tab = _who()
    plan_revision, plan_page = _plan_facts(user, tab)
    reference_revision, reference_page = _reference_facts(user, tab)
    unsaved, fab = _equipment_facts(user, tab)
    kept_raw = _number(query, "kept")
    screens = shell_manifest.screens_by_id()
    return Facts(
        scenario_revision=plan_revision if plan_revision is not None else reference_revision,
        equipment_unsaved=unsaved,
        fab_pending=fab,
        pages=tuple(page for page in (reference_page, plan_page) if page is not None),
        kept=max(0, int(kept_raw)) if kept_raw is not None else 0,
        floor_draft=query.get("floor") == "1",
        manual_downtime=_manual_downtime_facts(user, tab),
        past_data=query.get("past") == "1",
        list_edits=query.get("list") == "1",
        equipment_label=_equipment_assumption(),
        upeh_percent=_number(query, "upeh"),
        titles={screen_id: str(item["title"]) for screen_id, item in screens.items()},
        hrefs={screen_id: str(item["href"]) for screen_id, item in screens.items()},
    )


async def changes_route(request: Request) -> JSONResponse:
    """GET /shell/changes?kept=<n>&upeh=<%>&floor=1&past=1&list=1."""
    from starlette.concurrency import run_in_threadpool

    from capa_simulation.api.app import envelope

    facts = await run_in_threadpool(gather, dict(request.query_params))
    return envelope(payload(facts))


ROUTES: Final = [Route("/shell/changes", changes_route, methods=["GET"])]
