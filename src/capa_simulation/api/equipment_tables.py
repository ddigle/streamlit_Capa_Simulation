# Purpose: 설비 편집본의 비가동 일정 편집표 · 일괄 삭제 · 엑셀·CSV 넣기 · 양식 · 현재 데이터 창구.

"""설비 마스터 편집본 ② — 비가동 일정 작은 편집표와 「엑셀·CSV로 한꺼번에」(결정 7 — 편집본은 서버가
번호 뒤에 든다).

같은 편집본(`api.equipment_drafts.BOOK` — 번호 뒤 `GridState`)을 쓴다. 지금 화면이 세션 칸에 두던
것을 편집본 번호 옆 자리(`_LANES` — 방금 지운 행 · 미리본 후보)에 둔다. 화면 쪽 함수(세션 칸을 읽는
`_remember_edits` · `replace_equipment_buffer` · `apply_import_review` · `_grade_kept`)는 부르지
않고 같은 차례를 `GridState` 위에서 다시 적었다 — 미리보기 · 거절 판정 · 삭제 계획 · 되살리기 · 양식
· 현재 데이터 바이트는 지금 화면이 부르는 같은 서비스 · 화면 함수(세션을 읽지 않는 것)를 그대로
부른다.

- **작은 편집표**(`GET|PUT …/tables/downtime`): 지금 `render_small_editor` 의 비가동 일정 — 칸
  정의(필수 칸 · 고르기 선택지 · 날짜 칸) · 줄 · 업무 키 · 등급 잠금(`table_lock`) · 낡은 세션 잠금
  · 거름 값. 「편집본에 적용」 은 표 통째로 받아 편집본 비가동 일정을 바꾼다(`_remember_edits` —
  내용이 그대로면 세대 · 되돌리기를 건드리지 않고, 바뀌면 표의 되돌리기를 비우고 그 사실을 알린다).
  등급(`equipment.downtime`)과 「일정 없는 호기에 비가동을 새로 넣기」(`_pulls_unscheduled` — 관리자
  몫)는 화면 등급으로 창구 앞에서 거절한다(지금 `_grade_kept` · `refuse_out_of_grade` — 실제 등급도
  모자라면 감사 한 줄, 「이 등급으로 보기」 로만 막혔으면 감사 없이 보는 등급의 글).
- **일괄 삭제**(`POST …/tables/downtime/delete`): 「삭제 확정」 — 적용 전 편집을 먼저 넣고(지금 제출
  차례) `plan_deletion` → `apply_deletion`, 방금 지운 행을 남겨 「한 단계 되돌리기」 가 표 단계
  밑에서 되살린다.
- **한 단계 되돌리기**(`POST …/undo`): 지금 `_undo_step` — 표 단계가 없으면 방금 지운 행을 되살리고
  (`restore_rows`), 맨 위 표 단계가 비가동 일정을 바꾸는데 적용 전 편집이 있으면 그 편집을 먼저
  넣는다 (`defer_grid_undo` — 줄 자리가 그대로면 되돌리기를 지킨다, `_undo_lines_up`).
- **엑셀·CSV로 한꺼번에**(`POST …/import/preview|apply`): 미리보기는 `build_import_review` 와 낡은
  세션 · 배치 잠금 · 가정 묶음 거절 · CSV 시나리오 주의(지금 `_review`), 넣기는
  `apply_import_review` 의 차례(통째 되돌리기 단계 하나 · 새로 든 설비명은 불러온 목록 맨 위 · 칸
  초안 비움)다. 바뀌는 값도 비울 칸 초안도 없는 넣기는 앞 되돌리기 단계를 그대로 둔다(지금 앱은
  빈 단계로 갈아 끼운다). 붙여넣기와 CSV 를 함께 보내면 거절한다(지금 글). CSV 는 base64 로
  받는다(50MB — `CSV_UPLOAD_LIMIT_MB`). 사용자가 고칠 거절(미리보기 거부 글 · 입력 없음 · 둘 다)은
  200 + `refused` 다(`IMPORT_REFUSALS` — 콘솔에 요청 실패가 남지 않게). 미리본 후보는 넣을 세
  표와 입력 지문만 든다 — 올린 바이트 · 붙여넣은 글은 요청이 끝나면 놓는다(`_held_review`).
- **양식 · 현재 데이터**(`GET /equipment/templates/{table}` · `GET /equipment/files`): 메뉴
  「엑셀·CSV」 의 양식 셋과 현재 데이터 셋(편집본이 있으면 편집본, 없으면 그 쌍의 저장본 — 지금
  `_render_current_data_downloads` 의 같은 바이트 · 같은 파일 이름 · 같은 「저장본과 같음 / 저장하지
  않은 변경 포함」 판정). 등급마다 항목이 갈린다(실무자는 비가동 일정만, 현재 데이터 셋은
  `equipment.export`).
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import importlib
import json
import threading
import uuid
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from typing import TYPE_CHECKING, Any, Final

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from capa_simulation.api.equipment_drafts import DraftError, EquipmentDraft

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.components.equipment_data_workspace import ImportReview

Frames = tuple["pd.DataFrame", "pd.DataFrame", "pd.DataFrame"]

TARGET_MASTER: Final = "설비 마스터"
TARGET_BASELINE: Final = "기존 보유대수"
TARGET_DOWNTIME: Final = "비가동 일정"
TARGETS: Final = (TARGET_MASTER, TARGET_BASELINE, TARGET_DOWNTIME)
# 창구 주소 낱말 → 표 이름.
TABLE_SLUGS: Final = {
    "master": TARGET_MASTER,
    "baseline": TARGET_BASELINE,
    "downtime": TARGET_DOWNTIME,
}
DATE_COLUMNS: Final = frozenset({"시작일", "종료일"})
# 작은 편집표 칸 꼴 — 지금 `render_small_editor` 의 column_config(필수 · 고정 · 고르기 · 날짜).
_REQUIRED: Final = ("설비명", "비가동유형", "시작일")
# 붙여넣기 글 상한(JSON 본문) — 붙여넣기는 글 칸 하나라 CSV 와 같은 상한을 둔다.
TABLE_BODY_LIMIT: Final = 8_000_000

# 지금 화면 글(화면 함수가 마크다운 막기를 섞어 짓는 글은 여기서 같은 말로 다시 짓는다 — 새 화면은
# 글로 그린다).
DATE_REFUSAL: Final = "{column} 칸은 YYYY-MM-DD 날짜로 적습니다: {examples}"
ROWS_REFUSAL: Final = "비가동 일정 줄 꼴이 맞지 않습니다 — 칸 {count}개씩 보냅니다."
UNDO_CLEARED: Final = "표 밖에서 편집본을 바꿔 표의 되돌리기를 비웠습니다 — 고친 값은 그대로입니다"
# 작은 편집표 「편집본에 적용」 풍선 뒤 글 — 새 앱 글(stale-texts (가) — 지금 `SMALL_EDITOR_NOTE` 의
# 「탭이나 화면을 옮기면 사라집니다 …」 는 새 앱 거동(옮겨도 남음 — R8)과 반대로 읽혀 「새로고침하면
# 사라집니다」 로, 저장 자리 글은 그대로). 지금 앱 글은 그대로 둔다. 기존 보유대수 작은
# 편집표(`equipment_units`)도 이 글을 쓴다.
SMALL_EDITOR_APPLY_NOTE: Final = (
    "적용하지 않은 편집은 새로고침하면 사라집니다. 저장은 오른쪽 「저장 전 변경」 한 곳입니다."
)
RESTORED: Final = "방금 지운 행을 편집본에 되살렸습니다."
RESTORED_SKIPPED: Final = " 그 사이 같은 키가 다시 생긴 {count:,}행은 건너뛰었습니다."
NOTHING_CHOSEN: Final = (
    "선택한 행이 없습니다. 표의 ‘선택’ 칸을 켜거나 ‘모두 선택’을 누른 뒤 지우세요."
)
DELETED_HEAD: Final = "비가동 일정 {count:,}건을 편집본에서 지웠습니다"
DELETION_VALUE: Final = "비가동 일정 {count:,}건 지움"
BOTH_INPUTS: Final = (
    "붙여넣기와 CSV 파일이 함께 있습니다. 사용할 입력 하나만 남기고 다시 미리보세요."
)
NO_INPUT: Final = "Excel 표를 붙여넣거나 CSV 파일을 올린 뒤 미리보세요."
BAD_TARGET: Final = "등록할 표를 다시 선택하세요."
CSV_TOO_LARGE: Final = "CSV 파일은 {limit}MB 까지 올립니다."
BAD_CSV: Final = "올린 CSV 를 읽지 못했습니다 — 파일을 다시 고릅니다."
REVIEW_REFRESHED: Final = (
    "입력 또는 편집본이 바뀌어 미리보기를 갱신했습니다. 변경 내용을 확인한 뒤 다시 넣으세요."
)
IMPORTED: Final = (
    "붙여넣기로 {count:,}행을 편집본에 넣었습니다 — 「저장 전 변경」 에서 확인하고 리비전을 "
    "저장하세요"
)
IMPORTED_NOTHING: Final = "붙여넣기에 바뀌는 값이 없어 편집본은 그대로입니다"
IMPORTED_OVERLAY_TAIL: Final = " · 못 읽은 칸 {count:,}개에 적던 글은 버렸습니다"
SELECT_HELP: Final = "일괄 삭제할 행을 고릅니다. 필터를 걸어도 고를 수 있고, 저장되지 않습니다."
SELECT_MATCHING_HELP: Final = "「표 보기」 의 필터에 맞는 행을 모두 고릅니다."
# 적용 전 편집이 나온 표가 그 사이 바뀌었을 때(설비 마스터 표의 이름 바꿈 · 호기 지움 · 되돌리기 ·
# 넣기가 딸린 비가동 행을 바꿈) — 지금 앱은 그 표의 편집표를 버리고 편집본에서 다시 그린다
# (`apply_ops` 의 `frames_changed` — 「그 표의 편집표만 버린다」). 옛 줄로 갈아 끼우지 않는다.
STALE_TABLE: Final = (
    "비가동 일정 표가 그 사이 편집본에서 바뀌어(설비 마스터 표 고침 · 되돌리기 · 넣기) 적용하지 "
    "않았습니다 — 다시 읽은 표에서 고쳐 적용하세요."
)


class TableError(DraftError):
    """이 갈래 창구의 거절(상태 · 코드 · 화면 글) — 편집본 창구와 같은 봉투로 낸다."""


# 엑셀·CSV 미리보기 · 넣기에서 사용자가 고칠 수 있는 거절(입력 없음 · 둘 다 · 미리보기 거부
# 글) — 200 과 함께 `refused` 로 낸다(시나리오 관리 쓰기 창구 `_posting` 과 같은 꼴). 화면이 그
# 글을 알림창에 그리고 브라우저 콘솔에 「요청 실패」 가 남지 않는다 — 지금 팝업 거부는 콘솔에
# 아무것도 남기지 않는다. 꼴이 틀린 요청(표 이름 · CSV 바이트 · 너무 큼 · JSON 아님)과 등급 ·
# 편집본 거절은 그대로 4xx 다.
IMPORT_REFUSALS: Final = frozenset({"invalid", "no_input", "both_inputs"})


@dataclass
class _Lane:
    """편집본 번호 옆 자리 — 지금 세션 칸 `LAST_REMOVED_KEY`(방금 지운 행) · `PREVIEW_KEY`(미리본
    후보)."""

    removed: Frames | None = None
    review: ImportReview | None = None
    token: str = ""
    file_name: str | None = None
    lock: threading.Lock = field(default_factory=threading.Lock)


_LANES: dict[str, _Lane] = {}
_LANES_LOCK: Final = threading.Lock()
_WARM: dict[str, bool] = {"done": False}
# 처리기 안에서 들이는 무거운 모듈 — 첫 요청들이 여러 일꾼 스레드에서 같은 모듈을 처음 동시에 들이지
# 않게
# 가용설비 창구 잠금 안에서 한 번 모두 들인다(`available_equipment_view.warm_imports` 와 같은 까닭).
_LAZY_MODULES: Final = (
    "capa_simulation.components.equipment_import_dialog",
    "capa_simulation.components.equipment_master_tab",
    "capa_simulation.services.equipment_bulk_delete",
    "capa_simulation.services.equipment_csv",
)


def warm_imports() -> None:
    if _WARM["done"]:
        return
    from capa_simulation.api import available_equipment_view, space_editor

    available_equipment_view.warm_imports()
    with space_editor._IMPORT_LOCK:
        if _WARM["done"]:
            return
        for name in _LAZY_MODULES:
            importlib.import_module(name)
        _WARM["done"] = True


def lane(draft_id: str) -> _Lane:
    with _LANES_LOCK:
        found = _LANES.get(draft_id)
        if found is None:
            found = _LANES[draft_id] = _Lane()
        return found


def clear() -> None:
    with _LANES_LOCK:
        _LANES.clear()


# --------------------------------------------------------------------------- 표 단위 오류 · 다른 표
# 한 줄
def table_errors(frames: Frames) -> tuple[str, ...]:
    """표 단위로 저장을 막는 것 — 지금 `_frame_errors`(기존 보유대수 · 비가동 일정 정규화 · 예시 행)
    그대로. 편집본 창구 표 모양(`equipment_drafts.build_view`)이 「저장하기 전에 고칠 것」 끝 줄로
    싣는다."""
    from capa_simulation.components.equipment_data_workspace import _example_row_count
    from capa_simulation.components.equipment_master_tab import _baseline_errors, _downtime_errors
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN

    errors = [*_baseline_errors(frames[0])]
    names = tuple(frames[1][EQUIPMENT_ID_COLUMN].astype("string").str.strip().dropna().tolist())
    errors.extend(_downtime_errors(frames[2], names))
    examples = _example_row_count(frames)
    if examples:
        errors.append(
            f"기존 보유대수에 손대지 않은 예시 행 {examples:,}건 — 표 고르기 「기존 보유대수」 "
            "에서 지우거나 실제 값으로 고칩니다"
        )
    return tuple(errors)


def others_line(frames: Frames, saved: Frames, held: Any = None) -> str:
    """「저장 전 변경」 의 다른 것 한 줄 — 지금 `_others`: 두 표 바뀐 행 수와, 그 탭 설비 편집본
    (`held` — `api.space_draft`)의 층 배치 대기분(캔버스 · 도면 요소 · Main 설비명 위치 · 겹친
    순서)과 FAB 전체 배치 대기분(지금 한 버퍼 — 「… — 함께 저장됩니다」). `held` 가 없으면 두 표
    몫만."""
    from capa_simulation.components.equipment_master_tab import _changed_rows

    parts: list[str] = []
    baseline = _changed_rows(saved[0], frames[0])
    downtime = _changed_rows(saved[2], frames[2])
    if baseline:
        parts.append(f"기존 보유대수 {baseline:,}행")
    if downtime:
        parts.append(f"비가동 일정 {downtime:,}행 바뀜")
    if held is not None:
        from capa_simulation.components.equipment_data_workspace import floor_layout_words

        floor = floor_layout_words(held.canvases, held.marks, held.labels, held.stacks)
        if floor:
            parts.append(f"층 배치({floor})")
        if held.fab is not None:
            parts.append("S.PKG FAB 전체 배치")
    return " · ".join(parts) + " — 함께 저장됩니다" if parts else ""


# --------------------------------------------------------------------------- 등급
def _allowed(action: str) -> bool:
    from capa_simulation.auth import request_context

    return request_context.screen_allowed(action)


def _action_of(target: str) -> str:
    from capa_simulation.components.equipment_data_workspace import TABLE_ACTIONS

    return TABLE_ACTIONS[target]


def _require(action: str) -> None:
    """쓰기 창구 앞 등급 — 화면 등급 판정(`write_gate.screen_refusal` — 지금 `refuse_out_of_grade`):
    실제 등급도 모자라면 감사 한 줄과 그 동작 글, 「이 등급으로 보기」 로만 막혔으면 감사 없이 보는
    등급의 같은 글. 둘 다 403 이다. 이 창구들은 모두 화면의 누름이다."""
    from capa_simulation.api.write_gate import screen_refusal

    refused = screen_refusal(action)
    if refused is not None:
        raise TableError(403, *refused)


def _read_lock(target: str) -> str | None:
    """그 표를 고칠 수 없으면 그 까닭 한 줄(지금 `table_lock` — 기록 없는 판정)."""
    from capa_simulation.auth import grades, request_context

    action = _action_of(target)
    return None if request_context.screen_allowed(action) else grades.refusal_text(action)


# --------------------------------------------------------------------------- 표 꼴
def _text(value: object) -> str:
    """편집표 칸 글 — 날짜는 YYYY-MM-DD(지금 DateColumn 꼴), 빈 값은 빈 글."""
    import pandas as pd

    if value is None or value is pd.NA or value is pd.NaT:
        return ""
    if isinstance(value, float) and value != value:
        return ""
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _plain_frame(frame: pd.DataFrame) -> dict[str, Any]:
    """미리보기 표 · 편집표 줄을 글 칸 표로(`{columns, rows}`)."""
    return {
        "columns": [str(column) for column in frame.columns],
        "rows": [
            [_text(value) for value in row] for row in frame.itertuples(index=False, name=None)
        ],
    }


def _stale(item: EquipmentDraft) -> bool:
    """비가동 일정 표 전체가 시나리오 쪽이라 낡은 세션 · 합치지 않은 세션이면 통째로 잠근다(지금
    `stale`)."""
    basis = item.session.save_basis()
    return (basis is not None and basis.stale) or bool(item.session.unmerged)


def table_payload(item: EquipmentDraft) -> dict[str, Any]:
    """작은 편집표 한 벌(비가동 일정) — 지금 `render_small_editor` 의 비가동 갈래가 그리는 재료."""
    from capa_simulation.components.equipment_data_workspace import (
        DELETE_CONFIRM_HELP,
        small_editor_required_note,
    )
    from capa_simulation.services.equipment_bulk_delete import row_keys
    from capa_simulation.services.equipment_contract import DOWNTIME_COLUMNS, DOWNTIME_TYPES

    downtime = item.state.frames[2].reset_index(drop=True)
    present: Iterable[str] = (
        downtime["비가동유형"].dropna().astype(str) if "비가동유형" in downtime else []
    )
    types = sorted(set(DOWNTIME_TYPES) | set(present))

    def values(column: str) -> list[str]:
        if column not in downtime.columns:
            return []
        found = {str(value).strip() for value in downtime[column].dropna().astype(str)}
        return sorted(value for value in found if value)

    columns: list[dict[str, Any]] = []
    for name in DOWNTIME_COLUMNS:
        column: dict[str, Any] = {"name": name, "required": name in _REQUIRED}
        if name == "설비명":
            column["pinned"] = True
        if name == "비가동유형":
            column["kind"] = "choice"
            column["options"] = types
        elif name in DATE_COLUMNS:
            column["kind"] = "date"
        else:
            column["kind"] = "text"
        columns.append(column)
    rows = _display_rows(downtime)
    stale = _stale(item)
    return {
        "target": TARGET_DOWNTIME,
        "rev": item.rev,
        # 이 표의 판 — 보이는 줄의 지문이다. 편집본 판(`rev`)은 불러오기 · 다른 표 고침에도 올라
        # 견주지 않는다. 적용 · 삭제 · 되돌리기 앞 넣기가 돌려받아 견준다(`_check_version`).
        "version": _version_of(rows),
        "base": item.context.base,
        "columns": columns,
        "rows": rows,
        "keys": [list(key) for key in row_keys(downtime, TARGET_DOWNTIME)] if rows else [],
        "readOnly": _read_lock(TARGET_DOWNTIME),
        "stale": stale,
        "staleLock": item.context.stale_lock if stale else None,
        "deleteLock": item.context.delete_lock,
        # 표 막대 CSV 는 그 표를 고치는 등급부터(지금 grade_ui.toolbar_scope(TABLE_ACTIONS[비가동])
        # — 찾기 · 크게 보기는 남는다).
        "csv": _can_csv(),
        "filters": {"설비명": values("설비명"), "비가동유형": values("비가동유형")},
        "texts": {
            "applyHelp": f"{small_editor_required_note(TARGET_DOWNTIME)} {SMALL_EDITOR_APPLY_NOTE}",
            "deleteHelp": DELETE_CONFIRM_HELP,
            "selectHelp": SELECT_HELP,
            "matchingHelp": SELECT_MATCHING_HELP,
            "nothingChosen": NOTHING_CHOSEN,
            "deletionValue": DELETION_VALUE,
        },
    }


def _can_csv() -> bool:
    """비가동 일정 표 막대 CSV 를 세우나 — 지금 `toolbar_scope(TABLE_ACTIONS[DOWNTIME_TARGET])` 의
    화면 등급 판정."""
    from capa_simulation.auth import request_context
    from capa_simulation.components.equipment_data_workspace import TABLE_ACTIONS
    from capa_simulation.services.equipment_bulk_delete import DOWNTIME_TARGET

    return request_context.screen_allowed(TABLE_ACTIONS[DOWNTIME_TARGET])


def _display_rows(downtime: pd.DataFrame) -> list[list[Any]]:
    """작은 편집표가 그리는 줄(칸 글) — 표 재료와 판 지문이 같은 줄을 쓴다."""
    from capa_simulation.services.equipment_contract import DOWNTIME_COLUMNS

    return [
        [_text(value) for value in row]
        for row in downtime.loc[:, list(DOWNTIME_COLUMNS)].itertuples(index=False, name=None)
    ]


def _version_of(rows: Sequence[Sequence[Any]]) -> str:
    import hashlib

    raw = json.dumps(rows, ensure_ascii=False, default=str, separators=(",", ":"))
    return hashlib.sha1(raw.encode("utf-8"), usedforsecurity=False).hexdigest()[:16]


def table_version(item: EquipmentDraft) -> str:
    """편집본 비가동 일정 표의 판(보이는 줄 지문)."""
    return _version_of(_display_rows(item.state.frames[2].reset_index(drop=True)))


def _check_version(item: EquipmentDraft, body: Mapping[str, Any]) -> None:
    """적용 전 편집(`rows`)을 실은 요청은 그 줄이 나온 표 판(`version`)을 함께 싣는다 — 다르면
    (그 사이 설비 마스터 표 op 등이 딸린 비가동 행을 바꿈) 옛 줄로 갈아 끼우지 않고 409 로
    거절한다. 판이 없으면 대조할 수 없어 쓰지 않는다(지금 `SEEN_MISSING_MESSAGE`)."""
    from capa_simulation.components.write_guard import SEEN_MISSING_MESSAGE

    seen = body.get("version")
    if not isinstance(seen, str) or not seen:
        raise TableError(409, "seen_missing", SEEN_MISSING_MESSAGE)
    if seen != table_version(item):
        raise TableError(409, "stale_table", STALE_TABLE)


def _frame_from_rows(rows: Any, current: pd.DataFrame) -> tuple[pd.DataFrame, list[int | None]]:
    """받은 줄(`[{at, cells}]` 또는 칸 목록)을 지금 편집본 비가동 일정과 같은 칸 형의 표로. `at` 은
    그 줄이 나온 편집본 자리(새 줄은 None) — 되돌리기 자리 판정(`_undo_lines_up`)의 재료다."""
    import pandas as pd

    from capa_simulation.services.equipment_contract import DOWNTIME_COLUMNS

    if not isinstance(rows, list):
        raise TableError(422, "bad_rows", ROWS_REFUSAL.format(count=len(DOWNTIME_COLUMNS)))
    cells: list[list[str]] = []
    origins: list[int | None] = []
    for row in rows:
        values = row.get("cells") if isinstance(row, dict) else row
        at = row.get("at") if isinstance(row, dict) else None
        if not isinstance(values, list) or len(values) != len(DOWNTIME_COLUMNS):
            raise TableError(422, "bad_rows", ROWS_REFUSAL.format(count=len(DOWNTIME_COLUMNS)))
        cells.append(["" if value is None else str(value) for value in values])
        origins.append(at if isinstance(at, int) and not isinstance(at, bool) else None)
    data: dict[str, Any] = {}
    for position, column in enumerate(DOWNTIME_COLUMNS):
        texts = pd.Series([line[position] for line in cells], dtype="object")
        dtype = current[column].dtype if column in current.columns else None
        if column in DATE_COLUMNS:
            stripped = texts.astype(str).str.strip()
            parsed = pd.to_datetime(
                stripped.mask(stripped.eq(""), None), format="%Y-%m-%d", errors="coerce"
            )
            bad = stripped.ne("") & parsed.isna()
            if bad.any():
                examples = ", ".join(stripped.loc[bad].head(3).tolist())
                raise TableError(
                    422, "bad_date", DATE_REFUSAL.format(column=column, examples=examples)
                )
            dates = pd.Series(parsed, dtype="datetime64[ns]")
            if dtype is not None and pd.api.types.is_datetime64_dtype(dtype):
                dates = dates.astype(dtype)
            data[column] = dates.reset_index(drop=True)
        else:
            kept = texts.mask(texts.astype(str).str.strip().eq(""), None)
            try:
                if dtype is not None and not pd.api.types.is_datetime64_dtype(dtype):
                    kept = kept.astype(dtype)
                else:
                    kept = kept.astype("string")
            except (TypeError, ValueError):
                kept = kept.astype("string")
            data[column] = kept.reset_index(drop=True)
    frame = pd.DataFrame(data, columns=list(DOWNTIME_COLUMNS))
    extra = [column for column in current.columns if column not in frame.columns]
    for column in extra:
        frame[column] = pd.Series([pd.NA] * len(frame), dtype=current[column].dtype)
    return frame, origins


def _lines_up(
    item: EquipmentDraft, before: pd.DataFrame, after: pd.DataFrame, origins: Sequence[int | None]
) -> bool:
    """지금 `_undo_lines_up` — 표 단계의 역 patch(줄 자리 기준)가 편집을 넣은 표에도 맞는가."""
    from capa_simulation.components.equipment_data_workspace import same_frame_content

    steps = item.state.undo
    if not steps:
        return False
    if same_frame_content(before, after):
        return True
    if steps[-1].kind == "whole" or len(after) < len(before):
        return False
    return list(origins[: len(before)]) == list(range(len(before)))


def _pulls_unscheduled(item: EquipmentDraft, before: pd.DataFrame, after: pd.DataFrame) -> bool:
    """지금 `_pulls_unscheduled` — 비가동이 이 시나리오의 일정 없는 호기를 새로 가리키는가(관리자
    몫)."""
    from capa_simulation.components.equipment_data_workspace import _names_among

    snapshot = item.session.snapshot
    unscheduled = frozenset(snapshot.unscheduled_units) if snapshot is not None else frozenset()
    if not unscheduled:
        return False
    return bool(_names_among(after, unscheduled) - _names_among(before, unscheduled))


def _guard_frames(item: EquipmentDraft, frames: Frames) -> tuple[Frames, list[dict[str, Any]]]:
    """지금 `_grade_kept` — 화면 등급 밖 표의 변경을 걷는다. 비가동 일정만 고치는 등급(화면 등급)이
    일정 없는 호기에 비가동을 넣으면 비가동 일정 변경을 통째 걷는다. 걷은 것이 있으면 거절을 한 번
    알린다(`write_gate.screen_refusal` — 지금 `refuse_out_of_grade`): 걷고 남은 변경이 없으면 403
    으로 거절하고, 남은 변경이 있으면 그것을 넣으며 거절 알림 하나를 돌려준다.

    (걷은 편집본, 알림)을 돌려준다."""
    from capa_simulation.api.write_gate import screen_refusal
    from capa_simulation.components.equipment_data_workspace import (
        _POSITION_ACTIONS,
        same_frame_content,
    )

    current = item.state.frames
    allowed = tuple(_allowed(action) for action in _POSITION_ACTIONS)
    if all(allowed):
        return frames, []
    kept = list(frames)
    refused: str | None = None
    for position, ok in enumerate(allowed):
        if not ok and not same_frame_content(current[position], frames[position]):
            kept[position] = current[position]
            refused = refused or _POSITION_ACTIONS[position]
    if allowed[2] and not allowed[1] and _pulls_unscheduled(item, current[2], kept[2]):
        kept[2] = current[2]
        refused = refused or _action_of(TARGET_MASTER)
    guarded = (kept[0], kept[1], kept[2])
    if refused is None:
        return guarded, []
    code, text = screen_refusal(refused) or ("grade", _refusal_text_of(refused))
    if all(same_frame_content(old, new) for old, new in zip(current, guarded, strict=True)):
        raise TableError(403, code, text)
    return guarded, [_notice("error", text)]


def _refusal_text_of(action: str) -> str:
    from capa_simulation.auth import grades

    return grades.refusal_text(action)


def _rebuild(
    item: EquipmentDraft, frames: Frames, *, undo: tuple[Any, ...] | None = None, **changes: Any
) -> None:
    """편집본을 바꾸고 표 모양을 다시 짓는다(rev 하나 오름) — 「오늘」 은 이 요청의 업무 오늘."""
    from capa_simulation.api.equipment_drafts import follow_today, rebuild_view

    follow_today(item)
    state = replace(item.state, frames=frames, **changes)
    if undo is not None:
        state = replace(state, undo=undo)
    item.state = state
    rebuild_view(item)
    item.rev += 1


def _notice(kind: str, text: str) -> dict[str, Any]:
    from capa_simulation.api.write_gate import notice

    return notice(kind, text)


def _apply_rows(
    item: EquipmentDraft, body: Mapping[str, Any], *, keep_undo: bool = False
) -> tuple[bool, list[dict[str, Any]]]:
    """「편집본에 적용」 — 지금 `_remember_edits`(비가동 일정 표). (바뀌었나, 알림). 부르는 쪽이
    item.lock 을 든다."""
    from capa_simulation.components.equipment_data_workspace import same_frame_content

    _check_version(item, body)
    current = item.state.frames
    before = current[2].reset_index(drop=True)
    after, origins = _frame_from_rows(body.get("rows"), before)
    if same_frame_content(before, after):
        return False, []
    if _stale(item):
        raise TableError(
            409,
            "stale",
            item.context.stale_lock or "낡은 세션에서는 비가동 일정을 고칠 수 없습니다.",
        )
    keep = keep_undo and _lines_up(item, before, after, origins)
    guarded, notices = _guard_frames(item, (current[0], current[1], after))
    if same_frame_content(before, guarded[2].reset_index(drop=True)):
        return False, notices
    undo = item.state.undo
    if not keep and undo:
        notices.append(_notice("info", UNDO_CLEARED))
        undo = ()
    _rebuild(item, guarded, undo=undo)
    return True, notices


def _side(item: EquipmentDraft) -> dict[str, Any]:
    """오른쪽 칸 · 머리 수(편집본 창구 `full_payload` 의 같은 몫)."""
    from capa_simulation.api.equipment_drafts import _summary
    from capa_simulation.services.equipment_grid import changes_data

    return {
        "rev": item.rev,
        "base": item.context.base,
        "summary": _summary(item),
        "changes": changes_data(item.view),
    }


# --------------------------------------------------------------------------- 작은 편집표 · 일괄
# 삭제 · 되돌리기
def read_table(item: EquipmentDraft) -> dict[str, Any]:
    from capa_simulation.api.equipment_drafts import follow_today

    with item.lock:
        # 남의 저장으로 낡은 세션이 됐으면 잠금(일정 잠김 · 지우기 잠금)을 이 요청의 세션으로.
        follow_today(item)
        return {"table": table_payload(item), **_side(item)}


def put_table(item: EquipmentDraft, body: Mapping[str, Any]) -> dict[str, Any]:
    from capa_simulation.api.equipment_drafts import (
        SMALL_EDITOR_REOPENED,
        reopen_after_others_save,
    )

    _require(_action_of(TARGET_DOWNTIME))
    with item.lock:
        # 남의 저장 뒤 첫 「편집본에 적용」 은 넣지 않고 다시 연 편집본 + 지금 거절 글(others-save
        # (나)).
        reopened = reopen_after_others_save(item, refusal=SMALL_EDITOR_REOPENED)
        if reopened is not None:
            return reopened
        changed, notices = _apply_rows(item, body)
        return {"changed": changed, "notices": notices, "table": table_payload(item), **_side(item)}


def delete_rows(item: EquipmentDraft, body: Mapping[str, Any]) -> dict[str, Any]:
    """「삭제 확정」 — 적용 전 편집을 먼저 넣고(지금 제출 차례) 고른 키의 행을
    뺀다(`_apply_bulk_actions`)."""
    from capa_simulation.api.equipment_drafts import (
        SMALL_EDITOR_REOPENED,
        reopen_after_others_save,
    )
    from capa_simulation.components.equipment_data_workspace import DELETE_CONFIRM_HELP
    from capa_simulation.services.equipment_bulk_delete import apply_deletion, plan_deletion

    _require(_action_of(TARGET_DOWNTIME))
    keys_raw = body.get("keys")
    if not isinstance(keys_raw, list):
        raise TableError(422, "bad_keys", NOTHING_CHOSEN)
    keys = [
        tuple(str(part) for part in key)
        for key in keys_raw
        if isinstance(key, list) and len(key) == 3
    ]
    with item.lock:
        # 남의 저장 뒤 첫 「삭제 확정」 은 적용 전 편집 · 삭제 모두 넣지 않고 다시 연 편집본 + 지금
        # 거절 글(others-save (나) — 지금 삭제 확정은 작은 편집표 제출과 같은 submit 이라 같은 거절,
        # 리드 L21 D3).
        reopened = reopen_after_others_save(item, refusal=SMALL_EDITOR_REOPENED)
        if reopened is not None:
            return reopened
        if item.context.delete_lock:
            raise TableError(409, "delete_lock", item.context.delete_lock)
        notices: list[dict[str, Any]] = []
        if "rows" in body:
            _changed, notices = _apply_rows(item, body)
        plan = plan_deletion(item.state.frames, TARGET_DOWNTIME, keys)
        if not plan.target_count:
            notices.append(_notice("info", NOTHING_CHOSEN))
            return {"deleted": 0, "notices": notices, "table": table_payload(item), **_side(item)}
        guarded, refusals = _guard_frames(item, apply_deletion(item.state.frames, plan))
        notices.extend(refusals)
        undo = item.state.undo
        if undo:
            notices.append(_notice("info", UNDO_CLEARED))
        _rebuild(item, guarded, undo=())
        lane(item.handle.draft_id).removed = plan.removed
        samples = ", ".join(plan.sample_keys())
        more = " 외" if plan.target_count > len(plan.sample_keys()) else ""
        head = DELETED_HEAD.format(count=plan.target_count)
        notices.append(_notice("info", f"{head}. 대상: {samples}{more}. {DELETE_CONFIRM_HELP}"))
        return {
            "deleted": plan.target_count,
            "notices": notices,
            "table": table_payload(item),
            **_side(item),
        }


def undo(item: EquipmentDraft, body: Mapping[str, Any]) -> dict[str, Any]:
    """「한 단계 되돌리기」 — 지금 `_undo_step`. 응답은 편집본 op 창구와 같은 꼴(바뀐 줄만) + 비가동
    표 다시 읽기 표지."""
    from capa_simulation.api import equipment_drafts
    from capa_simulation.api.equipment_loader import loader_payload
    from capa_simulation.services.equipment_bulk_delete import restore_rows
    from capa_simulation.services.equipment_grid import changes_data, undo_step_tables

    base = str(body.get("base") or item.context.base)
    has_rows = "rows" in body
    held = lane(item.handle.draft_id)
    with item.lock:
        # 남의 저장 뒤 첫 「한 단계 되돌리기」 도 칸 고침처럼 얹지 않고 다시 연 편집본
        # 답(others-save (나) — 적용 전 편집도 넣지 않는다).
        reopened = equipment_drafts.reopen_after_others_save(item)
        if reopened is not None:
            return reopened
        before = equipment_drafts._rows_by_id(item.view, item.state.loaded)
        notices: list[dict[str, Any]] = []
        steps = item.state.undo
        removed = held.removed
        if not steps and removed is not None:
            # 표 단계가 없으면 그 아래 일괄 삭제를 되살린다 — 적용 전 편집이 있으면 먼저 넣는다.
            if has_rows and not removed[2].empty:
                _require(_action_of(TARGET_DOWNTIME))
                _changed, notices = _apply_rows(item, body)
            restored, skipped = restore_rows(item.state.frames, removed)
            guarded, refusals = _guard_frames(item, restored)
            notices = [*notices, *refusals]
            held.removed = None
            _rebuild(item, guarded)
            message = RESTORED + (RESTORED_SKIPPED.format(count=skipped) if skipped else "")
            after = equipment_drafts._rows_by_id(item.view, item.state.loaded)
            return {
                **_ops_reply(item, before, after),
                "toast": message,
                # 지금 `_restore_removed` 는 안내(info) 알림이다 — 「되돌림: …」(성공)과 다른 꼴.
                "toastKind": "info",
                "notices": notices,
                "tableChanged": True,
                "changes": changes_data(item.view),
                "loader": loader_payload(item),
            }
        touches = bool(steps) and undo_step_tables(steps[-1])[2]
        applied = False
        if has_rows and touches:
            # 맨 위 표 단계가 비가동 일정을 바꾼다 — 적용 전 편집을 먼저 넣고(줄 자리가 그대로면
            # 되돌리기를
            # 지킨다) 되돌린다(지금 `defer_grid_undo`).
            _require(_action_of(TARGET_DOWNTIME))
            applied, notices = _apply_rows(item, body, keep_undo=True)
    reply = equipment_drafts.apply(item, [{"op": "undo", "base": base}])
    with item.lock:
        after = equipment_drafts._rows_by_id(item.view, item.state.loaded)
        merged = _ops_reply(item, before, after)
    reply.update({key: merged[key] for key in ("rows", "gone", "order")})
    reply["notices"] = notices
    reply["tableChanged"] = applied or touches
    return reply


def _ops_reply(
    item: EquipmentDraft, before: Mapping[str, Any], after: Mapping[str, Any]
) -> dict[str, Any]:
    from capa_simulation.api.equipment_drafts import _summary

    return {
        "rev": item.rev,
        "base": item.context.base,
        "rows": [row for row_id, row in after.items() if before.get(row_id) != row],
        "gone": [row_id for row_id in before if row_id not in after],
        "order": list(after),
        "moved": {},
        "inserted": [],
        "added": [],
        "toast": None,
        "dropped": 0,
        "refused": 0,
        "summary": _summary(item),
    }


# --------------------------------------------------------------------------- 엑셀·CSV로 한꺼번에
@dataclass(frozen=True)
class _ImportInput:
    target: str
    content: str | bytes
    file_name: str | None
    paste_layout: bool


def _import_input(body: Mapping[str, Any]) -> _ImportInput:
    from capa_simulation.components.equipment_data_workspace import CSV_UPLOAD_LIMIT_MB

    target = str(body.get("target") or "")
    if target not in TARGETS:
        raise TableError(422, "bad_target", BAD_TARGET)
    text = body.get("text")
    text = text if isinstance(text, str) else ""
    encoded = body.get("csv")
    raw: bytes | None = None
    if isinstance(encoded, str) and encoded:
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as error:
            raise TableError(422, "bad_csv", BAD_CSV) from error
        if len(raw) > CSV_UPLOAD_LIMIT_MB * 1024 * 1024:
            raise TableError(413, "too_large", CSV_TOO_LARGE.format(limit=CSV_UPLOAD_LIMIT_MB))
    if text.strip() and raw is not None:
        raise TableError(422, "both_inputs", BOTH_INPUTS)
    content: str | bytes = raw if raw is not None else text
    if not content.strip():
        raise TableError(422, "no_input", NO_INPUT)
    file_name = body.get("file_name") if raw is not None else None
    return _ImportInput(
        target=target,
        content=content,
        file_name=str(file_name) if isinstance(file_name, str) and file_name else None,
        paste_layout=body.get("paste_layout") is True,
    )


def _input_digest(content: str | bytes) -> str:
    """넣기 대조에 쓰는 입력 지문 — 길(붙여넣은 글 · 올린 파일)을 앞에 붙여 같은 글의 CSV 와
    붙여넣기를 가른다(읽는 길이 달라 같은 후보가 아니다)."""
    if isinstance(content, bytes):
        return "csv:" + hashlib.sha256(content).hexdigest()
    return "text:" + hashlib.sha256(content.encode("utf-8", "surrogatepass")).hexdigest()


def _held_review(review: ImportReview) -> ImportReview:
    """편집본 곁에 둘 미리본 후보 — 원문 자리에 지문만 남긴다. 원문을 들 까닭이 넣기 대조
    (`ImportReview.matches`)뿐이라 지문으로 족하다. 원문을 들면 CSV 바이트(최대
    `CSV_UPLOAD_LIMIT_MB`)가 넣거나 다시 미리보거나 탭 편집본이 버려질 때까지 서버 메모리에
    남는다."""
    return replace(review, payload=_input_digest(review.payload))


def _layout_mode(item: EquipmentDraft) -> str:
    """그 요청의 배치 칸 판정(지금 팝업 `context.layout_mode` — `space_edit_mode(session,
    stamped_role=live_layout_role())`) — 세션 · 살아 있는 찍힌 역할로 맞춘 뒤의 것."""
    from capa_simulation.api.equipment_drafts import follow_today

    follow_today(item)
    return str(item.layout.layout)


def _review(item: EquipmentDraft, given: _ImportInput) -> ImportReview:
    """지금 팝업 `_review` — 미리보기 · 낡은 세션 · 배치 잠금 · 가정 묶음 거절 · CSV 시나리오
    주의."""
    from capa_simulation.components.equipment_data_workspace import (
        _csv_scenario_mismatch,
        assumption_group_paste_refusal,
        build_import_review,
        layout_paste_refusal,
        stale_paste_refusal,
    )

    state = item.state
    frames = state.frames
    mode = _layout_mode(item)
    basis = item.session.save_basis()
    review = build_import_review(
        given.target,
        given.content,
        frames,
        floor_canvases=item.floor_canvases,
        drop_examples=False,
        layout_role=None if mode == "locked" else mode,
        paste_layout=given.paste_layout,
        official_places=item.context.official_places,
    )
    if basis is not None and basis.stale:
        refusal = stale_paste_refusal(review, frames, basis)
        if refusal is not None:
            raise ValueError(refusal)
    if mode == "locked":
        refusal = layout_paste_refusal(
            review,
            saved=state.saved[1],
            renames=state.renames.units,
            reason=item.context.layout_lock,
        )
        if refusal is not None:
            raise ValueError(refusal)
    elif mode == "overlay":
        refusal = assumption_group_paste_refusal(
            review,
            saved=state.saved[1],
            renames=state.renames.units,
            official_places=item.context.official_places,
        )
        if refusal is not None:
            raise ValueError(refusal)
    mismatch = _csv_scenario_mismatch(given.file_name, basis.scenario_name if basis else None)
    return replace(
        review,
        cautions=(*review.cautions, *((mismatch,) if mismatch is not None else ())),
        layout_pasted=given.paste_layout or mode != "overlay",
    )


def _master_has_errors(item: EquipmentDraft) -> bool:
    """지금 `_master_has_errors` — 미리보기 거부 글에 「먼저 고칩니다」 를 덧붙일지(저장과 같은
    오늘)."""
    from capa_simulation.api.equipment_drafts import follow_today
    from capa_simulation.services.equipment_validation import equipment_master_issues

    follow_today(item)
    try:
        issues = equipment_master_issues(
            item.state.frames[1], floor_canvases=item.floor_canvases, today=item.today
        )
    except ValueError:
        return True
    return any(issue.blocking for issue in issues)


def _refusal_text(item: EquipmentDraft, error: BaseException) -> str:
    """미리보기 거부 글 — 지금 팝업 거부 글(`bootstrap_error_message` · 잠긴 붙여넣기 거절 글은
    마크다운 자리 글이라 이름 · 까닭의 구두점을 역빗금으로 막았다)을 알림창이 그대로 그리는 맨 글로
    (`space_draft.plain_text` — 막은 역빗금만 걷는다)."""
    from capa_simulation.api.space_draft import plain_text
    from capa_simulation.components.equipment_import_dialog import FIX_FIRST_HINT
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.services.equipment_csv import EquipmentNamesError

    message = (
        error.text(lambda name: name)
        if isinstance(error, EquipmentNamesError)
        else bootstrap_error_message(error)
    )
    if _master_has_errors(item):
        message = f"{message}\n\n{FIX_FIRST_HINT}"
    return plain_text(message)


def _review_payload(review: ImportReview, token: str) -> dict[str, Any]:
    """미리보기 한 벌 — 지금 `_render_review`(머리 줄 · 수 셋 · 바뀔 행 표)와
    `_queue_review_alerts`(알림 · 주의)."""
    from capa_simulation.components.equipment_data_workspace import paste_split_summary
    from capa_simulation.services.equipment_csv import import_preview_changed_rows

    changed = import_preview_changed_rows(review.changes)
    count = int(changed.sum())
    new_rows = (
        int(review.changes["Import구분"].eq("신규").sum()) if "Import구분" in review.changes else 0
    )
    unchanged = len(review.changes) - count
    head = (
        f"{review.target} · 바뀔 행 {count:,}행"
        if count
        else f"{review.target} · 바뀌는 값 없음 · 바뀔 행 0행"
    )
    notes = [*review.notices]
    notes.append(
        f"넣은 뒤 편집본: 기존 보유대수 {len(review.candidate[0]):,}행 · "
        f"호기 {len(review.candidate[1]):,}행 · 비가동 {len(review.candidate[2]):,}행"
    )
    notices = [_notice("info", " ".join(notes))]
    if review.cautions:
        notices.append(_notice("warning", " ".join(review.cautions)))
    metrics = [
        {"label": "신규", "value": f"{new_rows:,}건"},
        {"label": "기존 대체", "value": f"{count - new_rows:,}건"},
    ]
    if unchanged:
        metrics.append({"label": "변경 없음", "value": f"{unchanged:,}건"})
    return {
        "token": token,
        "target": review.target,
        "head": head,
        "split": paste_split_summary(review.source, review.candidate),
        "metrics": metrics,
        "changes": _plain_frame(review.changes),
        "notices": notices,
    }


def _refusable(
    work: Callable[[EquipmentDraft, Mapping[str, Any]], dict[str, Any]],
) -> Callable[[EquipmentDraft, Mapping[str, Any]], dict[str, Any]]:
    """미리보기 · 넣기의 사용자가 고칠 수 있는 거절(`IMPORT_REFUSALS`)을 200 + `refused` 로 바꾼다
    (넣지 않았다 — `applied` 거짓)."""

    def run(item: EquipmentDraft, body: Mapping[str, Any]) -> dict[str, Any]:
        try:
            return work(item, body)
        except TableError as error:
            if error.code not in IMPORT_REFUSALS:
                raise
            return {
                "applied": False,
                "refused": {"code": error.code, "message": error.message, "status": error.status},
            }

    run.__name__ = work.__name__
    return run


def preview(item: EquipmentDraft, body: Mapping[str, Any]) -> dict[str, Any]:
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS

    given = _import_input(body)
    _require(_action_of(given.target))
    held = lane(item.handle.draft_id)
    with item.lock:
        try:
            review = _review(item, given)
        except BOOTSTRAP_ERRORS as error:
            held.review = None
            raise TableError(422, "invalid", _refusal_text(item, error)) from error
        token = uuid.uuid4().hex
        held.review, held.token, held.file_name = _held_review(review), token, given.file_name
        return {"applied": False, "review": _review_payload(review, token)}


def apply_import(item: EquipmentDraft, body: Mapping[str, Any]) -> dict[str, Any]:
    """「편집본에 넣기」 — 미리본 후보가 입력 · 표 · 편집본 그대로면 넣고, 아니면 미리보기를 새로
    짓는다(지금 차례)."""
    from capa_simulation.api.equipment_drafts import full_payload, reopen_after_others_save
    from capa_simulation.components.equipment_data_workspace import same_frame_content
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.services.equipment_csv import import_preview_changed_rows
    from capa_simulation.services.equipment_grid import grid_index, load_ids, whole_step

    given = _import_input(body)
    _require(_action_of(given.target))
    held = lane(item.handle.draft_id)
    with item.lock:
        # 남의 저장 뒤 첫 「편집본에 넣기」 는 넣지 않고 다시 연 편집본 + 지금 「미리보기를
        # 갱신했습니다」 글(others-save (나) — 지금 앱은 다시 세운 편집본으로 미리보기를 새로
        # 짓고 그 글을 낸다. 새 편집본 위 미리보기는 화면이 같은 입력으로 다시 부른다, L21 D3).
        reopened = reopen_after_others_save(item, refusal=REVIEW_REFRESHED)
        if reopened is not None:
            held.review, held.token = None, ""
            return reopened
        state = item.state
        frames = state.frames
        review = held.review
        layout_pasted = given.paste_layout or _layout_mode(item) != "overlay"
        if (
            review is None
            or body.get("token") != held.token
            or not review.matches(
                given.target, _input_digest(given.content), frames, layout_pasted=layout_pasted
            )
        ):
            try:
                fresh = _review(item, given)
            except BOOTSTRAP_ERRORS as error:
                held.review = None
                raise TableError(422, "invalid", _refusal_text(item, error)) from error
            token = uuid.uuid4().hex
            held.review, held.token, held.file_name = _held_review(fresh), token, given.file_name
            payload = _review_payload(fresh, token)
            payload["notices"].append(_notice("info", REVIEW_REFRESHED))
            return {"applied": False, "review": payload}
        guarded, refusals = _guard_frames(item, review.candidate)
        overlay = len(state.overlay)
        mode = _layout_mode(item)
        if not overlay and all(
            same_frame_content(old, new) for old, new in zip(frames, guarded, strict=True)
        ):
            # 바뀌는 것이 없으면 되돌릴 것도 없다 — 앞 단계를 빈 단계로 갈아 끼우면 앞서 넣은
            # 것을 되돌릴 수 없다.
            _rebuild(item, frames)
        else:
            before = set(grid_index(frames[1], state.saved[1], state.renames.units).ids)
            after = grid_index(guarded[1], state.saved[1], state.renames.units)
            fresh_ids = [row_id for row_id in after.ids if row_id not in before]
            _rebuild(
                item,
                guarded,
                undo=(whole_step("엑셀·CSV 넣기", state),),
                overlay={},
                loaded=load_ids(state.loaded, fresh_ids).loaded,
            )
        _stamp_imported(item, mode)
        held.review, held.token = None, ""
        count = int(import_preview_changed_rows(review.changes).sum())
        text = IMPORTED.format(count=count) if count else IMPORTED_NOTHING
        if overlay:
            text += IMPORTED_OVERLAY_TAIL.format(count=overlay)
        payload = full_payload(item)
        return {
            "applied": True,
            "message": text,
            "notices": [*refusals, _notice("success" if count else "info", text)],
            "draft": payload,
        }


def _stamp_imported(item: EquipmentDraft, mode: str) -> None:
    """넣은 편집본에 배치 편집(있던 호기 배치 칸 · 새 호기 자리)이 있으면 넣을 때의 역할을 찍는다
    (지금 `apply_import_review` 의 `stamp_layout_role(layout_mode)` — 넣고 나중에 저장하므로 그 사이
    역할이 바뀌면 저장소가 대조해 막고 Space · 설비 마스터가 잠근다). 잠긴 회차는 미리보기가 배치를
    바꾸는 붙여넣기를 막아 찍을 것이 없다. 이미 찍혀 있으면 그대로. 부르는 쪽이 item.lock 을
    든다."""
    from capa_simulation.api import space_draft
    from capa_simulation.api.equipment_drafts import follow_layout, rebuild_view

    held = item.buffer()
    if mode == "locked" or held.role is not None or not space_draft.has_layout_edits(held):
        return
    held.role = mode
    if follow_layout(item):
        rebuild_view(item)


# --------------------------------------------------------------------------- 양식 · 현재 데이터
_TEMPLATE_FILES: Final = {
    TARGET_MASTER: ("equipment_master_template.csv", "설비 마스터 양식", "equipment_csv_template"),
    TARGET_BASELINE: (
        "equipment_baseline_template.csv",
        "기존 보유대수 양식",
        "baseline_csv_template",
    ),
    TARGET_DOWNTIME: (
        "equipment_downtime_template.csv",
        "비가동 일정 양식",
        "downtime_csv_template",
    ),
}
_CURRENT_SLUGS: Final = {
    TARGET_MASTER: "equipment_master",
    TARGET_BASELINE: "equipment_baseline",
    TARGET_DOWNTIME: "equipment_downtime",
}
# 지문 덩이 이름 꼬리(`available_equipment_status/<꼬리>`).
_BLOCK_TAILS: Final = {
    TARGET_MASTER: "master",
    TARGET_BASELINE: "baseline",
    TARGET_DOWNTIME: "downtime",
}


def template_bytes(target: str) -> tuple[bytes, str]:
    from capa_simulation.services import equipment_csv

    file_name, _label, builder = _TEMPLATE_FILES[target]
    build: Callable[[], bytes] = getattr(equipment_csv, builder)
    return build(), file_name


def _basis_words(snapshot: Any, scenario_name: str | None) -> str:
    """지금 `_saved_basis_words` 의 같은 말(마크다운 막기 없이 — 새 화면은 글로 그린다)."""
    schedule = snapshot.schedule
    head = f"저장본 r{schedule.revision_no}" if schedule is not None else "저장본 일정 없음"
    name = f" · 「{scenario_name}」" if scenario_name else ""
    return f"{head}{name} · 공통 대장 r{snapshot.revision.revision_no}"


def _files_meta(today: date) -> dict[str, Any]:
    """응답 공통 머리(서버가 본 업무 오늘 · 연 DB 정체 — 지문 도구가 견줄 날 · 원본을 맞춘다)."""
    from capa_simulation.api.app import served_meta

    return {**served_meta(), "today": today.isoformat(), "period": None, "revision": None}


def files_payload(
    database: str, session: Any, frames: Frames | None, today: date
) -> dict[str, Any]:
    """메뉴 「엑셀·CSV」 한 벌 — 양식 셋 · 현재 데이터 셋(바이트 · 파일 이름 · 이름표)과 캡션. 지금
    `_render_data_menu` · `_render_current_data_downloads` 와 같은 바이트 · 이름 · 등급 갈림."""
    from capa_simulation.components.equipment_data_workspace import current_data_file_name
    from capa_simulation.components.equipment_import_dialog import IMPORT_DIALOG_TITLE
    from capa_simulation.components.equipment_master_tab import DATA_MENU_LABEL, DOWNLOAD_NOTE
    from capa_simulation.persistence.equipment_cache import load_equipment_csv_payloads
    from capa_simulation.services.equipment_csv import (
        baseline_csv_bytes,
        downtime_csv_bytes,
        equipment_csv_bytes,
    )

    snapshot = session.snapshot
    basis = session.save_basis()
    scenario_name = basis.scenario_name if basis is not None else None
    if snapshot is not None:
        saved: Frames = (snapshot.baseline, snapshot.equipment, snapshot.downtime)
    else:
        from capa_simulation.services.equipment_contract import (
            empty_downtime_schedule,
            empty_equipment_baseline,
            empty_equipment_master,
        )

        saved = (empty_equipment_baseline(), empty_equipment_master(), empty_downtime_schedule())
    buffer: Frames = frames if frames is not None else saved
    visible = _allowed(_action_of(TARGET_DOWNTIME))
    editable = [target for target in TARGETS if _allowed(_action_of(target))]
    exported = set(TARGETS) if _allowed("equipment.export") else {TARGET_DOWNTIME}
    order = (
        (TARGET_MASTER, 1, equipment_csv_bytes),
        (TARGET_BASELINE, 0, baseline_csv_bytes),
        (TARGET_DOWNTIME, 2, downtime_csv_bytes),
    )
    stored_bytes: tuple[bytes, bytes, bytes] | None = None
    stored: tuple[Any, Any, Any] | None = None
    if snapshot is not None:
        stored = (snapshot.equipment, snapshot.baseline, snapshot.downtime)
        stored_bytes = load_equipment_csv_payloads(
            database,
            snapshot.revision.revision_id,
            snapshot.schedule.schedule_revision_id if snapshot.schedule is not None else None,
        )
    found: list[tuple[str, bytes, bool, int]] = []
    for slot, (target, position, serializer) in enumerate(order):
        frame = buffer[position]

        def table_bytes(
            table: Any, slot: int = slot, serializer: Callable[[Any], bytes] = serializer
        ) -> bytes:
            if stored is not None and stored_bytes is not None and table.equals(stored[slot]):
                return stored_bytes[slot]
            return serializer(table)

        payload = table_bytes(frame)
        found.append((target, payload, payload != table_bytes(saved[position]), len(frame)))
    edited = any(differs for _target, _payload, differs, _rows in found)
    basis_words = _basis_words(snapshot, scenario_name) if snapshot is not None else "저장본 없음"
    state = "저장하지 않은 변경 포함" if edited else "저장본과 같음"
    blocks: dict[str, Any] = {}
    items: list[dict[str, Any]] = []
    for target in TARGETS:
        if target not in editable or not visible:
            continue
        data, file_name = template_bytes(target)
        name = f"available_equipment_status/{_BLOCK_TAILS[target]}.template_csv"
        blocks[name] = {"file_name": file_name, "base64": base64.b64encode(data).decode("ascii")}
        items.append(
            {
                "kind": "template",
                "target": target,
                "label": _TEMPLATE_FILES[target][1],
                "block": name,
                "file_name": file_name,
            }
        )
    for target, payload, _differs, rows in found:
        if target not in exported or not visible:
            continue
        file_name = current_data_file_name(
            _CURRENT_SLUGS[target],
            latest_snapshot=snapshot,
            edited=edited,
            today=today,
            scenario_name=scenario_name,
        )
        name = f"available_equipment_status/{_BLOCK_TAILS[target]}.current_csv"
        blocks[name] = {"file_name": file_name, "base64": base64.b64encode(payload).decode("ascii")}
        items.append(
            {
                "kind": "current",
                "target": target,
                "label": f"{target} 현재 데이터 · {rows:,}행",
                "block": name,
                "file_name": file_name,
            }
        )
    return {
        "blocks": blocks,
        "meta": _files_meta(today),
        "menu": {
            "visible": visible,
            "label": DATA_MENU_LABEL,
            "importLabel": IMPORT_DIALOG_TITLE,
            "targets": editable if visible else [],
            "caption": f"현재 데이터 · {basis_words} · {state}",
            "captionHelp": f"{DOWNLOAD_NOTE} 고치지 않고 그대로 붙여넣어도 통과합니다.",
            "items": items,
        },
    }


def import_texts() -> dict[str, Any]:
    """팝업 글(지금 `equipment_import_dialog` 상수) — 연 회차 알림 · 잠근 단추 풍선 · 배치 칸
    체크."""
    from capa_simulation.api.react_words import CSV_TEMPLATE_LABEL
    from capa_simulation.components.equipment_data_workspace import (
        CSV_UPLOAD_LIMIT_MB,
        PASTE_LAYOUT_HELP,
        PASTE_LAYOUT_LABEL,
    )
    from capa_simulation.components.equipment_import_dialog import (
        IMPORT_APPLY_LABEL,
        IMPORT_DIALOG_TITLE,
        IMPORT_LOCKED_HELP,
        IMPORT_OPENING,
    )

    return {
        "title": IMPORT_DIALOG_TITLE,
        "opening": IMPORT_OPENING,
        "applyLabel": IMPORT_APPLY_LABEL,
        "lockedHelp": IMPORT_LOCKED_HELP,
        "layoutLabel": PASTE_LAYOUT_LABEL,
        "layoutHelp": PASTE_LAYOUT_HELP,
        "csvLimitMb": CSV_UPLOAD_LIMIT_MB,
        "templateLabel": CSV_TEMPLATE_LABEL,
    }


def import_context(item: EquipmentDraft) -> dict[str, Any]:
    """팝업을 여는 재료 — 등록할 표(화면 등급으로 고치는 표만) · 「배치 칸도 붙여넣기」 가 서나(가정
    세션)."""
    from capa_simulation.api.write_gate import notice
    from capa_simulation.components.equipment_import_dialog import IMPORT_OPENING
    from capa_simulation.components.paste_form import PASTE_OPENING_ALERT

    with item.lock:
        targets = [target for target in TARGETS if _allowed(_action_of(target))]
        return {
            "targets": targets,
            "layout": _layout_mode(item) == "overlay",
            "texts": import_texts(),
            # 창을 연 회차에 한 번 — 맞대는 열 · 넣는 차례 · 저장 때(지금 `announce_on_open`, PA-01
            # 경고).
            "opening": notice("warning", IMPORT_OPENING, code=PASTE_OPENING_ALERT),
        }


# --------------------------------------------------------------------------- 창구
def _reply(data: Any, status: int = 200) -> JSONResponse:
    from capa_simulation.api.app import envelope

    return envelope(data, status=status)


def _refuse(error: DraftError) -> JSONResponse:
    from capa_simulation.api.app import refusal

    return refusal(error.status, error.code, error.message)


async def _body(request: Request, limit: int) -> dict[str, Any]:
    raw = await request.body()
    if len(raw) > limit:
        raise TableError(413, "too_large", "보낸 글이 너무 큽니다.")
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except ValueError as error:
        raise TableError(422, "bad_json", "본문이 JSON 이 아닙니다.") from error
    if not isinstance(value, dict):
        raise TableError(422, "bad_json", "본문이 JSON 객체가 아닙니다.")
    return value


def _import_limit() -> int:
    from capa_simulation.components.equipment_data_workspace import CSV_UPLOAD_LIMIT_MB

    # base64 는 4/3 배 — 붙여넣기 글 · 다른 칸 몫을 조금 더 둔다.
    return CSV_UPLOAD_LIMIT_MB * 1024 * 1024 * 4 // 3 + 1_000_000


def _found(request: Request) -> EquipmentDraft:
    from capa_simulation.api import equipment_drafts

    user, _tab = equipment_drafts._who()
    return equipment_drafts.BOOK.get(str(request.path_params["draft_id"]), user)


def _route(
    work: Callable[..., dict[str, Any]],
    *,
    body: bool = True,
    limit: int | Callable[[], int] = TABLE_BODY_LIMIT,
) -> Callable[[Request], Any]:
    """표 번호 창구 — 옛 번호 요청(편집본이 다른 저장본에서 다시 섬)은 쓰기든 읽기(비가동 표 ·
    가져오기 재료)든 거절 아닌 답(200 `draftMoved` — `equipment_drafts.answer_refusal`, 화면의 부름
    `send` 가 받아 다시 연다 — ES6 (가), 지금 앱은 오류 줄 · 콘솔 409 가 없다)."""
    from capa_simulation.api.equipment_drafts import answer_refusal

    async def handler(request: Request) -> JSONResponse:
        try:
            await run_in_threadpool(warm_imports)
            item = _found(request)
            if not body:
                return _reply(await run_in_threadpool(work, item))
            payload = await _body(request, limit() if callable(limit) else limit)
            return _reply(await run_in_threadpool(work, item, payload))
        except DraftError as error:
            return answer_refusal(error)

    return handler


async def template_route(request: Request) -> Response:
    """GET /equipment/templates/{table} — 양식 CSV(그 표를 고치는 등급만 — 지금 메뉴처럼)."""
    target = TABLE_SLUGS.get(str(request.path_params["table"]))
    if target is None:
        return _refuse(TableError(404, "not_found", BAD_TARGET))
    await run_in_threadpool(warm_imports)
    from capa_simulation.api import read_gate

    if read_gate.refused(_action_of(target)):
        # 막힌 읽기도 감사 한 줄(끝 검토 R6) — 응답은 앞 판 그대로.
        from capa_simulation.auth import grades

        return _refuse(TableError(403, "grade", grades.refusal_text(_action_of(target))))
    data, file_name = await run_in_threadpool(template_bytes, target)
    return Response(
        data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{file_name}"'},
    )


def _files(query: Mapping[str, str]) -> dict[str, Any]:
    from capa_simulation.api import equipment_drafts, space_editor

    warm_imports()
    try:
        database = space_editor.equipment_database()
        today = space_editor._requested_today(query.get("today")) or space_editor._business_today()
    except space_editor.SpaceRequestError as error:
        raise TableError(error.status, error.code, error.message) from error
    draft_id = query.get("draft")
    if draft_id:
        user, _tab = equipment_drafts._who()
        item = equipment_drafts.BOOK.get(draft_id, user)
        with item.lock:
            return files_payload(item.database, item.session, item.state.frames, today)
    session = space_editor.open_session(database)
    return files_payload(database, session, None, today)


async def files_route(request: Request) -> JSONResponse:
    """GET /equipment/files[?draft=] — 메뉴 「엑셀·CSV」 의 양식 · 현재 데이터(바이트는 base64
    덩이). 옛 번호(편집본이 다른 저장본에서 다시 섬)는 거절 아닌 답(200 `draftMoved`)."""
    from capa_simulation.api.equipment_drafts import answer_refusal

    try:
        return _reply(await run_in_threadpool(_files, dict(request.query_params)))
    except DraftError as error:
        return answer_refusal(error)


ROUTES: Final[tuple[Route, ...]] = (
    Route(
        "/equipment/drafts/{draft_id}/tables/downtime",
        _route(read_table, body=False),
        methods=["GET"],
    ),
    Route("/equipment/drafts/{draft_id}/tables/downtime", _route(put_table), methods=["PUT"]),
    Route(
        "/equipment/drafts/{draft_id}/tables/downtime/delete", _route(delete_rows), methods=["POST"]
    ),
    Route("/equipment/drafts/{draft_id}/undo", _route(undo), methods=["POST"]),
    Route(
        "/equipment/drafts/{draft_id}/import",
        _route(import_context, body=False),
        methods=["GET"],
    ),
    Route(
        "/equipment/drafts/{draft_id}/import/preview",
        _route(_refusable(preview), limit=_import_limit),
        methods=["POST"],
    ),
    Route(
        "/equipment/drafts/{draft_id}/import/apply",
        _route(_refusable(apply_import), limit=_import_limit),
        methods=["POST"],
    ),
    Route("/equipment/templates/{table}", template_route, methods=["GET"]),
    Route("/equipment/files", files_route, methods=["GET"]),
)
