# Purpose: HOME 월 그림 칸 자리 · 판정 · 이번 달을 손질 뒤 그림과 계산에서 재어 겹층 재료로 싣는다.

"""HOME 겹층 재료(`home/marks` — 새 덩이, 지금 앱 짝 없음).

화면은 월 그림 위에 겹층(옅은 막 · 테 · 띠 · 작은 값 글)을 그림 그릇과 따로 얹는다. 그 자리(px) ·
판정 · 이번 달은 **손질 뒤** 그림 사전(`home_touch.extras` 가 넘김)과 계산 결과에서 잰다 — 판정은
데이터로 정하고(`thresholds.status`) 그림 색에서 거꾸로 읽지 않는다.

덩이 꼴은 `Marks` 다. 줄 꼴 · 재는 셈은 겹층 갈래가 채우고, 그때 `home_touch.EXTRA_L0A` 에 한 줄을
단다(새 덩이 맨 앞 — 뒤 덩이가 `ctx.notes["marks"]` 를 읽음).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypedDict

if TYPE_CHECKING:
    from capa_simulation.api.home_touch import TouchContext


class Marks(TypedDict):
    """`home/marks` 덩이 꼴 — 달 칸(`cols`) · 그림마다 칸 자리 · 판정(`lob` · `top5` · `key` ·
    `bn`) · 이번 달(`now` — 축에 없으면 None) · 라벨 칸 「생산계획 LOB」 행 자리(`lob_label`)."""

    cols: list[dict[str, Any]]
    lob: list[dict[str, Any]]
    top5: list[dict[str, Any]]
    key: list[dict[str, Any]]
    bn: list[dict[str, Any]]
    now: dict[str, Any] | None
    lob_label: dict[str, Any] | None


def marks(specs: Mapping[str, dict[str, Any] | None], ctx: TouchContext) -> dict[str, Any]:
    """손질 뒤 그림 사전 모음 → 겹층 재료(지금은 빈 꼴)."""
    made: Marks = {
        "cols": [],
        "lob": [],
        "top5": [],
        "key": [],
        "bn": [],
        "now": None,
        "lob_label": None,
    }
    return dict(made)
