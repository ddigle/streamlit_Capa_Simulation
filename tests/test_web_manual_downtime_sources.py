# Purpose: 새 서버의 여섯 자리가 모두 셈에 넣는 일정 리비전의 입력 비가동을 읽는지 검증한다.

"""입력 비가동은 설비 시나리오마다 따로다 — 새 서버에서 한 곳이라도 공식 값만 읽는 옛 길에 남으면
같은 가정 시나리오를 본 두 화면의 수가 갈린다.

- 그물: `api/` 는 공식 값만 읽는 함수를 부르지 않는다(글자로 훑는다).
- 여섯 자리: 가정 시나리오를 고른 요청과 공식 요청의 수가 그 리비전이 든 값만큼 다르다.
- 상태 알림 셋: 범위와 이름표가 설비 시나리오를 가른다.
"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from asgi_driver import http
from test_web_availability_gap import SEED_PROCESSES, SEED_REST

from capa_simulation import settings
from capa_simulation.api import calc_entry
from capa_simulation.api.host import create_host
from capa_simulation.persistence.equipment_cache import (
    clear_equipment_repository,
    clear_process_cutoff_cache,
)
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.equipment_samples import (
    sample_downtime_schedule,
    sample_equipment_baseline,
    sample_equipment_master,
)
from capa_simulation.services.manual_downtime import period_months

API = Path(__file__).resolve().parents[1] / "src" / "capa_simulation" / "api"
# 공식 값만 읽고 쓰는 옛 길(지금 앱 · 앞 판 되돌림 몫).
OLD_WAY = frozenset(
    {
        "load_manual_downtime",
        "load_manual_downtime_saves",
        "manual_downtime_for",
        "save_manual_downtime",
    }
)


def _names(tree: ast.AST) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            found.add(node.id)
        elif isinstance(node, ast.Attribute):
            found.add(node.attr)
        elif isinstance(node, ast.alias):
            found.add(node.name.rsplit(".", 1)[-1])
    return found


@pytest.mark.parametrize("path", sorted(API.rglob("*.py")), ids=lambda path: path.stem)
def test_the_new_server_never_reads_the_official_only_value(path: Path) -> None:
    used = _names(ast.parse(path.read_text(encoding="utf-8"))) & OLD_WAY
    assert not used, (
        f"{path.name} 이 공식 값만 읽는 길 {sorted(used)} 을 부른다 — 고른 시나리오의 값은 "
        "`api/manual_values.manual_downtime_of` 로 읽는다"
    )


# ── 여섯 자리의 수 ───────────────────────────────────────────────────────────────────

# 시드 · 샘플 축이 어디에 있든 덮도록 넓게 심는 달. 공식 0.25대, 가정 0.5대 — 화면이 적는 「합 x대」
# 가 어느 쪽을 읽었는지 가른다(가정 = 공식의 두 배).
WIDE_MONTHS = period_months(202501, 202812)
OFFICIAL_UNITS, ASSUMED_UNITS = 0.25, 0.5
# 가정 시나리오가 앞 리비전에 들었던 값 — 같은 시나리오에서 값이 바뀐 것을 본다.
ASSUMED_BEFORE = 0.125
PROCESS = SEED_PROCESSES["Mold"]


@pytest.fixture(scope="module")
def served(tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[Any, str]]:
    """합성 fleet 의 공정을 내장 시드 공정으로 옮긴 저장본 — 공식과 가정 시나리오의 입력 비가동이
    다르다. (앱, 가정 쌍 머리)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    root = tmp_path_factory.mktemp("manualdb")
    get_scenario_repository(str((root / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    today = date.today()
    master = sample_equipment_master(anchor_date=today)
    master["공정소분류"] = master["공정소분류"].map(
        lambda name: SEED_PROCESSES.get(str(name), SEED_REST)
    )
    baseline = sample_equipment_baseline()
    baseline = baseline.loc[baseline["공정"].isin(list(SEED_PROCESSES))].copy()
    baseline["공정"] = baseline["공정"].map(SEED_PROCESSES)
    repository = DuckDBEquipmentRepository(root / "equipment_availability.duckdb")
    repository.initialize()
    repository.save_snapshot(baseline, master, sample_downtime_schedule(anchor_date=today))
    processes = sorted({str(name) for name in master["공정소분류"].dropna()})
    repository.save_process_cutoff(
        pd.DataFrame({"공정": processes, "Cutoff일수": 5.0, "비고": "DEMO"})
    )
    release = repository.latest_equipment_release()
    assert release is not None
    clone = repository.clone_equipment_scenario(
        release.schedule_revision_id, name="셋업 가속안", created_by=None
    )
    for scenario_id, units in (
        (release.equipment_scenario_id, OFFICIAL_UNITS),
        (clone.equipment_scenario_id, ASSUMED_BEFORE),
        (clone.equipment_scenario_id, ASSUMED_UNITS),
    ):
        repository.save_schedule_manual_downtime(
            scenario_id,
            {(PROCESS, month): units for month in WIDE_MONTHS},
            processes=[PROCESS],
            months=WIDE_MONTHS,
            expected_hash=None,
        )
    newest = repository.list_schedule_revisions(clone.equipment_scenario_id)[0]
    clear_equipment_repository()
    clear_process_cutoff_cache()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=root)
    yield app, f"{clone.equipment_scenario_id}:{newest.schedule_revision_id}"
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()
    clear_equipment_repository()
    clear_process_cutoff_cache()


def _answer(app: Any, path: str, eq: str | None) -> str:
    headers = {"x-capa-tab": "tabA", **({"x-capa-eq": eq} if eq else {})}
    response = http(app, "GET", f"/api/v1/views/{path}", headers=headers)
    assert response.status == 200, response.body[:400]
    return json.dumps(json.loads(response.body)["data"], ensure_ascii=False)


def _entered(text: str) -> float:
    """화면이 적는 「입력 비가동 반영(n칸 · 합 x대…)」 의 x."""
    found = {float(value) for value in re.findall(r"입력 비가동 반영\(\d+칸 · 합 ([\d.]+)대", text)}
    assert len(found) == 1, found
    return found.pop()


@pytest.mark.parametrize(
    "path",
    [
        f"process-capa-detail?process={PROCESS}",
        "required-shortening",
        f"constraint-simulation?process={PROCESS}",
        "available-equipment/gap",
    ],
)
def test_each_view_takes_out_what_the_picked_scenario_holds(
    served: tuple[Any, str], path: str
) -> None:
    app, eq = served
    official, assumed = _entered(_answer(app, path, None)), _entered(_answer(app, path, eq))
    assert official > 0
    assert assumed == pytest.approx(2 * official)


def _note(app: Any, path: str, eq: str | None, code: str) -> dict[str, Any]:
    """그 화면 값이 실은 상태 알림 하나."""
    found: list[dict[str, Any]] = []

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            if value.get("code") == code and "scope" in value:
                found.append(value)
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(json.loads(_answer(app, path, eq)))
    assert len(found) == 1, (code, len(found))
    return found[0]


@pytest.mark.parametrize(
    ("path", "code"),
    [
        ("required-shortening", "RS-05"),
        (f"constraint-simulation?process={PROCESS}", "CS-05"),
        ("available-equipment/gap", "EQ-23"),
    ],
)
def test_the_state_alert_names_the_scenario_it_speaks_for(
    served: tuple[Any, str], path: str, code: str
) -> None:
    """시나리오를 오가면 다른 범위의 알림이다 — 같은 알림의 내용이 바뀐 것으로 세지 않고, Alarm 줄이
    어느 시나리오의 대수인지 말한다. 같은 시나리오에서 값만 바뀌면 같은 범위의 바뀜이다."""
    app, eq = served
    scenario_id = eq.split(":")[0]
    revisions = DuckDBEquipmentRepository(settings.EQUIPMENT_DUCKDB_PATH).list_schedule_revisions(
        scenario_id
    )
    assert [item.revision_no for item in revisions] == [3, 2, 1]
    official, assumed = _note(app, path, None, code), _note(app, path, eq, code)
    before = _note(app, path, f"{scenario_id}:{revisions[1].schedule_revision_id}", code)

    assert official["active"] and assumed["active"] and before["active"]
    assert official["scope"] != assumed["scope"] == before["scope"]
    assert assumed["fp"] != before["fp"]
    assert "설비 「운영 일정」 r2" in official["scope_label"]
    assert "설비 「셋업 가속안」 r3" in assumed["scope_label"]
    assert "설비 「셋업 가속안」 r2" in before["scope_label"]


def test_a_visit_from_home_takes_out_the_official_value(served: tuple[Any, str]) -> None:
    """HOME 칸으로 들어온 공정 Capa 상세는 고른 쌍과 무관하게 공식 일정을 그린다 — 입력 비가동도
    공식의 것이다."""
    app, eq = served
    path = f"process-capa-detail?process={PROCESS}"
    assert _entered(_answer(app, f"{path}&entry=home", eq)) == _entered(_answer(app, path, None))


def test_the_space_shortening_layer_plans_with_the_picked_scenario(
    served: tuple[Any, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Space 색 기준 「필요 단축」 — 화면 글에 대수를 적지 않아 계획 셈에 넣은 값을 본다."""
    from urllib.parse import quote

    from capa_simulation.components import shortening_source

    app, eq = served
    planned: list[set[float]] = []
    load = shortening_source.load_official_shortening

    def spy(*args: Any, **kwargs: Any) -> Any:
        planned.append({units for _, _, units in kwargs["manual_downtime"].rows})
        return load(*args, **kwargs)

    monkeypatch.setattr(shortening_source, "load_official_shortening", spy)
    for pair in (None, eq):
        _answer(app, f"space-status?basis={quote('필요 단축')}", pair)
    assert planned == [{OFFICIAL_UNITS}, {ASSUMED_UNITS}]
