# Purpose: 화면 틀 세션 띠 · 로그인 늘리기 · 공지 받기의 글 · 경로 · 시간 값을 TS 생성물로 뽑는다.

"""세션 띠 글 · 규칙 값 뽑기(장부 D1 · D2 · D3).

열린 React 탭의 「다시 로그인」 · 재시작 · 끊김 띠, 쓰는 동안 로그인 늘리기, 공지 받기는 지금 앱의
툴바 스크립트(`components/sso_reconnect.py` · `components/sso_refresh.py`)와 알림 칸 공지 칩
(`components/alert_center.py` `TEXT`)이 하던 일이다. 글과 값의 주인은 그 파이썬이고(결정 4), 띠는
서버에 닿지 않는 때 서야 하므로 껍데기 목록(창구)이 아니라 빌드에 드는 생성물
`frontend/src/text/gen/session.ts`(손대지 않음)로 싣는다. 새 앱에만 있는 글은
`api/shell_texts.SESSION_TEXT` 다. 생성물을 커밋해 두므로 Node 빌드에는 파이썬이 필요 없다 — 원천과
어긋나면 `tests/test_session_texts_export.py` 가 빨강이다.

사용:

    PYTHONPATH=src .venv/bin/python scripts/export_session_texts.py          # 생성물을 쓴다
    PYTHONPATH=src .venv/bin/python scripts/export_session_texts.py --check  # 다르면 실패한다
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from capa_simulation.api import shell_texts  # noqa: E402
from capa_simulation.auth import names  # noqa: E402
from capa_simulation.components import (  # noqa: E402
    alert_center,
    sso_identity,
    sso_reconnect,
    sso_refresh,
)

OUT_FILE = PROJECT_ROOT / "frontend" / "src" / "text" / "gen" / "session.ts"
GENERATOR = "scripts/export_session_texts.py"
# 알림 칸 공지 칩 · 판 글(지금 `alert_center.TEXT` 에서 고른 열쇠).
NOTICE_TEXT_KEYS = ("notice", "notice_title", "notice_head", "notice_until")


def payload() -> dict[str, Any]:
    return {
        "paths": {
            "login": names.LOGIN_PATH,
            "logout": names.LOGOUT_PATH,
            "refresh": names.REFRESH_PATH,
            "notice": names.NOTICE_PATH,
            "health": names.HEALTH_PATH,
            "stage": sso_reconnect.STAGE_STATUS_PATH,
        },
        "headers": {
            "reason": names.REASON_HEADER,
            "refresh": names.REFRESH_HEADER,
            "refreshValue": names.REFRESH_HEADER_VALUE,
            "stage": sso_reconnect.STAGE_HEADER,
        },
        "times": {
            "probeWaitMs": sso_reconnect.PROBE_WAIT_MS,
            "probeGapMs": sso_reconnect.PROBE_GAP_MS,
            "probeTimeoutMs": sso_reconnect.PROBE_TIMEOUT_MS,
            "unreachableAfterMs": sso_reconnect.UNREACHABLE_AFTER_MS,
            "noticePollMs": sso_reconnect.NOTICE_POLL_MS,
            "refreshGapMs": sso_refresh.REFRESH_GAP_MS,
            "retryGapMs": sso_refresh.RETRY_GAP_MS,
            "staleSendMs": sso_refresh.STALE_SEND_MS,
        },
        "useEvents": list(sso_refresh.USE_EVENTS),
        "bands": sso_reconnect.band_texts(),
        "texts": {
            "restartLead": sso_reconnect.RESTART_LEAD,
            "restartTail": sso_reconnect.RESTART_TAIL,
            "waiting": sso_reconnect.WAITING_NOTICE,
            "unreachable": sso_reconnect.UNREACHABLE_NOTICE,
            "blocked": sso_reconnect.BLOCKED_NOTICE,
            "refreshLabel": sso_identity.REFRESH_LABEL,
            "refreshTip": sso_identity.REFRESH_TIP,
            **shell_texts.SESSION_TEXT,
        },
        "readPosts": list(shell_texts.READ_POSTS),
        "notice": {key: alert_center.TEXT[key] for key in NOTICE_TEXT_KEYS},
    }


def render() -> str:
    data = payload()
    canonical = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    mark = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
    body = json.dumps(data, ensure_ascii=False, indent=2)
    return (
        f"// 생성물 — 손대지 않음 · 짓는 곳 {GENERATOR} · 값 지문 {mark}\n"
        f"export const SESSION = {body} as const\n\n"
        "export type BandKind = keyof typeof SESSION.bands\n"
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="세션 띠 글 생성물을 쓰거나 검사한다.")
    parser.add_argument("--check", action="store_true", help="쓰지 않고 다르면 실패한다")
    args = parser.parse_args(argv)
    text = render()
    current = OUT_FILE.read_text(encoding="utf-8") if OUT_FILE.is_file() else None
    if args.check:
        if current != text:
            print(f"원천과 다름: {OUT_FILE.name} — 이 스크립트를 돌려 함께 커밋합니다.")
            return 1
        return 0
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(text, encoding="utf-8", newline="\n")
    print(f"{OUT_FILE.relative_to(PROJECT_ROOT).as_posix()} (바뀜 {int(current != text)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
