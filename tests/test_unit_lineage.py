# Purpose: 공통 리비전의 호기 이름 대장 읽기와 호기 키로 옛 이름을 지금 이름에 잇는 규칙을 지킨다.

"""호기 이름 잇기 — `equipment_repository.read_unit_ledger` · `equipment_cache.load_unit_ledger` ·
`services/unit_lineage.py`.

이름은 바뀌어도 호기 키는 그대로다(Space 이름 바꾸기 · 호기 상세 · 표 칸 — `assign_unit_keys`).
설비는 모두 합성(`EQ-xx` · `GRP-x`)이다.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from test_equipment_scenario_repository import _migrated, _request, _seeded, _session

from capa_simulation.persistence import equipment_cache
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.equipment_scenario import legacy_unit_key


def _rename(repository: DuckDBEquipmentRepository, old: str, new: str) -> str:
    """화면의 이름 바꾸기와 같은 저장 — 이름 지도를 실어 호기 키가 그대로다. 새 공통 리비전 id."""
    session = _session(repository)
    result = repository.save_equipment(
        _request(
            session,
            equipment=session.equipment.replace({"설비명": {old: new}}),
            downtime=session.downtime.replace({"설비명": {old: new}}),
            renames={new: old},
        )
    )
    assert result.common is not None
    return result.common.revision_id


# ── 이름 대장 읽기 ─────────────────────────────────────────────────────────────


def test_the_ledger_is_the_names_parents_and_keys_of_one_common_revision(tmp_path: Path) -> None:
    """합친 본문과 같은 설비명 · Main 설비 · 호기 키를 같은 차례로 — 이름을 바꿔도 키가 그대로다."""
    repository = _seeded(tmp_path)
    before = _session(repository)
    renamed_id = _rename(repository, "EQ-01", "EQ-31")

    old = repository.load_unit_ledger(before.revision.revision_id)
    new = repository.load_unit_ledger(renamed_id)

    assert [(name, key) for name, _, key in old] == list(before.unit_key_pairs)
    assert [(name, key) for name, _, key in new] == list(_session(repository).unit_key_pairs)
    parents = before.equipment["Main 설비"]
    assert [parent for _, parent, _ in old] == ["" if pd.isna(v) else str(v) for v in parents]
    keys = {name: key for name, _, key in old}
    assert {name: key for name, _, key in new}["EQ-31"] == keys["EQ-01"]


def test_an_old_revision_without_keys_reads_the_name_made_key(tmp_path: Path) -> None:
    """키 칸이 없던 리비전(계약 v2 · v3)은 설비명으로 지은 키다 — 합친 읽기와 같은 값."""
    repository = _migrated(tmp_path)
    summaries = repository.list_revisions()
    assert {summary.revision_no for summary in summaries} >= {1, 2, 3}
    for summary in summaries:
        ledger = repository.load_unit_ledger(summary.revision_id)
        assert ledger
        assert all(key == legacy_unit_key(name) for name, _, key in ledger)


def test_an_unknown_revision_is_an_empty_ledger_and_one_copy_is_shared(tmp_path: Path) -> None:
    """모르는 리비전은 오류가 아니라 빈 대장이고(이을 근거가 없을 뿐), 아는 리비전은 한 벌을
    나눈다."""
    repository = _seeded(tmp_path)
    revision_id = _session(repository).revision.revision_id
    path = str(repository.database_path)

    assert equipment_cache.load_unit_ledger(path, None) == ()
    assert equipment_cache.load_unit_ledger(path, "없는-리비전") == ()
    ledger = equipment_cache.load_unit_ledger(path, revision_id)
    assert ledger == repository.load_unit_ledger(revision_id) != ()
    assert equipment_cache.load_unit_ledger(path, revision_id) is ledger
    equipment_cache.clear_equipment_repository()
