# Purpose: 새 서버 설비 시나리오 보관 · 되살리기 · 영구 삭제의 확인 재료와 쓰기 창구를 낸다.

"""시나리오 관리 › 설비 시나리오의 보관 · 되살리기 · 영구 삭제 창구.

보관은 새 화면에만 있다 — 지금 앱은 보관본이 빠진 목록을 읽을 뿐이다
(`EquipmentScenarioCatalog.scenarios`). 세 쓰기 모두 설비 시나리오를 고치는 등급
(`equipment.scenario` — 관리자)이고, 거절 · 같은 누름 거름 · 알림 꼴은 이웃 쓰기
(`equipment_scenario_tools`)와 같다.

- **보관**(`POST /equipment-scenarios/archive`) — 지금 공식은 잠근다. 이 탭이 그 시나리오에 저장하지
  않은 편집(설비 편집 · 입력 비가동)을 들었으면 잠근다 — 보관하면 저장할 곳이 없어진다. 이 탭이
  보던 시나리오를 보관했으면 공식으로 옮길 쌍을 함께 돌려주고(`follow`), 그 시나리오를 보던 다른
  탭은 다음 요청에 공식으로 옮겨 가며 알린다(`pair_move.leave_missing`).
- **되살리기**(`POST …/unarchive` — `…/restore` 는 「이 리비전으로 되돌리기」 다) — 지금 공통 대장과
  맞지 않으면 저장소가 되살리지 않고 그 까닭을 낸다.
- **영구 삭제**(`POST …/purge`) — 이름을 그대로 적고, 화면이 보인 지울 양(`seen`)이 지금과 같을
  때만 지운다.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, fields
from typing import TYPE_CHECKING, Any, Final

from starlette.requests import Request
from starlette.routing import Route

from capa_simulation.api import equipment_scenario_tools as tools
from capa_simulation.api.equipment_scenario_tools import Refused, _writing

if TYPE_CHECKING:
    from capa_simulation.equipment_scenario_activation import EquipmentSession
    from capa_simulation.persistence.equipment_repository import (
        DuckDBEquipmentRepository,
        EquipmentScenarioExtent,
        EquipmentScenarioSummary,
    )

ACTION: Final = "equipment.scenario"
EFFECT_HELP: Final = (
    "보관하면 목록과 고르기에서 빠지고 「보관함」 에서 되살립니다. 보관한 동안 등록된 호기는 "
    "들어가지 않습니다."
)
OFFICIAL_MARK: Final = {"icon": "block", "text": "공식이라 보관 막힘"}
OFFICIAL_HELP: Final = (
    "지금 공식인 설비 시나리오는 보관할 수 없습니다 — 다른 설비 시나리오를 공식으로 지정한 뒤 "
    "보관하세요."
)
UNSAVED_MARK: Final = {"icon": "block", "text": "저장하지 않은 편집이 있어 보관 막힘"}
UNSAVED_HELP: Final = (
    "이 탭에 이 설비 시나리오의 저장하지 않은 편집이 있습니다 — 저장하거나 버린 뒤 보관하세요."
)
GONE_MESSAGE: Final = (
    "고른 설비 시나리오가 그 사이 목록에서 빠져 아무것도 바꾸지 않았습니다 — 다른 사용자가 "
    "보관했거나 영구 삭제했습니다."
)
ARCHIVED_GONE_MESSAGE: Final = (
    "고른 보관본이 그 사이 「보관함」 에서 빠져 아무것도 바꾸지 않았습니다 — 다른 사용자가 "
    "되살렸거나 영구 삭제했습니다."
)
TEXTS: Final[Mapping[str, str]] = {
    "archive": "보관…",
    "archive_run": "보관 실행",
    "box": "보관함",
    "box_empty": "보관한 설비 시나리오가 없습니다.",
    "archived_label": "보관본",
    "unarchive": "되살리기",
    "purge_run": "영구 삭제 실행",
    "purge_locked": "위 칸에 설비 시나리오 이름을 그대로 적으면 풀립니다.",
}


# --------------------------------------------------------------------------- 재료
def _holds_unsaved(session: EquipmentSession, scenario_id: str) -> bool:
    """이 탭이 그 시나리오에 적던, 저장하지 않은 설비 편집이나 입력 비가동을 들었나."""
    from capa_simulation.api import space_draft
    from capa_simulation.api.available_equipment_view import manual_draft_source

    if session.scenario_id == scenario_id and tools.unsaved_edits(session) > 0:
        return True
    source = manual_draft_source(*space_draft.who())
    return source is not None and source[0] == scenario_id


def _archive_tool(session: EquipmentSession, scenario: EquipmentScenarioSummary) -> dict[str, Any]:
    from capa_simulation.services.korean_particle import with_object_particle

    button = TEXTS["archive_run"]
    if scenario.equipment_scenario_id == session.official_scenario_id:
        return {"kind": "locked", "mark": OFFICIAL_MARK, "button": button, "help": OFFICIAL_HELP}
    if _holds_unsaved(session, scenario.equipment_scenario_id):
        return {"kind": "locked", "mark": UNSAVED_MARK, "button": button, "help": UNSAVED_HELP}
    return {
        "kind": "ready",
        "confirm": f"{with_object_particle(f'「{scenario.scenario_name}」')} 보관합니다",
        "help": EFFECT_HELP,
        "help_locked": f"위 확인 체크를 켜면 누를 수 있습니다. {EFFECT_HELP}",
        "button": button,
    }


def scope_line(extent: EquipmentScenarioExtent) -> str:
    """영구 삭제 칸 위 한 줄 — 지울 양과 되돌릴 수 없다는 것."""
    return (
        f"리비전 {extent.revisions:,}개 · 일정 {extent.schedule_rows:,}행 · "
        f"비가동 {extent.downtime_rows:,}행 · 배치 차이 {extent.layout_rows:,}건 · "
        f"입력 비가동 {extent.manual_cells:,}칸 · 공식 지정 이력 {extent.releases:,}건이 "
        "지워지고 되돌릴 수 없습니다."
    )


def _box(database: str, session: EquipmentSession, picked: str | None) -> dict[str, Any]:
    """「보관함」 — 보관본 목록과, 고른 보관본을 지울 때의 양."""
    from capa_simulation.persistence.equipment_cache import get_equipment_repository
    from capa_simulation.services.korean_particle import object_particle

    archived = session.catalog.archived
    if not archived:
        return {"items": [], "picked": None}
    chosen = session.catalog.archived_scenario(picked) or archived[0]
    extent = get_equipment_repository(database).equipment_scenario_extent(
        chosen.equipment_scenario_id
    )
    name = chosen.scenario_name
    return {
        "items": [
            {"id": item.equipment_scenario_id, "name": item.scenario_name} for item in archived
        ],
        "picked": {
            "id": chosen.equipment_scenario_id,
            "name": name,
            "scope": scope_line(extent),
            "seen": asdict(extent),
            "confirm": f"확인: 「{name}」{object_particle(name)} 그대로 적으세요",
        },
    }


def view(
    database: str, session: EquipmentSession, scenario_id: str | None, picked: str | None
) -> dict[str, Any]:
    """고른 시나리오의 「보관…」 칸과 「보관함」 재료. 등급이 모자라면 둘 다 없다(단추째 서지
    않는다)."""
    if not tools._can(ACTION):
        return {"can_change": False, "scenario": None, "archive": None, "box": None, "texts": {}}
    scenario = session.catalog.scenario(scenario_id)
    return {
        "can_change": True,
        "scenario": scenario.equipment_scenario_id if scenario is not None else None,
        "archive": _archive_tool(session, scenario) if scenario is not None else None,
        "box": _box(database, session, picked),
        "texts": dict(TEXTS),
    }


# --------------------------------------------------------------------------- 쓰기
def _named(name: str) -> str:
    from capa_simulation.components.literal_markdown import quoted
    from capa_simulation.services.korean_particle import object_particle

    return f"{quoted(name)}{object_particle(name)}"


def archive(body: Mapping[str, Any]) -> dict[str, Any]:
    """「보관 실행」(`{scenario_id, confirmed}`)."""
    from capa_simulation.api import pair_move, space_draft
    from capa_simulation.api.equipment_scenarios import requested_pair
    from capa_simulation.equipment_scenario_activation import _default_selection
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import get_equipment_repository
    from capa_simulation.persistence.equipment_repository import EquipmentScenarioIsOfficial

    tools._gate(ACTION)
    database = tools._database()
    session = tools._session(database)
    scenario_id = tools._text(body, "scenario_id")
    if body.get("confirmed") is not True:
        raise Refused(422, "not_confirmed", "보관 확인을 체크하세요.")
    scenario = session.catalog.scenario(scenario_id)
    if scenario is None:
        raise tools._refused_after_moved(GONE_MESSAGE, "gone")
    if _holds_unsaved(session, scenario_id):
        raise Refused(409, "unsaved", UNSAVED_HELP)
    held = requested_pair()
    target = _default_selection(session.catalog) if session.scenario_id == scenario_id else None
    try:
        # 이 답과 엇갈려 나간 곁 요청이 같은 옮김을 한 번 더 알리지 않게, 보관과 이 탭의 옮김을 한
        # 줄로 적는다(곁 요청의 옮김도 이 잠금 안에서 적는다 — `pair_move._remember`).
        with space_draft.STORE.tab_lock(*space_draft.who()):
            get_equipment_repository(database).archive_equipment_scenario(scenario_id)
            if held is not None and target is not None:
                pair_move.leave_own(held, target)
    except EquipmentScenarioIsOfficial as error:
        raise tools._refused_after_moved(str(error), "official") from error
    except BOOTSTRAP_ERRORS as error:
        raise tools._failed("보관하지 못했습니다", error) from error
    message = f"설비 시나리오 {_named(scenario.scenario_name)} 보관했습니다."
    follow: dict[str, Any] | None = None
    if target is not None:
        follow = {"scenario_id": target[0], "schedule_revision_id": target[1]}
        message += " 이 탭은 공식 설비 시나리오로 옮겼습니다."
    return tools._written([tools._notice("success", message)], follow=follow)


def _unscheduled_count(
    repository: DuckDBEquipmentRepository, scenario: EquipmentScenarioSummary
) -> int:
    """되살린 시나리오에서 「일정 없음」 인 호기 수 — 결과 글의 곁말이다. 이미 되살린 뒤라 읽지
    못해도 거절하지 않고 0 이다(글에서 빠진다)."""
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS

    try:
        common_id = repository.latest_revision_id()
        if common_id is None:
            return 0
        snapshot = repository.load_merged_snapshot(common_id, scenario.latest_schedule_revision_id)
    except BOOTSTRAP_ERRORS:
        return 0
    return len(snapshot.unscheduled_units)


def unarchive(body: Mapping[str, Any]) -> dict[str, Any]:
    """「되살리기」(`{scenario_id}`) — 맞지 않으면 되살리지 않고 그 까닭을 낸다."""
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import get_equipment_repository

    tools._gate(ACTION)
    database = tools._database()
    session = tools._session(database)
    scenario_id = tools._text(body, "scenario_id")
    if session.catalog.archived_scenario(scenario_id) is None:
        raise tools._refused_after_moved(ARCHIVED_GONE_MESSAGE, "gone")
    repository = get_equipment_repository(database)
    try:
        restored = repository.unarchive_equipment_scenario(scenario_id)
    except BOOTSTRAP_ERRORS as error:
        raise tools._failed("되살리지 않았습니다", error) from error
    missing = _unscheduled_count(repository, restored)
    message = f"설비 시나리오 {_named(restored.scenario_name)} 되살렸습니다."
    if missing:
        message = message.removesuffix(".") + f" — 일정 없음 {missing:,}대"
    return tools._written(
        [tools._notice("success", message)], pick_scenario=restored.equipment_scenario_id
    )


def _seen_extent(body: Mapping[str, Any]) -> EquipmentScenarioExtent:
    """화면이 보인 지울 양 — 꼴이 틀리면 거절."""
    from capa_simulation.components.write_guard import SEEN_MISSING_MESSAGE
    from capa_simulation.persistence.equipment_repository import EquipmentScenarioExtent

    seen = body.get("seen")
    names = {field.name for field in fields(EquipmentScenarioExtent)}
    if (
        not isinstance(seen, dict)
        or set(seen) != names
        or not all(
            isinstance(value, int) and not isinstance(value, bool) for value in seen.values()
        )
    ):
        raise Refused(422, "seen_missing", SEEN_MISSING_MESSAGE)
    return EquipmentScenarioExtent(**seen)


def purge(body: Mapping[str, Any]) -> dict[str, Any]:
    """「영구 삭제 실행」(`{scenario_id, typed, seen}`)."""
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import (
        clear_equipment_snapshot_cache,
        get_equipment_repository,
    )

    tools._gate(ACTION)
    database = tools._database()
    session = tools._session(database)
    scenario_id = tools._text(body, "scenario_id")
    archived = session.catalog.archived_scenario(scenario_id)
    if archived is None:
        raise tools._refused_after_moved(ARCHIVED_GONE_MESSAGE, "gone")
    typed = tools._text(body, "typed")
    if typed.strip() != archived.scenario_name:
        raise Refused(422, "not_confirmed", TEXTS["purge_locked"])
    repository = get_equipment_repository(database)
    seen = _seen_extent(body)
    try:
        extent = repository.purge_equipment_scenario(scenario_id, typed_name=typed, expected=seen)
    except BOOTSTRAP_ERRORS as error:
        raise tools._refused_after_moved(f"영구 삭제하지 않았습니다 — {error}") from error
    # 지운 리비전의 본문 · 목록이 리비전 id 를 키로 캐시에 남는다.
    clear_equipment_snapshot_cache()
    message = (
        f"설비 시나리오 {_named(archived.scenario_name)} 영구 삭제했습니다 — 리비전 "
        f"{extent.revisions:,}개"
    )
    return tools._written([tools._notice("success", message)])


# --------------------------------------------------------------------------- 창구
def _view(request: Request) -> dict[str, Any]:
    database = tools._database()
    session = tools._session(database)
    query = request.query_params
    return view(database, session, query.get("scenario") or None, query.get("archived") or None)


def routes() -> list[Route]:
    return [
        Route("/equipment-scenarios/archived", tools._reading(_view), methods=["GET"]),
        Route("/equipment-scenarios/archive", _writing(archive), methods=["POST"]),
        Route("/equipment-scenarios/unarchive", _writing(unarchive), methods=["POST"]),
        Route("/equipment-scenarios/purge", _writing(purge), methods=["POST"]),
    ]
