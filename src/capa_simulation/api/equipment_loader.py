# Purpose: 설비 마스터 불러오기 줄(일정 확인 표지 · 재료 · 불러오기)과 재료 읽기 창구를 낸다.

"""설비 마스터 불러오기 줄(지금 `equipment_master_grid_assets/grid.js` 의 `drawLoader` · 받기
`equipment_master_tab._on_load` · `_on_clear` · 재료 `equipment_grid.loader_data`).

- **일정 확인 표지**(`confirmation_alerts`): 지금 `equipment_master_tab._alerts` 와 같은 판정 —
  편집본 설비 마스터(가정 설비 시나리오면 공통 칸 + 공식 일정 일곱 칸 — 지금
  `official_confirmation_master`)를 `row_confirmation_words` 로 줄마다 보고 설비명마다 낱말을 잇는다
  (`_alert_pairs`). 표 모양(`equipment_drafts.build_view`)이 `GridSource.alerts` 로 받아 불러오기
  줄 「일정 확인 n대」 · 표 줄 설비명 풍선 · 호기 상세 머리 한 줄이 같은 표지를 쓴다. 지금 화면의
  「바뀐 줄만 다시 보기」 메모는 옮기지 않았다 — 통째로 보아도 같은 답이고(합성 표본 641대 한 번
  약 15ms `[샘플 관측]`), 편집본 번호 뒤에 판정 재료를 하나 더 들 까닭이 아직 없다.
- **불러오기 재료**(`loader_payload`): 지금 `_render_grid_section` 이 불러오기 마운트에 넘기는 것과
  같은 인자(불러온 목록 · 못 찾은 설비명 · 일정 확인 호기 · 첫 데이터 · 새 호기 켬)로 `loader_data`
  를 부른다. 편집본 열기 · op · 불러오기 · 되돌리기 응답이 모두 이것을 싣는다.
- **불러오기**(`load`): 지금 표 트리거 `load`(``{kind, ids, missing, label}`` — 설비명 · 공정 ·
  조건 · 일정 확인 · 전체, `equipment_master_grid.load_request` 로 같은 거름)를 그대로 받는다.
  설비명 · 조건을 행 id 로 푸는 것은 지금처럼 브라우저 몫이고, 서버는 편집본에 있는 id 만 받는다.
  못 찾은 설비명은 설비명 갈래일 때만 남고 다음 불러오기 · 목록 비우기가 걷는다(지금
  `MISSING_KEY`). 「저장 전 변경」 에서 연 호기(``{ids}``) · 줄 끝 −(``{unload}``) · 목록
  비우기(``{clear}``)도 받는다.
- **읽기 창구**(`GET /equipment/loader`): 편집본을 세우지 않고 그 쌍의 저장본(없으면 빈 세 표 — 첫
  데이터)으로 지은 불러오기 재료(첫 화면 — 불러온 호기 없음)를 지문 덩이
  `available_equipment_status/master.loader` 로 낸다. 화면
  꾸밈 · 회차 표지 칸(base · mode · 불러온 목록 · 못 찾은 설비명 · 팝업 닫힘 수 · 메뉴 key)은 뺀다.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date
from typing import TYPE_CHECKING, Any, Final

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from capa_simulation.api.equipment_drafts import DraftError

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.equipment_drafts import EquipmentDraft
    from capa_simulation.equipment_scenario_activation import EquipmentSession
    from capa_simulation.persistence.equipment_repository import EquipmentSnapshot
    from capa_simulation.services.equipment_grid import GridView

LOADER_BLOCK: Final = "available_equipment_status/master.loader"
# 지문 덩이에 싣는 불러오기 재료 칸(등록표 apptest pick 과 같은 차례).
LOADER_FP_FIELDS: Final = (
    "names",
    "ids",
    "processes",
    "conditions",
    "alertIds",
    "total",
    "limit",
    "loadedCount",
    "firstData",
    "newEnabled",
    "newRowsLocked",
)
CLEARED: Final = "목록을 비웠습니다 — 고친 내용은 그대로 남습니다"
# 불러오기 결과 머리 글이 빈 갈래의 이름(지금 `_on_load`).
KIND_LABELS: Final = {"all": "전체", "alerts": "일정 확인"}


# --------------------------------------------------------------------------- 일정 확인 표지
def confirmation_official(database: str, session: EquipmentSession) -> EquipmentSnapshot | None:
    """일정 확인이 볼 공식 스냅샷 — 가정 설비 시나리오만(지금 페이지 `official_snapshot`)."""
    from capa_simulation.equipment_scenario_activation import official_snapshot_for

    return official_snapshot_for(database, session) if session.is_assumption else None


def confirmation_master(
    master: pd.DataFrame, official: EquipmentSnapshot | None, renames: Mapping[str, str]
) -> pd.DataFrame:
    """일정 확인이 볼 마스터 — 지금 `official_confirmation_master` 와 같은 꼴(편집본 공통 칸 + 공식
    일정 일곱 칸, 공식에 없는 호기는 일정 칸이 빈다). 지금 화면은 저장 안 한 이름 지도를 세션 칸에서
    읽지만 새 서버는 편집본의 지도(`renames` — 지금 이름 → 저장본 이름)를 받는다."""
    if official is None:
        return master
    import pandas as pd

    from capa_simulation.services.equipment_contract import (
        EQUIPMENT_ID_COLUMN,
        SCENARIO_SCHEDULE_COLUMNS,
    )

    columns = [column for column in SCENARIO_SCHEDULE_COLUMNS if column in master.columns]
    source = official.equipment.copy()
    source.index = pd.Index(source[EQUIPMENT_ID_COLUMN].astype("string").str.strip())
    source = source.loc[~source.index.duplicated()]
    names = master[EQUIPMENT_ID_COLUMN].astype("string").str.strip()
    lookup = names.map(lambda name: renames.get(str(name), str(name)) if pd.notna(name) else name)
    result = master.copy()
    for column in columns:
        result[column] = lookup.map(source[column]).to_numpy()
        if pd.api.types.is_datetime64_any_dtype(source[column]):
            result[column] = pd.to_datetime(result[column])
    return result


def confirmation_alerts(
    master: pd.DataFrame,
    official: EquipmentSnapshot | None,
    renames: Mapping[str, str],
    today: date,
) -> dict[str, str]:
    """설비명 → 일정 확인 갈래 글(「반입 미확인 · Qual 실적 누락」) — 저장을 막지 않는다."""
    from capa_simulation.components.equipment_master_tab import _alert_pairs
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN
    from capa_simulation.services.schedule_confirmation import (
        CONFIRMATION_INPUT_COLUMNS,
        row_confirmation_words,
    )

    frame = confirmation_master(master, official, renames)
    columns = [column for column in CONFIRMATION_INPUT_COLUMNS if column in frame.columns]
    material = frame.loc[:, columns].reset_index(drop=True)
    names: list[object] = [None] * len(material)
    if EQUIPMENT_ID_COLUMN in material.columns:
        names = list(material[EQUIPMENT_ID_COLUMN].astype("string").str.strip().tolist())
    words = row_confirmation_words(material, today=today)
    return dict(_alert_pairs(names, words))


# --------------------------------------------------------------------------- 불러오기 재료
def alert_ids(view: GridView) -> list[str]:
    """「일정 확인 n대」 의 호기 — 살아 있는 호기 차례(지금 `_render_grid_section`)."""
    return [row_id for row_id in view.index.live if row_id in view.alerts]


def view_loader(
    view: GridView,
    loaded: Sequence[str],
    *,
    missing: Sequence[str] = (),
    first_data: bool = False,
) -> dict[str, Any]:
    """불러오기 마운트 data — 지금 화면이 넘기는 인자 그대로(팝업 닫힘 · 메뉴 key 는 브라우저
    몫)."""
    from capa_simulation.services.equipment_grid import loader_data

    return loader_data(
        view,
        loaded,
        missing=tuple(missing),
        alert_ids=alert_ids(view),
        first_data=first_data and not view.index.live,
        new_enabled=True,
    )


def loader_payload(item: EquipmentDraft) -> dict[str, Any]:
    """편집본의 불러오기 재료 — 열기 · op · 불러오기 · 되돌리기 응답이 함께 쓴다. 이 시나리오에
    일정이 없는 호기(표지가 선 줄 — 이미 넣은 것은 뺀다)도 「일정 확인」 처럼 한 번에 불러오게
    싣는다."""
    from capa_simulation.services.equipment_grid import SCHEDULE_NONE

    marks = item.view.schedules
    return {
        **view_loader(
            item.view,
            item.state.loaded,
            missing=item.missing,
            first_data=item.session.snapshot is None,
        ),
        "unscheduledIds": [row_id for row_id in marks if marks[row_id] == SCHEDULE_NONE],
    }


# --------------------------------------------------------------------------- 불러오기
def _result_text(label: str, added: int, already: int) -> str:
    text = (
        f"{label} — {added:,}대를 새로 불러왔습니다"
        if label
        else f"{added:,}대를 새로 불러왔습니다"
    )
    if already:
        text += f"({already:,}대는 이미 목록에 있음)"
    return text


def _legacy_request(item: EquipmentDraft, body: Mapping[str, Any]) -> dict[str, Any]:
    """앞 판 꼴(``{names, processes, label}`` · ``{all}``)을 지금 트리거 꼴로 — 설비명은 같음만."""
    from capa_simulation.services.equipment_grid import COLUMN_INDEX

    if body.get("all"):
        return {"kind": "all", "ids": [], "label": str(body.get("label") or "")}
    view = item.view
    names = {str(name).strip() for name in body.get("names") or [] if str(name).strip()}
    processes = {str(name) for name in body.get("processes") or []}
    position = COLUMN_INDEX["공정소분류"]
    ids = [
        row_id
        for row_id in view.index.live
        if view.names[row_id] in names or (processes and view.values[row_id][position] in processes)
    ]
    return {"kind": "names", "ids": ids, "label": str(body.get("label") or "")}


def load(item: EquipmentDraft, body: Mapping[str, Any]) -> dict[str, Any]:
    """불러오기 — 새로 든 호기는 위로(지금 `load_ids`). 결과 글은 지금 `_on_load` · `_on_clear`
    글 그대로(알림창). 부르는 쪽이 아니라 여기서 편집본 잠금을 든다."""
    from capa_simulation.api.equipment_drafts import follow_today, full_payload
    from capa_simulation.components.equipment_master_grid import load_request
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN
    from capa_simulation.services.equipment_grid import GRID_ROW_LIMIT, all_load_ids, load_ids

    with item.lock:
        # 표 밖(Space 적용 · 버리기)이 바꾼 편집본이면 표 모양부터 맞춘다(불러올 id 를 그 모양에서
        # 본다).
        follow_today(item)
        view = item.view
        state = item.state
        message: dict[str, str] | None = None
        result = {"added": 0, "already": 0, "cut": 0}
        missing = item.missing
        if body.get("clear"):
            loaded: tuple[str, ...] = ()
            missing = ()
            message = {"kind": "info", "text": CLEARED}
        elif isinstance(body.get("unload"), list):
            drop = {str(row_id) for row_id in body["unload"]}
            loaded = tuple(row_id for row_id in state.loaded if row_id not in drop)
        elif isinstance(body.get("ids"), list) and "kind" not in body:
            # 「저장 전 변경」 의 고칠 것 · 호기 이름 — 목록에 없으면 맨 위로(지금 `_on_side_open`).
            known = set(view.index.live) | set(view.index.deleted)
            ids = [str(row_id) for row_id in body["ids"] if str(row_id) in known]
            loaded = load_ids(state.loaded, ids).loaded
        else:
            request = load_request(body if "kind" in body else _legacy_request(item, body))
            if request is None:
                raise DraftError(422, "bad_load", "불러오기 갈래가 없습니다.")
            if request.kind == "all":
                ids = all_load_ids(state.frames[1], view.index)
            else:
                known = set(view.index.live) | set(view.index.deleted)
                ids = [row_id for row_id in request.ids if row_id in known]
            outcome = load_ids(state.loaded, ids)
            loaded = outcome.loaded
            missing = request.missing if request.kind == "names" else ()
            result = {"added": outcome.added, "already": outcome.already, "cut": outcome.cut}
            label = request.label or KIND_LABELS.get(request.kind, "")
            if outcome.cut or (request.kind == "all" and len(view.index.live) > GRID_ROW_LIMIT):
                message = {
                    "kind": "warning",
                    "text": (
                        f"앞 {GRID_ROW_LIMIT:,}대만 불러왔습니다 — 공정·설비명으로 좁혀 불러오세요"
                    ),
                }
            else:
                message = {
                    "kind": "success" if outcome.added else "info",
                    "text": _result_text(label, outcome.added, outcome.already),
                }
        item.state = replace(state, loaded=loaded)
        item.missing = tuple(missing)
        item.rev += 1
        payload = full_payload(item)
        payload["loaded_result"] = result
        payload["result"] = message
        payload["column"] = EQUIPMENT_ID_COLUMN
        return payload


# --------------------------------------------------------------------------- 읽기 창구
def peek(query: Mapping[str, str]) -> dict[str, Any]:
    """편집본 없이 그 쌍의 저장본으로 지은 불러오기 재료(지문 덩이 — 첫 화면)."""
    from capa_simulation.api import equipment_tables, space_editor
    from capa_simulation.api.app import served_meta
    from capa_simulation.api.equipment_drafts import (
        _context,
        build_view,
        layout_mode,
        session_snapshot,
    )
    from capa_simulation.services.equipment_grid import GridState

    equipment_tables.warm_imports()
    try:
        database = space_editor.equipment_database()
        today = space_editor._requested_today(query.get("today")) or space_editor._business_today()
    except space_editor.SpaceRequestError as error:
        raise DraftError(error.status, error.code, error.message) from error
    session = space_editor.open_session(database)
    meta = served_meta()
    # 저장본이 없으면(빈 설비 DB · 첫 데이터) 빈 세 표로 짓는다 — 지금 화면도 그때 불러오기 줄을
    # 첫 데이터 표지로 그린다(편집본 열기와 같은 출발점 — `equipment_drafts.session_snapshot`).
    first_data = session.snapshot is None
    snapshot = session_snapshot(session)
    frames = (snapshot.baseline.copy(), snapshot.equipment.copy(), snapshot.downtime.copy())
    saved = (snapshot.baseline.copy(), snapshot.equipment.copy(), snapshot.downtime.copy())
    # 편집본 없이 — 찍힌 역할 없는 판정(저장본 기준).
    context, canvases = _context(database, session, today, layout_mode(session, None))
    state = GridState(frames=frames, saved=saved)
    official = confirmation_official(database, session)
    view = build_view(state, context, canvases, today, official=official)
    payload = view_loader(view, (), first_data=first_data)
    return {
        "blocks": {LOADER_BLOCK: {name: payload[name] for name in LOADER_FP_FIELDS}},
        "meta": meta,
    }


async def peek_route(request: Request) -> JSONResponse:
    """GET /equipment/loader — 저장본 기준 불러오기 재료(지문 덩이 하나)."""
    from capa_simulation.api.equipment_drafts import _refuse, _reply

    query = dict(request.query_params)
    try:
        return _reply(await run_in_threadpool(peek, query))
    except DraftError as error:
        return _refuse(error)


ROUTES: Final[tuple[Route, ...]] = (Route("/equipment/loader", peek_route, methods=["GET"]),)
