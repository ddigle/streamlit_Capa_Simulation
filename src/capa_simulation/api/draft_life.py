# Purpose: 탭마다 저장 안 한 서버 편집본의 수명을 재고 지난 것을 버리며 그 탭에 알린다.

"""서버 편집본 수명(끝 검토 R3 (가) — L03 권장 「오래 손대지 않으면 버림」).

지금 앱은 저장 안 한 편집이 Streamlit 세션에 살아, 연결이 끊긴 지 2분(`disconnectedSessionTTL`)이
지나면 세션과 함께 사라지고 다시 붙은 탭에 `GL-08`(「연결이 오래 끊겨 저장하지 않은 고침이
사라졌습니다.」)을 띄운다. 새 서버는 편집본을 탭마다 메모리에 들고(결정 7) 새로고침에도 이어 쓰므로
(4차 — `scenario_save.resume_source`) 세션 끝이 없다. 그 자리를 이 모듈이 맡는다.

- **시계는 탭 하나**(사람, 브라우저 탭)다. 그 탭의 쓰기 요청(GET · HEAD 밖)이 그 탭이 쥔 편집본
  (시나리오 · 편집 표 초안 · 설비 마스터 · Space 배치 · 입력 비가동)을 바꿨으면 「고침」 이다 —
  요청 앞뒤 표지(`_signature`)를 견준다. 열기만 한 요청 · 읽기는 시계를 밀지 않는다.
- **버림**: 마지막 고침 뒤 `ttl_seconds()`(기본 24시간 — 환경 변수 `CAPA_WEB_DRAFT_TTL_HOURS` 한
  곳)가 지나면 그 탭의 편집본을 한꺼번에 버린다(버리기 창구들과 같은 길 — `FORGET_HOOKS` · 표 초안 ·
  설비 편집본 곁 칸). 버리면 사라지는 것이 없는 편집본(열기만 한 것)은 그 탭이 같은 시간 동안 아무
  요청도 하지 않았을 때만 말없이 버린다(쓰는 중인 탭의 번호를 빼앗지 않게). 시나리오 편집을 버렸으면
  그 탭의 불러온 기록도 지운다(`scenario_edits.forget_load`) — 다시 불러올 때까지 저장 · 복제가
  서버가 다시 선 뒤와 같은 글로 막힌다(화면에 남은 편집 값 없이 서지 않게).
- **언제 보나**: 요청마다 그 탭 몫을 처리기 **앞에서** 본다 — 새로고침 이어 쓰기 · 다시 열기가 버릴
  편집본을 되살리지 않게(만료 전이면 이어 쓰고 뒤면 새로). 닫힌 탭 몫은 가벼운 주기
  (`SWEEP_SECONDS`)로 어느 요청이든 들어올 때 스레드 풀에서 한 번 훑는다. 그 탭에 처리 중인
  요청이 있으면 다음 차례로 미룬다.
- **알림**: 버린 것이 있으면 그 탭의 다음 껍데기 상태(`GET /shell/status`)가 `shell/alerts` 덩이에
  `GL-08` 꼴 사건 알림(고정 id — 같은 탭은 한 번만 띄움)을, `data.drafts.expired` 에 화면이 쥔
  편집본 번호를 버리게 할 표지와 버린 번호 목록(`drafts` — 화면 쓰기 문이 그 번호를 실은 쓰기만
  막는다)을 싣는다. 표지는 처음 실은 뒤 `TOLD_GRACE_SECONDS` 동안 다시 실린다
  (같은 때 나간 다른 상태 응답에 묻히지 않게 — 화면이 id 로 한 번만 받는다).
- **설비 시나리오 쌍 이어 쓰기**: 쌍은 브라우저 값이라 새로고침하면 기본값으로 돌아간다. 그 탭이
  저장 안 한 설비 편집이나 입력 비가동을 쥐었고 마지막 그 고침의 쌍이 기본값이 아니면, 쌍 머리 없이
  온 요청을 그 쌍으로 읽고(`DraftLife` — `X-Capa-Eq` 가 비었을 때만) 껍데기 상태가
  `data.drafts.equipment_pair` 로 알려 화면이 쌍을 들게 한다. 쌍 머리 없이(새 세션 기본값) 고친
  탭은 그 편집이 선 쌍(그때 기본값)을 적어 두고, 남의 저장 · 발행으로 기본값이 옮은 뒤에만 그
  쌍으로 읽는다 — 지금 앱 세션은 첫 회차에 고정한 쌍에 남아 낡은 세션이 되지(「일정 잠김」 ·
  EQ-19) 편집을 공통 대장 다시 열기로 버리지 않는다.
- **버린 직후의 계산 대상**: 화면이 아직 든 `source=draft:<버린 번호>` 는 기록이 걷히기 전까지 그
  바탕 리비전으로 읽는다(404 대신 — 그 응답이 버린 기록을 싣는다).
- 메모리 한 벌(한 프로세스 전제 — 편집본 장부들과 같다). 서버가 다시 서면 비워진다.
"""

from __future__ import annotations

import os
import threading
import time
import uuid
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Final

from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# 수명 설정 한 곳 — 시간 단위(소수 가능). 비었거나 꼴이 틀리면 기본값.
TTL_ENV: Final = "CAPA_WEB_DRAFT_TTL_HOURS"
DEFAULT_TTL_HOURS: Final = 24.0
# 닫힌 탭 몫을 훑는 간격(초) — 수명이 이보다 짧은 시험 판은 수명의 4분의 1.
SWEEP_SECONDS: Final = 60.0
# 알림 표지를 처음 실은 뒤 다시 싣는 동안(초).
TOLD_GRACE_SECONDS: Final = 120.0
# 지금 앱 세션 만료 알림 코드 — 같은 「이 탭의 저장 안 한 고침이 사라짐」 갈래다(상태 설계 3-3
# 「만료로 없어졌으면 GL-08 꼴」).
NOTICE_CODE: Final = "GL-08"
NO_TAB: Final = "-"
FAMILIES: Final = ("scenario", "equipment", "manual_downtime")
# 버린 것 이름(알림 전문) — 갈래 차례 그대로.
FAMILY_LABELS: Final = {
    "scenario": "시나리오 편집(기준 정보 · 생산 계획)",
    "equipment": "설비 편집(설비 마스터 · Space 배치)",
    "manual_downtime": "입력 비가동 편집",
}
# 시나리오 편집을 버린 탭은 다시 불러오기 전까지 저장 · 복제가 거절돼(`scenario_edits.forget_load`)
# 그 사이 고친 값이 헛 편집이 되므로, 두 글 모두 다시 불러오기를 먼저 말한다.
SHORT_TEXT: Final = (
    "{span} 넘게 고치지 않아 저장하지 않은 고침을 버렸습니다 — 다시 불러온 뒤 편집하세요."
)
FULL_TEXT: Final = (
    "이 탭에서 {span} 넘게 고치지 않아 저장하지 않은 고침을 버렸습니다 — {lost}. 저장한 데이터는 "
    "그대로입니다. 다시 불러온 뒤 편집하세요."
)
CAUSE_TEXT: Final = "마지막 고침 뒤 {span_subject} 지나 이 탭의 저장 안 한 편집본을 버림"

Key = tuple[str, str]
Pair = tuple[str, str | None]


def ttl_seconds() -> float:
    """편집본 수명(초) — 부를 때 환경 변수를 읽는다(시험 · 시험 빌드가 짧게 둔다)."""
    raw = os.environ.get(TTL_ENV, "").strip()
    try:
        hours = float(raw) if raw else DEFAULT_TTL_HOURS
    except ValueError:
        hours = DEFAULT_TTL_HOURS
    if not hours > 0:
        hours = DEFAULT_TTL_HOURS
    return hours * 3600.0


def sweep_seconds() -> float:
    return min(SWEEP_SECONDS, ttl_seconds() / 4)


def span_text(seconds: float) -> str:
    """수명 글 — 「24시간」 · 「30분」 · 「20초」(소수는 한 자리)."""
    for unit, size in (("시간", 3600.0), ("분", 60.0)):
        if seconds >= size:
            value = round(seconds / size, 1)
            return f"{value:g}{unit}"
    return f"{round(seconds, 1):g}초"


def _now() -> float:
    """벽시계 — 시험이 바꿔 낀다."""
    return time.time()


@dataclass
class _Tab:
    """한 탭의 시계 — 마지막 고침 · 마지막 요청 · 마지막 설비 고침의 쌍 · 처리 중 요청 수."""

    edited: float
    seen: float
    pair: Pair | None = None
    busy: int = 0
    # `pair` 를 쌍 머리 없는 고침(새 세션 기본값)에서 적었나 — 그러면 기본값이 옮은 뒤에만
    # 이어 쓴다.
    pair_default: bool = False


@dataclass
class Expired:
    """버린 기록 — 그 탭의 다음 껍데기 상태가 알린다."""

    id: str
    at: float
    span: str
    # 버리면 사라지는 것이 있었던 갈래(비면 말없이 버린 것 — 알림 없이 번호만 버리게 한다).
    lost: tuple[str, ...]
    told_at: float | None = None
    # 버린 시나리오 편집본 번호 → 그 바탕 리비전. 버린 직후 화면이 아직 들고 있는 계산 대상
    # `draft:<번호>` 를 그 리비전으로 읽어(`stale_sources`) 404 없이 알림을 받게 한다.
    sources: dict[str, str] = field(default_factory=dict)
    # 버린 편집본 번호 모두(시나리오 편집본 · 편집 표 초안 · 설비 마스터 · 설비 편집본).
    # 화면의 오래 둔 탭 첫 쓰기 문(writeWatch)이 이 번호를 주소 · 본문에 실은 쓰기만 망에 내지
    # 않는다 — 편집본이 아닌 같은 꼴 번호(VOC 글 · 설비 시나리오 · 일정 리비전)를 실은 쓰기는
    # 그대로 나간다.
    drafts: tuple[str, ...] = ()


@dataclass
class _Book:
    lock: threading.Lock = field(default_factory=threading.Lock)
    # 버리기는 한 번에 하나(같은 탭을 두 요청이 함께 버리지 않게).
    expiring: threading.RLock = field(default_factory=threading.RLock)
    tabs: dict[Key, _Tab] = field(default_factory=dict)
    notes: dict[Key, Expired] = field(default_factory=dict)
    last_sweep: float = 0.0


BOOK: Final = _Book()


def clear() -> None:
    """시험 · 다시 세움 — 시계 · 기록을 모두 비운다."""
    with BOOK.lock:
        BOOK.tabs.clear()
        BOOK.notes.clear()
        BOOK.last_sweep = 0.0


# --------------------------------------------------------------------------- 편집본 장부 맞댐
# 갈래마다 장부의 겉(번호 · 판)만 읽는다. 설비 편집은 그 탭 설비 편집본 하나(R2 — `space_draft`)와
# 그 위 설비 마스터 표 모양(`equipment_drafts` — 번호 · 판)이다.
def _grid_drafts(user: str, tab: str) -> list[Any]:
    from capa_simulation.api import grid_drafts

    with grid_drafts.BOOK._lock:
        return [
            item
            for item in grid_drafts.BOOK._drafts.values()
            if item.handle.key.user == user and item.handle.key.tab == tab
        ]


def _space_draft(user: str, tab: str) -> Any:
    """그 탭 설비 편집본(다시 세우지 않고 본다)."""
    from capa_simulation.api import space_draft

    return space_draft.peek(user, tab)


def _master(user: str, tab: str) -> Any:
    from capa_simulation.api import equipment_drafts

    return equipment_drafts.BOOK.previous(user, tab)


def _scenario(user: str, tab: str) -> Any:
    from capa_simulation.api import scenario_edits

    return scenario_edits.EDITS.slot(user, tab)


def _signature(user: str, tab: str) -> dict[str, Any]:
    """그 탭이 쥔 편집본의 겉 표지 — 고침마다 바뀌는 판 · 번호(쓰기 요청 앞뒤로 견준다)."""
    held = _scenario(user, tab)
    grids = _grid_drafts(user, tab)
    master = _master(user, tab)
    space = _space_draft(user, tab)
    scenario = (
        None
        if held is None
        else (held.edit_id, held.epoch, id(held.active), id(held.staged), len(held.virtual))
    )

    def grid_marks(family: str) -> tuple[Any, ...]:
        return tuple(
            sorted(
                (item.handle.draft_id, item.rev, item.applied, id(item.draft))
                for item in grids
                if item.handle.key.family == family
            )
        )

    return {
        "scenario": (scenario, grid_marks("scenario")),
        "equipment": (
            # 설비 마스터 표의 판(`rev`)은 행 불러오기 · 「오늘」 맞춤에도 오른다 — 고침은 그 탭
            # 설비 편집본(아래 — 세대 · 표 묶음)이 센다.
            None if master is None else (master.handle.draft_id,),
            None
            if space is None
            else (
                space.draft_id,
                space.generation,
                id(space.frames),
                id(space.fab),
                len(space.overlay),
                space.floor_values_pending(),
            ),
        ),
        "manual_downtime": grid_marks("manual_downtime"),
    }


def _holds(user: str, tab: str) -> bool:
    signature = _signature(user, tab)
    scenario, grids = signature["scenario"]
    master, spaces = signature["equipment"]
    return any((scenario, grids, master, spaces, signature["manual_downtime"]))


def holders() -> set[Key]:
    """편집본을 쥔 (사람, 탭) 모두."""
    from capa_simulation.api import equipment_drafts, grid_drafts, scenario_edits, space_draft

    found: set[Key] = set()
    with scenario_edits.EDITS._lock:
        found.update(scenario_edits.EDITS._slots)
    with grid_drafts.BOOK._lock:
        found.update(
            (item.handle.key.user, item.handle.key.tab)
            for item in grid_drafts.BOOK._drafts.values()
        )
    with equipment_drafts.BOOK._lock:
        found.update(equipment_drafts.BOOK._slots)
    with space_draft.STORE.lock:
        found.update(space_draft.STORE._by_key)
    return found


def _equipment_work(user: str, tab: str) -> bool:
    """저장 안 한 설비 편집 — 그 탭 설비 편집본 하나의 셈(설비 마스터 칸 고침 · 다른 두 표 · 못 읽은
    칸 · Space 배치 · 층 값)과 FAB 대기분(`space_draft.unsaved_state` — 다시 세우지 않고 본다)."""
    from capa_simulation.api import space_draft

    count, fab = space_draft.unsaved_state(user, tab)
    return count > 0 or fab


def _schedule_work(user: str, tab: str) -> bool:
    """저장 안 한 **일정** 편집이 있나(일곱 칸 · 비가동 일정 — `space_draft.schedule_edits`)."""
    from capa_simulation.api import space_draft

    held = space_draft.peek(user, tab)
    return held is not None and space_draft.schedule_edits(held) > 0


def _manual_source(user: str, tab: str) -> Pair | None:
    """저장 안 한 입력 비가동 초안이 선 (설비 시나리오, 일정 리비전). 고친 칸이 없으면 None."""
    from capa_simulation.api.available_equipment_view import manual_draft_source

    return manual_draft_source(user, tab)


def losses(user: str, tab: str) -> tuple[str, ...]:
    """그 탭을 버리면 사라지는 것이 있는 갈래(차례는 `FAMILIES`)."""
    from capa_simulation.api import scenario_save
    from capa_simulation.services.edit_grid import change_counts

    lost: list[str] = []
    held = _scenario(user, tab)
    grids = _grid_drafts(user, tab)
    if (held is not None and scenario_save.has_work(held)) or any(
        item.handle.key.family == "scenario" and change_counts(item.draft)[0] > 0 for item in grids
    ):
        lost.append("scenario")
    if _equipment_work(user, tab):
        lost.append("equipment")
    if any(
        item.handle.key.family == "manual_downtime" and change_counts(item.draft)[0] > 0
        for item in grids
    ):
        lost.append("manual_downtime")
    return tuple(lost)


def held_ids(user: str, tab: str) -> tuple[str, ...]:
    """그 탭이 쥔 편집본 번호 모두 — `drop_tab` 이 버릴 것(버리기 **앞에서** 읽는다: 시나리오
    편집본을 버리는 훅이 그 탭 편집 표 초안을 먼저 닫는다)."""
    from capa_simulation.api import production_plan

    found: list[str] = []
    held = _scenario(user, tab)
    if held is not None:
        found.append(held.edit_id)
    found.extend(item.handle.draft_id for item in _grid_drafts(user, tab))
    found.extend(
        grid.handle.draft_id
        for grid in list(production_plan._GRID_SLOTS.values())
        if grid.handle.key.user == user and grid.handle.key.tab == tab
    )
    master = _master(user, tab)
    if master is not None:
        found.append(master.handle.draft_id)
    space = _space_draft(user, tab)
    if space is not None:
        found.append(space.draft_id)
    return tuple(dict.fromkeys(item for item in found if item))


def drop_tab(user: str, tab: str) -> None:
    """그 탭의 편집본을 모두 버린다 — 버리기 창구와 같은 길(시나리오 편집본은 `FORGET_HOOKS` 가 두
    화면 표 초안을 닫는다)과 곁 칸(편집 표 연결 · 생산 계획 바닥 칸 · 설비 마스터 곁 칸)."""
    from capa_simulation.api import (
        equipment_drafts,
        equipment_tables,
        grid_drafts,
        production_plan,
        reference_data,
        scenario_edits,
        space_draft,
    )

    held = _scenario(user, tab)
    if held is not None:
        scenario_edits.EDITS.drop(held.edit_id, user=user)
    for item in _grid_drafts(user, tab):
        grid_drafts.BOOK.close(item.handle.draft_id, user)
        with reference_data._LINKS_LOCK:
            reference_data._LINKS.pop(item.handle.draft_id, None)
    for slot, grid in list(production_plan._GRID_SLOTS.items()):
        if grid.handle.key.user == user and grid.handle.key.tab == tab:
            production_plan._GRID_SLOTS.pop(slot, None)
    master = _master(user, tab)
    if master is not None:
        equipment_drafts.BOOK.close(master.handle.draft_id, user)
        with equipment_tables._LANES_LOCK:
            equipment_tables._LANES.pop(master.handle.draft_id, None)
    space_draft.reset(user, tab, keep_fab=False)


# --------------------------------------------------------------------------- 시계 · 버림
def _expire(key: Key, now: float) -> Expired | None:
    """그 탭이 수명을 넘었으면 버리고 기록을 남긴다(넘지 않았거나 처리 중이면 None)."""
    ttl = ttl_seconds()

    def due() -> _Tab | None:
        with BOOK.lock:
            entry = BOOK.tabs.get(key)
            if entry is None or entry.busy or now - entry.edited <= ttl:
                return None
            return entry

    if due() is None:  # 거의 모든 요청 — 버리기 잠금을 기다리지 않는다
        return None
    with BOOK.expiring:
        entry = due()
        if entry is None:
            return None
        idle = now - entry.seen > ttl
        user, tab = key
        if not _holds(user, tab):
            with BOOK.lock:
                entry.edited = now
            return None
        lost = losses(user, tab)
        if not lost and not idle:
            # 잃을 것이 없고 쓰는 중인 탭 — 번호를 빼앗지 않고 시계만 다시 건다.
            with BOOK.lock:
                entry.edited = now
            return None
        held = _scenario(user, tab)
        sources = {} if held is None else {held.edit_id: held.revision_id}
        dropped = held_ids(user, tab)
        drop_tab(user, tab)
        if "scenario" in lost:
            # 버린 시나리오 편집 값이 화면에 남아 있을 수 있다 — 그 탭의 불러온 기록도 지워 저장 ·
            # 복제가 편집 없이 서지 않고 서버가 다시 선 뒤와 같은 글로 막히게 한다(잃을 것 없이
            # 말없이 버린 탭 · 설비 편집만 버린 탭은 화면이 리비전 그대로라 기록을 둔다).
            from capa_simulation.api import scenario_edits

            scenario_edits.EDITS.forget_load(user, tab)
        if tab == NO_TAB:
            # 탭 머리 없이 연 편집본(도구 · 시험) — 알릴 탭이 없다.
            with BOOK.lock:
                entry.edited = now
            return None
        record = Expired(
            f"drafts-expired-{uuid.uuid4().hex[:12]}",
            now,
            span_text(ttl),
            lost,
            sources=sources,
            drafts=dropped,
        )
        with BOOK.lock:
            before = BOOK.notes.get(key)
            if before is not None and before.told_at is None:
                merged = tuple(name for name in FAMILIES if name in before.lost or name in lost)
                kept = {**before.sources, **sources}
                ids = tuple(dict.fromkeys((*before.drafts, *dropped)))
                record = Expired(before.id, now, record.span, merged, sources=kept, drafts=ids)
            BOOK.notes[key] = record
            entry.edited = now
            entry.pair = None
        return record


def sweep(now: float | None = None) -> list[Key]:
    """닫힌 탭 몫까지 훑는다 — 넘은 탭을 버리고 다 쓴 시계 · 기록을 걷는다. 버린 탭 목록."""
    now = _now() if now is None else now
    ttl = ttl_seconds()
    held = holders()
    with BOOK.lock:
        BOOK.last_sweep = now
        for key in held:
            BOOK.tabs.setdefault(key, _Tab(edited=now, seen=now))
        due = [key for key, entry in BOOK.tabs.items() if now - entry.edited > ttl]
    dropped = [key for key in due if _expire(key, now) is not None]
    with BOOK.lock:
        for key, entry in list(BOOK.tabs.items()):
            if key not in held and not entry.busy and now - entry.seen > ttl:
                del BOOK.tabs[key]
        for key, note in list(BOOK.notes.items()):
            told = note.told_at is not None and now - note.told_at > TOLD_GRACE_SECONDS
            if told or now - note.at > ttl:
                del BOOK.notes[key]
        live = set(BOOK.tabs)
    # 편집본 없이 남은 Space 「호기 정보」 창 칸 판정 메모(칸 확인만 한 탭) — 편집본도 시계도
    # 없는 탭 몫은 걷는다(편집본을 쥔 탭의 메모는 그 편집본을 버릴 때 `space_draft.reset` 이
    # 걷는다).
    from capa_simulation.api import space_draft

    space_draft.STORE.forget_sheets_except(held | live)
    return dropped


@dataclass(frozen=True)
class Entered:
    """처리기 앞에서 본 것 — 쓰기 앞 표지 · 쌍 머리 없는 요청이 이어 쓸 쌍."""

    before: dict[str, Any] | None
    resume: Pair | None
    # 이어 쓸 쌍이 쌍 머리 없는 고침에서 적은 것(기본값이 옮은 뒤 — 응답 머리로 화면이 그 쌍을
    # 든다).
    pinned: bool = False


def _default_selection() -> Pair | None:
    """지금 새 세션 기본값(최신 공식 발행 — `_default_selection`). 설비 DB 를 못 열면 None."""
    from capa_simulation import equipment_scenario_activation as activation
    from capa_simulation.api import space_editor
    from capa_simulation.persistence.equipment_cache import load_equipment_scenario_catalog

    try:
        database = space_editor.equipment_database()
        return activation._default_selection(load_equipment_scenario_catalog(database))
    except Exception:  # noqa: BLE001 — 판정 못 하면 이어 쓰지 않는다(기본값 그대로).
        return None


def _follows(
    pair: Pair, default: Pair | None, *, equipment: bool, manual: bool, schedule: bool
) -> bool:
    """옮은 기본값에서도 이 탭의 편집이 같은 저장본 위의 고침인가 — 설비 편집(`equipment`)은 일정 쪽
    내용이, 입력 비가동 초안(`manual`)은 그 값이 같으면 그렇다. 그 사이 공식 발행이 다른 쪽만 바꾼
    것이면 옛 쌍에 묶지 않고 새 기본값을 따라간다. 일정 편집(`schedule`)을 든 탭은 그 사이가 다른
    시나리오의 「함께 넣기」 뿐이어도 따라간다 — 새 기본값 위에 다시 얹는다(`space_draft._rebuild`).
    설비 DB 를 못 열면 아니다."""
    if default is None or pair[0] != default[0] or pair[1] is None or default[1] is None:
        return False
    from capa_simulation.api import pair_move, space_editor
    from capa_simulation.persistence.equipment_cache import get_equipment_repository

    try:
        database = str(space_editor.equipment_database())
        repository = get_equipment_repository(database)
        found = [repository.schedule_revision_summary(item) for item in (pair[1], default[1])]
        spread = schedule and pair_move.spread_only(database, pair[1], default[1])
    except Exception:  # noqa: BLE001 — 판정 못 하면 그 편집이 선 쌍으로 읽는다.
        return False
    before, after = found
    if before is None or after is None:
        return False
    return (not equipment or spread or before.content_id == after.content_id) and (
        not manual or before.manual_hash == after.manual_hash
    )


def _default_pin(user: str, tab: str) -> Pair | None:
    """쌍 머리 없는 고침이 선 쌍 — 그 탭 설비 편집본을 세운 기본값(시나리오, 일정 리비전). 저장 안
    한 설비 편집이 있을 때만이다(제 저장 뒤 FAB 대기분만 남긴 편집본은 옛 저장본을 든 채라 그 쌍을
    적으면 제 저장 뒤 옛 리비전으로 읽힌다). 설비 편집이 없으면 입력 비가동 초안이 선 쌍이다."""
    from capa_simulation.api import space_draft

    held = space_draft.peek(user, tab)
    if held is not None and held.pair is None and held.schedule_id is not None and held.unsaved():
        return held.scenario_id, held.schedule_id
    return _manual_source(user, tab)


def _resume_pair(key: Key) -> tuple[Pair | None, bool]:
    """그 탭이 이어 쓸 설비 시나리오 쌍 — 마지막 설비(입력 비가동) 고침의 쌍이 기본값이 아니고 저장
    안 한 그 편집이 아직 있을 때만(쌍 머리 없이 고친 쌍은 기본값이 다른 값으로 옮았을 때만).
    없어졌으면 쌍 기록을 지운다(다음 요청이 다시 보지 않게). 둘째 값은 쌍 머리 없는 고침에서 적은
    쌍인가."""
    with BOOK.lock:
        entry = BOOK.tabs.get(key)
        pair = None if entry is None else entry.pair
        from_default = entry is not None and entry.pair_default
    if pair is None:
        return None, False
    equipment, manual = _equipment_work(*key), _manual_source(*key) is not None
    if equipment or manual:
        if from_default:
            default = _default_selection()
            if pair == default or _follows(
                pair, default, equipment=equipment, manual=manual, schedule=_schedule_work(*key)
            ):
                return None, False
        return pair, from_default
    with BOOK.lock:
        if entry is not None and entry.pair == pair:
            entry.pair = None
    return None, False


def enter(key: Key, *, write: bool, pair_known: bool) -> Entered:
    """처리기 앞(스레드 풀) — 그 탭 몫 버림 → 주기 훑기 → 마지막 요청 시각 → 쓰기 앞 표지 · 이어
    쓸 쌍.
    처리 중 표지(`busy`)를 올린다 — 처리기 뒤 `leave` 가 내린다."""
    now = _now()
    with BOOK.lock:
        entry = BOOK.tabs.get(key)
        if entry is None:
            entry = BOOK.tabs[key] = _Tab(edited=now, seen=now)
        sweep_due = now - BOOK.last_sweep >= sweep_seconds()
    _expire(key, now)
    if sweep_due:
        sweep(now)
    with BOOK.lock:
        entry = BOOK.tabs.setdefault(key, _Tab(edited=now, seen=now))
        entry.seen = now
        entry.busy += 1
    before = _signature(*key) if write else None
    resume, pinned = (None, False) if pair_known else _resume_pair(key)
    return Entered(before, resume, pinned)


def leave(key: Key, before: dict[str, Any] | None, pair: Pair | None) -> None:
    """처리기 뒤(스레드 풀) — 쓰기가 편집본을 바꿨으면 그 탭 시계를 민다(설비 쪽이 바뀌었으면 그때
    쌍을 적는다 — 쌍 머리 없는 고침이면 그 편집이 선 기본값 쌍). 처리 중 표지를 내린다."""
    now = _now()
    after = _signature(*key) if before is not None else None
    moved = (
        before is not None
        and after is not None
        and any(after[family] != before[family] for family in ("equipment", "manual_downtime"))
    )
    pinned = _default_pin(*key) if moved and pair is None else None
    with BOOK.lock:
        entry = BOOK.tabs.setdefault(key, _Tab(edited=now, seen=now))
        entry.busy = max(0, entry.busy - 1)
        if before is not None and after != before:
            entry.edited = now
            if moved:
                entry.pair = pair if pair is not None else pinned
                entry.pair_default = pair is None and pinned is not None


def quick(key: Key, *, pair_known: bool) -> bool:
    """처리기 앞을 스레드 풀 없이 끝내도 되나(읽기 · 그 탭이 넘지 않음 · 훑을 때 아님 · 쌍 머리가
    있거나 이어 쓸 쌍 기록이 없음) — 되면 마지막 요청 시각 · 처리 중 표지를 여기서 올린다."""
    now = _now()
    with BOOK.lock:
        entry = BOOK.tabs.get(key)
        if entry is None or now - entry.edited > ttl_seconds():
            return False
        if now - BOOK.last_sweep >= sweep_seconds():
            return False
        if not pair_known and entry.pair is not None:
            return False
        entry.seen = now
        entry.busy += 1
        return True


def release(key: Key) -> None:
    with BOOK.lock:
        entry = BOOK.tabs.get(key)
        if entry is not None:
            entry.busy = max(0, entry.busy - 1)


# --------------------------------------------------------------------------- 껍데기 상태 몫
# 이 요청이 쌍 머리 없이 와 이어 쓸 쌍으로 읽혔으면 그 쌍(껍데기 상태가 화면에 알린다).
_RESUMED: ContextVar[Pair | None] = ContextVar("capa_resumed_equipment_pair", default=None)


def notice(record: Expired) -> dict[str, Any]:
    """`GL-08` 꼴 사건 알림 — 세션 칸 없이 짓는다(화면 · 주소 없음 — 어느 화면의 일도 아니다)."""
    from capa_simulation import alerts
    from capa_simulation.services.korean_particle import with_subject_particle

    entry = alerts.spec(NOTICE_CODE)
    lost = " · ".join(FAMILY_LABELS[name] for name in record.lost)
    short = SHORT_TEXT.format(span=record.span)
    return {
        "id": record.id,
        "code": NOTICE_CODE,
        "kind": entry.kind,
        "level": entry.level,
        "short": alerts.short_text(short),
        "full": FULL_TEXT.format(span=record.span, lost=lost),
        "cause": CAUSE_TEXT.format(span_subject=with_subject_particle(record.span)),
    }


def shell_parts(key: Key) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """껍데기 상태에 싣는 몫 — (알림 줄, `data.drafts`). 버린 기록은 처음 실은 뒤 잠시 다시
    싣는다."""
    now = _now()
    record: Expired | None = None
    with BOOK.lock:
        found = None if key[1] == NO_TAB else BOOK.notes.get(key)
        if found is not None and (
            found.told_at is None or now - found.told_at <= TOLD_GRACE_SECONDS
        ):
            if found.told_at is None:
                found.told_at = now
            record = found
    resumed = None if key[1] == NO_TAB else _RESUMED.get()
    drafts: dict[str, Any] = {
        "expired": None
        if record is None
        else {
            "id": record.id,
            "families": list(record.lost),
            "span": record.span,
            "drafts": list(record.drafts),
        },
        "equipment_pair": None
        if resumed is None
        else {"scenario": resumed[0], "revision": resumed[1]},
    }
    return ([notice(record)] if record is not None and record.lost else []), drafts


# --------------------------------------------------------------------------- 요청 문지기
_READS: Final = frozenset({"GET", "HEAD"})
_SOURCE: Final = "source"
_DRAFT_PREFIX: Final = "draft:"


def stale_sources(key: Key) -> dict[str, str]:
    """그 탭이 방금 버린 시나리오 편집본 번호 → 바탕 리비전(기록이 걷히기 전까지)."""
    with BOOK.lock:
        record = BOOK.notes.get(key)
        return {} if record is None else dict(record.sources)


def rewrite_source(query: bytes, sources: dict[str, str]) -> bytes | None:
    """질의 `source=draft:<버린 번호>` 를 그 바탕 리비전(`revision:<id>`)으로 — 고칠 것이 없으면
    None. 버린 직후 화면의 계산 · 껍데기 상태 요청이 404 대신 리비전으로 답을 받는다(머리
    `X-Capa-Draft` 「-」 · 버린 기록과 함께)."""
    from urllib.parse import parse_qsl, urlencode

    pairs = parse_qsl(query.decode("latin-1"), keep_blank_values=True)
    changed = False
    out: list[tuple[str, str]] = []
    for name, value in pairs:
        if name == _SOURCE and value.startswith(_DRAFT_PREFIX):
            revision = sources.get(value.removeprefix(_DRAFT_PREFIX))
            if revision is not None:
                value = f"revision:{revision}"
                changed = True
        out.append((name, value))
    return urlencode(out).encode("latin-1") if changed else None


def _pinned_sender(send: Send, pair: Pair) -> Send:
    """응답 머리에 쌍 옮김 머리(`X-Capa-Eq-Moved` — 알림 표지 없이)를 단다. 이 요청이 그 쌍에서 더
    앞당겼으면(`pair_move.advance`) 앞당긴 쌍이다."""
    from capa_simulation.api import pair_move

    async def sender(message: Message) -> None:
        if message["type"] == "http.response.start":
            held = pair_move.effective(pair) or pair
            value = f"{held[0]}:{held[1] or ''}".encode("latin-1")
            headers = [*message.get("headers", []), (pair_move.MOVED_HEADER, value)]
            message = {**message, "headers": headers}
        await send(message)

    return sender


class DraftLife:
    """창구 요청마다 그 탭의 편집본 수명을 본다(순수 ASGI — `EquipmentPairGate` 안쪽).

    처리기 앞에서 그 탭 몫을 버리고(수명을 넘었으면) 주기 훑기를 하며, 쌍 머리 없이 온 요청은 이어
    쓸 쌍이 있으면 그 쌍으로 읽힌다. 방금 버린 편집본 계산 대상은 바탕 리비전으로 고쳐 넘긴다.
    쓰기 요청은 앞뒤 표지를 견주어 시계를 민다. 탭 머리가 없는 요청(내려받기)은 주기 훑기만
    한다."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        from capa_simulation.api import equipment_scenarios, scenario_edits

        user, tab = scenario_edits.request_who()
        if tab == NO_TAB:
            if _now() - BOOK.last_sweep >= sweep_seconds():
                await run_in_threadpool(sweep)
            await self.app(scope, receive, send)
            return
        key = (user, tab)
        write = str(scope.get("method", "GET")).upper() not in _READS
        pair_known = equipment_scenarios.requested_pair() is not None
        entered: Entered | None = None
        if write or not quick(key, pair_known=pair_known):
            entered = await run_in_threadpool(enter, key, write=write, pair_known=pair_known)
        if b"draft" in scope.get("query_string", b""):
            sources = stale_sources(key)
            rewritten = rewrite_source(scope["query_string"], sources) if sources else None
            if rewritten is not None:
                scope = {**scope, "query_string": rewritten}
        pair_token = None
        resumed_token = None
        if entered is not None and entered.resume is not None:
            pair_token = equipment_scenarios._CURRENT_PAIR.set(entered.resume)
            resumed_token = _RESUMED.set(entered.resume)
            if entered.pinned:
                # 쌍 머리 없이 고친 탭의 기본값이 옮았다 — 그 쌍으로 읽은 이 응답이 쌍 옮김
                # 머리(알림 표지 없음)를 실어 화면이 곧 그 쌍을 든다(껍데기 상태를 다시 받을
                # 때까지 기다리지 않게 — 지금 앱 세션은 고정한 쌍에 남는다).
                send = _pinned_sender(send, entered.resume)
        try:
            await self.app(scope, receive, send)
        finally:
            from capa_simulation.api import pair_move

            # 쌍이 합쳐지지 않아 이 요청이 옮겼으면 옮긴 쌍을 적는다(`pair_move`).
            pair = pair_move.effective(equipment_scenarios.requested_pair())
            if resumed_token is not None:
                _RESUMED.reset(resumed_token)
            if pair_token is not None:
                equipment_scenarios._CURRENT_PAIR.reset(pair_token)
            if entered is not None and entered.before is not None:
                await run_in_threadpool(leave, key, entered.before, pair)
            else:
                release(key)
