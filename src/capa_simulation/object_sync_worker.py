# Purpose: 저장을 모아 올리고 공식 발행 · 부하 예외 판은 바로 올리며 매일 정리하는 스레드를 둔다.

"""동기화 일꾼 — 앱 프로세스 안 둘째 배경 스레드(`capa-object-sync`).

C-DEP 운영 서버는 영속 볼륨이 없고 끌 때 올릴 기회도 없다. 그래서 저장 뒤 스스로 정본 버킷에
올린다. 차례(`object_sync_engine`)를 부르는 **시계**가 이 모듈의 몫이다.

| 때 | 시작 |
|---|---|
| 평소 | `min(첫 표시 + 60초, 마지막 표시 + 20초)` |
| 공식 발행 · 부하 예외 선언 판 · 「지금 올리기」 | 곧바로 |
| 회차 도는 중 요청 | 끝나자마자 다음 회차 |
| 실패 | 30 · 60 · 120 · 300초, 이후 300초 |
| 판정 막힘 | 올리지 않고 300초마다 다시 판정. 재판정이 실패하면 더 늦은 쪽을 따른다 |
| 쉬는 동안 | 시작 직후 · 10분마다 HEAD 를 본다 |
| 정리 | 시작 10분 뒤 첫 번, 이후 24시간마다(남으면 1시간 뒤) |
| 개선 카드 하루 정리(자리 ready · 끄개 on) | 시작 15분 뒤 · 하루마다(빈 때만 · 비키면 1시간 뒤) |
| 감사 기록(켜진 서버만) | 비우기 10초마다 · 올리기 5분 또는 200줄 · 묶음 10분 뒤 · 이후 하루 |

**언제 서나.** `capa_server.py` 가 `start_sso()` 뒤 `start_object_sync()` 를 부른다. 첫 접속을
기다리지 않는다 — 찾아오는 사람이 없는 날도 정리가 돈다. 조건은 `managed` + 시작 때의 받기가 남긴
부트 기록이다(`sync_boot`). 그래서 `app.py` 개발 실행 · 사내 PC · 시험에서는 서지 않는다.

**프로세스에 하나.** 스레드 이름(`THREAD_NAME`) + 시작 잠금 — `auto_update_scheduler` 와 같은
꼴이고 `st.cache_resource` 를 쓰지 않는다. **Streamlit 을 import 하지 않는다**(시험이 하위
프로세스로 본다). 캐시를 건드리지 않는다 — 저장 내용이 안 바뀐다.

**잠**: 일 없으면 `Event.wait(60초)`. `sync_state` 가 표시 때 리스너로 깨운다. 깨우기를 놓쳐도 60초
안에 표시를 다시 읽는다. **상태 잠금은 IO 동안 쥐지 않는다** — 화면이 일꾼을 기다리지 않게.

**멈춤을 판정하는 쪽은 일꾼 밖이다**(`assess`). 첫 미반영 시각은 `sync_state` 메모리에 있고 살아
있는지는 스레드 객체가 답한다. 일꾼이 만드는 값만 보면 멈춘 일꾼의 값도 함께 멈춘다.

**개선 카드 하루 정리**(`io.improve_cleanup.run_scheduled`)도 이 고리의 맨 끝 갈래다. 자리가
ready 이고 끄개가 on 일 때만 저장소를 부르고(아니면 S3 0), 회차는 개선 상수가 정한 셈만 · 예산
안이다. 카드 사이마다 정리 · 감사처럼 올리기에 자리를 내준다(`_should_yield`). 실패는 로그 한
줄과 개선 몫(Admin 「개선 정리」 줄)으로만 남고 DB 실패 수(`SY-02`)를 건드리지 않는다. 새 스레드는
없다.

**실패가 스레드를 죽이지 않는다.** 예상한 실패는 갈래로 적고 물러난다. 고리 바깥에서 `BaseException`
까지 받아 기록하고 계속한다.

**감사 기록**(`audit.shipper.AuditTasks` — 기록기가 켜진 서버만)도 이 고리가 한다. 고리 맨 앞에서
스풀로 비우고, 올리기는 DB 올리기보다 먼저 한다(몇 KB 다). DB 판정 · 막힘과 상관없이 돌고 그
실패는 감사 쪽이 삼킨다 — DB 실패 수(`SY-02`)를 건드리지 않는다. 「지금 올리기」 는 열린 시간
묶음을 앞당겨 닫고 한 번 더 비운 뒤 감사부터 올리고, DB 올리기 뒤 그 몫까지 한 번 더 올린다(CI/CD
앞 「감사 미전송 0」). 새 스레드는 없다.

자식 프로세스(`aws`)는 `subprocess.run` 기본(`close_fds=True`)이라 듣는 소켓을 물려받지 않고,
Python 3.10 은 vfork 를 쓰므로 앱 메모리를 복제하지 않는다.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final, Protocol, cast

from capa_simulation import sync_boot
from capa_simulation.audit import recorder as audit_recorder
from capa_simulation.audit.shipper import AuditTasks
from capa_simulation.audit.shipper import build_tasks as build_audit_tasks
from capa_simulation.audit.shipper import note_tasks_missing as note_audit_tasks_missing
from capa_simulation.io import improve_cleanup, improve_store, s3_small
from capa_simulation.io.object_storage import (
    SMALL_TIMEOUT_SECONDS,
    ObjectStorageClient,
    classify_failure,
    load_settings,
    transfer_timeout_seconds,
)
from capa_simulation.object_sync_engine import (
    ExportedSnapshot,
    Exporter,
    PruneOutcome,
    PublishOutcome,
    PublishStop,
    SyncPaths,
    WatchResult,
    default_paths,
    prune,
    publish_generation,
    watch_head,
)
from capa_simulation.persistence import sync_state
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.persistence.repository import DuckDBScenarioRepository
from capa_simulation.persistence.snapshot_export import SnapshotBusy, SnapshotRaced
from capa_simulation.persistence.sync_state import GenerationState, MarkClock
from capa_simulation.services.object_storage_manifest import (
    BLOCKING_PUSH,
    DATASET_NAMES,
    FAILURE_OTHER,
    FAILURE_WORKER_ABSENT,
    DatasetName,
    Origin,
    Pointer,
    PushDecision,
    pointer_from_json,
)

_LOGGER = logging.getLogger(__name__)

THREAD_NAME: Final = "capa-object-sync"
# 스레드에 이 일꾼을 다는 속성 이름(`start` 가 달고 `running_worker` 가 찾는다).
_HANDLE_ATTRIBUTE: Final = "sync_worker"
QUIET_SECONDS: Final = 20.0
GATHER_SECONDS: Final = 60.0
FAILURE_BACKOFF_SECONDS: Final = (30.0, 60.0, 120.0, 300.0)
SOFT_RETRY_SECONDS: Final = 30.0
BLOCKED_RECHECK_SECONDS: Final = 300.0
WATCH_SECONDS: Final = 600.0
PRUNE_FIRST_SECONDS: Final = 600.0
PRUNE_EVERY_SECONDS: Final = 86_400.0
PRUNE_LEFTOVER_SECONDS: Final = 3_600.0
# 일 없어도 깨어나 표시를 다시 읽는 간격. 깨우기를 놓친 표시와 시작 때 남은 표시를 만회한다.
WAKE_SECONDS: Final = 60.0
# 이 안에 고리가 돌지 않으면 일꾼이 멈춘 것이다.
TICK_STALE_SECONDS: Final = 3 * WAKE_SECONDS
OVERDUE_FAILURES: Final = 3
OVERDUE_SECONDS: Final = 300.0
# 회차 제한 시간의 여유. 스냅샷 복사 · 목록 · 포인터 몫이다.
CYCLE_SLACK_SECONDS: Final = 300.0
# 작은 호출 하나의 최악 — 3번 시도 + 그 사이 물러남 1 · 2초(`ObjectStorageClient._run`).
HEAD_CHECK_WORST_SECONDS: Final = 3 * SMALL_TIMEOUT_SECONDS + 3.0
# 쉬는 동안의 호출에 주는 시간. 정리는 낱개를 지울 때마다 이만큼 다시 받는다.
QUIET_CALL_SECONDS: Final = HEAD_CHECK_WORST_SECONDS + CYCLE_SLACK_SECONDS
# 정리의 첫 목록은 접두사 셋이다.
PRUNE_LIST_SECONDS: Final = 3 * HEAD_CHECK_WORST_SECONDS + CYCLE_SLACK_SECONDS
# 개선 정리 한 회차에 주는 시간 — 요약 한 번과, 판단 HEAD 예산마다 카드 판 읽기 · 지우기가 하나씩
# 붙고 낡은 요약 줄 고침 HEAD 가 같은 수만큼 더 붙는 최악(요청마다 `s3_small` 마감).
IMPROVE_ROUND_SECONDS: Final = (
    improve_store.deadline_for(improve_store.INDEX_MAX_BYTES)
    + 4 * improve_cleanup.ROUND_HEAD_BUDGET * s3_small.REQUEST_DEADLINE_SECONDS
    + CYCLE_SLACK_SECONDS
)
# 개선 정리가 올리기에 자리를 내주고 멈췄을 때 남은 몫을 잇는 때.
IMPROVE_LEFTOVER_SECONDS: Final = PRUNE_LEFTOVER_SECONDS

PHASE_IDLE: Final = "idle"
PHASE_WAITING: Final = "waiting"
PHASE_UPLOADING: Final = "uploading"
PHASE_RETRY: Final = "retry"
PHASE_BLOCKED: Final = "blocked"

TITLE_CLEAN: Final = "올릴 것 없음"
TITLE_DIRTY: Final = "올릴 것 있음"
TITLE_UPLOADING: Final = "올리는 중"
TITLE_FAILED: Final = "실패"
TITLE_BLOCKED: Final = "멈춤"


class SyncEngine(Protocol):
    """일꾼이 부르는 차례 셋. 시험은 가짜를 넣어 스레드 없이 `tick` 을 돌린다."""

    @property
    def paths(self) -> SyncPaths: ...

    def upload(self) -> PublishOutcome: ...

    def watch(self) -> WatchResult: ...

    def prune(self, should_stop: Callable[[], bool]) -> PruneOutcome: ...


def repository_exporter(paths: SyncPaths) -> Exporter:
    """앱 안 내보내기 — 저장소의 쓰기 잠금을 지나는 바이트 복사."""
    scenario = DuckDBScenarioRepository(paths.databases["simulation"])
    equipment = DuckDBEquipmentRepository(paths.databases["equipment"])

    def export(dataset: DatasetName, destination: Path) -> ExportedSnapshot:
        owner = scenario if dataset == "simulation" else equipment
        copied = owner.export_checkpoint_copy(destination)
        return ExportedSnapshot(copied.export, copied.observed, copied.lock_seconds)

    return export


@dataclass(frozen=True)
class StorageEngine:
    """실제 저장소에 붙은 차례. 프로세스에 하나다."""

    client: ObjectStorageClient
    paths: SyncPaths
    exporter: Exporter

    def upload(self) -> PublishOutcome:
        return publish_generation(
            self.client, self.paths, exporter=self.exporter, origin="app", note="앱 저장"
        )

    def watch(self) -> WatchResult:
        return watch_head(self.client, self.paths)

    def prune(self, should_stop: Callable[[], bool]) -> PruneOutcome:
        return prune(self.client, should_stop=should_stop)


@dataclass(frozen=True)
class WorkerStatus:
    """일꾼의 지금 상태. 잠금 안에서 만든 불변 사본이고 화면은 이것만 읽는다."""

    alive: bool
    phase: str
    last_tick: float
    dirty: Mapping[DatasetName, bool] = field(default_factory=dict)
    seq: int | None = None
    # 그 세대를 낸 쪽. `boot` 면 시작 펜스다 — 받은 뒤 아무도 저장하지 않았다.
    origin: Origin | None = None
    last_success_utc: str | None = None
    sizes: Mapping[DatasetName, int] = field(default_factory=dict)
    lock_seconds: float | None = None
    transfer_seconds: float | None = None
    failures: int = 0
    failure_kind: str | None = None
    blocked: str | None = None
    next_try_at: float | None = None
    cycle_started: float | None = None
    cycle_deadline: float | None = None
    last_prune_utc: str | None = None
    last_prune_deleted: int | None = None
    prune_failure: str | None = None


@dataclass(frozen=True)
class SyncHealth:
    """화면이 내는 판정. `overdue` 는 `SY-02` 의 갈래, `blocked` 는 `SY-03` 의 판정이다."""

    title: str
    overdue: str | None = None
    blocked: str | None = None


def _worker_gone(status: WorkerStatus | None, now: float) -> bool:
    if status is None or not status.alive:
        return True
    if status.cycle_started is not None:
        return status.cycle_deadline is not None and now > status.cycle_deadline
    return now - status.last_tick > TICK_STALE_SECONDS


def assess(status: WorkerStatus | None, marks: MarkClock, now: float) -> SyncHealth:
    """지금 상태 판정. 일꾼 밖에서 돈다 — 멈춘 일꾼의 값이 멈춰도 시간은 간다.

    올리는 중이면 5분을 넘겨도 진행으로 본다(큰 DB 의 정상 회차). 그 회차가 제한 시간을 넘기면
    매달린 것이다.
    """
    if _worker_gone(status, now):
        return SyncHealth(TITLE_FAILED, overdue=FAILURE_WORKER_ABSENT)
    assert status is not None
    if status.blocked is not None:
        return SyncHealth(TITLE_BLOCKED, blocked=status.blocked)
    oldest = marks.oldest
    uploading = status.phase == PHASE_UPLOADING
    late = oldest is not None and now - oldest > OVERDUE_SECONDS and not uploading
    if status.failures >= OVERDUE_FAILURES or late:
        return SyncHealth(TITLE_FAILED, overdue=status.failure_kind or FAILURE_OTHER)
    if uploading:
        return SyncHealth(TITLE_UPLOADING)
    if oldest is not None or any(status.dirty.values()):
        return SyncHealth(TITLE_DIRTY)
    return SyncHealth(TITLE_CLEAN)


class ObjectSyncWorker:
    """시계와 재시도. 판단(`tick`)은 스레드 없이도 불러 시험한다."""

    def __init__(
        self,
        engine: SyncEngine,
        *,
        clock: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], str] = sync_state.utc_now_text,
        audit: AuditTasks | None = None,
    ) -> None:
        self._engine = engine
        self._audit = audit
        self._clock = clock
        self._wall_clock = wall_clock
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._state_lock = threading.Lock()
        self._thread: threading.Thread | None = None
        started = clock()
        self._manual = False
        self._retry_at: float | None = None
        self._blocked: PushDecision | None = None
        self._blocked_until: float | None = None
        self._watch_at = started
        self._prune_at = started + PRUNE_FIRST_SECONDS
        self._improve_at = started + improve_cleanup.FIRST_SECONDS
        generation = sync_state.read_generation(engine.paths.generation)
        self._status = WorkerStatus(
            alive=False,
            phase=PHASE_IDLE,
            last_tick=started,
            seq=generation.base_seq,
            origin=base_origin(generation),
            last_success_utc=generation.base_synced_at_utc,
        )

    # ------------------------------------------------------------------ 바깥에서
    def wake(self) -> None:
        """막히지 않는다 — `sync_state` 의 리스너로 저장 경로에서 불린다."""
        self._wake.set()

    def request_now(self) -> None:
        """「지금 올리기」. 물러남을 비우고(연속 실패 수는 그대로), 막힘이면 다시 판정만 한다."""
        with self._state_lock:
            self._manual = True
        self._wake.set()

    def status(self) -> WorkerStatus:
        with self._state_lock:
            current = self._status
        thread = self._thread
        return _replaced(current, alive=thread is not None and thread.is_alive())

    def start(self) -> None:
        """배경 스레드를 세운다(데몬 — 앱 프로세스가 끝나면 함께 끝난다)."""
        if self._thread is not None:
            return
        sync_state.set_listener(self.wake)
        thread = threading.Thread(target=self._loop, name=THREAD_NAME, daemon=True)
        # 화면이 스레드 목록에서 이 객체를 찾는다(`running_worker`).
        setattr(thread, _HANDLE_ATTRIBUTE, self)
        self._thread = thread
        thread.start()

    def stop(self, timeout: float | None = None) -> None:
        """다음 확인 전에 멈춘다(시험·종료용)."""
        self._stop.set()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout)

    # ------------------------------------------------------------------ 고리
    def _loop(self) -> None:
        delay = 0.0
        while not self._stop.is_set():
            if delay > 0:
                self._wake.wait(min(delay, WAKE_SECONDS))
            self._wake.clear()
            if self._stop.is_set():
                return
            try:
                delay = self.tick()
            except BaseException as exc:  # noqa: BLE001 — 스레드가 죽으면 저장이 안 올라간다
                _LOGGER.exception("동기화 일꾼의 확인이 실패했습니다.")
                self._note_failure(self._clock(), classify_failure(exc))
                delay = SOFT_RETRY_SECONDS

    def tick(self) -> float:
        """확인 한 번. 할 일을 하고, 다음 확인까지 쉴 초를 돌려준다."""
        now = self._clock()
        audit = self._audit
        if audit is not None:
            audit.drain(now)
        requested = sync_state.take_upload_request()
        with self._state_lock:
            manual = self._manual
            self._manual = False
        if manual:
            # 누름은 물러남 대기만 비운다 — 연속 실패 수는 성공 때만 0 이다(누를 때마다 0 이면
            # 계속 실패하는 동안 배지가 「누르면 저장 잃음」 에 닿지 못한다).
            self._retry_at = None
            self._blocked_until = now
        dirty = self._read_dirty()
        if any(dirty.values()):
            sync_state.note_leftover_marks()
        self._set(last_tick=now, dirty=dirty)
        if requested or manual:
            self._retry_at = None
            due: float | None = now
        else:
            due = self._next_upload_at(sync_state.mark_clock())
        shipped_first = False
        if manual and audit is not None:
            # 「지금 올리기」 는 감사부터 — CI/CD 앞에 누르는 단추라 감사 미전송도 함께 비운다. 열린
            # 시간 묶음을 앞당겨 닫고 맨 앞 비우기 뒤에 든 줄까지 한 번 더 비운 뒤 올린다.
            audit.flush_now(now)
            self._run_audit(audit.run_ship, now)
            shipped_first = True
        if not shipped_first and audit is not None and audit.ship_due(now):
            self._run_audit(audit.run_ship, now)
        elif due is not None and due <= now:
            self._run_upload(now)
            if shipped_first and audit is not None:
                # DB 올리기가 남긴 감사 몫(올림 시간 묶음 · 막힘 · 실패 줄)도 같은 누름에 올린다 —
                # 「지금 올리기」 뒤 「감사 미전송 0」 을 보고 CI/CD 한다.
                after = self._clock()
                audit.flush_now(after)
                self._run_audit(audit.run_ship, after)
        elif now >= self._watch_at:
            self._run_watch(now)
        elif now >= self._prune_at:
            self._run_prune(now)
        elif audit is not None and audit.compact_due(now):
            self._run_audit(audit.run_compact, now)
        elif audit is not None and audit.mirror_due(now):
            self._run_audit(audit.run_mirror, now)
        elif now >= self._improve_at:
            self._run_improve(now)
        return self._pause(self._clock())

    def _run_audit(self, task: Callable[[float, Callable[[], bool]], None], now: float) -> None:
        """감사 할 일 하나 — 쉬는 동안의 회차로 적고 호출마다 마감을 늘린다(실패는 감사 몫)."""
        try:
            with self._quiet_cycle(now, QUIET_CALL_SECONDS):
                task(now, self._audit_step)
        except Exception:  # noqa: BLE001 — 감사가 DB 동기화 상태를 바꾸지 않는다
            _LOGGER.exception("감사 기록 할 일이 실패했습니다.")

    def _audit_step(self) -> bool:
        """감사 버킷 호출 하나 앞 — 진행을 적고 DB 올리기에 자리를 내줄지 본다(정리와 같은 꼴)."""
        self._set(cycle_deadline=self._clock() + QUIET_CALL_SECONDS)
        return self._should_yield()

    def _read_dirty(self) -> dict[DatasetName, bool]:
        databases = self._engine.paths.databases
        return {name: sync_state.treat_as_dirty(databases[name]) for name in DATASET_NAMES}

    def _next_upload_at(self, marks: MarkClock) -> float | None:
        if self._blocked is not None:
            # 재판정이 실패하면 물러남이 더 늦다. 지난 재판정 시각을 돌려주면 쉬지 않고 되풀이한다.
            moments = [self._blocked_until, self._retry_at]
            return max((moment for moment in moments if moment is not None), default=None)
        if self._retry_at is not None:
            return self._retry_at
        if marks.first is None or marks.last is None:
            return None
        return min(marks.first + GATHER_SECONDS, marks.last + QUIET_SECONDS)

    def _pause(self, now: float) -> float:
        """다음에 할 일까지의 초. 없어도 `WAKE_SECONDS` 안에는 깨어난다."""
        moments = [self._watch_at, self._prune_at, self._improve_at]
        due = self._next_upload_at(sync_state.mark_clock())
        if due is not None:
            moments.append(due)
        if self._audit is not None:
            moments.append(self._audit.next_due(now))
        wait = max(min(moments) - now, 0.0)
        phase = self._phase(due)
        # 할 일을 마친 시각도 살아 있다는 표지다 — 긴 회차 뒤의 쉼이 「돌지 않음」 이 되지 않게.
        self._set(phase=phase, next_try_at=due, last_tick=now)
        return min(wait, WAKE_SECONDS)

    def _phase(self, due: float | None) -> str:
        if self._blocked is not None:
            return PHASE_BLOCKED
        if self._retry_at is not None:
            return PHASE_RETRY
        return PHASE_IDLE if due is None else PHASE_WAITING

    def _cycle_deadline(self, now: float) -> float:
        databases = self._engine.paths.databases
        total = 0
        for path in databases.values():
            try:
                total += path.stat().st_size
            except OSError:
                continue
        # 재시도 3번까지 든 시간이 끝이다(`ObjectStorageClient._run`).
        return now + 3 * transfer_timeout_seconds(total) + CYCLE_SLACK_SECONDS

    def _run_upload(self, now: float) -> None:
        sync_state.begin_cycle()
        self._set(
            phase=PHASE_UPLOADING,
            next_try_at=None,
            cycle_started=now,
            cycle_deadline=self._cycle_deadline(now),
        )
        carried = False
        try:
            carried = self._apply(self._engine.upload(), self._clock())
        except (SnapshotBusy, SnapshotRaced):
            self._retry_at = self._clock() + SOFT_RETRY_SECONDS
        except (Exception, SystemExit) as exc:  # noqa: BLE001 — 어떤 실패든 물러나서 다시 한다
            self._note_failure(self._clock(), classify_failure(exc))
        finally:
            sync_state.end_cycle(carried=carried)
            # 다음 확인까지 기다리면 화면이 그동안 「올릴 것 있음」 을 보인다.
            self._set(cycle_started=None, cycle_deadline=None, dirty=self._read_dirty())

    def _apply(self, outcome: PublishOutcome, now: float) -> bool:
        """회차 결과를 상태에 적는다. 돌려주는 값은 들고 간 표시가 정본에 닿았는지다."""
        reexported = [name for name in outcome.restored if name in outcome.uploaded]
        if reexported:
            # 앞 세대 멤버를 손으로 지웠거나 저장소가 확인을 막는다 — 다음 pod 가 알 수 있게 남긴다.
            # 올리기 전에 멈춘 회차(`LOCAL_MISSING` 등)는 올린 것이 없어 남기지 않는다.
            _LOGGER.warning(
                "앞 세대 멤버가 저장소에 없거나 확인이 애매해 다시 올렸습니다 — %s",
                ", ".join(reexported),
            )
        copy = outcome.unpublished_copy
        if copy is not None and not copy.stored:
            # 미게시 세대가 이 서버 디스크에만 있다 — 막힌 동안 다시 판정마다 다시 올린다.
            _LOGGER.warning("미게시 세대를 버킷에 남기지 못했습니다 — %s", copy.failure)
        if outcome.settled is not None:
            self._note_success(outcome.settled)
        if outcome.confirm_deferred:
            self._retry_at = now + SOFT_RETRY_SECONDS
            return False
        if outcome.stop is PublishStop.REMOTE_MOVED or outcome.stop is PublishStop.FORKED:
            self._note_blocked(PushDecision.BLOCKED_UNPUBLISHED, now)
            return False
        if outcome.stop is PublishStop.LOCAL_MISSING:
            self._note_failure(now, FAILURE_OTHER)
            return False
        if outcome.decision in BLOCKING_PUSH:
            self._note_blocked(outcome.decision, now)
            return False
        self._retry_at = None
        self._blocked = None
        self._blocked_until = None
        self._set(failures=0, failure_kind=None, blocked=None)
        if outcome.published and outcome.pointer is not None:
            audit_recorder.count(audit_recorder.SUMMARY_SYNC, "published")
            self._note_success(
                outcome.pointer,
                sizes={name: result.size_bytes for name, result in outcome.uploaded.items()},
                lock_seconds=outcome.lock_seconds,
                transfer_seconds=outcome.transfer_seconds,
            )
        self._watch_at = now + WATCH_SECONDS
        return True

    def _note_success(
        self,
        pointer: Pointer,
        *,
        sizes: Mapping[DatasetName, int] | None = None,
        lock_seconds: float | None = None,
        transfer_seconds: float | None = None,
    ) -> None:
        with self._state_lock:
            current = self._status
            self._status = _replaced(
                current,
                seq=pointer.seq,
                origin=pointer.origin,
                last_success_utc=self._wall_clock(),
                sizes={**current.sizes, **(sizes or {})},
                lock_seconds=current.lock_seconds if lock_seconds is None else lock_seconds,
                transfer_seconds=(
                    current.transfer_seconds if transfer_seconds is None else transfer_seconds
                ),
            )

    def _note_blocked(self, decision: PushDecision, now: float) -> None:
        if self._blocked is not decision:
            audit_recorder.record(
                "sys_sync_blocked",
                out="fail",
                actor="system:object_sync",
                det={"decision": decision.value},
            )
        self._blocked = decision
        self._blocked_until = now + BLOCKED_RECHECK_SECONDS
        self._retry_at = None
        self._set(blocked=decision.value)

    def _note_failure(self, now: float, kind: str) -> None:
        with self._state_lock:
            failures = self._status.failures + 1
            self._status = _replaced(self._status, failures=failures, failure_kind=kind)
        steps = FAILURE_BACKOFF_SECONDS
        self._retry_at = now + steps[min(failures, len(steps)) - 1]
        audit_recorder.record(
            "sys_sync_fail",
            out="fail",
            actor="system:object_sync",
            det={"kind": kind, "failures": failures},
        )

    @contextmanager
    def _quiet_cycle(self, now: float, seconds: float) -> Iterator[None]:
        """쉬는 동안의 호출도 회차로 적는다. 답 없는 저장소에서 호출 하나가 3분을 넘긴다."""
        self._set(cycle_started=now, cycle_deadline=now + seconds)
        try:
            yield
        finally:
            self._set(cycle_started=None, cycle_deadline=None)

    def _run_watch(self, now: float) -> None:
        self._watch_at = now + WATCH_SECONDS
        try:
            with self._quiet_cycle(now, QUIET_CALL_SECONDS):
                result = self._engine.watch()
        except (Exception, SystemExit) as exc:  # noqa: BLE001 — 다음 확인에 다시 본다
            _LOGGER.warning("동기화 HEAD 확인 실패 — %s", classify_failure(exc))
            return
        if result.decision in BLOCKING_PUSH:
            self._note_blocked(result.decision, now)
        elif self._blocked is not None:
            self._blocked = None
            self._blocked_until = None
            self._set(blocked=None)

    def _run_prune(self, now: float) -> None:
        try:
            with self._quiet_cycle(now, PRUNE_LIST_SECONDS):
                outcome = self._engine.prune(self._prune_step)
        except (Exception, SystemExit) as exc:  # noqa: BLE001 — 저장을 막지 않는다. 다음 날 다시
            self._prune_at = now + PRUNE_EVERY_SECONDS
            self._set(prune_failure=classify_failure(exc))
            return
        leftover = outcome.interrupted or outcome.plan.deferred > 0
        self._prune_at = now + (PRUNE_LEFTOVER_SECONDS if leftover else PRUNE_EVERY_SECONDS)
        self._set(
            last_prune_utc=self._wall_clock(),
            last_prune_deleted=outcome.deleted,
            prune_failure=None,
        )

    def _run_improve(self, now: float) -> None:
        """개선 카드 하루 정리 한 회차 — 다음 회차를 먼저 하루 뒤로 옮긴다. 카드 사이마다
        올리기에 자리를 내줄지 보고(`_should_yield`), 내주고 멈췄으면 남은 몫을
        `IMPROVE_LEFTOVER_SECONDS` 뒤에 잇는다. 결과가 있으면(자리 ready · 끄개 on) 감사 한 줄을
        시스템 행위자로 남긴다. 넘어져도 로그 한 줄뿐이다 — DB 동기화 상태 · 실패 수(`SY-02`)를
        바꾸지 않는다."""
        self._improve_at = now + improve_cleanup.EVERY_SECONDS
        yielded: list[bool] = []

        def step() -> bool:
            stop = self._should_yield()
            if stop:
                yielded.append(True)
            return stop

        try:
            with self._quiet_cycle(now, IMPROVE_ROUND_SECONDS):
                tally = improve_cleanup.run_scheduled(step)
        except (Exception, SystemExit) as exc:  # noqa: BLE001 — 개선 몫 — 저장을 막지 않는다
            _LOGGER.warning("개선 하루 정리 실패 — %s", type(exc).__name__)
            return
        if yielded:
            self._improve_at = now + IMPROVE_LEFTOVER_SECONDS
        if tally is None:
            return
        audit_recorder.record(
            "sys_improve_cleanup",
            out="success" if tally.error is None else "fail",
            actor="system:object_sync",
            det={
                "cards": tally.cards,
                "photos": tally.photos,
                "objects": tally.objects,
                "skipped": tally.skipped,
            },
        )

    def _prune_step(self) -> bool:
        """낱개를 지우기 전 — 진행을 적고 올리기에 자리를 내줄지 본다."""
        self._set(cycle_deadline=self._clock() + QUIET_CALL_SECONDS)
        return self._should_yield()

    def _should_yield(self) -> bool:
        with self._state_lock:
            if self._manual:
                return True
        if sync_state.upload_requested():
            return True
        due = self._next_upload_at(sync_state.mark_clock())
        return due is not None and due <= self._clock()

    def _set(self, **changes: object) -> None:
        with self._state_lock:
            self._status = _replaced(self._status, **changes)


def _replaced(status: WorkerStatus, **changes: object) -> WorkerStatus:
    return WorkerStatus(**{**status.__dict__, **changes})


def base_origin(state: GenerationState) -> Origin | None:
    """기준 세대를 낸 쪽 — 받을 때 든 포인터 본문(사이드카)에서 읽는다. 받지 않고 읽는다.

    못 읽으면 모름이다 — 화면 꼬리 하나라 일꾼을 세우는 일을 막지 않는다.
    """
    if state.base_pointer_key is None or state.base_pointer_json is None:
        return None
    try:
        return pointer_from_json(state.base_pointer_json, pointer_key=state.base_pointer_key).origin
    except (ValueError, KeyError, TypeError):
        return None


_START_LOCK = threading.Lock()


class WorkerHandle(Protocol):
    def status(self) -> WorkerStatus: ...

    def request_now(self) -> None: ...

    def stop(self, timeout: float | None = None) -> None: ...


def running_worker() -> WorkerHandle | None:
    """이 프로세스에서 살아 있는 일꾼. 없으면 None."""
    for thread in threading.enumerate():
        if thread.name != THREAD_NAME or not thread.is_alive():
            continue
        worker = getattr(thread, _HANDLE_ATTRIBUTE, None)
        if worker is not None and callable(getattr(worker, "status", None)):
            return cast(WorkerHandle, worker)
    return None


def current_status() -> WorkerStatus | None:
    """화면이 읽는 값. 메모리뿐이고 디스크 · 네트워크를 쓰지 않는다."""
    worker = running_worker()
    return None if worker is None else worker.status()


def build_storage_engine() -> StorageEngine:
    paths = default_paths()
    return StorageEngine(
        client=ObjectStorageClient(settings=load_settings()),
        paths=paths,
        exporter=repository_exporter(paths),
    )


def build_audit() -> AuditTasks | None:
    """감사 할 일 — 기록기가 꺼진 프로세스면 `None`(일꾼이 감사를 부르지 않는다)."""
    if not audit_recorder.enabled():
        return None
    return build_audit_tasks(ObjectStorageClient(settings=load_settings()))


def start_object_sync(
    *,
    build_engine: Callable[[], SyncEngine] = build_storage_engine,
    build_audit_work: Callable[[], AuditTasks | None] = build_audit,
) -> WorkerHandle | None:
    """조건이 맞으면 이 프로세스의 일꾼을 (없을 때만) 세운다. 어떤 실패도 올리지 않는다.

    실패는 로그에 남고 `managed` 면 `assess` 가 `SY-02`(`worker_absent`)로 드러낸다.
    """
    try:
        if not sync_boot.enable_sync_state_if_managed():
            return None
        if sync_boot.read_boot_record() is None:
            _LOGGER.warning("시작 받기 기록이 없어 동기화 일꾼을 세우지 않습니다.")
            return None
        with _START_LOCK:
            existing = running_worker()
            if existing is not None:
                return existing
            try:
                audit = build_audit_work()
            except Exception:
                # 감사 할 일을 못 세워도 DB 동기화 일꾼은 선다(감사가 DB 동기화를 막지
                # 않는다). 기록은 스풀에만 쌓이므로 AD-12 「올리기 없음」 으로 알린다.
                _LOGGER.exception("감사 기록 할 일을 세우지 못했습니다 — 일꾼은 감사 없이 섭니다.")
                note_audit_tasks_missing()
                audit = None
            worker = ObjectSyncWorker(build_engine(), audit=audit)
            worker.start()
            return worker
    except Exception:
        _LOGGER.exception("동기화 일꾼을 시작하지 못했습니다.")
        return None
