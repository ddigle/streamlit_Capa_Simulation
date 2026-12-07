# Purpose: HOME 견주기 개편(한쪽 줄 · 표 위 보기 셋 · 거르기 · 눕힌 Top 5)을 새 서버에서 고정한다.

"""HOME 견주기 개편의 서버 몫(개편 1차 home-compare — views-13 · views-11 · views-12 · views-33).

장면은 `test_web_home_scenes` 와 같은 빈 저장소(첫 요청이 내장 시드를 공식버전으로 세움)이고,
비교 대상은 같은 시나리오의 새 리비전(계획만 바꿈)이다. 지금 앱 그림 함수는 기본값이 지금 꼴인
새 인자로만 켜지므로(지킴 예외 — 더하기만), 끈 판이 지금과 같은지는 그 함수 시험
(`test_plan_detail_one_side_rows`)이 본다.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import test_web_home_scenes as scenes
from test_web_home_scenes import Scene, _bootstrapped, _view

from capa_simulation.api import home_view

# 장면 고정물(빈 저장소 · 새 서버)은 HOME 장면 시험의 것을 그대로 쓴다.
scene = scenes.scene


def _comparison_revision(
    scene: Scene, *, factor: float = 0.5, drop_product: str | None = None
) -> list[str]:
    """활성 공식버전과 같은 시나리오의 새 리비전 — 계획 수량에 `factor` 를 곱하고, `drop_product` 를
    주면 그 제품 줄을 뺀다(그 제품은 현재에만 있는 줄이 된다)."""
    from capa_simulation.persistence.cache import load_scenario_snapshot
    from capa_simulation.persistence.repository import REVISION_TABLES, DuckDBScenarioRepository

    repository = DuckDBScenarioRepository(scene.database)
    official = repository.latest_official_release()
    assert official is not None
    base = load_scenario_snapshot(str(scene.database), official.revision_id)
    tables = {name: base.tables[name] for name in REVISION_TABLES if name in base.tables}
    plan = tables["RQ_PKG_PLAN"].copy()
    plan["생산수량"] = pd.to_numeric(plan["생산수량"], errors="coerce") * factor
    if drop_product is not None:
        plan = plan.loc[plan["제품정보"].astype(str) != drop_product].reset_index(drop=True)
    tables["RQ_PKG_PLAN"] = plan
    saved = repository.save_revision(
        official.scenario_id, tables, base.preset, revision_name="비교"
    )
    return [str(official.scenario_id), str(saved.revision.revision_id)]


def _first_product(scene: Scene) -> str:
    from capa_simulation.persistence.cache import load_scenario_snapshot
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    official = DuckDBScenarioRepository(scene.database).latest_official_release()
    assert official is not None
    plan = load_scenario_snapshot(str(scene.database), official.revision_id).tables["RQ_PKG_PLAN"]
    return str(plan["제품정보"].astype(str).iloc[0])


def _annotations(blocks: dict[str, Any], name: str) -> list[dict[str, Any]]:
    return list(blocks[f"home/{name}"]["layout"].get("annotations") or [])


def _pills(blocks: dict[str, Any]) -> list[str]:
    return [
        str(item["text"])
        for item in _annotations(blocks, "plan_detail.labels")
        if item.get("bordercolor") is not None
    ]


def _plan_gaps(blocks: dict[str, Any]) -> list[str]:
    return [
        str(item.get("text", ""))
        for item in _annotations(blocks, "plan_detail.months")
        if str(item.get("text", "")).startswith(("+", "-"))
    ]


# --------------------------------------------------------------------------- views-13 한쪽 줄
def test_a_product_only_in_the_current_plan_gets_the_current_only_pill(scene: Scene) -> None:
    """현재에만 있는 제품 줄 곁에 「현재만」 알약 — 차이 칸은 지금처럼 없는 쪽을 0 으로(+n K)."""
    _bootstrapped(scene)
    product = _first_product(scene)
    pair = _comparison_revision(scene, factor=1.0, drop_product=product)
    blocks = _view(scene.app, cmp=pair, gap=1)["blocks"]
    pills = _pills(blocks)
    assert pills and set(pills) == {"현재만"}, pills
    gaps = _plan_gaps(blocks)
    assert gaps and all(text.startswith("+") for text in gaps), gaps


def test_no_pill_when_both_plans_hold_the_same_rows(scene: Scene) -> None:
    _bootstrapped(scene)
    pair = _comparison_revision(scene, factor=0.5)
    blocks = _view(scene.app, cmp=pair, gap=1)["blocks"]
    assert _pills(blocks) == []
    assert _plan_gaps(blocks)


def test_one_side_rows_reads_only_the_compared_months() -> None:
    current = pd.DataFrame(
        {"제품정보": ["A", "B", "C", "D"], "26.01": [5.0, 0, 0, 0], "26.02": [1.0, 2.0, None, 0]}
    )
    comparison = pd.DataFrame({"제품정보": ["A", "B", "C", "D"], "26.02": [1.0, None, 3.0, 0]})
    assert home_view.one_side_rows(current, comparison, {"26.02"}) == (
        None,
        "current",
        "comparison",
        None,
    )
    # 과거 달(26.01)에만 있는 줄은 표지가 없다.
    past_only = pd.DataFrame({"제품정보": ["P"], "26.01": [9.0], "26.02": [None]})
    assert home_view.one_side_rows(
        past_only, past_only.iloc[:, :1].assign(**{"26.02": [None]}), {"26.02"}
    ) == (None,)
