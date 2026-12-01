# Purpose: 범용 편집 그리드 두 등록(껍데기·feed)을 그리고 출납을 세션 inbox 로 받아 초안에 반영한다.

"""범용 편집 그리드의 그리기와 받기(편집 표 횡전개 명세 2·4·6장).

**두 등록으로 나눠 보낸다.** CCv2 는 data 가 바뀐 회차마다 등록 JS·CSS 를 요소와 함께 다시 보낸다.
표 본문과 JS 를 실은 무거운 요소(`capa_edit_grid` — 「껍데기」)는 표가 같으면 회차마다 같은 dict 라
ForwardMsg 해시 참조(약 75 B)로 가고, 편집 회차마다 바뀌는 초안·오류·ack 는 작은
요소(`capa_edit_grid_feed` — JS 3 KB 이하)에 싣는다. 둘은 같은 문서의 `window.__capaEditGrid[host]`
칸과 `window` 이벤트 `capa-edit-grid` 로 잇는다(화면 탭 줄의 `window.__capaHistoryGuard` 선례 —
비공식). 무거운 JS 는 차례에 기대지 않는다 — feed 의 `baseKey` 가 껍데기와 다르면 칸에 둔 채
껍데기가 오면 그때 쓴다. feed 요소 칸은 페이지 CSS(이벤트 칸 `st.html`)로 숨긴다.

- **등록 JS 는 기능별 파일을 이어 붙인다**(`JS_PARTS` 차례 — 주석만 든 줄을 걷는다). 순수 구획 표지
  `// <eg-…>` 는 저장소 파일에 남아 node 시험이 읽는다. 색은 등록 CSS 에 적지 않고 회차마다
  팔레트(`palette`)로 넘긴다 — 등록 CSS 는 테마를 따라오지 않는다. 맨 앞에는 공용 떠나기 신호
  조각(`grid_shared_assets/leave.js` 의 `LEAVE_SECTIONS` — 편집기 명부 · 떠나기 신호, AGENTS 9장
  「구역 회차 규칙」 R8)을 잇는다(`leave_js`) — 화면을 떠나는 누름이 쏜 `capa-leaving` 에 묶음
  타이머를 멈추고 남은 op 를 곧바로 보내며, ack 가 올 때까지 명부에 busy 다.
- **편집은 상태 값 `outbox` 하나**(``{"mount", "ops"}`` — 반영 안 된 op 전부, op 마다
  seq·at·table·gen). 트리거는 없다. 콜백(`collect_outbox`)은 새 op 만 세션 inbox 에 쌓고 마운트별
  seq 를 올린다 — 반영(`apply_inbox`)은 본문에서 한다. 콜백 안에서 `st.rerun()`·`st.switch_page` 를
  부르지 않고 무거운 일(양식 만들기)도 하지 않는다. 회차가 끊겨도 inbox 가 세션에 남아 다음 회차
  본문이 반영한다(같은 seq 는 다시 쌓이지 않는다).
- **그림자 DOM**(`isolate_styles` 기본값) — 팝업(`st.dialog`) 안에 마운트하지 않는다(AGENTS 9장).
  전체 화면은 그림자 DOM 안 `<dialog>.showModal()` 이다.
- **늘 같은 자리에서 부른다** — feed 요소, 그다음 무거운 요소(이 차례 고정, 둘 다 key 고정). 앞 형제
  순번이 밀리면 다시 마운트되어 보내지 않은 출납을 잃는다.

- **줄 규칙 표는 다른 등록**(`ROWS_COMPONENT` — 2026-11-18 접속 명단 편집 표). 껍데기에 칸마다
  형식 · 업무 키 · 줄 규칙 · 줄 지우기(`fmts` · `ids` · `locks` · `rowOps`)가 실리면 `eg_rows.js` ·
  `eg_rows.css` 를 더 실은 등록으로 그린다(`ROWS_JS_PARTS`) — 그 밖의 표가 받는 등록 JS 는
  그대로다(예산). 글 + 후보 칸의 후보는 껍데기 `suggest`(`shell_data(suggest=…)`)로 — 표 본문 ·
  `baseKey` 밖이라 후보가 바뀌어도 브라우저 모델 · 초안 · 편집 중 칸은 그대로다.

이 모듈은 읽을 때 세 컴포넌트를 등록한다 — 페이지 대본이 늘 import 해 첫 AppTest 실행에서 등록되게
한다. 시험은 `tests/conftest.py` 의 대역(`_GRID`·`_GRID_ROWS`·`_FEED`)이 바꾼다.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Hashable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import streamlit as st

from capa_simulation.components import grid_shared
from capa_simulation.design import tokens
from capa_simulation.scenario_state import ACTIVE_SCENARIO
from capa_simulation.services.edit_grid import (
    DROPPED_TOAST,
    DraftState,
    GridIndex,
    GridSpec,
    HistoryState,
    Op,
    Suggestions,
    apply_ops,
    change_counts,
    draft_from,
    history_from,
    new_history,
    new_ops,
    suggest_payload,
)
from capa_simulation.services.edit_grid_payload import (
    LIMITS,
    EditGridBase,
    empty_base,
    encode_base,
    encode_feed,
)
from capa_simulation.services.edit_grid_texts import CHANGES_BUTTON as CHANGES_BUTTON
from capa_simulation.services.edit_grid_texts import choice_error as choice_error
from capa_simulation.services.edit_grid_texts import texts as texts
from capa_simulation.services.edit_grid_texts import texts_for_empty as texts_for_empty
from capa_simulation.session_slot import SessionSlot

_ASSETS: Final = Path(__file__).with_name("edit_grid_assets")
GRID_COMPONENT: Final = "capa_edit_grid"
ROWS_COMPONENT: Final = "capa_edit_grid_rows"
FEED_COMPONENT: Final = "capa_edit_grid_feed"
# 등록 때 이 차례로 잇는다 — 기능 파일의 최상위 `feature({...})` 가 읽을 때 차례로 돌고 eg_core 가
# 마운트 때 부른다.
JS_PARTS: Final = ("eg_pure.js", "eg_select.js", "eg_fill.js", "eg_toolbar.js", "eg_core.js")
CSS_PARTS: Final = ("eg_core.css", "eg_select.css", "eg_fill.css", "eg_toolbar.css")
# 줄 규칙 표의 등록 — 줄 갈래를 eg_core 앞에 더한다.
ROWS_JS_PARTS: Final = (*JS_PARTS[:-1], "eg_rows.js", JS_PARTS[-1])
ROWS_CSS_PARTS: Final = (*CSS_PARTS, "eg_rows.css")
# 껍데기에 이 칸 가운데 하나가 있으면 줄 규칙 표의 등록으로 그린다.
ROWS_SHELL_KEYS: Final = ("fmts", "ids", "locks", "rowOps")
FEED_JS: Final = "feed.js"
# 등록 글 앞에 잇는 떠나기 신호 조각의 구획(`grid_shared_assets/leave.js`) — 편집기 명부와 신호
# 받기. 구역 회차 표지 지킴이(`<capa-scope-run…>`)는 화면 탭 줄이 걸므로 싣지 않는다.
LEAVE_SECTIONS: Final = ("capa-leave", "capa-leave-window")
# 브라우저가 보내는 상태 값·트리거 이름(자산 시험이 JS 글자와 대조한다).
STATE_NAMES: Final = ("outbox",)
TRIGGER_NAMES: Final[tuple[str, ...]] = ()
HOST_PATTERN: Final = re.compile(r"[A-Za-z0-9_-]+")
# 작업 줄 「편집 취소」(그 표의 초안 전체를 버림) 그림 — 표 도구 「되돌리기」(한 칸 되돌림 ·
# Ctrl+Z)의 휘어진 화살표와 가른다. 설비 마스터 · 시나리오 목록 「모두 버리기」
# (`save_section.discard_popover`)와 같은 그림이다(2026-11-12 남은 물음 보드 ③-11 (가) — 하는 일이
# 다른 두 단추를 헷갈리지 않게).
DISCARD_ICON: Final = ":material/delete_sweep:"
# 출납 묶어 보내기 쉼(ms) — 칸을 잇달아 고치면 마지막 고침 뒤 이만큼 조용할 때 한 번에
# 보낸다. 결정값은 이 한 줄이고 껍데기 `limits.sendMs` 로 JS 에 넘긴다(`grid_shared.batch_ms` —
# 개발 · 측정 사본은 실행 줄 `CAPA_DEV_BATCH_MS` 로 덮어쓴다. `eg_core.js` 의 `EG_SEND_MS` 는 그
# 칸이 없을 때만 쓰는 대비 값). 초안 없던 표의 첫 op · 붙여넣기 · 줄 지우기 단추 · 되돌리기 ·
# 다시 실행 · 표 밖 누름(focusout) · 창 숨김(visibilitychange) · 떠나기 신호 · 마운트 정리는 쉼을
# 기다리지 않는다.
SEND_MS: Final = 1000
_COMMENT_LINE: Final = re.compile(r"^\s*//")


def _drop_comment_lines(text: str) -> str:
    return "\n".join(line for line in text.splitlines() if not _COMMENT_LINE.match(line))


def _joined(parts: Sequence[str], *, drop_comments: bool) -> str:
    texts = []
    for name in parts:
        text = (_ASSETS / name).read_text(encoding="utf-8")
        if drop_comments:
            text = _drop_comment_lines(text)
        texts.append(text.strip("\n"))
    return "\n".join(text for text in texts if text) + "\n"


def leave_js() -> str:
    """떠나기 신호 조각 — `grid_shared.leave_js()` 글에서 `LEAVE_SECTIONS` 구획만 떼어 잇고 주석만
    든 줄을 걷는다."""
    text = grid_shared.leave_js()
    found = []
    for name in LEAVE_SECTIONS:
        match = re.search(
            rf"// <{re.escape(name)}>\n(?P<body>.*?)// </{re.escape(name)}>", text, re.S
        )
        if match is None:
            raise ValueError(f"떠나기 신호 조각에 구획 {name} 이 없습니다")
        found.append(_drop_comment_lines(match.group("body")).strip("\n"))
    return "\n".join(found) + "\n"


def registered_js(parts: Sequence[str] = JS_PARTS) -> str:
    """등록 JS — 떠나기 신호 조각(`leave_js`) 뒤에 `parts`(기본 `JS_PARTS`)를 잇고 주석만 든 줄을
    걷는다(줄 끝 주석·문자열 안 `//` 는 그대로)."""
    return leave_js() + _joined(parts, drop_comments=True)


def registered_css(parts: Sequence[str] = CSS_PARTS) -> str:
    """등록 CSS — `parts`(기본 `CSS_PARTS`)를 잇는다(CSS 파일에는 주석을 적지 않는다 — 자산 시험
    이 본다)."""
    return _joined(parts, drop_comments=False)


def feed_js() -> str:
    return _joined((FEED_JS,), drop_comments=True)


_GRID = st.components.v2.component(
    GRID_COMPONENT,
    html=(_ASSETS / "grid.html").read_text(encoding="utf-8"),
    css=registered_css(),
    js=registered_js(),
)
_GRID_ROWS = st.components.v2.component(
    ROWS_COMPONENT,
    html=(_ASSETS / "grid.html").read_text(encoding="utf-8"),
    css=registered_css(ROWS_CSS_PARTS),
    js=registered_js(ROWS_JS_PARTS),
)
_FEED = st.components.v2.component(FEED_COMPONENT, js=feed_js())


def feed_key(host: str) -> str:
    """feed 요소 key — 호스트 key 뒤에 `-feed` 를 붙인다(CCv2 key 에는 `__` 를 쓸 수 없다 — 트리거
    id 구분자라 1.63 이 `BidiComponentInvalidIdError` 로 멈춘다)."""
    return f"{_check_host(host)}-feed"


def _check_host(host: str) -> str:
    """호스트 key 는 영문·숫자·`_`·`-` 만, `__` 없이(CCv2 트리거 id 구분자)."""
    if not HOST_PATTERN.fullmatch(host) or "__" in host:
        raise ValueError(f"그리드 호스트 key 는 영문·숫자·_·- 만, __ 없이 씁니다: {host!r}")
    return host


def palette() -> dict[str, str]:
    """색은 회차마다 토큰에서 읽는다 — 테마를 바꾸면 같은 표가 새 색을 받는다(CSS `var(--eg-*)`)."""
    return {
        "font": tokens.FONT_FAMILY,
        "text": tokens.TEXT,
        "muted": tokens.TEXT_MUTED,
        # 그리드 둘레 · 칸 · 입력 칸 · 적용 전 변경 판 · 전체 화면 판은 페이지 바탕색이다(화면의
        # 다른 기본 표와 같은 꼴). 고친 칸 · 틀린 칸 · 잠긴 칸은 제 칠 그대로.
        "surface": tokens.SURFACE_PAGE,
        # 표 도구 단추 · 찾기 칸 바탕 — 화면의 다른 단추와 같은 꼴.
        "control": tokens.SURFACE,
        "subtle": tokens.SURFACE_SUBTLE,
        "header": tokens.HEADER_BACKGROUND,
        "border": tokens.BORDER,
        "border-strong": tokens.BORDER_STRONG,
        "accent": tokens.ACCENT,
        "on-accent": tokens.ACCENT_TEXT,
        "changed-fill": tokens.GRID_CHANGED_FILL,
        "changed-mark": tokens.GRID_CHANGED_MARK,
        "error-fill": tokens.GRID_ERROR_FILL,
        "error-line": tokens.GRID_ERROR_LINE,
        "warn-line": tokens.GRID_WARN_LINE,
        "lock-fill": tokens.GRID_LOCK_FILL,
        "selected-fill": tokens.GRID_SELECTED_FILL,
        "match-fill": tokens.GRID_MATCH_FILL,
        "pending": tokens.PENDING_MARK,
    }


# ------------------------------------------------------------------ 세션(부르는 쪽이 칸 이름을
# 정한다)


@dataclass(frozen=True)
class GridKeys:
    """한 그리드 호스트의 세션 칸 — 콜백이 쌓은 op(inbox), 마운트별 마지막 seq(applied), 마지막
    토스트, 일부러 버린 이력의 `gen`(discarded — 주면 「편집 취소」 직전에 보낸 op 를 알림 없이
    버린다).
    """

    inbox: str
    applied: str
    toast: str
    discarded: str | None = None


# 일부러 버린 이력 `gen` 을 몇 개까지 기억하는가(표마다 하나씩 쌓인다 — 늦게 온 op 도 덮는다).
DISCARDED_GENS = 16


@dataclass(frozen=True)
class TableSlot:
    """op 를 받을 표 하나 — 양식 색인(캐시)·규격과 그 표 초안·이력 세션 칸."""

    index: GridIndex
    spec: GridSpec
    cells_key: str
    history_key: str


def _state_value(key: str, name: str) -> object:
    """`st.session_state[key]` 의 `name` — 결과 객체는 매핑으로도 속성으로도 온다(대역은 속성)."""
    state = st.session_state.get(key)
    if isinstance(state, Mapping):
        return state.get(name)
    return getattr(state, name, None)


def outbox_value(host: str) -> object:
    """그리드 마운트의 상태 값 `outbox`(없으면 None)."""
    return _state_value(host, "outbox")


def collect_outbox(host: str, keys: GridKeys) -> None:
    """출납 콜백 몸통 — 새 op 만 inbox 에 덧붙이고 마운트별 seq 를 올린다(반영은 본문
    `apply_inbox`)."""
    applied = st.session_state.get(keys.applied)
    ops, memory = new_ops({host: outbox_value(host)}, applied if isinstance(applied, dict) else {})
    st.session_state[keys.applied] = memory
    if ops:
        inbox = st.session_state.get(keys.inbox)
        st.session_state[keys.inbox] = [*(inbox if isinstance(inbox, list) else []), *ops]


def history_of(history_key: str) -> HistoryState:
    """그 표의 이력 — 없으면 새 `gen` 으로 세운다(초안을 버리면 이력도 지워 다음 `gen` 은 다른
    값이다).
    """
    history = history_from(st.session_state.get(history_key))
    if history is None:
        history = new_history()
        st.session_state[history_key] = history
    return history


def draft_of(cells_key: str) -> DraftState | None:
    return draft_from(st.session_state.get(cells_key))


def draft_present(cells_key: str) -> bool:
    """그 표 초안 칸이 있는가 — 머리 띠 변경 칩 · 화면 탭 점 · 떠나기 확인이 세는 값이다(출납 콜백이
    둔 빈 초안 자리도 든다 — `scenario_edit_bar.pending_edit_pages`)."""
    return SessionSlot(cells_key, object).peek() is not None


def head_value(key: str) -> Hashable:
    """편집기 구역 머리 표지(AGENTS 9장 「구역 회차 규칙」 R2)에 넣는 세션 칸 값 — 목록 · 튜플은
    튜플로, 그 밖에 해시할 수 없는 값(표 · 사전)은 꼴 이름으로(있음 · 없음만 가른다)."""
    return _hashable(SessionSlot(key, object).peek())


def _hashable(value: object) -> Hashable:
    if isinstance(value, (list, tuple)):
        return tuple(_hashable(item) for item in value)
    if isinstance(value, Hashable):
        return value
    return type(value).__name__


def scenario_mark() -> str | None:
    """활성 시나리오 내용 토큰 — 적용 · 등록 · 불러오기가 바꾼다(편집기 구역 머리 표지)."""
    scenario = ACTIVE_SCENARIO.peek()
    return None if scenario is None else str(scenario.get("content_token"))


def draft_pending(cells_key: str) -> bool:
    """그 표에 적용하지 않은 초안이 있는가(누른 회차에 적용할 것이 있는지 · 단추 점의 조건)."""
    return change_counts(draft_of(cells_key))[0] > 0


def post_toast(keys: GridKeys, lines: Sequence[str]) -> None:
    """feed 로 갈 토스트 — 번호를 올려 브라우저가 새 것만 띄운다."""
    if not lines:
        return
    previous = st.session_state.get(keys.toast)
    number = previous.get("id", 0) if isinstance(previous, Mapping) else 0
    st.session_state[keys.toast] = {
        "id": (number if isinstance(number, int) else 0) + 1,
        "text": " · ".join(lines),
    }


def apply_inbox(keys: GridKeys, slots: Mapping[str, TableSlot]) -> bool:
    """inbox 의 op 를 표별로 나눠 그 표 초안·이력에 반영한다(지금 그리지 않는 표도 op 의 `table`
    로).
    받을 표가 없는 op 는 버리고 수를 알린다. 토스트를 남기고, 초안이 바뀌었으면 참."""
    pending = st.session_state.pop(keys.inbox, None)
    ops = [op for op in pending if isinstance(op, Op)] if isinstance(pending, list) else []
    # 사용자가 「편집 취소」 로 버린 이력의 op(누름 직전 출납 묶음 안에 남았던 편집)는 알리지 않고
    # 버린다 — 일부러 버린 편집을 「다시 고쳐 주세요」 라고 하지 않는다.
    quiet = _discarded_gens(keys)
    for op in [op for op in ops if op.gen in quiet]:
        slot = slots.get(op.table)
        # 출납 콜백이 둔 빈 초안 자리(`{"cells": {}, "bad": {}}`)는 걷는다 — 남으면 사이드바가
        # 「적용 전 편집」 으로 센다(반영 길은 결과 초안 None 을 적어 같은 일을 한다).
        if slot is not None and draft_of(slot.cells_key) is None:
            st.session_state[slot.cells_key] = None
    ops = [op for op in ops if op.gen not in quiet]
    if not ops:
        return False
    by_table: dict[str, list[Op]] = {}
    dropped = 0
    for op in ops:
        if op.table in slots:
            by_table.setdefault(op.table, []).append(op)
        else:
            dropped += 1
    lines: list[str] = []
    changed = False
    for table, table_ops in by_table.items():
        slot = slots[table]
        result = apply_ops(
            slot.index, slot.spec, draft_of(slot.cells_key), history_of(slot.history_key), table_ops
        )
        st.session_state[slot.cells_key] = result.draft
        st.session_state[slot.history_key] = result.history
        lines.extend(result.toasts)
        changed = changed or result.changed
    if dropped:
        lines.insert(0, DROPPED_TOAST.format(n=f"{dropped:,}"))
    post_toast(keys, lines)
    return changed


def _discarded_gens(keys: GridKeys) -> set[str]:
    if keys.discarded is None:
        return set()
    saved = st.session_state.get(keys.discarded)
    return {gen for gen in saved if isinstance(gen, str)} if isinstance(saved, list) else set()


def discard_table(slot_keys: tuple[str, str], keys: GridKeys | None = None) -> None:
    """그 표의 초안·이력을 지운다(적용·「편집 취소」·원본이 바뀜). 다음 회차에 새 `gen` 이 선다.

    `keys`(그 칸 `discarded` 가 있을 때)를 주면 사용자가 **일부러** 버린 것이다 — 버린 이력의
    `gen` 을 적어 두어, 버리기 직전에 보낸 op(출납 묶음 쉼 안의 편집 — 「편집 취소」 를 누른
    focusout 이 보낸다)를 `apply_inbox` 가 「표가 바뀌기 전에 보낸 편집 … 다시 고쳐 주세요」
    토스트 없이 버린다.
    """
    if keys is not None and keys.discarded is not None:
        history = history_from(st.session_state.get(slot_keys[1]))
        if history is not None:
            saved = st.session_state.get(keys.discarded)
            gens = [gen for gen in saved if isinstance(gen, str)] if isinstance(saved, list) else []
            st.session_state[keys.discarded] = [*gens, history["gen"]][-DISCARDED_GENS:]
    for key in slot_keys:
        st.session_state.pop(key, None)


# ------------------------------------------------------------------ data 짓기·그리기


def uses_rows(shell: Mapping[str, Any]) -> bool:
    """줄 규칙 표의 껍데기인가 — 그 등록(`_GRID_ROWS`)으로 그린다."""
    return any(key in shell for key in ROWS_SHELL_KEYS)


def shell_data(
    host: str,
    base: EditGridBase | None,
    spec: GridSpec | None,
    *,
    base_key: str,
    changes_label: str,
    suggest: Mapping[str, Suggestions] | None = None,
) -> dict[str, Any]:
    """껍데기 — 표가 없으면(읽기 보기) 표 없는 껍데기라 마운트는 그대로 남는다. `suggest` 는 글 +
    후보 칸의 후보(칸 이름 → `Suggestions` — 회차마다 부르는 쪽이 짓는다)로, 표 본문 ·
    `baseKey` 밖의 칸 `suggest` 에 싣는다."""
    _check_host(host)
    if base is None or spec is None:
        return empty_base(
            host=host, texts=texts_for_empty(changes_label=changes_label), palette=palette()
        )
    shell = encode_base(
        base.body,
        host=host,
        base_key=base_key,
        texts=texts(spec, changes_label=changes_label),
        palette=palette(),
        row_height=tokens.MONTH_GRID_ROW_HEIGHT_PX,
        limits=shell_limits(),
    )
    if suggest:
        shell["suggest"] = suggest_payload(spec, suggest)
    return shell


def shell_limits() -> dict[str, int]:
    """껍데기 상한 — 칸 수 상한(`LIMITS`)에 묶어 보내기 쉼 `sendMs`
    (`grid_shared.batch_ms(SEND_MS)`)를 더한다. 부를 때마다 읽는다 — 한 프로세스 안에서는 같은
    값이라 껍데기가 회차마다 같은 dict 로 남는다(해시 참조)."""
    return {**LIMITS, "sendMs": grid_shared.batch_ms(SEND_MS)}


def feed_data(
    host: str,
    slot: TableSlot | None,
    keys: GridKeys,
    *,
    base_key: str,
    filters: Mapping[int, Sequence[int]] | None = None,
    scope: str | None = None,
) -> dict[str, Any]:
    """feed — 그 표의 초안·이력과 마운트별 ack(반영한 마지막 seq)·마지막 토스트·필터·상태 줄
    편집 범위 글."""
    _check_host(host)
    applied = st.session_state.get(keys.applied)
    acks = applied if isinstance(applied, Mapping) else {}
    toast = st.session_state.get(keys.toast)
    toast_value = toast if isinstance(toast, Mapping) else None
    if slot is None:
        return encode_feed(
            None, None, None, host=host, base_key=base_key, acks=acks, toast=toast_value
        )
    feed = encode_feed(
        slot.index,
        draft_of(slot.cells_key),
        history_of(slot.history_key),
        host=host,
        base_key=base_key,
        acks=acks,
        toast=toast_value,
        filters=filters,
    )
    feed["scope"] = scope
    return feed


def hide_feed_style(host: str) -> str:
    """feed 요소 칸을 숨기는 페이지 CSS(스타일만이라 `st.html` 이 이벤트 칸으로 보낸다 — 자리를 먹지
    않는다)."""
    return f"<style>.st-key-{feed_key(_check_host(host))}{{display:none}}</style>"


def one_line_style(
    actions_box: str, action_row: str, grid_box: str, *, min_window_px: int, reserve_px: int
) -> str:
    """표 위 단추 줄(`action_row` — 작업 줄 칸 `actions_box` 의 끝 자식)과 표 도구 막대를 한 줄로
    세우는 페이지 CSS(설계 규칙 UI-LAY-11 · UI-ACC-02). 창 폭이 `min_window_px` 이상이면 그리드 칸
    (`grid_box` — 작업 줄 칸 바로 뒤 형제)을 단추 줄 높이 + 칸 간격만큼 끌어올리고, 막대를 단추 줄
    높이 · 같은 꼴로 맞추고, 왼쪽 `reserve_px` 를 비워 막대가 넘쳐도 단추를 덮지 않게 한다(값은 CSS
    변수로 그림자 DOM 안 막대에 내려간다 — `2.5rem` 은 단추 높이, `1rem` 은 세로 칸 간격). 그보다
    좁으면 막대가 표 바로 위 제 줄로 내려앉는다. 단추 줄 뒤에 표지 · 거부 칸이 서면 풀려 단추 → 그
    칸 → 막대 → 표 차례로 쌓인다(UI-LAY-03). 단추 줄은 제 폭만 차지하고 그리드보다 위에 있어야
    눌리고 막대도 눌린다."""
    return f"""<style>
.st-key-{action_row} {{
  width: fit-content;
  position: relative;
  z-index: 1;
}}
@media screen and (min-width: {min_window_px}px) {{
  [data-testid="stLayoutWrapper"]:has(
      > .st-key-{actions_box} > :last-child > .st-key-{action_row}
    ) + [data-testid="stLayoutWrapper"]:has(> .st-key-{grid_box}) {{
    margin-top: -3.5rem;
    --eg-toolbar-justify: flex-end;
    --eg-toolbar-reserve: {reserve_px}px;
    --eg-tb-height: 2.5rem;
    --eg-tb-radius: 8px;
    --eg-tb-font: 0.875rem;
  }}
}}
</style>"""


def render_edit_grid(
    host: str,
    shell: Mapping[str, Any],
    feed: Mapping[str, Any],
    *,
    on_outbox: Callable[[], None],
    page_style: str = "",
    rows: bool | None = None,
) -> None:
    """늘 같은 자리에서 부른다 — feed 요소, 그다음 무거운 요소(이 차례 고정). 둘 다 key 가
    고정이다. `page_style` 은 그 그리드를 둘러싼 칸의 페이지 CSS(`<style>…</style>`)다 — feed 를
    숨기는 스타일과 함께 이벤트 칸으로 가 자리를 먹지 않는다. `rows` 를 주면 그 등록으로 그린다 —
    표 없는 껍데기와 줄 규칙 표를 오가는 호스트(접속 명단)는 늘 `True` 를 줘 같은 key 의 등록이
    바뀌지 않게 한다(주지 않으면 껍데기 칸으로 가른다 — `uses_rows`)."""
    _check_host(host)
    st.html(hide_feed_style(host) + page_style)
    _FEED(key=feed_key(host), data=dict(feed), width="stretch")
    grid = _GRID_ROWS if (uses_rows(shell) if rows is None else rows) else _GRID
    grid(key=host, data=dict(shell), on_outbox_change=on_outbox, width="stretch")
