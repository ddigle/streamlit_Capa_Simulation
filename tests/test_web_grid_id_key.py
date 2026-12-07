# Purpose: 편집 표 껍데기의 첫 식별 분류 칸 자리(idKey)로 줄 이름이 서버와 같은 칸을 쓰게 지킨다.

"""리드 L21 D8 뒤 고침 2바퀴 Δ1-4 — 짧은 줄 이름 규칙(「구분」 으로 끝나는 칸 건너뜀)을
화면은 껍데기 `keyCols[].name` 으로, 서버(`grid_drafts.applied_cells`)는 원본
`spec.key_columns` 로 갈랐다. 기준 정보 편집 표 껍데기의 칸 이름은 짧은 머리 글(양산구분 →
「양산」 · WF 구분 → 「속성」)이라, 첫 칸이 그런 표가 생기면 두 쪽이 다른 칸을 고를 수
있었다(지금 아홉 표는 모두 공정이 첫 칸이라 드러나지 않음). 껍데기가 서버가 가른 자리
`idKey` 를 싣고 화면(frontend/src/grid/view/rowName.ts)이 그것을 먼저 쓴다.
"""

from __future__ import annotations

from typing import Any

from test_web_grid_card_names import (
    _post,
    host,  # noqa: F401 — 준비(빈 저장소 · 내장 시드)
)

from capa_simulation.api import grid_drafts
from capa_simulation.api.reference_data import rules


def test_reference_shells_carry_the_id_key_split_by_the_original_names(host: Any) -> None:  # noqa: F811
    app, _database = host
    for table, rule in rules().items():
        opened = _post(app, "/api/v1/reference-data/grids", {"table": table}, f"idkey-{table}")
        shell = opened["shell"]
        names = [column["name"] for column in shell["keyCols"]]
        assert len(names) == len(rule.dimensions), table
        assert shell["idKey"] == grid_drafts.id_key_index(tuple(rule.dimensions)), table


def test_the_pkg_plan_shell_id_key_skips_the_kind_column(host: Any) -> None:  # noqa: F811
    app, _database = host
    base = "/api/v1/plan/workspaces"
    workspace = _post(app, base, {}, "idkey-plan")["ws"]
    shell = _post(app, f"{base}/{workspace}/grids/pkg", {}, "idkey-plan")["grid"]["shell"]
    names = [column["name"] for column in shell["keyCols"]]
    assert names[0] == "양산구분", names
    assert shell["idKey"] == names.index("제품정보") == 1
