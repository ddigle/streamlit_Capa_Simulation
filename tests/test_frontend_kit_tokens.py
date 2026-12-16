# Purpose: 공통 부품 바탕 토큰(--t-*) 생성물이 원천과 같고 범위 안에만 서는지 지킨다.

"""부품 토큰 그물(docs/react/kit.md 1장).

- 생성물(`frontend/src/tokens/gen/kit-<방향>.css`)은 원천
  (`frontend/src/tokens/kit/<방향>.json`)을 메모리에서 다시 뽑은 바이트와 같다.
- 밝음 · 어둠, 촘촘(work) · 덜(view)은 같은 이름 벌을 갖는다 — 한쪽에만 있는
  이름은 테마나 밀도를 바꾸면 앞 값이 남는다.
- 모든 규칙은 `[data-kit-theme="<방향>"]` 범위 안이다 — 그 표지를 달지 않은 지금
  화면은 바뀌지 않는다.
- 공용 부품(`ui/kit`) · 견본 화면 CSS 가 읽는 `--t-*` 는 모두 생성물에 있다.
- 범위 표지는 문서 뿌리(index.html — 겉 입힘 ④ 미리 보기)와 개발 견본 화면만 단다.
  테마 층(styles/skin-ix.css)도 그 범위 안에서만 지금 토큰을 바탕 토큰에 잇는다.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import export_kit_tokens as export  # noqa: E402

FRONTEND_SRC = PROJECT_ROOT / "frontend" / "src"
SKIN = FRONTEND_SRC / "styles" / "skin-ix.css"
_RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")
_DECLARATION = re.compile(r"(--[A-Za-z0-9-]+)\s*:")
_USE = re.compile(r"var\((--t-[A-Za-z0-9-]+)")


def _rules(css: str) -> list[tuple[str, set[str]]]:
    body = re.sub(r"/\*[\s\S]*?\*/", "", css)
    return [(head.strip(), set(_DECLARATION.findall(decls))) for head, decls in _RULE.findall(body)]


def _top_level(head: str) -> list[str]:
    """선택자 목록을 괄호 밖 쉼표로만 가른다(`:is(a, button)` 안 쉼표는 그대로)."""
    parts, depth, start = [], 0, 0
    for index, char in enumerate(head):
        depth += {"(": 1, ")": -1}.get(char, 0)
        if char == "," and depth == 0:
            parts.append(head[start:index])
            start = index + 1
    return [*parts, head[start:]]


def test_the_generated_files_are_the_generators_output() -> None:
    outputs = export.render()
    assert outputs, "원천 JSON 이 없다(frontend/src/tokens/kit)"
    for name, text in outputs.items():
        path = export.OUT_DIR / name
        assert path.is_file(), f"{name} 이 없다 — python scripts/export_kit_tokens.py"
        assert path.read_text(encoding="utf-8") == text, (
            f"{name} 가 원천과 다르다 — python scripts/export_kit_tokens.py"
        )


def test_light_dark_and_both_densities_carry_the_same_names() -> None:
    for name, data in export.sources().items():
        assert set(data["light"]) == set(data["dark"]), name
        density = data["density"]
        assert set(density) == set(export.DENSITIES), name
        assert set(density["work"]) == set(density["view"]), name
        names = [*data["base"], *data["light"], *density["work"]]
        assert all(item.startswith("--t-") for item in names), name


def test_every_rule_stays_inside_the_kit_theme_scope() -> None:
    for name, text in export.render().items():
        theme = name.removeprefix("kit-").removesuffix(".css")
        scope = f'[data-kit-theme="{theme}"]'
        for head, _decls in _rules(text):
            for selector in head.split(","):
                assert scope in selector.strip(), f"{name}: 범위 밖 규칙 {selector.strip()!r}"


def _rgb(value: str, under: tuple[float, float, float]) -> tuple[float, float, float]:
    """`#rrggbb` · `rgba(r,g,b,a)` 를 아래 바탕 위에 겹친 색(0–255)."""
    text = value.strip().lower()
    if text.startswith("#"):
        parts = [float(int(text[i : i + 2], 16)) for i in (1, 3, 5)]
        alpha = 1.0
    else:
        found = [float(item) for item in re.findall(r"[0-9.]+", text)]
        parts, alpha = found[:3], (found[3] if len(found) == 4 else 1.0)
    red, green, blue = (c * alpha + u * (1 - alpha) for c, u in zip(parts, under, strict=True))
    return (red, green, blue)


def _contrast(one: tuple[float, float, float], two: tuple[float, float, float]) -> float:
    def lum(rgb: tuple[float, float, float]) -> float:
        lin = [
            c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
            for c in (item / 255 for item in rgb)
        ]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    high, low = sorted((lum(one), lum(two)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_light_field_bottom_line_meets_three_to_one() -> None:
    """밝음 입력 칸 아래 선은 칸 바탕 · 칸이 놓이는 면마다 3:1 이상(보드 D7-LINES ④).

    면에는 지금 사이드바 조회 조건 패널도 든다 —
    사이드바 바탕 위 주 색 12% 겹침(지금 화면이 값 칸을 놓는 면).
    """
    white = (255.0, 255.0, 255.0)
    for name, data in export.sources().items():
        light = data["light"]
        field = _rgb(light["--t-field"], white)
        line = _rgb(light["--t-field-bottom"], field)
        keys = ("--t-field", "--t-bg", "--t-layer-2", "--t-cond-bg", "--t-dialog-bg")
        surfaces = {key: _rgb(light[key], white) for key in keys}
        nav = _rgb(light["--t-nav-bg"], white)
        red, green, blue = _rgb(light["--t-brand"], white)
        surfaces["--t-nav-bg + --t-brand 12%"] = _rgb(f"rgba({red},{green},{blue},0.12)", nav)
        for surface, under in surfaces.items():
            ratio = _contrast(line, under)
            assert ratio >= 3.0, f"{name} {surface}: {ratio:.2f}"


def test_the_pending_dot_is_the_mark_the_rest_of_the_app_wears() -> None:
    """공용 탭 · 고르기의 적용 전 점은 앱 탭 줄 · 사이드바의 적용 전 표지와 같은 색이다."""
    tokens = json.loads((export.OUT_DIR / "tokens.json").read_text(encoding="utf-8"))["palettes"]
    for name, data in export.sources().items():
        for theme in ("light", "dark"):
            kit = data[theme]["--t-pending-dot"]
            assert kit.lower() == tokens[theme]["PENDING_MARK"].lower(), (name, theme)
    for sheet, selector in (("tabs.css", ".kit-tab-dot"), ("segmented.css", ".kit-seg-dot")):
        css = (FRONTEND_SRC / "ui" / "kit" / sheet).read_text(encoding="utf-8")
        body = css[css.index(f"{selector} {{") :].split("}", 1)[0]
        assert "background: var(--t-pending-dot);" in body, sheet


def test_every_token_the_kit_reads_is_declared() -> None:
    declared: set[str] = set()
    for text in export.render().values():
        for _head, decls in _rules(text):
            declared |= decls
    readers = [
        *(FRONTEND_SRC / "ui" / "kit").rglob("*.css"),
        *(FRONTEND_SRC / "dev").rglob("*.css"),
        SKIN,
    ]
    assert readers, "공용 부품 CSS 가 없다(frontend/src/ui/kit)"
    missing = sorted(
        f"{path.relative_to(PROJECT_ROOT).as_posix()}: {use}"
        for path in readers
        for use in set(_USE.findall(path.read_text(encoding="utf-8")))
        if use not in declared
    )
    assert not missing, "생성물에 없는 바탕 토큰:\n" + "\n".join(missing)


def test_the_document_root_wears_the_kit_theme_and_sources_only_the_specimen() -> None:
    """겉 입힘(규격 ④ 미리 보기) — 범위 표지는 문서 뿌리(index.html) 하나와 견본 화면만 단다."""
    page = (PROJECT_ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    root = re.search(r"<html\b[^>]*>", page)
    assert root is not None and 'data-kit-theme="ix"' in root.group(0)
    wearing = sorted(
        path.relative_to(FRONTEND_SRC).as_posix()
        for path in FRONTEND_SRC.rglob("*")
        if path.suffix in {".ts", ".tsx"}
        and not path.name.endswith((".test.ts", ".test.tsx"))
        and "data-kit-theme" in path.read_text(encoding="utf-8")
    )
    assert wearing, "견본 화면이 범위 표지를 달지 않는다"
    assert all(item.startswith("dev/") for item in wearing), wearing


def test_the_skin_layer_stays_inside_the_root_scope_and_leaves_verdict_colours() -> None:
    """테마 층 규칙은 모두 뿌리 범위 안이다.

    판정 색은 그림(서버가 굽는 색)과 한 벌이라 잇지 않는다.
    """
    css = SKIN.read_text(encoding="utf-8")
    rules = _rules(css)
    assert rules, "테마 층 규칙이 없다"
    for head, _decls in rules:
        for selector in _top_level(head):
            assert ":root[data-kit-theme='ix']" in selector, f"범위 밖 규칙 {selector.strip()!r}"
    bridged = set().union(*(decls for _head, decls in rules))
    assert not {name for name in bridged if name.startswith("--capa-status-")}, bridged
    main = (FRONTEND_SRC / "main.tsx").read_text(encoding="utf-8")
    order = [
        main.index(f"import './{name}'") for name in ("tokens/gen/tokens.css", "styles/skin-ix.css")
    ]
    assert order == sorted(order), "테마 층은 토큰 생성물 뒤에 싣는다"


def _skin_values() -> dict[str, str]:
    """테마 층 뿌리 규칙(`:root[data-kit-theme='ix']` 하나로 된 머리)이 잇는 이름 → 값."""
    body = re.sub(r"/\*[\s\S]*?\*/", "", SKIN.read_text(encoding="utf-8"))
    values: dict[str, str] = {}
    for head, decls in _RULE.findall(body):
        if ":root[data-kit-theme='ix']" not in [part.strip() for part in _top_level(head)]:
            continue
        for name, value in re.findall(r"(--[A-Za-z0-9-]+)\s*:\s*([^;]+);", decls):
            values[name] = value.strip()
    return values


def test_the_skin_layer_leaves_fonts_until_the_font_file_ships() -> None:
    """글꼴 이름은 잇지 않는다.

    iX 글꼴 파일을 싣기 전에 이름만 바꾸면 대체 글꼴로 그려져 글 폭 · 자리가 바뀐다.
    """
    fonts = {"--st-font", "--st-heading-font"}
    bridged = {
        name
        for name in _skin_values()
        if name in fonts or name.startswith("--capa-font-family") or "font-family" in name
    }
    assert not bridged, bridged


def test_the_skin_layer_bridges_the_current_accent_family_opaquely() -> None:
    """지금 주 색(청록) 계열 면 · 선도 iX 로 잇는다 — 한 화면에 두 방향이 섞이지 않게.

    고른 줄 · 새 줄 · 시나리오 머리 · 고른 칸 면은 불투명하게 섞는다
    (붙박이 칸 · 겹친 칸 아래가 비치지 않게).
    """
    values = _skin_values()
    tokens = (FRONTEND_SRC / "tokens" / "gen" / "tokens.css").read_text(encoding="utf-8")
    light = tokens[: tokens.index(':root[data-theme="dark"]')]
    current = dict(re.findall(r"(--capa-[A-Za-z0-9-]+)\s*:\s*([^;]+);", light))
    accent = current["--capa-accent"].strip().lower()
    same_as_accent = {name for name, value in current.items() if value.strip().lower() == accent}
    assert same_as_accent - set(values) == set(), same_as_accent - set(values)
    fills = (
        "--capa-grid-selected-fill",
        "--capa-grid-new-fill",
        "--capa-grid-scenario-head",
        "--capa-segment-checked-background",
    )
    for name in fills:
        assert name in values, name
        assert "transparent" not in values[name], (name, values[name])
    assert values["--capa-grid-error-line"] == "var(--t-danger)"


def test_light_status_tokens_keep_the_current_app_colours() -> None:
    """밝음 판정 색 · 칠한 칸 글은 지금 앱 값(design/tokens.py)이다.

    어둠만 iX 상태색(HOME 차트 보드 home-status 메모).
    """
    from capa_simulation.design.tokens import palette_value

    light = export.sources()["ix"]["light"]
    for step in ("secure", "warning", "shortage"):
        current = palette_value("light", f"STATUS_{step.upper()}")
        assert light[f"--t-status-{step}"].lower() == str(current).lower(), step
        ink = palette_value("light", "TEXT")
        assert light[f"--t-status-{step}-ink"].lower() == str(ink).lower(), step


def test_the_rail_met_dot_reads_its_own_name_light_current_dark_secure() -> None:
    """옆 차례 충족 점은 따로 이름(--t-rail-dot)을 읽는다(보드 MB-JUDGE ② 나).

    밝음은 지금 앱 연회색(BORDER_STRONG), 어둠은 iX 확보 색이다.
    """
    from capa_simulation.design.tokens import palette_value

    rule = re.search(r"span\.capa-rail-dot[^{]*\{([^}]*)\}", SKIN.read_text(encoding="utf-8"))
    assert rule is not None
    assert set(_USE.findall(rule.group(1))) == {"--t-rail-dot"}
    source = export.sources()["ix"]
    current = str(palette_value("light", "BORDER_STRONG")).lower()
    assert source["light"]["--t-rail-dot"].lower() == current
    assert source["dark"]["--t-rail-dot"] == source["dark"]["--t-status-secure"]


def test_the_danger_button_reads_its_own_names_in_both_themes() -> None:
    """위험 단추는 판정 색과 따로 이름(--t-danger · --t-danger-ink)을 읽는다.

    그 이름은 두 테마에 있다.
    """
    css = (FRONTEND_SRC / "ui" / "kit" / "button.css").read_text(encoding="utf-8")
    danger = next(decls for head, decls in _rules(css) if "[data-kind='danger']" in head)
    assert {"--c-btn-bg", "--c-btn-ink"} <= danger
    rule = re.search(r"\[data-kind='danger'\]\s*\{([^}]*)\}", css)
    assert rule is not None
    used = set(_USE.findall(rule.group(1)))
    assert used == {"--t-danger", "--t-danger-ink"}, used
    for name, data in export.sources().items():
        for theme in ("light", "dark"):
            assert {"--t-danger", "--t-danger-ink"} <= set(data[theme]), (name, theme)


def test_the_changed_cell_line_reads_its_own_name_and_meets_three_to_one() -> None:
    """견본 표의 바뀐 칸 테는 판정이 아니라 바뀜 표지다.

    판정 색과 따로 이름(--t-changed-line)을 읽고,
    두 테마의 칸 바탕(바탕 · 줄 바탕 · 편집 칸 · 고른 줄)마다 3:1 이상이다(비글자 선).
    """
    css = (FRONTEND_SRC / "dev" / "kitSpecimen.css").read_text(encoding="utf-8")
    rule = re.search(r"\.kx-td\[data-changed\]\s*\{([^}]*)\}", css)
    assert rule is not None
    assert set(_USE.findall(rule.group(1))) == {"--t-changed-line", "--t-border-w-strong"}
    for name, data in export.sources().items():
        for theme in ("light", "dark"):
            tokens = data[theme]
            base = _rgb(tokens["--t-bg"], (255.0, 255.0, 255.0))
            line = _rgb(tokens["--t-changed-line"], base)
            for surface in ("--t-bg", "--t-row-stripe", "--t-field", "--t-row-selected"):
                ratio = _contrast(line, _rgb(tokens[surface], base))
                assert ratio >= 3.0, f"{name} {theme} {surface}: {ratio:.2f}"


# 보드 MA-NUM · MA-MARGIN 이 테마 층에서 잇는 치수 — 지금 화면 이름 → 바탕 토큰.
# 표지를 걷으면 틀 값 그대로다.
_BOARD_BRIDGES = {
    "--shell-sidebar-width": "var(--t-sidebar-w)",
    "--shell-gutter": "var(--t-sidebar-pad-x)",
    "--shell-main-pad-x": "var(--t-page-pad-x)",
    "--shell-band-pad-x": "var(--t-page-pad-x)",
    "--st-min-element-height": "var(--t-control-h)",
    "--shell-condition-h": "var(--t-control-h)",
    "--capa-control-h-sm": "var(--t-control-h-sm)",
    "--capa-control-h-lg": "var(--t-control-h-lg)",
    "--capa-header-band": "var(--t-header-h)",
    "--capa-block-gap": "var(--t-gap-block)",
    "--capa-box-pad": "var(--t-pad-box)",
    "--capa-box-pad-x": "var(--t-pad-box)",
    "--capa-side-max-share": "var(--t-side-max-share)",
    "--capa-side-pad": "var(--t-side-pad)",
    "--capa-split-right-max": "var(--t-side-max-share)",
    "--capa-split-right-cap": "var(--t-side-max-w)",
    "--capa-dialog-w-small": "var(--t-dialog-w-sm)",
    "--capa-dialog-w-medium": "var(--t-dialog-w-md)",
    "--capa-dialog-w-large": "var(--t-dialog-w-lg)",
    "--capa-dialog-w-form": "var(--t-dialog-w-sm)",
}
# 같은 보드 답의 수치 — 원천 바탕(base).
_BOARD_BASE = {
    "--t-sidebar-w": "272px",
    "--t-sidebar-pad-x": "14px",
    "--t-page-pad-x": "12px",
    "--t-control-h": "32px",
    "--t-control-h-sm": "24px",
    "--t-control-h-lg": "40px",
    "--t-header-h": "48px",
    **{f"--t-sp-{step}": f"{px}px" for step, px in enumerate((2, 4, 8, 12, 16, 24, 32, 48), 1)},
    "--t-side-max-share": "0.5",
    "--t-side-max-w": "760px",
    "--t-side-pad": "8px 12px 16px",
    "--t-dialog-w-sm": "480px",
    "--t-dialog-w-md": "720px",
    "--t-dialog-w-lg": "1120px",
    "--t-dialog-w-full": "95vw",
    "--t-dialog-pad": "14px",
}
# 밀도마다 — 덩이 사이 촘촘 8 · 덜 12, 상자 안 12 · 16.
# 단추 높이 · 팝업 안쪽(사용자 값 14)은 두 밀도 같은 값.
_BOARD_DENSITY = {
    "work": {"--t-gap-block": "8px", "--t-pad-box": "12px"},
    "view": {"--t-gap-block": "12px", "--t-pad-box": "16px"},
}
_BOARD_BOTH_DENSITIES = {
    "--t-control-h": "32px",
    "--t-control-h-sm": "24px",
    "--t-control-h-lg": "40px",
    "--t-dialog-pad": "14px",
}


def test_the_skin_layer_bridges_the_board_dimensions_to_the_kit_source() -> None:
    """보드 MA-NUM · MA-MARGIN 치수 — 테마 층 잇기와 원천 수치가 답 그대로다.

    잇기 한 줄을 지우거나 원천 값을 바꾸면 빨강이다(새 화면 수치가 답과 어긋남).
    """
    values = _skin_values()
    bridged = {name: values.get(name) for name in _BOARD_BRIDGES}
    assert bridged == _BOARD_BRIDGES
    source = export.sources()["ix"]
    assert {name: source["base"].get(name) for name in _BOARD_BASE} == _BOARD_BASE
    for step, expected in _BOARD_DENSITY.items():
        density = source["density"][step]
        want = {**expected, **_BOARD_BOTH_DENSITIES}
        assert {name: density.get(name) for name in want} == want, step


def test_density_marked_boxes_reread_the_density_names() -> None:
    """밀도 표지를 단 칸(화면 칸 · 팝업)은 밀도를 읽는 이름을 제 칸에서 다시 푼다.

    뿌리에서 풀린 값(촘촘)이 보는 화면 칸에 물려 내려오지 않게. 문서 뿌리는 촘촘 표지를 단다.
    """
    body = re.sub(r"/\*[\s\S]*?\*/", "", SKIN.read_text(encoding="utf-8"))
    marked = [":where(:root[data-kit-theme='ix']) [data-density]"]
    reread = {
        name: value.strip()
        for head, decls in _RULE.findall(body)
        if [part.strip() for part in _top_level(head)] == marked
        for name, value in re.findall(r"(--[A-Za-z0-9-]+)\s*:\s*([^;]+);", decls)
    }
    assert reread == {
        "--capa-block-gap": "var(--t-gap-block)",
        "--capa-box-pad": "var(--t-pad-box)",
        "--capa-box-pad-x": "var(--t-pad-box)",
    }
    page = (PROJECT_ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    root = re.search(r"<html\b[^>]*>", page)
    assert root is not None and 'data-density="work"' in root.group(0)
