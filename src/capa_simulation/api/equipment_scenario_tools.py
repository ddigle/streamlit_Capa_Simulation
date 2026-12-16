# Purpose: 새 서버 설비 시나리오 쓰기 · 사이드바 설비 시나리오 팝업 · 미저장 표지 창구를 낸다.

"""설비 시나리오 쓰기 창구(React 판 시험 빌드 3차 — 갈래 eq-scenario).

지금 앱의 시나리오 관리 「설비 시나리오」 탭 쓰기(`components/equipment_scenario_management.py`
— 이름 바꾸기 · 배치 차이 모두 지우기 · 이 리비전으로 되돌리기 · 여기서 새 시나리오 ·
리비전명 · 공식으로 지정 · 옛 배포 흔적 「이대로 이어 쓰기」)와 사이드바 「설비 시나리오」
팝업(`components/equipment_scenario_status.py` — 불러오기 · 저장 구획), 설비 편집 미저장
배지를 낸다.

- **확인 글은 서버가 짓는다**(결정 4 · 9). 팝오버마다 값 줄 · 확인 체크 글 · 단추 풍선 · 잠금
  까닭을 지금 함수 그대로(`restore_value_line` · `branch_button_help` · `publish_layout_lines`
  …) 불러 `GET /equipment-scenarios/tools` 가 한 번에 싣는다. 확인 글을 정한 값(지금 화면의
  체크 key 꼬리 `restore_seen_token` · `publish_seen_token` · 「배치 차이 모두 지우기」 최신 ·
  이어 쓰기 셋)을 `token` 으로 함께 싣고, 쓰기는 그 `token` 을 돌려받아 지금 값과 견준
  뒤(다르면 쓰지 않고 지금 화면의 「확인한 뒤 … 바뀌어」 글로 거절) **그 값을** 저장소
  대조값으로 넘긴다 — 목록 캐시가 늦어도 저장소가 쓰기 잠금 안에서 거절한다.
- **같은 누름 거름.** 지금 화면의 `save_remembered` · `write_once_value`(세션 짝 · 세대)는
  쓰기 창구의 `Idempotency-Key`(`write_gate.BOOK`)가 맡는다 — 같은 열쇠의 둘째 요청은 쓰지
  않고 첫 답을 받는다.
- **고칠 수 있는 거절은 200 + `refused`**(다시 볼 확인 글 · 남이 먼저 바꾼 이름 · 막힘) —
  화면이 탭 맨 위 거절 칸과 알림창에 낸다(지금 `_refused` — UI-NTF-03 의 예외 「확인 칸을
  다시 세우는 거절」). 등급 거절은 창구 앞(`write_gate.grade_refusal` — 감사 한 줄)과 저장소
  벽(`@audited`) 모두 403 봉투다.
- **세션 옮기기.** 쓰기가 그 시나리오에 새 리비전을 만들면 지금 화면은 리비전 상자를 새
  리비전에 두고, 이 세션이 그 시나리오를 보고 있고 저장하지 않은 설비 편집이 없으면 세션을
  옮긴다(`_follow_new_revision`). 옮기면 저장하지 않은 입력 비가동이 버려질 때(값이 다른
  리비전으로 되돌림)도 옮기지 않는다. 새 판은 쌍을 브라우저가 들므로(결정 7) 응답 `follow` 에
  옮길 쌍을 싣고 화면이 바꾼다. 「이 세션」 은 요청 머리 `X-Capa-Eq` 의 쌍(없으면 새 세션
  기본값), 미저장은 그 탭의 서버 편집본(설비 마스터 · Space 배치)이다.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

if TYPE_CHECKING:
    from capa_simulation.equipment_scenario_activation import EquipmentSession
    from capa_simulation.persistence.equipment_repository import (
        EquipmentRelease,
        EquipmentScenarioSummary,
        EquipmentScheduleRevisionSummary,
    )

# 「저장」 구획을 세우는 화면(지금 `equipment_scenario_status.SAVE_PAGES` — 파일 이름 = 화면 id).
SAVE_SCREENS: Final = frozenset({"available_equipment_status", "required_shortening"})
_BODY_LIMIT: Final = 64 * 1024


class Refused(Exception):
    """창구 거절 — 상태 · 코드 · 사람이 읽는 글(지금 화면 글)."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


# --------------------------------------------------------------------------- 바탕
def _database() -> str:
    from capa_simulation.api import equipment_scenarios

    return equipment_scenarios._database()


def _session(database: str, *, advance: bool = True) -> EquipmentSession:
    """요청 쌍(머리 `X-Capa-Eq` — 없으면 새 세션 기본값)의 설비 세션."""
    from capa_simulation.api import equipment_scenarios

    return equipment_scenarios.open_session(
        database, equipment_scenarios.requested_pair(), advance=advance
    )


def unsaved_edits(session: EquipmentSession | None = None) -> int:
    """그 탭의 저장하지 않은 설비 편집 수(설비 편집본 한 벌 — 설비 마스터 · Space 배치). `session`
    (요청 쌍)을 주면 남의 저장으로 다음 요청에 버려질 편집은 세지 않는다."""
    from capa_simulation.api import equipment_scenarios, space_draft

    user, tab = space_draft.who()
    return equipment_scenarios._equipment_edits(user, tab, session)


def _plain(markdown: str) -> str:
    """지금 화면은 마크다운 원문(`literal_markdown` · `quoted` 로 막은 글)을 알림창에 낸다 — 새
    화면은 평문이라 막은 글자를 푼다(`alerts.plain_text`)."""
    from capa_simulation import alerts

    lines = [alerts.plain_text(line) for line in str(markdown).splitlines()]
    return "\n".join(line for line in lines if line)


def _icon_line(markup: str) -> dict[str, str]:
    """`:material/verified: 이미 공식 리비전` → {icon, text}."""
    from capa_simulation.api.shell_status import _icon_text

    return _icon_text(markup)


def _notice(kind: str, text: str, **extra: Any) -> dict[str, Any]:
    return {"kind": kind, "text": _plain(text), **extra}


def _can(action: str) -> bool:
    from capa_simulation.auth import request_context

    return request_context.screen_allowed(action)


def _scenario(session: EquipmentSession, scenario_id: str) -> EquipmentScenarioSummary:
    found = session.catalog.scenario(scenario_id)
    if found is None:
        raise Refused(
            404, "no_scenario", "그 설비 시나리오를 찾을 수 없습니다 — 목록을 다시 보세요."
        )
    return found


def _revision(
    database: str, scenario_id: str, revision_id: str
) -> EquipmentScheduleRevisionSummary:
    from capa_simulation.persistence.equipment_cache import load_equipment_schedule_revisions

    for item in load_equipment_schedule_revisions(database, scenario_id):
        if item.schedule_revision_id == revision_id:
            return item
    raise Refused(404, "no_revision", "그 리비전을 찾을 수 없습니다 — 목록을 다시 보세요.")


def _text(body: Mapping[str, Any], name: str) -> str:
    value = body.get(name, "")
    if value is None:
        return ""
    if not isinstance(value, str):
        raise Refused(422, f"bad_{name}", f"글이 아닌 값을 받았습니다: {name}")
    return value


MANUAL_KEPT_TEXT: Final = (
    " 저장하지 않은 입력 비가동이 있어 이 탭은 r{held}에 그대로 있습니다 — 최신 r{latest}"
    "{particle} 불러오면 그 칸은 버려집니다."
)


@dataclass(frozen=True)
class _Followed:
    """새 리비전을 쓴 뒤의 이 탭 — 옮김 · 설비 편집 때문에 남김 · 화면이 옮길 쌍 · 입력 비가동
    때문에 남겼을 때 알림 끝에 잇는 글."""

    moved: bool = False
    kept: bool = False
    pair: dict[str, str] | None = None
    manual: str = ""


def _follow(
    session: EquipmentSession, scenario: EquipmentScenarioSummary, new_revision_id: str
) -> _Followed:
    """지금 `_follow_new_revision` 그대로: 이 요청의 세션이 그 시나리오를 보고 있을 때만, 그 탭에
    저장하지 않은 설비 편집이 있으면 옮기지 않는다. 저장하지 않은 입력 비가동은 새 리비전의 값이
    달라 옮기면 버려질 때만 남긴다(값이 같으면 들고 옮긴다)."""
    from capa_simulation.api import pair_move
    from capa_simulation.api.available_equipment_view import manual_cells_lost
    from capa_simulation.persistence.equipment_cache import (
        clear_equipment_snapshot_cache,
        get_equipment_repository,
    )
    from capa_simulation.services.korean_particle import object_particle

    if session.scenario_id != scenario.equipment_scenario_id:
        return _Followed()
    if unsaved_edits() > 0:
        return _Followed(kept=True)
    created = get_equipment_repository(_database()).schedule_revision_summary(new_revision_id)
    if created is not None and manual_cells_lost(session, created.manual_hash):
        latest = created.revision_no
        return _Followed(
            manual=MANUAL_KEPT_TEXT.format(
                held=session.revision_no, latest=latest, particle=object_particle(f"r{latest}")
            )
        )
    clear_equipment_snapshot_cache()
    seen = (scenario.equipment_scenario_id, session.schedule_revision_id)
    pair_move.followed(seen, (scenario.equipment_scenario_id, new_revision_id))
    pair = {"scenario_id": scenario.equipment_scenario_id, "schedule_revision_id": new_revision_id}
    return _Followed(moved=True, pair=pair)


def follow_after_save(
    scenario_id: str | None, schedule_revision_id: str | None
) -> dict[str, str] | None:
    """제 설비 저장 뒤 — 그 저장이 이 시나리오에 새 일정 리비전(`schedule_revision_id`)을 썼고
    이 탭이 그 시나리오의 다른 리비전을 쌍으로 들고 있으면 새 리비전으로 옮길 쌍.

    지금 앱은 일정을 저장한 세션이 새 리비전으로 옮겨 가고, 공통 칸만 저장하면 고른 리비전을 그대로
    둔다(`test_an_own_schedule_save_moves_the_selection_and_a_common_save_keeps_it`). 새 판은 쌍을
    브라우저가 들므로(결정 7) 옮길 쌍을 돌려주고 화면이 바꾼다. 쌍을 싣지 않은 탭(새 세션
    기본값)이나 다른 시나리오를 든 탭은 None."""
    from capa_simulation.api import equipment_scenarios, pair_move

    pair = equipment_scenarios.requested_pair()
    if not scenario_id or not schedule_revision_id or pair is None or pair[0] != scenario_id:
        return None
    if pair[1] == schedule_revision_id:
        return None
    pair_move.followed(pair, (scenario_id, schedule_revision_id))
    return {"scenario_id": scenario_id, "schedule_revision_id": schedule_revision_id}


def _written(
    notices: list[dict[str, Any]],
    *,
    follow: dict[str, str] | None = None,
    pick: str | None = None,
    **extra: Any,
) -> dict[str, Any]:
    """쓰기 뒤 — 목록 캐시를 비우고(저장소는 캐시 경계를 모른다 — 지금 `_written`) 화면 몫을
    싣는다."""
    from capa_simulation.persistence.equipment_cache import clear_equipment_scenario_cache

    clear_equipment_scenario_cache()
    return {"notices": notices, "follow": follow, "pick_revision": pick, **extra}


def _refused_after_moved(message: str, code: str = "moved") -> Refused:
    """그 사이 남의 쓰기로 거절 — 공통 최신 · 목록을 다시 읽게 비운다(지금 `_refused`)."""
    from capa_simulation.persistence.equipment_cache import (
        clear_equipment_scenario_cache,
        clear_equipment_snapshot_cache,
    )

    clear_equipment_snapshot_cache()
    clear_equipment_scenario_cache()
    return Refused(409, code, _plain(message))


def _failed(prefix: str, error: BaseException) -> Refused:
    """아무것도 쓰지 않은 저장소 거부(겹친 이름 · 합칠 수 없는 리비전 …) — 지금 `st.error` 글."""
    from capa_simulation.page_bootstrap import bootstrap_error_message

    return Refused(409, "failed", f"{prefix}: {bootstrap_error_message(error)}")


# --------------------------------------------------------------------------- 확인 글(탭)
def _restore_tool(
    database: str,
    session: EquipmentSession,
    scenario: EquipmentScenarioSummary,
    revision: EquipmentScheduleRevisionSummary,
) -> dict[str, Any]:
    """「이 리비전으로 되돌리기」 팝오버 — 지금 `_render_restore` 의 갈래 그대로(최신 · 옛 배포
    막힘 · 읽기 실패 · 쓸 것 없음 · 확인)."""
    from capa_simulation.components import equipment_scenario_management as em
    from capa_simulation.components.equipment_save_fields import SAVED_BY_LABEL
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.services.equipment_scenario import restore_writes_nothing
    from capa_simulation.services.korean_particle import topic_particle

    if revision.schedule_revision_id == scenario.latest_schedule_revision_id:
        title = f"r{revision.revision_no}"
        return {
            "kind": "latest",
            "captions": [
                f"{title}{topic_particle(title)} 「{scenario.scenario_name}」 의 최신이라 "
                "되돌릴 것이 없습니다."
            ],
        }
    if session.legacy_trace_count:
        return _legacy_locked(session.legacy_trace_count, "되돌리기", "history")
    try:
        common_id = em._latest_common_id(database)
        preview = em._preview_for(database, common_id, scenario, revision)
    except BOOTSTRAP_ERRORS as error:
        return {"kind": "error", "text": f"되돌릴 수 없습니다: {bootstrap_error_message(error)}"}
    release_no = session.catalog.release_no or 0
    official = session.official_scenario_id == scenario.equipment_scenario_id
    if restore_writes_nothing(preview, official_scenario=official):
        marker = em.restore_layout_marker(revision, preview, official_scenario=official)
        same = "일정·비가동과" if official else "일정·비가동·가정 배치와"
        return {
            "kind": "nothing",
            "captions": [
                *([marker] if marker else []),
                f"최신 r{scenario.latest_revision_no}의 {same} 모두 같아 되돌릴 것이 없습니다.",
            ],
        }
    detail = em.restore_button_help(scenario, revision, preview, official_scenario=official)
    manual = preview.manual_changed_cells
    return {
        "kind": "ready",
        "value_line": _plain(
            em.restore_value_line(
                scenario,
                revision,
                preview,
                official_scenario=official,
                release=session.catalog.latest_release,
            )
        )
        + (f" · 입력 비가동 {manual:,}칸 바뀜" if manual else ""),
        "confirm": _plain(em.restore_confirm_label(revision, preview)),
        "help": _plain(detail),
        "help_locked": _plain(em._confirm_help(detail, agreed=False)),
        "token": em.restore_seen_token(
            scenario, revision, common_id=common_id, release_no=release_no
        ),
        "fields": {
            "name": "새 리비전명(선택)",
            "name_placeholder": f"예: r{revision.revision_no} 일정 복원",
            "name_max": em.REVISION_NAME_MAX_CHARS,
            "note": "변경 메모(선택)",
            "saved_by": SAVED_BY_LABEL,
        },
        "button": "되돌리기",
    }


def _legacy_locked(count: int, label: str, icon: str) -> dict[str, Any]:
    """옛 배포 흔적으로 막힌 쓰기 팝오버 — 표지 한 마디 · 꺼진 단추
    풍선(`_render_legacy_locked_write`)."""
    from capa_simulation.components import equipment_scenario_management as em

    return {
        "kind": "legacy",
        "mark": _icon_line(em.LEGACY_TRACE_BLOCKED_LINE),
        "button": label,
        "icon": icon,
        "help": em.legacy_trace_lock_line(count),
    }


def _branch_tool(
    database: str,
    scenario: EquipmentScenarioSummary,
    revision: EquipmentScheduleRevisionSummary,
) -> dict[str, Any]:
    from capa_simulation.components import equipment_scenario_management as em
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message

    try:
        preview = em._preview_for(database, em._latest_common_id(database), scenario, revision)
    except BOOTSTRAP_ERRORS as error:
        return {
            "kind": "error",
            "text": "이 리비전에서 새 시나리오를 만들 수 없습니다: "
            + bootstrap_error_message(error),
        }
    return {
        "kind": "ready",
        "value_line": _plain(em.branch_value_line(revision, preview)),
        "help": _plain(em.branch_button_help(revision, preview)),
        "fields": {
            "name": "새 설비 시나리오 이름",
            "name_placeholder": "예: 셋업 실무",
            "created_by": "만든 사람(선택)",
        },
        "button": "새 시나리오 만들기",
    }


def _manual_difference(
    database: str, release: EquipmentRelease | None, revision: EquipmentScheduleRevisionSummary
) -> int:
    """지금 공식과 값이 다른 입력 비가동 칸 수 — 이 리비전을 공식으로 지정하면 공식 값이 그만큼
    바뀐다."""
    from capa_simulation.persistence.equipment_cache import load_schedule_manual_downtime
    from capa_simulation.services.manual_downtime import changed_cell_count

    if release is None:
        return 0
    now, after = (
        load_schedule_manual_downtime(database, item).rows
        for item in (release.schedule_revision_id, revision.schedule_revision_id)
    )
    return changed_cell_count(now, after)


def _publish_tool(
    database: str,
    session: EquipmentSession,
    scenario: EquipmentScenarioSummary,
    revision: EquipmentScheduleRevisionSummary,
) -> dict[str, Any]:
    """「공식으로 지정」 팝오버 — 지금 `_render_publish` 의 확인 글 · 막힘 · 「이미 공식」."""
    from capa_simulation.components import equipment_scenario_management as em
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import load_layout_publish_preview

    release_no = session.catalog.release_no or 0
    lines = [_plain(line) for line in em.publish_preview(session, scenario, revision)]
    released = em.already_official(session, revision)
    shown: list[dict[str, str]] = [{"text": lines[0]}]
    if released:
        shown.append(_icon_line(em.ALREADY_OFFICIAL_LINE))
    try:
        layout = load_layout_publish_preview(
            database,
            em._latest_common_id(database),
            revision.schedule_revision_id,
            scenario.latest_schedule_revision_id,
        )
    except BOOTSTRAP_ERRORS as error:
        return {
            "kind": "error",
            "text": f"지정 확인 글을 만들지 못했습니다: {bootstrap_error_message(error)}",
        }
    release = session.catalog.latest_release
    layout_lines, blocked = em.publish_layout_lines(
        scenario,
        revision,
        layout,
        official=scenario.equipment_scenario_id == session.official_scenario_id,
        newest_released=release is not None
        and release.schedule_revision_id == scenario.latest_schedule_revision_id,
    )
    if blocked and not released:
        shown.append(_icon_line(em.LAYOUT_BLOCKED_LINE))
    elif not blocked:
        shown.extend({"icon": "layers", "text": _plain(line)} for line in layout_lines)
    manual = _manual_difference(database, release, revision)
    if manual and not blocked:
        shown.append({"icon": "event_busy", "text": f"입력 비가동 {manual:,}칸이 지금 공식과 다름"})
    disabled = blocked or released
    help_text = " ".join(
        [
            *([em.ALREADY_OFFICIAL_HELP] if released else []),
            *(layout_lines if blocked and not released else []),
            em.PUBLISH_BUTTON_HELP,
        ]
    )
    return {
        "kind": "ready",
        "lines": shown,
        "disabled": disabled,
        "help": _plain(help_text),
        "token": em.publish_seen_token(scenario, revision, release_no),
        "fields": {"released_by": "지정자(선택)", "note": "공식 지정 메모(선택)"},
        "button": "공식으로 지정",
    }


def _clear_tool(session: EquipmentSession, scenario: EquipmentScenarioSummary) -> dict[str, Any]:
    from capa_simulation.components import equipment_scenario_management as em
    from capa_simulation.components.equipment_save_fields import SAVED_BY_LABEL

    if session.legacy_trace_count:
        return _legacy_locked(session.legacy_trace_count, "배치 차이 모두 지우기", "layers_clear")
    detail = em.clear_layout_button_help(scenario)
    return {
        "kind": "ready",
        "value_line": _plain(em.clear_layout_value_line(scenario)),
        "confirm": "배치 차이를 모두 지우고 공식 배치로 돌립니다",
        "help": _plain(detail),
        "help_locked": _plain(em._confirm_help(detail, agreed=False)),
        "token": {
            "scenario": scenario.equipment_scenario_id,
            "latest": scenario.latest_schedule_revision_id,
            "latest_no": scenario.latest_revision_no,
        },
        "fields": {"note": "변경 메모(선택)", "saved_by": SAVED_BY_LABEL},
        "button": "배치 차이 모두 지우기",
    }


def _legacy_tool(database: str, count: int) -> dict[str, Any] | None:
    """옛 배포 흔적 칸 — 값 한 줄과 「이대로 이어 쓰기」(개발자만 — 지금 `_render_legacy_trace`)."""
    from capa_simulation.components import equipment_scenario_management as em
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import load_legacy_trace_review

    if not count:
        return None
    head = _icon_line(em.legacy_trace_value_line(count))
    if not _can("equipment.legacy_ack"):
        return {"line": head, "kind": "view"}
    try:
        review = load_legacy_trace_review(database)
    except BOOTSTRAP_ERRORS as error:
        return {
            "line": head,
            "kind": "error",
            "text": f"옛 배포 흔적을 읽지 못했습니다: {bootstrap_error_message(error)}",
        }
    if review.refusal is not None:
        return {
            "line": head,
            "kind": "blocked",
            "mark": _icon_line(em.CONTINUE_BLOCKED_LINE),
            "button": "이대로 이어 쓰기",
            "help": (
                "옛 배포로 저장한 공통 대장이 설비 시나리오 일정과 합쳐지지 않아 이어 쓸 수 "
                f"없습니다 — {review.refusal} 런북 4-2 대로 백업을 복원하세요."
            ),
        }
    return {
        "line": head,
        "kind": "ready",
        "confirm": _plain(em.continue_confirm_label(review)),
        "button": "이대로 이어 쓰기",
        "help": _plain(em.CONTINUE_BUTTON_HELP),
        "help_locked": _plain(em._confirm_help(em.CONTINUE_BUTTON_HELP, agreed=False)),
        "token": {
            "count": count,
            "trace_no": review.trace_revision_no or 0,
            "dropped": review.dropped_units,
        },
    }


def tools(
    database: str,
    session: EquipmentSession,
    scenario_id: str | None,
    revision_id: str | None,
    clear_seen: object = None,
) -> dict[str, Any]:
    """탭 쓰기 팝오버의 확인 글 묶음 — 고른 시나리오 몫(이름 · 배치 차이 지우기)과 고른 리비전 몫
    (불러오기 · 되돌리기 · 새 시나리오 · 리비전명 · 공식 지정), 옛 배포 흔적 칸.

    `clear_seen` 은 화면이 「배치 차이 모두 지우기」 확인 체크를 켠 채 쥔 값(`token`)이다 — 그
    사이 그 시나리오 최신이 바뀌었으면 체크가 풀린 까닭 한 줄을 `clear_unchecked` 로 싣는다(지금
    앞 회차 `CLEAR_LAYOUT_AGREED_KEY` 로 짓는 `clear_layout_unchecked_notice` — 다시 받는 때가
    지금 회차)."""
    from capa_simulation.components import equipment_scenario_management as em

    can_change = _can("equipment.scenario")
    can_publish = _can("equipment.publish")
    data: dict[str, Any] = {
        "can_change": can_change,
        "can_publish": can_publish,
        "legacy": _legacy_tool(database, session.legacy_trace_count),
        "scenario": None,
        "revision": None,
        "texts": {
            "rename": "시나리오 이름 바꾸기",
            "rename_field": "이름",
            "rename_button": "이름 바꾸기",
            "clear": "배치 차이 모두 지우기",
            "restore": "이 리비전으로 되돌리기",
            "branch": "여기서 새 시나리오",
            "revision_name": "리비전명",
            "revision_name_button": "리비전명 저장",
            "publish": "공식으로 지정",
        },
    }
    if not scenario_id or session.catalog.scenario(scenario_id) is None:
        return data
    scenario = _scenario(session, scenario_id)
    clearable = em.clearable_layout(session, scenario)
    data["scenario"] = {
        "id": scenario.equipment_scenario_id,
        "name": scenario.scenario_name,
        "latest": scenario.latest_schedule_revision_id,
        "latest_no": scenario.latest_revision_no,
        "clear": _clear_tool(session, scenario) if clearable and can_change else None,
        "clearable": clearable,
        "clear_unchecked": None,
    }
    if clear_seen is not None and can_change:
        unchecked = em.clear_layout_unchecked_notice(clear_seen, scenario, clearable=clearable)
        data["scenario"]["clear_unchecked"] = None if unchecked is None else _plain(unchecked)
    if not revision_id:
        return data
    try:
        revision = _revision(database, scenario_id, revision_id)
    except Refused:
        return data
    data["revision"] = {
        "id": revision.schedule_revision_id,
        "no": revision.revision_no,
        "name": revision.revision_name or "",
        "name_help": em.revision_name_help(revision.revision_no),
        "name_max": em.REVISION_NAME_MAX_CHARS,
        "restore": _restore_tool(database, session, scenario, revision) if can_change else None,
        "branch": _branch_tool(database, scenario, revision) if can_change else None,
        "publish": _publish_tool(database, session, scenario, revision) if can_publish else None,
    }
    return data


# --------------------------------------------------------------------------- 쓰기
def _gate(action: str) -> None:
    """창구 앞 등급 판정 — 못 하면 감사 한 줄을 남기고 403(지금 화면은 단추째 세우지 않는다)."""
    from capa_simulation.api.write_gate import grade_refusal

    refused = grade_refusal(action)
    if refused is not None:
        raise _GradeRefused(*refused)


class _GradeRefused(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def rename_scenario(body: Mapping[str, Any]) -> dict[str, Any]:
    """「이름 바꾸기」 — 칸을 세울 때 본 이름(`seen_name`)과 대조하는 비교 후 쓰기."""
    from capa_simulation.components import equipment_scenario_management as em
    from capa_simulation.components.literal_markdown import literal_markdown
    from capa_simulation.components.write_guard import SEEN_MISSING_MESSAGE
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import get_equipment_repository
    from capa_simulation.persistence.equipment_repository import (
        EquipmentScenarioNameMoved,
        scenario_name_moved_message,
    )

    _gate("equipment.scenario")
    database = _database()
    scenario_id = _text(body, "scenario_id")
    name = _text(body, "name")
    seen_name = body.get("seen_name")
    if not isinstance(seen_name, str):
        raise Refused(422, "seen_missing", SEEN_MISSING_MESSAGE)
    try:
        renamed = get_equipment_repository(database).rename_equipment_scenario(
            scenario_id, name=name, expected_name=seen_name
        )
    except EquipmentScenarioNameMoved as error:
        raise _refused_after_moved(
            "설비 시나리오 이름을 바꾸지 않았습니다 — "
            + scenario_name_moved_message(literal_markdown(error.current))
        ) from error
    except BOOTSTRAP_ERRORS as error:
        raise _failed("이름을 바꾸지 못했습니다", error) from error
    if renamed.scenario_name == seen_name:
        return _written([_notice("info", em.SCENARIO_NAME_UNCHANGED_MESSAGE, place="beside")])
    return _written(
        [_notice("success", em._scenario_renamed_message(renamed.scenario_name))],
        name=renamed.scenario_name,
    )


def rename_revision(body: Mapping[str, Any]) -> dict[str, Any]:
    """「리비전명 저장」 — 비우면 지운다. 본 이름(`seen_name` — 빈 글은 「이름 없음」 을 본 것)과
    대조한다."""
    from capa_simulation.components import equipment_scenario_management as em
    from capa_simulation.components.literal_markdown import literal_markdown
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import get_equipment_repository
    from capa_simulation.persistence.equipment_repository import (
        EquipmentScheduleRevisionNameMoved,
        schedule_revision_name_moved_message,
    )

    _gate("equipment.scenario")
    database = _database()
    session = _session(database)
    scenario = _scenario(session, _text(body, "scenario_id"))
    revision = _revision(database, scenario.equipment_scenario_id, _text(body, "revision_id"))
    label = _text(body, "name")
    seen_name = _text(body, "seen_name")
    try:
        renamed = get_equipment_repository(database).rename_schedule_revision(
            revision.schedule_revision_id, name=label, expected_name=seen_name or None
        )
    except EquipmentScheduleRevisionNameMoved as error:
        raise _refused_after_moved(
            "리비전명을 바꾸지 않았습니다 — "
            + schedule_revision_name_moved_message(
                literal_markdown(error.current) if error.current is not None else None
            )
        ) from error
    except BOOTSTRAP_ERRORS as error:
        raise _failed("리비전명을 바꾸지 못했습니다", error) from error
    if (renamed.revision_name or "") == seen_name:
        return _written([_notice("info", em.REVISION_NAME_UNCHANGED_MESSAGE, place="beside")])
    return _written(
        [_notice("success", em._revision_name_message(scenario, renamed, renamed.revision_name))],
        name=renamed.revision_name or "",
    )


def clone(body: Mapping[str, Any]) -> dict[str, Any]:
    """「새 시나리오 만들기」 — 고른 리비전을 r1 로 든 새 설비 시나리오(복제로만 만든다)."""
    from capa_simulation.components import equipment_scenario_management as em
    from capa_simulation.components.literal_markdown import literal_markdown, quoted
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import get_equipment_repository

    _gate("equipment.scenario")
    database = _database()
    session = _session(database)
    scenario = _scenario(session, _text(body, "scenario_id"))
    revision = _revision(database, scenario.equipment_scenario_id, _text(body, "revision_id"))
    new_name = _text(body, "name")
    created_by = _text(body, "created_by")
    try:
        created = get_equipment_repository(database).clone_equipment_scenario(
            revision.schedule_revision_id, name=new_name, created_by=created_by or None
        )
    except BOOTSTRAP_ERRORS as error:
        raise _failed("새 시나리오를 만들지 못했습니다", error) from error
    title = f"r{revision.revision_no}"
    carried = em.stored_layout_words(*created.latest_layout_rows)
    layout_note = f" {title}의 가정 배치(차이 {carried})도 함께 옮겼습니다." if carried else ""
    message = (
        f"{quoted(scenario.scenario_name)} {title}에서 설비 시나리오 "
        f"「{literal_markdown(created.scenario_name)}」 r1을 만들었습니다 — 설비 화면의 "
        "사이드바 설비 시나리오 줄이나 이 탭의 「이 리비전 불러오기」로 올립니다."
        f"{layout_note}"
    )
    return _written([_notice("success", message)], created=created.equipment_scenario_id)


def _restore_expected(token: object, scenario_id: str, revision_id: str) -> tuple[str, str, int]:
    """되돌리기 `token`(`restore_seen_token` — 「시나리오__리비전__최신__공통__공식 번호」)에서
    저장소 대조값(공통, 최신, 공식 번호)을 꺼낸다. 다른 리비전 것이거나 꼴이 틀리면 거절."""
    from capa_simulation.components.write_guard import SEEN_MISSING_MESSAGE

    parts = token.split("__") if isinstance(token, str) else []
    if len(parts) != 5 or parts[0] != scenario_id or parts[1] != revision_id:
        raise Refused(422, "seen_missing", SEEN_MISSING_MESSAGE)
    try:
        release_no = int(parts[4])
    except ValueError as error:
        raise Refused(422, "seen_missing", SEEN_MISSING_MESSAGE) from error
    return parts[3], parts[2], release_no


def restore(body: Mapping[str, Any]) -> dict[str, Any]:
    """「되돌리기」 — 확인 글을 정한 값(`token`)이 지금과 같을 때만, 그 값을 대조값으로 넘긴다."""
    from capa_simulation.components import equipment_scenario_management as em
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import get_equipment_repository
    from capa_simulation.persistence.equipment_repository import (
        EquipmentLayoutRoleChanged,
        EquipmentReleaseMoved,
        EquipmentRevisionConflict,
    )
    from capa_simulation.services.equipment_scenario import restore_writes_nothing
    from capa_simulation.services.korean_particle import with_object_particle

    _gate("equipment.scenario")
    database = _database()
    session = _session(database)
    scenario = _scenario(session, _text(body, "scenario_id"))
    revision = _revision(database, scenario.equipment_scenario_id, _text(body, "revision_id"))
    common_id, latest_id, release_no = _restore_expected(
        body.get("token"), scenario.equipment_scenario_id, revision.schedule_revision_id
    )
    if session.legacy_trace_count:
        raise Refused(409, "legacy_trace", em.legacy_trace_lock_line(session.legacy_trace_count))
    official = session.official_scenario_id == scenario.equipment_scenario_id
    try:
        now_common = em._latest_common_id(database)
        preview = em._preview_for(database, now_common, scenario, revision)
    except BOOTSTRAP_ERRORS as error:
        raise _failed("되돌릴 수 없습니다", error) from error
    now_token = em.restore_seen_token(
        scenario, revision, common_id=now_common, release_no=session.catalog.release_no or 0
    )
    if restore_writes_nothing(preview, official_scenario=official):
        # 확인 체크를 켠 뒤 그 사이 남의 저장으로 쓸 것이 없어졌다 — 그 누름은 버린다(지금
        # `_announce_gone_press` — 고칠 입력이 없는 거부라 경고 알림).
        return _written(
            [
                _notice(
                    "warning",
                    em.restore_gone_message(scenario, revision, official_scenario=official),
                )
            ],
            gone=True,
        )
    if now_token != body.get("token"):
        raise _refused_after_moved(
            "확인한 뒤 공통 대장·이 시나리오 최신·공식 지정이 바뀌어 확인 체크를 풀었습니다 — 바뀐 "
            "확인 글을 다시 보고 체크하세요."
        )
    try:
        result = get_equipment_repository(database).restore_schedule_revision(
            revision.schedule_revision_id,
            expected_common_revision_id=common_id,
            expected_latest_schedule_revision_id=latest_id or None,
            saved_by=_text(body, "saved_by") or None,
            note=_text(body, "note") or None,
            revision_name=_text(body, "revision_name") or None,
            expected_release_no=release_no,
            expected_layout_role="official" if official else "overlay",
        )
    except EquipmentLayoutRoleChanged as error:
        raise _refused_after_moved(
            "그 사이 공식 설비 시나리오가 바뀌어 되돌리지 않았습니다 — 바뀐 확인 글을 다시 보고 "
            "되돌리세요."
        ) from error
    except EquipmentRevisionConflict as error:
        raise _refused_after_moved(
            f"그 사이 다른 사용자가 {with_object_particle(error.newest)} 저장해 되돌리지 "
            "않았습니다 — 바뀐 확인 글을 다시 보고 되돌리세요."
        ) from error
    except EquipmentReleaseMoved as error:
        raise _refused_after_moved(
            f"그 사이 다른 공식 지정(지금 공식 v{error.current})이 있어 되돌리지 않았습니다 — 다시 "
            "보고 되돌리세요."
        ) from error
    except BOOTSTRAP_ERRORS as error:
        raise _failed("되돌리지 못했습니다", error) from error
    followed = _Followed()
    pick: str | None = None
    if result.schedule is not None:
        pick = result.schedule.schedule_revision_id
        followed = _follow(session, scenario, pick)
    message = em.restore_result_message(
        scenario.scenario_name, revision, result, moved=followed.moved, kept_unsaved=followed.kept
    )
    return _written(
        [_notice("success", message + followed.manual)], follow=followed.pair, pick=pick
    )


def clear_layout(body: Mapping[str, Any]) -> dict[str, Any]:
    """「배치 차이 모두 지우기」 — 확인 체크는 그 시나리오 최신에 묶인다(`token`)."""
    from capa_simulation.components import equipment_scenario_management as em
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import (
        clear_equipment_snapshot_cache,
        get_equipment_repository,
    )
    from capa_simulation.persistence.equipment_repository import EquipmentRevisionConflict
    from capa_simulation.services.korean_particle import with_object_particle

    _gate("equipment.scenario")
    database = _database()
    session = _session(database)
    scenario = _scenario(session, _text(body, "scenario_id"))
    token = body.get("token")
    if not isinstance(token, dict) or token.get("scenario") != scenario.equipment_scenario_id:
        from capa_simulation.components.write_guard import SEEN_MISSING_MESSAGE

        raise Refused(422, "seen_missing", SEEN_MISSING_MESSAGE)
    if session.legacy_trace_count:
        raise Refused(409, "legacy_trace", em.legacy_trace_lock_line(session.legacy_trace_count))
    clearable = em.clearable_layout(session, scenario)
    moved_notice = em.clear_layout_unchecked_notice(token, scenario, clearable=clearable)
    if moved_notice is not None:
        # 지금 앱은 이 누름이 버려진 회차에 체크가 풀린 까닭 한 줄을 낸다 — 지울 것이 남았으면
        # 팝오버 안 체크 칸 바로 위(`unchecked`), 단추째 사라졌으면 고르기 줄 아래
        # 칸(`unchecked_gone`). 알림창 · 탭 맨 위 거절 칸이 아니다(E2E #56 · #9).
        code = "unchecked" if clearable else "unchecked_gone"
        raise _refused_after_moved(moved_notice, code)
    if not clearable:
        raise Refused(409, "nothing", f"{scenario.scenario_name} 최신에 지울 배치 차이가 없습니다.")
    expected = token.get("latest")
    try:
        created = get_equipment_repository(database).clear_layout_overlay(
            scenario.equipment_scenario_id,
            expected_latest_schedule_revision_id=expected if isinstance(expected, str) else None,
            saved_by=_text(body, "saved_by") or None,
            note=_text(body, "note") or None,
        )
    except EquipmentRevisionConflict as error:
        raise _refused_after_moved(
            f"그 사이 다른 사용자가 {with_object_particle(error.newest)} 저장해 배치 차이를 지우지 "
            "않았습니다 — 바뀐 확인 글을 다시 보고 지우세요."
        ) from error
    except BOOTSTRAP_ERRORS as error:
        raise _failed("배치 차이를 지우지 못했습니다", error) from error
    clear_equipment_snapshot_cache()
    followed = _Followed()
    pick: str | None = None
    if created is not None:
        pick = created.schedule_revision_id
        followed = _follow(session, scenario, pick)
    message = em.clear_layout_message(
        scenario.scenario_name, created, moved=followed.moved, kept_unsaved=followed.kept
    )
    return _written(
        [_notice("success", message + followed.manual)], follow=followed.pair, pick=pick
    )


def publish(body: Mapping[str, Any]) -> dict[str, Any]:
    """「공식으로 지정」 — 누르기 전 확인 글의 값(`token`)이 지금과 다르면 쓰지 않는다
    (`publish_seen_refusal`). 꺼진 단추(이미 공식 · 배치 차이로 막힘)에 닿은 누름은 쓰지 않는다."""
    from capa_simulation.api import space_draft
    from capa_simulation.components import equipment_scenario_management as em
    from capa_simulation.components.literal_markdown import literal_markdown
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import (
        get_equipment_repository,
        load_layout_publish_preview,
    )
    from capa_simulation.persistence.equipment_repository import (
        EquipmentLayoutPublishBlocked,
        EquipmentReleaseMoved,
    )

    _gate("equipment.publish")
    database = _database()
    session = _session(database)
    scenario = _scenario(session, _text(body, "scenario_id"))
    revision = _revision(database, scenario.equipment_scenario_id, _text(body, "revision_id"))
    release_no = session.catalog.release_no or 0
    seen = body.get("token")
    try:
        layout = load_layout_publish_preview(
            database,
            em._latest_common_id(database),
            revision.schedule_revision_id,
            scenario.latest_schedule_revision_id,
        )
    except BOOTSTRAP_ERRORS as error:
        raise _failed("지정하지 못했습니다", error) from error
    release = session.catalog.latest_release
    _lines, blocked = em.publish_layout_lines(
        scenario,
        revision,
        layout,
        official=scenario.equipment_scenario_id == session.official_scenario_id,
        newest_released=release is not None
        and release.schedule_revision_id == scenario.latest_schedule_revision_id,
    )
    released = em.already_official(session, revision)
    if blocked or released:
        # 켜 그린 단추를 눌렀는데 그 사이 남의 지정 · 저장으로 꺼졌다 — 아무것도 쓰지 않는다(지금
        # `_announce_gone_press`).
        return _written(
            [
                _notice(
                    "warning",
                    em.publish_gone_message(scenario, revision, release_no, released=released),
                )
            ],
            gone=True,
        )
    refusal = em.publish_seen_refusal(
        seen if isinstance(seen, dict) else None,
        scenario=scenario,
        schedule_revision_id=revision.schedule_revision_id,
        release_no=release_no,
    )
    if refusal is not None:
        raise _refused_after_moved(refusal)
    expected = seen.get("release_no") if isinstance(seen, dict) else None
    expected_no = expected if isinstance(expected, int) and not isinstance(expected, bool) else 0
    try:
        published = get_equipment_repository(database).publish_equipment_release(
            revision.schedule_revision_id,
            released_by=_text(body, "released_by") or None,
            note=_text(body, "note") or None,
            expected_latest_release_no=expected_no or None,
        )
    except EquipmentReleaseMoved as error:
        raise _refused_after_moved(
            f"확인 글을 본 뒤 공식이 바뀌어({em.release_words(error.expected)} → 지금 "
            f"{em.release_words(error.current)}) 지정하지 않았습니다 — 바뀐 확인 글을 다시 보고 "
            "지정하세요."
        ) from error
    except EquipmentLayoutPublishBlocked as error:
        raise _refused_after_moved(literal_markdown(str(error))) from error
    except BOOTSTRAP_ERRORS as error:
        raise _failed("지정하지 못했습니다", error) from error
    if expected_no and published.release_no == expected_no:
        # 고른 리비전이 이미 지금 공식이라 저장소가 쓰지 않았다 — 새 발행처럼 알리지 않되
        # 지금 `_written` 과 같은 성공 알림이다(꺼진 단추 판정을 지나 들어온 누름 — 지금
        # test_equipment_scenario_publish_guard).
        return _written(
            [
                _notice(
                    "success",
                    em.already_released_message(
                        scenario.scenario_name, revision, published.release_no
                    ),
                )
            ]
        )
    space_draft.know_release(published.release_no)
    cleaned = published.schedule_revision_id != revision.schedule_revision_id
    followed = _Followed()
    pick: str | None = None
    if cleaned:
        pick = published.schedule_revision_id
        followed = _follow(session, scenario, pick)
    message = em.publish_result_message(
        scenario.scenario_name,
        revision,
        published.release_no,
        cleaned_no=(scenario.latest_revision_no or 0) + 1 if cleaned else None,
        layout=layout,
        moved=followed.moved,
        kept_unsaved=followed.kept,
    )
    return _written(
        [_notice("success", message + followed.manual)], follow=followed.pair, pick=pick
    )


def legacy_ack(body: Mapping[str, Any]) -> dict[str, Any]:
    """「이대로 이어 쓰기」 — 확인 글을 정한 값 셋(흔적 수 · 옛 배포 리비전 번호 · 빠지는 호기 수)이
    지금과 같을 때만 흔적 수를 대조해 이관 경계를 덧붙인다."""
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import (
        get_equipment_repository,
        load_legacy_trace_review,
    )

    _gate("equipment.legacy_ack")
    database = _database()
    session = _session(database)
    count = session.legacy_trace_count
    token = body.get("token")
    if not count:
        raise Refused(409, "nothing", "옛 배포 흔적이 없습니다 — 이어 쓸 것이 없습니다.")
    try:
        review = load_legacy_trace_review(database)
    except BOOTSTRAP_ERRORS as error:
        raise _failed("옛 배포 흔적을 읽지 못했습니다", error) from error
    now = {
        "count": count,
        "trace_no": review.trace_revision_no or 0,
        "dropped": review.dropped_units,
    }
    if token != now:
        raise _refused_after_moved(
            "확인한 뒤 옛 배포 흔적이 바뀌어 확인 체크를 풀었습니다 — 바뀐 확인 글을 다시 보고 "
            "체크하세요."
        )
    try:
        get_equipment_repository(database).acknowledge_legacy_trace(
            expected_trace_count=count, note="이대로 이어 쓰기"
        )
    except BOOTSTRAP_ERRORS as error:
        raise _failed("이어 쓰지 못했습니다", error) from error
    from capa_simulation.persistence.equipment_cache import clear_equipment_snapshot_cache

    clear_equipment_snapshot_cache()
    return _written(
        [_notice("success", "옛 배포 흔적을 확인했습니다 — 설비 저장을 다시 할 수 있습니다.")]
    )


# --------------------------------------------------------------------------- 사이드바 팝업
def _badge(markup: str) -> dict[str, str] | None:
    from capa_simulation.api.shell_status import _badge as parse

    return parse(markup)


def unsaved_state(session: EquipmentSession | None = None) -> dict[str, Any]:
    """설비 편집 미저장 표지 — 조건 줄 배지(「미저장 변경」 · 낡으면 「· 최신 rM 있음」)와 머리 띠
    꼬리(`equipment_header_suffix(…, unsaved=True)`). 잠근 꼴(값 칸 끝 「(고정)」 — 공정 Capa 상세
    HOME 방문)에는 서지 않는다(지금 `render_equipment_scenario_row`)."""
    from capa_simulation.components.app_header import equipment_header_suffix
    from capa_simulation.components.equipment_scenario_status import (
        FIXED_LOCK_REASON,
        equipment_status_badge,
    )

    if session is None:
        try:
            # 칸을 고칠 때마다 다시 묻는 곁 요청 — 쌍을 앞당기지 않는다.
            session = _session(_database(), advance=False)
        except Exception:  # noqa: BLE001 — 설비 DB 를 못 읽으면 표지만 뺀다(줄은 껍데기 몫)
            session = None
    count = unsaved_edits(session)
    badge = _badge(equipment_status_badge(session, unsaved=True)) if session is not None else None
    suffix = equipment_header_suffix(session.label(), unsaved=True) if session is not None else None
    return {
        "unsaved": count > 0,
        "count": count,
        "badge": badge,
        "suffix": suffix,
        "locked_mark": FIXED_LOCK_REASON,
    }


def popup(
    database: str, session: EquipmentSession, picked: str | None, screen: str | None
) -> dict[str, Any]:
    """사이드바 설비 시나리오 팝업 값 — 지금 `_render_dialog_body` · `_render_load` ·
    `_render_save`."""
    from capa_simulation.api import equipment_scenarios, space_draft
    from capa_simulation.components import equipment_scenario_status as es
    from capa_simulation.components.equipment_data_workspace import (
        revision_count_line,
        schedule_revision_title,
    )
    from capa_simulation.components.equipment_save_fields import SAVED_BY_PLACEHOLDER
    from capa_simulation.components.saved_note import note_placeholder
    from capa_simulation.equipment_scenario_activation import EquipmentSession as _Session
    from capa_simulation.persistence.equipment_cache import (
        load_equipment_schedule_revision_counts,
        load_recent_equipment_schedule_revisions,
    )

    assert isinstance(session, _Session)
    count = unsaved_edits(session)
    unsaved = count > 0
    # 불러오기가 버릴 편집 — 설비 편집과, 설비 시나리오마다 따로인 입력 비가동 초안.
    losing = unsaved or equipment_scenarios.manual_edits(*space_draft.who())
    can_save = (screen in SAVE_SCREENS) and _can("equipment.downtime")
    data: dict[str, Any] = {
        "title": es.EQUIPMENT_SCENARIO_DIALOG_TITLE,
        "icon": "account_tree",
        "empty": None,
        "head": None,
        "modes": [es.LOAD_MODE, es.SAVE_MODE] if can_save else [es.LOAD_MODE],
        "open_mode": es.SAVE_MODE if (unsaved and can_save) else es.LOAD_MODE,
        "unsaved": unsaved,
    }
    if session.scenario is None:
        data["empty"] = "설비 시나리오가 없습니다."
        return data
    badge = es.equipment_status_badge(session, unsaved=unsaved)
    data["head"] = {
        "text": "올라와 있음 · " + _plain(es.equipment_value_label(session)),
        "badge": _badge(badge),
    }
    scenarios = {item.equipment_scenario_id: item for item in session.catalog.scenarios}
    default = session.scenario_id or next(iter(scenarios))
    chosen = picked if picked in scenarios else default
    revisions = load_recent_equipment_schedule_revisions(database, chosen)
    origins = load_equipment_schedule_revision_counts(database, chosen)
    release = session.catalog.latest_release
    items = [
        {
            "id": item.schedule_revision_id,
            "label": _plain(schedule_revision_title(item)),
            "caption": _plain(
                es._revision_caption(
                    item,
                    official_id=release.schedule_revision_id if release else None,
                    official_no=release.release_no if release else None,
                    active_id=session.schedule_revision_id,
                )
            ),
        }
        for item in revisions
    ]
    preferred = scenarios[chosen].latest_schedule_revision_id
    ids = [item["id"] for item in items]
    seed = preferred if preferred in ids else (ids[0] if ids else None)
    count_line = None
    if items and len(items) < sum(origins.values()):
        count_line = revision_count_line(
            len(items),
            origins,
            unit="개",
            elsewhere=es.OLDER_REVISIONS_PLACE,
            by_origin=False,
        )
    data["load"] = {
        "scenarios": [{"id": key, "label": item.scenario_name} for key, item in scenarios.items()],
        "picked": chosen,
        "revisions": items,
        "seed": seed,
        "count_line": count_line,
        "no_revisions": es.NO_REVISIONS_LINE if not items else None,
        "discard": "변경을 버리고 불러오기" if losing else None,
        # Space 층 사용 초안은 브라우저 화면 값이라 서버가 모른다 — 공식 설비 시나리오
        # id 와 그 확인 글을 실어 화면이 「초안이 있고 가정 시나리오를 고름」 을 가른다
        # (지금 `_render_load` 의 floor_draft · FLOOR_DRAFT_DISCARD_NOTE).
        "discard_label": "변경을 버리고 불러오기",
        "official_scenario": session.official_scenario_id,
        "floor_draft_note": es.FLOOR_DRAFT_DISCARD_NOTE,
        "discard_help": es.load_locked_help(discard=False, has_revisions=bool(items)),
        "no_revisions_help": es.load_locked_help(discard=True, has_revisions=False),
        "texts": {"scenario": "설비 시나리오", "revision": "리비전", "load": "불러오기"},
    }
    if can_save:
        data["save"] = _save_section(session, count)
        data["save"]["note_placeholder"] = note_placeholder("셋업 실무 일정 반영")
        data["save"]["saved_by_placeholder"] = SAVED_BY_PLACEHOLDER
    return data


def _save_section(session: EquipmentSession, count: int) -> dict[str, Any]:
    """저장 구획 — 지금 `_render_save`: 낡음 경고 · 버려질 칸 · 「최신 rN 불러오기(변경 버림)」 ·
    메모 · 저장자 · 「설비 데이터 저장」(바뀐 것이 없으면 꺼짐 — 저장 안 한 설비 편집이나 FAB
    대기분이 있으면 켬, 지금 `has_unsaved_equipment_edits() or pending_fab_layout()`). 그 탭 설비
    편집본 한 벌(설비 마스터 · Space 배치 · FAB)을 본다."""
    from capa_simulation.api import space_draft
    from capa_simulation.components import equipment_scenario_status as es

    user, tab = space_draft.who()
    held = space_draft.peek(user, tab)
    basis = session.save_basis()
    has_changes = count > 0 or (held is not None and held.fab is not None)
    section: dict[str, Any] = {
        "empty": None,
        "stale": None,
        "refusal": None,
        "load_latest": None,
        "button": "설비 데이터 저장",
        "has_changes": has_changes,
        "help": es.SAVE_BUTTON_HELP
        if has_changes
        else f"{es.SAVE_LOCKED_HELP} {es.SAVE_BUTTON_HELP}",
    }
    if held is None or basis is None:
        section["empty"] = "저장할 설비 편집본이 없습니다."
        return section
    if basis.stale:
        section["stale"] = es.stale_save_warning(basis.revision_no, basis.latest_revision_no)
        with space_draft.STORE.tab_lock(user, tab):
            lines = space_draft.stale_lines(
                held.frames[1],
                held.saved[1],
                held.pending_renames().units,
                held.included,
                in_tab=False,
            )
        if lines:
            section["refusal"] = _plain(" ".join(lines))
        scenario = session.scenario
        if (
            scenario is not None
            and session.latest_revision_no is not None
            and scenario.latest_schedule_revision_id is not None
        ):
            section["load_latest"] = {
                "label": es.load_latest_label(session.latest_revision_no),
                "scenario_id": scenario.equipment_scenario_id,
                "schedule_revision_id": scenario.latest_schedule_revision_id,
                "help": (
                    "저장하지 않은 설비 편집(공통 칸 편집 포함)을 모두 버리고 이 설비 시나리오의 "
                    f"최신 r{session.latest_revision_no} 위에서 다시 엽니다 — 공통 칸 편집을 "
                    "살리려면 버려질 칸을 되돌려 먼저 저장합니다."
                ),
            }
    return section


def popup_save(body: Mapping[str, Any]) -> dict[str, Any]:
    """팝업 「설비 데이터 저장」 — 그 탭 설비 편집본 한 벌(설비 마스터 · Space 배치 · 층 대기분 ·
    FAB 대기분)을 세 창구가 함께 쓰는 저장(`space_draft.save` — 지금 `save_equipment_buffer`)으로
    쓴다. 이 누름이 남의 저장을 처음 알아채 편집본을 다시 세웠으면 쓰지 않고 지금 저장소 충돌
    글(고치던 일정을 다시 얹었으면 그 수를 말하는 글)로 거절한다(지금 팝업은 그 누름을 저장소가
    거부하고 다음 회차가 편집본을 다시 세운다)."""
    from capa_simulation.api import space_draft
    from capa_simulation.persistence.equipment_repository import EquipmentRevisionConflict

    _gate("equipment.downtime")
    database = _database()
    session = _session(database)
    snapshot = session.snapshot
    user, tab = space_draft.who()
    with space_draft.STORE.tab_lock(user, tab):
        held = space_draft.peek(user, tab)
        if held is None or snapshot is None:
            raise Refused(409, "no_draft", "저장할 설비 편집본이 없습니다.")
        opened = space_draft.open_draft(space_draft.Basis(session, snapshot), create=False)
        if opened.blocked:
            raise Refused(409, "unsaved_elsewhere", space_draft.UNSAVED_SWITCH_REFUSAL)
        held = opened.draft
        if held is None:
            raise Refused(409, "no_draft", "저장할 설비 편집본이 없습니다.")
        if opened.now and held.rebuilt_by:
            if space_draft.schedule_edits(held):
                kept = space_draft.first_press_refusal(held, held.rebuilt_by)
                raise Refused(409, "conflict", "저장하지 못했습니다: " + kept)
            conflict = EquipmentRevisionConflict("common", held.rebuilt_by)
            raise Refused(409, "conflict", "저장하지 못했습니다: " + _plain(str(conflict)))
        try:
            done = space_draft.save(
                database,
                held,
                str(body.get("note") or ""),
                str(body.get("saved_by") or "") or None,
                basis=session.save_basis(),
            )
        except space_draft.SaveRefused as error:
            if error.equipment_saved:
                return {
                    "saved": True,
                    "notices": [_notice("error", "저장하지 못했습니다: " + str(error))],
                    "follow": error.follow,
                }
            raise Refused(409, "refused", "저장하지 못했습니다: " + _plain(str(error))) from error
        except ValueError as error:
            from capa_simulation.page_bootstrap import bootstrap_error_message

            raise Refused(
                409, "refused", "저장하지 못했습니다: " + _plain(bootstrap_error_message(error))
            ) from error
    if not done.wrote and done.message == space_draft.NOTHING_SAVED_MESSAGE:
        return {"saved": False, "notices": [_notice("info", done.message)]}
    return {
        "saved": True,
        "notices": [_notice("success", done.message)],
        "follow": done.follow,
    }


# --------------------------------------------------------------------------- 창구
def _envelope(data: Any, *, status: int = 200) -> JSONResponse:
    from capa_simulation.api import app

    return app.envelope(data, status=status)


def _refusal(status: int, code: str, message: str) -> JSONResponse:
    from capa_simulation.api import app

    return app.refusal(status, code, message)


def _guarded(call: Callable[[], Response]) -> Response:
    """거절 · 등급 벽 거절 · 계산 입구 오류 · 저장소 준비 오류를 봉투
    거절로(`scenario_mgmt._handled` 과 같은 갈래 — 저장소 벽 거절이 500 이 되지 않게)."""
    from capa_simulation.api import calc_entry, equipment_scenarios
    from capa_simulation.api.write_gate import refusal_parts
    from capa_simulation.auth import grades
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message

    try:
        return call()
    except Refused as error:
        return _refusal(error.status, error.code, error.message)
    except equipment_scenarios.Refused as error:
        return _refusal(error.status, error.code, error.message)
    except _GradeRefused as error:
        return _refusal(403, error.code, error.message)
    except grades.REFUSALS as error:
        code, message = refusal_parts(error)
        return _refusal(403, code, message)
    except calc_entry.SourceError as error:
        return _refusal(error.status, error.code, error.message)
    except BOOTSTRAP_ERRORS as error:
        return _refusal(503, "store_unavailable", bootstrap_error_message(error))


def _reading(handler: Callable[[Request], dict[str, Any]]) -> Callable[[Request], Any]:
    async def route(request: Request) -> Response:
        def call() -> Response:
            return _envelope(handler(request))

        answer: Response = await run_in_threadpool(_guarded, call)
        return answer

    route.__name__ = getattr(handler, "__name__", "route")
    return route


def _writing(work: Callable[[Mapping[str, Any]], dict[str, Any]]) -> Callable[[Request], Any]:
    """쓰기 창구 — 본문을 읽고 같은 요청 거름(`write_gate.BOOK` — 열쇠 하나에 쓰기 한 번) 안에서
    처리한다. 고칠 수 있는 거절(`Refused`)은 200 + `refused` 로 돌려준다 — 브라우저 콘솔에 「요청
    실패」 가 남지 않는다. 등급 거절(403)과 꼴이 틀린 요청(422 · 413)만 4xx 다."""
    from capa_simulation.api import write_gate

    async def route(request: Request) -> Response:
        try:
            raw = await request.body()
            if len(raw) > _BODY_LIMIT:
                return _refusal(413, "too_large", "보낸 글이 너무 큽니다.")
            body = json.loads(raw or b"{}")
            if not isinstance(body, dict):
                return _refusal(422, "bad_json", "본문이 JSON 객체가 아닙니다.")
        except ValueError:
            return _refusal(422, "bad_json", "본문이 JSON 이 아닙니다.")

        def run() -> tuple[int, Any]:
            def call() -> Response:
                try:
                    return _envelope(work(body))
                except Refused as error:
                    if error.status in (404, 409):
                        return _envelope(
                            {
                                "refused": {
                                    "code": error.code,
                                    "message": error.message,
                                    "status": error.status,
                                }
                            }
                        )
                    raise

            response = _guarded(call)
            return response.status_code, response

        status, response, replayed = await run_in_threadpool(
            write_gate.BOOK.run,
            write_gate.caller_scope(request),
            write_gate.idempotency_key(request),
            run,
        )
        del status, replayed
        answer: Response = response
        return answer

    route.__name__ = getattr(work, "__name__", "route")
    return route


def _tools_view(request: Request) -> dict[str, Any]:
    database = _database()
    session = _session(database)
    query = request.query_params
    seen: object = None
    raw = query.get("clear_seen")
    if raw:
        try:
            seen = json.loads(raw)
        except ValueError:
            seen = None
    return tools(
        database, session, query.get("scenario") or None, query.get("revision") or None, seen
    )


def _popup_view(request: Request) -> dict[str, Any]:
    database = _database()
    session = _session(database)
    query = request.query_params
    return popup(database, session, query.get("scenario") or None, query.get("screen") or None)


def _unsaved_view(request: Request) -> dict[str, Any]:
    del request
    return unsaved_state()


def routes() -> list[Route]:
    return [
        Route("/equipment-scenarios/tools", _reading(_tools_view), methods=["GET"]),
        Route("/equipment-scenarios/popup", _reading(_popup_view), methods=["GET"]),
        Route("/equipment-scenarios/unsaved", _reading(_unsaved_view), methods=["GET"]),
        Route("/equipment-scenarios/rename", _writing(rename_scenario), methods=["POST"]),
        Route("/equipment-scenarios/revision-name", _writing(rename_revision), methods=["POST"]),
        Route("/equipment-scenarios/clone", _writing(clone), methods=["POST"]),
        Route("/equipment-scenarios/restore", _writing(restore), methods=["POST"]),
        Route("/equipment-scenarios/clear-layout", _writing(clear_layout), methods=["POST"]),
        Route("/equipment-scenarios/publish", _writing(publish), methods=["POST"]),
        Route("/equipment-scenarios/legacy-ack", _writing(legacy_ack), methods=["POST"]),
        Route("/equipment-scenarios/save", _writing(popup_save), methods=["POST"]),
    ]
