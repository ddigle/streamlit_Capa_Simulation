# Purpose: 설비 시나리오 화면(탭·일정 없음·미확인·잠금·기준선·Space·상세·머리 띠)을 검증한다.

"""설비 시나리오 1단계의 화면 몫(설계 5·6장 — 세션·화면 시험).

- 시나리오 관리: 「설비 시나리오」 탭(표·복제·이름·발행·이어 쓰기 — 가용설비 현황의 탭이던 것,
  2026-10-24), 설비 화면 옛 배포 흔적 알림(`SB-19`)의 「그 화면으로」.
- 가용설비 현황: 「일정 없음 n대」, 가정 설비 시나리오의 미확인 = 공식 일정 기준(Main·RawData 일정
  확인 목록), Preference(공용 Cut-off) 잠금.
- 필요 단축 일정: 기준선 저장은 공식 발행 쌍에서만(거부 까닭 둘), 기준선 머리의 설비 시나리오 출처,
  진척 비교 머리, 카드 링크 `eq`.
- 공정 Capa 상세: HOME 칸 방문은 ◀▶ 뒤에도 공식(방문 기준 칸), 잠근 줄, 카드 `eq` 가 다르면 띠 꼬리.
- Space: 세션 설비 시나리오의 배치를 그리고(가정이면 그 시나리오 일정 호기도), FAB 전체 배치 편집은
  공식에서만(「공식으로 바꾸기」), 찍힌 역할이 바뀌면 배치 저장이 꺼지고 「배치 변경만 버리기」.
- 머리 띠: 아래 줄 끝 「설비 시나리오 · 운영 일정 · r1 · 공식 v1」(Space 도 같은 꼬리).
- 설비 시나리오 탭의 E7 도구: 리비전명(비교 후 쓰기), 「이 리비전으로 되돌리기」(확인 글·확인 체크
  뒤 새 리비전, 세션이 따라감), 「여기서 새 시나리오」(옛 리비전에서).
"""

from __future__ import annotations

import inspect
import re
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pandas as pd
import pytest
from alert_marks import (
    active_state,
    alert_notes,
    data_error_texts,
    events,
    flashed,
    infos,
    shown,
)
from streamlit.testing.v1 import AppTest
from test_equipment_scenario_repository import (
    OPERATIONS,
    _clone,
    _request,
    _seeded,
    _session,
    _set,
    _with_unit,
)

from capa_simulation.components import equipment_data_workspace as workspace
from capa_simulation.components.app_header import equipment_header_suffix
from capa_simulation.components.equipment_data_workspace import official_confirmation_master
from capa_simulation.components.equipment_scenario_management import (
    CAPA_SCENARIO_TAB,
    CLONE_BUTTON_KEY,
    CLONE_NAME_KEY,
    CONFIRM_LOCKED_HELP,
    CONTINUE_BLOCKED_LINE,
    CONTINUE_BUTTON_HELP,
    CONTINUE_BUTTON_KEY,
    EQUIPMENT_SCENARIO_TAB,
    PUBLISH_BUTTON_KEY,
    PUBLISH_NOTE_KEY,
    RENAME_BUTTON_KEY,
    RENAME_KEY,
    RESTORE_BUTTON_KEY,
    RESTORE_CONFIRM_KEY,
    RESTORE_NAME_KEY,
    RESTORE_PUBLISH_HELP,
    REVISION_KEY,
    REVISION_NAME_BUTTON_KEY,
    REVISION_NAME_KEY,
    SCENARIO_KEY,
    SCENARIO_MANAGEMENT_TABS_KEY,
    branch_value_line,
    loaded_cell,
    publish_preview,
    restore_button_help,
    restore_confirm_label,
    restore_layout_marker,
    restore_layout_sentence,
    restore_result_message,
    restore_value_line,
    scenario_rows,
)
from capa_simulation.components.equipment_scenario_status import (
    EQUIPMENT_SCENARIO_FIELD_ICON,
    EQUIPMENT_SCENARIO_FIELD_KEY,
    HOME_VISIT_LOCK_REASON,
    LOCK_REASON_MARK,
    PREFERENCE_LOCK_MESSAGE,
    baseline_equipment_refusal,
    shortening_equipment_basis,
    unscheduled_notice,
)
from capa_simulation.components.equipment_settings_dialog import SETTINGS_BUTTON_KEY
from capa_simulation.components.literal_markdown import literal_markdown
from capa_simulation.components.scenario_list_state import DRAFT_KEY
from capa_simulation.components.scenario_management import MODE_KEY
from capa_simulation.components.scenario_status import SCENARIO_DIALOG_KEY, SCENARIO_FIELD_KEY
from capa_simulation.components.state_alerts import tab_name
from capa_simulation.components.tab_state import remembered_tab_key
from capa_simulation.equipment_scenario_activation import SELECTION_KEY, EquipmentSession
from capa_simulation.navigation import (
    AVAILABLE_EQUIPMENT_STATUS,
    PROCESS_CAPA_DETAIL,
    SCENARIO_MANAGEMENT,
    SPACE_STATUS,
)
from capa_simulation.page_tabs_state import PAGE_TABS_OPEN_KEY, tab_label
from capa_simulation.persistence.equipment_cache import (
    clear_equipment_repository,
    clear_equipment_scenario_cache,
)
from capa_simulation.persistence.equipment_repository import (
    DuckDBEquipmentRepository,
    EquipmentRelease,
    EquipmentScenarioCatalog,
    EquipmentScenarioSummary,
    EquipmentScheduleRevisionSummary,
    EquipmentSnapshot,
    ScheduleRestoreResult,
)
from capa_simulation.process_detail_state import (
    EQUIPMENT_BASIS_OFFICIAL,
    EQUIPMENT_PARAM,
    PROCESS_DETAIL_EQUIPMENT_BASIS_KEY,
    PROCESS_DETAIL_REQUEST_KEY,
    ProcessDetailRequest,
    equipment_band_tail,
    shortening_card_query_params,
)
from capa_simulation.services.equipment_scenario import ScheduleRestorePreview
from capa_simulation.services.scenario_list_edits import NameEdit
from capa_simulation.services.schedule_confirmation import (
    CONFIRMATION_KIND_COLUMN,
    STAGE_COLUMN,
    UNCONFIRMED,
    schedule_confirmation_issues,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
APP_PATH = PROJECT_ROOT / "app.py"
TODAY = date(2026, 10, 24)


@pytest.fixture(autouse=True)
def _fresh_caches() -> Any:
    clear_equipment_repository()
    yield
    clear_equipment_repository()


# ── 판정이 고르는 글 ─────────────────────────────────────────────────────────────────


def _catalog(*, latest: str = "s14", latest_no: int = 14) -> EquipmentScenarioCatalog:
    return EquipmentScenarioCatalog(
        scenarios=(
            EquipmentScenarioSummary(
                "operations",
                "운영 일정",
                "ACTIVE",
                list_order=1,
                latest_schedule_revision_id=latest,
                latest_revision_no=latest_no,
                revision_count=latest_no,
            ),
            EquipmentScenarioSummary(
                "setup",
                "셋업 실무",
                "ACTIVE",
                latest_schedule_revision_id="b4",
                latest_revision_no=4,
                revision_count=4,
            ),
        ),
        latest_release=EquipmentRelease(3, "operations", "s12", datetime(2026, 10, 24)),
    )


def test_baseline_saving_is_refused_off_the_official_pair_with_two_reasons() -> None:
    """기준선은 공식 발행 쌍에서만 저장한다(E5). 가정 설비 시나리오와 공식 시나리오의 발행하지
    않은 리비전을 다른 까닭으로 알린다."""
    catalog = _catalog()
    official = EquipmentSession(catalog, catalog.scenarios[0], "s12")
    assert baseline_equipment_refusal(official) is None
    assert baseline_equipment_refusal(None) is None

    assumption = EquipmentSession(catalog, catalog.scenarios[1], "b4")
    refusal = baseline_equipment_refusal(assumption)
    assert refusal is not None and refusal.startswith("가정 설비 시나리오(「셋업 실무」 r4)")
    assert "공식 v3" in refusal

    unpublished = EquipmentSession(catalog, catalog.scenarios[0], "s14")
    refusal = baseline_equipment_refusal(unpublished)
    assert refusal is not None and refusal.startswith("발행하지 않은 리비전(「운영 일정」 r14")
    assert "공식은 공식 v3" in refusal


def test_the_baseline_refusal_keeps_the_scenario_name_as_written() -> None:
    """거절 글은 「기준선 저장」 팝오버의 `st.info`·토스트(마크다운)로 그린다 — 「셋업~실무~A」 의
    물결표 짝이 지움선이 되지 않게 이름을 막는다(E2E 2026-10-26). 두 갈래 모두다."""
    name = "셋업~실무~A"
    catalog = EquipmentScenarioCatalog(
        scenarios=(
            EquipmentScenarioSummary(
                "operations",
                name,
                "ACTIVE",
                list_order=1,
                latest_schedule_revision_id="s14",
                latest_revision_no=14,
                revision_count=14,
            ),
            EquipmentScenarioSummary(
                "setup",
                name,
                "ACTIVE",
                latest_schedule_revision_id="b4",
                latest_revision_no=4,
                revision_count=4,
            ),
        ),
        latest_release=EquipmentRelease(3, "operations", "s12", datetime(2026, 10, 24)),
    )
    for session in (
        EquipmentSession(catalog, catalog.scenarios[1], "b4"),
        EquipmentSession(catalog, catalog.scenarios[0], "s14"),
    ):
        refusal = baseline_equipment_refusal(session)
        assert refusal is not None
        assert f"「{literal_markdown(name)}」" in refusal
        assert not re.search(r"(?<!\\)~", refusal)


def test_the_shortening_basis_carries_the_label_and_the_compare_note() -> None:
    catalog = _catalog()
    official = shortening_equipment_basis(EquipmentSession(catalog, catalog.scenarios[0], "s12"))
    assert official.label == "공식 v3" and official.compare_note is None
    assert official.release_no == 3 and official.scenario_name == "운영 일정"

    assumption = shortening_equipment_basis(EquipmentSession(catalog, catalog.scenarios[1], "b4"))
    assert assumption.label == "셋업 실무 r4" and assumption.release_no is None
    assert assumption.compare_note is not None
    assert assumption.compare_note.startswith("지금 = 셋업 실무 r4 · 기준선 = 공식")


def test_the_compare_note_blocks_the_scenario_name_but_the_link_label_stays_raw() -> None:
    """진척 비교 머리 캡션(마크다운)에만 가는 글이라 거기서 막는다 — 카드 링크 `eq` 는 날
    이름이다."""
    catalog = _catalog()
    renamed = replace(catalog.scenarios[1], scenario_name="셋업~가정~X")
    catalog = replace(catalog, scenarios=(catalog.scenarios[0], renamed))

    basis = shortening_equipment_basis(EquipmentSession(catalog, renamed, "b4"))

    assert basis.label == "셋업~가정~X r4"
    assert basis.compare_note is not None
    assert basis.compare_note.startswith("지금 = 셋업\\~가정\\~X r4 · 기준선 = 공식")


def test_the_unscheduled_notice_says_how_many_and_what_to_do() -> None:
    assert unscheduled_notice(0) is None
    line = unscheduled_notice(2)
    assert line is not None and line.startswith("이 설비 시나리오에 일정이 없는 호기 2대")
    assert "일정 칸이나 시나리오 메모" in line
    official = unscheduled_notice(1, official=True)
    assert official is not None and official.startswith("공식 일정 없음 1대")


def test_the_header_suffix_follows_the_badge_order() -> None:
    """차례는 사이드바 배지와 같다 — 미저장 → 공식 vN → 낡음 → 가정 배치 → 저장된 리비전(설계 8-2).
    Space 의 「(고정)」 꼬리는 걷었다(S3 — Space 도 세션 설비 시나리오를 그린다)."""
    label = {
        "scenario_name": "운영 일정",
        "revision_no": 12,
        "latest_revision_no": 14,
        "release_no": 3,
        "official_pair": True,
        "stale": True,
        "layout_differs": True,
    }
    assert equipment_header_suffix(label) == "설비 시나리오 · 운영 일정 · r12 · 공식 v3"
    # 미저장이면서 낡았으면 배지처럼 둘을 함께 적는다 — 미저장이 낡음을 가리지 않는다.
    assert equipment_header_suffix(label, unsaved=True) == (
        "설비 시나리오 · 운영 일정 · r12 · 미저장 변경 · 최신 r14 있음"
    )
    assert equipment_header_suffix({**label, "stale": False}, unsaved=True) == (
        "설비 시나리오 · 운영 일정 · r12 · 미저장 변경"
    )
    stale = {**label, "official_pair": False}
    assert equipment_header_suffix(stale) == "설비 시나리오 · 운영 일정 · r12 · 최신 r14 있음"
    layout = {**stale, "stale": False}
    assert equipment_header_suffix(layout) == "설비 시나리오 · 운영 일정 · r12 · 가정 배치"
    saved = {**layout, "layout_differs": False}
    assert equipment_header_suffix(saved) == "설비 시나리오 · 운영 일정 · r12 · 저장된 리비전"
    assert equipment_header_suffix({"scenario_name": None}) is None
    assert equipment_header_suffix(None) is None


def test_the_card_link_carries_eq_and_the_band_tail_only_when_it_differs() -> None:
    params = shortening_card_query_params(
        process="P",
        month=202601,
        target=1.1,
        start_month=202601,
        end_month=202612,
        shortened=1,
        new=0,
        theme=None,
        equipment="셋업 실무 r4",
    )
    assert params[EQUIPMENT_PARAM] == "셋업 실무 r4"
    without = shortening_card_query_params(
        process="P",
        month=None,
        target=1.1,
        start_month=202601,
        end_month=202612,
        shortened=1,
        new=0,
        theme=None,
    )
    assert EQUIPMENT_PARAM not in without
    assert equipment_band_tail("셋업 실무 r4", "공식 v3") == (
        "카드는 「셋업 실무 r4」 기준 — 이 화면은 공식 v3"
    )
    assert equipment_band_tail("공식 v3", "공식 v3") is None
    assert equipment_band_tail(None, "공식 v3") is None
    # 캡션(마크다운)으로 간다 — 주소 인자 `eq` 는 누구나 링크로 적어 보내고, 이 화면 쪽은 사람이
    # 지은 이름이다. 물결표는 지움선이, `![x](주소)` 는 보는 사람마다 그 주소를 부르는 이미지가
    # 된다.
    assert equipment_band_tail("E2E~가정~X r9", "B~안 r2") == (
        "카드는 「E2E\\~가정\\~X r9」 기준 — 이 화면은 B\\~안 r2"
    )
    image = equipment_band_tail("![x](http://127.0.0.1:9/probe.png) r9", "공식 v3")
    assert image is not None and "![x](" not in image and "\\!\\[x\\]\\(" in image
    # 견줌은 막기 전의 글로 한다 — 같은 이름이면 띠 끝이 없다.
    assert equipment_band_tail("B~안 r2", "B~안 r2") is None


def test_the_publish_preview_puts_the_current_and_the_new_official_side_by_side() -> None:
    catalog = _catalog()
    session = EquipmentSession(catalog, catalog.scenarios[0], "s12")
    revision = EquipmentScheduleRevisionSummary("b3", "setup", 3, "save", datetime(2026, 10, 24))

    lines = publish_preview(session, catalog.scenarios[1], revision)

    assert lines == ["지금 공식 v3 · 「운영 일정」 → 새 공식 v4 · 「셋업 실무」 r3 · 최신 아님(r4)"]


# ── 미확인 = 공식 일정 기준 ───────────────────────────────────────────────────────────


def _diverged(tmp_path: Path) -> tuple[DuckDBEquipmentRepository, str]:
    """공식(운영 일정)은 EQ-01 만 Qual 이 지났고, 가정(셋업 실무)은 EQ-02 만 Qual 이 지났다."""
    repository = _seeded(tmp_path)
    clone = _clone(repository)
    mine = _session(repository, clone.equipment_scenario_id)
    repository.save_equipment(
        _request(
            mine,
            clone.equipment_scenario_id,
            equipment=_set(mine.equipment, "EQ-01", "Qual일정", "2027-01-01"),
        )
    )
    official = _session(repository)
    repository.save_equipment(
        _request(official, equipment=_set(official.equipment, "EQ-02", "Qual일정", "2027-01-01"))
    )
    return repository, clone.equipment_scenario_id


def _qual_unconfirmed(master: pd.DataFrame) -> set[str]:
    issues = schedule_confirmation_issues(master, today=TODAY)
    picked = issues.loc[issues[CONFIRMATION_KIND_COLUMN].eq(UNCONFIRMED)]
    return set(picked.loc[picked[STAGE_COLUMN].eq("Qual"), "설비명"].astype(str))


def test_an_assumption_sees_unconfirmed_by_the_official_schedule(tmp_path: Path) -> None:
    """공식에서만 지난 호기(EQ-01)는 보이고 가정에서만 지난 호기(EQ-02)는 안 보인다. 공통
    칸(편집본)은 그대로 — 실적·상태를 고치면 빠진다."""
    repository, setup = _diverged(tmp_path)
    mine = _session(repository, setup)
    official = repository.load_official_snapshot()
    assert official is not None

    assert _qual_unconfirmed(mine.equipment) == {"EQ-02"}
    assert _qual_unconfirmed(official_confirmation_master(mine.equipment, official)) == {"EQ-01"}
    done = _set(mine.equipment, "EQ-01", "Qual실적", "2026-08-09")
    done = _set(done, "EQ-01", "Qual상태", "완료")
    assert _qual_unconfirmed(official_confirmation_master(done, official)) == set()


def test_the_confirmation_memo_keys_on_the_official_token_and_buffer_generation() -> None:
    """설비 마스터 탭의 일정 확인 마스터 메모(`_confirmation_master`)는 공식 토큰 · 편집본 세대로만
    키를 잡는다 — 옛 폼이 넘기던 붙여넣기 미리보기 후보 칸(`preview`)은 개편 D 리뷰 rs-d 로 걷었다
    (부르는 곳은 탭 하나이고 늘 없음을 넘겼다)."""
    parameters = inspect.signature(workspace._confirmation_master).parameters

    assert list(parameters) == ["master", "official"]
    assert "preview" not in inspect.getsource(workspace._confirmation_master)


# ── app.py 와 함께 ─────────────────────────────────────────────────────────────────────


@pytest.fixture
def _shell(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AppTest:
    """빈 시나리오 DB(내장 시드) + 래퍼로 한 번 저장한 설비 DB 를 보는 `app.py`."""
    import capa_simulation.components.horizontal_scrollbar as horizontal_scrollbar
    import capa_simulation.components.intro_overlay as intro_overlay
    import capa_simulation.components.intro_summary as intro_summary
    import capa_simulation.settings as settings

    monkeypatch.setattr(settings, "DUCKDB_PATH", tmp_path / "scenario.duckdb")
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", tmp_path / "equipment.duckdb")
    monkeypatch.setattr(horizontal_scrollbar, "render_horizontal_scrollbar", lambda *a, **k: None)
    monkeypatch.setattr(intro_overlay, "render_intro_overlay", lambda: None)
    monkeypatch.setattr(intro_summary, "_SUMMARY", lambda **kwargs: None)
    _seeded(tmp_path)
    return AppTest.from_file(str(APP_PATH), default_timeout=300)


def _repository(tmp_path: Path) -> DuckDBEquipmentRepository:
    return DuckDBEquipmentRepository(tmp_path / "equipment.duckdb")


def _ok(app: AppTest) -> AppTest:
    assert not app.exception, [item.message for item in app.exception]
    return app


def _select(app: AppTest, scenario_id: str, schedule_revision_id: str | None) -> None:
    app.session_state[SELECTION_KEY] = {
        "scenario_id": scenario_id,
        "schedule_revision_id": schedule_revision_id,
    }


def _texts(app: AppTest) -> list[str]:
    """그린 글 + 알림 칸 글(조건이 있는 상태 알림 · 사건 알림의 전문 — 2026-11-03 D2 · D3 부터
    자리에 그리지 않는다)."""
    drawn = [
        str(item.value)
        for kind in ("caption", "info", "warning", "success", "error", "markdown")
        for item in shown(app, kind)
    ]
    alerted = [
        str(note.get("full", ""))
        for note in alert_notes(app)
        if "flash" not in note and (note.get("kind") == "event" or note.get("active"))
    ]
    return drawn + alerted


def _loaded(app: AppTest) -> tuple[str, str, str]:
    """시나리오 관리 「설비 시나리오」 탭 시나리오 표에서 이 세션이 든 줄 — (설비 시나리오, 상태,
    올라와 있음). 이 화면에는 사이드바 줄도 탭 머리 줄도 없고 그 칸이 세션의 리비전을 말한다."""
    frame = next(item.value for item in app.dataframe if "올라와 있음" in item.value.columns)
    rows = frame.loc[frame["올라와 있음"].astype(str).str.len() > 0].to_dict("records")
    assert len(rows) == 1, rows
    return (str(rows[0]["설비 시나리오"]), str(rows[0]["상태"]), str(rows[0]["올라와 있음"]))


def _equipment_section(app: AppTest) -> AppTest:
    """시나리오 관리 「설비 시나리오」 탭을 연다."""
    app.switch_page(SCENARIO_MANAGEMENT.path)
    app.session_state[SCENARIO_MANAGEMENT_TABS_KEY] = EQUIPMENT_SCENARIO_TAB
    return _ok(app.run())


def _field(app: AppTest) -> Any:
    return next(
        (button for button in app.sidebar.button if button.key == EQUIPMENT_SCENARIO_FIELD_KEY),
        None,
    )


def _lock_marks(app: AppTest) -> list[str]:
    """사이드바 설비 시나리오 줄 아래 잠금 표지(`LOCK_REASON_MARK`)들의 풍선."""
    return [
        str(item.help) for item in app.sidebar.caption if str(item.value).endswith(LOCK_REASON_MARK)
    ]


def _header_bodies(app: AppTest) -> list[str]:
    return [
        str(element.proto.body)
        for element in app.get("html")
        if '[data-testid="stHeader"]::after' in element.proto.body
    ]


def test_the_header_ends_with_the_equipment_scenario_in_the_same_run(_shell: AppTest) -> None:
    """설비 화면 첫 회차부터 머리 띠 아래 줄 끝에 설비 시나리오가 선다(한 회차 늦지 않음). Space 도
    같은 꼬리다(S3 — 「(고정)」 을 걷었다)."""
    app = _ok(_shell.run())
    assert not any("설비 시나리오 ·" in body for body in _header_bodies(app))

    _ok(app.switch_page(AVAILABLE_EQUIPMENT_STATUS.path).run())
    assert "설비 시나리오 · 운영 일정 · r1 · 공식 v1" in _header_bodies(app)[-1]
    # 다음 회차는 `app.py` 가 먼저 그 글로 그리고, 페이지가 같은 글로 한 번 더 보낸다(이벤트 칸
    # 자리가 회차마다 같다).
    _ok(app.run())
    bodies = _header_bodies(app)
    assert len(bodies) == 2
    assert all("설비 시나리오 · 운영 일정 · r1 · 공식 v1" in body for body in bodies)

    _ok(app.switch_page(SPACE_STATUS.path).run())
    assert "설비 시나리오 · 운영 일정 · r1 · 공식 v1" in _header_bodies(app)[-1]
    assert "(고정)" not in _header_bodies(app)[-1]


def test_on_narrow_windows_the_equipment_tail_comes_first_in_the_bottom_line() -> None:
    """꼬리를 줄 끝에 두면 사이드바를 연 1280px 미만 창에서 말줄임이 꼬리를 통째로 지운다(900px 자리
    355px · 필요 526px — 2026-10-24 E2E). 1280px 미만에서는 아래 줄을 꼬리 먼저로 바꿔 적는다.
    꼬리가 없는 화면에는 그 규칙이 없다."""
    from capa_simulation.components.app_header import _header_css

    tail = "설비 시나리오 · 셋업 실무 · r4 · 저장된 리비전"
    css = _header_css("위", f"DEMO · 적용 26.01–26.12 · {tail}", narrow_bottom=f"{tail} · DEMO")

    wide, narrow = css.split("@media (max-width: 1279.98px)")
    assert f'content: "DEMO · 적용 26.01–26.12 · {tail}"' in wide
    assert f'content: "{tail} · DEMO"' in narrow
    assert "@media (max-width: 1279.98px)" not in _header_css("위", "DEMO")


def test_the_scenario_section_clones_publishes_and_the_session_stays_pinned(
    _shell: AppTest, tmp_path: Path
) -> None:
    app = _equipment_section(_ok(_shell.run()))
    assert _loaded(app) == ("운영 일정", "공식 v1 · r1", "● r1")
    # 탭 머리에 「이 세션: …」 줄을 거듭 세우지 않는다 — 시나리오 표 칸이 같은 값을 보인다.
    assert not any(str(item.value).startswith("**이 세션:") for item in app.markdown)
    assert any(
        "설비 시나리오" in frame.value.columns
        and frame.value["설비 시나리오"].tolist() == ["운영 일정"]
        for frame in app.dataframe
    )

    app.text_input(key=CLONE_NAME_KEY).input("셋업 실무")
    app.button(key=CLONE_BUTTON_KEY).click()
    _ok(app.run())
    repository = _repository(tmp_path)
    names = [item.scenario_name for item in repository.list_equipment_scenarios()]
    assert names == ["운영 일정", "셋업 실무"]
    assert any("「셋업 실무」 r1을 만들었습니다" in text for text in _texts(app))

    # 셋업 실무 r1 을 공식으로 발행 — 세션은 고른 그대로(운영 일정 r1)이고 배지만 바뀐다.
    setup = next(
        item for item in repository.list_equipment_scenarios() if item.scenario_name == "셋업 실무"
    )
    app.selectbox(key=SCENARIO_KEY).set_value(setup.equipment_scenario_id)
    _ok(app.run())
    app.button(key=PUBLISH_BUTTON_KEY).click()
    _ok(app.run())
    release = repository.latest_equipment_release()
    assert release is not None and release.release_no == 2
    assert release.equipment_scenario_id == setup.equipment_scenario_id
    assert _loaded(app) == ("운영 일정", "활성", "● r1")
    # 이 화면에는 사이드바 설비 시나리오 줄이 서지 않는다(D4).
    assert _field(app) is None


def test_scenario_management_opens_on_capa_and_the_equipment_tab_draws_only_when_open(
    _shell: AppTest,
) -> None:
    """시나리오 관리 탭 넷 — 처음은 Capa 시나리오이고, 설비 시나리오 탭 본문은 그 탭이 열린 회차에만
    선다(옛 「관리할 시나리오」 전환은 없다)."""
    app = _ok(_shell.run())
    _ok(app.switch_page(SCENARIO_MANAGEMENT.path).run())
    assert [tab.label for tab in app.main.tabs] == [
        CAPA_SCENARIO_TAB,
        EQUIPMENT_SCENARIO_TAB,
        ":material/cloud_download: DB 등록",
        ":material/autorenew: 자동 갱신",
    ]
    assert EQUIPMENT_SCENARIO_TAB.startswith(EQUIPMENT_SCENARIO_FIELD_ICON)
    assert "관리할 시나리오" not in {item.label for item in app.segmented_control}
    assert app.segmented_control(key=MODE_KEY).value == "목록 관리"
    assert not any("설비 시나리오" in frame.value.columns for frame in app.dataframe)

    _equipment_section(app)
    assert any("설비 시나리오" in frame.value.columns for frame in app.dataframe)
    assert _loaded(app) == ("운영 일정", "공식 v1 · r1", "● r1")
    # Capa 시나리오 탭은 숨은 채 그대로 그린다 — 폼 입력이 탭을 오가도 남는다.
    assert app.segmented_control(key=MODE_KEY).value == "목록 관리"

    # 다른 탭으로 옮기면 설비 본문은 다시 서지 않는다.
    app.session_state[SCENARIO_MANAGEMENT_TABS_KEY] = ":material/autorenew: 자동 갱신"
    _ok(app.run())
    assert not any("설비 시나리오" in frame.value.columns for frame in app.dataframe)


def test_the_tabs_outside_the_equipment_tab_never_connect_to_the_equipment_db(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """설비 DB 를 여는 것은 「설비 시나리오」 탭이 열린 회차뿐이다(AGENTS 5장 9) — 다른 세 탭을 보는
    회차에는 연결을 하나도 만들지 않는다. 탭 넷을 다 그려도 설비 본문은 `tab.open` 으로 건너뛴다."""
    import duckdb

    import capa_simulation.components.horizontal_scrollbar as horizontal_scrollbar
    import capa_simulation.components.intro_overlay as intro_overlay
    import capa_simulation.components.intro_summary as intro_summary
    import capa_simulation.settings as settings

    equipment_db = str((tmp_path / "equipment.duckdb").resolve())
    monkeypatch.setattr(settings, "DUCKDB_PATH", tmp_path / "scenario.duckdb")
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", Path(equipment_db))
    monkeypatch.setattr(horizontal_scrollbar, "render_horizontal_scrollbar", lambda *a, **k: None)
    monkeypatch.setattr(intro_overlay, "render_intro_overlay", lambda: None)
    monkeypatch.setattr(intro_summary, "_SUMMARY", lambda **kwargs: None)
    opened: list[str] = []
    real_connect = duckdb.connect

    def counted(*args: Any, **kwargs: Any) -> Any:
        opened.append(str(Path(str(args[0])).resolve()))
        return real_connect(*args, **kwargs)

    monkeypatch.setattr(duckdb, "connect", counted)
    app = _ok(AppTest.from_file(str(APP_PATH), default_timeout=300).run())
    for label in (
        CAPA_SCENARIO_TAB,
        ":material/cloud_download: DB 등록",
        ":material/autorenew: 자동 갱신",
    ):
        opened.clear()
        app.switch_page(SCENARIO_MANAGEMENT.path)
        app.session_state[SCENARIO_MANAGEMENT_TABS_KEY] = label
        _ok(app.run())
        _ok(app.run())
        assert equipment_db not in opened, label

    opened.clear()
    _equipment_section(app)
    assert equipment_db in opened
    assert any("설비 시나리오" in frame.value.columns for frame in app.dataframe)


def test_an_equipment_db_error_stays_inside_the_equipment_section(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """설비 DB 를 읽지 못해도 Capa 시나리오 탭은 그대로 서고, 설비 시나리오 탭만 까닭을 알린다(설비
    DB 는 그 탭 안에서만 연다)."""
    import capa_simulation.components.horizontal_scrollbar as horizontal_scrollbar
    import capa_simulation.components.intro_overlay as intro_overlay
    import capa_simulation.components.intro_summary as intro_summary
    import capa_simulation.settings as settings

    broken = tmp_path / "not_a_database"
    broken.mkdir()
    monkeypatch.setattr(settings, "DUCKDB_PATH", tmp_path / "scenario.duckdb")
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", broken)
    monkeypatch.setattr(horizontal_scrollbar, "render_horizontal_scrollbar", lambda *a, **k: None)
    monkeypatch.setattr(intro_overlay, "render_intro_overlay", lambda: None)
    monkeypatch.setattr(intro_summary, "_SUMMARY", lambda **kwargs: None)
    app = _ok(AppTest.from_file(str(APP_PATH), default_timeout=300).run())
    _ok(app.switch_page(SCENARIO_MANAGEMENT.path).run())
    assert app.segmented_control(key=MODE_KEY).value == "목록 관리"
    assert not any("설비 시나리오를 준비하지 못했습니다" in text for text in data_error_texts(app))

    _equipment_section(app)
    assert any("설비 시나리오를 준비하지 못했습니다" in text for text in data_error_texts(app))
    # 탭 묶음과 Capa 시나리오 탭의 작업 전환은 그대로다.
    assert app.segmented_control(key=MODE_KEY).value == "목록 관리"
    assert len(app.main.tabs) == 4


def test_a_session_move_notice_rises_when_the_equipment_tab_opens(
    _shell: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """세션을 다른 리비전으로 옮겼다는 알림(미저장 설비 편집을 버렸다는 말)은 사건 알림(`SB-14` —
    알림창 · Alarm)이고 자리에는 그리지 않는다. 설비 세션은 그 탭이 열린 회차에만 풀므로 다른 탭을
    보는 회차에는 옮기지도 알리지도 않는다."""
    from capa_simulation.components import equipment_scenario_management as section
    from capa_simulation.equipment_scenario_activation import resolve_equipment_session

    notice = (
        "「운영 일정」 r1 을 지금 공통 대장과 합칠 수 없어 「운영 일정」 r2 로 열었습니다 — "
        "저장하지 않은 설비 편집은 버렸습니다."
    )
    monkeypatch.setattr(
        section,
        "resolve_equipment_session",
        lambda path: replace(resolve_equipment_session(path), notice=notice),
    )
    app = _ok(_shell.run())
    app.switch_page(SCENARIO_MANAGEMENT.path)
    app.session_state[SCENARIO_MANAGEMENT_TABS_KEY] = ":material/cloud_download: DB 등록"
    _ok(app.run())
    assert not [item for item in app.main.warning if "합칠 수 없어" in str(item.value)]
    assert not events(app, "SB-14")

    app.session_state[SCENARIO_MANAGEMENT_TABS_KEY] = EQUIPMENT_SCENARIO_TAB
    _ok(app.run())
    assert not [item for item in app.main.warning if "합칠 수 없어" in str(item.value)]
    assert [note["full"] for note in events(app, "SB-14")] == [notice]


def test_moving_between_the_tabs_keeps_unsaved_list_edits(_shell: AppTest) -> None:
    """탭을 오가도 목록 표에서 고치고 저장하지 않은 이름은 남는다 — 위젯이 아니라 행 id 초안이라
    돌아오면 그대로이고 화면 탭 줄의 점도 남는다(다음 「변경 저장」 에 실린다). Guide 도 그렇게
    적는다 — 사라지는 것은 설비 시나리오 탭 입력 칸에 적던 글뿐이다."""
    app = _ok(_shell.run())
    _ok(app.switch_page(SCENARIO_MANAGEMENT.path).run())
    row = str(app.session_state[DRAFT_KEY].opened)
    app.session_state[DRAFT_KEY] = replace(
        app.session_state[DRAFT_KEY], scenarios={row: NameEdit("보던 이름", "PROBE-이름")}
    )
    _ok(app.run())
    app.session_state[SCENARIO_MANAGEMENT_TABS_KEY] = EQUIPMENT_SCENARIO_TAB
    _ok(app.run())
    app.session_state[SCENARIO_MANAGEMENT_TABS_KEY] = CAPA_SCENARIO_TAB
    _ok(app.run())
    assert app.session_state[DRAFT_KEY].scenarios == {row: NameEdit("보던 이름", "PROBE-이름")}

    guide_path = PROJECT_ROOT / "src" / "capa_simulation" / "guides" / "scenario_management.md"
    guide = " ".join(guide_path.read_text(encoding="utf-8").split())
    assert "저장하지 않은 표 편집은 사라집니다" not in guide
    assert "표에서 고치고 저장하지 않은 이름·순서는 남아" in guide


def test_the_loaded_cell_names_the_sessions_revision() -> None:
    """시나리오 표 「올라와 있음」 칸 — 이 세션이 든 줄에 「● rN」. 이름 · 공식 · 최신은 같은 줄의
    다른 칸이 보이므로 거듭 적지 않는다(설계 규칙 UI-TXT-07). 리비전 번호를 모르면 표지만이다."""
    catalog = _catalog()
    official = EquipmentSession(
        catalog=catalog, scenario=catalog.scenarios[0], schedule_revision_id="s12"
    )
    assert loaded_cell(official) == "●"
    latest = EquipmentSession(
        catalog=catalog, scenario=catalog.scenarios[1], schedule_revision_id="b4"
    )
    assert loaded_cell(latest) == "● r4"
    rows = scenario_rows(latest)
    assert rows["올라와 있음"].tolist() == ["", "● r4"]
    # 세션 리비전이 그 시나리오 최신이 아니면 같은 칸이 그 말을 한다 — 「최신」 칸과 견주지 않아도
    # 읽힌다(옛 탭 머리 줄의 「최신 rN 있음」 몫).
    stale = EquipmentSession(
        catalog=catalog,
        scenario=catalog.scenarios[0],
        schedule_revision_id="s12",
        snapshot=cast(
            EquipmentSnapshot,
            SimpleNamespace(
                schedule=SimpleNamespace(
                    schedule_revision_id="s12", content_id="s12", manual_hash=None, revision_no=12
                )
            ),
        ),
    )
    assert stale.stale and loaded_cell(stale) == "● r12 · 최신 아님"


def test_settings_cutoff_is_read_only_on_an_assumption_and_open_on_the_official(
    _shell: AppTest, tmp_path: Path
) -> None:
    """「설정」 팝업의 공용 Cut-off — 가정 설비 시나리오면 읽기 전용(E3, 개편 전 `Preference`
    탭)."""
    clone = _clone(_repository(tmp_path))
    app = _ok(_shell.run())
    _ok(app.switch_page(AVAILABLE_EQUIPMENT_STATUS.path).run())
    _ok(app.button(key=SETTINGS_BUTTON_KEY).click().run())
    assert not any(item.proto.help == PREFERENCE_LOCK_MESSAGE for item in app.caption)
    assert any(button.label == "Cut-off 저장" for button in app.button)

    _select(app, clone.equipment_scenario_id, clone.latest_schedule_revision_id)
    _ok(app.run())
    # 자리에는 표지 한 마디, 까닭은 그 풍선이다(검수표 11/02 equip-44 와 같은 꼴).
    assert any(item.proto.help == PREFERENCE_LOCK_MESSAGE for item in app.caption)
    assert not any(item.value == PREFERENCE_LOCK_MESSAGE for item in infos(app))
    assert not any(button.label == "Cut-off 저장" for button in app.button)


def test_an_unscheduled_unit_is_announced_and_left_out_of_the_assumption(
    _shell: AppTest, tmp_path: Path
) -> None:
    """함께 넣기를 끄고 공식에 넣은 새 호기는 가정 설비 시나리오에 일정이 없다 — 가용설비 현황이
    「일정 없음 1대」 를 알리고, 공식 설비 시나리오로 돌아오면 그 알림이 없다(공식에는 일정이
    있다)."""
    repository = _repository(tmp_path)
    clone = _clone(repository)
    session = _session(repository)
    repository.save_equipment(
        _request(
            session,
            equipment=_with_unit(session.equipment, "EQ-NEW", 70),
            propagate_new_units=False,
        )
    )
    app = _ok(_shell.run())
    app.switch_page(AVAILABLE_EQUIPMENT_STATUS.path)
    _select(app, clone.equipment_scenario_id, clone.latest_schedule_revision_id)
    _ok(app.run())
    # 상태 알림(`EQ-04` — 알림창 · Alarm, 자리에 그리지 않는다)이다.
    assert not any("일정이 없는 호기" in str(item.value) for item in infos(app))
    note = active_state(app, "EQ-04")
    assert note is not None and "일정이 없는 호기 1대" in note["full"]

    _select(app, OPERATIONS, None)
    _ok(app.run())
    assert active_state(app, "EQ-04") is None


def test_space_draws_the_assumption_and_locks_only_the_fab_there(
    _shell: AppTest, tmp_path: Path
) -> None:
    """가정 설비 시나리오 세션의 Space 는 그 시나리오를 그린다(LY3 — 그 시나리오에만 일정이 있는
    호기도 서고 「공식 일정 없음」 알림이 없다). 층 배치 편집은 열리고(LY4), FAB 전체 배치 편집은
    잠기며
    (G5) 그 자리의 「공식으로 바꾸기」 가 세션을 공식으로 옮긴다."""
    repository = _repository(tmp_path)
    clone = _clone(repository)
    mine = _session(repository, clone.equipment_scenario_id)
    repository.save_equipment(
        _request(
            mine,
            clone.equipment_scenario_id,
            equipment=_with_unit(mine.equipment, "EQ-B-ONLY", 70),
            propagate_new_units=False,
        )
    )
    app = _ok(_shell.run())
    app.switch_page(SPACE_STATUS.path)
    _select(app, clone.equipment_scenario_id, None)
    _ok(app.run())
    texts = _texts(app)
    assert not any("공식 일정 없음" in text for text in texts)
    assert not any("배치 편집은 공식 설비 시나리오" in text for text in texts)
    assert app.toggle(key="space_fab_edit_mode").disabled
    field = _field(app)
    assert field is not None and not field.disabled and field.label == "셋업 실무 · r2"
    switch = app.button(key="space_switch_to_official")
    assert not switch.disabled
    switch.click()
    _ok(app.run())
    assert app.session_state[SELECTION_KEY]["scenario_id"] == OPERATIONS
    assert not app.toggle(key="space_fab_edit_mode").disabled
    assert any("공식 일정 없음 1대" in text for text in _texts(app))


def test_space_keeps_unsaved_layout_edits_savable_when_a_new_official_locks_editing(
    _shell: AppTest, tmp_path: Path
) -> None:
    """Space 에서 좌표를 적용해 둔 사이 남이 「운영 일정」 일정을 저장해 공식 v2 를 내면 세션은 공식
    시나리오의 낡은 리비전이 된다. 공식 배치는 공통이라 낡아도 잠기지 않고(설계 8-4 — 새 호기 폼만
    꺼진다) 남은 변경의 상자가 그대로 저장한다."""
    from capa_simulation.components.equipment_data_workspace import (
        BUFFER_GENERATION_KEY,
        BUFFER_KEY,
    )

    repository = _repository(tmp_path)
    app = _ok(_shell.run())
    _ok(app.switch_page(SPACE_STATUS.path).run())
    baseline, equipment, downtime = app.session_state[BUFFER_KEY]
    moved = equipment.copy()
    first = moved.index[moved["설비명"].eq("EQ-01")][0]
    moved.loc[first, "X좌표"] = float(moved.loc[first, "X좌표"]) + 1
    app.session_state[BUFFER_KEY] = (baseline, moved, downtime)
    app.session_state[BUFFER_GENERATION_KEY] = int(app.session_state[BUFFER_GENERATION_KEY]) + 1
    _ok(app.run())
    assert not app.button(key="space_layout_save").disabled

    other = _session(repository)
    published = repository.save_equipment(
        _request(other, equipment=_set(other.equipment, "EQ-02", "Qual일정", "2026-08-24"))
    )
    assert published.release_no == 2
    _ok(app.run())

    texts = _texts(app)
    assert not any("배치 편집이 잠겨" in text for text in texts)
    save = app.button(key="space_layout_save")
    assert not save.disabled
    save.click()
    _ok(app.run())
    saved = _session(repository)
    assert saved.revision.revision_no == 2
    assert _value_of(saved, "EQ-01", "X좌표") == float(equipment.loc[first, "X좌표"]) + 1
    assert saved.schedule is not None and saved.schedule.revision_no == 2


def test_space_refuses_an_official_layout_edit_once_its_scenario_lost_the_official(
    _shell: AppTest, tmp_path: Path
) -> None:
    """공식 세션에서 좌표를 적용해 둔 사이(적용이 역할 official 을 찍는다) 남이 다른 설비 시나리오를
    공식으로 내면 그 세션은 가정이 된다. 그 공식 배치 편집이 가정 배치 차이로 조용히 들어가지 않게
    층 배치 편집이 잠기고(찍힌 역할 ≠ 지금 역할 — 설계 6-2) 상자의 「배치 저장」 이 꺼지며 「배치
    변경만 버리기」 가 선다. 그 단추는 배치만 되돌리고 다른 편집은 남긴다(검토 M5). 저장소도 찍힌
    역할을 대조해 막는다(두 겹)."""
    from capa_simulation.components.equipment_data_workspace import (
        BUFFER_GENERATION_KEY,
        BUFFER_KEY,
        LAYOUT_ROLE_KEY,
    )

    repository = _repository(tmp_path)
    app = _ok(_shell.run())
    _ok(app.switch_page(SPACE_STATUS.path).run())
    baseline, equipment, downtime = app.session_state[BUFFER_KEY]
    moved = equipment.copy()
    first = moved.index[moved["설비명"].eq("EQ-01")][0]
    moved.loc[first, "X좌표"] = 40.0
    moved.loc[first, "설비이력"] = "남길 편집"
    app.session_state[BUFFER_KEY] = (baseline, moved, downtime)
    app.session_state[BUFFER_GENERATION_KEY] = int(app.session_state[BUFFER_GENERATION_KEY]) + 1
    app.session_state[LAYOUT_ROLE_KEY] = "official"
    _ok(app.run())
    clone = _clone(repository)
    assert clone.latest_schedule_revision_id is not None
    repository.publish_equipment_release(
        clone.latest_schedule_revision_id,
        released_by=None,
        note=None,
        expected_latest_release_no=1,
    )
    clear_equipment_scenario_cache()
    _ok(app.run())
    texts = _texts(app)
    reason = (
        "그 사이 공식 설비 시나리오가 바뀌어(지금 공식 「셋업 실무」) 이 배치 변경(공식 배치에 "
        "들어갈 편집이었음)을 저장할 수 없습니다"
    )
    # 자리에는 표지 한 마디뿐이고 까닭은 그 풍선이다(설계 규칙 UI-TXT-03). 표(평문)에도 가는 글이라
    # 그리는 자리에서 통째로 막는다(E2E r5).
    assert not any(literal_markdown(reason) in text for text in texts)
    (mark,) = [item for item in app.sidebar.caption if item.value == ":material/lock: 배치 잠김"]
    assert literal_markdown(reason) in mark.proto.help
    (locked,) = [
        item for item in app.main.caption if item.value == ":material/lock: 배치 저장 잠김"
    ]
    assert locked.proto.help.startswith("배치 편집이 잠겨 이 배치 변경은 저장하지 않습니다 — ")
    assert literal_markdown(reason) in locked.proto.help
    assert app.button(key="space_layout_save").disabled
    before = [len(repository.list_revisions())] + [
        item.revision_count for item in repository.list_equipment_scenarios()
    ]

    app.button(key="space_layout_discard_layout").click()
    _ok(app.run())

    _, kept, _ = app.session_state[BUFFER_KEY]
    row = kept.loc[kept["설비명"].eq("EQ-01")].iloc[0]
    assert row["X좌표"] == 10 and row["설비이력"] == "남길 편집"
    assert LAYOUT_ROLE_KEY not in app.session_state
    after = [len(repository.list_revisions())] + [
        item.revision_count for item in repository.list_equipment_scenarios()
    ]
    assert after == before
    assert all(item.latest_layout_unit_count == 0 for item in repository.list_equipment_scenarios())
    official = repository.load_official_snapshot()
    assert official is not None and _value_of(official, "EQ-01", "X좌표") == 10


def test_discarding_the_only_locked_layout_edit_leaves_no_unsaved_edit(
    _shell: AppTest, tmp_path: Path
) -> None:
    """잠긴 배치를 「배치 변경만 버리기」 로 버려 남은 편집이 0건이면 「미저장 변경」 배지·탭 점이
    꺼지고 불러오기가 「변경을 버리고」 체크를 요구하지 않는다(2026-10-27 E2E — 버리기도 편집본
    세대를 올려 세대 판정이 편집이 남았다고 봤고, 알림도 「다른 편집과 이름 바꿈은 남아 있습니다」
    였다)."""
    from capa_simulation.components.equipment_data_workspace import (
        BUFFER_GENERATION_KEY,
        BUFFER_KEY,
        LAYOUT_ROLE_KEY,
    )

    repository = _repository(tmp_path)
    app = _ok(_shell.run())
    _ok(app.switch_page(SPACE_STATUS.path).run())
    baseline, equipment, downtime = app.session_state[BUFFER_KEY]
    moved = equipment.copy()
    moved.loc[moved["설비명"].eq("EQ-01"), "X좌표"] = 40.0
    app.session_state[BUFFER_KEY] = (baseline, moved, downtime)
    app.session_state[BUFFER_GENERATION_KEY] = int(app.session_state[BUFFER_GENERATION_KEY]) + 1
    app.session_state[LAYOUT_ROLE_KEY] = "official"
    _ok(app.run())
    clone = _clone(repository)
    assert clone.latest_schedule_revision_id is not None
    repository.publish_equipment_release(
        clone.latest_schedule_revision_id,
        released_by=None,
        note=None,
        expected_latest_release_no=1,
    )
    clear_equipment_scenario_cache()
    _ok(app.run())
    assert any("미저장 변경" in text for text in _texts(app))

    app.button(key="space_layout_discard_layout").click()
    _ok(app.run())

    texts = _texts(app)
    assert not any("미저장 변경" in text for text in texts), texts
    assert not any("남아 있습니다" in text for text in texts), texts
    assert any("배치 변경만 버렸습니다" in text for text in texts), texts
    state: Any = app.session_state
    assert int(state[BUFFER_GENERATION_KEY]) == int(
        state["equipment_workspace_clean_generation_v1"]
    )
    assert not any(item.label == "변경을 버리고 불러오기" for item in app.checkbox)


def test_space_layout_save_removes_a_unit_another_scenario_schedules_and_says_so(
    _shell: AppTest, tmp_path: Path
) -> None:
    """Space 「배치 저장」 도 설비 마스터 탭 · 사이드바 팝업과 같은 저장이다 — 다른 설비 시나리오에
    일정이 있는 호기를 지워도 묻지 않고 저장하며 결과 알림이 적는다(검수표 11/02 equip-13)."""
    from capa_simulation.components.equipment_data_workspace import (
        BUFFER_GENERATION_KEY,
        BUFFER_KEY,
    )

    repository = _repository(tmp_path)
    _clone(repository)
    app = _ok(_shell.run())
    _ok(app.switch_page(SPACE_STATUS.path).run())
    baseline, equipment, downtime = app.session_state[BUFFER_KEY]
    moved = equipment.loc[equipment["설비명"].ne("EQ-02")].reset_index(drop=True)
    first = moved.index[moved["설비명"].eq("EQ-01")][0]
    moved.loc[first, "X좌표"] = float(moved.loc[first, "X좌표"]) + 1
    app.session_state[BUFFER_KEY] = (baseline, moved, downtime)
    app.session_state[BUFFER_GENERATION_KEY] = int(app.session_state[BUFFER_GENERATION_KEY]) + 1
    _ok(app.run())
    save = app.button(key="space_layout_save")
    assert not save.disabled
    save.click()
    _ok(app.run())

    assert len(repository.list_revisions()) == 2
    assert any(
        "지운 호기 1대(다른 설비 시나리오 1개 일정도 빠짐)" in text for text in _texts(app)
    ), _texts(app)


def _value_of(snapshot: Any, name: str, column: str) -> Any:
    return snapshot.equipment.set_index("설비명").loc[name, column]


def test_a_home_visit_to_the_detail_stays_official_and_locks_the_row(
    _shell: AppTest, tmp_path: Path
) -> None:
    """세션이 가정(셋업 실무)이어도 HOME 칸으로 들어온 공정 Capa 상세는 공식이고 줄이 잠긴다. 같은
    화면에서 다시 돌아도(◀▶ 와 같은 회차) 공식이고, 그 화면 탭이 열린 채 다른 화면에 갔다 와도 이어
    보아 공식이다(2026-10-24 페이지 탭). 탭을 닫고 새로 들어오면 세션을 따른다."""
    clone = _clone(_repository(tmp_path))
    app = _ok(_shell.run())
    _select(app, clone.equipment_scenario_id, clone.latest_schedule_revision_id)
    app.session_state[PROCESS_DETAIL_REQUEST_KEY] = ProcessDetailRequest(
        process="DEMO_Chip_Attach", month=202601
    )
    _ok(app.switch_page(PROCESS_CAPA_DETAIL.path).run())
    assert app.session_state[PROCESS_DETAIL_EQUIPMENT_BASIS_KEY] == EQUIPMENT_BASIS_OFFICIAL
    field = _field(app)
    assert field is not None and field.disabled
    # 값 칸은 「(고정)」 만 붙여 1280px 에서도 잘리지 않고, 까닭은 줄 아래 한 줄로 선다(꺼진 단추라
    # 풍선이 없다 — ◀▶ 뒤에는 출처 띠가 걷혀 이 줄이 기준을 알리는 자리다).
    assert field.label == "운영 일정 · r1 (고정)"
    # 까닭은 줄 아래 표지 한 마디의 풍선이다(설명 · 하는 법 문장은 자리에 늘 두지 않는다 — 설계 규칙
    # UI-TXT-01). 풍선은 푸는 법도 말한다 — 아래에서 보듯 탭을 닫고 다시 열면 세션 설비 시나리오를
    # 따른다.
    assert _lock_marks(app) == [HOME_VISIT_LOCK_REASON]
    assert "위 탭 줄에서 이 화면 탭을 닫고 다시 여세요." in HOME_VISIT_LOCK_REASON
    assert not any(HOME_VISIT_LOCK_REASON in str(item.value) for item in app.sidebar.caption)

    _ok(app.run())
    field = _field(app)
    assert field is not None and field.disabled and field.label.endswith("(고정)")
    assert _lock_marks(app) == [HOME_VISIT_LOCK_REASON]

    _ok(app.switch_page(AVAILABLE_EQUIPMENT_STATUS.path).run())
    _ok(app.switch_page(PROCESS_CAPA_DETAIL.path).run())
    field = _field(app)
    assert field is not None and field.disabled and field.label.endswith("(고정)")
    assert app.session_state[PROCESS_DETAIL_EQUIPMENT_BASIS_KEY] == EQUIPMENT_BASIS_OFFICIAL

    _ok(app.switch_page(AVAILABLE_EQUIPMENT_STATUS.path).run())
    # 공정 Capa 상세 탭을 닫았다(`page_tabs._on_close` 가 남기는 목록).
    app.session_state[PAGE_TABS_OPEN_KEY] = tuple(
        path for path in app.session_state[PAGE_TABS_OPEN_KEY] if path != PROCESS_CAPA_DETAIL.path
    )
    _ok(app.switch_page(PROCESS_CAPA_DETAIL.path).run())
    field = _field(app)
    assert field is not None and not field.disabled and field.label == "셋업 실무 · r1"
    assert PROCESS_DETAIL_EQUIPMENT_BASIS_KEY not in app.session_state
    assert _lock_marks(app) == []


def test_a_home_visit_judges_the_constraint_link_by_the_session_snapshot(
    _shell: AppTest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """HOME 칸 방문(공식 잠금)이고 세션이 가정 설비 시나리오면 「이 공정 제약 시뮬레이션」 판정만
    세션 스냅샷으로 한 번 더 낸다 — 제약 시뮬레이션은 늘 사이드바 설비 시나리오다(D6·R-14). 풍선이
    그 사실을 말한다. 사이드바로 들어온 방문은 화면의 판정을 그대로 쓴다(한 번)."""
    import streamlit as st

    import capa_simulation.services.process_equipment_timeline as timeline
    from capa_simulation.navigation import CONSTRAINT_SIMULATION

    clone = _clone(_repository(tmp_path))
    calls: list[str] = []
    original = timeline.dynamic_readiness

    def recording(
        equipment: pd.DataFrame | None,
        baseline: pd.DataFrame | None,
        cutoff: pd.DataFrame | None,
        *,
        process: str,
    ) -> Any:
        calls.append(process)
        return original(equipment, baseline, cutoff, process=process)

    links: list[dict[str, Any]] = []
    original_link = st.page_link

    def record(page: Any, **kwargs: Any) -> Any:
        links.append({"page": str(getattr(page, "_page", page)), **kwargs})
        return original_link(page, **kwargs)

    monkeypatch.setattr(timeline, "dynamic_readiness", recording)
    monkeypatch.setattr(st, "page_link", record)
    app = _ok(_shell.run())
    _select(app, clone.equipment_scenario_id, clone.latest_schedule_revision_id)
    app.session_state[PROCESS_DETAIL_REQUEST_KEY] = ProcessDetailRequest(
        process="DEMO_Chip_Attach", month=202601
    )
    calls.clear()
    links.clear()
    _ok(app.switch_page(PROCESS_CAPA_DETAIL.path).run())
    assert calls == ["DEMO_Chip_Attach", "DEMO_Chip_Attach"]
    constraint = [link for link in links if link["page"].endswith(CONSTRAINT_SIMULATION.path)]
    assert constraint
    assert "사이드바 설비 시나리오 기준으로 엽니다" in str(constraint[-1]["help"])

    # 탭을 닫고 사이드바로 새로 들어오면(세션 기준) 화면의 판정 하나뿐이다.
    _ok(app.switch_page(AVAILABLE_EQUIPMENT_STATUS.path).run())
    app.session_state[PAGE_TABS_OPEN_KEY] = tuple(
        path for path in app.session_state[PAGE_TABS_OPEN_KEY] if path != PROCESS_CAPA_DETAIL.path
    )
    calls.clear()
    _ok(app.switch_page(PROCESS_CAPA_DETAIL.path).run())
    assert calls == ["DEMO_Chip_Attach"]


@pytest.mark.parametrize(
    ("official_ready", "session_ready"),
    [(True, False), (False, True)],
)
def test_a_home_visit_opens_or_locks_the_constraint_link_by_the_session_judgment(
    _shell: AppTest,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    official_ready: bool,
    session_ready: bool,
) -> None:
    """R-14 — HOME 칸 방문(공식 잠금)이고 세션이 가정 설비 시나리오면 링크의 켜짐·꺼짐은 **세션
    스냅샷 판정**을 따른다. 공식은 서고 가정은 서지 않는 공정이면 꺼지고(까닭 풍선), 그 반대면
    켜진다. 판정 차례는 화면 판정(공식 스냅샷) → 링크 판정(세션 스냅샷)이다 — 두 판정의 답을 갈라
    링크가 어느 쪽을 보는지 잰다."""
    import streamlit as st

    import capa_simulation.services.process_equipment_timeline as timeline
    from capa_simulation.navigation import CONSTRAINT_SIMULATION

    clone = _clone(_repository(tmp_path))
    answers = iter([official_ready, session_ready])

    def judged(
        equipment: pd.DataFrame | None,
        baseline: pd.DataFrame | None,
        cutoff: pd.DataFrame | None,
        *,
        process: str,
    ) -> Any:
        if next(answers):
            return timeline.DynamicReadiness(
                timeline.READY, cutoff_days=7, has_units=True, has_baseline=True
            )
        return timeline.DynamicReadiness(timeline.NO_EQUIPMENT)

    links: list[dict[str, Any]] = []
    original_link = st.page_link

    def record(page: Any, **kwargs: Any) -> Any:
        links.append({"page": str(getattr(page, "_page", page)), **kwargs})
        return original_link(page, **kwargs)

    app = _ok(_shell.run())
    _select(app, clone.equipment_scenario_id, clone.latest_schedule_revision_id)
    app.session_state[PROCESS_DETAIL_REQUEST_KEY] = ProcessDetailRequest(
        process="DEMO_Chip_Attach", month=202601
    )
    monkeypatch.setattr(timeline, "dynamic_readiness", judged)
    monkeypatch.setattr(st, "page_link", record)
    _ok(app.switch_page(PROCESS_CAPA_DETAIL.path).run())
    constraint = [link for link in links if link["page"].endswith(CONSTRAINT_SIMULATION.path)]
    assert constraint
    assert constraint[-1]["disabled"] is (not session_ready)
    help_text = str(constraint[-1]["help"])
    assert "사이드바 설비 시나리오 기준으로 엽니다" in help_text
    assert ("설비 일정이 서야 엽니다" in help_text) is (not session_ready)


def test_a_long_scenario_name_is_shortened_in_the_field_so_the_revision_stays_visible() -> None:
    """값 칸은 한 줄 말줄임이다 — 26자 이름(「셋업 실무 2026 하반기 반입 지연 가정 케이스」)이면
    1280px·900px 모두 「 · r4」 가 잘려 고정된 리비전 번호가 보이지 않았다(2026-10-24 E2E). 이름만
    줄인다. 짧은 이름은 그대로다."""
    from capa_simulation.components.app_header import FIELD_NAME_WIDTH, short_scenario_name
    from capa_simulation.components.equipment_scenario_status import equipment_field_label

    long = "셋업 실무 2026 하반기 반입 지연 가정 케이스"
    short = short_scenario_name(long)
    assert short.endswith("…") and long.startswith(short[:-1])
    width = sum(2 if "가" <= char <= "힣" else 1 for char in short)
    assert width <= FIELD_NAME_WIDTH
    assert short_scenario_name("운영 일정") == "운영 일정"
    assert short_scenario_name("A" * FIELD_NAME_WIDTH) == "A" * FIELD_NAME_WIDTH

    catalog = _catalog()
    session = EquipmentSession(
        catalog=catalog,
        scenario=EquipmentScenarioSummary(
            "setup", long, "ACTIVE", latest_schedule_revision_id="b4", latest_revision_no=4
        ),
        schedule_revision_id="b4",
    )
    assert equipment_field_label(session) == f"{short} · r4"
    # 머리 띠 꼬리도 같은 줄인 이름이다 — 좁은 창에서 꼬리 끝 상태까지 들어간다.
    assert equipment_header_suffix(session.label()) == (
        f"설비 시나리오 · {short} · r4 · 저장된 리비전"
    )


# ── 설비 시나리오 탭 — E7 리비전 도구 ─────────────────────────────────────────────────


def _scenario_tab(shell: AppTest) -> AppTest:
    """설비 화면을 먼저 열어 편집본을 세운 뒤(미저장 판정의 재료) 시나리오 관리 「설비 시나리오」
    구획으로 간다."""
    app = _ok(shell.run())
    _ok(app.switch_page(AVAILABLE_EQUIPMENT_STATUS.path).run())
    return _equipment_section(app)


def _revision_id(repository: DuckDBEquipmentRepository, revision_no: int) -> str:
    return next(
        item.schedule_revision_id
        for item in repository.list_schedule_revisions(OPERATIONS)
        if item.revision_no == revision_no
    )


def _revision_table(app: AppTest) -> pd.DataFrame:
    return next(frame.value for frame in app.dataframe if "리비전명" in frame.value.columns)


def _restore_confirm(app: AppTest) -> Any:
    """되돌리기 확인 체크 — key 꼬리가 확인 글을 정한 값 다섯이라 머리로 찾는다(늘 하나)."""
    (confirm,) = [box for box in app.checkbox if str(box.key).startswith(RESTORE_CONFIRM_KEY)]
    return confirm


def _restore_input(app: AppTest, base: str) -> Any:
    """되돌리기 입력 칸 — key 꼬리가 고른 리비전이라 머리로 찾는다(늘 하나)."""
    (field,) = [item for item in app.text_input if str(item.key).startswith(base)]
    return field


def _moved_on(repository: DuckDBEquipmentRepository) -> None:
    """「운영 일정」 r2 — EQ-02 의 Qual일정을 옮기고 새 호기 EQ-NEW 를 넣는다(공통 r2 · 공식 v2)."""
    session = _session(repository)
    repository.save_equipment(
        _request(
            session,
            equipment=_with_unit(
                _set(session.equipment, "EQ-02", "Qual일정", "2026-08-24"), "EQ-NEW", 70
            ),
        )
    )


def test_the_tab_names_a_revision_and_refuses_a_name_someone_changed_meanwhile(
    _shell: AppTest, tmp_path: Path
) -> None:
    """리비전명은 이름표다 — 저장하면 리비전 표가 바로 새 이름을 보인다. 칸을 세운 뒤 남이 먼저
    바꿨으면 덮지 않고 맨 위에 지금 이름을 알리고 칸을 그 이름으로 다시 세운다."""
    repository = _repository(tmp_path)
    first = _revision_id(repository, 1)
    app = _scenario_tab(_shell)
    field = f"{REVISION_NAME_KEY}__{first}"

    app.text_input(key=field).input("셋업 전 일정")
    app.button(key=REVISION_NAME_BUTTON_KEY).click()
    _ok(app.run())
    assert any("r1 · 셋업 전 일정 — 리비전명을 저장했습니다" in text for text in _texts(app))
    assert _revision_table(app)["리비전명"].tolist() == ["셋업 전 일정"]
    assert repository.list_schedule_revisions(OPERATIONS)[0].revision_name == "셋업 전 일정"

    # 칸을 세운 뒤(세대 1) 남이 먼저 바꾼다 — 같은 프로세스의 다른 세션이 목록을 비운 것과 같다.
    repository.rename_schedule_revision(first, name="남이 바꿈", expected_name="셋업 전 일정")
    clear_equipment_scenario_cache()
    app.text_input(key=f"{REVISION_NAME_KEY}__g1__{first}").input("내 이름")
    app.button(key=REVISION_NAME_BUTTON_KEY).click()
    _ok(app.run())
    assert any(
        "다른 사용자가 먼저 리비전명을 바꿨습니다(지금: 남이 바꿈)" in t for t in _texts(app)
    )
    assert repository.list_schedule_revisions(OPERATIONS)[0].revision_name == "남이 바꿈"
    assert app.text_input(key=f"{REVISION_NAME_KEY}__g2__{first}").value == "남이 바꿈"


def test_the_scenario_name_field_follows_a_rename_by_someone_else_and_refuses_over_it(
    _shell: AppTest, tmp_path: Path
) -> None:
    """「시나리오 이름 바꾸기」 칸은 팝오버 안에서 매 회차 그려져 key 가 남는다 — 고치지 않은 칸은
    남이 바꾼 이름으로 다시 서고, 고치던 칸은 그 사이 남이 바꿨으면 덮지 않고 거절해 지금 이름을
    알린다(칸을 세울 때 본 이름과 대조한다)."""
    repository = _repository(tmp_path)
    app = _scenario_tab(_shell)
    field = f"{RENAME_KEY}__{OPERATIONS}"
    assert app.text_input(key=field).value == "운영 일정"

    # 고치지 않은 칸 — 남이 바꾼 이름으로 다시 선다.
    repository.rename_equipment_scenario(OPERATIONS, name="셋업 B", expected_name="운영 일정")
    clear_equipment_scenario_cache()
    _ok(app.run())
    assert app.text_input(key=field).value == "셋업 B"

    # 고치던 칸 — 그 사이 남이 또 바꿨으면 덮지 않는다.
    app.text_input(key=field).input("내 이름")
    repository.rename_equipment_scenario(OPERATIONS, name="셋업 C", expected_name="셋업 B")
    clear_equipment_scenario_cache()
    app.button(key=RENAME_BUTTON_KEY).click()
    _ok(app.run())
    assert any(
        "설비 시나리오 이름을 바꾸지 않았습니다 — 다른 사용자가 먼저 이름을 바꿨습니다"
        "(지금: 셋업 C)" in text
        for text in _texts(app)
    )
    assert [item.scenario_name for item in repository.list_equipment_scenarios()] == ["셋업 C"]
    assert app.text_input(key=f"{RENAME_KEY}__g1__{OPERATIONS}").value == "셋업 C"


def test_a_name_refusal_keeps_the_tildes_of_the_name_someone_else_wrote(
    _shell: AppTest, tmp_path: Path
) -> None:
    """남이 먼저 바꾼 설비 시나리오 이름·리비전명(「E2E~가정~D」·「B~안~2」)은 거절 글에서도 물결표
    그대로다 — 저장소 예외 글이 날 이름을 담아 마크다운이 「E2E<del>가정</del>D」 로 그렸다."""
    repository = _repository(tmp_path)
    first = _revision_id(repository, 1)
    app = _scenario_tab(_shell)

    app.text_input(key=f"{RENAME_KEY}__{OPERATIONS}").input("E2E~가정~C")
    repository.rename_equipment_scenario(OPERATIONS, name="E2E~가정~D", expected_name="운영 일정")
    clear_equipment_scenario_cache()
    app.button(key=RENAME_BUTTON_KEY).click()
    _ok(app.run())
    assert any(
        "먼저 이름을 바꿨습니다(지금: E2E\\~가정\\~D)" in str(item.value) for item in app.error
    ), [str(item.value) for item in app.error]

    app.text_input(key=f"{REVISION_NAME_KEY}__g1__{first}").input("내 이름")
    repository.rename_schedule_revision(first, name="B~안~2", expected_name=None)
    clear_equipment_scenario_cache()
    app.button(key=REVISION_NAME_BUTTON_KEY).click()
    _ok(app.run())
    assert any(
        "먼저 리비전명을 바꿨습니다(지금: B\\~안\\~2)" in str(item.value) for item in app.error
    ), [str(item.value) for item in app.error]


def test_a_name_refusal_keeps_the_asterisks_of_the_name_someone_else_wrote(
    _shell: AppTest, tmp_path: Path
) -> None:
    """남이 먼저 바꾼 설비 시나리오 이름·리비전명(「E2E*가정*D」·「B*안*2」)은 거절 글에서도 별표
    그대로다 — 예외 글은 물결표만 막아 「E2E<em>가정</em>D」 로 기울고 별표가 사라졌다(E2E r5).
    지금 이름을 잘못 읽게 된다."""
    repository = _repository(tmp_path)
    first = _revision_id(repository, 1)
    app = _scenario_tab(_shell)

    app.text_input(key=f"{RENAME_KEY}__{OPERATIONS}").input("E2E*가정*C")
    repository.rename_equipment_scenario(OPERATIONS, name="E2E*가정*D", expected_name="운영 일정")
    clear_equipment_scenario_cache()
    app.button(key=RENAME_BUTTON_KEY).click()
    _ok(app.run())
    errors = [str(item.value) for item in app.error]
    assert any("먼저 이름을 바꿨습니다(지금: E2E\\*가정\\*D)" in text for text in errors), errors

    app.text_input(key=f"{REVISION_NAME_KEY}__g1__{first}").input("내 이름")
    repository.rename_schedule_revision(first, name="B*안*2", expected_name=None)
    clear_equipment_scenario_cache()
    app.button(key=REVISION_NAME_BUTTON_KEY).click()
    _ok(app.run())
    errors = [str(item.value) for item in app.error]
    assert any("먼저 리비전명을 바꿨습니다(지금: B\\*안\\*2)" in text for text in errors), errors


def test_the_tab_restores_an_old_revision_after_a_confirm_that_says_what_changes(
    _shell: AppTest, tmp_path: Path
) -> None:
    """옛 r1 을 고르면 값 줄 · 확인 체크 글이 새 번호 · 비가동 · 일정 없음 · 바뀌는 호기 수와 「r1
    뒤에 공통 대장에 든 호기 n대」 를 적고 설명은 단추 풍선이 말하며, 확인 체크를 켜야 단추가 선다
    (검수표 11/02 equip-41). 되돌리면 r3 이 r1 의 일정으로 서고 공식으로 발행되며, 이
    세션(저장 안 한 편집 없음)이 r3 으로 옮긴다. 공통 대장은 그대로다."""
    repository = _repository(tmp_path)
    _moved_on(repository)
    first = _revision_id(repository, 1)
    app = _scenario_tab(_shell)
    # 최신을 고른 동안은 되돌릴 것이 없다.
    assert any("r2는 「운영 일정」 의 최신이라 되돌릴 것이 없습니다" in t for t in _texts(app))

    app.selectbox(key=REVISION_KEY).set_value(first)
    _ok(app.run())
    texts = _texts(app)
    assert "새 리비전 r3 · 비가동 1행 → 1행 · 일정 없음 1대(새로 빠짐 1대) · 공식 v3 지정" in texts
    assert not any("그대로 남습니다" in text or "「일정 없음」 이 됩니다" in text for text in texts)
    balloon = str(app.button(key=RESTORE_BUTTON_KEY).help)
    # 잠긴 동안은 까닭이 먼저다(설계 규칙 UI-INP-07) — 체크를 켜면 뜻만 남는다.
    assert balloon.startswith(
        f"{CONFIRM_LOCKED_HELP} r1의 일정(날짜 여섯·시나리오 메모·비가동)을 새 리비전 r3으로 저장"
    )
    assert balloon.endswith(RESTORE_PUBLISH_HELP)
    confirm = _restore_confirm(app)
    assert str(confirm.label) == (
        "r1의 일정으로 되돌립니다 — 호기 2대의 일정이 바뀌고, r1 뒤에 공통 대장에 든 호기 1대는 "
        "「일정 없음」 이 됩니다."
    )
    assert app.button(key=RESTORE_BUTTON_KEY).disabled
    common_before = repository.latest_revision_id()

    confirm.check()
    _ok(app.run())
    assert str(app.button(key=RESTORE_BUTTON_KEY).help).startswith("r1의 일정(날짜 여섯")
    app.button(key=RESTORE_BUTTON_KEY).click()
    _ok(app.run())

    message = next(text for text in _texts(app) if "되돌려" in text)
    assert "「운영 일정」 r1의 일정으로 되돌려 r3을 저장했습니다(일정이 바뀐 호기 2대)." in message
    assert "공식 v3으로 지정했습니다." in message and "이 세션을 r3으로 옮겼습니다." in message
    third = _revision_id(repository, 3)
    assert app.session_state[SELECTION_KEY]["schedule_revision_id"] == third
    # 리비전 상자도 새 리비전으로 옮긴다 — 옛 r1 에 머물면 「같아 되돌릴 것이 없습니다」 만 보인다.
    assert app.selectbox(key=REVISION_KEY).value == third
    assert repository.latest_revision_id() == common_before
    official = repository.load_official_snapshot()
    assert official is not None and official.schedule is not None
    assert official.schedule.schedule_revision_id == third
    assert official.schedule.origin == "restore"
    assert _value_of(official, "EQ-02", "Qual일정") == pd.Timestamp("2026-08-21")
    assert official.unscheduled_units == frozenset({"EQ-NEW"})
    assert _loaded(app) == ("운영 일정", "공식 v3 · r3", "● r3")


def test_restoring_the_official_scenario_to_a_layout_only_revision_offers_nothing(
    _shell: AppTest, tmp_path: Path
) -> None:
    """S2 리뷰 — 공식 시나리오의 「가정이던 때」 리비전(배치 차이만 다름)을 고르면 저장소는 차이를
    버리고 쓸 것이 없다고 본다. 확인 화면도 같은 판정이라 확인 체크·단추를 세우지 않고(전에는
    체크·단추가 서고 누르면 아무것도 쓰지 않았다), 단추가 없어 풍선도 없으니 결론 앞 표지가 차이가
    따라오지 않는다고 적는다."""
    repository = _repository(tmp_path)
    clone = _clone(repository)
    mine = _session(repository, clone.equipment_scenario_id)
    saved = repository.save_equipment(
        _request(
            mine,
            clone.equipment_scenario_id,
            equipment=_set(mine.equipment, "EQ-01", "X좌표", 50.0),
        )
    )
    assert saved.schedule is not None
    cleared = repository.clear_layout_overlay(
        clone.equipment_scenario_id,
        expected_latest_schedule_revision_id=saved.schedule.schedule_revision_id,
    )
    assert cleared is not None
    repository.publish_equipment_release(
        cleared.schedule_revision_id, released_by=None, note=None, expected_latest_release_no=1
    )
    app = _scenario_tab(_shell)
    app.selectbox(key=SCENARIO_KEY).set_value(clone.equipment_scenario_id)
    _ok(app.run())
    app.selectbox(key=REVISION_KEY).set_value(saved.schedule.schedule_revision_id)
    _ok(app.run())

    texts = _texts(app)
    assert "배치 차이 호기 1행 따라오지 않음" in texts
    assert any("모두 같아 되돌릴 것이 없습니다" in text for text in texts)
    assert not [box for box in app.checkbox if str(box.key).startswith(RESTORE_CONFIRM_KEY)]
    assert not [button for button in app.button if button.key == RESTORE_BUTTON_KEY]
    # 단추가 서지 않으므로 발행 규칙 줄도 없다.
    assert not any("공식으로 지정합니다" in text for text in texts)


def test_the_restore_words_say_what_happens_to_the_layout_difference() -> None:
    """가정 시나리오의 배치만 다른 리비전을 되돌리면 확인 글·결과 글이 배치 차이를 말한다(「일정이
    바뀐 호기 0대」 만 적지 않게)."""
    chosen = _summary(2)
    preview = ScheduleRestorePreview(
        layout_unit_rows=1,
        layout_digest="d",
        restored_layout_unit_rows=1,
        restored_layout_digest="d",
    )
    assert restore_layout_sentence(chosen, preview, official_scenario=False) == (
        "r2의 가정 배치(저장된 차이 호기 1행)도 되살립니다."
    )
    assert "따라오지 않습니다" in restore_layout_sentence(chosen, preview, official_scenario=True)
    assert restore_layout_sentence(chosen, ScheduleRestorePreview(), official_scenario=False) == ""
    # 값 줄 조각도 같은 갈래다 — 문장이 없으면 조각도 없다.
    assert restore_layout_marker(chosen, preview, official_scenario=False) == (
        "배치 되살림 호기 1행"
    )
    assert restore_layout_marker(chosen, preview, official_scenario=True) == (
        "배치 차이 호기 1행 따라오지 않음"
    )
    assert restore_layout_marker(chosen, ScheduleRestorePreview(), official_scenario=False) == ""
    created = EquipmentScheduleRevisionSummary(
        "s4", OPERATIONS, 4, "restore", datetime(2026, 10, 25), layout_unit_count=1
    )
    message = restore_result_message(
        "셋업 실무",
        chosen,
        ScheduleRestoreResult(schedule=created, preview=preview),
        moved=False,
        kept_unsaved=False,
    )
    assert "(일정이 바뀐 호기 0대)" in message
    assert "배치 차이도 r2 것으로 맞췄습니다(r4에 저장된 차이 호기 1행)." in message


def _saved_elsewhere(repository: DuckDBEquipmentRepository, unit: str, value: str) -> None:
    """다른 세션의 저장 — 「운영 일정」 최신 위에 그 호기의 Qual일정만 옮긴 새 리비전(공식 발행)."""
    session = _session(repository)
    repository.save_equipment(
        _request(session, equipment=_set(session.equipment, unit, "Qual일정", value))
    )


def test_the_restore_confirm_and_fields_belong_to_the_chosen_revision(
    _shell: AppTest, tmp_path: Path
) -> None:
    """확인 체크는 고른 리비전의 확인 글에 묶인다 — r1 에서 체크한 뒤 r2 를 고르면 r2 의 확인 글은
    풀린 채 서고 단추가 잠긴다(r2 글을 보지 않고 되돌리지 않게). 새 리비전명 칸도 리비전마다
    따로다(「r1 일정 복원」 이 r2 로 따라가지 않게). 리비전만 바꾼 것이라 「그 사이 바뀌었다」
    알림은 없다."""
    repository = _repository(tmp_path)
    _moved_on(repository)
    _saved_elsewhere(repository, "EQ-01", "2026-09-30")
    first = _revision_id(repository, 1)
    second = _revision_id(repository, 2)
    app = _scenario_tab(_shell)
    app.selectbox(key=REVISION_KEY).set_value(first)
    _ok(app.run())
    _restore_input(app, RESTORE_NAME_KEY).input("r1 일정 복원")
    _restore_confirm(app).check()
    _ok(app.run())
    assert not app.button(key=RESTORE_BUTTON_KEY).disabled

    app.selectbox(key=REVISION_KEY).set_value(second)
    _ok(app.run())
    confirm = _restore_confirm(app)
    assert str(confirm.label).startswith("r2의 일정으로 되돌립니다")
    assert confirm.value is False
    assert app.button(key=RESTORE_BUTTON_KEY).disabled
    assert _restore_input(app, RESTORE_NAME_KEY).value == ""
    assert not any("확인 체크를 풀었습니다" in text for text in _texts(app))
    assert len(repository.list_schedule_revisions(OPERATIONS)) == 3


def test_a_restore_confirmed_before_someone_else_saved_waits_for_a_new_confirm(
    _shell: AppTest, tmp_path: Path
) -> None:
    """확인 체크 뒤 다른 사용자가 저장하면(확인 글을 정한 그 시나리오 최신이 바뀜) 누른 회차에
    체크가 풀린 새 칸이 서고 단추가 잠긴다 — 본 적 없는 차이로 되돌리지 않고 까닭을 알린다. 바뀐
    글을 보고 다시 체크하면 그 글의 수대로 되돌린다."""
    repository = _repository(tmp_path)
    _moved_on(repository)
    first = _revision_id(repository, 1)
    app = _scenario_tab(_shell)
    app.selectbox(key=REVISION_KEY).set_value(first)
    _ok(app.run())
    seen = str(_restore_confirm(app).label)
    assert "호기 2대의 일정이 바뀌고" in seen
    _restore_confirm(app).check()
    _ok(app.run())

    _saved_elsewhere(repository, "EQ-01", "2026-09-30")
    clear_equipment_scenario_cache()
    app.button(key=RESTORE_BUTTON_KEY).click()
    _ok(app.run())

    assert len(repository.list_schedule_revisions(OPERATIONS)) == 3
    assert any("확인 체크를 풀었습니다" in text for text in _texts(app))
    confirm = _restore_confirm(app)
    assert confirm.value is False
    assert "호기 3대의 일정이 바뀌고" in str(confirm.label)
    assert app.button(key=RESTORE_BUTTON_KEY).disabled

    confirm.check()
    _ok(app.run())
    assert not any("확인 체크를 풀었습니다" in text for text in _texts(app))
    app.button(key=RESTORE_BUTTON_KEY).click()
    _ok(app.run())
    message = next(text for text in _texts(app) if "되돌려" in text)
    assert "r1의 일정으로 되돌려 r4를 저장했습니다(일정이 바뀐 호기 3대)." in message


def test_a_restore_confirmed_before_someone_else_restored_the_same_says_nothing_was_done(
    _shell: AppTest, tmp_path: Path
) -> None:
    """확인 체크 뒤 다른 사용자가 같은 r1 로 먼저 되돌려 최신이 r1 과 같아졌다 — 누른 회차에는
    단추가 빠져 그 누름이 버려진다. 아무것도 하지 않았다는 것을 알림창 · Alarm 에 한 번 내고(설계
    규칙 UI-NTF-03) 다음 회차에는 다시 내지 않는다."""
    repository = _repository(tmp_path)
    _moved_on(repository)
    first = _revision_id(repository, 1)
    app = _scenario_tab(_shell)
    app.selectbox(key=REVISION_KEY).set_value(first)
    _ok(app.run())
    _restore_confirm(app).check()
    _ok(app.run())
    assert not app.button(key=RESTORE_BUTTON_KEY).disabled

    release = repository.latest_equipment_release()
    assert release is not None
    repository.restore_schedule_revision(
        first,
        expected_common_revision_id=str(repository.latest_revision_id()),
        expected_latest_schedule_revision_id=_revision_id(repository, 2),
        expected_release_no=release.release_no,
        expected_layout_role="official",
    )
    clear_equipment_scenario_cache()
    app.button(key=RESTORE_BUTTON_KEY).click()
    _ok(app.run())

    assert len(repository.list_schedule_revisions(OPERATIONS)) == 3
    assert any("모두 같아 되돌릴 것이 없습니다" in text for text in _texts(app))
    (gone,) = flashed(app, "warning")
    assert gone.code == "FL-03"
    assert gone.value == (
        "그 사이 다른 사용자가 저장해 「운영 일정」 최신 r3이 r1의 일정·비가동과 모두 같아져 "
        "되돌릴 것이 없습니다 — 아무것도 바꾸지 않았습니다."
    )
    _ok(app.run())
    assert flashed(app, "warning") == []


def test_a_branch_press_after_someone_else_restored_the_same_is_not_eaten_by_the_restore_notice(
    _shell: AppTest, tmp_path: Path
) -> None:
    """r1 되돌리기 확인 체크를 켠 채 같은 r1 의 「여기서 새 시나리오」 를 누른다 — 그 사이 다른
    사용자가 같은 r1 로 되돌려 되돌리기 단추가 빠졌다. 되돌리기를 누르지 않았으니 「그 사이 같아짐」
    알림으로 회차를 끊지 않고 새 시나리오를 만든다 — 끊으면 되돌리기 뒤에 그리는 단추의 누름이
    버려진다. 쳐 둔 「공식 지정 메모」 도 남는다."""
    repository = _repository(tmp_path)
    _moved_on(repository)
    first = _revision_id(repository, 1)
    app = _scenario_tab(_shell)
    app.selectbox(key=REVISION_KEY).set_value(first)
    _ok(app.run())
    _restore_confirm(app).check()
    _ok(app.run())
    release = repository.latest_equipment_release()
    assert release is not None
    repository.restore_schedule_revision(
        first,
        expected_common_revision_id=str(repository.latest_revision_id()),
        expected_latest_schedule_revision_id=_revision_id(repository, 2),
        expected_release_no=release.release_no,
        expected_layout_role="official",
    )
    clear_equipment_scenario_cache()

    (memo,) = [item for item in app.text_input if str(item.key).startswith(PUBLISH_NOTE_KEY)]
    memo.input("B 공식 지정 메모")
    _ok(app.run())
    (memo,) = [item for item in app.text_input if str(item.key).startswith(PUBLISH_NOTE_KEY)]
    assert memo.value == "B 공식 지정 메모"
    assert flashed(app, "warning") == []

    (field,) = [item for item in app.text_input if str(item.key).startswith(CLONE_NAME_KEY)]
    field.input("B 분기 시나리오")
    app.button(key=CLONE_BUTTON_KEY).click()
    _ok(app.run())
    assert "B 분기 시나리오" in [
        item.scenario_name for item in repository.list_equipment_scenarios()
    ]
    assert not any(
        "되돌릴 것이 없습니다 — 아무것도" in item.value for item in flashed(app, "warning")
    )


def test_restoring_with_unsaved_equipment_edits_leaves_the_session_where_it_was(
    _shell: AppTest, tmp_path: Path
) -> None:
    """이 세션에 저장하지 않은 설비 편집이 있으면 되돌린 뒤에도 세션을 새 리비전으로 옮기지
    않는다 — 편집을 버리지 않고, 알림이 사이드바에서 최신을 불러오라고 말한다. 탭의 리비전 상자는
    새 리비전으로 간다."""
    from capa_simulation.components.equipment_data_workspace import (
        _SEEDED_GENERATION_KEY,
        BUFFER_GENERATION_KEY,
    )

    repository = _repository(tmp_path)
    _moved_on(repository)
    first = _revision_id(repository, 1)
    app = _scenario_tab(_shell)
    app.session_state[BUFFER_GENERATION_KEY] = int(app.session_state[BUFFER_GENERATION_KEY]) + 1
    app.selectbox(key=REVISION_KEY).set_value(first)
    _ok(app.run())
    _restore_confirm(app).check()
    _ok(app.run())
    app.button(key=RESTORE_BUTTON_KEY).click()
    _ok(app.run())

    message = next(text for text in _texts(app) if "되돌려" in text)
    assert "r1의 일정으로 되돌려 r3을 저장했습니다" in message
    assert "저장하지 않은 설비 편집이 있어 보던 리비전을 그대로 둡니다" in message
    assert "이 세션을" not in message
    # 세션은 r2 그대로이고 그 시나리오 최신은 이제 r3 이라 같은 칸이 「최신 아님」 을 붙인다.
    assert _loaded(app)[0::2] == ("운영 일정", "● r2 · 최신 아님")
    assert app.selectbox(key=REVISION_KEY).value == _revision_id(repository, 3)
    # 편집은 버리지 않았다(`has_unsaved_equipment_edits` 와 같은 판정).
    assert int(app.session_state[BUFFER_GENERATION_KEY]) > int(
        app.session_state[_SEEDED_GENERATION_KEY]
    )


def test_restoring_the_official_scenario_over_an_unpublished_revision_says_it_did_not_publish(
    _shell: AppTest, tmp_path: Path
) -> None:
    """공식 시나리오에 발행하지 않은 더 새 리비전(r2)이 있으면 값 줄이 「공식 지정 안 함」 이고
    (저장소 `_plan_publish` 와 같은 판정), 되돌린 r3 을 발행하지 않고 알림이 그 까닭과 「공식으로
    발행」 을 말한다."""
    repository = _repository(tmp_path)
    session = _session(repository)
    repository.save_equipment(
        _request(
            session,
            equipment=_set(session.equipment, "EQ-02", "Qual일정", "2026-08-24"),
            publish_official=False,
        )
    )
    first = _revision_id(repository, 1)
    app = _scenario_tab(_shell)
    app.selectbox(key=REVISION_KEY).set_value(first)
    _ok(app.run())
    assert any(text.endswith(" · 공식 지정 안 함") for text in _texts(app))
    assert str(app.button(key=RESTORE_BUTTON_KEY).help).endswith(RESTORE_PUBLISH_HELP)
    # 발행 체크는 없다 — 저장과 같이 늘 발행 규칙을 따르고 결과 알림이 적는다(equip-13 같은 꼴).
    assert [box.key for box in app.checkbox] == [_restore_confirm(app).key]
    _restore_confirm(app).check()
    _ok(app.run())
    app.button(key=RESTORE_BUTTON_KEY).click()
    _ok(app.run())

    message = next(text for text in _texts(app) if "되돌려" in text)
    assert "r1의 일정으로 되돌려 r3을 저장했습니다" in message
    assert (
        "공식 설비 시나리오에 공식으로 지정하지 않은 더 새 리비전이 있어 공식 지정은 하지 "
        "않았습니다 — 이 "
        "탭의 「공식으로 지정」 으로 냅니다." in message
    )
    assert "지정했습니다." not in message
    release = repository.latest_equipment_release()
    assert release is not None and release.release_no == 1


def _summary(revision_no: int) -> EquipmentScheduleRevisionSummary:
    return EquipmentScheduleRevisionSummary(
        f"s{revision_no}", OPERATIONS, revision_no, "save", datetime(2026, 10, 24)
    )


def test_the_restore_sentences_say_none_when_no_unit_came_after_the_revision() -> None:
    """그 리비전 뒤에 공통 대장에 든 호기가 0대면 확인 체크 글이 없다고 적고(수는 늘 적는다),
    「여기서 새 시나리오」 값 줄은 그 괄호를 붙이지 않는다 — 일정 없음 수는 늘 적는다."""
    first = _summary(1)
    none_added = ScheduleRestorePreview(changed_units=2, unscheduled_after=1, added_since=0)
    assert restore_confirm_label(first, none_added) == (
        "r1의 일정으로 되돌립니다 — 호기 2대의 일정이 바뀌고, r1 뒤에 공통 대장에 든 호기는 "
        "없습니다(0대)."
    )
    assert branch_value_line(first, none_added) == "새 설비 시나리오 r1 · 일정 없음 1대"
    assert branch_value_line(first, ScheduleRestorePreview()) == (
        "새 설비 시나리오 r1 · 일정 없음 0대"
    )
    added = ScheduleRestorePreview(unscheduled_after=3, added_since=2)
    assert branch_value_line(first, added) == (
        "새 설비 시나리오 r1 · 일정 없음 3대(r1 뒤에 든 호기 2대)"
    )


def test_the_publish_words_belong_to_the_official_scenario_and_follow_the_save_rule() -> None:
    """공식 설비 시나리오의 되돌리기 — 값 줄 표지가 이번 발행을(저장소 `_plan_publish` 와 같은 규칙:
    저장 전 최신 발행이 그 시나리오 최신일 때만), 단추 풍선 끝이 그 규칙을 말한다. 가정 설비
    시나리오에는 늘 없다. 발행 체크는 없다 — 저장과 같이 늘 발행 규칙을 따른다(검수표 11/02
    equip-13 같은 꼴)."""
    scenario = EquipmentScenarioSummary(
        "s", "운영 일정", "ACTIVE", latest_schedule_revision_id="s3", latest_revision_no=3
    )
    chosen = _summary(2)
    changes = ScheduleRestorePreview(changed_units=2)
    newest_released = EquipmentRelease(7, "s", "s3", datetime(2026, 10, 24))
    older_released = EquipmentRelease(7, "s", "s2", datetime(2026, 10, 24))

    def line(*, official: bool, release: EquipmentRelease | None) -> str:
        return restore_value_line(
            scenario, chosen, changes, official_scenario=official, release=release
        )

    assert line(official=True, release=newest_released).endswith(" · 공식 v8 지정")
    assert line(official=True, release=older_released).endswith(" · 공식 지정 안 함")
    assert line(official=True, release=None).endswith(" · 공식 v1 지정")
    assert "공식" not in line(official=False, release=newest_released)
    assert restore_button_help(scenario, chosen, changes, official_scenario=True).endswith(
        RESTORE_PUBLISH_HELP
    )
    assert RESTORE_PUBLISH_HELP not in restore_button_help(
        scenario, chosen, changes, official_scenario=False
    )
    assert "체크" not in RESTORE_PUBLISH_HELP


def test_the_tab_starts_a_new_scenario_from_an_old_revision(
    _shell: AppTest, tmp_path: Path
) -> None:
    """「여기서 새 시나리오」 는 최신이 아닌 리비전에서도 된다 — 새 시나리오 r1 은 그 리비전의
    일정이고 그 뒤 공통 대장에 든 호기는 일정 없음이다(값 줄이 수를 적는다)."""
    repository = _repository(tmp_path)
    _moved_on(repository)
    first = _revision_id(repository, 1)
    app = _scenario_tab(_shell)
    app.selectbox(key=REVISION_KEY).set_value(first)
    _ok(app.run())
    assert "새 설비 시나리오 r1 · 일정 없음 1대(r1 뒤에 든 호기 1대)" in _texts(app)

    app.text_input(key=CLONE_NAME_KEY).input("r1 가지")
    app.button(key=CLONE_BUTTON_KEY).click()
    _ok(app.run())

    assert any(
        "「운영 일정」 r1에서 설비 시나리오 「r1 가지」 r1을 만들었습니다" in text
        for text in _texts(app)
    )
    # 배치 차이가 없는 리비전에서 만든 시나리오의 완료 알림에는 가정 배치 줄이 없다.
    assert not any("함께 옮겼습니다" in text and "r1 가지" in text for text in _texts(app))
    branch = next(
        item for item in repository.list_equipment_scenarios() if item.scenario_name == "r1 가지"
    )
    copied = _session(repository, branch.equipment_scenario_id)
    assert copied.unscheduled_units == frozenset({"EQ-NEW"})
    assert _value_of(copied, "EQ-02", "Qual일정") == pd.Timestamp("2026-08-21")
    assert len(repository.list_schedule_revisions(OPERATIONS)) == 2


def test_the_picked_scenario_and_revision_survive_a_tab_and_a_page_round_trip(
    _shell: AppTest, tmp_path: Path
) -> None:
    """고른 설비 시나리오 · 리비전은 작업 대상이라 탭이 열린 회차에만 그려져도 세션에 남는다 — 다른
    탭 · 다른 화면에 다녀오면 그대로이고(설계 규칙 UI-STA-03 · 04), 다른 시나리오를 고르면 앞
    시나리오의 리비전이 남지 않고 그 시나리오 최신으로 간다(`prune_named_choice`)."""
    repository = _repository(tmp_path)
    setup = _clone(repository).equipment_scenario_id
    official = _session(repository)
    repository.save_equipment(
        _request(official, equipment=_set(official.equipment, "EQ-02", "Qual일정", "2027-01-01"))
    )
    older = repository.list_schedule_revisions(OPERATIONS)[-1].schedule_revision_id
    assert older != repository.list_schedule_revisions(OPERATIONS)[0].schedule_revision_id

    def tab_round_trip(app: AppTest) -> None:
        app.session_state[SCENARIO_MANAGEMENT_TABS_KEY] = CAPA_SCENARIO_TAB
        _ok(app.run())
        assert not [item for item in app.selectbox if item.key == REVISION_KEY]
        app.session_state[SCENARIO_MANAGEMENT_TABS_KEY] = EQUIPMENT_SCENARIO_TAB
        _ok(app.run())

    app = _equipment_section(_ok(_shell.run()))
    _ok(app.selectbox(key=SCENARIO_KEY).set_value(setup).run())
    tab_round_trip(app)
    assert app.selectbox(key=SCENARIO_KEY).value == setup

    _ok(app.selectbox(key=SCENARIO_KEY).set_value(OPERATIONS).run())
    _ok(app.selectbox(key=REVISION_KEY).set_value(older).run())
    tab_round_trip(app)
    assert app.selectbox(key=REVISION_KEY).value == older

    _ok(app.switch_page(AVAILABLE_EQUIPMENT_STATUS.path).run())
    _equipment_section(app)
    assert app.selectbox(key=SCENARIO_KEY).value == OPERATIONS
    assert app.selectbox(key=REVISION_KEY).value == older

    _ok(app.selectbox(key=SCENARIO_KEY).set_value(setup).run())
    assert (
        app.selectbox(key=REVISION_KEY).value
        == repository.list_schedule_revisions(setup)[0].schedule_revision_id
    )


def _go_away(app: AppTest) -> None:
    """다른 화면으로 간다 — 탭이 그려지지 않아 상자 칸이 빠진다."""
    _ok(app.switch_page(AVAILABLE_EQUIPMENT_STATUS.path).run())


def _latest(repository: DuckDBEquipmentRepository, scenario_id: str) -> str:
    return repository.list_schedule_revisions(scenario_id)[0].schedule_revision_id


def test_a_box_nobody_picked_follows_the_session_after_a_round_trip(
    _shell: AppTest, tmp_path: Path
) -> None:
    """탭을 열기만 한 상자는 기본값을 굳히지 않는다 — 다른 화면에서 저장해 세션이 새 리비전으로
    가면 리비전 상자가 그 최신으로, 사이드바에서 다른 시나리오를 올리면 시나리오 상자가 그
    시나리오로 간다. 옛 리비전이 남으면 「공식으로 지정」 이 고른 적 없는 리비전을 최신 위 공식으로
    올린다(설계 규칙 UI-STA-03 의 대상은 사용자가 건 조건이다, AGENTS 9장 씨앗 규칙)."""
    repository = _repository(tmp_path)
    setup = _clone(repository).equipment_scenario_id
    app = _equipment_section(_ok(_shell.run()))
    assert app.selectbox(key=SCENARIO_KEY).value == OPERATIONS
    assert app.selectbox(key=REVISION_KEY).value == _latest(repository, OPERATIONS)

    _go_away(app)
    _saved_elsewhere(repository, "EQ-02", "2027-01-01")
    clear_equipment_scenario_cache()
    _select(app, OPERATIONS, _latest(repository, OPERATIONS))
    _equipment_section(app)
    assert app.selectbox(key=SCENARIO_KEY).value == OPERATIONS
    assert app.selectbox(key=REVISION_KEY).value == _latest(repository, OPERATIONS)

    _go_away(app)
    _select(app, setup, _latest(repository, setup))
    _equipment_section(app)
    assert app.selectbox(key=SCENARIO_KEY).value == setup
    assert app.selectbox(key=REVISION_KEY).value == _latest(repository, setup)


def test_a_session_on_an_old_revision_still_opens_the_box_on_the_latest(
    _shell: AppTest, tmp_path: Path
) -> None:
    """리비전 상자의 기본은 올라와 있는 리비전이 아니라 그 시나리오 최신이다(Guide 「기본은
    최신」) — 사이드바에서 옛 리비전을 올리고 돌아와도 그렇다."""
    repository = _repository(tmp_path)
    older = _latest(repository, OPERATIONS)
    _saved_elsewhere(repository, "EQ-02", "2027-01-01")
    app = _equipment_section(_ok(_shell.run()))

    _go_away(app)
    _select(app, OPERATIONS, older)
    _equipment_section(app)
    assert app.selectbox(key=REVISION_KEY).value == _latest(repository, OPERATIONS)


def test_a_box_nobody_picked_takes_what_another_session_saved_on_return(
    _shell: AppTest, tmp_path: Path
) -> None:
    """세션이 그대로여도 고르지 않은 상자는 돌아왔을 때 그 시나리오 최신을 다시 본다 — 다른 세션이
    저장한 새 리비전으로. 고른 리비전은 세션이 그대로라 남는다."""
    repository = _repository(tmp_path)
    older = _latest(repository, OPERATIONS)
    _saved_elsewhere(repository, "EQ-02", "2027-01-01")
    app = _equipment_section(_ok(_shell.run()))
    picked_session = _latest(repository, OPERATIONS)
    _select(app, OPERATIONS, picked_session)
    _ok(app.run())

    _go_away(app)
    _saved_elsewhere(repository, "EQ-02", "2027-02-01")
    clear_equipment_scenario_cache()
    _equipment_section(app)
    assert app.selectbox(key=REVISION_KEY).value == _latest(repository, OPERATIONS)

    _ok(app.selectbox(key=REVISION_KEY).set_value(older).run())
    _go_away(app)
    _saved_elsewhere(repository, "EQ-02", "2027-03-01")
    clear_equipment_scenario_cache()
    _equipment_section(app)
    assert app.selectbox(key=REVISION_KEY).value == older


def test_a_picked_revision_gives_way_when_the_session_moves(
    _shell: AppTest, tmp_path: Path
) -> None:
    """고른 리비전은 올라와 있는 쌍이 그대로인 동안만 남는다(`REVISION_SEED_KEY` 와 같은 약속) —
    세션이 새 리비전으로 가면 상자가 최신으로 돌아와 다음 동작이 옛 고름에 걸리지 않는다."""
    repository = _repository(tmp_path)
    older = _latest(repository, OPERATIONS)
    _saved_elsewhere(repository, "EQ-02", "2027-01-01")
    app = _equipment_section(_ok(_shell.run()))
    _select(app, OPERATIONS, _latest(repository, OPERATIONS))
    _ok(app.run())
    _ok(app.selectbox(key=REVISION_KEY).set_value(older).run())

    _go_away(app)
    _saved_elsewhere(repository, "EQ-02", "2027-02-01")
    clear_equipment_scenario_cache()
    _select(app, OPERATIONS, _latest(repository, OPERATIONS))
    _equipment_section(app)
    assert app.selectbox(key=REVISION_KEY).value == _latest(repository, OPERATIONS)

    # 빈 상자가 다시 기본값으로 굳지 않았다 — 한 번 더 저장해도 그 최신을 따라간다.
    _go_away(app)
    _saved_elsewhere(repository, "EQ-02", "2027-03-01")
    clear_equipment_scenario_cache()
    _select(app, OPERATIONS, _latest(repository, OPERATIONS))
    _equipment_section(app)
    assert app.selectbox(key=REVISION_KEY).value == _latest(repository, OPERATIONS)


def test_a_picked_scenario_stays_while_the_session_only_moves_within_its_own_scenario(
    _shell: AppTest, tmp_path: Path
) -> None:
    """다른 시나리오를 살펴보던 고름은 세션 시나리오가 그대로인 동안 남는다 — 세션이 자기 시나리오
    안에서 새 리비전으로 간 것은 그 고름의 전제가 아니다. 세션이 다른 시나리오로 가면 시나리오
    상자가 세션을 따라가고 앞 고름은 되살아나지 않는다."""
    repository = _repository(tmp_path)
    setup = _clone(repository).equipment_scenario_id
    other = _clone(repository, name="다른 가정안").equipment_scenario_id
    app = _equipment_section(_ok(_shell.run()))
    _ok(app.selectbox(key=SCENARIO_KEY).set_value(setup).run())

    _go_away(app)
    _saved_elsewhere(repository, "EQ-02", "2027-01-01")
    clear_equipment_scenario_cache()
    _select(app, OPERATIONS, _latest(repository, OPERATIONS))
    _equipment_section(app)
    assert app.selectbox(key=SCENARIO_KEY).value == setup

    _go_away(app)
    _select(app, other, _latest(repository, other))
    _equipment_section(app)
    assert app.selectbox(key=SCENARIO_KEY).value == other
    assert app.selectbox(key=REVISION_KEY).value == _latest(repository, other)


def test_a_legacy_trace_warns_and_the_section_continues_writing(
    _shell: AppTest, tmp_path: Path
) -> None:
    """옛 배포가 0027 경계 뒤에 계약 v3 리비전을 남기면 설비 화면이 상태 알림(`SB-19`)을 낸다 —
    자리에는 경고 상자도 링크 단추도 그리지 않고(설계 규칙 UI-NTF-02), 그 줄의 「그 화면으로」 가
    시나리오 관리 「설비 시나리오」 탭을 연다. 그 탭의 「이대로 이어 쓰기」 뒤에는 경고가 걷힌다."""
    import duckdb

    repository = _repository(tmp_path)
    with duckdb.connect(str(repository.database_path)) as connection:
        connection.execute(
            """
            INSERT INTO equipment_ops.revision (
                revision_id, revision_no, note, baseline_hash, schedule_hash, equipment_hash,
                downtime_hash, equipment_contract_version
            ) VALUES ('old-deploy', 2, '옛 배포', 'b', 's', 'e', 'd', 3)
            """
        )
    assert repository.legacy_trace_count() == 1
    app = _ok(_shell.run())
    _ok(app.switch_page(AVAILABLE_EQUIPMENT_STATUS.path).run())
    assert not any("옛 배포로 저장한 설비 리비전" in str(item.value) for item in app.warning)
    (trace,) = [note for note in alert_notes(app) if note.get("code") == "SB-19"]
    assert trace["active"] is True and trace["level"] == "action"
    assert "옛 배포로 저장한 설비 리비전 1개" in trace["full"]
    assert "시나리오 관리 › 설비 시나리오의 「이대로 이어 쓰기」" in trace["full"]
    # 「그 화면으로」 는 시나리오 관리 「설비 시나리오」 탭이다 — 자리에는 그리로 가는 단추가 없다.
    assert (trace["page"], trace["href"], trace["tab"]) == (
        tab_label(SCENARIO_MANAGEMENT),
        SCENARIO_MANAGEMENT.href,
        tab_name(EQUIPMENT_SCENARIO_TAB),
    )
    assert not any("이어 쓰기" in str(button.label) for button in app.button)
    _equipment_section(app)
    # 이 칸은 값 한 줄이다 — 바로 아래 단추를 가리키는 긴 글(저장 거부 · 알림 전문)은 세우지 않고,
    # 복원이 먼저라는 말과 되돌릴 수 없다는 말은 단추 풍선이 누르기 전에 한다.
    assert not any("옛 배포로 저장한 설비 리비전" in str(item.value) for item in app.warning)
    assert any("옛 배포 리비전 1개 · 설비 저장 막힘" in str(item.value) for item in app.caption)
    assert not any("되돌릴 수 없습니다" in str(item.value) for item in app.caption)

    # 되돌릴 수 없는 쓰기라 확인 체크를 켜야 단추가 선다. 체크 글은 빠지는 호기 수를 말한다(새
    # 판에서 만든 두 호기 — 옛 배포 리비전 r2 는 비어 있다).
    locked = app.button(key=CONTINUE_BUTTON_KEY)
    assert locked.disabled
    assert str(locked.help).startswith(CONFIRM_LOCKED_HELP)
    assert "이어 쓰기는 되돌릴 수 없습니다" in str(locked.help)
    confirm = next(box for box in app.checkbox if "이대로 이어 씁니다" in str(box.label))
    assert "옛 배포 리비전 r2를 공통 대장 최신으로" in str(confirm.label)
    assert "호기 2대가 그 리비전에 없어 모든 설비 시나리오에서 빠지고" in str(confirm.label)
    confirm.check()
    _ok(app.run())
    # 체크를 켜면 잠긴 까닭은 빠지고 되돌릴 수 없다는 말만 남는다.
    assert app.button(key=CONTINUE_BUTTON_KEY).help == CONTINUE_BUTTON_HELP
    app.button(key=CONTINUE_BUTTON_KEY).click()
    _ok(app.run())
    assert repository.legacy_trace_count() == 0
    assert not any("옛 배포 리비전 1개" in str(item.value) for item in app.caption)


def test_the_capa_route_from_the_popup_lands_on_the_capa_tab(_shell: AppTest) -> None:
    """설비 시나리오 탭을 본 세션(탭 기억 칸이 그 탭)이 다른 화면 팝업의 「시나리오 관리에서 이름
    바꾸기」 를 누르면 Capa 시나리오 탭이 열린다 — 기억된 탭 그대로면 설비 시나리오 이름 칸에
    닿는다(설계 규칙 UI-NAV-01)."""
    app = _ok(_shell.run())
    app.session_state[remembered_tab_key(SCENARIO_MANAGEMENT_TABS_KEY)] = EQUIPMENT_SCENARIO_TAB
    app.button(key=SCENARIO_FIELD_KEY).click()
    _ok(app.run())
    next(item for item in app.button if item.label == "시나리오 관리에서 이름 바꾸기").click()
    _ok(app.run())

    assert app.session_state[remembered_tab_key(SCENARIO_MANAGEMENT_TABS_KEY)] == (
        CAPA_SCENARIO_TAB
    )
    assert not any("올라와 있음" in item.value.columns for item in app.dataframe)
    assert "목록 관리" in app.segmented_control(key="scenario_page_mode").options
    assert SCENARIO_DIALOG_KEY not in app.session_state  # 옮기면 팝업은 닫힌다


def test_an_unmergeable_legacy_trace_opens_the_screens_without_schedules_and_says_restore(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """옛 배포 리비전이 공식 일정과도 합쳐지지 않으면 설비 화면이 「준비하지 못했습니다」 로 멈추지
    않고 공통만 읽어 **일정 없이** 연다(배지 「일정 없이 엶」·알림). 설비 시나리오 탭은 이어 쓰기
    단추 대신 그 까닭과 백업 복원을 말하고, Space 도 열린다(편집 잠금)."""
    from test_equipment_migration_0027_scenarios import build_legacy_database
    from test_equipment_scenario_repository import _add_unmergeable_trace

    import capa_simulation.components.horizontal_scrollbar as horizontal_scrollbar
    import capa_simulation.components.intro_overlay as intro_overlay
    import capa_simulation.components.intro_summary as intro_summary
    import capa_simulation.settings as settings

    path = tmp_path / "equipment.duckdb"
    build_legacy_database(path)
    repository = DuckDBEquipmentRepository(path)
    repository.initialize()
    _add_unmergeable_trace(repository)
    monkeypatch.setattr(settings, "DUCKDB_PATH", tmp_path / "scenario.duckdb")
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", path)
    monkeypatch.setattr(horizontal_scrollbar, "render_horizontal_scrollbar", lambda *a, **k: None)
    monkeypatch.setattr(intro_overlay, "render_intro_overlay", lambda: None)
    monkeypatch.setattr(intro_summary, "_SUMMARY", lambda **kwargs: None)
    app = _ok(AppTest.from_file(str(APP_PATH), default_timeout=300).run())

    _ok(app.switch_page(AVAILABLE_EQUIPMENT_STATUS.path).run())
    # 흔적 · 일정 없이 엶은 상태 알림(`SB-19` · `SB-20`)이다 — 자리에는 그리지 않는다.
    texts = (
        _texts(app)
        + [str(item.value) for item in app.sidebar.warning]
        + [str(note.get("full", "")) for note in alert_notes(app) if note.get("active")]
    )
    assert not any("준비하지 못했습니다" in text for text in texts)
    assert any("일정 없이 열었습니다" in text for text in texts)
    # 「그 화면으로」 는 어느 화면에서 내도 시나리오 관리 「설비 시나리오」 탭이다(`SB-19` 와 같다).
    unmerged = active_state(app, "SB-20") or {}
    assert (unmerged.get("page"), unmerged.get("href"), unmerged.get("tab")) == (
        tab_label(SCENARIO_MANAGEMENT),
        SCENARIO_MANAGEMENT.href,
        "설비 시나리오",
    )
    assert any("옛 배포로 저장한 설비 리비전 1개" in text for text in texts)
    field = _field(app)
    assert field is not None and field.label == "운영 일정"
    assert any("일정 없이 엶" in str(item.value) for item in app.sidebar.caption)

    # 시나리오 관리 「설비 시나리오」 탭 — 사이드바 줄이 없어 시나리오 표 「올라와 있음」 칸과 세션
    # 알림이 대신한다.
    _equipment_section(app)
    texts = _texts(app)
    assert _loaded(app)[0::2] == ("운영 일정", "● 일정 없이 엶")
    assert any("일정 없이 열었습니다" in text for text in texts)
    assert (active_state(app, "SB-20") or {}).get("tab") == "설비 시나리오"
    # 자리에는 표지 한 마디, 까닭은 꺼진 단추 풍선이다(검수표 11/02 equip-44 와 같은 꼴).
    assert CONTINUE_BLOCKED_LINE in texts
    assert not any("이어 쓸 수 없습니다" in text for text in texts)
    blocked = next(button for button in app.button if button.key == CONTINUE_BUTTON_KEY)
    assert blocked.disabled
    assert "이어 쓸 수 없습니다" in str(blocked.help) and "백업을 복원하세요" in str(blocked.help)

    _ok(app.switch_page(SPACE_STATUS.path).run())
    assert not any("준비하지 못했습니다" in text for text in _texts(app))


def _saved_by_app() -> None:
    import streamlit as st

    from capa_simulation.components.equipment_save_fields import (
        render_saved_by_field,
        saved_by_from_state,
    )

    st.session_state["before"] = saved_by_from_state("space_test")
    render_saved_by_field("space_test")
    st.session_state["after"] = saved_by_from_state("space_test")


def test_the_space_layout_save_reads_its_saver_from_the_session() -> None:
    """Space 「배치 저장」 은 단추 콜백이라 저장자 칸 값을 세션에서 읽는다 — 칸이 없으면 None,
    적으면 앞뒤 공백을 뗀 값. 저장 자리에는 체크가 없다(검수표 11/02 equip-13)."""
    app = AppTest.from_function(_saved_by_app).run()
    assert app.session_state["before"] is None
    assert not list(app.checkbox)
    app.text_input(key="space_test_saved_by").input(" 홍길동 ")
    app.run()
    assert app.session_state["after"] == "홍길동"


def test_the_layout_editor_turns_off_only_the_new_unit_form_when_asked() -> None:
    """공식 발행 쌍이지만 낡은 세션 — 새 호기 폼(「+ 호기 추가」)만 끄고 까닭을 풍선으로 보인다.
    잠금은 회차마다 받은 값대로 켜고 끈다(`lockNewUnitToggle` — 다시 켜지는지는
    `test_space_layout_overlay_page.test_the_editor_locks_follow_each_run_and_come_back_off`)."""
    editor = (
        PROJECT_ROOT
        / "src"
        / "capa_simulation"
        / "components"
        / "space_layout_editor_assets"
        / "editor.js"
    ).read_text(encoding="utf-8")
    assert "lockNewUnitToggle(addToggle, addForm, NEW_UNIT.disabled)" in editor
    assert "toggle.disabled = Boolean(reason)" in editor
    assert "if (NEW_UNIT.disabled) return" in editor


def test_the_paste_preview_splits_common_and_scenario_cells(tmp_path: Path) -> None:
    """붙여넣기 미리보기는 바뀐 칸을 공통·시나리오로 가르고 새 호기·새 비가동(함께 넣기 후보)을
    센다."""
    from test_equipment_scenario_repository import _with_downtime

    from capa_simulation.components.equipment_data_workspace import paste_split_summary

    saved = _session(_seeded(tmp_path))
    source = (saved.baseline, saved.equipment, saved.downtime)
    assert paste_split_summary(source, source) is None

    master = _set(saved.equipment, "EQ-01", "담당자", "새 담당")
    master = _set(master, "EQ-02", "Qual일정", "2026-09-30")
    master = _set(master, "EQ-02", "시나리오 메모", "셋업 메모")
    master = _with_unit(master, "EQ-NEW", 70)
    downtime = _with_downtime(saved.downtime, "EQ-02", "PM", "2026-09-01")

    assert paste_split_summary(source, (saved.baseline, master, downtime)) == (
        "공통 칸 1 · 시나리오 칸 2 바뀜 · 새 호기 1 · 새 비가동 1"
    )
