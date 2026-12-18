# Purpose: 개선 카드 하루 정리 — 31일 넘게 숨긴 카드 · 뺀 사진을 저장소 시계로 재어 센다 · 지운다.

"""개선 카드 하루 정리.

- **판단은 카드 판에서만.** 요약 줄은 후보만 고른다(숨김 · `removed_n` > 0 — 나열 없음). 카드
  잠금 안에서 뒤 판 `r<N+1>` 이 깨끗이 없음(404)을 보고, 최신 판을 읽어 다시 가른다. 뒤 판이 서
  있으면 되살림 · 고침과 겹친 것이거나 요약이 낡은 것(고친 뒤 요약 쓰기 전에 죽은 서버)이라, 그
  카드를 앞으로 주워 요약 줄을 고치고 이번 회차는 건너뛴다.
- **낡은 요약 줄 고침.** 후보가 아닌 줄도 따로 이어 볼 번호로 회차마다 `budget` 개씩 뒤 판
  `r<N+1>` 을 HEAD 로 대 보고, 서 있으면 앞으로 주워 고친다 — 카드 판을 쓴 뒤 요약을 쓰기 전에
  서버가 다시 떠 요약에 실리지 않은 판(완료 · 숨김)을 줍는다. 후보를 가르기 전에 돌아, 고쳐서 숨김이
  된 줄은 같은 회차의 후보가 된다.
- **나이는 저장소 시계로.** 판 HEAD 의 `Last-Modified` 와 저장소 `Date` 의 차이가 `AGE_DAYS`
  이상이어야 한다. 본문 `hidden.at` 은 보이기용이라 앞당겨 적어도 지움을 앞당기지 못한다. 머리가
  없으면 지우지 않는다. 뺀 사진의 나이는 그 칸을 뺀 판(`removed[].rev`)의 머리로 잰다.
- **숨긴 카드는 카드째(영구 지우기와 같은 길 — `purge_card`), 숨기지 않은 카드는 뺀 사진만**
  (`drop_removed` — 두 벌을 지운 뒤 `removed` 에서 걷은 새 판). 숨긴 카드의 뺀 사진은 카드째 지울 때
  함께 간다(따로 새 판을 쓰면 카드 나이가 다시 시작된다).
- **회차 예산.** 판단 HEAD 는 `ROUND_HEAD_BUDGET`, 지울 키는 `ROUND_DELETE_LIMIT` 안이다. 요약 줄
  고침의 HEAD 도 따로 같은 수다. 넘으면 그 몫을 멈추고, 멈춘 번호를 메모리에 두어 다음 회차가
  거기서 잇는다(끝까지 돌면 처음부터). 셈만도 같은 상한 · 같은 차례로 센다(지우는 회차가 할 일과
  같은 수).
- **올리기에 자리.** `should_stop` 이 참이면(일꾼 — DB 올리기 차례) 줄 사이에서 멈추고 그 번호부터
  다음 회차가 잇는다. 회차마다 적어도 한 줄은 간다.
- **지운다**(`DELETE_ENABLED`). 거짓이면 셈만이다 — DELETE 0, 카드 판 쓰기 0(낡은 요약 줄 고침만
  쓴다).
- 못 읽음 · 403 · 머리 없음 · 겹침은 그 카드만 건너뛴다. 요약을 못 읽거나 저장소가 안 되면 회차를
  멈춘다(`error`).
"""

from __future__ import annotations

import threading
import weakref
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final

from capa_simulation.io import bucket_place, improve_store
from capa_simulation.io.improve_store import (
    SYSTEM_WRITER,
    Card,
    Conflict,
    Gone,
    ImproveError,
    ImproveStore,
    IndexRow,
    ReadOnly,
    Refused,
    Unreadable,
)
from capa_simulation.korea_time import KST

DELETE_ENABLED: Final = True
AGE_DAYS: Final = 31
FIRST_SECONDS: Final = 900.0
EVERY_SECONDS: Final = 86_400.0
ROUND_HEAD_BUDGET: Final = 200
ROUND_DELETE_LIMIT: Final = 200


@dataclass(frozen=True)
class CleanupTally:
    at: datetime
    deleted: bool
    cards: int
    photos: int
    objects: int
    skipped: int
    error: str | None

    def line(self) -> str:
        """Admin 한 줄 — 셈만 · 지움 · 멈춤(시각은 한국 MM-DD HH:MM)."""
        last = f"마지막 {self.at.astimezone(KST).strftime('%m-%d %H:%M')}"
        if self.error is not None:
            return f"못 돎 {self.error} · {last}"
        if self.deleted:
            counts = f"지운 카드 {self.cards} · 지운 사진 {self.photos}"
            return f"지움 · {counts} · 건너뜀 {self.skipped} · {last}"
        counts = f"지울 카드 {self.cards} · 지울 사진 {self.photos}"
        return f"셈만 · {counts} · 건너뜀 {self.skipped} · {last}"


class _Spent(Exception):
    """회차 예산을 다 썼다."""


class _Yield(Exception):
    """올리기에 자리를 내준다(부르는 쪽이 멈추라고 했다)."""


def _never() -> bool:
    return False


class _Round:
    """한 회차의 셈 — 판단 HEAD 수 · 고침 HEAD 수 · 지울(지운) 키 수."""

    def __init__(
        self,
        store: ImproveStore,
        *,
        delete: bool,
        budget: int,
        limit: int,
        should_stop: Callable[[], bool],
    ) -> None:
        self.store = store
        self.delete = delete
        self.budget = budget
        self.limit = limit
        self.should_stop = should_stop
        self.heads = 0
        self.swept = 0
        self.started = False
        self.planned = 0
        self.cards = 0
        self.photos = 0
        self.objects = 0
        self.skipped = 0

    def step(self) -> None:
        """줄 하나 앞 — 첫 줄 뒤부터 부르는 쪽이 멈추라고 하면 멈춘다."""
        if self.started and self.should_stop():
            raise _Yield()
        self.started = True

    def sweep(self, row: IndexRow) -> None:
        """후보가 아닌 줄 하나(카드 잠금 안) — 뒤 판이 서 있으면 앞으로 주워 요약 줄을 고친다."""
        if self.swept >= self.budget:
            raise _Spent()
        self.swept += 1
        if self.store.head(improve_store.card_key(row.no, row.rev + 1)) is not None:
            self.store.heal(row.no)

    def old(self, key: str) -> bool | None:
        """그 객체가 `AGE_DAYS` 이상 묵었나 — 머리가 없거나 시각이 없으면 None."""
        if self.heads >= self.budget:
            raise _Spent()
        self.heads += 1
        head = self.store.head(key)
        if head is None or head.last_modified is None or head.server_time is None:
            return None
        return head.server_time - head.last_modified >= timedelta(days=AGE_DAYS)

    def clear(self, key: str) -> bool:
        """뒤 판이 깨끗이 없나(404)."""
        if self.heads >= self.budget:
            raise _Spent()
        self.heads += 1
        return self.store.head(key) is None

    def room(self, keys: int) -> None:
        """지울 키 상한 — 회차의 첫 카드는 상한보다 커도 간다(한 카드를 나눠 지우지 않고, 큰 카드
        하나가 회차를 늘 막지 않게)."""
        if self.planned and self.planned + keys > self.limit:
            raise _Spent()
        self.planned += keys

    def card(self, row: IndexRow) -> None:
        """후보 카드 하나(카드 잠금 안)."""
        store = self.store
        if not self.clear(improve_store.card_key(row.no, row.rev + 1)):
            store.heal(row.no)
            self.skipped += 1
            return
        card = store.read_card(row.no, rev=row.rev)
        if card.hidden:
            self.hidden(card)
        elif card.removed:
            self.removed(card)

    def hidden(self, card: Card) -> None:
        age = self.old(improve_store.card_key(card.no, card.rev))
        if age is None:
            self.skipped += 1
            return
        if not age:
            return
        keys = improve_store.purge_keys(card.no, last_rev=card.rev, photo_next=card.photo_next)
        self.room(len(keys))
        if self.delete:
            self.objects += self.store.purge_card(card.no, expect_rev=card.rev, who=SYSTEM_WRITER)
        self.cards += 1

    def removed(self, card: Card) -> None:
        due: list[int] = []
        ages: dict[int, bool | None] = {}
        for item in card.removed:
            if item.rev not in ages:
                ages[item.rev] = self.old(improve_store.card_key(card.no, item.rev))
            if ages[item.rev] is None:
                self.skipped += 1
                return
            if ages[item.rev]:
                due.append(item.pid)
        if not due:
            return
        self.room(len(due) * 2)
        if self.delete:
            self.objects += self.store.drop_removed(card.no, due, base_rev=card.rev)
        self.photos += len(due)


def _candidate(row: IndexRow) -> bool:
    return row.hidden or row.removed_n > 0


def _walk(
    work: _Round,
    rows: Sequence[IndexRow],
    cursors: weakref.WeakKeyDictionary[ImproveStore, int],
    visit: Callable[[IndexRow], None],
) -> None:
    """지난 회차가 멈춘 번호부터 줄마다 카드 잠금 안에서 `visit`. 예산을 다 쓰면 조용히 멈추고,
    멈춘(또는 넘어진) 번호를 남긴다 — 끝까지 돌면 처음부터."""
    store = work.store
    start = _cursor(cursors, store)
    ordered = [row for row in rows if row.no >= start] + [row for row in rows if row.no < start]
    resume = 0
    try:
        for row in ordered:
            resume = row.no
            work.step()
            with store.card_lock(row.no):
                try:
                    visit(row)
                except (Unreadable, ReadOnly, Gone, Conflict, Refused):
                    work.skipped += 1
        resume = 0
    except _Spent:
        pass
    finally:
        _set_cursor(cursors, store, resume)


def run_round(
    store: ImproveStore,
    *,
    delete: bool = DELETE_ENABLED,
    budget: int = ROUND_HEAD_BUDGET,
    limit: int = ROUND_DELETE_LIMIT,
    should_stop: Callable[[], bool] = _never,
) -> CleanupTally:
    """한 회차 — 낡은 요약 줄을 고친 뒤, 요약에서 후보를 골라 지난 회차가 멈춘 번호부터 카드마다
    카드 잠금 안에서 가른다. `should_stop` 이 참이면 줄 사이에서 멈춘다."""
    work = _Round(store, delete=delete, budget=budget, limit=limit, should_stop=should_stop)
    error: str | None = None
    try:
        index = store.read_index(fresh=True)
        if index.read_only:
            raise ReadOnly()
        stale = [row for row in index.rows if not _candidate(row)]
        _walk(work, stale, _SWEEPS, work.sweep)
        rows = [row for row in store.read_index(fresh=False).rows if _candidate(row)]
        _walk(work, rows, _CURSORS, work.card)
    except _Yield:
        pass
    except ImproveError as caught:
        error = caught.code
    return CleanupTally(
        at=store.clock(),
        deleted=delete,
        cards=work.cards,
        photos=work.photos,
        objects=work.objects,
        skipped=work.skipped,
        error=error,
    )


_LAST_LOCK: Final = threading.Lock()
_LAST: CleanupTally | None = None
# 이어 볼 번호 — 후보 가르기 · 낡은 요약 줄 고침이 따로 둔다.
_CURSORS: Final[weakref.WeakKeyDictionary[ImproveStore, int]] = weakref.WeakKeyDictionary()
_SWEEPS: Final[weakref.WeakKeyDictionary[ImproveStore, int]] = weakref.WeakKeyDictionary()


def _cursor(cursors: weakref.WeakKeyDictionary[ImproveStore, int], store: ImproveStore) -> int:
    with _LAST_LOCK:
        return cursors.get(store, 0)


def _set_cursor(
    cursors: weakref.WeakKeyDictionary[ImproveStore, int], store: ImproveStore, no: int
) -> None:
    with _LAST_LOCK:
        cursors[store] = no


def run_scheduled(should_stop: Callable[[], bool] = _never) -> CleanupTally | None:
    """끄개가 on 이고 자리가 ready 일 때만 한 회차 — 아니면 None(S3 0). 끄개 read 면 정리도 쉰다.
    결과를 메모리에 남긴다(`last_tally`). `should_stop` 은 `run_round` 에 넘긴다."""
    global _LAST
    if improve_store.switch() != "on":
        return None
    if bucket_place.place().state != "ready":
        return None
    store = improve_store.store()
    if store is None:
        return None
    tally = run_round(store, should_stop=should_stop)
    with _LAST_LOCK:
        _LAST = tally
    return tally


def last_tally() -> CleanupTally | None:
    with _LAST_LOCK:
        return _LAST


def forget() -> None:
    """메모리의 마지막 셈 · 이어 볼 번호를 걷는다(시험)."""
    global _LAST
    with _LAST_LOCK:
        _LAST = None
        _CURSORS.clear()
        _SWEEPS.clear()
