# Purpose: 공통 리비전의 호기 이름 대장 읽기와 호기 키로 옛 이름을 지금 이름에 잇는 규칙을 지킨다.

"""호기 이름 잇기 — `equipment_repository.read_unit_ledger` · `equipment_cache.load_unit_ledger` ·
`services/unit_lineage.py`.

이름은 바뀌어도 호기 키는 그대로다(Space 이름 바꾸기 · 호기 상세 · 표 칸 — `assign_unit_keys`).
설비는 모두 합성(`EQ-xx` · `GRP-x`)이다.
"""

from __future__ import annotations

import random
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from test_equipment_layout_overlay_repository import _grouped
from test_equipment_scenario_repository import _migrated, _request, _seeded, _session
from test_shortening_progress import LG, _frame, _real

from capa_simulation.persistence import equipment_cache
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.equipment_scenario import UnitLedger, legacy_unit_key
from capa_simulation.services.shortening_progress import (
    PROGRESS_NEW,
    PROGRESS_RESOLVED,
    compare_progress,
    rename_suspects,
)
from capa_simulation.services.unit_lineage import NO_LINEAGE, UnitLineage, unit_lineage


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


# ── 잇는 규칙 ─────────────────────────────────────────────────────────────────


def _ledger(**units: str) -> UnitLedger:
    """`EQ_A="1"` 은 한 행 호기, `GRP="1 2"` 는 그 Main 설비 아래 모듈 행들(숫자가 호기 키)."""
    rows: list[tuple[str, str, str]] = []
    for unit, keys in units.items():
        if " " not in keys:
            rows.append((unit, "", keys))
            continue
        rows += [(f"{unit}-{key}", unit, key) for key in keys.split()]
    return tuple(rows)


def _links(past: UnitLedger, current: UnitLedger) -> dict[str, str]:
    """이름이 바뀐 것만."""
    lineage = unit_lineage(past, current)
    return {old: new for old, new in lineage.links.items() if old != new}


def test_a_renamed_unit_is_linked_to_its_name_now() -> None:
    lineage = unit_lineage(_ledger(D07="1", D08="2"), _ledger(D31="1", D08="2"), token="r1>r2")
    assert dict(lineage.links) == {"D07": "D31", "D08": "D08"}
    assert lineage.units == {"D31", "D08"} and lineage.token == "r1>r2"
    assert lineage.covers(["D31"]) and not lineage.covers(["D31", "D07"])


def test_a_swap_a_chain_and_a_new_unit_under_the_old_name_are_told_apart() -> None:
    """맞바꿈 A↔B · 사슬 A→B→C(중간 이름을 남이 이음) · 「A→B 뒤 새 A」."""
    assert _links(_ledger(A="1", B="2"), _ledger(B="1", A="2")) == {"A": "B", "B": "A"}
    assert _links(_ledger(A="1", B="2"), _ledger(B="1", C="2")) == {"A": "B", "B": "C"}
    again = unit_lineage(_ledger(A="1"), _ledger(B="1", A="9"))
    assert dict(again.links) == {"A": "B"}
    assert dict(again.origins) == {"B": "A"}, "새 A 는 그때 없던 호기다"


def test_a_key_that_is_gone_leaves_the_name_to_pair_as_before() -> None:
    """지웠다 같은 이름으로 다시 넣은 호기는 키가 새것이다 — 잇지 않을 뿐 이름 짝을 끊지 않는다.
    지운 B 의 이름을 A 가 받았으면 그때 B 는 지금 B 가 아니다."""
    back = unit_lineage(_ledger(A="1"), _ledger(A="9"))
    assert dict(back.links) == {} and not back.displaced("A")
    taken = unit_lineage(_ledger(A="1", B="2"), _ledger(B="1"))
    assert dict(taken.links) == {"A": "B"}
    assert taken.displaced("B") and not taken.displaced("A")


def test_a_module_group_is_linked_only_when_it_moved_whole() -> None:
    """묶음은 그때 모듈 키가 모두 지금 한 Main 설비 아래 있을 때만 잇는다 — 갈라지거나 합쳐지거나
    일부가 빠진 채 이름까지 바뀌면 잇지 않고, 새 모듈이 는 것은 같은 설비다."""
    group = _ledger(GRP_A="1 2 3")
    assert _links(group, _ledger(GRP_B="1 2 3")) == {"GRP_A": "GRP_B"}
    assert _links(group, _ledger(GRP_B="1 2 3 4")) == {"GRP_A": "GRP_B"}
    assert _links(group, _ledger(GRP_B="1 2", GRP_C="3 4")) == {}
    assert _links(group, _ledger(GRP_B="1 2")) == {}
    both = _ledger(GRP_A="1 2", GRP_B="3 4")
    assert _links(both, _ledger(GRP_C="1 2 3 4")) == {}
    assert _links(both, _ledger(GRP_B="1 2", GRP_A="3 4")) == {"GRP_A": "GRP_B", "GRP_B": "GRP_A"}


def test_a_group_that_kept_its_name_stays_itself_whatever_moved() -> None:
    """이름이 그대로면 모듈이 나가거나 다른 묶음이 들어와도 그 설비다 — 나간 쪽만 근거가 없다."""
    both = _ledger(GRP_A="1 2", GRP_B="3 4")
    split = unit_lineage(both, _ledger(GRP_A="1 9", GRP_C="2 8", GRP_B="3 4"))
    assert dict(split.links) == {"GRP_A": "GRP_A", "GRP_B": "GRP_B"}
    merged = unit_lineage(both, _ledger(GRP_A="1 2 3 4"))
    assert dict(merged.links) == {"GRP_A": "GRP_A"} and not merged.displaced("GRP_B")


def test_a_single_unit_split_into_modules_under_its_name_stays_linked() -> None:
    """한 행이던 호기가 자기 이름의 묶음이 되고 설비명은 모듈 이름으로 바뀌었다."""
    modules: UnitLedger = (("APW1A", "APW1", "1"), ("APW1B", "APW1", "9"))
    assert dict(unit_lineage(_ledger(APW1="1"), modules).links) == {"APW1": "APW1"}
    renamed: UnitLedger = (("APW2A", "APW2", "1"), ("APW2B", "APW2", "9"))
    assert dict(unit_lineage(_ledger(APW1="1"), renamed).links) == {"APW1": "APW2"}


@pytest.mark.parametrize("seed", range(40))
def test_one_unit_now_comes_from_one_unit_then(seed: int) -> None:
    """묶음이 어떻게 섞여도 지금 호기 하나에 잇는 그때 호기는 하나다 — 뒤집은 지도(`origins`)가 그때
    이름을 잃지 않는다."""
    rng = random.Random(seed)

    def ledger() -> UnitLedger:
        keys = rng.sample(range(14), 10)
        return tuple((f"M{key}", rng.choice("ABCDE"), str(key)) for key in keys)

    lineage = unit_lineage(ledger(), ledger())
    assert len(lineage.origins) == len(lineage.links)
    assert {then: now for now, then in lineage.origins.items()} == dict(lineage.links)


def test_without_either_ledger_there_is_nothing_to_link() -> None:
    assert unit_lineage((), _ledger(A="1")) is NO_LINEAGE
    assert unit_lineage(_ledger(A="1"), ()) is NO_LINEAGE
    assert NO_LINEAGE == UnitLineage() and not NO_LINEAGE.displaced("A")


def test_a_rename_saved_through_the_name_map_is_linked_from_the_two_revisions(
    tmp_path: Path,
) -> None:
    """화면의 이름 바꾸기 두 번(EQ-01 → EQ-31 → EQ-41)은 처음 리비전에서 지금 이름으로 바로
    이어지고, 엑셀 · CSV 처럼 이름만 고친 저장은 새 키라 이을 근거가 없다."""
    repository = _seeded(tmp_path)
    first = repository.load_unit_ledger(_session(repository).revision.revision_id)
    _rename(repository, "EQ-01", "EQ-31")
    last = repository.load_unit_ledger(_rename(repository, "EQ-31", "EQ-41"))
    assert _links(first, last) == {"EQ-01": "EQ-41"}

    session = _session(repository)
    bulk = repository.save_equipment(
        _request(session, equipment=session.equipment.replace({"설비명": {"EQ-02": "EQ-52"}}))
    )
    assert bulk.common is not None
    lineage = unit_lineage(first, repository.load_unit_ledger(bulk.common.revision_id))
    assert dict(lineage.links) == {"EQ-01": "EQ-41"}


def test_a_renamed_module_group_is_linked_from_the_two_revisions(tmp_path: Path) -> None:
    """묶음 이름(Main 설비)을 바꾼 저장 — 모듈 행의 설비명 · 키는 그대로라 옛 묶음이 새 이름에
    통째로 이어진다. 묶음 밖 호기는 그대로다."""
    repository = _seeded(tmp_path, _grouped())
    session = _session(repository)
    first = repository.load_unit_ledger(session.revision.revision_id)
    assert {parent for _, parent, _ in first} == {"APW1", ""}
    renamed = session.equipment.copy()
    renamed.loc[renamed["Main 설비"].eq("APW1").fillna(False), "Main 설비"] = "APW9"
    result = repository.save_equipment(
        _request(session, equipment=renamed, group_renames={"APW9": "APW1"})
    )
    assert result.common is not None
    lineage = unit_lineage(first, repository.load_unit_ledger(result.common.revision_id))
    assert dict(lineage.links) == {"APW1": "APW9", "EQ-X": "EQ-X"}


def test_a_group_renamed_in_the_app_while_losing_a_module_stays_a_suspected_rename(
    tmp_path: Path,
) -> None:
    """앱 안에서 묶음 이름을 바꾸며 모듈 하나를 지운 저장 — 이름 지도가 있어도 통째로 옮겨 간 것이
    아니라 잇지 않는다. 옛 묶음 「해소」 · 새 묶음 「신규 필요」 두 줄이고 의심 공정으로 남는다(그
    풍선이 이 경우도 말한다 — `scope_note`)."""
    repository = _seeded(tmp_path, _grouped())
    session = _session(repository)
    first = repository.load_unit_ledger(session.revision.revision_id)
    kept = session.equipment.loc[session.equipment["설비명"].ne("EQ-02")].copy()
    kept.loc[kept["Main 설비"].eq("APW1").fillna(False), "Main 설비"] = "APW9"
    result = repository.save_equipment(
        _request(
            session,
            equipment=kept,
            downtime=session.downtime.loc[session.downtime["설비명"].isin(kept["설비명"])],
            group_renames={"APW9": "APW1"},
        )
    )
    assert result.common is not None
    lineage = unit_lineage(first, repository.load_unit_ledger(result.common.revision_id))
    assert dict(lineage.links) == {"EQ-X": "EQ-X"}

    need, secure = date(2027, 3, 1), date(2027, 3, 18)
    rows = compare_progress(
        _frame([_real(LG, "APW1", need, secure)]),
        _frame([_real(LG, "APW9", need, secure)]),
        current_processes=[LG],
        today=date(2027, 1, 1),
        lineage=lineage,
    )
    assert {row["호기"]: row["상태"] for row in rows.to_dict("records")} == {
        "APW1": PROGRESS_RESOLVED,
        "APW9": PROGRESS_NEW,
    }
    assert rename_suspects(rows) == (LG,)
