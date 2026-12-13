# Purpose: HOME 라벨 칸 200 손질을 상수 200 으로 지은 그림과 맞대고 허용 밖 바뀜 0 을 지킨다.

"""HOME 라벨 칸 200(`home_touch.fit_labels` — 2026-12-13 보드 답 home-frame 나).

- **맞대기(oracle)**: 시험 안에서만 라벨 칸 상수를 이름으로 들여온 모듈마다 200 으로 바꾸고
  (import 때 셈해 둔 풍선 줄 폭도 같은 차로) 손질 표를 비워 지은 그림(「200 그림」)과, 260 그림을
  손질한 응답을 맞댄다 — 라벨 그림 넷이 사전째 같다. 갈리는 곳은 제품별 비중 범례 글 하나다(200
  그림 함수도 앞을 남겨 「DEMO PRODU…」 둘이 같아진다 — 새 HOME 은 끝을 남김, 여쭘 4 답 전 기본).
  그 글만 비우고 맞대고 범례는 따로 단언한다.
- 서버 코드에서 상수를 바꾸는 길은 쓰지 않는다(프로세스 공용 칸 — 다른 화면 요청에 샌다).
- 응답 길(질의 꼴 · 상세 계획 · 어둠 · 두 부품 공식버전 · 주요공정 프리셋)과 그림 함수 길(표본이
  세우지 못하는 긴 이름 · 부품 · 알약 줄 · 긴 공정 이름)에서 맞댄다.
- 같은 폭(260)으로 손질하면 받은 그림 그대로다 — 손질이 지금 그림 함수의 셈을 같은 차례로 따른다.
- **허용 밖 바뀜 0**: 이 카드 줄만 뺀 응답(`specs_without`)과 손질 응답의 바뀐 경로가 덩이마다 허용
  목록 안이고, 라벨 그림 밖 덩이는 바뀌지 않는다.
"""

from __future__ import annotations

import html
import sys
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import replace
from datetime import date
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, cast

import pandas as pd
import pytest
from custom_key_tables import PART_A, PART_B
from home_touch_support import (
    FIGURE_NAMES,
    SHAPES,
    HomeScene,
    _bottleneck_cells,
    changed_paths,
    home_blocks,
    home_scene,
    home_specs,
    outside,
    specs_without,
    untouched_specs,
)
from home_two_part_app import publish_two_part_revision

from capa_simulation import settings
from capa_simulation.api import calc_entry, home_touch, home_view
from capa_simulation.api.figures import spec_of
from capa_simulation.api.home_touch import Touch, TouchContext
from capa_simulation.components import (
    home_dimensions,
    home_key_process_figures,
    home_lob_figures,
    home_plan_detail_figures,
)
from capa_simulation.components.home_figure_common import _fit_part_label, _text_width_units
from capa_simulation.components.process_labels import ProcessLabels
from capa_simulation.services.product_parts import PART_NOT_SPLIT
from capa_simulation.services.securement_threshold import SecurementThresholds

LEDGER = "hc-frame-na"
WIDTH = home_view.HOME_LABEL_WIDTH_PX
LABEL_BLOCKS = home_touch.LABEL_BLOCKS
# 라벨 칸 상수를 이름으로 들여온 HOME 라벨 그림 길의 모듈 — 맞대기가 200 으로 바꾸는 곳
# (`test_the_oracle_patches_every_module_on_the_label_path` 가 길을 따라 다시 찾는다).
PATCHED: tuple[ModuleType, ...] = (
    home_dimensions,
    home_lob_figures,
    home_plan_detail_figures,
    home_key_process_figures,
)
# 손질 응답에서 허용한 바뀜(`changed_paths` 경로 glob). 계획 세부수량은 글 trace 를 폭에 맞춰
# 다시 지어(자르는 축 · 풍선 막대가 늘고 줆) trace 목록 · x 축 칸이 통째로 바뀔 수 있다 — 그 안은
# 맞대기가 사전째 본다.
ALLOWED: Mapping[str, tuple[str, ...]] = {
    "lob.labels": ("layout.annotations[*].text", "layout.annotations[*].hovertext"),
    "plan_detail.labels": (
        "data",
        "data[*]",
        "layout.xaxis*",
        "layout.plot_bgcolor",
        "layout.annotations[*].x",
    ),
    "key_process.labels": ("layout.annotations[*].text",),
    "bottleneck.labels": (),
}
LONG_PROCESS = "DEMO 아주 긴 이름의 주요공정 Compression Mold Line"


@pytest.fixture(scope="module")
def scene(tmp_path_factory: pytest.TempPathFactory) -> Iterator[HomeScene]:
    """S0 장면 + 주요공정 프리셋 하나(표본 B/N 공정 둘 — 이름 주석이 서게)."""
    from capa_simulation.persistence.cache import clear_global_key_process_cache
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    with home_scene(tmp_path_factory.mktemp("home-labels")) as made:
        cells = _bottleneck_cells(home_blocks(made.app))
        processes = list(dict.fromkeys(process for process, _, _ in cells))
        DuckDBScenarioRepository(made.database).replace_global_key_process_presets(
            [("시험 프리셋", processes)], source="시험"
        )
        clear_global_key_process_cache()
        try:
            yield made
        finally:
            clear_global_key_process_cache()


@contextmanager
def two_part_app(folder: Path) -> Iterator[Any]:
    """두 부품 공식버전을 발행한 빈 저장소 위 앱(`test_plan_detail_figures` 의 두 부품 길). 앱은
    설정 경로를 제 저장소로 돌리므로 끝나면 되돌린다(모듈 장면 앱이 뒤 시험에서 제 저장소를
    읽게)."""
    from capa_simulation.api.host import create_host

    data = folder / "db"
    data.mkdir()
    database = (data / "capa_simulation.duckdb").resolve()
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    try:
        publish_two_part_revision(database)
        yield create_host(folder / "www", data_dir=data)
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
        calc_entry.forget_rechecks()


@contextmanager
def built_at(width: int, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """라벨 칸 상수를 이름으로 들여온 모듈마다 `width` 로(import 때 셈해 둔 풍선 줄 폭도 같은
    차로) — 그 안에서 지은 그림이 「`width` 그림」 이다."""
    hover_offset = (
        home_plan_detail_figures.DETAIL_HOVER_LINE_MAX_PX
        - home_dimensions.DASHBOARD_LABEL_COLUMN_WIDTH_PX
    )
    with monkeypatch.context() as patch:
        for module in PATCHED:
            patch.setattr(module, "DASHBOARD_LABEL_COLUMN_WIDTH_PX", width)
        patch.setattr(home_plan_detail_figures, "DETAIL_HOVER_LINE_MAX_PX", width + hover_offset)
        yield


def oracle_specs(app: Any, query: str, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """손질 표를 비우고 라벨 칸 상수 200 으로 지은 같은 응답의 그림 덩이."""
    with built_at(WIDTH, monkeypatch), monkeypatch.context() as patch:
        patch.setattr(home_touch, "TOUCHES", ())
        return home_specs(app, query)


def _legend_entries(spec: Mapping[str, Any]) -> list[tuple[int, str, str]]:
    """범례 칸 주석(자리 · 색 네모 머리 · 이름 글)."""
    found = []
    for index, annotation in enumerate(spec["layout"].get("annotations") or []):
        match = home_touch._LEGEND_ENTRY.fullmatch(str(annotation.get("text") or ""))
        size = (annotation.get("font") or {}).get("size")
        if match and size == home_lob_figures.PRODUCT_SHARE_LEGEND_FONT_SIZE_PX:
            found.append((index, match.group(1), match.group(2)))
    return found


def _without_legend_names(spec: Mapping[str, Any]) -> dict[str, Any]:
    """범례 이름 글만 비운 사본(맞대기가 갈리는 한 곳)."""
    layout = dict(spec["layout"])
    annotations = [dict(note) for note in layout.get("annotations") or []]
    for index, swatch, _ in _legend_entries(spec):
        annotations[index]["text"] = swatch
    layout["annotations"] = annotations
    return {**spec, "layout": layout}


def _assert_matches_the_oracle(touched: Mapping[str, Any], oracle: Mapping[str, Any]) -> None:
    for name in LABEL_BLOCKS:
        left, right = touched[name], oracle[name]
        if name == "lob.labels":
            left, right = _without_legend_names(left), _without_legend_names(right)
        assert left == right, name


def _assert_legend_fits(spec: Mapping[str, Any]) -> None:
    """범례 이름이 200 예산 안 · 서로 다름 · 줄였으면 온전한 이름이 그 주석 `hovertext` 이고 끝을
    남긴 글(또는 겹친 이름끼리 갈리는 자리부터 남긴 글)이다."""
    budget = home_touch.legend_name_budget_units(WIDTH)
    annotations = spec["layout"]["annotations"]
    texts = []
    for index, _, text in _legend_entries(spec):
        full = annotations[index].get("hovertext") or text
        assert _text_width_units(text) <= budget + 1e-9, text
        if text != full:
            core = text.strip("…")
            assert text.startswith("…") and core and core in full, (text, full)
        texts.append(text)
    assert len(set(texts)) == len(texts), texts


# --------------------------------------------------------------------------- 맞대기 — 응답 길
CASES = [
    *((shape, {}) for shape in SHAPES),
    ("gap", {"theme": "dark"}),
    ("base", {"customer": 1}),
    ("gap", {"customer": 1}),
]


@pytest.mark.parametrize(("shape", "extra"), CASES, ids=lambda value: str(value))
def test_touched_label_figures_match_the_figures_built_at_the_home_width(
    scene: HomeScene, shape: str, extra: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    query = scene.query(shape, **extra)
    touched = home_specs(scene.app, query)
    oracle = oracle_specs(scene.app, query, monkeypatch)
    before = untouched_specs(scene.app, query, monkeypatch)
    # 맞대기가 무는지 — 손질 전(260) 그림은 200 그림과 다르다(표본 제품 이름이 200 의 제품 칸을 넘어
    # 자르는 축 · 풍선 막대가 서고, 범례 이름이 더 줄어든다).
    assert before["plan_detail.labels"] != oracle["plan_detail.labels"]
    assert before["lob.labels"] != touched["lob.labels"]
    _assert_matches_the_oracle(touched, oracle)
    _assert_legend_fits(touched["lob.labels"])


def test_the_preset_scene_draws_key_process_names(scene: HomeScene) -> None:
    """프리셋 장면은 주요공정 이름 주석이 선다(맞대기가 그 줄을 본다)."""
    blocks = home_blocks(scene.app)
    assert blocks["home/key_process.labels"]["layout"]["annotations"][1]["text"] != (
        home_key_process_figures.KEY_PROCESS_EMPTY_NOTICE
    )


def test_the_oracle_patches_every_module_on_the_label_path() -> None:
    """그림 함수 길(`home_figures` 파사드가 들여온 이름의 모듈 — 그 모듈들이 들여온 이름까지)에서
    라벨 칸 상수를 이름으로 가진 모듈이 맞대기가 바꾸는 모듈 그대로다. 새 모듈이 상수를 들여오면 이
    시험이 먼저 깨진다(그 모듈도 바꿔야 200 그림이 된다)."""
    from capa_simulation.components import home_figures

    seen: set[str] = set()
    todo = [home_figures.__name__]
    while todo:
        name = todo.pop()
        if name in seen or name not in sys.modules:
            continue
        seen.add(name)
        for value in vars(sys.modules[name]).values():
            owner = (
                value.__name__
                if isinstance(value, ModuleType)
                else getattr(value, "__module__", "")
            )
            if isinstance(owner, str) and owner.startswith("capa_simulation.components."):
                todo.append(owner)
    holders = {
        name for name in seen if hasattr(sys.modules[name], "DASHBOARD_LABEL_COLUMN_WIDTH_PX")
    }
    assert holders == {module.__name__ for module in PATCHED}


# --------------------------------------------------------------------------- 같은 폭이면 그대로
def _captured_context(app: Any, query: str, monkeypatch: pytest.MonkeyPatch) -> TouchContext:
    held: list[TouchContext] = []

    def keep(spec: dict[str, Any], ctx: TouchContext) -> dict[str, Any]:
        held.append(ctx)
        return spec

    with monkeypatch.context() as patch:
        patch.setattr(home_touch, "TOUCHES", (Touch("hc-test", "lob.labels", keep),))
        home_specs(app, query)
    [ctx] = held
    return ctx


@pytest.mark.parametrize("shape", SHAPES)
def test_fitting_at_the_source_width_gives_back_the_figure_it_got(
    scene: HomeScene, shape: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """손질은 지금 그림 함수의 셈을 같은 차례로 따른다 — 라벨 칸 상수 폭(260)으로 손질하면 받은 그림
    그대로다(범례 끝 남김도 들어가는 이름은 그대로)."""
    query = scene.query(shape)
    before = untouched_specs(scene.app, query, monkeypatch)
    ctx = replace(
        _captured_context(scene.app, query, monkeypatch),
        label_width=home_dimensions.DASHBOARD_LABEL_COLUMN_WIDTH_PX,
    )
    for name in LABEL_BLOCKS:
        spec = before[name]
        if name == "lob.labels":
            # 260 범례는 앞을 남긴 줄임이다 — 끝 남김과 갈리는 글만 비우고 맞댄다.
            assert _without_legend_names(home_touch.fit_labels(spec, ctx, block=name)) == (
                _without_legend_names(spec)
            )
            continue
        assert home_touch.fit_labels(spec, ctx, block=name) == spec, name


# --------------------------------------------------------------------------- 허용 밖 바뀜 0
@pytest.mark.parametrize("shape", SHAPES)
def test_the_label_touch_changes_only_the_allowed_paths(
    scene: HomeScene, shape: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    query = scene.query(shape)
    before = specs_without(scene.app, query, monkeypatch, LEDGER)
    after = home_specs(scene.app, query)
    assert set(before) == set(after)
    for name in after:
        paths = changed_paths(before[name], after[name])
        assert outside(paths, ALLOWED.get(name, ())) == [], name
    assert changed_paths(before["lob.labels"], after["lob.labels"])
    assert set(FIGURE_NAMES) - set(LABEL_BLOCKS) <= set(after)


def test_the_table_carries_one_row_for_each_label_figure() -> None:
    rows = [(touch.ledger, touch.block) for touch in home_touch.TOUCHES_L0B]
    assert rows == [(LEDGER, name) for name in LABEL_BLOCKS]


# --------------------------------------------------------------------------- 그림 함수 길
def _context(width: int, *, done: Any = None, frames: Any = None) -> TouchContext:
    return TouchContext(
        done=cast(Any, done),
        frames=cast(Any, frames),
        mode="light",
        today=date(2026, 12, 14),
        label_width=width,
    )


def _part_detail(*, customer: bool) -> pd.DataFrame:
    """긴 제품 이름 · 부품 둘로 가른 제품 · 긴 거래선 — 표본이 세우지 못하는 줄."""
    frame = pd.DataFrame(
        {
            "제품정보": [
                "DEMO-H12A",
                "DEMO-H12A",
                "DEMO-VERY-LONG-PRODUCT-NAME-H16B",
                "데모 아주 긴 한글 제품 이름 열두단",
                "DEMO illi jill",
            ],
            "CUSTOM": [PART_A, PART_B, PART_NOT_SPLIT, PART_NOT_SPLIT, PART_NOT_SPLIT],
            "Stack": ["12H", "12H", "16H-LONG-STACK-NAME", "8H", "4H"],
            "202608": [1000.0, 500.0, 300.0, 200.0, 100.0],
            "202609": [2000.0, 600.0, 300.0, 0.0, 100.0],
        }
    )
    if customer:
        frame.insert(3, "Customer", ["DEMO_CUSTOMER_WITH_A_LONG_NAME_X"] * 5)
    return frame


@pytest.mark.parametrize("customer", [False, True])
@pytest.mark.parametrize(
    "sides", [None, ["current", None, "comparison", "current", None]], ids=["plain", "pills"]
)
def test_plan_detail_labels_match_the_figure_built_at_the_home_width(
    customer: bool, sides: list[str | None] | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.components.home_figures import build_plan_detail_figures
    from capa_simulation.services.dashboard import (
        PRODUCTION_DETAIL_CUSTOMER_DIMENSIONS,
        PRODUCTION_DETAIL_DIMENSIONS,
    )

    detail = _part_detail(customer=customer)
    dimensions = list(
        PRODUCTION_DETAIL_CUSTOMER_DIMENSIONS if customer else PRODUCTION_DETAIL_DIMENSIONS
    )

    def labels() -> dict[str, Any]:
        figure, _ = build_plan_detail_figures(
            production_detail=detail,
            month_labels=["202608", "202609"],
            detail_dimensions=dimensions,
            comparison_detail=detail if sides else None,
            row_sides=sides,
        )
        return spec_of(figure)

    source = labels()
    with built_at(WIDTH, monkeypatch):
        oracle = labels()
    ctx = _context(
        WIDTH,
        done=SimpleNamespace(plan_detail_dimensions=tuple(dimensions)),
        frames=SimpleNamespace(plan_detail=lambda: SimpleNamespace(detail=detail, row_sides=sides)),
    )
    touched = home_touch.fit_labels(source, ctx, block="plan_detail.labels")
    assert source != oracle
    assert touched == oracle
    at_source = replace(ctx, label_width=home_dimensions.DASHBOARD_LABEL_COLUMN_WIDTH_PX)
    assert home_touch.fit_labels(source, at_source, block="plan_detail.labels") == source
    # 줄인 글은 200 칸 예산 안이다(가운데 정렬 — 칸 양쪽 여백을 뺀 폭).
    _assert_plan_texts_fit(touched, dimensions)


def _assert_plan_texts_fit(spec: Mapping[str, Any], dimensions: Sequence[str]) -> None:
    from capa_simulation.components.home_figure_common import _table_label_width_units
    from capa_simulation.components.home_plan_detail_figures import (
        DETAIL_LABEL_INSET_PX,
        DETAIL_VALUE_FONT_SIZE_PX,
    )
    from capa_simulation.services.dashboard import DETAIL_DIMENSION_WIDTHS

    columns = [column for column in dimensions if column != "CUSTOM"]
    widths = [DETAIL_DIMENSION_WIDTHS.get(column, 1.0) for column in columns]
    starts = [sum(widths[:index]) for index in range(len(widths))]
    for trace in spec["data"]:
        if trace.get("mode") != "text" or trace["textfont"]["size"] != DETAIL_VALUE_FONT_SIZE_PX:
            continue
        for x, text in zip(trace["x"], trace["text"], strict=True):
            column = max(index for index, start in enumerate(starts) if start <= x)
            room = widths[column] / sum(widths) * WIDTH - 2 * DETAIL_LABEL_INSET_PX
            units = min(_text_width_units(text), _table_label_width_units(text))
            assert units * DETAIL_VALUE_FONT_SIZE_PX <= room + 1e-6, text


@pytest.mark.parametrize(
    "names",
    [
        [LONG_PROCESS, "DEMO-A"],
        [
            "DEMO & <LONG> PROCESS NAME FOR THE KEY HEATMAP",
            "공정 이름이 아주 긴 데모 주요공정 하나",
        ],
        [],
    ],
    ids=["long", "escaped", "empty"],
)
def test_key_process_labels_match_the_figure_built_at_the_home_width(
    names: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.components.home_figures import build_key_process_heatmap_figures

    rates = pd.DataFrame(
        {
            "생산계획년월": [202601] * len(names),
            "공정": names,
            "확보율": [1.0] * len(names),
            "가용대수": [1.0] * len(names),
            "소요대수": [1.0] * len(names),
        }
    )

    def labels() -> dict[str, Any]:
        figure, _ = build_key_process_heatmap_figures(
            securement_rate=rates,
            key_processes=names,
            month_labels=["26.01"],
            thresholds=SecurementThresholds(1.095, 0.995),
        )
        return spec_of(figure)

    source = labels()
    with built_at(WIDTH, monkeypatch):
        oracle = labels()
    ctx = _context(WIDTH, done=SimpleNamespace(applied_key_processes=names, labels=ProcessLabels()))
    touched = home_touch.fit_labels(source, ctx, block="key_process.labels")
    assert touched == oracle
    assert (source != oracle) == bool(names)
    budget = (WIDTH - 2 * home_dimensions.KEY_PROCESS_NAME_INSET_PX) / (
        home_dimensions.KEY_PROCESS_NAME_FONT_SIZE_PX
    )
    for annotation in touched["layout"]["annotations"][1:]:
        if annotation["text"] != home_key_process_figures.KEY_PROCESS_EMPTY_NOTICE:
            assert _text_width_units(html.unescape(annotation["text"])) <= budget


@pytest.mark.parametrize("name", ["DEMO-A", LONG_PROCESS, "A & B <공정>", "x" * 80, "공정" * 30])
def test_the_key_process_name_follows_the_figure_function_at_its_width(name: str) -> None:
    assert home_touch.key_process_name_markup(
        name, home_dimensions.DASHBOARD_LABEL_COLUMN_WIDTH_PX
    ) == home_key_process_figures._key_process_name_markup(name)


# --------------------------------------------------------------------------- 범례 끝 남김
def test_the_legend_budget_follows_the_figure_function_at_its_width() -> None:
    assert home_touch.legend_name_budget_units(
        home_dimensions.DASHBOARD_LABEL_COLUMN_WIDTH_PX
    ) == pytest.approx(home_lob_figures._legend_name_budget_units())


@pytest.mark.parametrize(
    "names",
    [
        ["DEMO-H12A", "DEMO-H12B", "DEMO-H12C", "DEMO-H8A", "기타"],
        ["DEMO PRODUCT A", "DEMO PRODUCT B"],
        [f"DEMO-H12A ({PART_A})", f"DEMO-H12A ({PART_B})", "DEMO-H12A (-)"],
        ["DEMO_ALPHA_SHARED_TAIL_X", "DEMO_BRAVO_SHARED_TAIL_X", "DEMO_GAMMA_SHARED_TAIL_X"],
        ["SHARED_TAIL_X", "DEMO_SHARED_TAIL_X"],
    ],
    ids=["tails", "sample", "parts", "same-tail", "suffix"],
)
def test_legend_names_keep_their_end_and_stay_apart(names: list[str]) -> None:
    budget = home_touch.legend_name_budget_units(WIDTH)
    fitted = home_touch.fit_legend_names(names, budget)
    assert len(set(fitted)) == len(fitted), fitted
    for name, text in zip(names, fitted, strict=True):
        assert _text_width_units(text) <= budget + 1e-9, text
        if _text_width_units(name) <= budget:
            assert text == name
            continue
        assert text.startswith("…") or text.endswith("…"), text
        assert text.strip("…") in name, (text, name)


def test_a_legend_name_that_fits_stays_whole_and_a_cut_name_keeps_its_end() -> None:
    budget = home_touch.legend_name_budget_units(WIDTH)
    [kept, cut] = home_touch.fit_legend_names(["DEMO-A", "DEMO-VERY-LONG-H12A"], budget)
    assert kept == "DEMO-A"
    assert cut.startswith("…") and cut.endswith("H12A")
    # 200 그림 함수(앞을 남김)는 끝 글자만 다른 두 이름을 같은 글로 만든다 — 끝 남김이 고른 까닭.
    front = [
        _fit_part_label(name, PART_NOT_SPLIT, budget, _text_width_units)
        for name in ("DEMO PRODUCT A", "DEMO PRODUCT B")
    ]
    assert front[0] == front[1]


# --------------------------------------------------------------------------- 폭 칸
def test_the_home_layout_pins_the_new_label_column_and_other_screens_keep_theirs() -> None:
    """새 HOME 만 200 — 같은 상수를 쓰는 공정 Capa 상세 · 제약 시뮬레이션 · 가용설비 GAP 은 260
    그대로(상수를 바꾸지 않음)."""
    assert home_view.layout()["label_width"] == WIDTH == 200
    assert home_dimensions.DASHBOARD_LABEL_COLUMN_WIDTH_PX == 260
    root = Path(home_view.__file__).parent
    for other in (
        "constraint_simulation_view.py",
        "process_detail_view.py",
        "availability_gap_view.py",
    ):
        source = (root / other).read_text(encoding="utf-8")
        assert "DASHBOARD_LABEL_COLUMN_WIDTH_PX" in source and "HOME_LABEL_WIDTH_PX" not in source


def test_a_split_part_revision_matches_the_figures_built_at_the_home_width(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """두 부품 공식버전(제품 칸 글이 부품 이름표 — 형제 부품을 넘겨 줄임 · 과거 달 「제품 (-)」 범례
    줄 · 상세 계획 거래선 칸)."""
    from home_touch_support import encode

    with two_part_app(tmp_path) as app:
        for extra in ({}, {"past": 1}, {"customer": 1}):
            query = encode(extra)
            touched = home_specs(app, query)
            oracle = oracle_specs(app, query, monkeypatch)
            texts = [
                text
                for trace in touched["plan_detail.labels"]["data"]
                if trace.get("mode") == "text"
                for text in trace["text"]
            ]
            # 200 제품 칸에는 부품 이름표가 부품 끝만 남는다(「(…O_CUSTOM_A)」) — 두 부품은 다른 글.
            parts = [text for text in texts if text.endswith(")")]
            assert len(parts) == len(set(parts)) == 2, (extra, texts)
            assert parts[0].endswith(f"{PART_A[-1]})") and parts[1].endswith(f"{PART_B[-1]})")
            _assert_matches_the_oracle(touched, oracle)
            _assert_legend_fits(touched["lob.labels"])
