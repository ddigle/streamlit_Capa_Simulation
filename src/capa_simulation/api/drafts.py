# Purpose: 서버가 드는 저장 안 한 편집본의 손잡이 꼴(열쇠 · 번호 · 바탕 판)을 담는 빈 그릇이다.

"""편집본 손잡이 자리(결정 7 — 아직 빈 꼴).

브라우저는 편집본 번호(`draft_id`)만 알고, 표 · 되돌리기 이력 같은 알맹이는 서버가 든다. 이 모듈은
그 **손잡이**만 둔다 — 알맹이(갈래마다의 payload) · 잠금 칸은 화면을 옮길 때 채운다. 수명(만료)은
손잡이가 아니라 탭 시계(`api.draft_life`)가 맡는다.

- 단위는 「갈래마다 번호 하나」 다(상태 설계 `state.md` 3-1 의 꼴 — 창구 계약 틀에서 다시 정할 수
  있다). 열쇠 = (사람, 브라우저 탭, 갈래, 대상) — 같은 열쇠면 같은 번호를 돌려준다.
- 번호를 알아도 남의 것은 못 쓴다 — 꺼낼 때 요청 신원의 사람과 열쇠의 사람을 견준다. 통합인증
  꺼짐(개발 길)은 사람이 빈 글이다.
- 메모리 한 벌(한 프로세스 전제 — 일꾼 1). 서버가 다시 서면 비워진다(지금 세션과 같음).
"""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, replace
from typing import Final, Literal

DraftFamily = Literal["scenario", "equipment", "extra_process", "manual_downtime", "upload"]
FAMILIES: Final[tuple[DraftFamily, ...]] = (
    "scenario",
    "equipment",
    "extra_process",
    "manual_downtime",
    "upload",
)


@dataclass(frozen=True)
class DraftKey:
    """편집본 열쇠 — 사람 · 브라우저 탭 · 갈래 · 대상(시나리오 id · 설비 쌍 등을 글로)."""

    user: str
    tab: str
    family: DraftFamily
    target: str


@dataclass(frozen=True)
class DraftHandle:
    """브라우저가 아는 번호와 서버가 드는 손잡이 칸(알맹이는 아직 없다)."""

    draft_id: str
    key: DraftKey
    # 불러올 때 본 바탕 판(저장 · 적용 때 겹침 대조 재료).
    base: str
    mode: Literal["edit", "view"] = "edit"
    # 편집 하나마다 +1(늦은 응답 가리기 · 변경 표지).
    rev: int = 0
    created_at: float = 0.0
    touched_at: float = 0.0


class DraftHandles:
    """손잡이 한 벌(메모리). 알맹이를 담지 않는 빈 그릇이다."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._by_id: dict[str, DraftHandle] = {}
        self._by_key: dict[DraftKey, str] = {}

    def open(self, key: DraftKey, *, base: str, now: float) -> DraftHandle:
        """그 열쇠의 손잡이 — 없으면 새 번호로 연다. 같은 열쇠면 같은 번호다."""
        if key.family not in FAMILIES:
            raise ValueError(f"모르는 편집본 갈래: {key.family}")
        with self._lock:
            known = self._by_key.get(key)
            if known is not None:
                handle = replace(self._by_id[known], touched_at=now)
            else:
                handle = DraftHandle(uuid.uuid4().hex, key, base, created_at=now, touched_at=now)
                self._by_key[key] = handle.draft_id
            self._by_id[handle.draft_id] = handle
            return handle

    def get(self, draft_id: str, *, user: str) -> DraftHandle | None:
        """번호로 꺼낸다 — 다른 사람의 번호면 없는 것과 같다."""
        with self._lock:
            handle = self._by_id.get(draft_id)
        if handle is None or handle.key.user != user:
            return None
        return handle

    def close(self, draft_id: str, *, user: str) -> bool:
        """손잡이를 버린다(저장 · 버리기 뒤). 다른 사람의 번호는 버리지 못한다."""
        with self._lock:
            handle = self._by_id.get(draft_id)
            if handle is None or handle.key.user != user:
                return False
            del self._by_id[draft_id]
            self._by_key.pop(handle.key, None)
            return True
