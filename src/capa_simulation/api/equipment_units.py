# Purpose: 설비 마스터 오른쪽 칸(호기 상세·새 호기·저장 이력)과 기존 보유대수 편집표 창구를 낸다.

"""설비 마스터 탭의 오른쪽 칸 셋과 기존 보유대수 작은 편집표(결정 7 — 편집본은 서버가 번호
뒤에 든다).

서버 편집본(`api.equipment_drafts.BOOK`)을 그대로 쓰고, 지금 화면이 부르는 같은 서비스 함수를
부른다.

- **호기 상세**(`GET /equipment/drafts/{id}/units/{row_id}`): `equipment_grid.detail_data` 그대로 —
  상세 묶음 다섯 · 칸 잠금 · 바뀐 칸 · 오류 · 그 호기의 비가동 줄 · 공식 자리 · 모듈 묶음. 칸 고침 ·
  지우기 · 되살리기 · 「공식 자리로 되돌리기」 는 표와 같은 op 창구(`/ops`)다.
- **새 호기**(`POST …/new-unit/check`): 초안(39칸 글)은 브라우저 화면 값이고(screens-equip 2-1 ⑤ —
  편집본에 들기 전 폼 값) 서버는 확인만 한다 — `new_unit_check` → `new_unit_data`(체크 상자 셋 ·
  칸 오류 · 잠금 · 칸 위 안내). 「호기 추가」 는 op `add` 다. 가져오기(`POST …/new-unit/copy`)는
  지금 `_on_copy` 차례 그대로 — 상세 「이 호기로 새 호기 만들기」(id) 또는 「비슷한 호기에서 값
  가져오기」(설비명) — 이고 못 찾으면 자리 거부 글을 싣는다.
- **기존 보유대수**(`GET · PUT …/tables/baseline`, `POST …/tables/baseline/examples`): 작은
  편집표의 「편집본에 적용」 은 지금 `_remember_edits` 와 같은 뜻 — 내용이 그대로면 편집본 판을
  올리지 않고, 바뀌면 표의 되돌리기를 비우며(비울 것이 있었을 때만 알림) 검증은 저장이 한다(표 단위
  오류 줄). 「예시 행 n건 지우기」 는 `_example_baseline_rows` 로 센 행을 뺀다.
- **저장 이력**(`GET /equipment/revisions`, `GET /equipment/revisions/{rid}`): 고른 설비 시나리오
  쌍(`space_editor.open_session`)의 일정 리비전 표 · 공통 대장 저장 이력 · 「조회 리비전」 의 그때
  그대로 세 표(조회 조건은 지금 `_render_history` 와 같은 거름). 지문 덩이 둘(리비전 · 공통)을
  싣는다.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from datetime import date
from typing import TYPE_CHECKING, Any, Final

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from capa_simulation.api.equipment_drafts import (
    BOOK,
    MASTER_ACTION,
    SMALL_EDITOR_REOPENED,
    DraftError,
    EquipmentDraft,
    follow_today,
    full_payload,
    rebuild_view,
    reopen_after_others_save,
)
from capa_simulation.api.write_gate import refusal_parts

if TYPE_CHECKING:
    import pandas as pd

BODY_LIMIT: Final = 2_000_000
BASELINE_LIMIT: Final = 5_000
GRID_UNDO_CLEARED: Final = (
    "표 밖에서 편집본을 바꿔 표의 되돌리기를 비웠습니다 — 고친 값은 그대로입니다"
)
BASELINE_DROPPED: Final = (
    "필수 칸(공정·분류·기존 보유대수)을 다 채우지 않은 새 줄 {count:,}개는 버렸습니다."
)
EXAMPLES_DROPPED: Final = (
    "예시 행 {count:,}건을 편집본에서 뺐습니다. 다음 붙여넣기·CSV 미리보기도 예시 행을 빼고 "
    "검토합니다 — 저장 검증은 그대로 돕니다."
)
EXAMPLES_WARNING: Final = (
    "기존 보유대수에 손대지 않은 예시 행 {count:,}건 — 저장이 막힙니다(양식의 예시 줄이거나 "
    "개발용 샘플입니다)."
)
COPIED: Final = "{name} 의 호기 정보·위치를 가져왔습니다 — 설비명과 일정을 채웁니다"
HISTORY_SCENARIO: Final = "「{name}」 의 일정 리비전"
HISTORY_PERIOD_ERROR: Final = "조회 시작일이 종료일보다 늦습니다. 기간을 다시 선택하세요."
NO_COMMON: Final = "공통 대장 리비전이 없어 조회할 수 없습니다."
HISTORY_FILTERS: Final = ("공정소분류", "동", "층", "설비명")
# 조회 조건 질의 이름(영문) → 칸(지금 위젯 key `equipment_history_<꼬리>_filter_v3` 의 꼬리).
HISTORY_QUERY: Final = {
    "process": "공정소분류",
    "building": "동",
    "floor": "층",
    "id": "설비명",
    "downtime_type": "비가동유형",
}
HISTORY_TABLES: Final = ("기존 보유대수", "설비 마스터", "비가동 일정")


def _who() -> tuple[str, str]:
    from capa_simulation.api import grid_drafts

    return grid_drafts._who()


def _found(request: Request) -> EquipmentDraft:
    user, _tab = _who()
    return BOOK.get(str(request.path_params["draft_id"]), user)


def _master_lock() -> str | None:
    """설비 마스터를 고칠 수 없는 등급이면 그 거절 글(지금 `table_lock(TABLE_MASTER)`)."""
    from capa_simulation.auth import grades, request_context

    return (
        None
        if request_context.screen_allowed(MASTER_ACTION)
        else grades.refusal_text(MASTER_ACTION)
    )


def _require_master() -> None:
    from capa_simulation.auth import grades

    try:
        grades.require_all([MASTER_ACTION])
    except grades.REFUSALS as error:
        raise DraftError(403, *refusal_parts(error)) from error


# --------------------------------------------------------------------------- 호기 상세
def detail(item: EquipmentDraft, row_id: str) -> dict[str, Any]:
    """「호기 상세」 — 지금 화면이 상세 마운트에 넘기는 `detail_data` 그대로(+ 열람 등급 까닭)."""
    from capa_simulation.services.equipment_grid import detail_data

    with item.lock:
        # 남의 저장 뒤 첫 「호기 상세」 도 다시 연 편집본 답(others-save (나) — 지금 앱은 그 회차에
        # 편집본을 다시 세운다, 리드 L21 D3). 화면은 새 번호로 상세를 다시 받는다.
        reopened = reopen_after_others_save(item)
        if reopened is not None:
            return reopened
        data = detail_data(item.view, row_id)
        data["readOnly"] = _master_lock()
        data["rev"] = item.rev
        return data


# --------------------------------------------------------------------------- 새 호기
def _layout_notes(item: EquipmentDraft) -> list[Any]:
    """「새 호기」 칸 위 안내 — 지금 `_render_new_unit` 의 두 갈래(가정 배치 · 배치 잠금)."""
    from capa_simulation.components.equipment_master_tab import (
        NEW_UNIT_LOCKED_NOTE,
        NEW_UNIT_OVERLAY_MARK,
        NEW_UNIT_OVERLAY_NOTE,
    )

    # 그 요청의 배치 칸 판정(`follow_today` 가 세션 · 살아 있는 찍힌 역할로 맞춘 것).
    layout = item.layout.layout
    if layout == "overlay":
        return [[NEW_UNIT_OVERLAY_MARK, NEW_UNIT_OVERLAY_NOTE]]
    if layout == "locked" and item.context.layout_lock:
        return [f"{NEW_UNIT_LOCKED_NOTE} — {item.context.layout_lock}"]
    return []


def _draft_of(body: Mapping[str, Any]) -> tuple[int, list[str]]:
    """브라우저가 보낸 초안 {seq, values} — 꼴이 다르면 (0, 빈 초안)."""
    from capa_simulation.services.equipment_grid import blank_draft, draft_texts

    raw = body.get("draft") if isinstance(body.get("draft"), dict) else body
    seq = raw.get("seq") if isinstance(raw, Mapping) else None
    values = draft_texts(raw.get("values")) if isinstance(raw, Mapping) else None
    if not isinstance(seq, int) or isinstance(seq, bool) or seq < 0:
        seq = 0
    return seq, values if values is not None else blank_draft()


def new_unit(item: EquipmentDraft, body: Mapping[str, Any]) -> dict[str, Any]:
    """「새 호기」 초안 확인 — 지금 `_render_new_unit` 이 그 회차 편집본 위에서 보는 그대로."""
    from capa_simulation.services.equipment_grid import new_unit_check, new_unit_data

    seq, values = _draft_of(body)
    with item.lock:
        follow_today(item)
        check = new_unit_check(
            values,
            frames=item.state.frames,
            saved_master=item.state.saved[1],
            renames=item.state.renames,
            context=item.context,
        )
        data = new_unit_data(item.view, check, seq=seq, notes=_layout_notes(item))
        data["serverSeq"] = item.draft_seq
        data["readOnly"] = _master_lock()
        data["rev"] = item.rev
        return data


def copy(item: EquipmentDraft, body: Mapping[str, Any]) -> dict[str, Any]:
    """가져오기 — 지금 `_on_copy` 차례 그대로. 찾으면 새 초안(번호 + 1)과 알림창 결과 글, 못 찾으면
    받은 초안을 그대로 두고 자리 거부 글(`target` — 설비명이면 「새 호기」, id 면 「호기 상세」)."""
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN
    from capa_simulation.services.equipment_grid import (
        NAME_INDEX,
        blank_draft,
        cell_text,
        copied_draft,
        copy_source,
        grid_index,
        unit_texts,
    )
    from capa_simulation.services.korean_particle import with_object_particle

    _require_master()
    row_id = body.get("id") if isinstance(body.get("id"), str) else None
    query = str(body.get("query") or "").strip()
    has_draft = isinstance(body.get("draft"), dict)
    seq, values = _draft_of(body) if has_draft else (0, blank_draft())
    with item.lock:
        seq = max(seq, item.draft_seq)
        master = item.state.frames[1].reset_index(drop=True)
        base: list[str] | None
        if row_id is not None:
            live = grid_index(master, item.state.saved[1], item.state.renames.units).live
            position = live.get(row_id)
            base = None
        else:
            names = [cell_text(value) for value in master[EQUIPMENT_ID_COLUMN].tolist()]
            position = copy_source(names, query)
            base = values
        if position is None:
            what = f"「{query}」 설비명" if query else "그 호기"
            return {
                "found": False,
                "draft": {"seq": seq, "values": values} if has_draft else None,
                "toast": f"{with_object_particle(what)} 찾지 못했습니다",
                "target": "new" if query else "detail",
            }
        source = unit_texts(master, position)
        name = source[NAME_INDEX]
        return {
            "found": True,
            "draft": {"seq": seq + 1, "values": copied_draft(source, base)},
            "result": COPIED.format(name=name),
            "target": "new",
        }


# --------------------------------------------------------------------------- 기존 보유대수
def _number(value: Any) -> float | None:
    import math

    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def baseline_payload(item: EquipmentDraft, *, notice: str | None = None) -> dict[str, Any]:
    """작은 편집표 재료 — 편집본 기존 보유대수 네 칸 · 예시 행 수 · 잠금 까닭 · 안내 글."""
    from capa_simulation.api.equipment_tables import SMALL_EDITOR_APPLY_NOTE
    from capa_simulation.components.equipment_data_workspace import (
        _example_row_count,
        small_editor_required_note,
    )
    from capa_simulation.services.equipment_bulk_delete import BASELINE_TARGET
    from capa_simulation.services.equipment_contract import BASELINE_COLUMNS
    from capa_simulation.services.equipment_grid import cell_text

    frame = item.state.frames[0]
    rows = []
    for record in frame.loc[:, list(BASELINE_COLUMNS)].itertuples(index=False, name=None):
        process, kind, count, note = record
        rows.append([cell_text(process), cell_text(kind), _number(count), cell_text(note)])
    examples = _example_row_count(item.state.frames)
    return {
        "rev": item.rev,
        "columns": list(BASELINE_COLUMNS),
        "rows": rows,
        "examples": examples,
        "examplesWarning": EXAMPLES_WARNING.format(count=examples) if examples else None,
        "readOnly": _master_lock(),
        "applyHelp": f"{small_editor_required_note(BASELINE_TARGET)} {SMALL_EDITOR_APPLY_NOTE}",
        "notice": notice,
        # 표 막대 CSV 는 설비 화면 내려받기 등급부터(지금 grade_ui.toolbar_scope("equipment.export")
        # — 찾기 · 크게 보기는 남는다).
        "csv": _can("equipment.export"),
    }


def _can(action: str) -> bool:
    """화면 등급으로 그 동작을 세우나(`request_context.screen_allowed` — 지금
    `sso_identity.viewer_can`)."""
    from capa_simulation.auth import request_context

    return request_context.screen_allowed(action)


def _baseline_frame(item: EquipmentDraft, rows: Sequence[Any]) -> tuple[pd.DataFrame, int]:
    """받은 줄 → 편집본 기존 보유대수와 같은 칸 · 꼴의 표. 필수 칸을 비운 줄은 버린다(지금 편집표가
    필수 칸이 빈 새 줄을 서버에 보내지 않는 것과 같은 결과 — 버린 수를 센다)."""
    import pandas as pd

    from capa_simulation.services.equipment_contract import BASELINE_COLUMNS

    current = item.state.frames[0]
    kept: list[dict[str, Any]] = []
    dropped = 0
    for raw in rows[:BASELINE_LIMIT]:
        if not isinstance(raw, list) or len(raw) != len(BASELINE_COLUMNS):
            raise DraftError(422, "bad_rows", "기존 보유대수 줄 꼴이 다릅니다.")
        process, kind, count, note = raw
        process_text = str(process or "").strip()
        kind_text = str(kind or "").strip()
        number = _number(count) if not isinstance(count, str) else _number(count.strip() or None)
        if not process_text or not kind_text or number is None:
            dropped += 1
            continue
        kept.append(
            {
                "공정": process_text,
                "분류": kind_text,
                "기존보유대수": number,
                "비고": str(note).strip() if note not in (None, "") else None,
            }
        )
    frame = pd.DataFrame(kept, columns=list(BASELINE_COLUMNS))
    for column in current.columns:
        if column not in frame.columns:
            frame[column] = pd.Series([None] * len(frame), dtype=current[column].dtype)
    frame = frame.loc[:, list(current.columns)]
    try:
        frame = frame.astype(current.dtypes.to_dict())
    except (TypeError, ValueError):
        pass
    return frame.reset_index(drop=True), dropped


def _replace_baseline(item: EquipmentDraft, frame: pd.DataFrame) -> str | None:
    """편집본 기존 보유대수를 바꾼다 — 지금 `_remember_edits`: 표의 되돌리기는 비우고 비울 것이
    있었으면 그 알림 글을 돌려준다. 판 · 표 모양을 다시 낸다."""
    from dataclasses import replace

    follow_today(item)
    frames = item.state.frames
    had_undo = bool(item.state.undo)
    item.state = replace(item.state, frames=(frame, frames[1], frames[2]), undo=())
    rebuild_view(item)
    item.rev += 1
    return GRID_UNDO_CLEARED if had_undo else None


def apply_baseline(item: EquipmentDraft, body: Mapping[str, Any]) -> dict[str, Any]:
    """「편집본에 적용」 — 내용이 그대로면 판을 올리지 않는다(지금 `same_frame_content`). 넣었다 ·
    그대로다는 알리지 않는다(지금 `_remember_edits` 는 말없이 넣고, 표의 되돌리기를 비웠을 때만
    알린다)."""
    from capa_simulation.components.equipment_data_workspace import same_frame_content
    from capa_simulation.services.equipment_grid import changes_data

    _require_master()
    rows = body.get("rows")
    if not isinstance(rows, list):
        raise DraftError(422, "bad_rows", "기존 보유대수 줄이 없습니다.")
    with item.lock:
        # 남의 저장 뒤 첫 「편집본에 적용」 은 넣지 않고 다시 연 편집본 + 지금 거절 글(others-save
        # (나)).
        reopened = reopen_after_others_save(item, refusal=SMALL_EDITOR_REOPENED)
        if reopened is not None:
            return reopened
        frame, dropped = _baseline_frame(item, rows)
        results: list[dict[str, str]] = []
        if not same_frame_content(item.state.frames[0], frame):
            cleared = _replace_baseline(item, frame)
            if cleared:
                results.append({"kind": "info", "text": cleared})
        if dropped:
            results.append({"kind": "warning", "text": BASELINE_DROPPED.format(count=dropped)})
        payload = full_payload(item)
        return {
            "results": results,
            "baseline": baseline_payload(item),
            "summary": payload["summary"],
            "changes": changes_data(item.view),
            "rev": item.rev,
        }


def drop_examples(item: EquipmentDraft) -> dict[str, Any]:
    """「예시 행 n건 지우기」 — 뺄 행이 없는 누름(두 번 누름의 둘째)은 아무것도 하지 않는다."""
    from capa_simulation.components.equipment_data_workspace import (
        _example_row_count,
        _without_example_rows,
    )
    from capa_simulation.services.equipment_grid import changes_data

    _require_master()
    with item.lock:
        # 남의 저장 뒤 첫 「예시 행 지우기」 도 편집본을 쓰는 조작이라 다시 연 편집본 답(others-save
        # (나), 리드 L21 D3).
        reopened = reopen_after_others_save(item)
        if reopened is not None:
            return reopened
        removed = _example_row_count(item.state.frames)
        results: list[dict[str, str]] = []
        if removed:
            cleared = _replace_baseline(item, _without_example_rows(item.state.frames[0]))
            results.append({"kind": "info", "text": EXAMPLES_DROPPED.format(count=removed)})
            if cleared:
                results.append({"kind": "info", "text": cleared})
        payload = full_payload(item)
        return {
            "results": results,
            "baseline": baseline_payload(item),
            "summary": payload["summary"],
            "changes": changes_data(item.view),
            "rev": item.rev,
        }


# --------------------------------------------------------------------------- 저장 이력
def _time_cell(value: Any) -> dict[str, Any]:
    """저장시각 칸 — 값은 지문 `canon` 과 같은 ISO 글, 보일 글은 지금 칸 설정
    `DatetimeColumn(format="YYYY-MM-DD HH:mm")`."""
    import pandas as pd

    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return {"value": None, "text": ""}
    stamp = pd.Timestamp(value)
    if stamp.tzinfo is not None:
        stamp = stamp.tz_convert("UTC").tz_localize(None)
    shown = stamp.date().isoformat() if stamp == stamp.normalize() else stamp.isoformat()
    return {"value": shown, "text": stamp.strftime("%Y-%m-%d %H:%M")}


def _plain_cell(value: Any) -> dict[str, Any]:
    from capa_simulation.api.available_equipment_view import _cell

    return _cell(value)


def _table(
    columns: Sequence[str], rows: Sequence[Sequence[Any]], *, times: Sequence[str] = ()
) -> dict[str, Any]:
    """읽기 표 덩이(공용 `DataTable` 꼴). 저장시각 칸만 칸 설정 글을 짓는다. 표 도구 막대 CSV 는
    같은 줄로 지은 프레임(지금 `_render_history` 의 `pd.DataFrame` 과 같은 칸 · 같은 줄)으로 짓고
    설비 화면 내려받기 등급부터다(`table_csv.offer`)."""
    import pandas as pd

    from capa_simulation.api.table_csv import offer

    numeric = {"호기행", "비가동행"}
    block = {
        "columns": [
            {
                "name": name,
                "label": name,
                "kind": "number" if name in numeric else "text",
                "align": "right" if name in numeric else "left",
            }
            for name in columns
        ],
        "rows": [
            [
                _time_cell(value) if name in times else _plain_cell(value)
                for name, value in zip(columns, row, strict=True)
            ]
            for row in rows
        ],
        "height": "content",
    }
    frame = pd.DataFrame([list(row) for row in rows], columns=list(columns))
    return offer(block, frame, action="equipment.export")


def _history_target(database: str) -> tuple[str | None, str | None]:
    """저장 이력이 보일 설비 시나리오(id, 이름) — 지금 `_history_scenario` 차례(세션 것 → 편집본이
    나온 것 → 공식)."""
    from capa_simulation.api import space_editor
    from capa_simulation.components.equipment_data_workspace import _history_scenario
    from capa_simulation.persistence.equipment_cache import get_equipment_repository

    session = space_editor.open_session(database)
    basis = session.save_basis()
    scenario_id = _history_scenario(get_equipment_repository(database), basis, session.snapshot)
    return scenario_id, basis.scenario_name if basis is not None else None


def history(query: Mapping[str, str]) -> dict[str, Any]:
    """저장 이력 — 일정 리비전 표 · 공통 대장 저장 이력 · 「조회 리비전」 선택지(지문 덩이 둘)."""
    from capa_simulation.api import space_editor
    from capa_simulation.components.equipment_data_workspace import (
        COMMON_ONLY_HISTORY_NOTE,
        NO_HISTORY_HELP,
        NO_HISTORY_TEXT,
        ORIGIN_WORDS,
        common_history_label,
        common_revision_words,
        schedule_revision_title,
    )
    from capa_simulation.persistence.equipment_cache import (
        latest_equipment_revision_id,
        load_equipment_revision_summaries,
        load_equipment_schedule_revisions,
    )

    try:
        database = space_editor.equipment_database()
    except space_editor.SpaceRequestError as error:
        raise DraftError(error.status, error.code, error.message) from error
    from capa_simulation.api.app import served_meta

    scenario_id, scenario_name = _history_target(database)
    empty = {"text": NO_HISTORY_TEXT, "help": NO_HISTORY_HELP}
    revisions = load_equipment_schedule_revisions(database, scenario_id) if scenario_id else ()
    meta = served_meta()
    if not revisions:
        return {
            "blocks": {},
            "meta": meta,
            "empty": empty,
            "scenario": scenario_name,
            "choices": [],
        }
    latest_common = latest_equipment_revision_id(database)
    commons = load_equipment_revision_summaries(database, latest_common)
    numbers = {item.revision_id: item.revision_no for item in commons}
    revision_columns = (
        "리비전",
        "리비전명",
        "저장시각",
        "저장자",
        "출처",
        "공통",
        "호기행",
        "비가동행",
        "변경메모",
    )
    revision_rows = [
        (
            f"r{item.revision_no}",
            item.revision_name,
            item.created_at,
            item.saved_by,
            ORIGIN_WORDS.get(item.origin, item.origin),
            common_revision_words(item, numbers),
            item.unit_row_count,
            item.downtime_row_count,
            item.note,
        )
        for item in revisions
    ]
    paired: dict[str, list[str]] = {}
    for item in sorted(revisions, key=lambda revision: revision.revision_no):
        if item.common_revision_id is not None:
            paired.setdefault(item.common_revision_id, []).append(f"r{item.revision_no}")
    common_columns = ("공통", "저장시각", "저장자", "변경메모", "호기행", "이 시나리오 일정")
    common_rows = [
        (
            f"r{item.revision_no}",
            item.created_at,
            item.saved_by,
            item.note,
            item.equipment_row_count,
            "·".join(paired.get(item.revision_id, [])),
        )
        for item in commons
    ]
    blocks: dict[str, Any] = {
        "available_equipment_status/history.revisions": _table(
            revision_columns, revision_rows, times=("저장시각",)
        ),
    }
    if commons:
        blocks["available_equipment_status/history.commons"] = _table(
            common_columns, common_rows, times=("저장시각",)
        )
    from capa_simulation.auth import request_context

    return {
        "blocks": blocks,
        "meta": meta,
        "empty": None,
        # 표 도구 막대 CSV 를 세우나(화면 등급 — 설비 화면 내려받기, 관리자부터).
        "export": request_context.screen_allowed("equipment.export"),
        "scenario": scenario_name,
        "caption": HISTORY_SCENARIO.format(name=scenario_name) if scenario_name else None,
        "captionHelp": (
            f"「공통」 칸은 그 저장이 함께 본 공통 대장 리비전입니다. {COMMON_ONLY_HISTORY_NOTE}"
        ),
        "commonLabel": common_history_label(commons) if commons else None,
        "choices": [
            [item.schedule_revision_id, schedule_revision_title(item)] for item in revisions
        ],
    }


def _options(frame: pd.DataFrame, column: str) -> list[str]:
    if column not in frame.columns:
        return []
    return [str(value) for value in frame[column].dropna().drop_duplicates().tolist()]


def _history_limits(start: date, end: date, today: date) -> list[str]:
    """「비가동 일정 기간」 범위 칸이 고를 수 있는 끝 — 오늘 앞뒤 십 년, 값이 그 밖이면 값까지."""
    from capa_simulation.components.date_panel import _limits

    low, high = _limits((start, end), None, None, today)
    return [low.isoformat(), high.isoformat()]


def _day(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw[:10])
    except ValueError as error:
        raise DraftError(422, "bad_date", "날짜는 YYYY-MM-DD 꼴입니다.") from error


def _frame_block(frame: pd.DataFrame) -> dict[str, Any]:
    """그때 그대로 표 — 칸 설정 없는 `st.dataframe` 글(날짜 칸은 날짜, 시각이 있으면 ISO)."""
    import pandas as pd

    from capa_simulation.api.available_equipment_view import frame_table

    texts: dict[str, Callable[[Any], str]] = {
        str(column): _stamp_text
        for column in frame.columns
        if pd.api.types.is_datetime64_any_dtype(frame[column])
    }
    return frame_table(frame, texts=texts)


def _stamp_text(value: Any) -> str:
    """날짜 칸 글 — 칸 설정 없는 `st.dataframe` 의 날짜 · 시각 기본 꼴(YYYY-MM-DD HH:mm:ss)."""
    import pandas as pd

    if value is None or pd.isna(value):
        return ""
    return str(pd.Timestamp(value).strftime("%Y-%m-%d %H:%M:%S"))


def snapshot(revision_id: str, query: Mapping[str, Any]) -> dict[str, Any]:
    """「조회 리비전」 하나의 그때 그대로 세 표 — 지금 `_render_history` 의 조회 조건 거름."""
    import pandas as pd

    from capa_simulation.api import space_editor
    from capa_simulation.persistence.equipment_cache import (
        latest_equipment_revision_id,
        load_equipment_schedule_revisions,
        load_merged_equipment_snapshot,
    )
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN

    try:
        database = space_editor.equipment_database()
        today = space_editor._business_today()
    except space_editor.SpaceRequestError as error:
        raise DraftError(error.status, error.code, error.message) from error
    scenario_id, _name = _history_target(database)
    revisions = {
        item.schedule_revision_id: item
        for item in (
            load_equipment_schedule_revisions(database, scenario_id) if scenario_id else ()
        )
    }
    chosen = revisions.get(revision_id)
    if chosen is None:
        raise DraftError(404, "revision_not_found", "그 리비전을 찾지 못했습니다.")
    common_id = chosen.common_revision_id or latest_equipment_revision_id(database)
    if common_id is None:
        return {"empty": NO_COMMON, "tables": [], "options": {}}
    historical = load_merged_equipment_snapshot(database, common_id, revision_id)
    equipment, downtime = historical.equipment, historical.downtime
    options = {column: _options(equipment, column) for column in HISTORY_FILTERS}
    options["비가동유형"] = _options(downtime, "비가동유형")
    event_start, event_end = downtime["시작일"].min(), downtime["종료일"].max()
    first = pd.Timestamp(event_start).date() if pd.notna(event_start) else today
    last = pd.Timestamp(event_end).date() if pd.notna(event_end) else today
    default = (first, max(today, first, last))
    picked = {column: list(query.get(column) or []) for column in (*HISTORY_FILTERS, "비가동유형")}
    for column in HISTORY_FILTERS:
        if picked[column]:
            equipment = equipment.loc[equipment[column].isin(picked[column])]
    if any(picked[column] for column in HISTORY_FILTERS):
        downtime = downtime.loc[downtime[EQUIPMENT_ID_COLUMN].isin(equipment[EQUIPMENT_ID_COLUMN])]
    if picked["비가동유형"]:
        downtime = downtime.loc[downtime["비가동유형"].isin(picked["비가동유형"])]
    start = _day(_first(query.get("start"))) or default[0]
    end = _day(_first(query.get("end"))) or default[1]
    period_error = None
    if start > end:
        period_error = HISTORY_PERIOD_ERROR
    elif not downtime.empty:
        downtime = downtime.loc[
            downtime["시작일"].le(pd.Timestamp(end))
            & (downtime["종료일"].isna() | downtime["종료일"].ge(pd.Timestamp(start)))
        ]
    from capa_simulation.auth import request_context

    return {
        "empty": None,
        "error": period_error,
        "options": options,
        # 그때 그대로 세 표 도구 막대 CSV 를 세우나(화면 등급 — 설비 화면 내려받기).
        "export": request_context.screen_allowed("equipment.export"),
        "period": {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "default": [default[0].isoformat(), default[1].isoformat()],
            # 범위 날짜 판이 고를 수 있는 끝(지금 date_range_field — min · max 없음 ·
            # `date_panel._limits`).
            "limits": _history_limits(start, end, today),
            "today": today.isoformat(),
        },
        "tables": [
            {"label": label, "table": _frame_block(frame)}
            for label, frame in zip(
                HISTORY_TABLES, (historical.baseline, equipment, downtime), strict=True
            )
        ],
    }


def _first(value: Any) -> str | None:
    if isinstance(value, list):
        return str(value[0]) if value else None
    return str(value) if value else None


# --------------------------------------------------------------------------- 창구
def _reply(data: Any) -> JSONResponse:
    from capa_simulation.api.app import envelope

    return envelope(data)


def _refuse(error: DraftError) -> JSONResponse:
    """거절 — 옛 표 번호 요청(편집본이 다른 저장본에서 다시 섬)은 거절 아닌 답(200 `draftMoved` —
    `equipment_drafts.answer_refusal`, 화면 `send` 가 받아 다시 연다)."""
    from capa_simulation.api.equipment_drafts import answer_refusal

    return answer_refusal(error)


async def _body(request: Request) -> dict[str, Any]:
    raw = await request.body()
    if len(raw) > BODY_LIMIT:
        raise DraftError(413, "too_large", "보낸 내용이 너무 큽니다.")
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except ValueError as error:
        raise DraftError(422, "bad_json", "본문이 JSON 이 아닙니다.") from error
    if not isinstance(value, dict):
        raise DraftError(422, "bad_json", "본문이 JSON 객체가 아닙니다.")
    return value


async def detail_route(request: Request) -> JSONResponse:
    """GET /equipment/drafts/{id}/units/{row_id} — 호기 상세 꾸러미."""
    try:
        item = _found(request)
        row_id = str(request.path_params["row_id"])
        return _reply(await run_in_threadpool(detail, item, row_id))
    except DraftError as error:
        return _refuse(error)


async def new_unit_route(request: Request) -> JSONResponse:
    """POST /equipment/drafts/{id}/new-unit/check {seq, values} — 새 호기 초안 확인(쓰기 없음)."""
    try:
        item = _found(request)
        body = await _body(request)
        return _reply(await run_in_threadpool(new_unit, item, body))
    except DraftError as error:
        return _refuse(error)


async def copy_route(request: Request) -> JSONResponse:
    """POST /equipment/drafts/{id}/new-unit/copy {id? · query? · draft?} — 가져오기(쓰기 없음)."""
    try:
        item = _found(request)
        body = await _body(request)
        return _reply(await run_in_threadpool(copy, item, body))
    except DraftError as error:
        return _refuse(error)


async def baseline_route(request: Request) -> JSONResponse:
    """GET /equipment/drafts/{id}/tables/baseline — 기존 보유대수 작은 편집표 재료."""
    try:
        item = _found(request)

        def read() -> dict[str, Any]:
            with item.lock:
                return baseline_payload(item)

        return _reply(await run_in_threadpool(read))
    except DraftError as error:
        return _refuse(error)


async def baseline_apply_route(request: Request) -> JSONResponse:
    """PUT /equipment/drafts/{id}/tables/baseline {rows} — 「편집본에 적용」(편집본 쓰기)."""
    try:
        item = _found(request)
        body = await _body(request)
        return _reply(await run_in_threadpool(apply_baseline, item, body))
    except DraftError as error:
        return _refuse(error)


async def examples_route(request: Request) -> JSONResponse:
    """POST /equipment/drafts/{id}/tables/baseline/examples — 「예시 행 n건 지우기」."""
    try:
        item = _found(request)
        return _reply(await run_in_threadpool(drop_examples, item))
    except DraftError as error:
        return _refuse(error)


async def history_route(request: Request) -> JSONResponse:
    """GET /equipment/revisions — 저장 이력(일정 리비전 · 공통 대장)."""
    query = dict(request.query_params)
    try:
        return _reply(await run_in_threadpool(history, query))
    except DraftError as error:
        return _refuse(error)


async def snapshot_route(request: Request) -> JSONResponse:
    """GET /equipment/revisions/{revision_id}?process=…&downtime_type=…&start=…&end=… — 조회
    리비전 그때 그대로."""
    params = request.query_params
    query: dict[str, Any] = {
        HISTORY_QUERY.get(key, key): params.getlist(key) for key in params.keys()
    }
    try:
        revision_id = str(request.path_params["revision_id"])
        return _reply(await run_in_threadpool(snapshot, revision_id, query))
    except DraftError as error:
        return _refuse(error)


ROUTES: Final[tuple[Route, ...]] = (
    Route("/equipment/drafts/{draft_id}/units/{row_id:path}", detail_route, methods=["GET"]),
    Route("/equipment/drafts/{draft_id}/new-unit/check", new_unit_route, methods=["POST"]),
    Route("/equipment/drafts/{draft_id}/new-unit/copy", copy_route, methods=["POST"]),
    Route("/equipment/drafts/{draft_id}/tables/baseline", baseline_route, methods=["GET"]),
    Route("/equipment/drafts/{draft_id}/tables/baseline", baseline_apply_route, methods=["PUT"]),
    Route(
        "/equipment/drafts/{draft_id}/tables/baseline/examples", examples_route, methods=["POST"]
    ),
    Route("/equipment/revisions", history_route, methods=["GET"]),
    Route("/equipment/revisions/{revision_id}", snapshot_route, methods=["GET"]),
)
