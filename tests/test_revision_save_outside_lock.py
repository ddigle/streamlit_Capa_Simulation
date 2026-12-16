# Purpose: 바꾼 것 없는 저장의 내용 견주기는 잠금 밖, 잠금 안은 최신 id 대조만임을 본다.

"""`DuckDBScenarioRepository.save_revision(..., skip_unchanged=True)` 의 견주기 자리.

견주기(`_same_revision_content`)는 저장된 지문이 다르면 최신 리비전 14표를 DB 에서 다시 읽고 지문을
짓는다. 그것을 쓰기 잠금 안에서 하면 그동안 모든 세션의 저장 · VOC · 동기화 스냅샷이 줄을 선다. 이제
잠금 **밖에서** 지금 최신 리비전과 견주고, 잠금 안에서는 그 리비전이 아직 최신인지만 본다 — 리비전
내용(14표 · 프리셋 · 가상 제품 이력)은 쓴 뒤 바뀌지 않는다. 그 사이 다른 저장이 끼어 최신이
바뀌었으면 잠금 안에서 지금처럼 다시 견준다. 밖의 견주기가 실패해도 잠금 안 길이 같은 판정 · 같은
오류를 낸다.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import pytest
from test_revision_save_unchanged import _created, _loaded, _preset

from capa_simulation.persistence import repository
from capa_simulation.persistence._sql_helpers import connect, load_frame
from capa_simulation.persistence.models import ScenarioSnapshot
from capa_simulation.persistence.repository import (
    DuckDBScenarioRepository,
    RevisionUnchanged,
    ScenarioRevisionConflict,
)


@dataclass
class _Watch:
    """`_same_revision_content` · `load_frame` 가 불린 때 쓰기 잠금을 쥐고 있었는지 적는다."""

    verdicts: list[bool] = field(default_factory=list)
    loads: list[bool] = field(default_factory=list)


def _watch(
    monkeypatch: pytest.MonkeyPatch,
    *,
    after_outside: Callable[[], None] | None = None,
    fail_outside: BaseException | None = None,
) -> _Watch:
    watch = _Watch()
    verdict = repository._same_revision_content
    load = load_frame

    def watched_verdict(*args: Any, **kwargs: Any) -> int | None:
        locked = repository._WRITE_LOCK._is_owned()  # type: ignore[attr-defined]
        watch.verdicts.append(locked)
        if not locked and fail_outside is not None:
            raise fail_outside
        result = verdict(*args, **kwargs)
        if not locked and after_outside is not None:
            after_outside()
        return result

    def watched_load(*args: Any, **kwargs: Any) -> pd.DataFrame:
        watch.loads.append(repository._WRITE_LOCK._is_owned())  # type: ignore[attr-defined]
        return load(*args, **kwargs)

    monkeypatch.setattr(repository, "_same_revision_content", watched_verdict)
    monkeypatch.setattr(repository, "load_frame", watched_load)
    return watch


def _forget_stored_hash(repo: DuckDBScenarioRepository, revision_id: str) -> None:
    """저장된 지문을 어긋나게 둔다 — 견주기가 14표를 다시 읽는 무거운 길을 타게(형이 바뀐 세션 표와
    같다)."""
    with connect(repo.database_path) as connection:
        connection.execute(
            "UPDATE app_meta.scenario_revision SET reference_hash = 'stale' WHERE revision_id = ?",
            [revision_id],
        )


def _count(repo: DuckDBScenarioRepository, scenario_id: str) -> int:
    return len(repo.list_revisions(scenario_id))


def _edited(repo: DuckDBScenarioRepository, revision_id: str) -> dict[str, pd.DataFrame]:
    tables = _loaded(repo, revision_id)
    tables["RQ_PKG_PLAN"] = tables["RQ_PKG_PLAN"].assign(생산수량=777.0)
    return tables


def test_an_unchanged_save_reads_the_tables_outside_the_write_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, created = _created(tmp_path)
    first = created.revision.revision_id
    tables = _loaded(repo, first)
    _forget_stored_hash(repo, first)
    watch = _watch(monkeypatch)

    with pytest.raises(RevisionUnchanged) as raised:
        repo.save_revision(
            created.scenario.scenario_id,
            tables,
            _preset(),
            revision_name="그대로",
            skip_unchanged=True,
        )

    assert raised.value.revision_no == 1
    assert watch.verdicts == [False]
    assert watch.loads and not any(watch.loads)
    assert _count(repo, created.scenario.scenario_id) == 1


def test_a_changed_save_also_judges_outside_and_writes_a_new_revision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, created = _created(tmp_path)
    first = created.revision.revision_id
    _forget_stored_hash(repo, first)
    watch = _watch(monkeypatch)

    saved = repo.save_revision(
        created.scenario.scenario_id,
        _edited(repo, first),
        _preset(),
        revision_name="고친 저장",
        skip_unchanged=True,
    )

    assert saved.revision.revision_no == 2
    assert watch.verdicts == [False]


def test_without_the_flag_nothing_is_judged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, created = _created(tmp_path)
    watch = _watch(monkeypatch)

    repo.save_revision(
        created.scenario.scenario_id,
        _loaded(repo, created.revision.revision_id),
        _preset(),
        revision_name="견주지 않는 길",
    )

    assert watch.verdicts == []


def test_a_save_landing_after_a_same_verdict_is_judged_again_inside_the_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """밖에서 「r1 과 같음」 으로 본 뒤 다른 저장 r2 가 끼었다 — 옛 판정을 쓰면 r1 내용으로 되살리는
    저장을 「바뀐 것 없음」 으로 버린다. 잠금 안에서 r2 와 다시 견줘 새 리비전 r3 이다."""
    repo, created = _created(tmp_path)
    scenario_id = created.scenario.scenario_id
    first = created.revision.revision_id
    landed: list[ScenarioSnapshot] = []

    def another_save() -> None:
        if not landed:
            landed.append(
                repo.save_revision(
                    scenario_id, _edited(repo, first), _preset(), revision_name="끼어듦"
                )
            )

    tables = _loaded(repo, first)
    watch = _watch(monkeypatch, after_outside=another_save)

    saved = repo.save_revision(
        scenario_id, tables, _preset(), revision_name="r1 그대로", skip_unchanged=True
    )

    assert [snapshot.revision.revision_no for snapshot in landed] == [2]
    assert saved.revision.revision_no == 3
    assert saved.tables["RQ_PKG_PLAN"]["생산수량"].tolist() == [100.0]
    assert watch.verdicts == [False, True]


def test_a_save_landing_after_a_different_verdict_makes_the_same_content_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """밖에서 「다름」 으로 본 뒤 같은 내용 r2 가 먼저 들어왔다 — 잠금 안에서 r2 와 같아 쓰지
    않는다."""
    repo, created = _created(tmp_path)
    scenario_id = created.scenario.scenario_id
    first = created.revision.revision_id
    incoming = _edited(repo, first)

    def same_content_lands() -> None:
        if _count(repo, scenario_id) == 1:
            repo.save_revision(scenario_id, incoming, _preset(), revision_name="먼저 온 같은 내용")

    _watch(monkeypatch, after_outside=same_content_lands)

    with pytest.raises(RevisionUnchanged) as raised:
        repo.save_revision(
            scenario_id, incoming, _preset(), revision_name="늦은 저장", skip_unchanged=True
        )

    assert raised.value.revision_no == 2
    assert _count(repo, scenario_id) == 2


def test_with_the_seen_latest_a_landed_save_is_still_a_conflict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """화면 길(본 최신을 넘김)은 끼어든 저장을 내용 견주기보다 먼저 충돌로 막는다 — 차례 그대로."""
    repo, created = _created(tmp_path)
    scenario_id = created.scenario.scenario_id
    first = created.revision.revision_id
    incoming = _edited(repo, first)

    def same_content_lands() -> None:
        if _count(repo, scenario_id) == 1:
            repo.save_revision(scenario_id, incoming, _preset(), revision_name="먼저 온 같은 내용")

    _watch(monkeypatch, after_outside=same_content_lands)

    with pytest.raises(ScenarioRevisionConflict):
        repo.save_revision(
            scenario_id,
            incoming,
            _preset(),
            revision_name="늦은 저장",
            skip_unchanged=True,
            expected_active_revision_id=first,
        )

    assert _count(repo, scenario_id) == 2


@pytest.mark.parametrize(
    "failure",
    [duckdb.IOException("읽기 실패"), KeyError("프리셋"), RuntimeError("뜻밖")],
    ids=["duckdb", "key", "other"],
)
def test_a_failing_verdict_outside_falls_back_to_the_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: BaseException
) -> None:
    repo, created = _created(tmp_path)
    first = created.revision.revision_id
    tables = _loaded(repo, first)
    watch = _watch(monkeypatch, fail_outside=failure)

    with pytest.raises(RevisionUnchanged):
        repo.save_revision(
            created.scenario.scenario_id,
            tables,
            _preset(),
            revision_name="그대로",
            skip_unchanged=True,
        )

    assert watch.verdicts == [False, True]


def test_a_failed_insert_after_the_verdict_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, created = _created(tmp_path)
    scenario_id = created.scenario.scenario_id
    first = created.revision.revision_id
    incoming = _edited(repo, first)
    real = DuckDBScenarioRepository._insert_revision

    def half_then_fail(self: DuckDBScenarioRepository, *args: Any, **kwargs: Any) -> None:
        real(self, *args, **kwargs)
        raise duckdb.IOException("쓰는 도중 끊김")

    monkeypatch.setattr(DuckDBScenarioRepository, "_insert_revision", half_then_fail)

    with pytest.raises(duckdb.IOException):
        repo.save_revision(
            scenario_id, incoming, _preset(), revision_name="끊길 저장", skip_unchanged=True
        )

    assert _count(repo, scenario_id) == 1
    assert repo.list_scenarios()[0].active_revision_id == first


def test_the_verdict_does_not_wait_for_a_long_write_held_by_another_thread(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """다른 스레드가 쓰기 잠금을 쥔 동안(큰 등록 · 동기화 스냅샷) 이 저장의 무거운 견주기는 끝난다 —
    잠금을 기다리는 것은 id 대조뿐이다."""
    repo, created = _created(tmp_path)
    first = created.revision.revision_id
    tables = _loaded(repo, first)
    _forget_stored_hash(repo, first)
    judged = threading.Event()
    _watch(monkeypatch, after_outside=judged.set)
    holding = threading.Event()
    release = threading.Event()
    results: list[BaseException | ScenarioSnapshot] = []

    def long_write() -> None:
        with repository._WRITE_LOCK:
            holding.set()
            release.wait(timeout=30)

    def save() -> None:
        try:
            results.append(
                repo.save_revision(
                    created.scenario.scenario_id,
                    tables,
                    _preset(),
                    revision_name="그대로",
                    skip_unchanged=True,
                )
            )
        except BaseException as error:  # noqa: BLE001 — 스레드 결과를 시험이 본다
            results.append(error)

    holder = threading.Thread(target=long_write)
    holder.start()
    assert holding.wait(timeout=10)
    saver = threading.Thread(target=save)
    saver.start()
    try:
        assert judged.wait(timeout=30), "잠금을 쥔 동안 견주기가 끝나지 않았다"
        assert results == []
    finally:
        release.set()
        holder.join(timeout=30)
        saver.join(timeout=60)

    assert len(results) == 1 and isinstance(results[0], RevisionUnchanged), results
