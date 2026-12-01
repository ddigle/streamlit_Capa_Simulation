# Purpose: 화면 주소 · 링크 인자 낱말 표를 새 화면 라우터용 TS 생성물로 뽑는다.

"""링크 낱말 표 뽑기(사전 작업 6).

원천은 `src/capa_simulation/screen_links.py` 하나다. 생성물 `frontend/src/router/links.gen.ts`
(손대지 않음)는 화면 목록(id · 주소 낱말 · 경로 · 제목) · 화면마다 받는 인자 · 같은 뜻 낱말 ·
읽지 않고 지우는 낱말 · 모듈 주소 꼴을 담는다. 생성물을 커밋해 두므로 Node 빌드에는 파이썬이
필요 없다 — 원천과 어긋나면 `tests/test_screen_links.py` 가 빨강이다.

사용:

    .venv/bin/python scripts/export_screen_links.py          # 생성물을 쓴다
    .venv/bin/python scripts/export_screen_links.py --check  # 다르면 실패한다(쓰지 않는다)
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

from capa_simulation import screen_links  # noqa: E402

OUT_FILE = PROJECT_ROOT / "frontend" / "src" / "router" / "links.gen.ts"
GENERATOR = "scripts/export_screen_links.py"


def payload() -> dict[str, Any]:
    screens = [
        {
            "id": screen.screen_id,
            "href": screen.href,
            "path": screen.path,
            "title": screen.title,
            "default": screen.default,
        }
        for screen in screen_links.SCREENS
    ]
    params: dict[str, list[str]] = {}
    for param in screen_links.LINK_PARAMS:
        params.setdefault(param.screen_id, []).append(param.name)
    values = {
        f"{param.screen_id}.{param.name}": list(param.values)
        for param in screen_links.LINK_PARAMS
        if param.values
    }
    same = sorted(
        {
            tuple(sorted((param.name, param.same_as)))
            for param in screen_links.LINK_PARAMS
            if param.same_as
        }
    )
    return {
        "screens": screens,
        "params": params,
        "values": values,
        "sameWords": [list(pair) for pair in same],
        "dropped": list(screen_links.DROPPED_PARAMS),
        "modulePattern": f"^{screen_links.MODULE_ADDRESS.pattern}$",
    }


def render() -> str:
    data = payload()
    canonical = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    mark = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]

    def literal(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False, indent=2)

    return (
        f"// 생성물 — 손대지 않음 · 짓는 곳 {GENERATOR} · 값 지문 {mark}\n"
        f"export const SCREENS = {literal(data['screens'])} as const\n\n"
        "export type ScreenId = (typeof SCREENS)[number]['id']\n\n"
        f"export const LINK_PARAMS = {literal(data['params'])} as const\n\n"
        "export type LinkScreen = keyof typeof LINK_PARAMS\n"
        "export type LinkParamsOf<S extends LinkScreen> = Partial<\n"
        "  Record<(typeof LINK_PARAMS)[S][number], string>\n"
        ">\n\n"
        f"export const LINK_VALUES = {literal(data['values'])} as const\n\n"
        f"export const SAME_WORDS = {literal(data['sameWords'])} as const\n\n"
        f"export const DROPPED_PARAMS = {literal(data['dropped'])} as const\n\n"
        f"export const MODULE_ADDRESS = new RegExp({literal(data['modulePattern'])})\n"
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="링크 낱말 표 생성물을 쓰거나 검사한다.")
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
