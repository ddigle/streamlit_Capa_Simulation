# Purpose: 서버 편집본 위의 범용 편집 표 창구(만들기 · 칸 고침 · 되돌리기 · 버리기 · 적용)다.

"""범용 편집 표의 서버 편집본 창구(결정 7 — 저장 안 한 편집본은 서버가 「편집본 번호」 뒤에 든다).

React 편집 표 바닥(`frontend/src/grid/`)이 칸을 고칠 때마다 이 창구로 op 를 보낸다. 칸 고침 · 채우기
·
붙여넣기 · 되돌리기의 규칙은 **지금 서버 규칙 그대로**다 — op 낱말 · 다듬기 · 이력(40단계)은
`services.edit_grid.apply_ops` 이고, 「마운트별 seq · 서버가 정본 · 응답에 ack」 규약도 지금 출납
그대로
(`parse_outbox` · `new_ops`)라 망이 끊겨 같은 op 가 두 번 와도 한 번만 든다. 바뀌는 것은 나르는 길
(Streamlit 상태 값 → HTTP)과 응답 꼴(초안 전체 feed → **바뀐 칸만**, `screens-edit.md` 6-3)이다.

- **손잡이**는 `api.drafts.DraftHandles` 의 번호다. 열쇠는 (사람, 브라우저 탭, 갈래
  `scenario`, 대상 = 리비전 · 표 · 기간)이라 **표 · 기간마다 번호가 따로**다(편집본 단위 —
  시나리오 편집본 하나 아래 표마다 칸으로 묶을지는 웨이브 C 첫머리에 정한다). 남의 번호는 없는
  것과 같다(404). 같은 열쇠로 다시 만들면 같은 번호와 지금 초안을 돌려준다(새로고침 · 탭 다시
  열기). 같은 사람 · 탭 · 표를 다른 리비전 · 기간으로 열면 그 표의 옛 편집본은 버린다 — 지금
  앱이 원본 토큰이 바뀌면 초안을 버리는 것과 같고(`reset_editors_on_source_change`), 한 탭 · 한
  표의 편집본은 늘 하나다.
- **알맹이**는 양식(그 리비전 · 기간의 편집표) · 색인 · 초안 · 이력 · 마운트별 seq 기억 ·
  판(`rev`)이다.
  메모리 한 벌 — 서버가 다시 서면 비워진다(지금 세션과 같음). 만료는 탭 시계(`api.draft_life`)가
  맡고 잠금 칸은 없다.
- **적용**은 초안을 양식에 덮어(`merge_into_template`) 편집본의 표를 바꾼다 — **아직 저장은 아니다**
  (리비전 저장은 다른 창구 몫). 업무 규칙 검사(`reference_consistency`)는 아직 걸지 않는다. 오류
  칸이 남았거나
  보낸 판이 낡았으면 409 로 멈춘다.
- **표**는 시연용으로 기준 정보 두 장(UPEH · 효율)만 연다(`TABLES`). 값 형식은 지금 기준 정보 화면의
  `GRID_FORMATS` 와 같다(시험이 맞댄다 — 그 모듈은 Streamlit 을 끌고 와 여기서 들이지 않는다).
  표시순서
  규칙(`RQ_DISPLAY_ORDER`)은 아직 입히지 않는다.

처리기는 본문을 읽은 뒤 저장소 · 계산 일을 스레드 풀 일꾼 하나에서 처음부터 끝까지 돌린다(`app.py`
머리말의 동기 처리기 규칙과 같은 뜻). 편집본마다 잠금 하나로 줄 세운다.
"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from capa_simulation.api import scenario_edits
from capa_simulation.api.drafts import DraftHandle, DraftHandles, DraftKey
from capa_simulation.services import edit_grid as eg
from capa_simulation.services.edit_grid_texts import texts as grid_texts

if TYPE_CHECKING:
    import pandas as pd

# 한 요청이 싣는 op 수 상한(보낼 목록 상한과 같은 뜻 — 칸 수 상한은 apply_ops 가 본다).
OPS_PER_REQUEST: Final = 500
# 본문 바이트 상한(15,000칸 붙여넣기 op 가 약 160KB — `screens-edit.md` 6-8).
BODY_LIMIT: Final = 2_000_000


@dataclass(frozen=True)
class TableSource:
    """편집 표 하나의 양식 짓는 법 — 기준 정보 화면 `TABLE_SOURCES` 의 한 줄과 같은 뜻."""

    table: str
    title: str
    value_column: str | None
    fmt: eg.ValueFormat
    # 표시순서 범위의 탭 이름(`services.display_order_scopes` 의 TAB_* 와 같은 글).
    page_tab: str


RUN_RATE_DIMENSIONS: Final = ("공정", "양산구분")
# 변경 목록 이름 — 기준 정보 화면 `reference_grid.CHANGES_LABEL` 과 같다(시험이 맞댄다).
CHANGES_LABEL: Final = "적용 전 변경"
# 새 편집 표만의 글(지금 그리드에는 없는 보내기 상태 · 고칠 칸 수). 그 밖의 칸 글은 지금 그리드
# 글 표 그대로(`edit_grid_texts.texts`) — 문장은 서버가 짓고 브라우저는 `{n}` 만 채운다(결정 4).
# 표 도구 막대 「단축키」 판 글 — 단추 이름 · 판 제목 · 줄마다 하는 일(`keyDo.<등록부 줄 id>` —
# 줄은 frontend `grid/core/keys.ts` 의 범용 갈래 줄, 시험이 맞댄다). 키 조합 글은 브라우저가
# 등록부에서 그린다.
KEYS_TEXTS: Final[Mapping[str, str]] = {
    "keys": "단축키",
    "keysTitle": "단축키",
    "keysClose": "닫기",
    "keyDo.find": "찾기 칸으로",
    "keyDo.findNext": "다음 일치(Shift 는 이전)",
    "keyDo.escape": "고른 범위 풀기 · 전체 화면 닫기",
    "keyDo.cellMenu": "칸 메뉴(이 칸 바뀐 것)",
    "keyDo.undo": "되돌리기",
    "keyDo.redo": "다시 실행",
    "keyDo.selectAll": "표 전체 고르기",
    "keyDo.fillDown": "위 칸 값으로 아래 채우기",
    "keyDo.fillRight": "왼쪽 칸 값으로 오른쪽 채우기",
    "keyDo.cut": "잘라내기는 없음 — 복사 뒤 Delete",
    "keyDo.clipboard": "복사 · 붙여넣기",
    "keyDo.toggle": "체크 칸 바꾸기",
    "keyDo.selectRow": "줄 전체 고르기",
    "keyDo.selectCol": "칸 전체 고르기",
    "keyDo.tab": "오른쪽 칸(Shift 는 왼쪽)",
    "keyDo.edit": "칸 편집 열기",
    "keyDo.clear": "고른 칸 지우기",
    "keyDo.editEmpty": "칸 비우고 편집",
    "keyDo.move": "칸 옮기기(Shift 는 범위 · Ctrl 은 끝까지 · Alt+PgUp/PgDn 은 옆 칸 묶음)",
    "keyDo.pickMove": "선택지 옮기기",
    "keyDo.commit": "편집 확정(Ctrl 은 고른 칸 모두)",
    "keyDo.commitTab": "확정 후 옆 칸",
    "keyDo.cancel": "편집 취소",
    "keyDo.commitMove": "확정 후 칸 옮기기",
    "keyDo.findStep": "찾기 칸 — 다음 일치(Shift 는 이전)",
    "keyDo.findClear": "찾기 칸 — 지우기",
}
# 막대 「틀린 값 모두 표시」 · 상태 줄 범위 밖 칸 수(grid-14 show-invalid (가) — 범위 밖
# 칸 목록을 싣는 표만 단추가 선다).
INVALID_TEXTS: Final[Mapping[str, str]] = {
    "showInvalid": "틀린 값 모두 표시",
    "outOfRangeCount": "범위 밖 {n}칸",
}
# 「적용 전 (n)」 서랍 카드 머리 글(grid-16 — 동작 한 번이 카드 하나, {n} 은 칸 수) · 펼침 단추.
# 「card.cells」 는 걸음을 지은 op 가 하나로 정해지지 않은 카드(이름 없이 칸 묶음만 —
# `_name_steps`).
CARD_TEXTS: Final[Mapping[str, str]] = {
    "card.paste": "붙여넣기 {n}칸",
    "card.fill": "채우기 {n}칸",
    "card.clear": "지우기 {n}칸",
    "card.write": "고침 {n}칸",
    "card.rows": "줄 고침 {n}칸",
    "card.earlier": "앞 고침 {n}칸",
    "card.pending": "보내는 중 {n}칸",
    "card.cells": "{n}칸",
    "cardCells": "칸 보기",
}
# 이름 없는 카드 갈래 — 걸음 ↔ op 가 하나로 정해지지 않을 때.
UNNAMED_CARD: Final = "cells"
# 공정 분류 칸 이름 — `components.process_labels.PROCESS_COLUMN` 과 같다(시험이 맞댄다 — 그 모듈은
# Streamlit 을 끌고 와 첫 칸이 공정인 표에서만 표시명을 읽을 때 들인다).
PROCESS_COLUMN: Final = "공정"
# 칸 작은 메뉴(오른쪽 누름 · 메뉴 키 · Shift+F10 — grid-18 R09) · 서랍 거름 표지.
MENU_TEXTS: Final[Mapping[str, str]] = {
    "cellMenu": "칸 메뉴",
    "cellChanges": "이 칸 바뀐 것",
    "cellNoChange": "이 칸은 적용 전 바뀐 것이 없습니다",
    "changesFilterClear": "거름 풀기",
}
# 작업 줄 「열 n개 숨김」 단추 · 판(grid-21 toolbar-lang (가) — 숨긴 칸은 이 브라우저에
# 표마다 기억).
HIDE_TEXTS: Final[Mapping[str, str]] = {
    "hideCols": "열 {n}개 숨김",
    "hideColsTitle": "열 보이기 · 숨기기",
    "hideColsAll": "모두 고르기",
    "hideColsLocked": "첫 고정 칸은 줄을 읽는 기준이라 숨기지 않습니다",
}
# 서랍 「적용한 것」 묶음 글(grid-17) — 카드 머리 「적용 n칸 · 시각」.
APPLIED_TEXTS: Final[Mapping[str, str]] = {
    "appliedTitle": "적용한 것",
    "card.applied": "적용 {n}칸 · {at}",
}
SEND_TEXTS: Final[Mapping[str, str]] = {
    "sending": "보내는 중",
    "retrying": "서버에 닿지 않아 다시 보내는 중",
    "refused": "서버가 고침을 받지 않아 읽기 전용으로 바꿨습니다 — 표를 다시 여세요",
    "errorCount": "고칠 칸 {n}",
    **KEYS_TEXTS,
    **INVALID_TEXTS,
    **HIDE_TEXTS,
    **CARD_TEXTS,
    **MENU_TEXTS,
    **APPLIED_TEXTS,
}
TABLES: Final[Mapping[str, TableSource]] = {
    "RQ_UPEH": TableSource("RQ_UPEH", "UPEH", None, eg.ValueFormat("sig", 6), "UPEH"),
    "RQ_RUN_RATE": TableSource(
        "RQ_RUN_RATE", "효율", "CAPA_RUN_RATE", eg.ValueFormat("percent", 2, max_value=1.0), "효율"
    ),
}


# 서버가 까닭을 대고 버린 편집본(적던 설비 시나리오가 사라짐)의 거절 코드.
GONE: Final = "draft_gone"


class GridDraftError(Exception):
    """창구가 그대로 상태 코드 · 짧은 글로 내는 거절."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


@dataclass
class GridDraft:
    """편집본 알맹이 — 손잡이 번호 뒤에 서버가 드는 것."""

    handle: DraftHandle
    source: TableSource
    spec: eg.GridSpec
    template: pd.DataFrame
    index: eg.GridIndex
    revision_id: str
    period: tuple[int, int]
    content_token: str
    draft: eg.DraftState | None = None
    # 양식을 지은 공용 표시순서 지문 — 차례만 바뀌면 양식 줄 차례만 다시 세운다(초안 · 이력은
    # 업무 키).
    order_digest: str = ""
    history: eg.HistoryState = field(default_factory=eg.new_history)
    seen: dict[str, int] = field(default_factory=dict)
    rev: int = 0
    applied: int = 0
    lock: threading.Lock = field(default_factory=threading.Lock)
    # 이력 걸음마다 그 걸음을 지은 동작 이름(id(걸음) → paste · fill · clear · write · rows —
    # grid-16 서랍 카드). 걸음 꼴(eg.Step)은 지금 앱과 함께 쓰는 꼴이라 곁에 둔다 — 되돌리기 ·
    # 다시 실행은 같은 걸음 객체를 옮기므로 이름이 따라간다.
    kinds: dict[int, str] = field(default_factory=dict)
    # 이 편집본을 쥔 탭이 최신으로 보던 마지막 원본 id(빈 글 = 최신을 본 적이 없음). 입력 비가동만
    # 쓴다 — 적던 중에 남의 저장으로 뒤처진 탭과 옛 리비전을 골라 연 탭을 가른다.
    newest_id: str = ""


class GridDraftBook:
    """편집본 한 벌(메모리 — 한 프로세스 전제)."""

    def __init__(self) -> None:
        self.handles = DraftHandles()
        self._lock = threading.Lock()
        self._drafts: dict[str, GridDraft] = {}
        # (사람, 브라우저 탭, 표) → 지금 그 표의 편집본 번호 — 원본이 바뀐 옛 편집본을 버릴 때 쓴다.
        self._slots: dict[tuple[str, str, str], str] = {}
        # (사람, 브라우저 탭, 표) → 까닭을 대고 버린 마지막 편집본의 (번호, 까닭 글).
        self._gone: dict[tuple[str, str, str], tuple[str, str]] = {}

    def get(self, draft_id: str, user: str) -> GridDraft:
        handle = self.handles.get(draft_id, user=user)
        with self._lock:
            found = self._drafts.get(draft_id) if handle is not None else None
        if found is not None:
            return found
        why = self.why_gone(draft_id, user)
        if why is not None:
            raise GridDraftError(409, GONE, why)
        raise GridDraftError(404, "draft_not_found", "그 편집본을 찾지 못했습니다.")

    def why_gone(self, draft_id: str, user: str) -> str | None:
        """서버가 까닭을 대고 버린 그 사람의 편집본이면 그 까닭."""
        with self._lock:
            for (owner, _tab, _table), (known, text) in self._gone.items():
                if (owner, known) == (user, draft_id):
                    return text
        return None

    def open(self, key: DraftKey, table: str, build: Any, now: float) -> tuple[GridDraft, bool]:
        """그 열쇠의 편집본 — 있으면 그것(새로 만들지 않음), 없으면 `build(handle)` 로 짓는다. 같은
        사람 · 탭 · 표의 다른 원본(리비전 · 기간) 편집본이 있으면 버린다."""
        slot = (key.user, key.tab, table)
        with self._lock:
            handle = self.handles.open(key, base=key.target, now=now)
            previous = self._slots.get(slot)
            if previous is not None and previous != handle.draft_id:
                self.handles.close(previous, user=key.user)
                self._drafts.pop(previous, None)
            self._slots[slot] = handle.draft_id
            known = self._drafts.get(handle.draft_id)
            if known is not None:
                return known, False
            made: GridDraft = build(handle)
            self._drafts[handle.draft_id] = made
            return made, True

    def held(self, user: str, tab: str, table: str) -> GridDraft | None:
        """그 사람 · 탭 · 표가 지금 쥔 편집본(없으면 None) — 바깥 틀 변경 목록이 읽는다(여닫지
        않음)."""
        with self._lock:
            draft_id = self._slots.get((user, tab, table))
            return None if draft_id is None else self._drafts.get(draft_id)

    def close(self, draft_id: str, user: str, *, why: str | None = None) -> bool:
        """그 편집본을 버린다. `why` 를 대면 그 번호를 실은 늦은 요청이 그 글을 듣는다."""
        with self._lock:
            if not self.handles.close(draft_id, user=user):
                return False
            self._drafts.pop(draft_id, None)
            for slot, known in list(self._slots.items()):
                if known == draft_id:
                    del self._slots[slot]
                    if why is not None:
                        self._gone[slot] = (draft_id, why)
            return True

    def clear(self) -> None:
        """시험 · 다시 세움 — 모두 비운다."""
        with self._lock:
            self.handles = DraftHandles()
            self._drafts.clear()
            self._slots.clear()
            self._gone.clear()


BOOK: Final = GridDraftBook()


# ------------------------------------------------------------------ 양식


def _who() -> tuple[str, str]:
    """요청 신원 칸의 (사람, 브라우저 탭). 통합인증 꺼짐 개발 길은 사람이 빈 글이다."""
    from capa_simulation.auth import request_context

    held = request_context.current()
    user = held.identity.loginid if held is not None and held.identity is not None else ""
    tab = (held.tab if held is not None else None) or "-"
    return user, tab


def _database() -> str:
    """이 요청이 여는 시뮬레이션 DB — 다른 창구와 같은 `app.database()`(DB 폴더 없이 뜬 서버면
    `SourceError(503)` — 지금 앱의 `data/` 로 떨어지지 않는다, 결정 1)."""
    from capa_simulation.api.app import database

    return database()


def build_template(
    source: TableSource, frame: pd.DataFrame, period: tuple[int, int]
) -> tuple[pd.DataFrame, eg.GridSpec]:
    """리비전 표 하나 → 편집표(분류 칸 + 월 칸)와 규격 — 기준 정보 화면 `_source_template` 와 같은
    길."""
    from capa_simulation.services.capacity_reference_editor import (
        PERFORMANCE_EDITOR_DIMENSIONS,
        build_reference_edit_table,
    )
    from capa_simulation.services.display_order_scopes import PAGE_REFERENCE
    from capa_simulation.services.month_filter import filter_month_range

    dimensions = _dimensions(source)
    data = filter_month_range(frame, period[0], period[1], source.table)
    template = build_reference_edit_table(
        data,
        table_name=source.table,
        dimensions=dimensions if source.value_column is not None else PERFORMANCE_EDITOR_DIMENSIONS,
        value_column=source.value_column,
        display_order=None,
        page=PAGE_REFERENCE,
        tab=source.page_tab,
    ).reset_index(drop=True)
    keys = tuple(column for column in template.columns if not _is_month(column))
    months = tuple(str(column) for column in template.columns if _is_month(column))
    template.columns = [str(column) for column in template.columns]
    spec = eg.GridSpec(source.table, source.title, keys, months, source.fmt)
    return template, spec


def _dimensions(source: TableSource) -> list[str]:
    from capa_simulation.services.capacity_reference_editor import PERFORMANCE_EDITOR_DIMENSIONS

    if source.value_column is None:
        return list(PERFORMANCE_EDITOR_DIMENSIONS)
    # 효율 표 분류 칸 — 기준 정보 화면 `RUN_RATE_DIMENSIONS` 와 같다(시험이 맞댄다).
    return list(RUN_RATE_DIMENSIONS)


def _is_month(column: object) -> bool:
    text = str(column)
    return len(text) == 6 and text.isdigit()


def _open_draft(
    table: str, source_text: str | None, start: str | None, end: str | None
) -> tuple[GridDraft, bool]:
    from capa_simulation.api import calc_entry

    picked = TABLES.get(table)
    if picked is None:
        raise GridDraftError(422, "bad_table", "편집 표 이름이 아닙니다.")
    try:
        ref = calc_entry.parse_source(source_text)
        if ref.kind == "draft":
            raise GridDraftError(422, "bad_source", "편집본 위에 편집본을 열 수 없습니다.")
        calc = calc_entry.open_source(_database(), ref)
        period = calc_entry.selected_period(calc, start, end)
    except calc_entry.SourceError as error:
        raise GridDraftError(error.status, error.code, error.message) from error
    user, tab = _who()
    target = f"{calc.revision_id}/{table}/{period[0]}-{period[1]}"
    key = DraftKey(user=user, tab=tab, family="scenario", target=target)

    def build(handle: DraftHandle) -> GridDraft:
        template, spec = build_template(picked, calc.active["tables"][table], period)
        return GridDraft(
            handle=handle,
            source=picked,
            spec=spec,
            template=template,
            index=eg.build_index(template, spec),
            revision_id=calc.revision_id,
            period=period,
            content_token=calc.content_token,
        )

    return BOOK.open(key, table, build, time.time())


# ------------------------------------------------------------------ 응답 꼴


def _number(value: object) -> float | str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    number = float(value)  # type: ignore[arg-type]
    return None if math.isnan(number) else number


def _text(value: object) -> str | None:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return str(value)


def shell_payload(item: GridDraft) -> dict[str, Any]:
    """껍데기 — 칸 정의 · 분류 칸 글 · 양식 값(줄 우선 · 빈칸 null) · 글 표 · 요청 상한. 표를 열 때
    한 번만 받는다."""
    template = item.template
    spec = item.spec
    values = [[_number(value) for value in row] for row in item.index.values.tolist()]
    return {
        "table": spec.table,
        "title": spec.title,
        "keyCols": [{"name": name} for name in spec.key_columns],
        # 첫 식별 분류 칸 자리(원본 칸 이름으로 가름 — 적용 기록 칸 줄 글과 같은 수). 화면이
        # 칸 이름을 짧은 머리 글로 받는 표(기준 정보)에서도 서랍 거름 표지 · 상태 줄 이름이
        # 같은 칸을 쓴다.
        "idKey": id_key_index(spec.key_columns),
        "valueCols": list(spec.value_columns),
        "fmt": eg.format_payload(spec.fmt),
        "rows": len(item.index.keys),
        "keys": list(item.index.keys),
        "keyText": [
            [_text(value) for value in template[name].tolist()] for name in spec.key_columns
        ],
        "values": values,
        "texts": {**grid_texts(spec, changes_label=CHANGES_LABEL), **SEND_TEXTS},
        # 보내기 장치가 한 요청을 이 안으로 나눈다(넘으면 413 — 그 뒤 고침이 모두 막힌다).
        "limits": {"opsPerRequest": OPS_PER_REQUEST, "bodyBytes": BODY_LIMIT},
    }


def out_of_range(item: GridDraft) -> list[list[int]]:
    """불러온 값(양식 — 원본 · 저장해 둔 값) 가운데 그 표 형식 하한 · 상한 밖인 칸 [줄, 값 칸].
    지금 「원본과 같은 값은 범위 검사 안 함」(편집 표 명세 12)으로 보통 칸인 칸을 막대 「틀린
    값 모두 표시」 가 한 번에 칠하게 서버가 짓는다(grid-14 — 결정 4). 칸 검증 규칙은 그대로."""
    fmt = item.spec.fmt
    low, high = fmt.min_value, fmt.max_value
    out: list[list[int]] = []
    for row, values in enumerate(item.index.values.tolist()):
        for col, value in enumerate(values):
            number = _number(value)
            if not isinstance(number, float):
                continue
            if (high is not None and number > high) or (low is not None and number < low):
                out.append([row, col])
    return out


def _cells(item: GridDraft) -> dict[str, Any]:
    """초안 칸 — [줄, 칸, 값] · 못 읽은 칸 [줄, 칸, 적은 글, 코드](양식에 없는 키 · 월은 뺀다)."""
    cells: list[list[Any]] = []
    bad: list[list[Any]] = []
    draft = item.draft
    if draft is not None:
        for key, row_cells in draft["cells"].items():
            row = item.index.rows.get(key)
            for month, value in row_cells.items():
                col = item.index.cols.get(month)
                if row is not None and col is not None:
                    cells.append([row, col, _number(value)])
        for key, bad_cells in draft["bad"].items():
            row = item.index.rows.get(key)
            for month, (text, code) in bad_cells.items():
                col = item.index.cols.get(month)
                if row is not None and col is not None:
                    bad.append([row, col, text, code])
    # 서랍 카드(grid-16)는 초안과 함께 — 초안을 갈아 끼우는 자리(열기 · 다시 받기 · full)가
    # 함께 받는다.
    return {"cells": cells, "bad": bad, "cards": cards_payload(item)}


def _counts(item: GridDraft) -> dict[str, Any]:
    cells, rows, errors = eg.change_counts(item.draft)
    return {
        "cells": cells,
        "rows": rows,
        "errors": errors,
        "undo": len(item.history["undo"]),
        "redo": len(item.history["redo"]),
    }


def _op_kind(op: eg.Op) -> str:
    """op 하나의 서랍 카드 이름 — 붙여넣기(값 판이 한 칸보다 큼) · 채우기 · 지우기 · 고침 · 줄."""
    if op.kind == "write":
        wide = len(op.values) > 1 or any(len(line) > 1 for line in op.values)
        return "paste" if wide else "write"
    if op.kind in ("fill", "clear"):
        return op.kind
    if op.kind in ("remove", "restore"):
        return "rows"
    return "write"


def _could_make(step: eg.Step, op: eg.Op) -> bool:
    """그 op 가 그 걸음을 지을 수 있었나 — 걸음 줄 · 칸이 op 범위 안(줄 op 는 칸 없음)."""
    return set(step["rows"]) <= set(op.rows) and (not op.cols or set(step["cols"]) <= set(op.cols))


def _name_steps(
    item: GridDraft, before: set[int], picked: Sequence[eg.Op], history: eg.HistoryState
) -> None:
    """이번에 새로 선 걸음(이력에 처음 보는 걸음)에 그 걸음을 지은 op 이름을 단다. 바뀐 op 만 걸음을
    하나씩 op 차례대로 남기므로 걸음 차례 ↔ op 차례를 맞추되, 걸음을 지을 수 있었던 op(걸음 줄 ·
    칸이 그 op 범위 안 · 차례가 맞음)가 **하나로 정해질 때만** 그 op 이름을 단다 — 안 바뀐 넓은
    op 뒤 그 범위 안 좁은 op 처럼 둘 이상이면 이름 없이(칸 묶음만 — `UNNAMED_CARD`). 이력에 없는
    걸음 이름은 걷는다."""
    fresh = [step for step in history["undo"] if id(step) not in before]
    ops = [
        op
        for op in picked
        if op.kind not in ("undo", "redo", "bad")
        and op.table == item.spec.table
        and op.gen == history["gen"]
    ]
    # 차례를 지키는 맞춤에서 걸음마다 가장 이른 op(앞에서 채움) · 가장 늦은 op(뒤에서 채움) — 걸음을
    # 지을 수 있었던 op 는 그 사이에 있고 범위가 걸음을 품는 op 다.
    lo: list[int] = []
    at = 0
    for step in fresh:
        while at < len(ops) and not _could_make(step, ops[at]):
            at += 1
        lo.append(at)
        at += 1
    hi = [-1] * len(fresh)
    at = len(ops) - 1
    for pos in range(len(fresh) - 1, -1, -1):
        while at >= 0 and not _could_make(fresh[pos], ops[at]):
            at -= 1
        hi[pos] = at
        at -= 1
    matched = bool(fresh) and lo[-1] < len(ops) and hi[0] >= 0
    for pos, step in enumerate(fresh):
        owners = (
            [op for op in ops[lo[pos] : hi[pos] + 1] if _could_make(step, op)] if matched else []
        )
        item.kinds[id(step)] = _op_kind(owners[0]) if len(owners) == 1 else UNNAMED_CARD
    live = {id(step) for step in history["undo"]} | {id(step) for step in history["redo"]}
    item.kinds = {key: value for key, value in item.kinds.items() if key in live}


def cards_payload(item: GridDraft) -> list[dict[str, Any]]:
    """「적용 전」 서랍 카드 — 동작(되돌리기 목록의 걸음) 한 번이 카드 하나, 최근 동작이 위. 칸은
    지금 초안에 남은 칸만이고 같은 칸을 두 동작이 고쳤으면 나중 카드에. 이력 상한으로 잘린 걸음의
    칸(초안에는 있는데 어느 걸음에도 없는 칸)은 「앞 고침」 카드 하나로 모은다. 칸은 [줄, 값 칸]."""
    live = _touched(item.draft)
    if not live:
        return []
    steps = item.history["undo"]
    owner: dict[tuple[str, str], int] = {}
    for at, step in enumerate(steps):
        for key, old_line, new_line in zip(
            step["rows"], step["before"], step["after"], strict=False
        ):
            for month, old, new in zip(step["cols"], old_line, new_line, strict=False):
                if old != new:
                    owner[(key, month)] = at

    def place(spots: Sequence[tuple[str, str]]) -> list[list[int]]:
        out: list[list[int]] = []
        for key, month in spots:
            row, col = item.index.rows.get(key), item.index.cols.get(month)
            if row is not None and col is not None:
                out.append([row, col])
        return sorted(out)

    cards: list[dict[str, Any]] = []
    for at in range(len(steps) - 1, -1, -1):
        spots = [spot for spot, owned in owner.items() if owned == at and spot in live]
        cells = place(spots)
        if cells:
            kind = item.kinds.get(id(steps[at]), UNNAMED_CARD)
            cards.append({"kind": kind, "cells": cells})
    earlier = place([spot for spot in live if spot not in owner])
    if earlier:
        cards.append({"kind": "earlier", "cells": earlier})
    return cards


def state_payload(item: GridDraft, *, with_shell: bool) -> dict[str, Any]:
    """편집본 전체 — 처음 열 때 · 판이 어긋났을 때."""
    payload: dict[str, Any] = {
        "draft_id": item.handle.draft_id,
        "rev": item.rev,
        "gen": item.history["gen"],
        "applied": item.applied,
        "draft": _cells(item),
        "counts": _counts(item),
        "period": list(item.period),
        "revision_id": item.revision_id,
    }
    if with_shell:
        payload["shell"] = shell_payload(item)
    return payload


def _state_of(draft: eg.DraftState | None, key: str, month: str) -> tuple[Any, ...]:
    if draft is None:
        return ("none",)
    bad_row = draft["bad"].get(key)
    if bad_row is not None and month in bad_row:
        text, code = bad_row[month]
        return ("bad", text, code)
    row = draft["cells"].get(key)
    if row is not None and month in row:
        return ("value", row[month])
    return ("none",)


def _touched(draft: eg.DraftState | None) -> set[tuple[str, str]]:
    if draft is None:
        return set()
    spots = {(key, month) for key, row in draft["cells"].items() for month in row}
    spots |= {(key, month) for key, row in draft["bad"].items() for month in row}
    return spots


def patch_cells(
    index: eg.GridIndex, before: eg.DraftState | None, after: eg.DraftState | None
) -> list[dict[str, Any]]:
    """두 초안 사이 바뀐 칸만 — {r, c, v(보일 값 — 초안 없으면 양식 값), dirty, bad([글, 코드] |
    null)}."""
    out: list[dict[str, Any]] = []
    for key, month in sorted(_touched(before) | _touched(after)):
        old, new = _state_of(before, key, month), _state_of(after, key, month)
        if old == new:
            continue
        row, col = index.rows.get(key), index.cols.get(month)
        if row is None or col is None:
            continue
        if new[0] == "value":
            out.append({"r": row, "c": col, "v": _number(new[1]), "dirty": True, "bad": None})
        elif new[0] == "bad":
            out.append({"r": row, "c": col, "v": None, "dirty": True, "bad": [new[1], new[2]]})
        else:
            template = index.template_value(row, col)
            out.append({"r": row, "c": col, "v": _number(template), "dirty": False, "bad": None})
    out.sort(key=lambda item: (item["r"], item["c"]))
    return out


# ------------------------------------------------------------------ 일


def apply_ops(
    item: GridDraft, mount: object, ops: Sequence[Mapping[str, Any]], known_rev: object
) -> dict[str, Any]:
    """op 를 반영하고 바뀐 칸만 돌려준다. 보낸 판이 서버 판과 다르면(다른 창 · 다시 세움) 전체도
    싣는다."""
    if not isinstance(mount, str) or not mount or len(mount) > 64:
        raise GridDraftError(422, "bad_mount", "마운트 이름이 없습니다.")
    if len(ops) > OPS_PER_REQUEST:
        raise GridDraftError(413, "too_many_ops", "한 번에 보낼 수 있는 편집 수를 넘었습니다.")
    stamped = [{**op, "table": item.spec.table} if "table" not in op else dict(op) for op in ops]
    with item.lock:
        stale = known_rev != item.rev
        picked, memory = eg.new_ops({"grid": {"mount": mount, "ops": stamped}}, item.seen)
        before = item.draft
        known = {id(step) for step in item.history["undo"]} | {
            id(step) for step in item.history["redo"]
        }
        result = eg.apply_ops(item.index, item.spec, item.draft, item.history, picked)
        item.seen = memory
        item.draft = result.draft
        item.history = result.history
        _name_steps(item, known, picked, result.history)
        if result.changed:
            item.rev += 1
        acks = dict(result.acks)
        acks.setdefault(mount, memory.get(mount, 0))
        return {
            "acks": acks,
            "rev": item.rev,
            "gen": item.history["gen"],
            "patch": patch_cells(item.index, before, item.draft),
            "full": state_payload(item, with_shell=False) if stale else None,
            "counts": _counts(item),
            "toasts": result.toasts,
            "cards": cards_payload(item),
        }


def discard(item: GridDraft) -> dict[str, Any]:
    """편집 취소 — 초안 · 이력을 버리고 새 세대(gen). 그 전에 보낸 op 는 서버가 세어 버린다."""
    with item.lock:
        before = item.draft
        item.draft = None
        item.history = eg.new_history()
        item.kinds = {}
        item.rev += 1
        payload = state_payload(item, with_shell=False)
        payload["patch"] = patch_cells(item.index, before, None)
        return payload


ERRORS_NOTICE: Final = "고칠 칸 {n}개 — 빨간 칸을 고치거나 비우세요"
STALE_NOTICE: Final = "다른 곳에서 이 표를 고쳤습니다 — 표를 다시 받은 뒤 적용하세요"


def apply_draft(item: GridDraft, expected_rev: object) -> dict[str, Any]:
    """적용 — 초안을 양식에 덮어 편집본의 표를 바꾼다(저장 아님). 오류 칸 · 낡은 판이면 409."""
    with item.lock:
        if expected_rev != item.rev:
            raise GridDraftError(409, "stale", STALE_NOTICE)
        _cells_n, _rows_n, errors = eg.change_counts(item.draft)
        if errors:
            raise GridDraftError(409, "bad_cells", ERRORS_NOTICE.format(n=errors))
        changed, _rows, _errors = eg.change_counts(item.draft)
        if item.draft is not None:
            item.template = eg.merge_into_template(item.template, item.spec, item.draft)
            item.index = eg.build_index(item.template, item.spec)
            item.applied += 1
        item.draft = None
        item.history = eg.new_history()
        item.kinds = {}
        item.rev += 1
        payload = state_payload(item, with_shell=True)
        payload["applied_cells"] = changed
        return payload


# ------------------------------------------------------------------ 적용 기록 · 되돌리기
# grid-09 · grid-17 — 그 사람 · 그 탭 편집본(시나리오 편집본 — 생산 계획 · 기준 정보가 한 벌)
# 안에서만 산다: 열쇠는 편집본 번호 · 표, 남에게 보이지 않고 잠금 · 표지 · 남에게 가는 알림이
# 없다(다중 사용자 2단계는 held_part).

UNDO_EMPTY: Final = "되돌릴 편집이 없습니다"
APPLY_UNDONE: Final = "{title} 적용을 되돌렸습니다 — {n}칸을 적용 전 값으로 돌렸습니다."
APPLY_LOG_LIMIT: Final = 20


@dataclass
class AppliedRecord:
    """적용 한 번 — 칸(줄 글 · 달 · 앞 값 · 새 값)과 그 적용을 되돌릴 앞 값(화면마다 꼴이 다름).
    `epoch` · `draft_id` · `rev` 는 적용 바로 뒤 편집본 판과 그 표 편집 표 — 셋이 그대로일 때만
    되돌린다(그 사이 다른 적용 · 칸 고침 · 편집 취소가 끼면 되돌리지 않음)."""

    at: str
    cells: list[list[Any]]
    restore: Any
    epoch: int = -1
    draft_id: str = ""
    rev: int = -1


_APPLIED: dict[tuple[str, str], list[AppliedRecord]] = {}
_APPLIED_LOCK = threading.Lock()


# 「구분」 으로 끝나는 분류 칸(양산구분 · 수율 구분 · WF 구분)은 같은 값이 많은 갈래 칸이라 줄을
# 가리지 못한다 — 짧은 줄 이름은 그 칸을 건너뛴 첫 「식별」 칸이다(리드 L21 D8 — 화면
# grid/view/rowName.ts 와 같은 규칙).
KIND_COLUMN_SUFFIX: Final = "구분"


def id_key_index(keys: Sequence[str]) -> int | None:
    """첫 식별 분류 칸 자리 — 이름이 「구분」 으로 끝나는 칸은 건너뛴다(모두 그러면 첫 칸). 분류
    칸이 없으면 None."""
    if not keys:
        return None
    for at, name in enumerate(keys):
        if not str(name).strip().endswith(KIND_COLUMN_SUFFIX):
            return at
    return 0


def _first_key_labels(item: GridDraft) -> Mapping[str, str] | None:
    """첫 식별 분류 칸이 공정이면 공용 표시명 매핑 — 기준 정보 편집 표 분류 칸 글
    (`reference_data._key_text` — 공정은 표시명)과 같은 매핑. 생산 계획 표처럼 그 칸이 공정이
    아니면 · DB 폴더 없이 뜬 서버면 None(원본 글 그대로 — 그 표가 그리는 분류 칸 글과 같다)."""
    keys = item.spec.key_columns
    at = id_key_index(keys)
    if at is None or keys[at] != PROCESS_COLUMN:
        return None
    from capa_simulation.api import calc_entry
    from capa_simulation.api.static_capa_view import process_labels

    try:
        labels = process_labels(_database())
    except calc_entry.SourceError:
        return None
    mapping = (labels.value_labels() or {}).get(PROCESS_COLUMN)
    return mapping or None


def applied_cells(item: GridDraft) -> list[list[Any]]:
    """적용 직전 초안의 칸 — [줄 글(첫 식별 분류 칸 — 「구분」 칸은 건너뜀, 공정은 표시명), 달, 앞
    값, 새 값]. 줄 글은 서랍 「적용한 것」 칸 줄 · 거름 표지와 같은 짧은 꼴(「DEMO-PKG-C · 202612」
    의 앞 몫)이다 — 생산 계획 PKG PLAN 은 양산구분을 건너뛰어 제품정보."""
    draft = item.draft
    if draft is None:
        return []
    out: list[list[Any]] = []
    keys = list(item.spec.key_columns)
    at = id_key_index(keys)
    mapping = _first_key_labels(item)
    for key, row_cells in draft["cells"].items():
        row = item.index.rows.get(key)
        if row is None:
            continue
        first = _text(item.template[keys[at]].iloc[row]) if at is not None else None
        where = "" if first is None else str(mapping.get(first, first) if mapping else first)
        for month, value in row_cells.items():
            col = item.index.cols.get(month)
            if col is None:
                continue
            before = _number(item.index.template_value(row, col))
            out.append([where, month, before, _number(value)])
    return out


def record_apply(edit_id: str, table: str, record: AppliedRecord) -> None:
    """적용 한 번을 남긴다(표마다 최근 APPLY_LOG_LIMIT 개)."""
    with _APPLIED_LOCK:
        held = _APPLIED.setdefault((edit_id, table), [])
        held.append(record)
        del held[:-APPLY_LOG_LIMIT]


def undo_target(
    edit_id: str, table: str, epoch: int, grid: GridDraft | None
) -> AppliedRecord | None:
    """되돌릴 적용 — 그 표 마지막 적용이고, 그 뒤 편집본 판 · 편집 표 판이 그대로이며 초안이 비었을
    때만(다음 칸을 고치기 전까지 한 번 — apply-undo (가))."""
    with _APPLIED_LOCK:
        held = _APPLIED.get((edit_id, table)) or []
        last = held[-1] if held else None
    if last is None or grid is None or last.epoch != epoch:
        return None
    if grid.handle.draft_id != last.draft_id or grid.rev != last.rev or grid.draft is not None:
        return None
    return last


def pop_apply(edit_id: str, table: str) -> None:
    """되돌린 적용의 기록을 걷는다(그 카드만 빠짐 — grid-17)."""
    with _APPLIED_LOCK:
        held = _APPLIED.get((edit_id, table))
        if held:
            held.pop()


def forget_applied(edit_id: str) -> None:
    """편집본이 끝나면(리비전 저장 등) 그 편집본의 적용 기록을 모두 걷는다."""
    with _APPLIED_LOCK:
        for key in [key for key in _APPLIED if key[0] == edit_id]:
            del _APPLIED[key]


def _forget_applied_of(edit: Any) -> None:
    """시나리오 편집본이 끝나는 모든 길(저장 · 「변경을 버리고 불러오기」 · 복제 · 다른 화면 저장 ·
    discard 로 다시 열기 · 탭 하루 수명 정리 — `scenario_edits.FORGET_HOOKS`)에서 그 편집본의 적용
    기록 · 적용 되돌리기를 함께 걷는다. 편집본 번호는 다시 쓰이지 않아(uuid4) 걷지 않으면 끝난
    편집본의 적용 전 표가 서버가 사는 동안 쌓인다. 훅은 장부에서 빠진(끝난) 편집본에만 불린다 —
    살아 있는 편집본의 적용 되돌리기는 그대로."""
    forget_applied(edit.edit_id)


if not any(getattr(hook, "__module__", "") == __name__ for hook in scenario_edits.FORGET_HOOKS):
    scenario_edits.FORGET_HOOKS.append(_forget_applied_of)


def apply_shell(edit_id: str, table: str, epoch: int, grid: GridDraft | None) -> dict[str, Any]:
    """껍데기 덧칸 — 적용 기록(최근이 위 · 「적용 전 (n)」 셈 밖)과 적용 되돌리기 있음 표지."""
    with _APPLIED_LOCK:
        held = list(_APPLIED.get((edit_id, table)) or [])
    log = [{"at": record.at, "cells": record.cells} for record in reversed(held)]
    return {"appliedLog": log, "applyUndo": undo_target(edit_id, table, epoch, grid) is not None}


# ------------------------------------------------------------------ 창구


def _reply(data: Any, *, status: int = 200) -> JSONResponse:
    from capa_simulation.api.app import envelope

    return envelope(data, status=status)


def _refuse(error: GridDraftError) -> JSONResponse:
    from capa_simulation.api.app import refusal

    return refusal(error.status, error.code, error.message)


async def _body(request: Request) -> dict[str, Any]:
    raw = await request.body()
    if len(raw) > BODY_LIMIT:
        raise GridDraftError(413, "too_large", "보낸 편집이 너무 큽니다.")
    if not raw:
        return {}
    import json

    try:
        value = json.loads(raw)
    except ValueError as error:
        raise GridDraftError(422, "bad_json", "본문이 JSON 이 아닙니다.") from error
    if not isinstance(value, dict):
        raise GridDraftError(422, "bad_json", "본문이 JSON 객체가 아닙니다.")
    return value


async def create_route(request: Request) -> JSONResponse:
    """POST /grid-drafts {table, source?, from?, to?} — 편집본을 열고 껍데기 · 지금 초안을 준다."""
    try:
        body = await _body(request)
        item, made = await run_in_threadpool(
            _open_draft,
            str(body.get("table") or ""),
            body.get("source") if isinstance(body.get("source"), str) else None,
            body.get("from") if isinstance(body.get("from"), str) else None,
            body.get("to") if isinstance(body.get("to"), str) else None,
        )
    except GridDraftError as error:
        return _refuse(error)
    with item.lock:
        payload = state_payload(item, with_shell=True)
    payload["created"] = made
    return _reply(payload, status=201 if made else 200)


def _found(request: Request) -> GridDraft:
    user, _tab = _who()
    return BOOK.get(str(request.path_params["draft_id"]), user)


async def read_route(request: Request) -> JSONResponse:
    """GET /grid-drafts/{id} — 편집본 전체(껍데기 포함)."""
    try:
        item = _found(request)
    except GridDraftError as error:
        return _refuse(error)
    with item.lock:
        return _reply(state_payload(item, with_shell=True))


async def ops_route(request: Request) -> JSONResponse:
    """POST /grid-drafts/{id}/ops {mount, known_rev, ops} — 칸 고침(write · fill · clear · revert ·
    undo · redo)."""
    try:
        item = _found(request)
        body = await _body(request)
        ops = body.get("ops")
        if not isinstance(ops, list) or not all(isinstance(op, dict) for op in ops):
            raise GridDraftError(422, "bad_ops", "op 목록이 없습니다.")
        data = await run_in_threadpool(
            apply_ops, item, body.get("mount"), ops, body.get("known_rev")
        )
    except GridDraftError as error:
        return _refuse(error)
    return _reply(data)


def _history_route(kind: str) -> Any:
    async def route(request: Request) -> JSONResponse:
        """되돌리기 · 다시 실행 — op 하나짜리 보냄과 같다({mount, seq, known_rev})."""
        try:
            item = _found(request)
            body = await _body(request)
            seq = body.get("seq")
            op = {"seq": seq, "at": time.time() * 1000, "gen": item.history["gen"], "op": kind}
            data = await run_in_threadpool(
                apply_ops, item, body.get("mount"), [op], body.get("known_rev")
            )
        except GridDraftError as error:
            return _refuse(error)
        return _reply(data)

    return route


async def discard_route(request: Request) -> JSONResponse:
    """POST /grid-drafts/{id}/discard — 편집 취소(초안 · 이력 버림)."""
    try:
        item = _found(request)
    except GridDraftError as error:
        return _refuse(error)
    return _reply(await run_in_threadpool(discard, item))


async def apply_route(request: Request) -> JSONResponse:
    """POST /grid-drafts/{id}/apply {expected_rev} — 적용(편집본 표를 바꿈 · 저장 아님)."""
    try:
        item = _found(request)
        body = await _body(request)
        data = await run_in_threadpool(apply_draft, item, body.get("expected_rev"))
    except GridDraftError as error:
        return _refuse(error)
    return _reply(data)


async def close_route(request: Request) -> JSONResponse:
    """DELETE /grid-drafts/{id} — 편집본을 버린다(손잡이까지)."""
    user, _tab = _who()
    if not BOOK.close(str(request.path_params["draft_id"]), user):
        return _refuse(GridDraftError(404, "draft_not_found", "그 편집본을 찾지 못했습니다."))
    return _reply({"closed": True})


def routes() -> list[Route]:
    """`/api/v1` 아래에 꽂는 경로 — `api_app()` 의 끝 `/{rest:path}` 보다 **앞에** 둔다."""
    return [
        Route("/grid-drafts", create_route, methods=["POST"]),
        Route("/grid-drafts/{draft_id}", read_route, methods=["GET"]),
        Route("/grid-drafts/{draft_id}", close_route, methods=["DELETE"]),
        Route("/grid-drafts/{draft_id}/ops", ops_route, methods=["POST"]),
        Route("/grid-drafts/{draft_id}/undo", _history_route("undo"), methods=["POST"]),
        Route("/grid-drafts/{draft_id}/redo", _history_route("redo"), methods=["POST"]),
        Route("/grid-drafts/{draft_id}/discard", discard_route, methods=["POST"]),
        Route("/grid-drafts/{draft_id}/apply", apply_route, methods=["POST"]),
    ]
