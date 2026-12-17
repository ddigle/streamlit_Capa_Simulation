# Purpose: 화면 선언과 app.py 사이드바 라벨을 새 서버가 읽는 껍데기 목록 JSON 으로 뽑는다.

"""껍데기 목록 생성기(새 서버 `/api/v1/shell/manifest` 의 원천).

새 서버는 Streamlit 을 들이는 `navigation`(화면 선언)과 진입 파일 `app.py`(사이드바 라벨 · 배치)를
import 하지 못한다. 그래서 그 선언을 이 스크립트가 JSON 으로 뽑아 `src/capa_simulation/api/gen/
shell_manifest.json` 에 둔다(생성물 — 손대지 않음). 선언이 바뀌면 `--check` 와
`tests/test_web_shell.py` 가 빨강이다 — 다시 돌려 함께 커밋한다.

    PYTHONPATH=src python scripts/export_shell_manifest.py          # 다시 쓴다
    PYTHONPATH=src python scripts/export_shell_manifest.py --check  # 낡았으면 1

`app.py` 에서 읽는 것(대본이라 import 하지 않고 글로 읽는다): 하위가 있는 그룹 머리 줄 라벨
`GROUP_MAIN_LABEL`(「현황 요약」) · Support 상자 이름과 아이콘.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from capa_simulation import alerts, navigation  # noqa: E402
from capa_simulation.api import shell_texts  # noqa: E402
from capa_simulation.components import (  # noqa: E402
    alert_center,
    change_summary,
    missing_page,
    page_guide,
    page_tabs,
    process_field,
)
from capa_simulation.page_tabs_state import MAX_TABS, tab_label  # noqa: E402

OUT_FILE = PROJECT_ROOT / "src" / "capa_simulation" / "api" / "gen" / "shell_manifest.json"
APP_FILE = PROJECT_ROOT / "app.py"
GUIDES_DIR = PROJECT_ROOT / "src" / "capa_simulation" / "guides"
GENERATOR = "scripts/export_shell_manifest.py"
# 새 화면이 그리는 껍데기 글 — 지금 탭 줄(`page_tabs.TEXT`) · 알림 칸(`alert_center.TEXT`) 글 표에서
# 쓰는 열쇠만 고른다(결정 4 — 글은 파이썬이 주인).
TAB_TEXT_KEYS = ("nav", "close", "pin", "limit", "moved", "wip", "dirty", "leave")
ALARM_TEXT_KEYS = (
    "alarm",
    "alarm_title",
    "alarm_aria",
    "panel",
    "summary",
    "read_all",
    "close",
    # Alarm 판 거르기 줄(단계 조각 · 화면 고르기 · 닫힌 것 숨김).
    "all",
    "all_pages",
    "level_filter",
    "page_filter",
    "hide_resolved",
    "empty",
    "none",
    "open",
    "resolved",
    # 닫힌 상태 줄의 까닭(지금 패널 — 범위 바뀜 · 내용 바뀜, 나머지는 「해소」).
    "scope_moved",
    "content_moved",
    "table_open",
    "table_rows",
    "table_rows_clipped",
    "table_csv",
    "go",
    # 줄 「로그」 펼침 · 복사(지금 logPairs · copyLog).
    "log",
    "kind_event",
    "kind_state",
    "log_code",
    "log_first",
    "log_last",
    "log_times",
    "log_page",
    "log_cause",
    "log_scope",
    "log_resolved",
    "log_scope_moved",
    "log_content_moved",
    "log_detail",
    "log_full",
    "log_table",
    "log_table_value",
    "log_table_value_clipped",
    "log_copy",
    "log_copy_title",
    "log_copied",
    "log_copy_manual",
    "resolved_gone",
    "not_yet",
    "cause_new",
    "cause_change",
    "cause_event",
    # 「정본 아님」 표지(누르면 Alarm 판이 그 코드 줄).
    "canon",
    "canon_title",
    # 머리 변경 칩 · 판(`change_summary`) · 공용 공정 칩 · 판(`process_field`).
    "changes",
    "changes_word",
    "changes_title",
    "changes_aria",
    "changes_sum",
    "process_word",
    "process_rest",
    "process_absent",
    "process_names",
    "process_from",
    "process_off",
    "process_aria",
    "process_panel",
    "process_absent_row",
    "process_pick",
    "process_clear",
)
_ICON = re.compile(r"^:material/([a-z0-9_]+):$")
_SUPPORT = re.compile(
    r'sidebar_expander\(\s*"(?P<label>[^"]+)",\s*key=ADMIN_BOX_KEY,\s*icon="(?P<icon>[^"]+)"'
)


def wip_title(spec: navigation.PageSpec) -> str:
    """구현 중 화면 탭의 「구현중」 표지 풍선 — 샘플을 끈 쪽 글(`page_tabs.WIP_TITLE` ·
    `WIP_SOURCE`)."""
    if not spec.implementing:
        return ""
    if spec.pending_source is None:
        return page_tabs.WIP_TITLE
    return page_tabs.WIP_TITLE + page_tabs.WIP_SOURCE.format(source=spec.pending_source)


def icon_name(icon: str | None) -> str | None:
    """`:material/rule:` → `rule`. 이모지 등 그 밖의 꼴은 그대로."""
    if not icon:
        return None
    matched = _ICON.match(icon)
    return matched.group(1) if matched else icon


def app_constants() -> dict[str, str]:
    """`app.py` 의 그룹 머리 라벨 · Support 상자 이름과 아이콘(글로 읽음)."""
    text = APP_FILE.read_text(encoding="utf-8")
    tree = ast.parse(text)
    found: dict[str, str] = {}
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == "GROUP_MAIN_LABEL"
            and isinstance(node.value, ast.Constant)
        ):
            found["group_main_label"] = str(node.value.value)
    support = _SUPPORT.search(text)
    if support is None or "group_main_label" not in found:
        raise SystemExit(
            "app.py 에서 GROUP_MAIN_LABEL · Support 상자를 찾지 못했다 — 생성기를 고친다."
        )
    found["support_label"] = support.group("label")
    found["support_icon"] = icon_name(support.group("icon")) or ""
    return found


def tab_texts() -> dict[str, str]:
    """탭 줄 글 — 지금 탭 줄 글 표에서 고른 열쇠에 React 전용 새 글 표(`api.shell_texts.TAB_TEXT`
    — 닫을 후보 · 탭 메뉴)를 합친다. 새 열쇠가 지금 글 열쇠와 겹치면 멈춘다(지금 글을 덮지
    않는다)."""
    picked = {key: page_tabs.TEXT[key] for key in TAB_TEXT_KEYS}
    clash = sorted(set(picked) & set(shell_texts.TAB_TEXT))
    if clash:
        raise SystemExit(f"React 탭 줄 새 글 열쇠가 지금 글과 겹친다 — {clash}")
    return {**picked, **shell_texts.TAB_TEXT}


def alarm_texts() -> dict[str, str]:
    """알림 칸 글 — 지금 알림 칸 글 표에서 고른 열쇠에 React 전용 새 글 표
    (`api.shell_texts.ALARM_TEXT` — Alarm 판 공정 고르기)를 합친다. 새 열쇠가 지금 글 열쇠와
    겹치면 멈춘다(지금 글을 덮지 않는다)."""
    picked = {key: alert_center.TEXT[key] for key in ALARM_TEXT_KEYS}
    clash = sorted(set(picked) & set(shell_texts.ALARM_TEXT))
    if clash:
        raise SystemExit(f"React 알림 칸 새 글 열쇠가 지금 글과 겹친다 — {clash}")
    return {**picked, **shell_texts.ALARM_TEXT}


def screen_id(spec: navigation.PageSpec) -> str:
    return Path(spec.path).stem


def _tabs(spec: navigation.PageSpec) -> dict[str, Any] | None:
    tabs = spec.condition_tabs
    if tabs is None:
        return None
    return {
        "key": tabs.key,
        "first": tabs.first,
        "labels": sorted(tabs.labels),
        "card_labels": None if tabs.card_labels is None else sorted(tabs.card_labels),
        "period_labels": sorted(tabs.period_labels),
        "tabs": list(tabs.tabs),
        "sub": (
            None
            if tabs.sub is None
            else {
                "parent": tabs.sub.parent,
                "key": tabs.sub.key,
                "first": tabs.sub.first,
                "tabs": list(tabs.sub.tabs),
            }
        ),
    }


def has_guide(spec: navigation.PageSpec) -> bool:
    """머리 툴바 Guide 가 서나 — 지금 화면은 `render_page_guide` 를 부르는 화면에만 세우고(가이드가
    없는 화면은 감춘다 — `page_guide` 머리말), 그 원문은 `guides/<화면 id>.md` 다."""
    page = PROJECT_ROOT / spec.path
    calls = page.is_file() and "render_page_guide(" in page.read_text(encoding="utf-8")
    return bool(calls and (GUIDES_DIR / f"{screen_id(spec)}.md").is_file())


def howto_name(spec: navigation.PageSpec) -> str | None:
    """따라하기 가이드 이름 — 지금 화면이 `render_page_guide(…, howto="…")` 로 단 것(없으면 None).
    어느 판(사내판 → 예시판)을 여는지는 서버가 요청 때 파일을 보고 고른다(`shell_manifest`)."""
    page = PROJECT_ROOT / spec.path
    if not has_guide(spec):
        return None
    for node in ast.walk(ast.parse(page.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "render_page_guide":
            for keyword in node.keywords:
                value = keyword.value
                if (
                    keyword.arg == "howto"
                    and isinstance(value, ast.Constant)
                    and isinstance(value.value, str)
                ):
                    return value.value
    return None


def screen(spec: navigation.PageSpec) -> dict[str, Any]:
    return {
        "id": screen_id(spec),
        "href": spec.href,
        "path": "/" if spec.default else f"/{spec.href}",
        "title": spec.title,
        # 탭 이름 — 사이드바 이름에서 「 (구현중)」 만 뗀 글(`page_tabs_state.tab_label`).
        "tab_label": tab_label(spec),
        "has_guide": has_guide(spec),
        # 따라하기 가이드(옆 창) 이름 — 있으면 Guide 가 대화상자 대신 옆 창을 연다(지금 page_guide).
        "howto": howto_name(spec),
        "icon": icon_name(spec.icon),
        "default": spec.default,
        "reads_scenario": spec.reads_scenario,
        "reads_period": spec.reads_period,
        "has_condition_cards": spec.has_condition_cards,
        # 공통 줄이 없어도 조회 조건 구역에 화면 칸(SidebarPageCondition)을 세우는 화면.
        "has_page_conditions": spec.has_page_conditions,
        "condition_tabs": _tabs(spec),
        "equipment_scenario": spec.equipment_scenario,
        "equipment_scenario_tabs": (
            None if spec.equipment_scenario_tabs is None else sorted(spec.equipment_scenario_tabs)
        ),
        "implementing": spec.implementing,
        "unfinished": spec.unfinished,
        "pending_source": spec.pending_source,
        "in_progress": spec.in_progress,
        # 「구현중」 표지 풍선(`page_tabs.wip_title` — 새 앱은 「샘플 데이터」 를 끈 모습이라 샘플
        # 꼬리 없음, D7).
        "wip_title": wip_title(spec),
    }


# 새 화면 상자를 세울지 서버가 볼 판정 이름(상자 slug → 판정) — 서버 `shell_manifest` 가 이
# 이름을 안다.
REACT_GROUP_GATES: dict[str, str] = {"production_support": "improve"}


def react_group(group: navigation.ReactGroupSpec) -> dict[str, Any]:
    return {
        "slug": group.slug,
        "title": group.title,
        "icon": icon_name(group.icon),
        "after": group.after,
        "pages": [screen_id(spec) for spec in group.pages],
        "gate": REACT_GROUP_GATES.get(group.slug),
    }


def build() -> dict[str, Any]:
    constants = app_constants()
    return {
        "generator": GENERATOR,
        # 새 화면 전용 화면(`REACT_SPECS`)도 싣는다 — 서버 화면 표 · 탭 · 「구현 중」 판정이 그
        # 화면을 안다.
        # Guide 는 화면 파일이 `app_pages` 밖이라 여기서는 늘 거짓이고, 서버가 요청 때 원문을 본다.
        "screens": [screen(spec) for spec in (*navigation.ALL_SPECS, *navigation.REACT_SPECS)],
        "home": screen_id(navigation.HOME),
        "groups": [
            {
                "slug": group.slug,
                "main": screen_id(group.main),
                "subpages": [screen_id(spec) for spec in group.subpages],
            }
            for group in navigation.SIDEBAR_GROUPS
        ],
        # 새 화면에만 있는 머리 없는 상자 — `after` 상자 뒤에 선다(서버가 요청에 보이는 상자로
        # 푼다).
        "react_groups": [react_group(group) for group in navigation.REACT_GROUPS],
        "group_main_label": constants["group_main_label"],
        "internal_modules": screen_id(navigation.INTERNAL_MODULES),
        "support": {
            "label": constants["support_label"],
            "icon": constants["support_icon"],
            "admin_area": screen_id(navigation.ADMIN_AREA),
            "pages": [screen_id(spec) for spec in navigation.ADMIN_BOX_PAGES],
        },
        "conditions_section": {
            "title": navigation.CONDITIONS_SECTION.title,
            "hint": navigation.CONDITIONS_SECTION.hint,
        },
        "max_tabs": MAX_TABS,
        # 따라하기 가이드 옆 창(지금 `page_guide` — 고르는 차례 사내판 → 예시판 · 창 이름 ·
        # 폭). 주소는 서버가 요청 때 이 차례로 처음 있는 파일을 고른다(`howto_href`).
        "howto": {
            "folders": [folder for _kind, folder in page_guide.HOWTO_FOLDERS],
            "prefix": "/" + page_guide.STATIC_URL_PREFIX,
            "window": page_guide.GUIDE_WINDOW_NAME,
            "width": page_guide.GUIDE_WINDOW_WIDTH,
        },
        # 알림창(지금 alert_center — 단계마다 떠 있는 시간 · 한꺼번에 서는 칸 수 · 같은 알림의 반복
        # 창 · 반복 때 시선 끌기 값 — 알림 칸 data `limits` 와 같은 원천).
        "popups": {
            "ms": {level: alerts.POPUP_SECONDS[level] * 1000 for level in alerts.LEVELS},
            "limit": alerts.POPUP_LIMIT,
            "repeat_ms": alerts.REPEAT_WINDOW_SECONDS * 1000,
            "attention": alerts.attention_payload(),
        },
        "texts": {
            "tabs": tab_texts(),
            "alarm": alarm_texts(),
            "levels": dict(alerts.LEVEL_LABELS),
            # 변경 칩 판 묶음(차례 · 머리 글 — `change_summary.GROUPS`).
            "change_groups": [[group, label] for group, label in change_summary.GROUPS],
            # 화면 탭 깔때기 표지 풍선(`process_field.tab_title` 의 글 — 조사는 화면이 끝소리로
            # 고른다).
            "process_tab": {
                "title": process_field.TAB_TITLE,
                "from": process_field.FROM_TEXT,
                "absent": process_field.ABSENT_LINE,
            },
            # 없는 화면 주소로 들어와 HOME 을 연 때의 사건 알림(`missing_page` — `{path}` 는 화면이
            # 채움).
            # 탭 상한 사건 알림(지금 탭 줄 `flash('limit')` — 코드 · 단계는 등록부, 짧은 글 길이는
            # `alerts.SHORT_LIMIT`, 화면 칸은 지금 탭).
            "tab_limit": {
                "code": page_tabs.ALERT_CODES["limit"],
                "level": alerts.spec(page_tabs.ALERT_CODES["limit"]).level,
                "short_limit": alerts.SHORT_LIMIT,
            },
            "missing": {
                "code": missing_page.MISSING_CODE,
                "level": alerts.spec(missing_page.MISSING_CODE).level,
                "short": missing_page.missing_text("{path}")[0],
                "full": missing_page.missing_text("{path}")[1],
            },
        },
    }


def render() -> str:
    return json.dumps(build(), ensure_ascii=False, indent=1, sort_keys=False) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="껍데기 목록 JSON 을 뽑는다.")
    parser.add_argument("--check", action="store_true", help="낡았으면 종료 코드 1")
    args = parser.parse_args(argv)
    text = render()
    if args.check:
        current = OUT_FILE.read_text(encoding="utf-8") if OUT_FILE.is_file() else ""
        if current != text:
            print(f"껍데기 목록이 낡았다 — 다시 짓고 커밋한다(`{GENERATOR}`).", file=sys.stderr)
            return 1
        print("껍데기 목록 맞음")
        return 0
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(text, encoding="utf-8")
    print(f"썼다 — {OUT_FILE.relative_to(PROJECT_ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
