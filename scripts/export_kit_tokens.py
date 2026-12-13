# Purpose: 공통 부품 바탕 토큰(--t-*) 원천 JSON 을 범위 붙은 CSS 생성물로 뽑는다(React 판 몫).

"""공통 부품 규격 바탕 토큰 뽑기(docs/react/kit.md 1장 — 세 층의 맨 아래).

원천은 `frontend/src/tokens/kit/<방향>.json` 이다 — 디자인 방향 보드에서 고른 방향의 값 한 벌(지금은
iX 하나). 지금 앱(Streamlit)과 함께 쓰는 `design/tokens.py` · `scripts/export_design_tokens.py` 는
건드리지 않는다(지금 앱 손대지 않음).

생성물은 `frontend/src/tokens/gen/kit-<방향>.css` 하나다. 값은 모두 **범위 안**에만 선다 —
`[data-kit-theme="<방향>"]` 를 단 칸 아래에서만 `--t-*` 가 살아, 그 표지를 달지 않은 지금 화면에는
아무것도 바뀌지 않는다. 테마는 바깥 틀 표지(`<html data-theme>`)를 따르고, 밀도는 그 칸 아래
`data-density="work|view"`(촘촘 · 덜 — 화면 성격마다)를 따른다.

- `[data-kit-theme]` — 테마 무관 값(`base`)과 밝은 값(`light`)
- `:root[data-theme="dark"] …` — 어두운 값(`dark`)
- `… [data-density="work|view"]` — 밀도 두 단(`density.work` · `density.view`)
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = PROJECT_ROOT / "frontend" / "src" / "tokens" / "kit"
OUT_DIR = PROJECT_ROOT / "frontend" / "src" / "tokens" / "gen"
GENERATOR = "scripts/export_kit_tokens.py"
DENSITIES = ("work", "view")


def sources() -> dict[str, dict[str, Any]]:
    """방향 이름 → 원천 JSON. 파일 이름과 `id` 가 같아야 한다."""
    found: dict[str, dict[str, Any]] = {}
    for path in sorted(SOURCE_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("id") != path.stem:
            raise ValueError(f"{path.name}: id {data.get('id')!r} 가 파일 이름과 다르다")
        found[path.stem] = data
    return found


def _block(selector: str, values: Mapping[str, object]) -> str:
    lines = [f"  {name}: {value};" for name, value in values.items()]
    return selector + " {\n" + "\n".join(lines) + "\n}\n"


def render_one(name: str, data: Mapping[str, Any]) -> str:
    base = dict(data["base"])
    light = dict(data["light"])
    dark = dict(data["dark"])
    density = dict(data["density"])
    scope = f'[data-kit-theme="{name}"]'
    origin = f"frontend/src/tokens/kit/{name}.json"
    head = f"/* 생성물 — 손대지 않음 · 짓는 곳 {GENERATOR} · 원천 {origin} */\n"
    parts = [
        head,
        _block(scope, {**base, **light}),
        _block(f':root[data-theme="dark"] {scope},\n:root[data-theme="dark"]{scope}', dark),
    ]
    for step in DENSITIES:
        selector = f'{scope} [data-density="{step}"],\n{scope}[data-density="{step}"]'
        parts.append(_block(selector, dict(density[step])))
    return "\n".join(parts)


def render() -> dict[str, str]:
    """생성물 파일 이름 → 글. 같은 원천이면 같은 바이트다."""
    return {f"kit-{name}.css": render_one(name, data) for name, data in sources().items()}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="공통 부품 바탕 토큰 생성물을 쓰거나 검사한다.")
    parser.add_argument("--check", action="store_true", help="쓰지 않고 다르면 실패한다")
    args = parser.parse_args(argv)
    outputs = render()
    stale = [
        name
        for name, text in outputs.items()
        if not (OUT_DIR / name).is_file() or (OUT_DIR / name).read_text(encoding="utf-8") != text
    ]
    if args.check:
        if stale:
            print(
                "부품 토큰 생성물이 원천과 다릅니다 — 돌려서 함께 커밋합니다: " + ", ".join(stale)
            )
            return 1
        return 0
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, text in outputs.items():
        (OUT_DIR / name).write_text(text, encoding="utf-8", newline="\n")
    place = OUT_DIR.relative_to(PROJECT_ROOT).as_posix()
    print(f"{place}: {', '.join(outputs)} (바뀜 {len(stale)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
