# Purpose: 저장된 리비전(또는 편집본 번호)을 세션 없이 계산 입력 한 벌로 여는 새 서버 입구다.

"""세션 없는 계산 입구(사전 작업 15 의 최소판).

지금 화면은 「들어가는 길」 다섯이 세션을 읽는다(`page_bootstrap.load_page_context` ·
`reference_cache` · `scenario_state.ensure_active_scenario` · `selected_month_range` ·
`resolve_effective_months` — 시제품 기록 `spike.md` 5-1). 새 서버는 요청이 **무엇을 계산할지**를
싣고 이 입구 하나가 같은 꼴의 입력(활성 시나리오 dict · 기준정보 표 · 판)을 짓는다.

- **고르는 칸**(`source`)은 첫날부터 셋이다 — 빈 값(최신 공식버전 — 첫 접속 기본값), `revision:<id>`
  (저장된 리비전), `draft:<id>`(서버 편집본 번호 — 결정 7, 탭마다 하나인 시나리오 편집본
  `api.scenario_edits`). 그 사람 · 그 탭의 번호가 아니면 「찾지 못함」 으로 답한다(조용히
  공식버전으로 바꾸지 않는다).
- 응답에는 **내용 토큰**(`content_token` — 계산 칸 열쇠, `scenario_state.pristine_content_token`)을
  싣는다. 같은 토큰이면 같은 계산이다.
- 「지금 공식버전」 은 30초에 한 번만 저장소에 묻는다(지금 앱 `RECHECK_SECONDS` 와 같은 주기). 그
  값은 첫 접속 기본값 · 표지에만 쓰고, 브라우저가 고른 리비전을 바꾸지 않는다(`spike.md` 5-4).
- 빈 저장소면 운영 서버가 아닐 때만 내장 합성 시드를 첫 공식버전으로 세운다 — 지금 첫 세션의
  부트스트랩(`scenario_activation.bootstrap_latest_official_scenario`)과 같은 규칙 · 같은 때(첫 계산
  요청)다. 그 결과(실패 갈래 · 성공)는 지금 앱처럼 통합인증 점검 최근 사건 고리에 한 줄 남긴다.

**Streamlit 몫.** 계산 함수(`persistence.cache` · `services.simulation_cache` 등)가 `st.cache_data`
때문에 Streamlit 을 import 한다(실행 문맥 없이 돈다 — `spike.md` 5-3). 그래서 이 모듈은 그 import 를
**함수 안**에 두어 껍데기 창구(`/me` · 상태 검사 · 결과물)는 Streamlit 없이 서게 한다. 계산 칸을 한
창구로 떼는 일(사전 작업 13)이 끝나면 이 늦은 import 가 Streamlit 을 더는 끌어오지 않는다.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Any, Final, Literal

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.persistence.models import ScenarioPreset

# 지금 앱이 공식버전 · 최신 리비전을 다시 보는 주기(`intro_summary.RECHECK_SECONDS` ·
# `scenario_activation.LATEST_RECHECK_SECONDS` — 둘 다 30초).
RECHECK_SECONDS: Final = 30.0
_LOGGER = logging.getLogger(__name__)
_SOURCE: Final = re.compile(r"^(?P<kind>revision|draft):(?P<ident>[A-Za-z0-9_-]{1,64})$")


class SourceError(Exception):
    """고른 계산 대상을 열 수 없다 — 창구가 그대로 상태 코드 · 짧은 글로 낸다."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


class NoRevision(SourceError):
    """최신 공식버전을 고르라는데 공식버전이 없다 — 거절이 아니라 「불러온 리비전 없음」 장면이다.

    지금 화면은 이 때 빈 상태 회색 줄 · 상태 알림 `SC-01` · 조건 줄 「올라온 리비전 없음」 을
    보인다(결정 9). 창구는 이 예외를 받아 200 과 함께 그 장면 덩이를 낸다."""

    def __init__(self) -> None:
        super().__init__(404, "no_official", "공식버전이 없습니다.")


@dataclass(frozen=True)
class SourceRef:
    """요청이 고른 계산 대상 — 최신 공식(`official`) · 저장된 리비전 · 서버 편집본."""

    kind: Literal["official", "revision", "draft"]
    ident: str | None = None

    @property
    def text(self) -> str:
        return "" if self.kind == "official" else f"{self.kind}:{self.ident}"


def parse_source(raw: str | None) -> SourceRef:
    """질의 칸 `source` 를 읽는다. 꼴 밖이면 422."""
    value = (raw or "").strip()
    if not value:
        return SourceRef("official")
    matched = _SOURCE.fullmatch(value)
    if matched is None:
        raise SourceError(422, "bad_source", "계산 대상 꼴이 아닙니다(revision:<id> · draft:<id>).")
    kind = matched.group("kind")
    return SourceRef("revision" if kind == "revision" else "draft", matched.group("ident"))


@dataclass(frozen=True)
class CalcSource:
    """계산 입력 한 벌 — 지금 화면의 `PageContext` 에서 세션 칸을 뺀 꼴 + 머리 띠 이름표."""

    database: str
    source: SourceRef
    scenario_id: str
    revision_id: str
    revision_no: int
    scenario_name: str
    revision_name: str
    simulation_code: str
    source_type: str
    registered_at: datetime
    saved_at: datetime
    first_month: int | None
    last_month: int | None
    reference_version: int
    reference_tables: Mapping[str, pd.DataFrame]
    active: dict[str, Any]
    preset: ScenarioPreset
    # 최신 공식버전(리비전 id, 번호) — 30초 확인 값. 없으면 None.
    official: tuple[str, int] | None
    # 이 시나리오에 올라온 리비전보다 새 리비전이 있으면 그 번호(「최신 rN 있음」).
    newer_revision_no: int | None = None
    extras: dict[str, Any] = field(default_factory=dict)

    @property
    def content_token(self) -> str:
        return str(self.active["content_token"])

    @property
    def is_official(self) -> bool:
        return self.official is not None and self.official[0] == self.revision_id


class _Recheck:
    """DB 마다 30초 칸 하나(공식버전 · 시나리오 최신 번호). 프로세스 메모리."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._held: dict[tuple[str, str], tuple[float, Any]] = {}

    def get(self, key: tuple[str, str], load: Any, *, now: float | None = None) -> Any:
        moment = time.monotonic() if now is None else now
        with self._lock:
            held = self._held.get(key)
        if held is not None and moment - held[0] < RECHECK_SECONDS:
            return held[1]
        value = load()
        with self._lock:
            self._held[key] = (moment, value)
        return value

    def forget(self) -> None:
        with self._lock:
            self._held.clear()


_RECHECK = _Recheck()
_BOOTSTRAPPED: set[str] = set()
_BOOT_LOCK = threading.Lock()


def forget_official_recheck() -> None:
    """30초 칸만 비운다 — 누른 칩이 낡은 공식버전을 들고 있던 때(지금
    `forget_intro_summary_check`)."""
    _RECHECK.forget()


def forget_rechecks() -> None:
    """시험 · 새 DB 로 바꿀 때 30초 칸과 부트스트랩 표지를 비운다."""
    _RECHECK.forget()
    with _BOOT_LOCK:
        _BOOTSTRAPPED.clear()


def _ensure_bootstrapped(database: str) -> None:
    """빈 저장소의 내장 시드(운영 서버가 아닐 때만) — 프로세스마다 DB 하나에 한 번.

    처음 저장소를 연 결과를 통합인증 점검 최근 사건 고리에 남긴다 — 지금 앱 첫 회차 부트스트랩
    자리(`app.py`)와 같은 규칙이다. 실패면 `note_boot_failure`(갈래 · 오류 종류 — 같은 갈래가
    이어지면 처음 한 번) 뒤 같은 예외를 그대로 올리고(응답은 그대로), 성공이면 `note_boot_success`
    로 이어짐을 끊는다. C-DEP 에는 서버 로그 창구가 없어 이 한 줄이 개발자가 참고 줄과 맞출 자리다.

    성공한 부름마다 그 뒤에 공식버전 자동 갱신 예약을 (없을 때만) 세운다 — 지금 앱이 회차마다
    부트스트랩 뒤에 부르는 자리다(`auto_update_boot`). 부트스트랩이 실패하면 세우지 않는다.

    첫 시드는 앱 자신의 쓰기다(지금 `app.py` 의 `as_system("system:app")` 과 같은 자리) — 첫 계산
    요청을 보낸 사람의 등급으로 막지 않고, 감사 행위자는 `system:app` 이다.
    """
    from capa_simulation.api.auto_update_boot import ensure_scheduler
    from capa_simulation.auth import runtime

    with _BOOT_LOCK:
        first = database not in _BOOTSTRAPPED
        if first:
            from capa_simulation.application_bootstrap import ensure_initial_scenario
            from capa_simulation.audit.recorder import as_system
            from capa_simulation.persistence.cache import get_scenario_repository
            from capa_simulation.scenario_activation import builtin_seed_allowed

            try:
                with as_system("system:app"):
                    ensure_initial_scenario(
                        get_scenario_repository(database), seed=builtin_seed_allowed()
                    )
            except Exception as error:
                _note_boot_failure(error)
                raise
            _BOOTSTRAPPED.add(database)
    if first:
        runtime.note_boot_success()
    ensure_scheduler(database)


def _note_boot_failure(error: BaseException) -> None:
    """첫 저장소 열기 실패 한 줄(`runtime.note_boot_failure`) — 갈래는 지금 앱 시작 실패 판의
    판정(`boot_stop.classify_boot_failure` · `kind_name`)이다. 적다 넘어져도 원래 예외를 가리지
    않는다."""
    try:
        from capa_simulation.auth import runtime
        from capa_simulation.components.boot_stop import classify_boot_failure, kind_name

        runtime.note_boot_failure(classify_boot_failure(error).code, kind_name(error))
    except Exception:  # noqa: BLE001 — 사건 한 줄이 처음 실패를 가리면 안 된다
        _LOGGER.exception("앱 시작 실패 사건을 남기지 못했습니다.")


def latest_official_release(database: str) -> Any | None:
    """최신 공식버전 발행 기록 — 30초에 한 번만 저장소를 본다. 머리 띠 · 첫 접속 기본값
    (`latest_official`)과 HOME 주요 Case 공식 칩이 같은 칸을 읽는다(지금 앱 두 자리가 입장 요약의
    같은 세션 값 `latest_official_identity` 를 읽는 것과 같다 — 서로 다른 말을 하지 않는다)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    def load() -> Any | None:
        return get_scenario_repository(database).latest_official_release()

    return _RECHECK.get((database, "official"), load)


def latest_official(database: str) -> tuple[str, int] | None:
    """최신 공식버전(리비전 id, 번호) — 30초에 한 번만 저장소를 본다(`latest_official_release`)."""
    release = latest_official_release(database)
    return None if release is None else (str(release.revision_id), int(release.release_no))


def _latest_revision_no(database: str, scenario_id: str) -> int | None:
    from capa_simulation.persistence.cache import get_scenario_repository

    def load() -> int | None:
        listed = get_scenario_repository(database).list_scenarios(include_archived=True)
        found = next((item for item in listed if item.scenario_id == scenario_id), None)
        return None if found is None else int(found.active_revision_no)

    value: int | None = _RECHECK.get((database, f"latest:{scenario_id}"), load)
    return value


def open_source(database: str, ref: SourceRef) -> CalcSource:
    """고른 대상을 계산 입력 한 벌로 연다. 열 수 없으면 `SourceError`."""
    if ref.kind == "draft":
        # 편집본 알맹이는 탭마다 하나인 서버 시나리오 편집본(`api.scenario_edits` — 기준 정보 ·
        # 생산 계획 적용이 함께 쌓임)이 든다. 남의 번호 · 다른 탭의 번호는 404.
        from capa_simulation.api import scenario_edits

        return scenario_edits.as_source(scenario_edits.resolve(str(ref.ident)))
    from capa_simulation.io.reference_cache import reference_version_for_revision
    from capa_simulation.persistence.cache import load_scenario_snapshot_for_activation
    from capa_simulation.scenario_state import EDITABLE_SCENARIO_TABLES, pristine_content_token
    from capa_simulation.services.month_filter import available_month_range

    _ensure_bootstrapped(database)
    official = latest_official(database)
    if ref.kind == "official":
        if official is None:
            raise NoRevision()
        revision_id = official[0]
    else:
        revision_id = str(ref.ident)
    try:
        snapshot = load_scenario_snapshot_for_activation(database, revision_id)
    except (LookupError, ValueError) as error:
        raise SourceError(404, "revision_not_found", "그 리비전을 찾지 못했습니다.") from error
    missing = [name for name in EDITABLE_SCENARIO_TABLES if name not in snapshot.tables]
    if missing:
        raise SourceError(
            409, "revision_incomplete", f"불러온 리비전에 기준정보가 없습니다: {', '.join(missing)}"
        )
    version = reference_version_for_revision(snapshot.revision.revision_id)
    # 지금 세션 활성화(`scenario_state.activate_scenario_tables`)와 같은 꼴 — 표는 공용 칸의 잠긴
    # 프레임을 그대로 쓴다(새 서버는 표를 고치지 않는다 — 편집은 편집본 몫).
    active: dict[str, Any] = {
        "reference_version": version,
        "revision": snapshot.revision.revision_no,
        "content_token": pristine_content_token(version),
        "tables": {name: snapshot.tables[name] for name in EDITABLE_SCENARIO_TABLES},
    }
    first: int | None
    last: int | None
    try:
        first, last = available_month_range(snapshot.tables["RQ_PKG_PLAN"], "RQ_PKG_PLAN")
    except (KeyError, ValueError, TypeError):
        first, last = None, None
    scenario = snapshot.scenario
    latest_no = _latest_revision_no(database, scenario.scenario_id)
    newer = (
        latest_no if latest_no is not None and latest_no > snapshot.revision.revision_no else None
    )
    return CalcSource(
        database=database,
        source=ref,
        scenario_id=scenario.scenario_id,
        revision_id=snapshot.revision.revision_id,
        revision_no=int(snapshot.revision.revision_no),
        scenario_name=scenario.scenario_name,
        revision_name=snapshot.revision.revision_name,
        simulation_code=scenario.source_simulation_code,
        source_type=scenario.source_type,
        registered_at=scenario.source_registered_at or scenario.created_at,
        saved_at=snapshot.revision.created_at,
        first_month=first,
        last_month=last,
        reference_version=version,
        reference_tables=snapshot.tables,
        active=active,
        preset=snapshot.preset,
        official=official,
        newer_revision_no=newer,
    )


def selected_period(source: CalcSource, start: str | None, end: str | None) -> tuple[int, int]:
    """고른 조회기간(사이드바 값 — 유효 기간이 아니다). 요청이 주지 않으면 리비전 프리셋(지금 앱이
    활성화 뒤 `apply_pending_scenario_preset` 으로 세우는 값)이고, 고를 수 있는 범위 밖이면 범위
    끝으로 끼운다(`period_field.render_period_field` 와 같다)."""
    from capa_simulation.components.month_range_picker import clamp_month_range
    from capa_simulation.services.scenario_month_bounds import scenario_month_bounds
    from capa_simulation.settings import MONTH_SELECTION_END, MONTH_SELECTION_START, format_month

    chosen_start = _month(start) if start else int(source.preset.start_month)
    chosen_end = _month(end) if end else int(source.preset.end_month)
    low, high = scenario_month_bounds(
        dict(source.reference_tables), MONTH_SELECTION_START, MONTH_SELECTION_END
    )
    clamped = clamp_month_range(
        format_month(chosen_start), format_month(chosen_end), format_month(low), format_month(high)
    )
    return int(clamped[0].replace("-", "")), int(clamped[1].replace("-", ""))


def default_period(start: str | None, end: str | None) -> tuple[int, int]:
    """불러온 리비전이 없을 때의 조회기간 — 요청 값이 있으면 그것, 없으면 앱 기본 범위(지금
    `period_field.current_month_range` 의 기본값)."""
    from capa_simulation.settings import MONTH_SELECTION_END, MONTH_SELECTION_START

    return (
        _month(start) if start else int(MONTH_SELECTION_START),
        _month(end) if end else int(MONTH_SELECTION_END),
    )


def _month(text: str) -> int:
    value = text.replace("-", "").strip()
    if not (value.isdigit() and len(value) == 6 and 1 <= int(value[4:]) <= 12):
        raise SourceError(422, "bad_month", f"달 꼴이 아닙니다: {text}")
    return int(value)
