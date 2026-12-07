# Purpose: 적용 기록 칸 줄 글이 첫 식별 분류 칸(「구분」 칸 건너뜀 — L21 D8)을 쓰는지 지킨다.

"""리드 L21 D8 — 서랍 거름 표지 · 「적용한 것」 칸 줄 글 · 편집 표 상태 줄 줄 이름은 첫 「식별」
분류 칸(이름이 「구분」 으로 끝나는 칸 — 양산구분 · 수율 구분 · WF 구분 — 은 건너뜀, 공정은
표시명) + 달.

생산 계획 PKG PLAN 의 분류 칸은 양산구분 · 제품정보 … 라 첫 칸 글을 쓰면 줄마다 「양산」 으로 같아져
가려지지 않았다(통합 B 물음 — X9). 서버 몫(`grid_drafts.id_key_index` · `applied_cells`)을 본다 —
화면 몫은 frontend/src/grid/view/rowName.test.ts.
"""

from __future__ import annotations

from typing import Any

from test_web_production_plan import (
    _post,
    host,  # noqa: F401 — 준비(빈 저장소 · 내장 시드)
)

from capa_simulation.api import grid_drafts


def test_the_id_key_skips_kind_columns_and_falls_back_to_the_first() -> None:
    assert grid_drafts.id_key_index(("양산구분", "제품정보", "Stack", "CUSTOM")) == 1
    assert grid_drafts.id_key_index(("수율 구분", "제품정보")) == 1
    assert grid_drafts.id_key_index(("공정", "양산구분")) == 0
    assert grid_drafts.id_key_index(("양산구분", "WF 구분")) == 0
    assert grid_drafts.id_key_index(()) is None


def _write(grid: dict[str, Any], rows: list[int], seq: int) -> list[dict[str, Any]]:
    shell = grid["shell"]
    month = shell["valueCols"][0]
    return [
        {
            "seq": seq + index,
            "at": float(seq + index),
            "gen": grid["gen"],
            "op": "write",
            "rows": [shell["keys"][row]],
            "cols": [month],
            "values": [[str(100 + index)]],
        }
        for index, row in enumerate(rows)
    ]


def test_pkg_plan_applied_rows_read_the_product_not_the_kind(host: Any) -> None:  # noqa: F811
    status, body = _post(host, "/api/v1/plan/workspaces", {})
    assert status == 200, body
    base = f"/api/v1/plan/workspaces/{body['data']['ws']}"
    status, body = _post(host, f"{base}/grids/pkg", {})
    assert status == 200, body
    grid = body["data"]["grid"]
    shell = grid["shell"]
    names = [column["name"] for column in shell["keyCols"]]
    assert names[0] == "양산구분", names
    product = names.index("제품정보")
    # 내장 시드 두 줄(양산구분 · 제품정보가 줄마다 다름) — 두 줄 다 고친다.
    kinds, products = shell["keyText"][0], shell["keyText"][product]
    first, second = 0, 1
    assert products[first] != products[second]
    status, body = _post(
        host,
        f"/api/v1/grid-drafts/{grid['draft_id']}/ops",
        {"mount": "m1", "known_rev": grid["rev"], "ops": _write(grid, [first, second], 1)},
    )
    assert status == 200, body
    status, body = _post(
        host,
        f"{base}/grids/pkg/apply",
        {"draft_id": grid["draft_id"], "expected_rev": body["data"]["rev"], "expected_epoch": 0},
    )
    assert status == 200, body
    log = body["data"]["grid"]["shell"]["appliedLog"]
    wheres = sorted(where for where, _month, _before, _after in log[0]["cells"])
    # 줄 글은 제품정보 — 양산구분(「양산」 같은 갈래 글)이 아니다.
    assert wheres == sorted([products[first], products[second]])
    assert not {kinds[first], kinds[second]} & set(wheres)
