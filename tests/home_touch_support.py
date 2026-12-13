# Purpose: HOME 손질 시험이 함께 쓰는 응답 잡기 · 바뀐 경로 셈 도우미.

"""HOME 차트 손질(`api.home_touch`) 시험의 공용 도우미.

- **장면**(`home_scene`): 빈 저장소 하나에서 첫 요청이 내장 시드를 공식버전으로 세우고
  (`test_web_home_view.py` 와 같은 길), 차이 보기 판에 쓸 비교 시나리오(계획 절반)와 확보율 보정
  두 줄을 심는다 — 첫 계산 달의 B/N 공정은 확보율 `LOWERED_RATE` 로 내리고(LOB · Top 5 · 상세
  B/N 모두 증감 조각이 섬 — 막대 길이를 자르는 띠 안으로 내려옴), 둘째 달의 B/N 공정은
  `RAISED_BY` % 올린다(LOB 막대에 증감 조각 + 테). 공정 · 달 · 확보율은 첫 응답에서 읽는다(표본
  고유 값을 박지 않음).
- **질의 꼴 넷**(`SHAPES`): 기본 · 확보율 보정 켬 · 선행 B/O 켬 · 차이 보기(두 표 「차이」 + 비교
  짝). 꼴마다 trace 차례가 다르다 — 손질은 자리 번호가 아니라 `home_touch.roles` 로 찾는다.
- **그림 덩이 잡기**: `home_specs` 는 응답의 그림 덩이(`data` · `layout`)만 꺼낸다.
  `untouched_specs` 는 손질 차례 표를 비운 같은 응답(손질 시험의 「전」), `specs_without` 은 한
  카드(장부 id)의 줄만 뺀 응답이다(그 카드 하나를 되돌린 것과 같은 「전」 — 다른 카드 손은 그대로).
- **바뀐 경로**: `changed_paths(before, after)` 는 두 JSON 의 바뀐 · 더해진 · 빠진 경로를
  `data[3].y[5]` 꼴로 모두 뽑고(배열 길이가 바뀌면 그 배열 경로 하나), `outside(paths, allowed)` 는
  허용 목록 밖 경로만 남긴다. 허용 목록은 `fnmatch` glob 이되 `[` · `]` 는 글자 그대로다
  (`data[*].y` 는 모든 trace 의 `y` 한 칸, `data[*].y*` 는 그 아래까지). plotly 가 numpy 배열을
  실은 칸은 `{"dtype", "bdata"}` 꼴이라 값이 바뀌면 `….x.bdata` 경로로 잡히고, 값은
  `plain_values` 로 푼다.
"""

from __future__ import annotations

import fnmatch
import json
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final
from urllib.parse import quote

import pandas as pd
import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry

VIEW_PATH: Final = "/api/v1/views/home"
# 질의 꼴 넷 — 손질 시험은 이 넷 모두에서 「허용 밖 바뀜 0」 을 본다.
SHAPES: Final = ("base", "execution", "advance", "gap")
# 그림 덩이 여덟 + 덤벨(차이 보기 판에만) 이름 — `home_view.FIGURE_BLOCKS` 와 같은 차례.
FIGURE_NAMES: Final = (
    "lob.labels",
    "plan_detail.labels",
    "key_process.labels",
    "bottleneck.labels",
    "lob.months",
    "plan_detail.months",
    "key_process.months",
    "bottleneck.months",
)
# 확보율 보정 두 줄 — 첫 계산 달 B/N 은 이 확보율로 내리고, 둘째 달 B/N 은 이만큼(%) 올린다.
LOWERED_RATE: Final = 0.8
RAISED_BY: Final = 50.0
# HOME 칸 이동 정보 칸 수(`process_detail_state.HOME_CELL_LINK_FIELDS` — 공정 · 달이 앞 둘).
LINK_WIDTH: Final = 7


@dataclass(frozen=True)
class HomeScene:
    """심은 저장소 하나와 그 위 앱. `comparison` 은 차이 보기 판의 비교 짝, `adjusted` 는 심은
    확보율 보정 줄(공정 · 달 · 증감)."""

    app: Any
    database: Path
    comparison: tuple[str, str]
    adjusted: tuple[tuple[str, int, float], ...]

    def query(self, shape: str, **extra: Any) -> str:
        """질의 꼴 하나(+ 덧붙일 질의 — 예 `theme="dark"`)의 질의 글."""
        shapes: dict[str, dict[str, Any]] = {
            "base": {},
            "execution": {"execution": 1},
            "advance": {"advance": 1},
            "gap": {
                "gap": 1,
                "lob_view": "diff",
                "plan_view": "diff",
                "cmp": list(self.comparison),
            },
        }
        return encode({**shapes[shape], **extra})


def encode(params: Mapping[str, Any]) -> str:
    """질의 글(목록은 JSON — `cmp` · `include` 꼴)."""
    parts = []
    for name, value in params.items():
        text = (
            json.dumps(list(value), ensure_ascii=False)
            if isinstance(value, (list, tuple))
            else value
        )
        parts.append(f"{name}={quote(str(text))}")
    return "&".join(parts)


def home_body(app: Any, query: str = "") -> dict[str, Any]:
    """HOME 화면 값 묶음 응답 본문(200 이어야 함)."""
    target = VIEW_PATH + (f"?{query}" if query else "")
    response = http(app, "GET", target)
    assert response.status == 200, response.body[:400]
    body: dict[str, Any] = json.loads(response.body)
    return body


def home_blocks(app: Any, query: str = "") -> dict[str, Any]:
    """응답 덩이 모두(등록표 id → 자료)."""
    blocks: dict[str, Any] = home_body(app, query)["data"]["blocks"]
    return blocks


def figure_specs(blocks: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """덩이 가운데 그림 덩이만 — `home/` 뗀 이름 → `{"data", "layout"}`."""
    return {
        name.removeprefix("home/"): {"data": block["data"], "layout": block["layout"]}
        for name, block in blocks.items()
        if isinstance(block, Mapping) and "data" in block and "layout" in block
    }


def home_specs(app: Any, query: str = "") -> dict[str, dict[str, Any]]:
    """HOME 응답의 그림 덩이 spec(손질 뒤 — 지금 표 그대로)."""
    return figure_specs(home_blocks(app, query))


def untouched_specs(
    app: Any, query: str, monkeypatch: pytest.MonkeyPatch
) -> dict[str, dict[str, Any]]:
    """손질 차례 표를 비운 같은 응답의 그림 덩이 spec(손질 시험의 「전」)."""
    from capa_simulation.api import home_touch

    with monkeypatch.context() as patch:
        patch.setattr(home_touch, "TOUCHES", ())
        return home_specs(app, query)


def specs_without(
    app: Any, query: str, monkeypatch: pytest.MonkeyPatch, ledger: str
) -> dict[str, dict[str, Any]]:
    """그 카드(장부 id)의 손질 줄만 뺀 같은 응답 — 그 카드 하나를 되돌린 「전」(다른 카드 손은
    그대로)."""
    from capa_simulation.api import home_touch

    kept = tuple(touch for touch in home_touch.TOUCHES if touch.ledger != ledger)
    assert len(kept) < len(home_touch.TOUCHES), f"손질 차례 표에 {ledger} 줄이 없다"
    with monkeypatch.context() as patch:
        patch.setattr(home_touch, "TOUCHES", kept)
        return home_specs(app, query)


# --------------------------------------------------------------------------- 바뀐 경로
def changed_paths(before: Any, after: Any) -> list[str]:
    """두 JSON 값의 바뀐 · 더해진 · 빠진 경로(`data[3].y[5]` · `layout.xaxis.range` 꼴).

    배열 길이가 바뀌면 그 배열 경로 하나만 낸다(칸마다 내지 않음). 꼴이 다르면(사전 ↔ 배열 ↔ 값)
    그 자리 경로 하나다. 뿌리 값 자체가 다르면 빈 경로(`""`)다."""
    found: list[str] = []
    _walk(before, after, "", found)
    return found


def _walk(before: Any, after: Any, path: str, found: list[str]) -> None:
    if isinstance(before, Mapping) and isinstance(after, Mapping):
        for key in [*before, *(key for key in after if key not in before)]:
            child = f"{path}.{key}" if path else str(key)
            if key not in before or key not in after:
                found.append(child)
            else:
                _walk(before[key], after[key], child, found)
        return
    if isinstance(before, list) and isinstance(after, list):
        if len(before) != len(after):
            found.append(path)
            return
        for index, (left, right) in enumerate(zip(before, after, strict=True)):
            _walk(left, right, f"{path}[{index}]", found)
        return
    if type(before) is not type(after) and not (_number(before) and _number(after)):
        found.append(path)
    elif before != after:
        found.append(path)


def plain_values(value: Any) -> list[Any]:
    """trace 배열 칸(`x` · `y` …)을 목록으로 — plotly 가 numpy 배열을 실은 꼴(`{"dtype", "bdata"}` —
    base64 바이트)이면 풀어서."""
    if isinstance(value, Mapping) and "bdata" in value:
        import base64

        import numpy as np

        array = np.frombuffer(base64.b64decode(value["bdata"]), dtype=np.dtype(value["dtype"]))
        if "shape" in value:
            array = array.reshape([int(size) for size in str(value["shape"]).split(",")])
        return list(array.tolist())
    return list(value or [])


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def outside(paths: Sequence[str], allowed: Sequence[str]) -> list[str]:
    """허용 목록(glob — `*` · `?` 만 뜻, `[` · `]` 는 글자 그대로) 어디에도 맞지 않는 경로."""
    patterns = [_literal_brackets(pattern) for pattern in allowed]
    return [path for path in paths if not any(fnmatch.fnmatchcase(path, item) for item in patterns)]


def _literal_brackets(pattern: str) -> str:
    return "".join({"[": "[[]", "]": "[]]"}.get(char, char) for char in pattern)


# --------------------------------------------------------------------------- 장면
@contextmanager
def home_scene(folder: Path) -> Iterator[HomeScene]:
    """빈 저장소 하나 — 첫 화면 요청이 내장 시드를 공식버전으로 세운 뒤 비교 시나리오와 확보율 보정
    두 줄을 심는다(운영 서버 아님). 끝나면 설정 경로 · 확인 칸을 되돌린다."""
    from test_home_page import _create_comparison_scenario

    from capa_simulation.api.host import create_host
    from capa_simulation.persistence.cache import (
        clear_global_execution_capacity_cache,
        get_scenario_repository,
    )
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    data = folder / "db"
    data.mkdir(parents=True, exist_ok=True)
    database = (data / "capa_simulation.duckdb").resolve()
    get_scenario_repository(str(database))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    try:
        app = create_host(folder / "www", data_dir=data)
        first = home_blocks(app)
        assert "home/error" not in first, first.get("home/error")
        comparison = _create_comparison_scenario(database, 0.5)
        cells = _bottleneck_cells(first)
        assert len(cells) >= 2, "앞 두 계산 달의 B/N 공정을 찾지 못했다"
        (low_process, low_month, low_rate), (high_process, high_month, _) = cells[:2]
        adjusted = (
            (low_process, low_month, (LOWERED_RATE - low_rate) * 100),
            (high_process, high_month, RAISED_BY),
        )
        DuckDBScenarioRepository(database).replace_global_execution_capacity(
            pd.DataFrame(
                {
                    "생산계획년월": [month for _, month, _ in adjusted],
                    "공정": [process for process, _, _ in adjusted],
                    "증감 확보율": [delta for _, _, delta in adjusted],
                    "비고": ["시험 보정" for _ in adjusted],
                }
            ),
            source="시험",
        )
        clear_global_execution_capacity_cache()
        yield HomeScene(app, database, comparison, adjusted)
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
        calc_entry.forget_rechecks()
        from capa_simulation.persistence.cache import clear_global_execution_capacity_cache

        clear_global_execution_capacity_cache()


def _bottleneck_cells(blocks: Mapping[str, Any]) -> list[tuple[str, int, float]]:
    """LOB B/N 막대(이름 `B/N 공정`)의 이동 정보에서 공정 · 달 · 확보율(달 차례, 공정 있는 칸만 —
    값 막대 hover 칸 둘째가 확보율)."""
    cells: dict[int, tuple[str, int, float]] = {}
    for trace in blocks["home/lob.months"]["data"]:
        if trace.get("type") != "bar" or trace.get("name") != "B/N 공정":
            continue
        for row in trace.get("customdata") or []:
            process, month = row[-LINK_WIDTH], row[-LINK_WIDTH + 1]
            if process:
                cells[int(month)] = (str(process), int(month), float(row[1]))
    return [cells[month] for month in sorted(cells)]
