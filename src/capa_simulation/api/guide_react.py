# Purpose: 새 화면(React) Guide 판 — 지금 앱과 같은 원문에 새 화면에서 달라진 글만
# 갈아 끼워 낸다.

"""새 화면 Guide 판(2026-12-13 보드 D6-BULK ④ 가 「새 화면 판 글 따로」).

두 앱은 한 원문(`guides/<화면 id>.md`)을 읽는다. 새 화면에서 동작 · 자리가
달라진 곳(Space 저장 줄 「적용」 · 「버리기 ▾」 · 「배치 편집」 켜기 자리 · 화면
고정)을 지금 앱 원문 그대로 두면 새 화면 서술이 틀리고, 원문을 고치면 지금 앱
서술이 틀린다. 그래서 새 서버 창구(`api.app.guide_view`)만 이 갈아 끼움을 얹어
낸다 — 지금 앱 원문 · 지금 앱 Guide 는 그대로다. 새 화면에만 있는 기능(Space 「3D 보기」)의 글도
원문에 두지 않고 짝으로 더한다 — 지금 앱 Guide 가 없는 토글을 말하지 않게(절 하나를 통째로 더하면
뒤따르는 제목 줄이 원문 조각이다).

갈아 끼울 짝은 새 서버 쪽 `api/guide_react_edits/<화면 id>.md` 에 둔다(Guide 가 아니라
짝 목록 — 화면이 그대로 읽지 않는다. 지금 앱 원문 자리 `guides/` 밖이다). 짝마다
`<<<< 원문` 다음 줄부터 `==== 새 화면` 앞 줄까지가 원문 조각, 그 뒤 `>>>>` 앞 줄까지가
새 화면 글이다. 원문 조각은 원문에 꼭 한 번 있어야 한다(`tests/test_web_guide_react.py`
— 원문 그 자리를 고치면 짝도 같이 고친다). 원문의 다른 줄은 손대지 않아 두 판이 따로
낡지 않는다. 원문 조각이 없으면(원문을 고쳤는데 짝을 못 고침) 그 짝만 건너뛴다 — 그
자리는 지금 앱 글이다.

아직 만드는 중인 기능의 글은 `guide_react_edits/unfinished/<화면 id>.md` 에 같은 꼴로 두고
「구현 중 화면」 을 보는 사람에게만 얹는다 — 막힌 사람의 화면에 없는 것을 Guide 가 말하지
않는다.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from capa_simulation import settings

EDITS_DIR: Final = settings.PROJECT_ROOT / "src" / "capa_simulation" / "api" / "guide_react_edits"
UNFINISHED: Final = "unfinished"
_OLD: Final = "<<<< 원문"
_NEW: Final = "==== 새 화면"
_END: Final = ">>>>"


def parse_edits(text: str) -> list[tuple[str, str]]:
    """짝 목록 글 → (원문 조각, 새 화면 글) 짝들. 첫 `<<<< 원문` 앞(머리 설명)은 읽지 않는다."""
    pairs: list[tuple[str, str]] = []
    old: list[str] | None = None
    new: list[str] | None = None
    for line in text.splitlines():
        if line == _OLD:
            old, new = [], None
        elif line == _NEW and old is not None:
            new = []
        elif line == _END and old is not None and new is not None:
            pairs.append(("\n".join(old), "\n".join(new)))
            old, new = None, None
        elif new is not None:
            new.append(line)
        elif old is not None:
            old.append(line)
    return pairs


def screen_edits(screen: str, folder: Path | None = None) -> list[tuple[str, str]]:
    """그 화면의 짝(짝 목록이 없으면 빈 목록)."""
    path = (folder or EDITS_DIR) / f"{screen}.md"
    return parse_edits(path.read_text(encoding="utf-8")) if path.is_file() else []


def react_guide(
    screen: str, text: str, folder: Path | None = None, *, unfinished: bool = False
) -> str:
    """새 화면 판 Guide 원문 — 그 화면의 짝을 차례로 얹는다. 원문 조각이 꼭 한 번 있는 짝만 갈고,
    없거나 여럿이면 그 짝은 건너뛴다(지금 앱 글로 선다 — 시험이 짝을 지킨다). 끝으로 새 화면에서
    낱말 표대로 바꾼 단추 이름(`react_words`)을 모든 화면 Guide 에 갈아 끼운다.

    `unfinished` — 보는 사람에게 「구현 중 화면」 이 열려 있나. 참이면 만드는 중인 기능의 짝
    (`UNFINISHED` 폴더)도 얹는다."""
    from capa_simulation.api.react_words import react_words

    pairs = screen_edits(screen, folder)
    if unfinished:
        pairs += screen_edits(screen, (folder or EDITS_DIR) / UNFINISHED)
    for old, new in pairs:
        if old and text.count(old) == 1:
            text = text.replace(old, new)
    return react_words(text)
