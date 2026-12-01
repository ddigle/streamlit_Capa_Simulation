# Purpose: 새 서버 시나리오 관리 「설비 시나리오」 탭 창구 — 두 표와 불러오기 확인을 낸다.

"""시나리오 관리 › 설비 시나리오 창구(React 판 시험 빌드).

지금 탭(`components/equipment_scenario_management.py`)은 세션의 설비 시나리오 쌍
(`equipment_scenario_selection_v1`)으로 표를 그린다. 새 서버는 **고른 쌍을 브라우저가
든다**(결정 7 — 쌍은 id 둘) — 요청 질의 `eq=<설비 시나리오 id>:<일정 리비전 id>` 가 그
쌍이고, 비우면 새 세션
기본값(최신 공식 발행 → 공식으로 볼 시나리오 최신)이다(`space_editor.open_session` 과 같은 쌍).

- 표 줄은 지금 함수 그대로다(`scenario_rows` · `revision_rows` · `revision_count_line`) —
  덩이 이름은 지문 등록표 id(`scenario_management@설비 시나리오/…`).
- 「이 리비전 불러오기」 는 쓰기가 아니다 — 고른 쌍이 지금 공통 대장과 합쳐지는지만 보고(지금
  `select_equipment_scenario` 의 검증), 통과하면 브라우저가 쌍을 바꾼다. 성공 글은 이 창구가 짓는다.
- 설비 시나리오 쓰기 여섯(되돌리기 · 여기서 새 시나리오 · 이름 · 리비전명 · 배치 차이 지우기 · 공식
  지정)은 다음 웨이브 몫이다(가정 — 설비 저장소의 「본 토큰」 대조를 옮기는 일).
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Final

from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

if TYPE_CHECKING:
    from capa_simulation.equipment_scenario_activation import EquipmentSession

VIEW: Final = "scenario_management@설비 시나리오"
TAB: Final = "설비 시나리오"
_PAIR: Final = re.compile(
    r"^(?P<scenario>[A-Za-z0-9_-]{1,64})(?::(?P<schedule>[A-Za-z0-9_-]{0,64}))?$"
)


class Refused(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def _database() -> str:
    """설비 DB — 부를 때의 `settings.EQUIPMENT_DUCKDB_PATH`(`host.use_data_dir` 가 사본으로 돌린다).
    DB 폴더 없이 뜬 서버면 시뮬레이션 DB 와 같은 503 거절."""
    from capa_simulation import settings
    from capa_simulation.api import app

    app.database()
    return str(settings.EQUIPMENT_DUCKDB_PATH.resolve())


def parse_pair(raw: str | None) -> tuple[str, str | None] | None:
    """질의 `eq` — 「설비 시나리오 id:일정 리비전 id」(리비전을 비우면 그 시나리오 최신)."""
    value = (raw or "").strip()
    if not value:
        return None
    matched = _PAIR.fullmatch(value)
    if matched is None:
        raise Refused(422, "bad_pair", "설비 시나리오 꼴이 아닙니다(<시나리오>:<리비전>).")
    return matched.group("scenario"), matched.group("schedule") or None


def open_session(database: str, pair: tuple[str, str | None] | None) -> EquipmentSession:
    """고른 쌍(없으면 새 세션 기본값)의 설비 세션 — 세션 칸을 읽지도 쓰지도 않는다."""
    from capa_simulation import equipment_scenario_activation as activation
    from capa_simulation.persistence.equipment_cache import (
        latest_equipment_revision_id,
        load_equipment_scenario_catalog,
        load_merged_equipment_snapshot,
    )

    catalog = load_equipment_scenario_catalog(database)
    selection = pair
    if selection is not None:
        scenario = catalog.scenario(selection[0])
        if scenario is None:
            selection = None
        elif selection[1] is None:
            selection = (scenario.equipment_scenario_id, scenario.latest_schedule_revision_id)
    if selection is None:
        selection = activation._default_selection(catalog)
    if selection is None:
        return activation.EquipmentSession(catalog=catalog)
    common_id = latest_equipment_revision_id(database)
    snapshot = (
        load_merged_equipment_snapshot(database, common_id, selection[1])
        if common_id is not None
        else None
    )
    return activation.EquipmentSession(
        catalog=catalog,
        scenario=catalog.scenario(selection[0]),
        schedule_revision_id=selection[1],
        snapshot=snapshot,
    )


def _cell(value: Any, text: str | None = None) -> dict[str, Any]:
    import pandas as pd

    if value is None or (not isinstance(value, str) and bool(pd.isna(value))):
        return {"value": None, "text": ""}
    if isinstance(value, pd.Timestamp) or hasattr(value, "isoformat"):
        return {"value": value.isoformat(), "text": text or value.strftime("%Y-%m-%d %H:%M")}
    if hasattr(value, "item"):
        value = value.item()
    return {"value": value, "text": text if text is not None else str(value)}


def frame_table(frame: Any, *, widths: dict[str, str] | None = None) -> dict[str, Any]:
    """`st.dataframe` 그대로의 표 — 칸 이름은 머리 글 그대로(지문 대조가 같은 이름으로 견준다)."""
    names = [str(column) for column in frame.columns]
    numeric = {
        name
        for name in names
        if str(frame[name].dtype).startswith(("int", "float", "Int", "Float"))
    }
    return {
        "columns": [
            {
                "name": name,
                "label": name,
                "kind": "number" if name in numeric else "text",
                "align": "right" if name in numeric else "left",
                "width": (widths or {}).get(name, "medium"),
            }
            for name in names
        ],
        "rows": [
            [_cell(value) for value in row] for row in frame.itertuples(index=False, name=None)
        ],
        "height": "content",
    }


def tab_alerts(database: str, session: EquipmentSession) -> list[dict[str, Any]]:
    """탭 상태 알림 — 일정 없이 엶(`SB-20` — `report_session_notices`) · 옛 판 흔적(`SC-03` —
    `report_layout_traces`)을 지금 탭과 같은 차례 · 같은 인자로 표지만 짓는다(그리지 않는다).
    사건 알림 `SB-14` 는 쌍을 옮긴 회차뿐이라 쌍을 옮기지 않는 새 서버에는 없다. 지문 대조가 지금
    탭의 표지와 맞댄다."""
    from capa_simulation import alerts
    from capa_simulation.components import equipment_scenario_management as em

    traced = [item for item in session.catalog.scenarios if item.layout_trace_count]
    notes = [
        alerts.state_note(
            "SB-20",
            scope=session.scenario_id or "",
            content=session.notice if session.unmerged else None,
            active=session.unmerged and bool(session.notice),
            text="옛 배포 공통 대장이 일정과 합쳐지지 않아 일정 없이 열었습니다 — 백업 복원 필요",
            full=session.notice if session.unmerged else None,
            tab=em.EQUIPMENT_SCENARIO_TAB_NAME,
            goto=em.LEGACY_TRACE_GOTO,
        ),
        alerts.state_note(
            "SC-03",
            scope=None,
            content=[(item.equipment_scenario_id, item.layout_trace_count) for item in traced],
            active=bool(traced),
            text=(
                f"옛 판 저장으로 가정 배치가 빠진 설비 시나리오 {len(traced)}개 — "
                "시나리오 관리 › 설비 시나리오"
            ),
            full=em._layout_traces_full(database, traced) if traced else None,
            tab=em.EQUIPMENT_SCENARIO_TAB_NAME,
        ),
    ]
    held = [dict(note) for note in notes]
    for note in held:
        note["page"], note["href"] = "시나리오 관리", "scenario_management"
    return held


def view(database: str, session: EquipmentSession, picked: str | None) -> dict[str, Any]:
    """탭 본문 값 — 시나리오 표 · 고른 시나리오의 리비전 표 · 수 줄 · 고르기 상자 값."""
    from capa_simulation.components import equipment_scenario_management as em
    from capa_simulation.components.equipment_data_workspace import revision_count_line
    from capa_simulation.persistence.equipment_cache import (
        latest_equipment_revision_id,
        load_equipment_revision_summaries,
        load_equipment_schedule_revision_counts,
        load_equipment_schedule_revisions,
    )

    scenarios = {item.equipment_scenario_id: item for item in session.catalog.scenarios}
    blocks: dict[str, Any] = {f"{VIEW}/alerts": {"items": tab_alerts(database, session)}}
    if not scenarios:
        return {"blocks": blocks, "empty": "설비 시나리오가 없습니다.", "scenarios": []}
    previews = em._latest_layout_previews(database, session)
    blocks[f"{VIEW}/scenarios"] = frame_table(
        em.scenario_rows(
            session,
            official_revision_no=em.official_release_revision_no(session),
            layout_previews=previews,
        )
    )
    default = session.scenario_id if session.scenario_id in scenarios else next(iter(scenarios))
    chosen = picked if picked in scenarios else default
    scenario = scenarios[chosen]
    revisions = load_equipment_schedule_revisions(database, chosen)
    origins = load_equipment_schedule_revision_counts(database, chosen)
    latest_common = latest_equipment_revision_id(database)
    common_numbers = {
        item.revision_id: item.revision_no
        for item in load_equipment_revision_summaries(database, latest_common)
    }
    release = session.catalog.latest_release
    official_id = release.schedule_revision_id if release is not None else None
    official_no = release.release_no if release is not None else None
    revision_items: list[dict[str, Any]] = []
    count_line = ""
    if revisions:
        blocks[f"{VIEW}/revisions"] = frame_table(
            em.revision_rows(
                revisions,
                common_numbers=common_numbers,
                official_id=official_id,
                official_no=official_no,
                layout_previews=(
                    {scenario.latest_schedule_revision_id: previews[chosen]}
                    if scenario.latest_schedule_revision_id is not None and chosen in previews
                    else None
                ),
            ),
            widths={"출처": "small", "배치": "medium"},
        )
        count_line = revision_count_line(len(revisions), origins, unit="줄")
        revision_items = [
            {
                "id": item.schedule_revision_id,
                "label": em._revision_label(item, official_id=official_id, official_no=official_no),
                "no": item.revision_no,
            }
            for item in revisions
        ]
    default_revision = (
        scenario.latest_schedule_revision_id
        if scenario.latest_schedule_revision_id in {item["id"] for item in revision_items}
        else (revision_items[0]["id"] if revision_items else None)
    )
    if chosen == session.scenario_id and session.schedule_revision_id in {
        item["id"] for item in revision_items
    }:
        default_revision = session.schedule_revision_id
    return {
        "blocks": blocks,
        "scenarios": [
            {"id": item_id, "name": item.scenario_name} for item_id, item in scenarios.items()
        ],
        "picked": chosen,
        "revisions": revision_items,
        "revision_default": default_revision,
        "count_line": count_line,
        "empty_revisions": None if revisions else "이 설비 시나리오에 저장된 리비전이 없습니다.",
        "loaded": {
            "scenario_id": session.scenario_id,
            "schedule_revision_id": session.schedule_revision_id,
        },
        "texts": {
            "scenario": "설비 시나리오",
            "revision": "리비전",
            "load": "이 리비전 불러오기",
            "load_button": "불러오기",
        },
    }


def _handled(handler: Any) -> Any:
    def run(request: Request) -> Response:
        from capa_simulation.api import app, calc_entry
        from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message

        try:
            result: Response = handler(request)
            return result
        except Refused as error:
            return app.refusal(error.status, error.code, error.message)
        except calc_entry.SourceError as error:
            return app.refusal(error.status, error.code, error.message)
        except BOOTSTRAP_ERRORS as error:
            return app.refusal(503, "store_unavailable", bootstrap_error_message(error))

    run.__name__ = getattr(handler, "__name__", "handler")
    return run


@_handled
def view_route(request: Request) -> Response:
    """설비 시나리오 탭 화면 값(`GET /views/scenario-management/equipment?eq=&scenario=`)."""
    from capa_simulation.api import app

    database = _database()
    session = open_session(database, parse_pair(request.query_params.get("eq")))
    data = view(database, session, request.query_params.get("scenario") or None)
    data["meta"] = app.served_meta()
    return app.envelope(data)


@_handled
def activation_route(request: Request) -> Response:
    """「불러오기」 전 확인 — 고른 쌍이 지금 공통 대장과 합쳐지는가(`select_equipment_scenario` 의
    검증 차례). 통과하면 쌍과 성공 글을 돌려준다(쓰기 없음)."""
    from capa_simulation.api import app
    from capa_simulation.components.literal_markdown import quoted
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import (
        latest_equipment_revision_id,
        load_equipment_scenario_catalog,
        load_merged_equipment_snapshot,
    )
    from capa_simulation.persistence.equipment_repository import EquipmentScenarioIncompatible
    from capa_simulation.services.korean_particle import with_object_particle

    database = _database()
    scenario_id = request.query_params.get("scenario") or ""
    revision_id = request.query_params.get("revision") or None
    catalog = load_equipment_scenario_catalog(database)
    target = catalog.scenario(scenario_id)
    if target is None:
        raise Refused(
            404, "no_scenario", "그 설비 시나리오를 찾을 수 없습니다 — 목록을 다시 보세요."
        )
    common_id = latest_equipment_revision_id(database)
    no: int | None = None
    if common_id is not None:
        try:
            snapshot = load_merged_equipment_snapshot(database, common_id, revision_id)
        except EquipmentScenarioIncompatible as error:
            raise Refused(409, "incompatible", bootstrap_error_message(error)) from error
        except KeyError as error:
            raise Refused(
                404, "no_revision", "그 리비전을 찾을 수 없습니다 — 목록을 다시 보세요."
            ) from error
        no = snapshot.schedule.revision_no if snapshot.schedule is not None else None
    title = f"r{no}" if no is not None else ""
    message = (
        f"설비 시나리오 {quoted(target.scenario_name)} {with_object_particle(title)} 불러왔습니다."
    )
    return app.envelope(
        {
            "scenario_id": target.equipment_scenario_id,
            "schedule_revision_id": revision_id,
            "label": f"{target.scenario_name} · {title}" if title else target.scenario_name,
            "notices": [{"kind": "success", "text": message}],
        }
    )


def routes() -> list[Route]:
    return [
        Route("/views/scenario-management/equipment", view_route, methods=["GET"]),
        Route("/equipment-scenarios/activation", activation_route, methods=["GET"]),
    ]
