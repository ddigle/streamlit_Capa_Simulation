# Purpose: (지문 2단 · 환경 값이 있을 때만) 지금 앱 화면을 사본 DB 로 그려 덩이 지문을 뜬다.

"""지문 대조 2단 — 지금 앱이 **실제로 그린 값**을 AppTest(브라우저 없이 화면 코드를 돌리는 Streamlit
시험
도구)로 받아 적는다. 새 서버 창구 응답(`scripts/fp_api.py`)과 견줄 기준이다(설계 `fingerprint.md`
1-1 ·
5-2 — 화면에서 떼어 낸 함수끼리 견주면 늘 같으므로, 떼기 전 지금 화면을 기준으로 둔다).

보통 시험이 아니다. `scripts/fp_screens.py` 가 환경 값을 주어 **이 파일 하나만 도는 pytest
프로세스**로
부른다 — `tests/conftest.py` 의 v2 컴포넌트 대역이 있어야 둘째 AppTest 부터 「not registered」 로
죽지
않고, 다른 시험이 진짜 오늘로 채운 캐시 칸을 꺼내 쓰지 않게 시작 때 캐시를 비운다. 환경 값이 없으면
건너뛴다.

환경 값: `FP_SIM_DB` · `FP_EQ_DB`(합성 DB 원본 — 여기서 다시 복사해 쓴다) · `FP_OUT`(지문 목록 json)
·
`FP_TODAY`(YYYY-MM-DD) · `FP_PAGES`(쉼표 — 비우면 등록표에 덩이가 있는 화면, `FP_RAW` 면 전부) ·
`FP_TABS`(1 이면 stateful 탭을 하나씩 열어 본다) · `FP_RAW`(1 이면 등록표 밖 덩이도 자리 번호로 —
등록표를 채울 다음 웨이브의 재료이자 「오늘」 얼리기 확인용) · `FP_KEEP`(1 이면 합성 표본일 때만
값도
싣는다) · `FP_REGISTRY`(등록표 경로 — 비우면 `scripts/fp_registry.json`) · `FP_MODULES_ROOT`(모듈 켬
회차 — `tests/conftest.py` 가 없는 자리로 돌린 모듈 뿌리를 이 시험 안에서만 다시 켠다. 머리
`modules` 에 그 판의 정체) · `FP_THEME`(dark 면 어둡게 회차 — 화면마다 주소 인자 `theme` 로 그리고
머리 `theme` 에 적는다. 서버 그림 · 표 색이 테마를 따르는 덩이를 어둡게도 견준다) · `FP_ROUND`(지문
회차 — 등록표 `rounds` 의 그 회차 세션 값을 모든 화면에 넣고 머리 `round` 에 이름을 적는다. 빈 설비
DB 회차는 「샘플 데이터」 끔).
"""

from __future__ import annotations

import datetime as real_dt
import html
import json
import os
import re
import shutil
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pandas as pd
import pytest
import streamlit as st
from streamlit.delta_generator import DeltaGenerator
from streamlit.testing.v1 import AppTest

from capa_simulation import module_failures, module_registry
from capa_simulation.alerts import marker_notes
from capa_simulation.api import table_csv
from capa_simulation.navigation import ALL_SPECS, CONDITIONS_SECTION

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import fp_core  # noqa: E402
import fp_registry  # noqa: E402
import fp_today  # noqa: E402

APP = ROOT / "app.py"
# 껍데기 알림 코드 머리 — 등록표 `alerts` 덩이의 scope 가 가른다(나머지는 화면 알림).
SHELL_ALERT_PREFIXES = ("GL-",)
# 표 컴포넌트가 브라우저와 주고받는 표지 — 세션 · 회차마다 바뀐다(같은 DB 두 번에서 관측 — 설계
# 4-2).
PROTOCOL_KEYS = frozenset({"base", "shell", "gen"})
# 그리드 껍데기에서 표 본문 밖 칸(호스트 · 지문 · 글 · 팔레트 · 줄 높이 · 상한 · 후보) — 등록표
# `component` · `body` 는 본문(`edit_grid_payload.encode_table` 꼴)만 견준다.
SHELL_ONLY_KEYS = frozenset(
    {"rowHeight", "headHeight", "host", "baseKey", "texts", "palette", "limits", "suggest"}
)
ROOTS = {0: "main", 1: "sidebar", 2: "event", 3: "bottom"}
TEXT_KINDS = frozenset(
    {
        "markdown",
        "caption",
        "heading",
        "text",
        "code",
        "alert",
        "error",
        "warning",
        "info",
        "success",
    }
)
_ICON = re.compile(r":material/[a-z_]+:\s*")
# 등록표가 팝오버 덩이(`popover` source)로 따로 뜨는 팝오버의 key — 그 안 표는 본문 자리 번호에서
# 뺀다(`resolve` 의 dataframe). 뜨기 시작 때 등록표에서 채운다(`test_capture_screens`).
POPOVER_BLOCK_KEYS: set[str] = set()


class PositionMismatch(AssertionError):
    """등록표가 적은 자리 수와 화면이 다르다 — 표 하나가 더 서면 뒤 번호가 밀리므로 멈춘다.
    `found` · `expected` 는 이 회차 화면에서 센 수 · 등록표 수 — 멈춘 회차(`stopped_render`)에서
    등록표보다 적으면 멈춘 자리 뒤 요소가 서지 않은 것이라 덩이 없음으로 본다."""

    def __init__(self, message: str, found: int | None = None, expected: int | None = None) -> None:
        super().__init__(message)
        self.found = found
        self.expected = expected

    @property
    def fewer(self) -> bool:
        return self.found is not None and self.expected is not None and self.found < self.expected


# 멈춘 회차의 표지 — 「데이터 Error」 마크 · 빈 상태 회색 한 줄(`components.data_error_mark`
# 의 MARK_CLASS · EMPTY_CLASS — 같은 글자). 멈춘 자리 뒤 요소는 서지 않는다.
STOP_MARK_CLASSES = ("capa-data-error-mark", "capa-empty-state")
# 멈춘 회차에 빈 목록으로 남는 글 덩이 — 새 서버는 서지 않는 덩이의 키를 두지 않는다(봉투 계약).
STOPPED_EMPTY_KINDS = frozenset({"text", "items"})


def stopped_render(found: list[Leaf]) -> bool:
    """이 회차 본문에 멈춤 표지(마크 · 빈 상태 줄)가 섰나 — 화면 · 탭이 `st.stop()` 으로 멈춘
    회차."""
    return any(
        leaf.kind == "html" and any(name in leaf.element.proto.body for name in STOP_MARK_CLASSES)
        for leaf in found
        if leaf.area == "main"
    )


def stopped_absent(block: fp_core.Block | None) -> bool:
    """멈춘 회차에서 덩이 없음으로 볼 빈 글 덩이인가(머리 · 요약 · 글 줄 — 알림 · 지표는 아님)."""
    return block is not None and block.get("kind") in STOPPED_EMPTY_KINDS and block.get("n") == 0


# 어둡게 회차(`FP_THEME`) — 비면 밝게(기본).
THEME: str = os.environ.get("FP_THEME", "").strip()
# 지문 회차(`FP_ROUND` — 등록표 `rounds`) — 비면 보통 회차.
ROUND: str = os.environ.get("FP_ROUND", "").strip()


@dataclass
class Recorded:
    downloads: list[dict[str, Any]] = field(default_factory=list)
    components: list[dict[str, Any]] = field(default_factory=list)
    tabs: list[tuple[str, tuple[str, ...]]] = field(default_factory=list)
    # 상태색 카드(`status_metric.render_status_metric`)의 이름표 → tone. 맨 `st.metric` 은 평상.
    tones: dict[str, str] = field(default_factory=dict)
    # 계층 월 표(`render_hierarchical_monthly_table`)에 넘긴 프레임 · 인자 — 등록표 `month_table`.
    month_tables: list[dict[str, Any]] = field(default_factory=list)

    def clear(self) -> None:
        self.downloads.clear()
        self.components.clear()
        self.tabs.clear()
        self.tones.clear()
        self.month_tables.clear()


RECORD = Recorded()


@dataclass(frozen=True)
class Leaf:
    """나무의 잎 하나 — 뿌리(main · sidebar · event · bottom)와 둘러싼 펼침 상자 이름, 둘러싼
    팝오버의 key(`popover` — 팝오버 덩이로 따로 뜨는 팝오버 안 표는 본문 자리 번호에서 뺀다),
    둘러싼 칸들의 key(`boxes` — 사이드바 상자 `<slug>_box` 등)."""

    area: str
    expander: str | None
    element: Any
    popover: str | None = None
    boxes: tuple[str, ...] = ()
    # 둘러싼 `st.tabs` 탭 이름표(맨 안쪽) — 탭 밖 잎은 None(멈춤 마크를 화면째 멈춤 자리만 고를 때 —
    # `mark` 의 `outside_tabs`).
    tab: str | None = None

    @property
    def kind(self) -> str:
        return str(getattr(self.element, "type", type(self.element).__name__))


def walk(
    node: Any,
    area: str,
    expander: str | None,
    out: list[Leaf],
    popover: str | None = None,
    boxes: tuple[str, ...] = (),
    tab: str | None = None,
) -> None:
    children = getattr(node, "children", None)
    if isinstance(children, dict):
        # 펼침 상자 — 아이콘이 있으면 AppTest 가 `status` 블록으로 만든다(조건 카드는 아이콘이
        # 있다).
        is_box = getattr(node, "type", "") in ("expander", "status")
        label = getattr(node, "label", None) if is_box else None
        inner = fp_core.visible_text(str(label)) if label else expander
        key = getattr(node, "key", None)
        inner_boxes = (*boxes, str(key)) if key else boxes
        inner_popover = popover
        if getattr(node, "type", "") == "popover":
            inner_popover = str(key or "")
        inner_tab = str(getattr(node, "label", "")) if getattr(node, "type", "") == "tab" else tab
        for child in children.values():
            walk(child, area, inner, out, inner_popover, inner_boxes, inner_tab)
        return
    out.append(Leaf(area, expander, node, popover, boxes, tab))


def leaves(app: AppTest) -> list[Leaf]:
    out: list[Leaf] = []
    for index, node in app._tree.children.items():
        walk(node, ROOTS.get(index, f"root{index}"), None, out)
    return out


def element_text(element: Any) -> str:
    value = getattr(element, "value", None)
    if value is None:
        value = getattr(getattr(element, "proto", None), "body", "")
    return str(value)


def page_notes(found: list[Leaf]) -> list[dict[str, Any]]:
    notes: list[dict[str, Any]] = []
    for leaf in found:
        if leaf.kind == "html":
            notes.extend(marker_notes(leaf.element.proto.body))
    return notes


def column_config(element: Any) -> dict[str, Any]:
    raw = element.proto.columns
    parsed = json.loads(raw) if raw else {}
    return parsed if isinstance(parsed, dict) else {}


# --------------------------------------------------------------------------- 등록표 덩이 찾기
def sections(found: list[Leaf]) -> list[list[Leaf]]:
    """본문을 마크다운 머리(`#`)마다 구획으로 — 머리 앞 요소는 버린다."""
    out: list[list[Leaf]] = []
    for leaf in found:
        if leaf.area != "main":
            continue
        if leaf.kind == "markdown" and element_text(leaf.element).lstrip().startswith("#"):
            out.append([leaf])
        elif out:
            out[-1].append(leaf)
    return out


def styled_values(element: Any) -> pd.DataFrame | None:
    """Styler 를 건 표의 표시 글(Arrow `styler.display_values` — 데이터와 같은 칸 · 같은 줄 차례).
    Styler 가 없으면 None."""
    from streamlit import dataframe_util

    arrow = element.proto.arrow_data
    if not arrow.HasField("styler") or not arrow.styler.display_values:
        return None
    return dataframe_util.convert_arrow_bytes_to_pandas_df(arrow.styler.display_values)


def _table(element: Any, spec: fp_registry.BlockSpec, keep: bool) -> fp_core.Block:
    frame = element.value
    styled = styled_values(element)
    # 등록표 `normalize.frame_index` — 감춘 색인도 막대 「(index)」 · CSV index=1 로 보이는 칸이라
    # 색인을 걷기 전에 새 서버 칸(`table_csv.index_cells`)과 같은 꼴로 받아 둔다(12차 b49).
    index_cells = table_csv.index_cells(frame) if spec.normalize.get("frame_index") else None
    if spec.normalize.get("index") == "hidden":
        # 화면이 감춘 행 이름표(`hide_index=True`)는 견주지 않는다 — 새 서버 표는 이름표가 없다.
        frame = frame.reset_index(drop=True)
        styled = None if styled is None else styled.reset_index(drop=True)
    order = [str(name) for name in getattr(element.proto, "column_order", ())]
    if spec.normalize.get("column_order") and order:
        # 화면 표는 `column_order` 칸만 그 차례로 그린다(AppTest 값은 받은 틀 전부) — 새 서버 표는
        # 보이는 칸만 싣는다(가용설비 Main 호기 목록 · 비가동 호기 · Qual 일정 호기 목록).
        frame = frame.loc[:, [name for name in order if name in frame.columns]]
        styled = (
            None if styled is None else styled.loc[:, [n for n in order if n in styled.columns]]
        )
    display = None
    missing = None
    if spec.normalize.get("display"):
        display = fp_core.browser_display(frame, column_config(element), styled)
        missing = "unknown-format" if display is None else None
    block = fp_core.table_block(
        frame,
        key_columns=spec.key_columns,
        display=display,
        display_missing=missing,
        # 머리 꼴(이름표 · 칸 갈래 · 열 풍선 · 고름 선택지 — F4 · F5)은 보이는 글 견주기 없는 표도
        # 싣는다.
        header=fp_core.browser_header(
            frame, column_config(element), editable=bool(element.proto.editing_mode)
        ),
        keep_values=keep,
    )
    block["column_config"] = fp_core.h(element.proto.columns) if element.proto.columns else None
    if spec.normalize.get("frame_index"):
        block["frame_index"] = fp_core.frame_index_digest(index_cells)
    return block


def resolve(
    spec: fp_registry.BlockSpec, app: AppTest, found: list[Leaf], keep: bool
) -> fp_core.Block | None:
    """등록표 한 줄을 이 회차 화면에서 찾아 덩이로. 그 조건에 서지 않는 덩이면 None."""
    where = spec.apptest
    source = where["source"]
    for name in where.get("kept") or ():
        # 덩이의 세션 칸이 앱이 돈 뒤에도 그 값일 때만 선다 — 화면이 축 밖 달을 첫 달로 물려 그린
        # 회차(공정 Capa 상세 산출 근거 — `process_capa_view.viewed_month`)는 그 달 덩이가 아니다
        # (새 서버도 축 달만 싣는다).
        if app.session_state[name] != where["session"][name]:
            return None
    main = [leaf for leaf in found if leaf.area == "main"]
    side = [leaf for leaf in found if leaf.area == "sidebar"]
    if source == "title":
        titles = [element_text(leaf.element) for leaf in main if leaf.kind == "title"]
        return fp_core.text_block(titles[:1], keep_values=keep)
    if source == "section":
        parts = sections(found)
        if len(parts) != where["count"]:
            raise PositionMismatch(
                f"{spec.id}: 구획 {len(parts)}개 — 등록표는 {where['count']}개",
                len(parts),
                int(where["count"]),
            )
        part = parts[where["index"]]
        wanted = where["part"]
        if wanted == "heading":
            return fp_core.text_block([element_text(part[0].element)], keep_values=keep)
        if wanted == "metrics":
            pairs = [
                [str(leaf.element.label), str(leaf.element.value)]
                for leaf in part
                if leaf.kind == "metric"
            ]
            tones = [RECORD.tones.get(label) for label, _value in pairs]
            return fp_core.metrics_block(pairs, tones=tones, keep_values=keep) if pairs else None
        if wanted == "table":
            frames = [leaf for leaf in part if leaf.kind == "dataframe"]
            return _table(frames[0].element, spec, keep) if frames else None
        if where.get("head"):
            # 머리 캡션만 — 구획 머리 뒤 첫 위젯 · 표 앞까지(구획 머리 없는 다음 탭 글이 마지막
            # 구획에 붙지 않게 — Admin 라인 그룹 뒤 「부하 예외」 줄).
            head: list[Leaf] = []
            for leaf in part[1:]:
                if leaf.kind not in ("caption", "markdown"):
                    break
                head.append(leaf)
            part = [part[0], *head]
        # `outside_expander` 면 펼침 안 캡션은 뺀다(입력 비가동 「저장 이력 0건」 안 빈 이력 글 —
        # 이력 덩이 몫). 사람 글 막음(`literal_markdown` 의 역빗금 — 출처 「… 기준 정보/설비대수」
        # · 저장 메모)은 화면에 보이지 않으므로 걷는다(팝업 캡션 · 펼침 이름표 길과 같게).
        captions = [
            _MD_ESCAPE.sub(r"\1", element_text(leaf.element))
            for leaf in part
            if leaf.kind == "caption"
            and not (where.get("outside_expander") and leaf.expander is not None)
        ]
        return fp_core.text_block(captions, keep_values=keep) if captions else None
    if source == "alerts":
        notes = page_notes(found)
        shell = [n for n in notes if str(n.get("code", "")).startswith(SHELL_ALERT_PREFIXES)]
        page = [n for n in notes if not str(n.get("code", "")).startswith(SHELL_ALERT_PREFIXES)]
        return fp_core.alerts_block(shell if where["scope"] == "shell" else page, keep_values=keep)
    if source == "conditions":
        return fp_core.items_block(condition_items(side), keep_values=keep)
    if source == "card":
        label = str(where["label"])
        inside = [leaf for leaf in side if leaf.expander == label]
        if not inside:
            return None
        return fp_core.items_block([label, *leaf_texts(inside)], keep_values=keep)
    if source == "metrics":
        # 구획 머리 없는 화면의 본문 지표 카드 전부 — (이름, 값[, 회색 줄]) 차례 · 상태색.
        cards = [leaf.element for leaf in main if leaf.kind == "metric"]
        rows = [[str(c.label), str(c.value), *([str(c.delta)] if c.delta else [])] for c in cards]
        tones = [RECORD.tones.get(str(card.label)) for card in cards]
        return fp_core.metrics_block(rows, tones=tones, keep_values=keep) if rows else None
    if source == "menu":
        # `box` — 그 key 의 사이드바 상자 안 링크만(모듈 상자 `internal_modules_box` — 모듈 켬
        # 회차에만 선다, 없으면 덩이 없음), `skip_boxes` — 그 상자들 안 링크는 뺀다(바깥 틀 메뉴).
        box_key = str(where.get("box") or "")
        skipped = {str(name) for name in where.get("skip_boxes") or ()}
        links = [
            [str(leaf.element.proto.label), str(leaf.element.proto.page)]
            for leaf in side
            if leaf.kind == "page_link"
            and (not box_key or box_key in leaf.boxes)
            and not skipped & set(leaf.boxes)
        ]
        if box_key and not links:
            return None
        return fp_core.items_block(links, keep_values=keep)
    if source == "popover":
        return _popover_block(spec, app, found, keep)
    if source in ("dataframe", "figure"):
        kind = "dataframe" if source == "dataframe" else "plotly_chart"
        # 팝오버 덩이로 따로 뜨는 팝오버 안 표는 본문 자리 번호에 들지 않는다 — Admin 「모듈 상태」
        # 는 모듈 켬 회차에만 탭 줄 끝에 먼저 서서 뒤 표 번호를 민다. 다른 팝오버 안 표(「보유
        # 공정」 등)는 늘 서므로 자리 번호 그대로다.
        hits = [
            leaf for leaf in main if leaf.kind == kind and leaf.popover not in POPOVER_BLOCK_KEYS
        ]
        if where.get("column"):
            # 그 열이 있는 표만 센다 — 보기 안 표가 멈춰 서지 않은 회차에 같은 자리의 다른 표를
            # 잘못 집지 않게(가용설비 「확보율 교차검증」 — 늘 서는 다른 표가 뒤에 있다).
            hits = [
                leaf
                for leaf in hits
                if kind == "dataframe" and str(where["column"]) in leaf.element.value.columns
            ]
        if where.get("outside_expander"):
            # 펼침 밖 것만 센다 — 펼침 안 표(접힌 「추가 호기」 · 「비활성 층」)가 표본마다 서고
            # 사라져도
            # 차례가 흔들리지 않게(Space 「필요 단축」 층 목록).
            hits = [leaf for leaf in hits if leaf.expander is None]
        if where.get("in_expander"):
            # 이름표에 그 글이 든 펼침 안 것만 센다 — 빈 이력은 표 대신 캡션을 그려 본문 표 수가
            # 바뀌어도 자리를 잘못 짚지 않게(입력 비가동 「저장 이력 n건」).
            wanted_box = str(where["in_expander"])
            hits = [leaf for leaf in hits if wanted_box in (leaf.expander or "")]
        if "count" in where and len(hits) != where["count"]:
            raise PositionMismatch(
                f"{spec.id}: {kind} {len(hits)}개 — 등록표는 {where['count']}개",
                len(hits),
                int(where["count"]),
            )
        if where.get("order", 0) >= len(hits):
            return None
        element = hits[where.get("order", 0)].element
        if source == "figure":
            return fp_core.figure_block(element.proto.spec)
        return _table(element, spec, keep)
    if source == "main_texts":
        kinds = where.get("kinds")
        picked = [leaf for leaf in main if kinds is None or leaf.kind in kinds]
        texts = main_texts(picked, help_text=bool(where.get("help")))
        if where.get("plain"):
            texts = [fp_core.plain_markdown(text) for text in texts]
        return fp_core.items_block(texts, keep_values=keep)
    if source == "expanders":
        if where.get("labels"):
            # 펼침 상자 이름표만(사람 글 막음을 푼 글) — 이름표에 수를 싣는 상자(「저장 이력 n건」).
            labels = [row[0] for row in expander_rows(main)]
            return fp_core.items_block(labels, keep_values=keep) if labels else None
        # 펼침 상자가 하나도 없으면 덩이 없음(VOC 글 0 — 새 서버도 싣지 않고, 빈 글은 요약 덩이 몫).
        rows = expander_rows(main)
        return fp_core.items_block(rows, keep_values=keep) if rows else None
    if source == "month_table":
        return _month_table(spec, where, keep)
    if source == "heading":
        return fp_core.text_block(_headings(main, int(where.get("order", 0))), keep_values=keep)
    if source == "markdown" and where.get("after_title"):
        # 화면 제목(`st.title`) 바로 뒤 자리 칸에 이어 선 마크다운 줄들(다른 갈래 잎에서 멈춤) —
        # 제약 시뮬레이션 머리 줄 자리(`header_marks` — 멈춘 갈래만 채우고, 바로 뒤가 Guide 의
        # html).
        lines = _markdown_after_title(main)
        return fp_core.text_block(lines, keep_values=keep) if lines else None
    if source == "markdown" and where.get("after"):
        # 보이는 글이 `after` 인 머리 마크다운 바로 뒤에 이어 선 마크다운 줄들(다른 갈래 잎에서
        # 멈춤) — 제약 시뮬레이션 「개조 일정」 차수 줄. `or_caption` 이면 줄 대신 바로 뒤에 선 캡션
        # 하나(빈 상태 글 — 넣을 차수가 없을 때 「넣을 수 있는 차수가 없습니다.」)도 받는다.
        lines = _markdown_after(main, str(where["after"]), bool(where.get("or_caption")))
        return fp_core.text_block(lines, keep_values=keep) if lines else None
    if source == "markdown":
        wanted = str(where.get("contains", ""))
        texts = [
            element_text(leaf.element)
            for leaf in main
            if leaf.kind == "markdown" and leaf.expander is None
            and wanted in element_text(leaf.element)
        ]  # fmt: skip
        return fp_core.text_block(texts, keep_values=keep) if texts else None
    if source == "mark":
        # 멈춘 자리 한 칸(`components.data_error_mark.place_html`) — 「데이터 Error」 마크의
        # 보이는 칸 글 차례(칠한 칸 · 둘째 칸, 읽지 않는 아이콘 「!」 빼고) 또는 빈 상태 회색 한 줄.
        # 새 서버 오류 덩이의 `mark` · `next` · `line` 과 맞댄다(F1 — 멈춘 회차 `*/error` 덩이).
        # 첫 자리 하나다 — 화면째 멈춘 산출 결과는 같은 마크를 세 탭에 세우고 보이는 것은 연 탭
        # 하나다. `single` 이면 자리가 하나일 때만(탭 하나만 멈춘 회차의 탭 덩이 — 세 탭 모두에 선
        # 마크는 화면 덩이 몫).
        # `outside_tabs` 면 탭 밖 자리만 — 화면째 멈춤(머리 문맥 · 편집 기간)의 마크이고, 탭 하나만
        # 멈춘 마크(생산 계획 수율 표)는 그 탭 덩이 몫이다(12차 h02).
        # `skip_boxes` 면 그 key 칸 안 마크는 뺀다 — 화면 안 한 구획이 따로 멈춘 자리(공정 Capa 상세
        # 설비 일정 대신 서는 칸 — 그 구획 덩이 몫, 12차 e01 빈 설비 DB 회차).
        skipped = {str(name) for name in where.get("skip_boxes") or ()}
        places = [
            texts
            for leaf in main
            if leaf.kind == "html"
            and not (where.get("outside_tabs") and leaf.tab is not None)
            and not skipped & set(leaf.boxes)
            and (texts := mark_texts(leaf))
        ]
        if not places or (where.get("single") and len(places) > 1):
            return None
        return fp_core.items_block(places[0], keep_values=keep)
    if source == "pending":
        # 연결 대기 자리(`sample_data.render_pending_source`) — 제목 마크다운(「:material/pending:」
        # 머리) 글 · 그 풍선, 바로 뒤 점선 자리 html 의 글 마디. 자리가 없으면 덩이 없음.
        for index, leaf in enumerate(main):
            if leaf.kind != "markdown" or ":material/pending:" not in element_text(leaf.element):
                continue
            texts = [element_text(leaf.element)]
            tooltip = str(getattr(leaf.element.proto, "help", "") or "")
            if tooltip:
                texts.append(tooltip)
            after = main[index + 1] if index + 1 < len(main) else None
            if after is not None and after.kind == "html":
                texts.extend(html_texts(after.element.proto.body))
            return fp_core.items_block(texts, keep_values=keep)
        return None
    if source == "html":
        expander_head = str(where.get("expander", ""))
        # `contains` — 보이는 글에 그 조각이 든 html 만(한 화면에 여러 html 이 설 때 — 필요 단축
        # LOB · 카드).
        wanted = str(where.get("contains", ""))
        texts = [
            str(leaf.element.proto.body)
            for leaf in main
            if leaf.kind == "html" and (leaf.expander or "").startswith(expander_head)
            and fp_core.visible_text(str(leaf.element.proto.body))
            and wanted in fp_core.visible_text(str(leaf.element.proto.body))
        ]  # fmt: skip
        return fp_core.text_block(texts, keep_values=keep) if texts else None
    if source == "options":
        # 고르기 상자 하나의 선택지 — 보이는 글(`format_func` 를 입힌 글), 어느 뿌리든 key 로.
        boxes = [
            leaf.element
            for leaf in found
            if leaf.kind in ("selectbox", "multiselect", "radio")
            and str(getattr(leaf.element, "key", "")) == str(where["key"])
        ]
        if not boxes:
            return None
        return fp_core.items_block([str(option) for option in boxes[0].options], keep_values=keep)
    if source == "keys":
        named = {str(getattr(leaf.element, "key", "")): leaf.element for leaf in main}
        if where.get("captions_between"):
            # 그 위젯들 사이에 선 캡션까지 그린 차례로 — 공정 Capa 상세 머리 ◀ 「미달 n/m」 ▶ (F1).
            spots = [
                index
                for index, leaf in enumerate(main)
                if str(getattr(leaf.element, "key", "")) in set(where["keys"])
            ]
            if not spots:
                return None
            inside = main[min(spots) : max(spots) + 1]
            texts = [
                str(leaf.element.label)
                if str(getattr(leaf.element, "key", "")) in set(where["keys"])
                else element_text(leaf.element)
                for leaf in inside
                if leaf.kind == "caption"
                or str(getattr(leaf.element, "key", "")) in set(where["keys"])
            ]
            return fp_core.items_block(texts, keep_values=keep)
        labels = [str(named[key].label) for key in where["keys"] if key in named]
        return fp_core.items_block(labels, keep_values=keep) if labels else None
    if source in ("dialog", "dialog_table"):
        return _dialog_block(spec, found, keep)
    if source == "component":
        return _component_block(spec, keep)
    if source == "vega":
        return _vega_table(main, spec, keep)
    if source == "vega_spec":
        return _vega_spec_block(main, spec, keep)
    if source == "widgets":
        return widget_block(where, found, keep)
    if source == "texts":
        area = str(where.get("area", "main"))
        # `contains` 는 글 조각 하나 또는 목록(그 가운데 하나라도 든 글 — 그린 차례).
        wanted = where["contains"]
        pieces = [str(piece) for piece in wanted] if isinstance(wanted, list) else [str(wanted)]
        text_hits = [
            element_text(leaf.element)
            for leaf in found
            if leaf.area == area
            and leaf.kind in TEXT_KINDS
            and any(piece in element_text(leaf.element) for piece in pieces)
        ]
        if where.get("plain"):
            # 굵게(`**…**`)는 보이는 글이 아니다 — 새 서버는 별표 없는 글을 내린다.
            text_hits = [text.replace("**", "") for text in text_hits]
        if where.get("absent_if_none") and not text_hits:
            # 그 글이 하나도 서지 않으면 덩이 없음 — 새 서버가 빈 상태 줄이 없을 때 키를 두지 않는
            # 덩이(가용설비 「Static 대비 일정」 회색 한 줄 gap.lines).
            return None
        return fp_core.text_block(text_hits, keep_values=keep)
    if source == "help":
        # 보이는 글이 `of` 인 글 잎(머리 · 굵은 줄 · 캡션)의 ⓘ 풍선 글 — 풍선에 업무 값(조회 열 ·
        # 지난 개조 줄)을 싣는 머리.
        # `prefix` 면 그 글로 시작하는 잎(수를 실은 표지 글 — 「보유 공정 밖 표시명 n건」).
        hint = _help_of(found, str(where["of"]), where.get("area"), bool(where.get("prefix")))
        return fp_core.text_block([hint], keep_values=keep) if hint else None
    if source == "picks":
        rows = pick_rows(where, found)
        return fp_core.items_block(rows, keep_values=keep) if rows else None
    if source == "choices":
        return choice_block(where, found, keep)
    if source == "downloads":
        # 내려받기 단추의 파일 이름(그린 차례 — `contains` 가 든 것만)을 한 줄로 — 새 서버 머리
        # 덩이의 `files` 이름과 맞댄다(F5).
        wanted = str(where.get("contains", ""))
        names = [
            str(item["file_name"] or "")
            for item in RECORD.downloads
            if wanted in str(item["file_name"] or "")
        ]
        return fp_core.text_block([" ".join(names)], keep_values=keep) if names else None
    if source == "download":
        for item in RECORD.downloads:
            if item["key"] == where.get("key"):
                return fp_core.file_block(item["file_name"], item["data"])
        return None
    raise ValueError(f"모르는 source {source}")


def popover_labels(app: AppTest, key: str) -> list[str]:
    """key 가 `key` 인 팝오버 블록의 단추 글(그린 차례) — 팝오버는 잎이 아니라 블록이라 나무를
    따로 걷는다."""
    labels: list[str] = []

    def visit(node: Any) -> None:
        if getattr(node, "type", "") == "popover" and str(getattr(node, "key", "")) == key:
            labels.append(str(node.proto.popover.label))
        children = getattr(node, "children", None)
        if isinstance(children, dict):
            for child in children.values():
                visit(child)

    for node in app._tree.children.values():
        visit(node)
    return labels


def _popover_block(
    spec: fp_registry.BlockSpec, app: AppTest, found: list[Leaf], keep: bool
) -> fp_core.Block | None:
    """key 가 `apptest.key` 인 팝오버 — `take` 가 label(닫힌 단추 글) · table(안의 첫 표) ·
    captions(안의 캡션과 그 풍선 — 꾸밈을 걷은 보이는 글). 팝오버가 서지 않은 회차면 None."""
    where = spec.apptest
    key = str(where["key"])
    take = str(where["take"])
    if take == "label":
        labels = popover_labels(app, key)
        return fp_core.text_block(labels[:1], keep_values=keep) if labels else None
    inside = [leaf for leaf in found if leaf.popover == key]
    if not inside:
        return None
    if take == "table":
        frames = [leaf for leaf in inside if leaf.kind == "dataframe"]
        return _table(frames[0].element, spec, keep) if frames else None
    texts: list[str] = []
    for leaf in inside:
        if leaf.kind != "caption":
            continue
        texts.append(fp_core.visible_text(fp_core.plain_markdown(element_text(leaf.element))))
        hint = str(getattr(leaf.element.proto, "help", "") or "")
        if hint:
            texts.append(fp_core.plain_markdown(hint))
    return fp_core.items_block(texts, keep_values=keep) if texts else None


def _component_block(spec: fp_registry.BlockSpec, keep: bool) -> fp_core.Block | None:
    """v2 컴포넌트에 넘긴 data(받아 적은 부품 — `install_recorders`)에서 덩이를. 화면 갈래마다 뜨는
    꼴이 달라 등록표 칸으로 가른다 — `part`(기준 정보: 그리드 껍데기 본문 · feed 편집 범위),
    `pick`(생산 계획: 고른 칸만 값 덩이), `columns`(시나리오 관리: 행 목록을 그 칸 차례의 표),
    그 밖은 `key` 하나(Space 현황: 프로토콜 칸을 뺀 data 전부)."""
    where = spec.apptest
    if "part" in where:
        hits = [item for item in RECORD.components if item["name"] == where["name"]]
        if not hits or not isinstance(hits[-1]["data"], dict):
            return None
        data = hits[-1]["data"]
        if where["part"] == "scope":
            return (
                fp_core.text_block([str(data["scope"])], keep_values=keep)
                if data.get("scope")
                else None
            )
        if data.get("table") is None:
            return None
        body = {key: value for key, value in data.items() if key not in SHELL_ONLY_KEYS}
        return fp_core.value_block(body, keep_values=keep)
    if "columns" in where:
        # v2 부품 data 의 행 목록을 등록표 칸 차례의 표로.
        for item in RECORD.components:
            if item["name"] == where["name"] and item["key"] == where.get("key"):
                data = item["data"] if isinstance(item["data"], dict) else {}
                rows = data.get(where.get("rows", "rows")) or []
                columns = [str(name) for name in where["columns"]]
                frame = pd.DataFrame(
                    [[row.get(name) for name in columns] for row in rows], columns=columns
                )
                return fp_core.table_block(frame, key_columns=spec.key_columns, keep_values=keep)
        return None
    if "items" in where:
        # 부품 data 의 목록 칸(`items`) 줄마다 고른 칸(`fields`, `join` 이면 빈칸으로 이은 글 한 줄)
        # — 공용 공정 팝업 판 선택지(원본 · 보이는 이름표). `fields` 가 없으면 낱값 목록(고른 공정).
        for item in reversed(RECORD.components):
            if item["name"] == where["name"] and item["key"] == where.get("key"):
                data = item["data"] if isinstance(item["data"], dict) else {}
                listed = data.get(str(where["items"])) or []
                if not where.get("fields"):
                    return fp_core.items_block([str(row) for row in listed], keep_values=keep)
                listed_rows: list[Any] = [
                    [str(row.get(name, "")) for name in where["fields"]]
                    for row in listed
                    if isinstance(row, dict)
                ]
                if where.get("join"):
                    listed_rows = [" ".join(part for part in row if part) for row in listed_rows]
                return fp_core.items_block(listed_rows, keep_values=keep)
        return None
    if "name" in where:
        # 편집 그리드 껍데기 등 — `pick` 칸만 값 덩이로(호스트 · 지문 · 글 · 팔레트처럼 화면 꾸밈
        # 이나 세션 표지인 칸은 뺀다).
        for item in RECORD.components:
            if item["name"] == where["name"] and item["key"] == where["key"]:
                data = item["data"] if isinstance(item["data"], dict) else {}
                picked = {name: data.get(name) for name in where.get("pick") or sorted(data)}
                if "table" in picked and picked["table"] is None:
                    # 표 없는 껍데기(수율 표를 세우지 못한 탭의 그리드 마운트) — `part` 갈래와 같이
                    # 덩이 없음.
                    return None
                return fp_core.value_block(picked, keep_values=keep)
        return None
    for item in reversed(RECORD.components):
        if item["key"] == where["key"] and isinstance(item["data"], dict):
            data = {k: v for k, v in item["data"].items() if k not in PROTOCOL_KEYS}
            return fp_core.value_block(data, keep_values=keep)
    return None


_HTML_STYLE = re.compile(r"<style[^>]*>.*?</style>", re.S)
_HTML_TEXT = re.compile(r">([^<>]+)<")
_MD_ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")
# 막은 꺾쇠(`\<` · `\>` — 이름 속 「<가정>」)는 태그 걷기 앞에 푼다. 풀지 않으면 태그 걷기가
# `<가정\>` 만 걷어 역빗금 하나가 남는다(새 서버 글 「<가정>」 은 통째로 걷힘 — 두 쪽 모두 꺾쇠 안
# 글은 못 봄).
_ANGLE = re.compile(r"\\([<>])")


# 마크 칸에서 걷는 것 — 읽지 않는 아이콘(aria-hidden)과 같은 st.html 에 실린 숨은 알림 표지.
_MARK_HIDDEN = re.compile(r'<span[^>]*\baria-hidden="true"[^>]*>[^<]*</span>')
_ALERT_MARKER = re.compile(r"<span hidden [^>]*></span>")


def mark_texts(leaf: Leaf) -> list[str]:
    """html 칸이 멈춤 표지(마크 · 빈 상태 줄)면 그 보이는 글 마디 — 서식 · 아이콘 · 숨은 알림 표지를
    걷고 차례대로(`html_texts` 는 알림 표지가 든 칸을 통째로 건너뛴다). 표지 칸이 아니면 빈 목록."""
    body = str(leaf.element.proto.body)
    if not any(name in body for name in STOP_MARK_CLASSES):
        return []
    bare = _ALERT_MARKER.sub("", _MARK_HIDDEN.sub("", _HTML_STYLE.sub("", body)))
    return [html.unescape(part.strip()) for part in _HTML_TEXT.findall(f">{bare}<") if part.strip()]


def html_texts(body: str) -> list[str]:
    """html 칸의 글 마디 — 태그마다 갈라 차례대로(점선 자리의 제목 · 표지 두 줄이 한 줄로 붙지
    않게)."""
    if marker_notes(body):
        return []
    bare = _HTML_STYLE.sub("", body)
    return [part.strip() for part in _HTML_TEXT.findall(f">{bare}<") if part.strip()]


def main_texts(main: list[Leaf], *, help_text: bool) -> list[str]:
    """본문(펼침 상자 밖)의 보이는 글 — 글 잎 · 화면 링크 이름 · html 글 마디, `help_text` 면 그
    잎의 풍선 글을 곁에. 큰 제목 · 단추(Guide 등 머리 몫)는 뺀다."""
    texts: list[str] = []
    for leaf in main:
        if leaf.expander is not None:
            continue
        kind = leaf.kind
        if kind in TEXT_KINDS:
            texts.append(element_text(leaf.element))
        elif kind == "page_link":
            texts.append(str(leaf.element.proto.label))
        elif kind == "html":
            texts.extend(html_texts(leaf.element.proto.body))
        else:
            continue
        hint = str(getattr(getattr(leaf.element, "proto", None), "help", "") or "")
        if help_text and hint:
            texts.append(hint)
    return [text for text in texts if fp_core.visible_text(text)]


def expander_rows(main: list[Leaf]) -> list[list[str]]:
    """본문 펼침 상자마다 [이름표, 상자 안 첫 마크다운] — 이름표는 사람 글 막음
    (`literal_markdown`)을 푼다."""
    rows: dict[str, list[str]] = {}
    for leaf in main:
        if leaf.expander is None:
            continue
        row = rows.setdefault(leaf.expander, [_MD_ESCAPE.sub(r"\1", leaf.expander)])
        if len(row) == 1 and leaf.kind == "markdown":
            row.append(element_text(leaf.element))
    return list(rows.values())


def _month_table(spec: fp_registry.BlockSpec, where: Any, keep: bool) -> fp_core.Block | None:
    """계층 월 표 — 화면이 표에 넘긴 프레임으로 새 서버와 같은 보이는 표 함수를 불러 같은 꼴로."""
    import fp_api

    from capa_simulation.api.month_table import visible_month_table

    for item in RECORD.month_tables:
        if item["key"] != where.get("key"):
            continue
        payload = visible_month_table(
            item["data"],
            classification_columns=item["classification_columns"],
            column_labels=item["column_labels"],
            decimal_places=item["decimal_places"],
            value_format=item["value_format"],
            value_labels=item["value_labels"],
            page_size=item["page_size"],
        )
        return None if "empty" in payload else fp_api.table_payload(spec, payload, keep)
    return None


def _headings(main: list[Leaf], order: int) -> list[str]:
    """표 제목 줄(`table_toolbar.table_heading_row`) — `order` 째 제목과 곁 부가 설명(캡션)."""
    found: list[list[str]] = []
    for index, leaf in enumerate(main):
        if leaf.kind != "subheader":
            continue
        texts = [element_text(leaf.element)]
        after = main[index + 1] if index + 1 < len(main) else None
        if after is not None and after.kind == "caption":
            texts.append(element_text(after.element))
        found.append(texts)
    return found[order] if order < len(found) else []


def dialog_sections(found: list[Leaf]) -> dict[str, list[Leaf]]:
    """팝업(어느 뿌리든) 안을 구획 제목(`####` 마크다운)마다 — 제목의 보이는 글 → 그 뒤 잎들(다음
    제목 앞까지). 같은 제목이 둘이면 앞의 것."""
    out: dict[str, list[Leaf]] = {}
    current: list[Leaf] | None = None
    for leaf in found:
        if leaf.kind == "markdown" and element_text(leaf.element).lstrip().startswith("####"):
            title = fp_core.visible_text(element_text(leaf.element))
            current = out.setdefault(title, []) if title not in out else None
            continue
        if current is not None:
            current.append(leaf)
    return out


def _dialog_block(
    spec: fp_registry.BlockSpec, found: list[Leaf], keep: bool
) -> fp_core.Block | None:
    """「HOME 설정」 같은 팝업 안 상자 하나 — 등록표 `apptest.heading`(구획 제목 글)의 잎에서 `take`
    차례로 값을 모은다(새 서버는 같은 차례의 항목 덩이를 낸다)."""
    where = spec.apptest
    sections = dialog_sections(found)
    part = sections.get(str(where["heading"]))
    if part is None:
        return None
    if where.get("part") == "metrics":
        # 팝업 구획의 지표 카드 — (이름, 값[, 회색 줄]) 차례(Qual 마감 계산기 「결과」).
        cards = [leaf.element for leaf in part if leaf.kind == "metric"]
        pairs = [[str(c.label), str(c.value), *([str(c.delta)] if c.delta else [])] for c in cards]
        tones = [RECORD.tones.get(str(card.label)) for card in cards]
        return fp_core.metrics_block(pairs, tones=tones, keep_values=keep) if pairs else None
    if where["source"] == "dialog_table":
        frames = [leaf for leaf in part if leaf.kind == "dataframe"]
        return _table(frames[0].element, spec, keep) if frames else None
    items: list[str] = []
    for take in where.get("take", []):
        if take == "caption":
            # 사람 글 막음(`literal_markdown` 의 역빗금)을 걷은 보이는 글 — 새 서버는 꾸밈 없는 글.
            captions = [
                _MD_ESCAPE.sub(r"\1", element_text(leaf.element))
                for leaf in part
                if leaf.kind == "caption"
            ]
            items.extend(captions[:1])
        elif take == "text_area":
            areas = [leaf for leaf in part if leaf.kind == "text_area"]
            items.extend(str(leaf.element.value) for leaf in areas[:1])
        elif take == "numbers":
            items.extend(
                f"{float(leaf.element.value):.0f}" for leaf in part if leaf.kind == "number_input"
            )
        elif take == "options_but_last":
            boxes = [leaf for leaf in part if leaf.kind == "selectbox"]
            items.extend(str(option) for option in list(boxes[0].element.options)[:-1] if boxes)
        elif take == "line":
            wanted = str(where.get("contains", ""))
            # 굵게(`**…**`) · 사람 글 막음(공식안 이름 속 `\(` `\-` 따위)은 보이는 글이 아니다 —
            # 화면은 별표 · 역빗금 없이 그린다.
            lines = [_plain(element_text(leaf.element)) for leaf in part if leaf.kind == "markdown"]
            items.extend([line for line in lines if wanted in line][:1])
        elif take == "saved_counts":
            for title in where.get("tables", []):
                captions = [
                    fp_core.visible_text(element_text(leaf.element))
                    for leaf in sections.get(str(title), [])
                    if leaf.kind == "caption"
                ]
                items.extend([text for text in captions if text.startswith("저장 ")][:1])
    return fp_core.items_block(items, keep_values=keep)


def _vega_table(main: list[Leaf], spec: fp_registry.BlockSpec, keep: bool) -> fp_core.Block | None:
    """Altair(vega-lite) 그림의 첫 자료(Arrow) — 그림 꼴이 아니라 그린 자료를 표로 견준다."""
    from streamlit import dataframe_util

    hits = [leaf for leaf in main if leaf.kind == "vega_lite_chart"]
    order = int(spec.apptest.get("order", 0))
    if order >= len(hits) or not hits[order].element.proto.datasets:
        return None
    data = hits[order].element.proto.datasets[0].data.data
    frame = dataframe_util.convert_arrow_bytes_to_pandas_df(data)
    if spec.apptest.get("columns"):
        # 그림이 쓰는 칸만(새 서버 그림 trace 의 x · 계열 · y 와 맞댈 때 — 등록표
        # `apptest.columns`).
        frame = frame.loc[:, [str(name) for name in spec.apptest["columns"]]]
    return fp_core.table_block(frame, key_columns=spec.key_columns, keep_values=keep)


def _vega_spec_block(
    main: list[Leaf], spec: fp_registry.BlockSpec, keep: bool
) -> fp_core.Block | None:
    """Altair(vega-lite) 그림 칸의 명세(`proto.spec` — Streamlit 이 손질한 그대로)와 자료(Arrow)
    통째 — 새 서버 그림 덩이(`vega_charts.altair_payload`)와 같은 견줄 값(`fp_core.vega_value`)."""
    from streamlit import dataframe_util

    hits = [leaf for leaf in main if leaf.kind == "vega_lite_chart"]
    order = int(spec.apptest.get("order", 0))
    if order >= len(hits):
        return None
    proto = hits[order].element.proto
    datasets = {
        str(dataset.name): dataframe_util.convert_arrow_bytes_to_pandas_df(dataset.data.data)
        for dataset in proto.datasets
    }
    value = fp_core.vega_value(json.loads(proto.spec), datasets)
    return fp_core.value_block(value, keep_values=keep)


WIDGET_KINDS = frozenset(
    {"button", "toggle", "checkbox", "radio", "selectbox", "multiselect", "text_input"}
)


def widget_row(leaf: Leaf) -> list[str]:
    """위젯 한 줄 — [갈래, 이름표, 값, 꺼짐, 풍선, 선택지…](새 서버 `api.space_status._widget_row`
    와 같은 꼴)."""
    element = leaf.element
    proto = getattr(element, "proto", None)
    value = getattr(element, "value", None) if leaf.kind != "button" else False
    options = [str(option) for option in getattr(element, "options", None) or ()]
    return [
        leaf.kind,
        str(getattr(element, "label", "")),
        str(value),
        str(bool(getattr(proto, "disabled", False))),
        str(getattr(proto, "help", "") or ""),
        *options,
    ]


def widget_block(where: Mapping[str, Any], found: list[Leaf], keep: bool) -> fp_core.Block | None:
    """위젯 줄 묶음 — `keys`(위젯 key, 그 차례 · 없는 key 는 건너뜀) 또는 `expander`(카드 이름 —
    그 안 위젯 전부, 나온 차례)."""
    area = str(where.get("area", "sidebar"))
    widgets = [leaf for leaf in found if leaf.area == area and leaf.kind in WIDGET_KINDS]
    if "keys" in where:
        by_key = {str(getattr(leaf.element, "key", "")): leaf for leaf in widgets}
        rows = [widget_row(by_key[key]) for key in where["keys"] if key in by_key]
    else:
        rows = [widget_row(leaf) for leaf in widgets if leaf.expander == where["expander"]]
    return fp_core.items_block(rows, keep_values=keep) if rows else None


def _plain(text: str) -> str:
    """보이는 글에서 굵게 표지 · 사람 글 막음(`literal_markdown` 의 역빗금)을 걷은 글."""
    return _MD_ESCAPE.sub(r"\1", fp_core.visible_text(_ANGLE.sub(r"\1", text)).replace("**", ""))


def _markdown_after(main: list[Leaf], head: str, or_caption: bool = False) -> list[str]:
    out: list[str] = []
    started = False
    for leaf in main:
        if leaf.expander is not None:
            continue
        if not started:
            started = leaf.kind == "markdown" and _plain(element_text(leaf.element)) == head
            continue
        if leaf.kind != "markdown":
            if or_caption and not out and leaf.kind == "caption":
                out.append(element_text(leaf.element))
            break
        out.append(element_text(leaf.element))
    return out


def _markdown_after_title(main: list[Leaf]) -> list[str]:
    out: list[str] = []
    started = False
    for leaf in main:
        if leaf.expander is not None:
            continue
        if not started:
            started = leaf.kind == "title"
            continue
        if leaf.kind != "markdown":
            break
        out.append(element_text(leaf.element))
    return out


def _help_of(found: list[Leaf], head: str, area: Any, prefix: bool = False) -> str | None:
    for leaf in found:
        if area is not None and leaf.area != area:
            continue
        if leaf.kind not in TEXT_KINDS:
            continue
        text = _plain(element_text(leaf.element))
        if not (text == head or (prefix and text.startswith(head))):
            continue
        hint = str(getattr(leaf.element.proto, "help", "") or "")
        return hint or None
    return None


# 고른 값 덩이(`picks`)가 읽는 위젯 갈래 — 위젯 줄(`widgets`)과 따로 둔다(Space 덩이가 그 꼴에
# 기댄다).
PICK_KINDS = frozenset(
    {
        "selectbox", "radio", "multiselect", "number_input", "toggle", "checkbox", "text_input",
        "text_area", "date_input", "button", "button_group",
    }
)  # fmt: skip


def pick_shown(leaf: Leaf, hidden: frozenset[str] = frozenset()) -> str:
    """위젯 하나가 지금 보이는 값 — 고르기는 화면이 입힌 이름표(세션 값으로 선 회차는 proto
    `raw_value`, 아니면 기본 차례의 선택지), 여러 개 고르기는 이름표를 「 | 」 로, 수 · 토글 ·
    글 · 날짜는 `fp_core.shown_value`, 단추는 빈 글(이름표가 값이다)."""
    element = leaf.element
    proto = element.proto
    options = [str(option) for option in getattr(element, "options", None) or ()]
    if leaf.kind in ("selectbox", "radio"):
        if getattr(proto, "set_value", False):
            return str(proto.raw_value)
        index = proto.default if proto.HasField("default") else None
        return options[index] if index is not None and 0 <= index < len(options) else ""
    if leaf.kind == "multiselect":
        if getattr(proto, "set_value", False):
            return " | ".join(str(value) for value in proto.raw_values)
        return " | ".join(options[i] for i in proto.default if 0 <= i < len(options))
    if leaf.kind == "button_group":
        # 알약 · 단추 묶음 — 켜진 단추 이름표(세션 값이면 raw_values, 아니면 기본 차례). CSS 로
        # 숨긴 단추(`hidden` — 맞춤 값 표지)는 보이지 않으니 뺀다.
        labels = [str(getattr(option, "content", option)) for option in proto.options]
        if getattr(proto, "set_value", False):
            lit = [str(value) for value in proto.raw_values]
        else:
            lit = [labels[i] for i in proto.default if 0 <= i < len(labels)]
        return " | ".join(text for text in lit if text not in hidden)
    if leaf.kind == "button":
        return ""
    return fp_core.shown_value(getattr(element, "value", None))


def pick_rows(where: Mapping[str, Any], found: list[Leaf]) -> list[list[str]]:
    """고른 값 덩이(F7) — `keys`(위젯 key, 그 차례 · 없는 key 는 건너뜀)마다 [이름표, 보이는 값,
    잠김]. 위젯 줄(`widgets`)과 달리 고르기 상자는 화면이 입힌 이름표로 값을 싣고 수 칸 · 날짜도
    읽는다(새 서버 화면 상태 칸과 같은 꼴 — `fp_api` 의 `picks`)."""
    area = where.get("area")
    hidden = frozenset(str(text) for text in where.get("hidden") or ())
    by_key = {
        str(getattr(leaf.element, "key", "")): leaf
        for leaf in found
        if leaf.kind in PICK_KINDS and (area is None or leaf.area == area)
    }
    return [
        [
            str(getattr(by_key[key].element, "label", "") or by_key[key].element.proto.label),
            pick_shown(by_key[key], hidden),
            str(bool(getattr(by_key[key].element.proto, "disabled", False))),
        ]
        for key in where["keys"]
        if key in by_key
    ]


def choice_block(where: Mapping[str, Any], found: list[Leaf], keep: bool) -> fp_core.Block | None:
    """라디오 하나의 선택지와 곁 글(`captions`) — 선택지마다 「이름표 곁 글」 한 줄(사람 글 막음을
    걷음). 팝업 라디오(HOME 주요공정 히트맵 프리셋)처럼 곁 글에 업무 값(공정 미리보기)을 싣는 것."""
    for leaf in found:
        if leaf.kind != "radio" or str(getattr(leaf.element, "key", "")) != str(where["key"]):
            continue
        captions = list(getattr(leaf.element.proto, "captions", []) or [])
        lines = [
            " ".join(part for part in (_plain(str(option)), _plain(caption)) if part)
            for option, caption in zip(
                leaf.element.options,
                captions + [""] * (len(leaf.element.options) - len(captions)),
                strict=True,
            )
        ]
        return fp_core.items_block(lines, keep_values=keep)
    return None


def leaf_texts(found: list[Leaf]) -> list[str]:
    """글 잎 · 지표 · 단추 이름표의 보이는 글 — 차례대로."""
    texts: list[str] = []
    for leaf in found:
        if leaf.kind in TEXT_KINDS:
            texts.append(element_text(leaf.element))
        elif leaf.kind == "metric":
            texts.extend([str(leaf.element.label), str(leaf.element.value)])
        elif leaf.kind == "button":
            texts.append(str(leaf.element.label))
    return [text for text in (fp_core.visible_text(_ANGLE.sub(r"\1", t)) for t in texts) if text]


def condition_items(side: list[Leaf]) -> list[str]:
    """사이드바 「조회 조건」 구역의 보이는 글 — 구역 제목 · 힌트와 화면 카드(펼침 상자) 안은 뺀다.

    값 칸(시나리오 · 조회기간 · 설비 시나리오)은 단추 이름표에 실리므로 캡션만 읽으면 값이
    빠진다."""
    start = None
    for index, leaf in enumerate(side):
        if leaf.kind == "caption" and element_text(leaf.element) == CONDITIONS_SECTION.title:
            start = index
            break
    if start is None:
        return []
    picked = [
        leaf
        for leaf in side[start + 1 :]
        if leaf.expander is None
        and (leaf.kind != "button" or str(getattr(leaf.element, "key", "")).endswith("_field"))
    ]
    skip = {CONDITIONS_SECTION.title, CONDITIONS_SECTION.hint}
    # 값 칸 단추 이름표는 마크다운이라 사람 글 막음(`literal_markdown` 의 역빗금)은 화면에 보이지
    # 않는다 — 「AVI \(Shipping Inspection\)」 는 「AVI (Shipping Inspection)」 로 보인다.
    return [_MD_ESCAPE.sub(r"\1", text) for text in leaf_texts(picked) if text not in skip]


# ------------------------------------------------------------------ 자리 번호 덩이(등록표 밖)
def raw_blocks(label: str, found: list[Leaf]) -> dict[str, fp_core.Block]:
    """등록표 밖 — 자리 번호 id(`<화면>/_raw.<갈래>#n`). 위젯 key 는 해시로만 싣는다."""
    blocks: dict[str, fp_core.Block] = {}
    counters: Counter[str] = Counter()
    texts: list[str] = []
    metrics: list[list[str]] = []
    for leaf in found:
        if leaf.area != "main":
            continue
        kind = leaf.kind
        if kind == "dataframe":
            n = counters["df"]
            counters["df"] += 1
            block = fp_core.table_block(leaf.element.value)
            config = leaf.element.proto.columns
            block["column_config"] = fp_core.h(config) if config else None
            blocks[f"{label}/_raw.df#{n}"] = block
        elif kind == "plotly_chart":
            n = counters["fig"]
            counters["fig"] += 1
            blocks[f"{label}/_raw.fig#{n}"] = fp_core.figure_block(leaf.element.proto.spec)
        elif kind == "html":
            if not marker_notes(leaf.element.proto.body):
                texts.append(leaf.element.proto.body)
        elif kind in TEXT_KINDS or kind == "title":
            texts.append(element_text(leaf.element))
        elif kind == "metric":
            metrics.append([str(leaf.element.label), str(leaf.element.value)])
        elif kind == "table":
            n = counters["table"]
            counters["table"] += 1
            blocks[f"{label}/_raw.table#{n}"] = fp_core.table_block(leaf.element.value)
    side = [leaf for leaf in found if leaf.area == "sidebar"]
    blocks[f"{label}/_raw.text"] = fp_core.text_block(texts)
    blocks[f"{label}/_raw.sidebar"] = fp_core.items_block(leaf_texts(side))
    blocks[f"{label}/_raw.alerts"] = fp_core.alerts_block(page_notes(found))
    if metrics:
        blocks[f"{label}/_raw.metrics"] = fp_core.metrics_block(metrics)
    for i, item in enumerate(RECORD.downloads):
        key = fp_core.h(str(item["key"] or f"#{i}"), fp_core.NAME_SHORT)
        blocks[f"{label}/_raw.file[{key}]"] = fp_core.file_block(item["file_name"], item["data"])
    for i, item in enumerate(RECORD.components):
        key = fp_core.h(f"{item['name']}:{item['key'] or i}", fp_core.NAME_SHORT)
        data = item["data"]
        shown = (
            {k: v for k, v in data.items() if k not in PROTOCOL_KEYS}
            if isinstance(data, dict)
            else data
        )
        blocks[f"{label}/_raw.comp[{key}]"] = fp_core.value_block(shown)
    return blocks


# --------------------------------------------------------------------------- 받아 적기 · 대역
def install_recorders(monkeypatch: pytest.MonkeyPatch) -> None:
    """내려받기 바이트(proto 에 없음) · v2 컴포넌트 자료 · stateful 탭 부름 · 상태색 카드 tone 을
    받아 적는다."""
    original = DeltaGenerator.download_button

    def record(self: DeltaGenerator, label: str, data: Any, *args: Any, **kwargs: Any) -> Any:
        file_name = kwargs.get("file_name", args[0] if args else None)
        payload = data
        if callable(data):
            try:
                payload = data()
            except Exception as exc:  # noqa: BLE001 — 지문은 실패 종류만 적는다
                payload = f"(부르다 실패 {type(exc).__name__})"
        RECORD.downloads.append(
            {"label": label, "file_name": file_name, "key": kwargs.get("key"), "data": payload}
        )
        return original(self, label, data, *args, **kwargs)

    monkeypatch.setattr(DeltaGenerator, "download_button", record)
    monkeypatch.setattr(st, "download_button", lambda *a, **k: record(st._main, *a, **k))

    import capa_simulation.components.edit_grid as edit_grid
    import capa_simulation.components.equipment_master_grid as equipment_master_grid
    import capa_simulation.components.process_field as process_field
    import capa_simulation.components.scenario_list_grid as scenario_list_grid
    import capa_simulation.components.space_layout_editor as space_layout_editor

    for module, attr in (
        (edit_grid, "_GRID"),
        (edit_grid, "_GRID_ROWS"),
        (edit_grid, "_FEED"),
        (equipment_master_grid, "_GRID"),
        (equipment_master_grid, "_FEED"),
        (scenario_list_grid, "_GRID"),
        (space_layout_editor, "_EDITOR"),
        (process_field, "_PROCESS_PICKER"),
    ):
        stub = getattr(module, attr, None)
        if stub is None:
            continue
        name = f"{module.__name__.rsplit('.', 1)[1]}.{attr}"
        monkeypatch.setattr(module, attr, _component_recorder(stub, name))

    import capa_simulation.components.tab_state as tab_state

    tabs = tab_state.stateful_tabs

    def recording_tabs(labels: Any, *, key: str) -> Any:
        RECORD.tabs.append((key, tuple(str(label) for label in labels)))
        return tabs(labels, key=key)

    monkeypatch.setattr(tab_state, "stateful_tabs", recording_tabs)
    for name, module in list(sys.modules.items()):
        if name.startswith("capa_simulation") and getattr(module, "stateful_tabs", None) is tabs:
            monkeypatch.setattr(module, "stateful_tabs", recording_tabs)

    import capa_simulation.components.hierarchical_monthly_table as hierarchical_monthly_table

    month_table = hierarchical_monthly_table.render_hierarchical_monthly_table

    def recording_month_table(data: Any, **kwargs: Any) -> Any:
        RECORD.month_tables.append(
            {
                "key": kwargs.get("key"),
                "data": data.copy(),
                "classification_columns": list(kwargs["classification_columns"]),
                "column_labels": dict(kwargs["column_labels"]),
                "decimal_places": kwargs["decimal_places"],
                "value_format": kwargs.get("value_format", "number"),
                "value_labels": kwargs.get("value_labels"),
                "page_size": kwargs.get("page_size"),
            }
        )
        return month_table(data, **kwargs)

    monkeypatch.setattr(
        hierarchical_monthly_table, "render_hierarchical_monthly_table", recording_month_table
    )

    import capa_simulation.components.status_metric as status_metric

    metric = status_metric.render_status_metric

    def recording_metric(label: str, value: str, **kwargs: Any) -> Any:
        RECORD.tones[str(label)] = str(kwargs.get("tone") or "neutral")
        return metric(label, value, **kwargs)

    monkeypatch.setattr(status_metric, "render_status_metric", recording_metric)
    for name, module in list(sys.modules.items()):
        if name.startswith("capa_simulation") and getattr(module, "render_status_metric", None) is (
            metric
        ):
            monkeypatch.setattr(module, "render_status_metric", recording_metric)


def _component_recorder(stub: Callable[..., Any], name: str) -> Callable[..., Any]:
    def recorder(*args: Any, **kwargs: Any) -> Any:
        RECORD.components.append(
            {"name": name, "key": kwargs.get("key"), "data": kwargs.get("data")}
        )
        return stub(*args, **kwargs)

    return recorder


def stub_unregistered_components(monkeypatch: pytest.MonkeyPatch) -> None:
    """conftest 대역 밖의 v2 컴포넌트(가로 막대 · 입장 덮개 · 입장 요약 · 달 범위 적용) — 그림만
    막는다(입장 요약은 넘긴 data 를 받아 적는다)."""
    import capa_simulation.components.horizontal_scrollbar as horizontal_scrollbar
    import capa_simulation.components.intro_overlay as intro_overlay
    import capa_simulation.components.intro_summary as intro_summary
    import capa_simulation.components.month_range_picker as month_range_picker

    monkeypatch.setattr(horizontal_scrollbar, "render_horizontal_scrollbar", lambda *a, **k: None)
    monkeypatch.setattr(intro_overlay, "render_intro_overlay", lambda: None)
    # 입장 요약은 그림만 막고 넘긴 data 는 받아 적는다(지문 덩이 home/intro.summary).
    monkeypatch.setattr(
        intro_summary,
        "_SUMMARY",
        _component_recorder(lambda **kwargs: None, "intro_summary._SUMMARY"),
    )
    monkeypatch.setattr(
        month_range_picker, "_MONTH_RANGE_APPLY", lambda **kwargs: SimpleNamespace(apply=None)
    )


# --------------------------------------------------------------------------- 한 판
def wanted_screens(registry: fp_registry.Registry, raw: bool) -> list[str]:
    asked = [name for name in os.environ.get("FP_PAGES", "").split(",") if name]
    if asked:
        return asked
    if raw:
        return [Path(spec.path).stem for spec in ALL_SPECS]
    return [screen.id for screen in registry.screens if screen.blocks]


def tab_label(text: str) -> str:
    return _ICON.sub("", text).replace("/", "·").strip()


def test_the_mark_source_reads_the_two_cells_or_the_grey_line_without_the_alert_marker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`mark` 덩이(F1)는 지금 `render_data_error` 가 그리는 st.html 한 칸(서식 · 마크 · 숨은 알림
    표지)에서 보이는 칸 글만 — 칠한 칸 · 둘째 칸(아이콘 「!」 빼고), 빈 상태면 회색 한 줄. 다른 html
    칸은 빈 목록. 빈 상태 글은 없는 저장소 자리에서 고른다 — 저장소 `data/` 에 DB 가 있는 트리(사내
    관문)에서 운영 자리를 열지 않게."""
    import capa_simulation.settings as settings
    from capa_simulation import alerts
    from capa_simulation.components import data_error_mark as mark
    from capa_simulation.page_bootstrap import empty_state, no_revision_message

    note = alerts.event_note("ST-20", text="시험 <짧은 글>", full="시험 & 전문", level="error")
    body = mark.place_html("시험 오류") + alerts.hidden_marker([note])

    def leaf(text: str) -> Leaf:
        return Leaf("main", None, SimpleNamespace(type="html", proto=SimpleNamespace(body=text)))

    assert mark_texts(leaf(body)) == [mark.MARK_LABEL, mark.MARK_NEXT]
    monkeypatch.setattr(settings, "DUCKDB_PATH", tmp_path / "absent" / "capa_simulation.duckdb")
    blank = no_revision_message()
    state = empty_state(blank)
    assert state is not None
    assert mark_texts(leaf(mark.place_html(blank) + alerts.hidden_marker([note]))) == [state.line]
    assert mark_texts(leaf("<p>다른 칸</p>")) == []


# 등록표 덩이 하나를 뜨는 시험의 빈 앱 자리 — 표 · 글 · 마크 덩이는 앱을 보지 않는다(팝오버 덩이만).
NO_APP = cast("AppTest", None)


def test_a_page_stop_mark_spec_skips_the_marks_inside_tabs() -> None:
    """생산 계획 화면 덩이 `load_conversion/error`(`mark` + `outside_tabs`)는 탭 줄 앞 화면째 멈춤
    마크만 뜬다 — 셋째 표본 b3(수율 표만 멈춤)의 수율 탭 마크는 그 탭 몫이라 덩이 없음(새 서버 화면
    덩이도 화면째 멈춤에만 선다). 나무를 걸을 때 둘러싼 `st.tabs` 탭 이름표가 잎에 실린다(12차
    h02)."""
    from capa_simulation.components import data_error_mark as mark

    registry = fp_registry.load()
    spec = registry.block("load_conversion/error")
    body = mark.place_html("시험 오류")
    html = SimpleNamespace(type="html", proto=SimpleNamespace(body=body))
    tab = SimpleNamespace(type="tab", label="수율", key=None, children={0: html})
    root = SimpleNamespace(type="vertical", key=None, children={0: tab})
    found: list[Leaf] = []
    walk(root, "main", None, found)
    assert [leaf.tab for leaf in found] == ["수율"]
    assert resolve(spec, NO_APP, found, False) is None
    found.insert(0, Leaf("main", None, html))
    block = resolve(spec, NO_APP, found, True)
    assert block == fp_core.items_block([mark.MARK_LABEL, mark.MARK_NEXT], keep_values=True)
    # 공정 Capa 상세 화면 덩이(`skip_boxes`)는 설비 일정 대신 서는 칸 안 마크를 뺀다(그 자리 덩이
    # process_capa_detail/absent 몫 — 12차 e01 빈 설비 DB 회차).
    detail = registry.block("process_capa_detail/error")
    boxed = Leaf("main", None, html, boxes=("process_detail_dynamic_absent",))
    assert resolve(detail, NO_APP, [boxed], False) is None
    assert resolve(detail, NO_APP, [Leaf("main", None, html), boxed], False) is not None


def test_a_frame_index_spec_keeps_the_hidden_index_cells_apart() -> None:
    """등록표 `normalize.frame_index` 덩이는 감춘 색인(`index: hidden` — 표 값에서는 걷음)을 걷기
    전에 `table_csv.index_cells` 꼴로 받아 해시로 싣는다 — 새 서버 표 자료 `frame_index` 와 같은
    함수(12차 b49). 등록표가 묻지 않는 표는 칸이 없다."""
    frame = pd.DataFrame({"공정": ["B", "A", "C"], "값": [1.0, 2.0, 3.0]}, index=[3, 2, 0])
    proto = SimpleNamespace(
        arrow_data=SimpleNamespace(HasField=lambda _name: False),
        column_order=(),
        columns="",
        editing_mode=0,
    )
    element = SimpleNamespace(type="dataframe", value=frame, proto=proto)

    def spec(normalize: dict[str, Any]) -> fp_registry.BlockSpec:
        return fp_registry.BlockSpec(
            id="s/x", kind="table", screen="s", owner="screen", state="first",
            apptest={"source": "dataframe"}, producer="", api=None, normalize=normalize,
        )  # fmt: skip

    block = _table(element, spec({"index": "hidden", "frame_index": True}), False)
    assert block["frame_index"] == fp_core.frame_index_digest(table_csv.index_cells(frame))
    assert block["index"] is None  # 표 값 쪽은 그대로 색인을 걷는다
    assert "frame_index" not in _table(element, spec({"index": "hidden"}), False)
    plain = SimpleNamespace(type="dataframe", value=frame.reset_index(drop=True), proto=proto)
    assert _table(plain, spec({"frame_index": True}), False)["frame_index"] is None


def test_the_pending_source_reads_the_heading_its_help_and_the_slot() -> None:
    """`pending` 덩이(호기 없는 Space 「연결 대기」 — 12차 e02)는 지금 `render_pending_source` 가
    그리는 제목 마크다운(「:material/pending:」) 글 · 그 풍선 · 바로 뒤 점선 자리 html 의 글 마디다.
    자리가 없으면 덩이 없음."""
    from capa_simulation.components.module_slot import slot_html
    from capa_simulation.components.sample_data import PENDING_SLOT_CLASS

    registry = fp_registry.load()
    spec = registry.block("space_status/pending")
    heading = SimpleNamespace(
        type="markdown",
        value="#### :material/pending: Space 현황",
        proto=SimpleNamespace(help="들어올 값"),
    )
    body = slot_html("설비 운영 DB 연결 대기", "", css_class=PENDING_SLOT_CLASS, min_height="72px")
    slot = SimpleNamespace(type="html", proto=SimpleNamespace(body=body))
    other = SimpleNamespace(type="caption", value="다른 글", proto=SimpleNamespace(help=""))
    assert resolve(spec, NO_APP, [Leaf("main", None, other)], False) is None
    found = [Leaf("main", None, other), Leaf("main", None, heading), Leaf("main", None, slot)]
    block = resolve(spec, NO_APP, found, True)
    expected = ["#### :material/pending: Space 현황", "들어올 값", "설비 운영 DB 연결 대기"]
    assert block == fp_core.items_block(expected, keep_values=True)
    assert block["values"] == ["Space 현황", "들어올 값", "설비 운영 DB 연결 대기"]


def _frame_leaf(frame: pd.DataFrame) -> Leaf:
    return Leaf("main", None, SimpleNamespace(type="dataframe", value=frame))


def test_the_unit_list_spec_does_not_take_the_hidden_preference_table(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """가용설비 「분류별 내역 › 호기 목록」(`gap.units`)이 서지 않는 회차(넷째 표본 — 공식버전이
    없어 Static 이 비고 범위가 빔 · 「표시할 값이 없습니다.」)에 같은 회차 본문 첫 표 — 숨은
    회차에도 그리는 Preference 「입력 비가동」 표 — 를 집지 않는다(12차 h01: 10차부터의 지문 실패 1
    은 그 오집음이었다). 호기 목록이 서면 그 표를 집는다. 거르는 열이 지금 `_unit_table` 열인지는
    `tests/test_fp_tools.py` 가 본다."""
    registry = fp_registry.load()
    spec = registry.block("available_equipment_status@Summary/gap.units")
    column = str(spec.apptest.get("column") or "")
    assert column
    units = pd.DataFrame(
        {"월": ["26.11"], "공정": ["P1"], "분류": ["가용"], "설비명": ["U-01"], column: [30]}
    )
    preference = pd.DataFrame({"공정": ["P1"], "26.11": [0.0]})
    assert resolve(spec, NO_APP, [_frame_leaf(preference)], False) is None
    taken: list[pd.DataFrame] = []

    def table(element: Any, _spec: Any, _keep: bool) -> fp_core.Block:
        taken.append(element.value)
        return {}

    monkeypatch.setattr(sys.modules[__name__], "_table", table)
    resolve(spec, NO_APP, [_frame_leaf(units), _frame_leaf(preference)], False)
    assert len(taken) == 1 and list(taken[0].columns) == list(units.columns)


def test_the_grey_line_spec_stands_only_when_a_line_stands() -> None:
    """「Static 대비 일정」 회색 한 줄(`gap.lines` — `texts` + `absent_if_none`)은 든 글이 없으면
    덩이 없음이다(새 서버는 줄이 없으면 키를 두지 않는다). 든 글이 있으면 그린 차례 글 덩이."""
    registry = fp_registry.load()
    spec = registry.block("available_equipment_status@Summary/gap.lines")

    def caption(text: str) -> Leaf:
        return Leaf("main", None, SimpleNamespace(type="caption", value=text))

    assert resolve(spec, NO_APP, [caption("다른 글")], False) is None
    block = resolve(spec, NO_APP, [caption("다른 글"), caption("표시할 값이 없습니다.")], True)
    assert block is not None and block["n"] == 1
    assert block == fp_core.text_block(["표시할 값이 없습니다."], keep_values=True)


def _text_leaf(kind: str, text: str, expander: str | None = None) -> Leaf:
    return Leaf("main", expander, SimpleNamespace(type=kind, value=text))


def test_an_evidence_month_the_screen_fell_back_from_is_absent() -> None:
    """공정 Capa 상세 산출 근거 달 덩이(`kept`)는 화면이 그 달을 그렸을 때만 선다 — 축 밖 달이면
    화면이 첫 달로 물러서 세션 칸을 덮고 첫 달 카드를 그리므로 그 달 덩이가 아니다(새 서버도 축
    달만 싣는다 — 사내 DB 축이 합성 표본 달을 다 덮지 못해도 거짓 빨강이 아니게)."""
    registry = fp_registry.load()
    spec = registry.block("process_capa_detail/evidence.cards[202801]")
    card = Leaf(
        "main", "산출 근거", SimpleNamespace(type="html", proto=SimpleNamespace(body="카드"))
    )
    stayed = cast("AppTest", SimpleNamespace(session_state={"process_detail_month": 202801}))
    fell = cast("AppTest", SimpleNamespace(session_state={"process_detail_month": 202612}))
    assert resolve(spec, stayed, [card], False) == fp_core.text_block(["카드"])
    assert resolve(spec, fell, [card], False) is None


def test_the_latest_official_line_is_read_without_the_markdown_escapes() -> None:
    """HOME 설정 「주요 Case」 의 슬롯 1 공식버전 줄은 사람 글 막음(`literal_markdown` 역빗금)을
    걷어 뜬다 — 공식안 이름에 구두점(「26.11」 · 「(DEMO-SIM-2644)」)이 있어도 새 서버 꾸밈 없는
    글과 같다."""
    from capa_simulation.components.literal_markdown import literal_markdown

    registry = fp_registry.load()
    spec = registry.block("home/settings.main_cases")
    name = "DEMO 26.11 정기 (DEMO-SIM-2644) 공식안"
    found = [
        _text_leaf("markdown", "#### 주요 Case"),
        _text_leaf("caption", literal_markdown("버전 v2 · 26.11_정기")),
        _text_leaf(
            "markdown", f":material/verified: 슬롯 1 · 공식버전: **{literal_markdown(name)}**"
        ),
    ]
    assert literal_markdown(name) != name
    assert resolve(spec, NO_APP, found, True) == fp_core.items_block(
        ["버전 v2 · 26.11_정기", f"슬롯 1 · 공식버전: {name}"], keep_values=True
    )


def test_a_section_caption_is_read_without_the_markdown_escapes() -> None:
    """구획 머리 캡션(Admin 표시순서 · 라인 그룹 · Proc Rename)은 사람 글 막음(`literal_markdown`
    역빗금)을 걷어 뜬다 — 메모 없는 웹 저장이 출처에 적는 「웹 직접 편집 · 기준 정보/설비대수」
    처럼 구두점이 든 출처 · 메모도 새 서버 꾸밈 없는 글과 같다."""
    from capa_simulation.components.literal_markdown import literal_markdown

    registry = fp_registry.load()
    spec = registry.block("admin_area/display_order.captions")
    source = "웹 직접 편집 · 기준 정보/설비대수"
    caption = f"공용 버전 v2 · {literal_markdown(source)} · 2026-11-02 17:58"
    found = [
        _text_leaf("markdown", "#### 앞 구획"),
        _text_leaf("markdown", "#### 직접 편집"),
        _text_leaf("caption", caption),
        _text_leaf("markdown", "#### 뒤 구획"),
    ]
    assert literal_markdown(source) != source
    assert resolve(spec, NO_APP, found, True) == fp_core.text_block(
        [f"공용 버전 v2 · {source} · 2026-11-02 17:58"], keep_values=True
    )


def test_no_voc_post_box_is_no_block() -> None:
    """VOC 글 상자(`expanders` — 이름표 갈래 아님)가 하나도 없으면 덩이 없음이다 — 새 서버도 글이
    없으면 싣지 않고, 「아직 올라온 글이 없습니다.」 는 요약 덩이 몫이다."""
    registry = fp_registry.load()
    spec = registry.block("voc/posts")
    empty = _text_leaf("caption", "아직 올라온 글이 없습니다.")
    assert resolve(spec, NO_APP, [empty], False) is None
    box = _text_leaf("markdown", "본문", "개선 · 제목 · DEMO")
    expected = fp_core.items_block([["개선 · 제목 · DEMO", "본문"]])
    assert resolve(spec, NO_APP, [box], False) == expected


def test_a_name_with_angle_brackets_leaves_no_stray_backslash() -> None:
    """이름 속 꺾쇠(「<가정>」 — `literal_markdown` 이 역빗금으로 막음)는 태그 걷기 앞에 푼다 —
    조회 조건 값 칸 · 「주요 Case」 줄에 역빗금 하나가 남지 않고 새 서버 글(「<가정>」 — 태그로
    걷힘)과 같다. 꺾쇠 안 글은 두 쪽 모두 보이는 글에서 빠진다."""
    from capa_simulation.components.literal_markdown import literal_markdown

    name = "26년 11월 정기 Capa 검토 <가정> *B* #1 · r3"
    shown = literal_markdown(name)
    assert "\\<" in shown
    side = [
        Leaf("sidebar", None, SimpleNamespace(type="caption", value=CONDITIONS_SECTION.title)),
        Leaf("sidebar", None, SimpleNamespace(type="button", label=shown, key="scenario_field")),
    ]
    assert condition_items(side) == [fp_core.visible_text(name)]
    line = _plain(f"슬롯 1 · 공식버전: **{shown}**")
    assert line == fp_core.visible_text(f"슬롯 1 · 공식버전: {name}")
    assert "\\" not in line


def test_the_schedule_list_takes_the_empty_caption_when_no_batch_stands() -> None:
    """제약 시뮬레이션 「개조 일정」(`or_caption`)은 차수 줄이 서면 그 줄들, 넣을 차수가 없으면 바로
    뒤 빈 상태 캡션 하나를 뜬다(새 서버 `empty` 글과 맞댐). 줄 뒤에 선 캡션은 받지 않는다."""
    registry = fp_registry.load()
    spec = registry.block("constraint_simulation/schedule.lines")
    head = _text_leaf("markdown", "**개조 일정**")
    empty = _text_leaf("caption", "넣을 수 있는 차수가 없습니다.")
    assert resolve(spec, NO_APP, [head, empty], False) == fp_core.text_block(
        ["넣을 수 있는 차수가 없습니다."]
    )
    line = _text_leaf("markdown", "1차 · 26.12")
    assert resolve(spec, NO_APP, [head, line, empty], False) == fp_core.text_block(["1차 · 26.12"])


def test_the_manual_downtime_history_is_found_in_its_expander(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """입력 비가동 저장 이력 표(`in_expander`)는 「저장 이력 n건」 펼침 안 표다 — 빈 이력은 표 대신
    캡션이라 본문 표 수가 줄어도 자리 어긋남(화면째 멈춤)이 아니라 덩이 없음이다. 머리 캡션
    덩이(`outside_expander`)는 그 펼침 안 캡션을 섞지 않는다. 두 덩이는 새 앱과 짝이 없어(입력
    비가동이 설비 시나리오마다 따로) 등록표에 없고, 이 시험이 두 찾는 법을 붙든다."""

    def spec_of(name: str, kind: str, apptest: dict[str, Any]) -> Any:
        return fp_registry._block(
            {
                "id": f"available_equipment_status@Preference/{name}",
                "kind": kind,
                "tab": "Preference",
                "apptest": apptest,
            },
            "available_equipment_status",
        )

    spec = spec_of("history.table", "table", {"source": "dataframe", "in_expander": "저장 이력"})
    box = ":material/history: 저장 이력 0건"
    editor = _frame_leaf(pd.DataFrame({"공정": ["P1"], "26.11": [0.0]}))
    assert (
        resolve(
            spec, NO_APP, [editor, _text_leaf("caption", "아직 저장한 적이 없습니다.", box)], False
        )
        is None
    )
    taken: list[pd.DataFrame] = []

    def table(element: Any, _spec: Any, _keep: bool) -> fp_core.Block:
        taken.append(element.value)
        return {}

    monkeypatch.setattr(sys.modules[__name__], "_table", table)
    saves = pd.DataFrame({"버전": ["v1"]})
    resolve(
        spec,
        NO_APP,
        [editor, Leaf("main", box, SimpleNamespace(type="dataframe", value=saves))],
        False,
    )
    assert len(taken) == 1 and list(taken[0].columns) == ["버전"]

    caption = spec_of(
        "downtime.caption",
        "text",
        {"source": "section", "index": 0, "count": 1, "part": "empty", "outside_expander": True},
    )
    found = [
        _text_leaf("markdown", "#### 월별 비가동대수(입력)"),
        _text_leaf("caption", "공용 버전 없음"),
        editor,
        _text_leaf("caption", "아직 저장한 적이 없습니다.", box),
    ]
    assert resolve(caption, NO_APP, found, False) == fp_core.text_block(["공용 버전 없음"])


@pytest.mark.skipif(
    not os.environ.get("FP_SIM_DB"), reason="지문 뜨기 — scripts/fp_screens.py 가 부른다"
)
def test_capture_screens(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import fp_service  # 입력 정체 · 합성 표지 — 뜨기 두 길이 같은 함수로 짓는다

    import capa_simulation.settings as settings
    from capa_simulation.components.tab_state import remembered_tab_key

    source_sim, source_eq = Path(os.environ["FP_SIM_DB"]), Path(os.environ["FP_EQ_DB"])
    sim, eq = tmp_path / "sim.duckdb", tmp_path / "eq.duckdb"
    shutil.copy2(source_sim, sim)
    shutil.copy2(source_eq, eq)
    # 사본만 연다 — 설정 경로를 바꾼 뒤 그 경로가 이 시험의 임시 폴더 아래인지 먼저 본다.
    monkeypatch.setattr(settings, "DUCKDB_PATH", sim)
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", eq)
    for path in (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH):
        assert path.resolve().is_relative_to(tmp_path.resolve()), "사본이 아닌 DB 를 열려 한다"

    registry = fp_registry.load(Path(os.environ.get("FP_REGISTRY") or fp_registry.REGISTRY_PATH))
    assert not fp_registry.problems(registry)
    assert not ROUND or ROUND in registry.rounds, f"등록표에 없는 회차 {ROUND}"
    POPOVER_BLOCK_KEYS.clear()
    POPOVER_BLOCK_KEYS.update(
        str(spec.apptest["key"])
        for spec in registry.blocks()
        if spec.apptest.get("source") == "popover"
    )
    raw = os.environ.get("FP_RAW") == "1"
    sweep = os.environ.get("FP_TABS") == "1"
    synthetic = fp_service.synthetic_input(sim)
    keep = os.environ.get("FP_KEEP") == "1" and synthetic
    today = real_dt.date.fromisoformat(os.environ.get("FP_TODAY") or fp_service.DEFAULT_TODAY)

    modules = use_modules(monkeypatch, tmp_path)

    st.cache_data.clear()
    st.cache_resource.clear()
    stub_unregistered_components(monkeypatch)
    install_recorders(monkeypatch)
    restore = fp_today.freeze(today)
    try:
        blocks, report, period = _capture(registry, raw, sweep, keep, remembered_tab_key)
    finally:
        restore()
    header = {
        "route": "apptest",
        "input": fp_service.input_identity(source_sim, source_eq),
        "today": today.isoformat(),
        "period": period,
        "registry": registry.schema,
        "synthetic": synthetic,
        "keep_values": keep,
        "raw": raw,
        "tabs": sweep,
        "seconds": report["seconds"],
        "modules": modules,
        # 어둡게 회차만 적는다(밝게 — 기본 — 판의 머리는 그대로).
        **({"theme": THEME} if THEME else {}),
        # 회차를 고른 판만(보통 회차의 머리는 그대로).
        **({"round": ROUND} if ROUND else {}),
    }
    out = Path(os.environ["FP_OUT"])
    out.write_text(
        json.dumps(fp_core.manifest(header, blocks), ensure_ascii=False, indent=1), encoding="utf-8"
    )
    out.with_suffix(".report.json").write_text(
        json.dumps({**report, "header": header}, ensure_ascii=False, indent=1, default=str),
        encoding="utf-8",
    )
    errors = {page: info["error"] for page, info in report["pages"].items() if info["error"]}
    assert not errors, errors


def use_modules(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> str | None:
    """모듈 켬 회차(`FP_MODULES_ROOT`) — conftest 가 없는 자리로 돌린 모듈 뿌리를 이 시험
    안에서만 다시 켜고(데이터 뿌리는 시험 임시 폴더 · 끄는 스위치는 `FP_MODULES_DISABLED`), 찾기
    캐시 · 실행 기록을 비운다. 그 판의 정체(새 서버가 응답 머리에 싣는
    `internal_modules_view.root_identity` 와 같은 함수)를 돌려준다 — 안 켠 회차는 conftest 의 없는
    자리라 None."""
    from capa_simulation.api import internal_modules_view

    root = os.environ.get("FP_MODULES_ROOT", "")
    if root:
        monkeypatch.setenv(module_registry.ROOT_ENV_VAR, root)
        monkeypatch.setenv(module_registry.DATA_ROOT_ENV_VAR, str(tmp_path / "module-data"))
        disabled = os.environ.get("FP_MODULES_DISABLED", "")
        if disabled:
            monkeypatch.setenv(module_registry.DISABLED_ENV_VAR, disabled)
    module_registry.clear_discovery_cache()
    module_failures.clear_records()
    return internal_modules_view.root_identity()


# 등록표 세션 값의 날짜 표지 — JSON 에 날짜를 둘 수 없어 「@date:YYYY-MM-DD」 글로 적는다
# (가용설비 Main 「볼 내용」 기준일 · 조회일 같은 날짜 칸 위젯 — 기본값 밖 질의 덩이, 8차 반박
# F3). 표지 글 하나는 날짜로, 모두 표지인 목록은 날짜 튜플로 바꾸고 나머지 값은 그대로 둔다.
DATE_MARK = "@date:"


def _session_value(value: Any) -> Any:
    if isinstance(value, str) and value.startswith(DATE_MARK):
        return real_dt.date.fromisoformat(value.removeprefix(DATE_MARK))
    if (
        isinstance(value, list)
        and value
        and all(isinstance(item, str) and item.startswith(DATE_MARK) for item in value)
    ):
        return tuple(real_dt.date.fromisoformat(item.removeprefix(DATE_MARK)) for item in value)
    return value


def _capture(
    registry: fp_registry.Registry,
    raw: bool,
    sweep: bool,
    keep: bool,
    remembered_tab_key: Callable[[str], str],
) -> tuple[dict[str, fp_core.Block], dict[str, Any], list[int] | None]:
    started = time.perf_counter()
    blocks: dict[str, fp_core.Block] = {}
    report: dict[str, Any] = {"pages": {}}
    # 회차의 「서지 않음」 표기 덩이(등록표 회차 `absent`) — 자리가 모자라도 위치 어긋남이 아니다.
    quiet = set(registry.rounds[ROUND].absent) if ROUND else set()
    period: list[int] | None = None
    specs = {Path(spec.path).stem: spec for spec in ALL_SPECS}

    def render(
        stem: str, tab: tuple[str, str] | None, preset: str | None = None, dialog: bool = False
    ) -> list[tuple[str, tuple[str, ...]]]:
        nonlocal period
        RECORD.clear()
        # 화면마다 새 AppTest(새 세션) — 화면 탭 상한(10)과 앞 화면의 세션 값을 피한다. 캐시는
        # 프로세스에 남는다.
        app = AppTest.from_file(str(APP), default_timeout=600)
        if THEME:
            app.query_params["theme"] = THEME
        if tab is not None:
            app.session_state[remembered_tab_key(tab[0])] = tab[1]
        if stem in {s.id for s in registry.screens}:
            for name, value in registry.screen(stem).session.items():
                app.session_state[name] = value
        if ROUND:
            # 회차 세션 값 — 모든 화면에(빈 설비 DB 회차: 「샘플 데이터」 끔 — 새 앱은 늘 끈 모습).
            for name, value in registry.rounds[ROUND].session.items():
                app.session_state[name] = value
        # 등록표 `apptest.session` — 그 세션 값으로 다시 그린 화면에서만 뜨는 덩이(종류 단추 등).
        # 팝업 덩이의 열림 칸은 첫 회차 뒤에 적는다(아래).
        opened: dict[str, Any] = json.loads(preset or "{}")
        if not dialog:
            for name, value in opened.items():
                app.session_state[name] = _session_value(value)
        label = stem if tab is None else f"{stem}@{tab_label(tab[1])}"
        if dialog:
            label = f"{label}#dialog{preset}"
        elif preset is not None:
            label = f"{label}#{preset}"
        began = time.perf_counter()
        error = None
        try:
            if specs[stem].url_path:
                # 주소를 따로 단 화면(Dynamic Capa — `dynamic_capa`)은 첫 회차 전에는 파일 이름으로
                # 찾지
                # 못해 HOME 이 섰다(AppTest.switch_page 설명) — 한 번 돌린 뒤 옮긴다.
                app.run()
            app.switch_page(specs[stem].path).run()
            if dialog:
                # 팝업 판 — 첫 회차(화면을 옮기는 회차는 다른 화면의 열림 칸을 비운다) 뒤 등록표
                # `apptest.session` 의 칸(열림 칸 등)을 적고 한 번 더 그려 팝업 안 덩이만 뜬다.
                for name, value in opened.items():
                    app.session_state[name] = value
                app.run()
        except Exception as exc:  # noqa: BLE001 — 한 화면이 멈춰도 다음 화면은 뜬다
            error = f"{type(exc).__name__}: {str(exc)[:160]}"
        seconds = time.perf_counter() - began
        found = leaves(app) if error is None else []
        # 멈춘 회차(마크 · 빈 상태 줄) — 등록표보다 적게 선 자리 덩이(멈춘 자리 뒤 요소가 서지
        # 않음)와 빈 글 덩이는 「덩이 없음」 이다(새 서버도 키를 두지 않는다). 보통 회차의 자리
        # 어긋남은 그대로 멈춘다.
        stopped = error is None and stopped_render(found)
        made: dict[str, fp_core.Block] = {}
        if error is None:
            screen = registry.screen(stem) if stem in {s.id for s in registry.screens} else None
            for spec in () if screen is None else screen.blocks:
                if spec.tab != (None if tab is None else tab_label(tab[1])):
                    continue
                if _in_dialog(spec) != dialog:
                    continue
                if _preset_of(spec) != preset:
                    continue
                try:
                    block = resolve(spec, app, found, keep)
                except PositionMismatch as exc:
                    if (stopped or spec.id in quiet) and exc.fewer:
                        # 멈춘 회차 · 회차의 「서지 않음」 표기 덩이 — 등록표보다 적게 선 자리는
                        # 덩이 없음(빈 설비 DB 회차의 Summary 구획 — 호기가 있어야 선다).
                        continue
                    error = f"위치 어긋남 — {exc}"
                    break
                if stopped and stopped_absent(block):
                    block = None
                if block is not None:
                    made[spec.id] = block
            if raw:
                made.update(raw_blocks(label, found))
            if period is None and "production_month_range_v2" in app.session_state:
                chosen = app.session_state["production_month_range_v2"]
                period = [int(str(part).replace("-", "")) for part in chosen]
        blocks.update(made)
        seen_tabs = list(RECORD.tabs)
        report["pages"][label] = {
            "s": round(seconds, 2),
            "error": error,
            "stopped": stopped,
            "exceptions": [str(item.message)[:200] for item in app.exception],
            "blocks": len(made),
            "kinds": dict(Counter(leaf.kind for leaf in found)),
            "downloads": len(RECORD.downloads),
            "components": len(RECORD.components),
            "tabs": seen_tabs,
        }
        return seen_tabs

    for stem in wanted_screens(registry, raw):
        seen = render(stem, None)
        screen_specs = (
            registry.screen(stem).blocks if stem in {s.id for s in registry.screens} else ()
        )
        dialogs = {_preset_of(spec) for spec in screen_specs if _in_dialog(spec)}
        for dialog_preset in sorted(name for name in dialogs if name is not None):
            render(stem, None, dialog_preset, dialog=True)
        presets = {(_preset_of(spec), spec.tab) for spec in screen_specs if not _in_dialog(spec)}
        for preset, tab_name in sorted(
            (item for item in presets if item[0] is not None),
            key=lambda item: (item[1] or "", item[0]),
        ):
            if tab_name is None:
                render(stem, None, preset)
                continue
            # 탭 안 덩이의 세션 판(가용설비 현황 Summary 의 「표」 표현 · 「공정별 내역」 보기) —
            # 그 탭을 연 채 세션 값을 적고 그린다(첫 그림이 본 탭 줄에서 탭 열쇠 · 이름표를 찾는다).
            found_tab = next(
                (
                    (key, label)
                    for key, labels in _unique_tabs(seen)
                    for label in labels
                    if tab_label(label) == tab_name
                ),
                None,
            )
            if found_tab is not None:
                render(stem, found_tab, preset)
        if not sweep:
            continue
        for key, labels in _unique_tabs(seen):
            for label in labels[1:]:  # 첫 탭은 기본 그림에 이미 있다
                render(stem, (key, label))
    report["seconds"] = round(time.perf_counter() - started, 2)
    return blocks, report, period


def _in_dialog(spec: fp_registry.BlockSpec) -> bool:
    """첫 회차 뒤에 세션 값을 적고 한 번 더 그려 뜨는 덩이 — 팝업 source, `apptest.dialog`(팝업 안
    고르기 상자 선택지 등), `apptest.after_first_run`(화면이 첫 회차에 제 기본값으로 덮는 위젯 칸 —
    HOME GAP 토글)."""
    return (
        spec.apptest.get("source") in ("dialog", "dialog_table")
        or bool(spec.apptest.get("dialog"))
        or bool(spec.apptest.get("after_first_run"))
    )


def _preset_of(spec: fp_registry.BlockSpec) -> str | None:
    """덩이의 세션 값 묶음(`apptest.session`)을 한 글로 — 없으면 None(기본 그림에서 뜬다)."""
    session = spec.apptest.get("session")
    return json.dumps(session, ensure_ascii=False, sort_keys=True) if session else None


def _unique_tabs(
    seen: list[tuple[str, tuple[str, ...]]],
) -> Iterator[tuple[str, tuple[str, ...]]]:
    done: set[str] = set()
    for key, labels in seen:
        if key not in done:
            done.add(key)
            yield key, labels
