# Purpose: 같은 시나리오의 나중 저장이 불러올 때 본 최신과 지금 최신을 견줘 거절되는지 고정한다.

"""같은 시나리오 동시 저장(`save_revision(expected_active_revision_id=…)`).

화면은 불러올 때 본 그 시나리오의 최신 리비전 id 를 세션에 두고(`scenario_activation.
SEEN_LATEST_REVISION_KEY` — `write_guard` 본 값 길) 「신규 리비전 저장」 이 저장소에 넘긴다.
저장소는 쓰기 잠금 안에서 지금 최신과 다르면 아무것도 쓰지 않고 `ScenarioRevisionConflict` 를
올린다.

- 대조는 부모와 최신을 견주지 않는다 — 옛 리비전을 일부러 불러와도 그때 본 최신이 지금과 같으면
  지난다(바꾼 것 없는 저장 I5 는 그대로). 내용 견주기(`skip_unchanged`)보다 먼저다.
- None 이면 대조하지 않는다(공식버전 자동 갱신 · 시험의 길).
- 여는 길의 스냅샷은 머리(최신 리비전)를 캐시 칸에서 꺼내지 않고 새로 읽는다 — 캐시 칸이 옛
  머리를 들고 있어도 본 최신은 지금 최신이다. 부트스트랩처럼 일부러 고르지 않은 열기도 여는 순간의
  머리를 본 최신으로 적는다.
- 활성화는 본 최신을 표 · 활성 키를 다 올린 뒤에 적는다 — 그 앞에서 끊기면 본 최신은 앞 값이다.
- 화면은 거절을 알림창 · Alarm 에 내고 편집 · 리비전명 · 메모를 세션에 남긴다. 제 저장이 활성화
  전에 끊긴 세션의 다음 누름은 제 저장 위에서 견준다(남의 저장으로 거절하지 않는다).

시험 견본은 내장 합성 시드(DEMO)다.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import pytest
from alert_marks import flashed, infos, successes
from streamlit.testing.v1 import AppTest
from test_revision_save_unchanged import _created, _loaded, _preset

import capa_simulation.components.scenario_status as scenario_status
import capa_simulation.scenario_activation as scenario_activation
from capa_simulation import settings
from capa_simulation.components.capacity_gate import GateVerdict
from capa_simulation.persistence import cache as scenario_cache
from capa_simulation.persistence.repository import (
    REVISION_CONFLICT_MESSAGE,
    DuckDBScenarioRepository,
    RevisionUnchanged,
    ScenarioRevisionConflict,
    revision_unchanged_message,
)
from capa_simulation.scenario_activation import (
    ACTIVE_PERSISTED_REVISION_ID_KEY,
    ACTIVE_PERSISTED_SCENARIO_ID_KEY,
    SEEN_LATEST_REVISION_KEY,
)
from capa_simulation.scenario_state import ACTIVE_SCENARIO_KEY


def _edited(repository: DuckDBScenarioRepository, revision_id: str, amount: float) -> Any:
    tables = _loaded(repository, revision_id)
    tables["RQ_PKG_PLAN"] = tables["RQ_PKG_PLAN"].assign(생산수량=amount)
    return tables


def _active_id(repository: DuckDBScenarioRepository, scenario_id: str) -> str:
    return next(
        item.active_revision_id
        for item in repository.list_scenarios(include_archived=True)
        if item.scenario_id == scenario_id
    )


def test_a_later_save_from_the_same_latest_is_refused_and_writes_nothing(tmp_path: Path) -> None:
    """A · B 가 같은 최신 r1 에서 출발 — A 가 먼저 저장하면 B 의 저장은 쓰지 않고 거절된다."""
    repository, created = _created(tmp_path)
    scenario_id = created.scenario.scenario_id
    seen = created.revision.revision_id
    first = repository.save_revision(
        scenario_id,
        _edited(repository, seen, 201.0),
        _preset(),
        revision_name="A 의 저장",
        parent_revision_id=seen,
        expected_active_revision_id=seen,
    )

    with pytest.raises(ScenarioRevisionConflict) as raised:
        repository.save_revision(
            scenario_id,
            _edited(repository, seen, 302.0),
            _preset(),
            revision_name="B 의 저장",
            parent_revision_id=seen,
            expected_active_revision_id=seen,
            skip_unchanged=True,
        )

    assert str(raised.value) == REVISION_CONFLICT_MESSAGE
    assert raised.value.latest_revision_id == first.revision.revision_id
    assert raised.value.latest_revision_no == 2
    assert [item.revision_no for item in repository.list_revisions(scenario_id)] == [2, 1]
    assert _active_id(repository, scenario_id) == first.revision.revision_id


def test_an_old_revision_loaded_while_the_latest_stands_still_saves(tmp_path: Path) -> None:
    """옛 r1 을 일부러 불러와도 그때 본 최신(r2)이 지금 최신이면 저장된다 — 부모와 최신을 견주지
    않는다."""
    repository, created = _created(tmp_path)
    scenario_id = created.scenario.scenario_id
    old = created.revision.revision_id
    latest = repository.save_revision(
        scenario_id, _edited(repository, old, 201.0), _preset(), revision_name="r2"
    )

    restored = repository.save_revision(
        scenario_id,
        _loaded(repository, old),
        repository.load_revision_preset(old),
        revision_name="r1 되살림",
        parent_revision_id=old,
        expected_active_revision_id=latest.revision.revision_id,
        skip_unchanged=True,
    )

    assert restored.revision.revision_no == 3
    assert restored.revision.parent_revision_id == old


def test_without_an_expected_latest_nothing_is_compared(tmp_path: Path) -> None:
    """None 은 대조하지 않는다 — 자동 갱신 · 시험처럼 화면 밖에서 부르는 길은 그대로다."""
    repository, created = _created(tmp_path)
    scenario_id = created.scenario.scenario_id
    old = created.revision.revision_id
    repository.save_revision(
        scenario_id, _edited(repository, old, 201.0), _preset(), revision_name="r2"
    )

    saved = repository.save_revision(
        scenario_id,
        _edited(repository, old, 302.0),
        _preset(),
        revision_name="대조 없는 저장",
        parent_revision_id=old,
    )

    assert saved.revision.revision_no == 3


def test_the_latest_check_comes_before_the_unchanged_check(tmp_path: Path) -> None:
    """최신과 같은 내용이어도 본 최신이 낡았으면 「바뀐 것이 없습니다」 가 아니라 거절이다."""
    repository, created = _created(tmp_path)
    scenario_id = created.scenario.scenario_id
    old = created.revision.revision_id
    latest = repository.save_revision(
        scenario_id, _edited(repository, old, 201.0), _preset(), revision_name="r2"
    )
    same_as_latest = _loaded(repository, latest.revision.revision_id)

    with pytest.raises(ScenarioRevisionConflict):
        repository.save_revision(
            scenario_id,
            same_as_latest,
            repository.load_revision_preset(latest.revision.revision_id),
            revision_name="낡은 본 최신",
            expected_active_revision_id=old,
            skip_unchanged=True,
        )
    with pytest.raises(RevisionUnchanged):
        repository.save_revision(
            scenario_id,
            same_as_latest,
            repository.load_revision_preset(latest.revision.revision_id),
            revision_name="지금 본 최신",
            expected_active_revision_id=latest.revision.revision_id,
            skip_unchanged=True,
        )
    assert len(repository.list_revisions(scenario_id)) == 2


# --- 여는 길 머리 · 화면(두 세션) — 진짜 저장소 · 활성화 · 캐시 경계 ---------------------------


@pytest.fixture(autouse=True)
def _clean_caches(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """바깥 환경의 스위치가 결과를 뒤집지 않게 지우고(= 기본 켬), 공용 캐시를 비운다."""
    monkeypatch.delenv(settings.SHARE_SESSION_TABLES_ENV, raising=False)
    scenario_cache.clear_scenario_repository()
    yield
    scenario_cache.clear_scenario_repository()


def _seeded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, str, str]:
    """내장 합성 시드의 공식 r1 이 선 새 DB — (경로, 시나리오 id, r1). 파일 이름은 시험마다 새로
    짓는다(저장소 캐시의 열쇠가 경로다)."""
    from capa_simulation.application_bootstrap import ensure_initial_scenario
    from capa_simulation.services import builtin_seed
    from capa_simulation.services.builtin_seed import load_builtin_display_order

    monkeypatch.setattr(
        builtin_seed, "LOCAL_DISPLAY_ORDER_CSV_PATH", tmp_path / "none" / "RQ_DISPLAY_ORDER.csv"
    )
    database_path = tmp_path / f"scenario-{uuid4().hex}.duckdb"
    repository = DuckDBScenarioRepository(database_path)
    repository.initialize()
    repository.initialize_global_display_order(load_builtin_display_order())
    release = ensure_initial_scenario(repository).release
    assert release is not None
    return database_path, release.scenario_id, release.revision_id


@pytest.mark.parametrize("shared", [True, False])
def test_the_opening_loader_reads_the_head_now_not_from_the_cached_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, shared: bool
) -> None:
    """r1 스냅샷이 캐시 칸에 든 뒤 r2 가 저장돼도, 다시 연 r1 의 머리는 지금 최신 r2 다."""
    if not shared:
        monkeypatch.setenv(settings.SHARE_SESSION_TABLES_ENV, "off")
    database_path, scenario_id, first = _seeded(tmp_path, monkeypatch)
    opened = scenario_cache.load_scenario_snapshot_for_activation(str(database_path), first)
    assert opened.scenario.active_revision_id == first
    repository = scenario_cache.get_scenario_repository(str(database_path))
    tables = {name: frame.copy() for name, frame in _loaded(repository, first).items()}
    second = repository.save_revision(scenario_id, tables, opened.preset, revision_name="r2")

    again = scenario_cache.load_scenario_snapshot_for_activation(str(database_path), first)

    assert again.revision.revision_id == first
    assert again.scenario.active_revision_id == second.revision.revision_id
    assert again.scenario.active_revision_no == 2


# 진짜 사이드바 팝업 — 시드 공식 r1 을 부트스트랩하고, `test_factor` 가 있으면 생산 계획을 그만큼
# 곱한 편집을 적용한 뒤 줄과 팝업을 그린다(`app.py` 와 같은 차례).
SCRIPT = """
from pathlib import Path

import pandas as pd
import streamlit as st

import capa_simulation.components.scenario_status as target
import capa_simulation.settings as settings
from capa_simulation.scenario_activation import bootstrap_latest_official_scenario
from capa_simulation.scenario_preset_state import apply_pending_scenario_preset
from capa_simulation.scenario_state import apply_table_updates, scenario_table

original = settings.DUCKDB_PATH
settings.DUCKDB_PATH = Path(st.session_state["test_database_path"])
try:
    bootstrap_latest_official_scenario(str(settings.DUCKDB_PATH))
    apply_pending_scenario_preset()
    factor = st.session_state.pop("test_factor", None)
    if factor is not None:
        active = st.session_state["active_scenario"]
        plan = scenario_table(active, "RQ_PKG_PLAN").copy()
        plan["생산수량"] = pd.to_numeric(plan["생산수량"], errors="coerce") * factor
        apply_table_updates(active, {"RQ_PKG_PLAN": plan})
    target.render_scenario_field()
    if target.scenario_dialog_is_open():
        target.show_scenario_dialog(None)
finally:
    settings.DUCKDB_PATH = original
"""


@pytest.fixture
def allowed_gate() -> Iterator[None]:
    """계산 검사는 따로 검증한다(`test_capacity_gate.py`) — 여기서는 늘 지나게 둔다."""
    with patch.object(
        scenario_status, "revision_save_verdict", lambda *_args, **_kwargs: GateVerdict(True)
    ):
        yield


def _ok(app: AppTest) -> AppTest:
    assert not app.exception, [item.message for item in app.exception]
    return app


def _session(database_path: Path, *, factor: float | None = None) -> AppTest:
    app = AppTest.from_string(SCRIPT, default_timeout=120)
    app.session_state["test_database_path"] = str(database_path)
    app = _ok(app.run())
    if factor is not None:
        app.session_state["test_factor"] = factor
        app = _ok(app.run())
    return app


def _save(app: AppTest, name: str, note: str = "") -> AppTest:
    """줄을 눌러 팝업을 열고(미저장이면 저장 구획으로 열린다) 이름 · 메모를 적어 저장한다."""
    if not _dialog_open(app):
        app = _ok(app.button(key=scenario_status.SCENARIO_FIELD_KEY).click().run())
    generation = _generation(app)
    suffix = "" if generation == 0 else f"__g{generation}"
    app.text_input(key=scenario_status.SAVE_REVISION_NAME_KEY + suffix).set_value(name)
    app.text_area(key=scenario_status.SAVE_REVISION_NOTE_KEY + suffix).set_value(note)
    app = _ok(app.run())
    save = next(button for button in app.button if button.label == "신규 리비전 저장")
    return _ok(save.click().run())


def _generation(app: AppTest) -> int:
    """저장 구획 칸의 key 세대 — 성공한 저장마다 하나씩 오르고 처음에는 칸이 없다(0)."""
    key = scenario_status.SAVE_FORM_GENERATION_KEY
    return int(app.session_state[key]) if key in app.session_state else 0


def _dialog_open(app: AppTest) -> bool:
    return scenario_status.SCENARIO_DIALOG_KEY in app.session_state and bool(
        app.session_state[scenario_status.SCENARIO_DIALOG_KEY]
    )


def test_a_second_session_from_the_same_latest_is_refused_and_keeps_its_edits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, allowed_gate: None
) -> None:
    """두 세션이 같은 최신 r1 에서 편집 — A 가 먼저 저장하면 B 의 저장은 쓰지 않고 알림창 · Alarm 에
    거절을 낸다. B 의 편집 · 리비전명 · 메모는 세션에 남고 팝업도 열린 채다."""
    database_path, scenario_id, first = _seeded(tmp_path, monkeypatch)
    session_a = _session(database_path, factor=1.5)
    session_b = _session(database_path, factor=0.5)
    assert session_b.session_state[SEEN_LATEST_REVISION_KEY] == (scenario_id, first)

    session_a = _save(session_a, "A 의 편집")
    repository = DuckDBScenarioRepository(database_path)
    assert [item.revision_no for item in repository.list_revisions(scenario_id)] == [2, 1]

    edited = session_b.session_state[ACTIVE_SCENARIO_KEY]
    token = edited["content_token"]
    session_b = _save(session_b, "B 의 편집", "B 의 메모")

    assert [str(note.value) for note in flashed(session_b, "error")] == [REVISION_CONFLICT_MESSAGE]
    assert not successes(session_b)
    assert [item.revision_no for item in repository.list_revisions(scenario_id)] == [2, 1]
    kept = session_b.session_state[ACTIVE_SCENARIO_KEY]
    assert kept["content_token"] == token
    assert kept["revision"] != session_b.session_state["active_persisted_session_revision"]
    assert session_b.session_state[ACTIVE_PERSISTED_REVISION_ID_KEY] == first
    assert session_b.session_state[ACTIVE_PERSISTED_SCENARIO_ID_KEY] == scenario_id
    assert _generation(session_b) == 0
    assert _dialog_open(session_b)
    assert session_b.text_input(key=scenario_status.SAVE_REVISION_NAME_KEY).value == "B 의 편집"
    assert session_b.text_area(key=scenario_status.SAVE_REVISION_NOTE_KEY).value == "B 의 메모"


def test_a_session_opened_on_the_old_official_after_another_save_saves_past_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, allowed_gate: None
) -> None:
    """A 가 r2 를 저장한 뒤 새로 연 세션 C 는 옛 공식 r1 을 (캐시 칸에서) 부트스트랩해도 본 최신이
    여는 순간의 머리 r2 다 — C 의 저장은 지나 부모 r1 인 r3 이 선다(r2 의 변경은 r3 에 없다)."""
    database_path, scenario_id, first = _seeded(tmp_path, monkeypatch)
    session_a = _save(_session(database_path, factor=1.5), "A 의 편집")
    repository = DuckDBScenarioRepository(database_path)
    second = repository.list_revisions(scenario_id)[0]
    assert second.revision_no == 2

    session_c = _session(database_path, factor=0.5)
    assert session_c.session_state[ACTIVE_PERSISTED_REVISION_ID_KEY] == first
    assert session_c.session_state[SEEN_LATEST_REVISION_KEY] == (scenario_id, second.revision_id)
    session_c = _save(session_c, "C 의 편집")

    assert not flashed(session_c, "error")
    revisions = repository.list_revisions(scenario_id)
    assert [item.revision_no for item in revisions] == [3, 2, 1]
    assert revisions[0].parent_revision_id == first
    assert session_a.session_state[SEEN_LATEST_REVISION_KEY] == (scenario_id, second.revision_id)


def test_a_save_cut_before_activation_is_not_refused_as_someone_elses_on_the_next_press(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, allowed_gate: None
) -> None:
    """제 저장이 쓴 뒤 활성화 전에 끊기면 본 최신은 그대로다 — 다시 누른 저장은 제 저장
    짝(`own_save_marks`)으로 그 위에서 견준다. 「다른 사람이 먼저」 가 아니다 — 같은 내용이면 「바뀐
    것이 없습니다」, 그 사이 더 고친 편집이면 쓰인다."""
    database_path, scenario_id, first = _seeded(tmp_path, monkeypatch)
    real = scenario_activation.activate_saved_revision
    attempts: list[int] = []

    def flaky(snapshot: Any) -> Any:
        attempts.append(1)
        if len(attempts) == 1:
            raise RuntimeError("활성화 실패 대역")
        return real(snapshot)

    session = _session(database_path, factor=1.5)
    with patch.object(scenario_status, "activate_saved_revision", flaky):
        session = _save(session, "끊긴 저장")
        assert session.session_state[SEEN_LATEST_REVISION_KEY] == (scenario_id, first)
        session = _save(session, "같은 내용 다시")
        assert not flashed(session, "error")
        assert [str(note.value) for note in infos(session)] == [revision_unchanged_message(2)]
        session.session_state["test_factor"] = 2.0
        session = _save(_ok(session.run()), "더 고친 저장")

    assert not flashed(session, "error")
    repository = DuckDBScenarioRepository(database_path)
    assert [item.revision_no for item in repository.list_revisions(scenario_id)] == [3, 2, 1]
    assert session.session_state[SEEN_LATEST_REVISION_KEY][0] == scenario_id
    assert (
        session.session_state[SEEN_LATEST_REVISION_KEY][1]
        == session.session_state[ACTIVE_PERSISTED_REVISION_ID_KEY]
    )


# 활성화 두 길이 무엇을 본 최신으로 적는가 — 머리가 그 리비전보다 새 저장을 가리키는 스냅샷을 준다.
ACTIVATE_SCRIPT = """
from dataclasses import replace
from pathlib import Path

import streamlit as st

from capa_simulation.persistence.repository import DuckDBScenarioRepository
from capa_simulation.scenario_activation import activate_persisted_snapshot, activate_saved_revision

repository = DuckDBScenarioRepository(Path(st.session_state["test_database_path"]))
snapshot = repository.load_revision(st.session_state["test_revision_id"])
head = replace(snapshot.scenario, active_revision_id="DEMO-LATER-SAVE")
moved = replace(snapshot, scenario=head)
if st.session_state["test_path"] == "open":
    activate_persisted_snapshot(moved)
else:
    activate_saved_revision(moved)
"""


@pytest.mark.parametrize(("path", "seen"), [("open", "DEMO-LATER-SAVE"), ("saved", None)])
def test_opening_takes_the_head_and_an_own_save_takes_the_written_revision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path: str, seen: str | None
) -> None:
    """여는 길은 스냅샷 머리(열 때 새로 읽은 최신)를, 제 저장 뒤에는 방금 쓴 리비전을 적는다 —
    저장의 스냅샷 머리는 쓰기 트랜잭션 뒤에 읽어 그 사이 남의 저장일 수 있다."""
    database_path, scenario_id, first = _seeded(tmp_path, monkeypatch)
    app = AppTest.from_string(ACTIVATE_SCRIPT, default_timeout=120)
    app.session_state["test_database_path"] = str(database_path)
    app.session_state["test_revision_id"] = first
    app.session_state["test_path"] = path
    app = _ok(app.run())

    assert app.session_state[SEEN_LATEST_REVISION_KEY] == (scenario_id, seen or first)


# 같은 리비전을 두 번 연다 — 둘째는 머리가 더 새 저장을 가리키는 스냅샷이고 표를 올리다 끊긴다.
INTERRUPTED_SCRIPT = """
from dataclasses import replace
from pathlib import Path

import streamlit as st

from capa_simulation.persistence.repository import DuckDBScenarioRepository
from capa_simulation.scenario_activation import activate_persisted_snapshot

repository = DuckDBScenarioRepository(Path(st.session_state["test_database_path"]))
snapshot = repository.load_revision(st.session_state["test_revision_id"])
if st.session_state.get("test_moved"):
    snapshot = replace(
        snapshot, scenario=replace(snapshot.scenario, active_revision_id="DEMO-LATER-SAVE")
    )
try:
    activate_persisted_snapshot(snapshot)
except RuntimeError as exc:
    st.session_state["test_cut"] = str(exc)
"""


def test_an_activation_cut_while_raising_the_tables_keeps_the_earlier_seen_latest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """활성화가 표를 올리다 끊기면 본 최신은 앞 활성화의 값 그대로다 — 본 최신을 표 · 활성 키보다
    먼저 적으면 옛 편집을 든 세션이 새 머리를 본 최신으로 들어 남의 저장을 덮는다."""
    database_path, scenario_id, first = _seeded(tmp_path, monkeypatch)
    app = AppTest.from_string(INTERRUPTED_SCRIPT, default_timeout=120)
    app.session_state["test_database_path"] = str(database_path)
    app.session_state["test_revision_id"] = first
    app = _ok(app.run())
    assert app.session_state[SEEN_LATEST_REVISION_KEY] == (scenario_id, first)

    def cut(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("활성화 끊김 대역")

    monkeypatch.setattr(scenario_activation, "activate_persisted_reference_tables", cut)
    app.session_state["test_moved"] = True
    app = _ok(app.run())

    assert app.session_state["test_cut"] == "활성화 끊김 대역"
    assert app.session_state[SEEN_LATEST_REVISION_KEY] == (scenario_id, first)


def test_the_save_base_follows_only_an_own_save_from_the_same_seen_latest() -> None:
    """대조 값은 본 최신이고, 그 본 최신에서 이 세션이 쓴 짝이 있을 때만 방금 쓴 리비전이다."""
    assert scenario_status.revision_save_base("seen", {}) == "seen"
    marks: dict[str, Any] = {scenario_status.REVISION_SAVE_NAME: ("seen", "own")}
    assert scenario_status.revision_save_base("seen", marks) == "own"
    marks = {scenario_status.REVISION_SAVE_NAME: ("other", "own")}
    assert scenario_status.revision_save_base("seen", marks) == "seen"
