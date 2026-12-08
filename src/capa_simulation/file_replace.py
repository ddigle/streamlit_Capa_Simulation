# Purpose: 파일 바꿔치기를 Windows 의 남이 쥔 파일 거절일 때만 1초 안에서 다시 시도한다.

"""파일 바꿔치기 다시 시도 — 표준 라이브러리만 쓰는 잎 모듈.

백신 · 색인 프로그램은 막 쓰고 닫은 파일을 잠깐 쥔다. 그 사이 Windows 는 그 파일
위로의 `os.replace` 를 거절한다(접근 거부 5 · 공유 위반 32). 임시 파일에 다 쓰고 바꿔
끼우는 자리 — 동기화 상태 파일(`persistence/sync_state.py`) · 감사 올림 표지
(`audit/spool.py`) · BDQ 토큰(`io/bdq_token.py`) · 모듈 받은 파일(`module_helpers.py`)
— 가 이 하나를 쓴다.

`winerror` 칸은 Windows 의 `OSError` 에만 있어 다른 OS 는 첫 실패를 그대로 올린다.
다른 번호 · 다른 예외도 그대로이고, 끝까지 거절되면 마지막 거절을 감싸지 않고 올린다.
임시 파일 치우기는 부르는 쪽 몫이다(자리마다 다르다). `capa_simulation` 의 다른 모듈을
import 하지 않는다 — 동기화 표시 쓰기는 COMMIT 직후에 불리고 Streamlit · io 를 import
하지 않는다.
"""

from __future__ import annotations

import os
import time
from typing import Final

# 다시 시도하기 전 쉼(초). 합이 1초 아래다 — 동기화 표시 쓰기는 잠금을 쥔 채 저장 경로에서 돈다.
RETRY_PAUSES: Final = (0.05, 0.1, 0.2, 0.4)
_WINDOWS_HELD_FILE_ERRORS: Final = frozenset({5, 32})


def _pause(seconds: float) -> None:
    time.sleep(seconds)


def held_by_another_program(error: PermissionError) -> bool:
    """Windows 가 남이 쥔 파일에 내는 거절인가. `winerror` 칸은 Windows 의 `OSError` 에만 있다."""
    return getattr(error, "winerror", None) in _WINDOWS_HELD_FILE_ERRORS


def replace_file(source: str | os.PathLike[str], target: str | os.PathLike[str]) -> None:
    """`os.replace` 를 Windows 의 남이 쥔 파일 거절일 때만 쉼을 두고 다시 시도한다(모듈 설명)."""
    for pause in RETRY_PAUSES:
        try:
            os.replace(source, target)
            return
        except PermissionError as error:
            if not held_by_another_program(error):
                raise
        _pause(pause)
    os.replace(source, target)
