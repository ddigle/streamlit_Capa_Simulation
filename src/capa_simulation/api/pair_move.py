# Purpose: 탭이 든 설비 쌍을 옮길 때(열 수 없음 · 함께 넣기 들어옴)와 옮길 쌍을 정해 알린다.

"""고정 쌍 「합칠 수 없음」 옮기기(지금 `equipment_scenario_activation._move_after_incompatible`).

지금 앱은 세션이 고정한 (설비 시나리오, 일정 리비전) 쌍을 남의 저장 뒤 지금 공통 대장과 합칠 수
없게 되면(`EquipmentScenarioIncompatible` — 또는 그 리비전이 없음) 그 시나리오 최신으로, 그것도 안
되면 공식으로 세션을 옮기고 편집본을 버린 뒤(미저장 FAB 대기분은 남김) 사건 알림 `SB-14` 를 한 번
낸다(버린 설비 편집이 있었으면 「저장하지 않은 설비 편집은 버렸습니다.」 가 붙는다).

새 판은 쌍을 브라우저가 든다(결정 7 · 가정 C8). 서버가 쌍을 마음대로 옮기지는 않지만, 합쳐지지 않는
쌍을 실은 요청은 설비 화면 · 팝업이 모두 멈춘다(그 쌍으로 연 세션이 예외). 그래서 그 경우만 지금과
같은 차례로 옮길 쌍을 정해 **이 요청을 그 쌍으로 읽고**(`_CURRENT_PAIR`), 그 탭 설비 편집본이 옛
쌍의 것이면 버리고, 응답 머리 `X-Capa-Eq-Moved`(옮긴 쌍) · `X-Capa-Eq-Moved-Note`(SB-14 표지 —
퍼센트 부호 JSON)로 화면에 알린다(`EquipmentPairGate` 가 단다). 화면은 그 쌍을 들고(지금 앱은 세션
칸을 고쳐 씀) 쌍을 읽는 질의를 다시 받으며 알림을 한 번 띄운다(표지 id 가 같으면 한 번).

**사라진 쌍**(`leave_missing` — 그 설비 시나리오를 남이 보관하거나 영구 삭제함)도 같은 길이다: 새
세션 기본값(공식)으로 옮기고, 그 시나리오에 적던 설비 편집 · 입력 비가동 초안은 저장할 곳이 없어
버리고, 까닭이 다른 글로 같은 알림을 낸다. 버린 초안의 번호를 실은 늦은 저장도 그 글로 거절한다. 제
손으로 보관한 탭은 결과 알림이 이미 말했으므로 표지 없이 옮긴다(`leave_own`).

같은 탭의 다른 요청이 같은 옛 쌍으로 먼저 들어와 있으면 같은 옮김(같은 쌍 · 같은 글 · 같은 id)을
다시 쓴다 — 버리기는 그 탭 편집본이 옛 쌍의 것일 때만이라 옮긴 쌍에서 새로 고친 편집을 버리지
않는다. 옮김 기록은 탭마다 마지막 하나(메모리 — 한 프로세스 전제)이고, 이어서 지나온 쌍은 자취
(`came_from`)로 따로 든다 — 다른 화면에 있는 동안 쌍이 몇 번을 옮아도(제 저장이 옮긴 쌍 `followed`
포함) 설비 마스터가 앞 표의 불러온 목록을 잇게. 사람이 쌍을 고르면 자취는 끊긴다.

표지 id 는 **옮김마다 새 값**이다 — 쌍으로 지으면 안 된다. 옛 쌍은 다시 열릴 수 있고(보관 →
되살리기 → 다시 불러오기) 거기서 같은 공식 쌍으로 또 옮길 때 화면이 이미 본 id 로 거르면, 화면은 옛
쌍에 남은 채 서버만 공식을 읽어 그 탭의 저장이 공식에 들어간다. 그래서 그 쌍이 다시 열리면
(`settled` — 요청이 그 쌍을 열거나 사람이 다시 고름) 옮김 기록도 걷는다.

**편집을 들고 앞당기기**(`advance` — 새 서버만). 쌍이 고정한 리비전 뒤가 다른 시나리오 저장의 「함께
넣기」(와 입력 비가동 저장)뿐이면 같은 시나리오의 일정을 남이 고친 것이 아니다. 그런데 쌍을 그대로
두면 낡은 세션이 되어 고치던 일정이 저장에서 막히고 나갈 길이 「변경 버림」 뿐이다. 그래서 그 탭이
일정 편집을 들었을 때만 쌍을 그 시나리오 최신으로 앞당겨 이 요청을 읽고, 편집본은 버리지 않는다 —
다음에 여는 길(`space_draft.open_draft`)이 그 편집을 새 저장본 위에 다시 얹고 사건 알림 `EQ-05` 로
말한다. 옮긴 쌍은 같은 머리로 알리되 알림 표지는 없다. 일정 편집이 없는 탭은 지금처럼 고정한
리비전에 남고(배지 「최신 rN 있음」), 그 사이 입력 비가동도 저장됐는데 그 값을 적던 탭도 옮기지
않는다(적던 칸이 버려진다).
"""

from __future__ import annotations

import json
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache, partial
from typing import TYPE_CHECKING, Any, Final
from urllib.parse import quote

if TYPE_CHECKING:
    from capa_simulation.persistence.equipment_repository import (
        EquipmentScenarioCatalog,
        EquipmentScheduleRevisionSummary,
        EquipmentSnapshot,
    )

Pair = tuple[str, str | None]

MOVED_HEADER: Final = b"x-capa-eq-moved"
MOVED_NOTE_HEADER: Final = b"x-capa-eq-moved-note"
NOTICE_CODE: Final = "SB-14"
# 지금 `report_session_notices` 의 SB-14 계기 글.
NOTICE_CAUSE: Final = "고른 설비 일정이 지금 공통 대장과 합쳐지지 않음"
MISSING_CAUSE: Final = "보던 설비 시나리오를 보관하거나 영구 삭제함"
DISCARDED_TAIL: Final = " 저장하지 않은 {what} 버렸습니다."
# 시나리오가 사라진 알림의 짧은 글 — 버린 것이 있으면 그 말이 먼저다(이름이 길면 뒤가 줄임표로
# 잘린다).
MISSING_SHORT: Final = "저장하지 않은 {what} 버렸습니다 — {why} {after} 옮겼습니다"
EQUIPMENT_EDITS: Final = "설비 편집"
MANUAL_EDITS: Final = "입력 비가동"


@dataclass(frozen=True)
class Move:
    """한 탭의 옮김 — 옛 쌍 → 옮긴 쌍과 그 알림 표지. 표지가 비었으면 편집을 들고 앞당긴
    것이다(`advance`). `quiet` 는 편집을 들고 온 것도 알릴 것도 없는 옮김(`leave_own`)이다."""

    old: Pair
    new: Pair
    note: dict[str, Any]
    quiet: bool = False

    @property
    def carried(self) -> bool:
        """편집본을 버리지 않은 옮김인가."""
        return not self.note and not self.quiet

    @property
    def missing(self) -> bool:
        """옛 쌍의 시나리오가 사라진 옮김인가."""
        return self.note.get("cause") == MISSING_CAUSE

    def header_values(self) -> list[tuple[bytes, bytes]]:
        pair = f"{self.new[0]}:{self.new[1] or ''}".encode("latin-1")
        values = [(MOVED_HEADER, pair)]
        if self.note:
            values.append((MOVED_NOTE_HEADER, _encoded(self.note)))
        return values


# 응답 머리 하나의 상한(바이트) — 앞단 프록시의 머리 버퍼(흔히 4 ~ 8KB)를 넘지 않게. 까닭 글(합치지
# 못한 호기 목록)이 길면 전문을 말줄임한다(짧은 글 · id 는 그대로).
NOTE_HEADER_LIMIT: Final = 3000


def _encoded(note: dict[str, Any]) -> bytes:
    """표지를 퍼센트 부호 JSON 으로 — 상한을 넘으면 전문(`full`)을 뒤에서 줄이고 「…」 를 단다."""
    full = str(note.get("full") or "")
    keep = len(full)
    while True:
        shown = full if keep == len(full) else full[:keep].rstrip() + "…"
        text = quote(json.dumps({**note, "full": shown}, ensure_ascii=False), safe="")
        if len(text) <= NOTE_HEADER_LIMIT or keep == 0:
            return text.encode("latin-1")
        keep = max(0, keep - max(1, (len(text) - NOTE_HEADER_LIMIT) // 9 + 1))


_LOCK: Final = threading.Lock()
_MOVES: dict[tuple[str, str], Move] = {}
# 탭마다 이어서 지나온 쌍(마지막이 지금 쌍).
_TRAILS: dict[tuple[str, str], list[Pair]] = {}


def _who() -> tuple[str, str]:
    from capa_simulation.api import scenario_edits

    return scenario_edits.request_who()


def clear() -> None:
    """시험 — 옮김 기록을 비운다."""
    with _LOCK:
        _MOVES.clear()
        _TRAILS.clear()


def _put(key: tuple[str, str], move: Move) -> None:
    """옮김을 적고 자취를 잇는다."""
    with _LOCK:
        _MOVES[key] = move
        _walk(key, move.old, move.new)


def _walk(key: tuple[str, str], old: Pair, new: Pair) -> None:
    """자취를 `old` 에서 `new` 로 잇는다 — `old` 가 자취에 없으면 거기서 새로 시작한다. 부르는 쪽이
    `_LOCK` 을 든다."""
    trail = [pair for pair in _TRAILS.get(key, ()) if pair != new]
    _TRAILS[key] = [*(trail if old in trail else [old]), new]


def followed(old: Pair, new: Pair) -> None:
    """이 요청 탭의 제 저장이 새 리비전으로 옮길 쌍(`follow`)을 돌려준다 — 자취만 잇는다. 옛 쌍을
    실은 늦은 요청은 그 쌍 그대로 읽는다."""
    with _LOCK:
        _walk(_who(), old, new)


def came_from(old: Pair, new: Pair) -> bool:
    """이 요청 탭의 쌍이 사람의 고름 없이 `old` 에서 `new` 로 이어져 왔나."""
    with _LOCK:
        trail = _TRAILS.get(_who(), [])
        return old in trail and new in trail and trail.index(old) < trail.index(new)


def leave_own(old: Pair, new: Pair) -> None:
    """이 요청 탭이 제 손으로 `old` 의 시나리오를 보관해 `new` 로 옮긴다 — 옛 쌍을 실은 늦은 요청도
    `new` 로 읽되 알리지 않는다."""
    _put(_who(), Move(old, new, {}, quiet=True))


def moved_from(pair: Pair | None) -> Move | None:
    """이 요청 탭이 `pair`(요청이 실은 쌍)에서 옮겼으면 그 옮김."""
    if pair is None:
        return None
    with _LOCK:
        found = _MOVES.get(_who())
    return found if found is not None and found.old == pair else None


def missing_text(pair: Pair | None) -> str | None:
    """이 요청 탭이 `pair` 에서 옮긴 까닭이 시나리오가 사라진 것(보관 · 영구 삭제)이면 그 알림 글 —
    누른 저장을 거절하는 쪽이 「다른 사용자가 저장해」 대신 쓴다. 시나리오로 맞댄다 — 쌍을 고르지
    않은 탭은 고치는 사이 입력 비가동만 저장돼도 선 리비전이 옮는다."""
    if pair is None:
        return None
    with _LOCK:
        found = _MOVES.get(_who())
    if found is None or not found.missing or found.old[0] != pair[0]:
        return None
    return str(found.note["full"])


def settled(pair: Pair | None, *, picked: bool = False) -> None:
    """`pair` 가 다시 합쳐졌다 — 이 탭이 그 쌍에서 옮긴 기록이 있으면 걷는다(다시 고른 쌍을 옛
    옮김으로 막지 않게 — 사라졌던 시나리오면 어느 리비전으로 다시 열리든). 편집을 들고 앞당긴 기록은
    사람이 그 쌍을 다시 골랐을 때만(`picked`) 걷는다 — 옛 쌍은 늘 합쳐진다. 사람이 골랐으면 지나온
    자취도 끊는다."""
    if pair is None:
        return
    key = _who()
    with _LOCK:
        if picked:
            _TRAILS.pop(key, None)
        found = _MOVES.get(key)
        if found is None:
            return
        again = found.old == pair or (found.missing and found.old[0] == pair[0])
        if again and (picked or not found.carried):
            del _MOVES[key]


def effective(pair: Pair | None) -> Pair | None:
    """요청이 실은 쌍 — 이 요청 탭이 그 쌍에서 옮겼으면 옮긴 쌍."""
    found = moved_from(pair)
    return found.new if found is not None else pair


# 그 사이에 서도 이 시나리오의 일정을 남이 고친 것이 아닌 리비전 — 다른 시나리오 저장의 「함께
# 넣기」 와 입력 비가동 저장.
SPREAD_ORIGINS: Final = frozenset({"propagate", "manual"})


@lru_cache(maxsize=256)
def _origins_after(database: str, base: str, target: str) -> tuple[str, ...] | None:
    """두 일정 리비전 사이의 출처 — 선 리비전은 바뀌지 않아 한 번만 읽는다."""
    from capa_simulation.persistence.equipment_cache import get_equipment_repository

    return get_equipment_repository(database).schedule_origins_after(base, target)


def spread_only(database: str, base: str | None, target: str | None) -> bool:
    """`base` 뒤 `target` 까지가 「함께 넣기」 · 입력 비가동 저장뿐인가(같은 리비전이면 참)."""
    if base is None or target is None:
        return False
    if base == target:
        return True
    origins = _origins_after(database, base, target)
    return origins is not None and set(origins) <= SPREAD_ORIGINS


def spread_no(database: str, base: str, target: EquipmentScheduleRevisionSummary) -> int:
    """`base` 뒤 `target` 까지에서 마지막 「함께 넣기」 의 리비전 번호 — 그 뒤에 선 입력 비가동
    저장은 세지 않는다."""
    origins = _origins_after(database, base, target.schedule_revision_id) or ()
    after = origins[::-1].index("propagate") if "propagate" in origins else 0
    return target.revision_no - after


def _manual_between(database: str, at: Pair, latest: Pair) -> bool:
    """두 쌍 사이에 입력 비가동 저장이 있나 — 있으면 그 값을 적던 탭은 옮기지 않는다(옮기면 적던
    칸이 버려진다)."""
    if at[1] is None or latest[1] is None:
        return False
    return "manual" in (_origins_after(database, at[1], latest[1]) or ())


def advance(
    database: str, catalog: EquipmentScenarioCatalog, common_id: str, pair: Pair, *, take: bool
) -> tuple[Pair, EquipmentSnapshot] | None:
    """이 요청 탭의 쌍(`pair`)을 편집을 들고 앞당긴 (쌍, 스냅샷) — 앞당길 것이 없으면 None.

    앞서 앞당긴 옛 쌍을 실은 늦은 요청은 그 옮김을 다시 쓴다. `take` 가 거짓이면(껍데기 상태 같은 곁
    요청) 새로 앞당기지 않는다 — 화면이 쌍을 바꾸며 표를 다시 지어 치던 칸이 사라지지 않게, 다음
    조작 때 앞당긴다."""
    from capa_simulation.api import equipment_scenarios, space_draft
    from capa_simulation.persistence.equipment_cache import load_merged_equipment_snapshot
    from capa_simulation.persistence.equipment_repository import EquipmentScenarioIncompatible

    if equipment_scenarios.requested_pair() != pair:
        return None
    found = moved_from(pair)
    at = found.new if found is not None and found.carried else pair
    scenario = catalog.scenario(at[0])
    user, tab = _who()
    target: Pair | None = None
    if take and scenario is not None and scenario.latest_schedule_revision_id != at[1]:
        latest = (at[0], scenario.latest_schedule_revision_id)
        with space_draft.STORE.tab_lock(user, tab):
            if space_draft.spreads_to(database, user, tab, at, scenario) and not (
                _manual_between(database, at, latest)
                and equipment_scenarios.manual_edits(user, tab)
            ):
                target = latest
    chosen = target or at
    if chosen == pair:
        return None
    try:
        snapshot = load_merged_equipment_snapshot(database, common_id, chosen[1])
    except (EquipmentScenarioIncompatible, KeyError):
        return None
    if target is not None:
        _put((user, tab), Move(pair, target, {}))
    equipment_scenarios._CURRENT_PAIR.set(chosen)
    return chosen, snapshot


def move_message(
    error: Exception, scenario_name: str, snapshot: EquipmentSnapshot, *, discarded: bool
) -> str:
    """알림 글 — 지금 `_move_after_incompatible` 과 같은 말."""
    from capa_simulation.persistence.equipment_repository import EquipmentScenarioIncompatible
    from capa_simulation.services.korean_particle import (
        object_particle,
        with_direction_particle,
        with_topic_particle,
    )

    if isinstance(error, EquipmentScenarioIncompatible):
        before = f"「{error.scenario_name}」 r{error.revision_no}"
        reason = error.reason
    else:
        before = "고른 설비 시나리오 리비전"
        reason = "그 리비전을 찾을 수 없습니다"
    after = (
        f"「{scenario_name}」 r{snapshot.schedule.revision_no}"
        if snapshot.schedule is not None
        else f"「{scenario_name}」"
    )
    message = (
        f"{before}{object_particle(before)} 지금 공통 대장과 합칠 수 없어 "
        f"{with_direction_particle(after)} 열었습니다 — {reason}"
    )
    return message + (
        DISCARDED_TAIL.format(what=with_topic_particle(EQUIPMENT_EDITS)) if discarded else ""
    )


def _discard(user: str, tab: str, old: Pair, *, gone: bool = False) -> bool:
    """그 탭 설비 편집본이 옛 쌍의 것이면(쌍 없이 세운 편집본은 그때 기본값이 옛 쌍이면) 버린다(FAB
    대기분은 남김 — 지금 `discard_drafts_for_session_move`). 시나리오가 사라졌으면(`gone`) 그
    시나리오의 어느 리비전 위의 편집이든 버린다 — 편집을 들고 앞당긴 뒤 옛 쌍을 실은 늦은 요청이
    먼저 알아채도, 저장할 곳 없는 편집이 남아 공식을 여는 길을 막지 않게. 버린 설비 편집(미저장)이
    있었으면 참."""
    from capa_simulation.api import space_draft

    held = space_draft.peek(user, tab)
    if held is None:
        return False
    if not (held.scenario_id == old[0] if gone else space_draft.same_base(held, old)):
        return False
    unsaved = bool(held.unsaved())
    space_draft.reset(user, tab, keep_fab=True)
    return unsaved


def _unmergeable_words(
    old: Pair,
    error: Exception,
    scenario_name: str,
    snapshot: EquipmentSnapshot,
    user: str,
    tab: str,
) -> tuple[str, str]:
    message = move_message(error, scenario_name, snapshot, discarded=_discard(user, tab, old))
    return message, message


def _types_manual(user: str, tab: str, old: Pair) -> bool:
    """그 탭이 저장하지 않은 입력 비가동을 옛 쌍의 시나리오에 적고 있었나."""
    from capa_simulation.api.available_equipment_view import manual_draft_source

    source = manual_draft_source(user, tab)
    return source is not None and source[0] == old[0]


def missing_message(
    catalog: EquipmentScenarioCatalog, old: Pair, new: Pair, dropped: str
) -> tuple[str, str]:
    """사라진 쌍의 알림 글 (전문, 짧은 글의 재료) — 보관본이면 그 이름을, 지운 것이면(이름을 읽을
    곳이 없음) 그 사실만. `dropped` 는 버린 편집의 이름(없으면 빈 글)이다."""
    from capa_simulation.services.korean_particle import (
        with_direction_particle,
        with_object_particle,
        with_subject_particle,
        with_topic_particle,
    )

    target = catalog.scenario(new[0])
    release = catalog.latest_release
    number = (
        release.revision_no
        if release is not None and release.schedule_revision_id == new[1]
        else (target.latest_revision_no if target is not None else None)
    )
    after = f"「{target.scenario_name if target is not None else new[0]}」"
    after += f" r{number}" if number is not None else ""
    after = with_direction_particle(after)
    archived = catalog.archived_scenario(old[0])
    name = f"「{archived.scenario_name}」" if archived is not None else ""
    why = (
        f"{with_topic_particle(name)} 보관한 설비 시나리오라"
        if name
        else "보던 설비 시나리오가 영구 삭제되어"
    )
    message = f"{why} {after} 열었습니다."
    if not dropped:
        return message, message
    gone = f"{with_subject_particle(name)} 보관되어" if name else why
    return (
        message + DISCARDED_TAIL.format(what=with_topic_particle(dropped)),
        MISSING_SHORT.format(what=with_object_particle(dropped), why=gone, after=after),
    )


def leave_missing(catalog: EquipmentScenarioCatalog, pair: Pair) -> Pair | None:
    """목록에 없는 시나리오의 쌍(`pair`)이 옮길 곳 — 새 세션 기본값(공식). 시나리오가 하나도 없으면
    None. 그 쌍이 이 요청 탭의 쌍(`requested_pair`)이면 옮김을 적고 이 요청을 옮긴 쌍으로
    읽는다."""
    from capa_simulation import equipment_scenario_activation as activation
    from capa_simulation.api import equipment_scenarios
    from capa_simulation.api.available_equipment_view import drop_manual_draft

    target = activation._default_selection(catalog)
    if target is None or equipment_scenarios.requested_pair() != pair:
        return target
    moved = target

    def words(user: str, tab: str) -> tuple[str, str]:
        dropped = [EQUIPMENT_EDITS] if _discard(user, tab, pair, gone=True) else []
        typed = _types_manual(user, tab, pair)
        dropped += [MANUAL_EDITS] if typed else []
        message, short = missing_message(catalog, pair, moved, "과 ".join(dropped))
        if typed:
            # 이 초안을 실은 늦은 저장 · 이어 친 칸도 「찾지 못했습니다」 대신 이 글을 듣는다.
            drop_manual_draft(user, tab, why=message)
        return message, short

    _remember(pair, target, words, MISSING_CAUSE)
    equipment_scenarios._CURRENT_PAIR.set(target)
    return target


def _note(message: str, cause: str, short: str | None = None) -> dict[str, Any]:
    """SB-14 사건 표지 — id 는 이 옮김만의 값이라, 같은 옮김을 실은 여러 답은 화면이 한 번만
    띄운다. 짧은 글은 `short`(없으면 전문)를 줄인 것이다."""
    from capa_simulation import alerts

    entry = alerts.spec(NOTICE_CODE)
    # 세션 칸 없이 짓는다(화면 · 주소 없음 — `draft_life.notice` 와 같은 꼴).
    return {
        "id": f"move-{uuid.uuid4().hex[:16]}",
        "code": NOTICE_CODE,
        "kind": entry.kind,
        "level": entry.level,
        "short": alerts.short_text(short or message),
        "full": message,
        "cause": cause,
    }


def resolve(
    database: str,
    catalog: EquipmentScenarioCatalog,
    common_id: str,
    pair: Pair,
    error: Exception,
    *,
    failures: list[Exception] | None = None,
) -> tuple[Pair, EquipmentSnapshot] | None:
    """합쳐지지 않은 `pair` 의 옮길 곳 — 그 시나리오 최신 → 공식(지금 차례). 찾으면 (옮긴 쌍,
    스냅샷)이고, 그 쌍이 이 요청 탭의 쌍(`requested_pair`)이면 그 탭 편집본을 버리고 옮김을 적은
    뒤 이 요청을 옮긴 쌍으로 읽는다. 공식도 막히면 None — 옮길 곳마다 막힌 예외는 `failures` 에
    차례로 담는다(부르는 쪽이 마지막 예외로 가른다 — 지금 `_move_after_incompatible` 의
    `raise last`)."""
    from capa_simulation import equipment_scenario_activation as activation
    from capa_simulation.api import equipment_scenarios
    from capa_simulation.persistence.equipment_cache import load_merged_equipment_snapshot
    from capa_simulation.persistence.equipment_repository import EquipmentScenarioIncompatible

    scenario = catalog.scenario(pair[0])
    candidates: list[Pair] = []
    if scenario is not None and scenario.latest_schedule_revision_id not in (None, pair[1]):
        candidates.append((scenario.equipment_scenario_id, scenario.latest_schedule_revision_id))
    official = activation._default_selection(catalog)
    if official is not None and official not in candidates and official[1] != pair[1]:
        candidates.append(official)
    for candidate in candidates:
        target = catalog.scenario(candidate[0])
        if target is None:
            continue
        try:
            snapshot = load_merged_equipment_snapshot(database, common_id, candidate[1])
        except (EquipmentScenarioIncompatible, KeyError) as failure:
            if failures is not None:
                failures.append(failure)
            continue
        if equipment_scenarios.requested_pair() == pair:
            words = partial(_unmergeable_words, pair, error, target.scenario_name, snapshot)
            _remember(pair, candidate, words, NOTICE_CAUSE)
            equipment_scenarios._CURRENT_PAIR.set(candidate)
        return candidate, snapshot
    return None


def _remember(
    old: Pair, new: Pair, words: Callable[[str, str], tuple[str, str]], cause: str
) -> None:
    """그 탭의 옮김을 적는다 — 같은 옮김이 이미 있으면 그대로(글 · id 가 같다). 그 탭 편집본
    잠금 안에서 버리고(`words` — 옛 쌍의 편집을 버리고 알림의 전문과 짧은 글을 짓는다) 적는다(같은
    탭의 다른 요청과 한 줄)."""
    from capa_simulation.api import space_draft

    user, tab = _who()
    with space_draft.STORE.tab_lock(user, tab):
        with _LOCK:
            known = _MOVES.get((user, tab))
        if known is not None and known.old == old and known.new == new:
            return
        message, short = words(user, tab)
        _put((user, tab), Move(old, new, _note(message, cause, short)))
