# Purpose: 시나리오 관리 「자동 갱신」 탭(상태·설정·지금 실행·실행/설정 기록)을 그린다.

"""시나리오 관리 넷째 탭 「자동 갱신」(2026-10-15 사용자 결정).

켜 두면 매일 지정 시각에 앱 안에서 BigDataQuery 목록을 본다. 시뮬레이션명에 키워드(기본 `PSM`)와
주차(`W##`)가 있고 현재 공식버전보다 새 코드를 받아 등록 → 확보율 판정(기준 미만 공정 off) →
리비전 2 → 공식버전 발행까지 한다. 규칙은 `services/auto_official_update.py`, 한 회차는
`auto_official_update_runner.py`, 예약은 `auto_update_scheduler.py` 다. 이 탭은 그 셋을 보여 주고
설정을 바꾼다.

- **지금 상태**: 이 실행(앱 프로세스)에서 예약이 서 있는가 — 실행 줄 허락
  (`CAPA_AUTO_OFFICIAL_UPDATE=1`)이 없으면 「이 서버에서는 꺼짐」 값 줄, 서 있으면 다음 실행
  시각(오늘 회차를 이미 잡았으면 내일), 그리고 현재 공식버전의 주차(공식버전이 없으면 값 줄
  「없음」, 읽지 못하면 오류). 설정 값은 바로 아래 설정 칸이 말한다. 회차가 오래 돌거나 배경 확인이
  멈춘 것 같으면 경고한다(사내 조회에는 시간 제한이 없다).
- **설정**: 켜기·확인 시각·시뮬레이션명 키워드·기준 확보율. 공용 프로필이라 저장은 편집을 시작할
  때 본 version 과 대조하고, 바꾼 칸을 설정 변경 기록에 남긴다. **켤 때** 현재 공식버전에 주차가
  없으면 저장하지 않고 오류로 알린다.
- **지금 실행**: 예약과 같은 회차 함수를 지금 한 번 돈다(시험·확인용). 켜짐·실행 줄 허락과
  상관없이 돈다. 회차 선점 키가 누를 때마다 달라 **같은 날 예약 회차를 막지도, 그것에 막히지도
  않는다** — 이미 받은 코드는 다시 받지 않으므로 같은 코드가 두 번 발행되지 않는다. 같은
  프로세스에서 다른 회차가 도는 중이면 돌지 않고 알린다. 현재 공식버전에 주차가 없으면 아무것도
  하지 않고 오류로 알린다(기록도 남기지 않는다). 회차 전에 세션에 표를 적어 두므로, 도는 사이
  다른 칸을 눌러 결과 알림이 끊겨도 새 실행이 실행 기록에서 찾는다 — 아직 돌면 끝날 때까지 기록을
  다시 보다가 결과를 보인다. 발행한 회차에 소요대수에 들지 않은 수요가 있었으면 화면 발행과 같이
  성공 알림 뒤 그 건수를 경고로 따로 낸다 — 알림창 · Alarm 에만(실행 기록의 사유에는 이어 적힌
  그대로다).
- **실행 기록·off 공정·설정 변경 기록** 표. 실행 기록은 그 경고가 사유 끝에 이어 적혀 칸이 좁으면
  잘려 안 보이므로 「결과」 바로 뒤 「경고」 칸에 짧은 표지를 따로 둔다. 「사유」 칸은 「마지막
  확인」 처럼 운영 진단 글이라 개발자가 아니면 화면 공용 꼴이다 — 회차 안의 BigDataQuery 조회
  실패는 그 칸에 남는다(`admin_view.diagnostic_message`).

설정 칸에는 `key` 를 두지 않는다(HOME 판정 기준 편집기와 같은 까닭) — 키가 붙은 칸은 한 번 그려진
뒤 세션 값을 써서, 다른 사람이 바꾼 설정을 이 화면이 못 본 채 저장 한 번으로 되돌린다. 키 없는
칸은 `value=` 가 바뀌면 새로 서서 저장본을 따라온다.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import Final
from uuid import uuid4

import pandas as pd
import streamlit as st

from capa_simulation import alerts
from capa_simulation.audit import recorder as audit_recorder
from capa_simulation.auto_official_update_runner import (
    AutoUpdateSources,
    Clock,
    auto_off_marks,
    current_official_baseline,
    run_auto_official_update,
    split_published_reason,
)
from capa_simulation.auto_update_scheduler import (
    ENV_VAR,
    SchedulerStatus,
    running_scheduler,
    scheduler_opted_in,
)
from capa_simulation.components.data_error_mark import render_data_error
from capa_simulation.components.flash import FlashKind, pending_flash, queue_flash, render_flash
from capa_simulation.components.grade_hooks import diagnostic_message, viewer_can
from capa_simulation.components.intro_summary import forget_intro_summary_check
from capa_simulation.components.literal_markdown import (
    literal_markdown,
    markdown_safe_tildes,
    quoted,
)
from capa_simulation.components.process_labels import ProcessLabels, get_process_labels
from capa_simulation.components.profile_caption import render_profile_heading
from capa_simulation.components.required_exclusion_notice import (
    REQUIRED_TAB_GOTO,
    required_check_target,
)
from capa_simulation.components.scenario_management_tabs import AUTO_UPDATE_TAB_NAME
from capa_simulation.components.stop_examples import markdown_examples
from capa_simulation.components.write_guard import (
    SEEN_MISSING_MESSAGE,
    SeenToken,
    held_notice,
    held_profile_conflict,
    is_own_save,
    note_notice,
    note_profile_conflict,
    notice_marks,
    own_save_marks,
    profile_conflict_marks,
    queue_refusal,
    remember_own_save,
    remember_seen,
    seen,
    take_refusal,
)
from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
from capa_simulation.persistence.auto_official_update_store import (
    AutoOfficialUpdateSettingsConflict,
)
from capa_simulation.persistence.cache import (
    clear_global_securement_threshold_cache,
    get_scenario_repository,
)
from capa_simulation.persistence.models import (
    AutoOfficialUpdateExclusion,
    AutoOfficialUpdateRun,
    AutoOfficialUpdateSettingChange,
    AutoOfficialUpdateSettings,
)
from capa_simulation.persistence.repository import DuckDBScenarioRepository
from capa_simulation.scenario_activation import (
    active_persisted_revision_id,
    active_persisted_scenario_id,
)
from capa_simulation.services.auto_official_update import (
    DEFAULT_CONFIG,
    EXCLUSION_AUTO,
    MAX_KEYWORD_LENGTH,
    MAX_THRESHOLD,
    MIN_THRESHOLD,
    STAGE_LABELS,
    STATUS_ERROR,
    STATUS_LABELS,
    STATUS_PUBLISH_SKIPPED,
    STATUS_PUBLISHED,
    STATUS_RUNNING,
    STATUS_SKIPPED,
    TRIGGER_LABELS,
    TRIGGER_MANUAL,
    AutoUpdateConfig,
    MissingOfficialWeek,
    auto_off_mark,
    describe_config_change,
    missing_official_message,
    next_scheduled_run,
    percent_text,
    scheduled_run_key,
    time_text,
    week_label,
)
from capa_simulation.sidebar_status import note_periodic_fragment

SETTINGS_FLASH_KEY = "auto_official_update_settings_flash"
# 설정 폼을 제출하지 않은 회차에 본 저장본 version(`write_guard.remember_seen`). 제출 회차에는
# 이것이 「편집을 시작할 때 본 version」이다.
SETTINGS_BASE_VERSION_KEY = "auto_official_update_settings_base_version"
# 설정 저장의 제 저장·충돌·거부 표지 이름(`write_guard`).
SETTINGS_SAVE_NAME = "auto_official_update_settings"
SETTINGS_SAVED_PREFIX: Final = "자동 갱신 설정을 저장했습니다"
# 바꾼 것 없는 설정 저장의 알림 — 새 버전을 만들지 않는다(설계 규칙 UI-STA-01 — 다른 공용 프로필
# 저장과 같은 꼴).
SETTINGS_UNCHANGED_MESSAGE: Final = (
    "바뀐 것이 없습니다 — 켜기·확인 시각·키워드·기준 확보율이 지금 설정 그대로라 새 버전을 만들지 "
    "않았습니다."
)
# 「지금 실행」 결과 알림과, 발행한 회차의 소요대수에 들지 않은 수요 경고(성공 알림 뒤 따로 —
# 알림창 · Alarm 에만).
# rerun 을 건너 그 자리에 한 번 그린다(`flash`).
RUN_RESULT_KEY = "auto_official_update_run_result"
RUN_WARNING_KEY = "auto_official_update_run_warning"
# 「지금 실행」 회차의 표(회차 키 끝). 회차 전에 적고 결과를 보이면 지운다 — 도는 사이 다른 칸을
# 눌러 새 실행이 서면 결과 알림을 그릴 실행이 끊기므로, 새 실행이 이 표로 실행 기록을 찾는다.
PENDING_RUN_TOKEN_KEY = "auto_official_update_pending_run_token"
# 끊긴 「지금 실행」 회차가 아직 도는 동안 기록을 다시 보는 프래그먼트와 그 간격.
RUN_POLL_FRAGMENT_KEY = "auto_official_update_run_poll"
RUN_POLL_INTERVAL: Final = timedelta(seconds=3)
# 끊긴 「지금 실행」 회차가 도는 동안의 표지 한 줄 — 끝나면 결과 알림이 뜬다(설계 규칙 UI-TXT-04 —
# 자리에는 값 · 표지만).
RUNNING_MESSAGE: Final = ":material/hourglass_top: **지금 실행** · 아직 도는 중"
# 「지금 실행」 단추 풍선 — 누르면 공식버전이 바뀔 수 있다는 것을 누르기 전에 보인다(설계 규칙
# UI-NTF-09 — 단추 풍선, UI-TXT-01 — 늘 띄워 두지 않는다).
RUN_NOW_HELP: Final = (
    "예약과 같은 회차를 지금 한 번 돕니다 — 새 코드가 있으면 등록·판정하고 공식버전으로 "
    "지정합니다. "
    "켜짐·실행 줄 허락과 상관없이 돌고 결과는 아래 실행 기록에 남습니다. 같은 날 예약 회차와는 "
    "따로 셉니다(이미 받은 코드는 다시 받지 않습니다). DB 조회와 전체 기간 계산이라 몇십 초 "
    "걸릴 수 있습니다."
)
# 끝난 「지금 실행」 회차의 상태별 알림 종류·아이콘. 표에 없는 상태는 아이콘 없는 안내다.
_RUN_RESULT_STYLES: Final[dict[str, tuple[FlashKind, str | None]]] = {
    STATUS_PUBLISHED: ("success", ":material/publish:"),
    STATUS_SKIPPED: ("info", ":material/skip_next:"),
    STATUS_PUBLISH_SKIPPED: ("warning", ":material/warning:"),
    STATUS_ERROR: ("error", ":material/error:"),
}
RUN_NOW_BUTTON_KEY = "auto_official_update_run_now"
OFF_LIST_EXPANDER_KEY = "auto_official_update_off_list_expander"
RUN_HISTORY_LIMIT: Final = 30
SETTING_HISTORY_LIMIT: Final = 20
DATETIME_FORMAT: Final = "%Y-%m-%d %H:%M"
# 회차가 이보다 오래 「진행 중」이면 멈춘 것으로 보고 경고한다(사내 조회·전체 기간 계산은 보통
# 몇 분이다).
LONG_RUN_WARNING: Final = timedelta(minutes=30)
# 배경 확인이 이 횟수만큼 건너뛰었으면 스레드가 멈춘 것으로 보고 경고한다.
STALE_TICK_FACTOR: Final = 4
EMPTY: Final = "—"
# 꺼진 예약의 공식버전에 주차가 없을 때의 표지 — 까닭은 이 줄의 풍선이다(설계 규칙 UI-TXT-04).
MISSING_WEEK_MARK: Final = ":red[주차 없음]"
# 실행 기록 「경고」 칸의 표지 — 발행한 회차의 사유 끝에 소요대수에 들지 않은 수요 경고가 이어
# 적혔다. 문장 전체는 「사유」 칸에 그대로 남는다.
UNCOUNTED_DEMAND_MARK: Final = "⚠ 소요대수 밖 수요"
# 실행 기록 표에서 짧은 값이 칸에 잘리지 않게 주는 폭(px) — 「사유」 처럼 긴 칸은 잘린 채 둔다.
RUN_WARNING_WIDTH_PX: Final = 120
RUN_RECEIVED_WIDTH_PX: Final = 124
# 잘린 채 두는 「사유」 칸의 머리 풍선 — 그 칸에 무엇이 적히는지와 잘린 글을 읽는 길(표 칸은 칸마다
# 풍선을 달 수 없어 머리에 단다).
RUN_REASON_HELP: Final = (
    "회차가 그 결과로 끝난 까닭입니다 — 지정한 공식 번호 · 주차 · 받은 코드, 건너뛰거나 지정하지 "
    "않은 까닭, 그 뒤에 이어 적힌 대조 · 경고(CUSTOM 원천 대조 · 업무 키 충돌 · 소요대수에 들지 "
    "않은 수요 · CS 빈 행 · 대당 Capa 계산 멈춤과 푸는 길). 잘린 글은 이 칸 머리의 오른쪽 끝을 "
    "끌어 넓히거나 표 오른쪽 위 도구로 크게 보고 내려받아 읽습니다."
)
SETTINGS_SOURCE: Final = "시나리오 관리 · 자동 갱신"


def render_auto_official_update(
    repository: DuckDBScenarioRepository,
    *,
    sources: AutoUpdateSources | None = None,
    clock: Clock = datetime.now,
    alert_tab: str | None = "",
) -> None:
    """탭 본문. `sources`·`clock` 은 시험이 가짜 원천·시계를 넣는 자리다(화면은 넘기지 않는다).
    `alert_tab` 은 이 탭 이름(상태 알림 `AU-01` · `AU-02` 의 「그 화면으로」 —
    `state_alerts.open_tab_name`)이고 None 이면 닫힌 탭이라 그 회차에는 알리지 않는다
    (`_report_read_failure`도 같다). 닫힌 탭은 맨 끝 설정 변경 기록만 읽지도 그리지도 않는다 — 탭을
    연 회차가 읽어 그린다. 설정 칸 **위**의 상태 값 줄(다음 실행 · 현재 공식버전)은 닫힌 탭에도
    그린다(건너뛰면 여는 회차에 늦게 붙어 설정 칸을 밀어 내린다 — AGENTS 9장 숨은 탭 규칙)."""
    try:
        settings = repository.load_auto_official_update_settings()
    except BOOTSTRAP_ERRORS as exc:
        _report_read_failure(
            "자동 갱신 설정을 읽지 못했습니다: " + bootstrap_error_message(exc),
            text="자동 갱신 설정을 읽지 못했습니다",
            alert_tab=alert_tab,
        )
        return
    _render_status(repository, settings, now=clock(), alert_tab=alert_tab)
    _render_settings_form(repository, settings)
    _render_run_now(repository, sources=sources, clock=clock)
    # 닫힌 탭은 설정 변경 기록을 읽지도 그리지도 않는다 — 탭의 맨 끝 표라 빠져도 앞 칸 자리가 같고
    # 탭을 연 회차가 읽어 그린다(숨은 탭은 입력 칸만 그리고 표는 건너뛴다 — AGENTS 9장).
    show_settings_history = alert_tab is not None
    try:
        runs = repository.list_auto_official_update_runs(limit=RUN_HISTORY_LIMIT)
        exclusions = repository.list_auto_official_update_exclusions(
            run_ids=[run.run_id for run in runs]
        )
        changes = (
            repository.list_auto_official_update_setting_changes(limit=SETTING_HISTORY_LIMIT)
            if show_settings_history
            else ()
        )
    except BOOTSTRAP_ERRORS as exc:
        _report_read_failure(
            "자동 갱신 기록을 읽지 못했습니다: " + bootstrap_error_message(exc),
            text="자동 갱신 기록을 읽지 못했습니다",
            alert_tab=alert_tab,
        )
        return
    labels = get_process_labels()
    # 실행 기록은 닫힌 탭에도 그린다 — 「off 공정 목록」 접는 상자(key)의 펼침이 탭을 다녀와도
    # 남게(그리지 않은 회차가 있으면 다시 그릴 때 접혀 선다).
    _render_run_history(runs, exclusions, labels)
    if show_settings_history:
        _render_setting_history(changes)


def _report_read_failure(message: str, *, text: str, alert_tab: str | None) -> None:
    """이 탭을 그리지 못한 자리의 데이터 Error 마크 + 사건 알림(`SC-02`). 닫힌 탭(`alert_tab`
    None)은 마크도 알림도 내지 않는다 — 다른 탭을 보는 사람에게 이 탭 오류를 띄우지 않고, 탭을 연
    회차가 다시 읽어 그 회차에 낸다(설계 규칙 UI-NTF-02). 부르는 네 자리는 모두 제 칸의 맨 끝이라
    마크가 빠져도 뒤 칸이 밀리지 않는다."""
    if alert_tab is None:
        return
    render_data_error(message, code="SC-02", tab=AUTO_UPDATE_TAB_NAME, text=text)


# ---------------------------------------------------------------------------
# 지금 상태
# ---------------------------------------------------------------------------


def _render_status(
    repository: DuckDBScenarioRepository,
    settings: AutoOfficialUpdateSettings,
    *,
    now: datetime,
    alert_tab: str | None = "",
) -> None:
    config = settings.config
    scheduler = running_scheduler()
    ticked = scheduler.status() if scheduler is not None else None
    stall = scheduler_stall_message(ticked, now) if ticked is not None else None
    missing_thread = scheduler is None and scheduler_opted_in()
    if alert_tab is not None:
        _report_scheduler(ticked, stall, missing_thread=missing_thread, tab=alert_tab)
    with st.container(border=True):
        st.markdown("#### :material/schedule: 지금 상태")
        if scheduler is not None:
            status = scheduler.status()
            if stall is None:
                # 상태 값 줄 — 멈춘 갈래(아래)와 같은 「**예약** · 값」 꼴(초록 상자 아님,
                # UI-TXT-04).
                st.markdown("**예약** · 켜짐")
            else:
                # 멈춘 것 같다 — 까닭 · 할 일은 알림(`AU-01`)에 있다. 상태 줄만 남긴다.
                st.markdown("**예약** · :orange[켜짐 · 멈춘 것 같음]")
            parts = [
                f"배경 확인 {status.tick_seconds:.0f}초마다",
                f"시작 {format(status.started_at, DATETIME_FORMAT)}",
            ]
            if status.last_tick_at is not None and status.last_outcome is not None:
                last = status.last_outcome
                # 마지막 확인의 글은 운영 진단 글이다 — 개발자 몫이면 원문, 아니면 화면 공용 꼴
                # (`admin_view.diagnostic_message` — 접속 등급).
                detail = (
                    f" — {markdown_safe_tildes(diagnostic_message(last.message))}"
                    if last.message
                    else ""
                )
                parts.append(
                    f"마지막 확인 {format(status.last_tick_at, '%Y-%m-%d %H:%M:%S')} "
                    f"{last.label}{detail}"
                )
            if status.pending_day is not None:
                parts.append(f"{status.pending_day.isoformat()} 회차를 다시 시도하는 중")
            st.caption(" · ".join(parts))
            try:
                claimed_today = repository.auto_official_update_run_key_exists(
                    scheduled_run_key(now.date())
                )
            except BOOTSTRAP_ERRORS:
                claimed_today = False
            # 다음 실행은 이 실행에 예약이 서 있을 때만 값이다 — 꺼진 실행은 위 줄이 이미 말한다
            # (설계 규칙 UI-TXT-07).
            st.markdown(
                f"**다음 실행** · {next_run_line(config, now, claimed_today=claimed_today)}"
            )
        elif missing_thread:
            # 허락했는데 스레드가 없다 — 까닭 · 할 일은 알림(`AU-02`)에 있다. 상태 줄만 남긴다.
            st.markdown(f"**예약** · :red[스레드 없음] — 실행 줄은 허락했습니다(`{ENV_VAR}=1`).")
        else:
            # 켜는 법은 풍선 · Guide 가 말한다 — 자리에는 상태 값 줄만(설계 규칙 UI-TXT-01 · 04).
            st.markdown(
                "**예약** · 이 서버에서는 꺼짐",
                help=(
                    f"실행 줄에 `{ENV_VAR}=1` 을 더해 앱을 띄워야 지정 시각에 돕니다. 「지금 "
                    "실행」은 이 서버에서도 됩니다."
                ),
            )
        try:
            baseline = current_official_baseline(repository)
        except MissingOfficialWeek as exc:
            message = bootstrap_error_message(exc)
            if str(exc) == missing_official_message():
                # 공식버전이 아예 없는 것은 못 읽은 것이 아니라 값이다 — 없다는 알림은 Capa 시나리오
                # 탭의 `SC-01` 이 낸다(설계 규칙 UI-TXT-04 · UI-NTF-08).
                st.markdown("**현재 공식버전** · 없음", help=message)
            elif config.enabled:
                # 켜져 있으면 예약 회차가 이 까닭으로 멈춘다 — 오류다.
                _report_read_failure(
                    message, text="현재 공식버전의 주차를 읽지 못했습니다", alert_tab=alert_tab
                )
            else:
                # 꺼져 있으면 켤 때 막히는 것을 미리 알리는 표지 + 풍선이다(켜거나 「지금 실행」을
                # 누르면 그때 오류로 막는다).
                st.markdown(f"**현재 공식버전** · {MISSING_WEEK_MARK}", help=message)
        except BOOTSTRAP_ERRORS as exc:
            _report_read_failure(
                "현재 공식버전을 읽지 못했습니다: " + bootstrap_error_message(exc),
                text="현재 공식버전을 읽지 못했습니다",
                alert_tab=alert_tab,
            )
        else:
            st.markdown(
                f"**현재 공식버전** · {baseline.label} · {literal_markdown(baseline.release_name)} "
                f"({baseline.week_source}에서 읽은 주차)"
            )


def _config_line(config: AutoUpdateConfig) -> str:
    switch = "켜짐" if config.enabled else "꺼짐"
    return (
        f"{switch} · 매일 {time_text(config.check_time)} · 키워드 {quoted(config.keyword)} · "
        f"기준 확보율 {percent_text(config.threshold)}"
    )


def next_run_line(
    config: AutoUpdateConfig,
    now: datetime,
    *,
    claimed_today: bool = False,
) -> str:
    """예약이 서 있는 실행의 「다음 실행」 한 줄. 오늘 예약 회차를 이미 잡았으면 오늘 남은 지정
    시각이 아니라 내일이다."""
    if not config.enabled:
        return "없음 (자동 갱신 꺼짐)"
    upcoming = next_scheduled_run(now, config.check_time)
    if claimed_today and upcoming.date() == now.date():
        upcoming += timedelta(days=1)
        return f"{format(upcoming, DATETIME_FORMAT)} (오늘 회차는 이미 돌았습니다)"
    return format(upcoming, DATETIME_FORMAT)


def _report_scheduler(
    ticked: SchedulerStatus | None, stall: str | None, *, missing_thread: bool, tab: str
) -> None:
    """예약이 멈춘 것 같음(`AU-01`) · 허락했는데 스레드가 없음(`AU-02`)의 상태 알림 — 자리에 경고
    상자를 그리지 않고 알림창 · Alarm 으로 낸다(없어도 부른다 — 해소). 「지금 상태」 칸의 켜짐 ·
    꺼짐 줄은 상태 줄이라 그대로 그린다. 멈춤 글에는 지난 분이 들어 회차마다 바뀐다 — 지문은 멈춘
    회차(마지막 확인 시각 · 갈래)로 짓는다."""
    last = ticked.last_outcome if ticked is not None else None
    alerts.state(
        "AU-01",
        scope=None,
        content=(
            None
            if stall is None or ticked is None or last is None
            else [str(ticked.last_tick_at), last.kind]
        ),
        active=stall is not None,
        text="자동 갱신 예약이 멈춘 것 같습니다 — 앱 로그를 확인하고 앱을 다시 띄우세요",
        full=stall,
        tab=tab,
    )
    alerts.state(
        "AU-02",
        scope=None,
        content=ENV_VAR if missing_thread else None,
        active=missing_thread,
        text="자동 갱신 예약 스레드가 서 있지 않습니다 — 앱 로그를 확인하고 앱을 다시 띄우세요",
        full=(
            f"실행 줄은 예약을 허락했지만({ENV_VAR}=1) 예약 스레드가 서 있지 않습니다. 앱 로그를 "
            "확인하고 앱을 다시 띄우세요."
        ),
        tab=tab,
    )


def scheduler_stall_message(status: SchedulerStatus, now: datetime) -> str | None:
    """배경 예약이 멈춘 것 같으면 그 경고 글. 아니면 None.

    - 회차가 `LONG_RUN_WARNING` 보다 오래 「진행 중」 — 사내 조회가 응답하지 않을 수 있다(시간
      제한이 없다). 그동안 「지금 실행」도 막히고 다음 날 예약도 돌지 않는다.
    - 회차 밖인데 마지막 확인이 확인 간격의 `STALE_TICK_FACTOR` 배보다 오래됐다 — 스레드가 멈췄다.
    """
    last = status.last_outcome
    if status.last_tick_at is None or last is None:
        return None
    elapsed = now - status.last_tick_at
    if last.kind == "running":
        if elapsed < LONG_RUN_WARNING:
            return None
        return (
            f"예약 회차가 {format(status.last_tick_at, DATETIME_FORMAT)}부터 "
            f"{int(elapsed.total_seconds() // 60)}분째 도는 중입니다 — DB 조회가 응답하지 "
            "않을 수 있습니다. 그동안 「지금 실행」과 다음 예약도 돌지 않습니다. 오래 이어지면 "
            "앱을 다시 띄우세요(실행 기록의 「실행 중」 줄은 다시 띄울 때 오류로 닫힙니다)."
        )
    if elapsed.total_seconds() <= status.tick_seconds * STALE_TICK_FACTOR:
        return None
    return (
        f"배경 확인이 {format(status.last_tick_at, DATETIME_FORMAT)} 뒤로 멈춰 있습니다 — 앱 "
        "로그를 확인하고 앱을 다시 띄우세요."
    )


# ---------------------------------------------------------------------------
# 설정
# ---------------------------------------------------------------------------


def _render_settings_form(
    repository: DuckDBScenarioRepository, settings: AutoOfficialUpdateSettings
) -> None:
    submitted_base = seen(SETTINGS_BASE_VERSION_KEY)
    config = settings.config
    # 설정을 바꾸는 것은 개발자만이다 — 관리자는 같은 칸을 값만 본다(설계 규칙 UI-INP-07 예외 ·
    # UI-NTF-05). 값만이면 제출 단추가 없어 폼 대신 칸 하나다.
    read_only = not viewer_can("auto_update.edit")
    submitted, changed_by = False, ""
    with st.container(border=True):
        # 공용 버전 줄은 제목 옆 한 줄이다(2026-11-08 그림 메모 g18).
        render_profile_heading(
            "#### :material/tune: 설정",
            settings,
            key="auto_official_update_settings",
            empty=f"아직 저장하지 않아 기본값({_config_line(DEFAULT_CONFIG)})을 씁니다",
        )
        with st.container() if read_only else st.form("auto_official_update_settings_form"):
            enabled = st.toggle(
                "자동 갱신 켜기",
                value=config.enabled,
                disabled=read_only,
                help=(
                    "켜 두면 매일 확인 시각에 새 코드를 받아 등록·판정하고 공식버전으로 "
                    f"지정합니다. 실행 줄에 `{ENV_VAR}=1` 이 있는 앱에서만 돕니다."
                ),
            )
            with st.container(horizontal=True, gap="small"):
                check_time = st.time_input(
                    "확인 시각",
                    value=config.check_time,
                    step=60,
                    width=160,
                    disabled=read_only,
                    help="PC 시계(OS 시각) 기준입니다. 매일 이 시각에 한 번 돕니다.",
                )
                keyword = st.text_input(
                    "시뮬레이션명 키워드",
                    value=config.keyword,
                    max_chars=MAX_KEYWORD_LENGTH,
                    width=240,
                    disabled=read_only,
                    help=(
                        "시뮬레이션명에 이 글자(대소문자 무시)와 주차(W##)가 함께 있는 코드만 "
                        "받습니다."
                    ),
                )
                threshold_percent = st.number_input(
                    "기준 확보율(%)",
                    value=round(config.threshold * 100, 4),
                    min_value=MIN_THRESHOLD * 100,
                    max_value=MAX_THRESHOLD * 100,
                    step=1.0,
                    format="%.1f",
                    width=180,
                    disabled=read_only,
                    help=(
                        "리비전 전체 기간에서 한 달이라도 원 확보율(가용 ÷ 소요)이 이 값 "
                        "**미만**인 공정을 공정 필터에서 끕니다. 같으면 남깁니다. 소요가 0 인 "
                        "달과 소요는 있는데 가용이 0 인 달(그 달 미적용 — HOME B/N 과 같음)은 "
                        "보지 않습니다."
                    ),
                )
            if not read_only:
                with st.container(horizontal=True, vertical_alignment="bottom", gap="small"):
                    submitted = st.form_submit_button(
                        "설정 저장", icon=":material/save:", type="primary"
                    )
                    changed_by = st.text_input(
                        "바꾼 사람(선택)",
                        value="",
                        width=280,
                        help="이름을 적으면 설정 변경 기록에 남습니다.",
                    )
        notice = render_flash(SETTINGS_FLASH_KEY)
        refused = take_refusal(SETTINGS_SAVE_NAME)
        if refused is not None:
            notice.error(refused)
    if not submitted:
        # 이 회차가 그린 저장본이 사용자가 본 화면이다 — 제출·충돌 회차에는 적지 않는다
        # (write_guard).
        remember_seen(SETTINGS_BASE_VERSION_KEY, settings.version)
        return
    # 표지 dict 는 저장 전에 받아 둔다 — 거부 뒤 세션 칸 접근은 둘째 누름의 회차에 끊길 수 있다.
    save_marks = own_save_marks()
    conflict_marks = profile_conflict_marks()
    messages = notice_marks()
    held = held_profile_conflict(conflict_marks, SETTINGS_SAVE_NAME)
    if held is not None:
        # 남의 저장에 거부된 누름의 둘째 누름이다 — 옛 화면의 입력이라 저장하지 않고 그 거부를 다시
        # 알린다(write_guard). 「바뀐 것이 없습니다」로도 바꾸지 않는다. 이 회차가 거부 회차의 글을
        # 이미 꺼내 그렸으면 한 번만(Proc Rename·표시순서와 같은 꼴). 본 version 은 이 회차가 그린
        # 최신 저장본으로 적는다 — 둘째 누름이 끊은 거부 뒤 회차 몫(2026-10-27 E2E).
        remember_seen(SETTINGS_BASE_VERSION_KEY, settings.version)
        if refused != held:
            notice.error(held)
        return
    if not isinstance(submitted_base, int):
        # 편집을 시작한 version 을 모른다 — 지금 version 으로 대체하면 남의 저장을 모르는 채 덮는다.
        # 다음 회차(제출 아님)가 최신을 그리며 본 version 을 적는다.
        queue_refusal(SETTINGS_SAVE_NAME, SEEN_MISSING_MESSAGE)
        st.rerun()
    expected_version = submitted_base
    try:
        updated = AutoUpdateConfig(
            enabled=bool(enabled),
            check_time=check_time,
            keyword=str(keyword),
            threshold=round(float(threshold_percent), 4) / 100,
        )
    except ValueError as exc:
        notice.error(bootstrap_error_message(exc))
        return
    if updated == config and expected_version == settings.version:
        # 방금 저장한 같은 값의 둘째 누름(새 화면이 서고 나서 닿은 느린 더블클릭)이면 알림 칸
        # (`render_flash`)이 방금 성공을 이미 다시 그렸다 — 「바뀐 것이 없습니다」 로 그 알림을
        # 덮지도 겹쳐 쓰지도 않는다(write_guard.held_notice).
        if held_notice(SETTINGS_FLASH_KEY) is None:
            notice.info(SETTINGS_UNCHANGED_MESSAGE, icon=":material/info:")
        return
    if updated.enabled and not config.enabled:
        # 켜기 전에 막는다 — 주차 없는 공식버전과는 「더 새 코드」를 견줄 수 없다.
        try:
            current_official_baseline(repository)
        except MissingOfficialWeek as exc:
            notice.error(bootstrap_error_message(exc), icon=":material/error:")
            return
        except BOOTSTRAP_ERRORS as exc:
            notice.error(bootstrap_error_message(exc))
            return
    try:
        saved = repository.replace_auto_official_update_settings(
            updated,
            expected_version=expected_version,
            changed_by=str(changed_by),
            source=SETTINGS_SOURCE,
        )
    except AutoOfficialUpdateSettingsConflict as exc:
        _settings_conflict(repository, exc, expected_version, save_marks, conflict_marks)
    except BOOTSTRAP_ERRORS as exc:
        # 검증 실패는 ValueError 이고 원문이 무엇을 할지 말한다(물결표만 막아 그대로). 본 version 은
        # 그대로 둔다.
        notice.error(bootstrap_error_message(exc))
        return
    else:
        remember_own_save(SETTINGS_SAVE_NAME, expected_version, saved.version, save_marks)
        # 바뀐 내용은 키워드를 날로 담는다 — 알림 상자(마크다운)에서 물결표가 지움선이 되지 않게.
        message = (
            f"{SETTINGS_SAVED_PREFIX} — "
            f"{markdown_safe_tildes(describe_config_change(config, updated))}"
        )
        # 빠른 두 번 누름의 둘째가 이 알림을 다시 낸다(write_guard.held_notice).
        note_notice(messages, SETTINGS_FLASH_KEY, message)
        queue_flash(SETTINGS_FLASH_KEY, message)
        st.rerun()


def _settings_conflict(
    repository: DuckDBScenarioRepository,
    exc: AutoOfficialUpdateSettingsConflict,
    expected_version: int,
    save_marks: Mapping[str, tuple[SeenToken, SeenToken]],
    conflict_marks: dict[str, tuple[str, float]],
) -> None:
    """설정 저장의 버전 충돌. 제 저장(빠른 두 번 누름의 둘째)이면 성공을, 아니면 거부를 다음
    회차에 그린다.

    충돌 예외는 지금 version 을 싣지 않아 저장본을 다시 읽어 짝을 맞춘다. 어느 쪽이든 이 회차는 본
    version 을 올리지 않고 앱을 다시 돌린다 — 다음 회차(제출 아님)가 최신을 그리며 적는다.
    """
    try:
        stored: int | None = repository.load_auto_official_update_settings().version
    except BOOTSTRAP_ERRORS:
        stored = None
    if is_own_save(SETTINGS_SAVE_NAME, expected_version, stored, save_marks):
        # 같은 단추의 빠른 두 번 누름이다 — 첫 누름이 이미 저장했다(write_guard). 첫 누름의 알림을
        # 다시 낸다(창이 지났으면 짧은 글).
        queue_flash(
            SETTINGS_FLASH_KEY, held_notice(SETTINGS_FLASH_KEY) or f"{SETTINGS_SAVED_PREFIX}."
        )
    else:
        # 충돌 글도 원문이 무엇을 할지 말한다(물결표만 막아 그대로 — 거부 알림은 마크다운으로 간다).
        message = bootstrap_error_message(exc)
        note_profile_conflict(conflict_marks, SETTINGS_SAVE_NAME, message)
        queue_refusal(SETTINGS_SAVE_NAME, message)
    st.rerun()


# ---------------------------------------------------------------------------
# 지금 실행
# ---------------------------------------------------------------------------


def _render_run_now(
    repository: DuckDBScenarioRepository,
    *,
    sources: AutoUpdateSources | None,
    clock: Clock,
) -> None:
    if not viewer_can("auto_update.edit"):
        # 「지금 실행」 은 개발자만이다 — 아래 등급에게는 칸째 서지 않는다(설계 규칙 UI-INP-07
        # 예외).
        return
    with st.container(border=True):
        clicked = st.button(
            "지금 실행",
            key=RUN_NOW_BUTTON_KEY,
            icon=":material/play_arrow:",
            type="secondary",
            help=RUN_NOW_HELP,
        )
        notice = st.container()
        with notice:
            _render_run_result(repository)
    if not clicked:
        return
    try:
        # 실행할 때도 먼저 막는다. 회차를 잡지 않으므로 기록도 남지 않는다.
        current_official_baseline(repository)
    except MissingOfficialWeek as exc:
        notice.error(bootstrap_error_message(exc), icon=":material/error:")
        return
    except BOOTSTRAP_ERRORS as exc:
        notice.error(bootstrap_error_message(exc))
        return
    token = uuid4().hex[:12]
    # 회차 **전에** 적는다. 도는 사이 다른 칸을 누르면 Streamlit 은(`runner.fastReruns`, 기본값) 이
    # 실행에 멈춤만 걸고 새 실행을 곧바로 띄운다. 회차는 이 스레드에서 끝까지 돌지만 그 뒤 첫
    # Streamlit 호출에서 멈춰 아래 결과 알림을 그리지 못한다 — 새 실행이 이 표로 기록을 찾아, 아직
    # 도는 중이면 끝날 때까지 기록을 다시 보고(`_poll_running_round`) 끝나면 결과를 대신 보인다.
    st.session_state[PENDING_RUN_TOKEN_KEY] = token
    try:
        with notice, st.spinner("자동 갱신 회차를 돌리는 중입니다..."):
            result = run_auto_official_update(
                repository,
                trigger=TRIGGER_MANUAL,
                sources=sources,
                clock=clock,
                after_publish=clear_global_securement_threshold_cache,
                manual_token=token,
            )
    except BOOTSTRAP_ERRORS as exc:
        audit_recorder.record("admin_auto_update_run", out="fail", det={"status": "error"})
        st.session_state.pop(PENDING_RUN_TOKEN_KEY, None)
        notice.error(bootstrap_error_message(exc))
        return
    st.session_state.pop(PENDING_RUN_TOKEN_KEY, None)
    run = result.run
    if run is None:
        audit_recorder.record("admin_auto_update_run", out="fail", det={"status": "not_run"})
        notice.warning(markdown_safe_tildes(result.not_run_reason or "회차를 잡지 못했습니다."))
        return
    audit_recorder.record(
        "admin_auto_update_run", det={"run_id": run.run_id, "status": str(run.status)}
    )
    _hold_run_result(run)
    st.rerun()


def _hold_run_result(run: AutoOfficialUpdateRun) -> None:
    """끝난 「지금 실행」 회차의 결과를 다음 회차 알림 자리에 맡긴다.

    발행한 회차는 사유 끝에 이어 적힌 소요대수에 들지 않은 수요 경고를 갈라 `warning` 에 따로 둔다
    — 화면 발행처럼 성공 알림 뒤 경고로 알림창 · Alarm 에만 낸다(`_render_run_result`).
    """
    reason, warning = run.reason or "", ""
    if run.status == STATUS_PUBLISHED:
        # 이 세션의 입장 화면 Summary 가 새 공식버전을 다음 회차에 곧바로 싣는다.
        forget_intro_summary_check()
        reason, warning = split_published_reason(reason)
    kind, icon = _RUN_RESULT_STYLES.get(run.status, ("info", None))
    # 사유는 회차 기록(표 칸 — 평문)과 같은 글이라 짓는 곳(`_RunLog.finish`)이 아니라 알림 칸에
    # 담는 여기서 막는다 — 저장한 시나리오 이름·원천 시뮬레이션명을 날로 담는다. 판정 · 지정 전
    # 검사가 멈춘 사유의 계산 오류 글은 예시 행을 화면 꼴 「YY.MM 공정 표시명 양산구분」 으로
    # 바꾼다(`markdown_examples` — 2026-11-11 입력 점검 검토 보드 F7 (나) 「다른 계산 멈춤 자리도
    # 함께」). 기록 표 「사유」 칸은 기록이라 예시 행이 원문이다(개발자가 아니면 BigDataQuery 실패
    # 원문 · 서버 단계 안내만 걷는다 — `_render_run_history`).
    queue_flash(
        RUN_RESULT_KEY,
        markdown_examples(_run_result_text(run, reason), get_process_labels()),
        kind=kind,
        icon=icon,
    )
    if warning:
        # 허락하면서 하는 경고는 화면 발행(`scenario_management._official_published`)과 같이 성공
        # 알림 뒤 따로 낸다 — 발행은 끝났고 그 자리에 고칠 입력이 없으니 알림창 · Alarm 에만
        # 낸다(설계 규칙 UI-NTF-03 · AMB-05 (나)).
        # 「그 화면으로」 는 지정한 리비전(리비전 2)을 고른 목록 관리 「점검」 칸이다(같은 리비전 ·
        # 전체 기간 — 검토 보드 F4 (나)).
        queue_flash(
            RUN_WARNING_KEY,
            markdown_safe_tildes(warning),
            kind="warning",
            icon=":material/warning:",
            popup_only=True,
            goto=REQUIRED_TAB_GOTO,
            target=required_check_target(run.created_scenario_id, run.filtered_revision_id),
        )


def _recover_run_result(repository: DuckDBScenarioRepository) -> bool:
    """결과 알림이 rerun 에 끊긴 「지금 실행」 회차를 표로 찾는다. 아직 도는 중이면 True.

    끝난 회차면 표를 지우고 그 결과를 알림 칸에 담는다(`_hold_run_result`) — 부르는 쪽이 같은 회차에
    그린다.
    """
    token = st.session_state.get(PENDING_RUN_TOKEN_KEY)
    if not isinstance(token, str):
        return False
    try:
        run = repository.find_manual_auto_official_update_run(token)
    except BOOTSTRAP_ERRORS:
        return False
    if run is not None and run.status == STATUS_RUNNING:
        return True
    st.session_state.pop(PENDING_RUN_TOKEN_KEY, None)
    if run is not None:
        _hold_run_result(run)
    return False


def _run_result_text(run: AutoOfficialUpdateRun, reason: str) -> str:
    label = STATUS_LABELS.get(run.status, run.status)
    return f"{TRIGGER_LABELS.get(run.trigger_kind, run.trigger_kind)} 회차 — {label}. {reason}"


def _render_run_result(repository: DuckDBScenarioRepository) -> None:
    """「지금 실행」 결과 알림 한 칸. 담아 둔 결과가 없으면 끊긴 회차를 기록에서 찾는다 — 아직 도는
    중이면 결과 대신 「도는 중」 안내를 두고 기록을 다시 본다(`_poll_running_round`). 안내를 세운
    실행은 그 표를 남겨 이 페이지의 여닫기 · 팝업 열기가 다시 보기 시계를 멈추지 않게 한다
    (`note_periodic_fragment`)."""
    if pending_flash(RUN_RESULT_KEY) is None and _recover_run_result(repository):
        _poll_running_round(repository)
        note_periodic_fragment()
        return
    render_flash(RUN_RESULT_KEY, RUN_WARNING_KEY)


@st.fragment(run_every=RUN_POLL_INTERVAL, key=RUN_POLL_FRAGMENT_KEY)
def _poll_running_round(repository: DuckDBScenarioRepository) -> None:
    """끊긴 「지금 실행」 회차가 도는 동안 안내를 두고 기록을 다시 본다. 끝나면 앱 전체를 돌린다.

    회차를 돌던 실행은 끊겨 끝난 뒤에도 다시 돌지 않으므로, 가만히 두면 「도는 중」 이 다음
    클릭까지 남았다. 앱 전체 실행의 `_recover_run_result` 가 표를 지우고 결과 알림 + 따로 띄운
    경고를 그리며, 그 실행은 이 프래그먼트를 그리지 않아 다시 보기도 멈춘다. 기록을 못 읽은 회는
    다음 간격에 다시 본다.
    """
    token = st.session_state.get(PENDING_RUN_TOKEN_KEY)
    still_running = False
    if isinstance(token, str):
        try:
            run = repository.find_manual_auto_official_update_run(token)
            still_running = run is not None and run.status == STATUS_RUNNING
        except BOOTSTRAP_ERRORS:
            still_running = True
    if still_running:
        st.caption(RUNNING_MESSAGE)
        return
    st.rerun()


# ---------------------------------------------------------------------------
# 기록
# ---------------------------------------------------------------------------


def _render_run_history(
    runs: Sequence[AutoOfficialUpdateRun],
    exclusions: Sequence[AutoOfficialUpdateExclusion],
    labels: ProcessLabels,
) -> None:
    with st.container(border=True):
        st.markdown("#### :material/history: 실행 기록")
        if not runs:
            st.caption("아직 돈 회차가 없습니다.")
            return
        st.caption(f"최근 {RUN_HISTORY_LIMIT}회차까지 · 최근 것이 위")
        history = run_history_frame(runs, exclusions, labels)
        # 회차 안의 BigDataQuery 조회 실패는 「마지막 확인」 이 아니라 사유에 남는다
        # (`_RunLog.fail` — 원문 단락 · 서버 시작 점검 단락까지). 보여 주는 자리라 「마지막
        # 확인」 과 같은 판정으로 개발자가 아니면 화면 공용 꼴로 줄인다 — 앞머리 「<단계>
        # 단계에서 멈췄습니다 — 」 와 갈래 · 할 일은 남고, 어댑터 · DB 실패 글이 아닌 사유는
        # 그대로다. 「경고」 칸은 원문 사유로 이미 갈랐고 표 내려받기도 이 글이다.
        history["사유"] = history["사유"].map(diagnostic_message)
        st.dataframe(
            history,
            hide_index=True,
            width="stretch",
            column_config={
                "경고": st.column_config.TextColumn(width=RUN_WARNING_WIDTH_PX),
                "받은 코드": st.column_config.TextColumn(width=RUN_RECEIVED_WIDTH_PX),
                "사유": st.column_config.TextColumn(help=RUN_REASON_HELP),
            },
        )
        offs = off_process_frame(runs, exclusions, labels)
        with st.expander(
            f"off 공정 목록 · {len(offs):,}건",
            icon=":material/filter_alt_off:",
            key=OFF_LIST_EXPANDER_KEY,
        ):
            if offs.empty:
                st.caption("off 한 공정이 없습니다.")
            else:
                st.dataframe(offs, hide_index=True, width="stretch")


def run_history_frame(
    runs: Sequence[AutoOfficialUpdateRun],
    exclusions: Sequence[AutoOfficialUpdateExclusion],
    labels: ProcessLabels,
) -> pd.DataFrame:
    """실행 기록 표. 한 회차 한 줄 — off 공정은 최저 확보율·그 달과 함께 한 칸에 적는다.

    발행한 회차의 사유 끝에 소요대수에 들지 않은 수요 경고가 이어 적혔으면 「결과」 바로 뒤 「경고」
    칸에 표지를 둔다 — 사유는 맨 끝 칸이라 넓은 표에서 그 경고가 잘린다. 사유는 전체 글 그대로다.
    """
    by_run: dict[str, list[AutoOfficialUpdateExclusion]] = {}
    for exclusion in exclusions:
        by_run.setdefault(exclusion.run_id, []).append(exclusion)
    rows = []
    for run in runs:
        mine = by_run.get(run.run_id, [])
        auto = [exclusion for exclusion in mine if exclusion.kind == EXCLUSION_AUTO]
        inherited = [exclusion for exclusion in mine if exclusion.kind != EXCLUSION_AUTO]
        rows.append(
            {
                "시작": format(run.started_at, DATETIME_FORMAT),
                "방식": TRIGGER_LABELS.get(run.trigger_kind, run.trigger_kind),
                "결과": _status_text(run),
                "경고": _warning_text(run),
                "받은 코드": _received_text(run),
                "등록 시나리오": run.created_scenario_name or EMPTY,
                "자동 off": _off_text(
                    run.auto_off_count,
                    [
                        f"{labels.label(exclusion.process)} "
                        f"{auto_off_mark(exclusion.min_rate, exclusion.min_month)}"
                        for exclusion in auto
                    ],
                ),
                "이어받은 수동 off": _off_text(
                    run.inherited_off_count,
                    [labels.label(exclusion.process) for exclusion in inherited],
                ),
                "지정": EMPTY
                if run.official_release_no is None
                else f"공식 v{run.official_release_no}",
                "기준": f"「{run.keyword}」 · {percent_text(run.threshold)}",
                "사유": run.reason or EMPTY,
            }
        )
    return pd.DataFrame(rows)


def off_process_frame(
    runs: Sequence[AutoOfficialUpdateRun],
    exclusions: Sequence[AutoOfficialUpdateExclusion],
    labels: ProcessLabels,
) -> pd.DataFrame:
    """회차별 off 공정 한 줄씩 — 구분(자동 / 이어받은 수동)·최저 확보율·그 달."""
    started = {run.run_id: run.started_at for run in runs}
    rows = [
        {
            "회차 시작": format(started[exclusion.run_id], DATETIME_FORMAT),
            "공정": labels.label(exclusion.process),
            "구분": "자동 off" if exclusion.kind == EXCLUSION_AUTO else "이어받은 수동 off",
            "표지": (
                auto_off_mark(exclusion.min_rate, exclusion.min_month)
                if exclusion.kind == EXCLUSION_AUTO
                else EMPTY
            ),
            "최저 확보율": (
                EMPTY if exclusion.min_rate is None else f"{exclusion.min_rate * 100:.1f}%"
            ),
            "그 달": EMPTY if exclusion.min_month is None else str(exclusion.min_month),
            "리비전 2 저장": "예" if exclusion.filtered_revision_id else "아니오",
        }
        for exclusion in exclusions
        if exclusion.run_id in started
    ]
    rows.sort(key=lambda row: str(row["회차 시작"]), reverse=True)
    return pd.DataFrame(
        rows,
        columns=["회차 시작", "공정", "구분", "표지", "최저 확보율", "그 달", "리비전 2 저장"],
    )


def _status_text(run: AutoOfficialUpdateRun) -> str:
    label = STATUS_LABELS.get(run.status, run.status)
    if run.status == STATUS_RUNNING:
        return f"{label} · {STAGE_LABELS.get(run.stage, run.stage)}"
    return label


def _warning_text(run: AutoOfficialUpdateRun) -> str:
    if run.status != STATUS_PUBLISHED:
        return EMPTY
    _, warning = split_published_reason(run.reason or "")
    return UNCOUNTED_DEMAND_MARK if warning else EMPTY


def _received_text(run: AutoOfficialUpdateRun) -> str:
    if run.simulation_code is None:
        return EMPTY
    week = EMPTY if run.simulation_week is None else week_label(run.simulation_week)
    return f"{week} {run.simulation_code}"


def _off_text(count: int | None, names: Sequence[str]) -> str:
    if count is None:
        return EMPTY
    if not names:
        return f"{count}공정"
    return f"{count}공정 · " + ", ".join(names)


def _render_setting_history(changes: Sequence[AutoOfficialUpdateSettingChange]) -> None:
    with st.container(border=True):
        st.markdown("#### :material/manage_history: 설정 변경 기록")
        if not changes:
            st.caption("아직 설정을 바꾼 적이 없습니다.")
            return
        st.dataframe(setting_history_frame(changes), hide_index=True, width="stretch")


def setting_history_frame(changes: Sequence[AutoOfficialUpdateSettingChange]) -> pd.DataFrame:
    """설정 변경 기록 표 — 언제·누가(선택)·무엇을 바꿨는지. 최근 것이 위다."""
    rows = [
        {
            "시각": format(change.changed_at, DATETIME_FORMAT),
            "바꾼 사람": change.changed_by or EMPTY,
            "바꾼 내용": change.change_text,
            "버전": f"v{change.version}",
        }
        for change in changes
    ]
    return pd.DataFrame(rows, columns=["시각", "바꾼 사람", "바꾼 내용", "버전"])


# ---------------------------------------------------------------------------
# HOME 공정 필터 표지
# ---------------------------------------------------------------------------


def load_auto_off_marks(database_path: str) -> dict[str, str]:
    """이 세션에 올라온 리비전(과 조상)에서 자동 갱신이 뺀 공정 → `자동 off(확보율 n%, YY.MM)`.

    HOME 공정 필터 팝업을 여는 회차에만 부른다. 읽지 못해도 팝업은 열려야 해서 빈 표지로 돌아간다.
    """
    scenario_id = active_persisted_scenario_id()
    revision_id = active_persisted_revision_id()
    if scenario_id is None or revision_id is None:
        return {}
    try:
        return auto_off_marks(get_scenario_repository(database_path), scenario_id, revision_id)
    except BOOTSTRAP_ERRORS:
        return {}
