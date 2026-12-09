# Purpose: 새 서버 껍데기 목록(사이드바 메뉴 · 화면 선언)을 생성 JSON 과 요청 등급으로 짓는다.

"""껍데기 목록(`GET /api/v1/shell/manifest`).

원천은 생성물 `api/gen/shell_manifest.json`(`scripts/export_shell_manifest.py` 가 `navigation` 선언
· `app.py` 라벨에서 뽑음)이다 — 이 모듈은 Streamlit 을 들이지 않는다. 요청마다 다른 것은 등급
둘뿐이다.

- **구현 중 화면 숨김**(`PageSpec.unfinished`) — 운영 서버의 개발자가 아니면 사이드바에서
  뺀다(머리가 그런 그룹은 상자째). 주소로는 들어온다(지금
  `navigation.build_navigation_pages(hide_unfinished=)`).
- **Admin Area 잠금** — `admin.area` 를 못 하면 Support 상자에서
  뺀다(`sso_identity.admin_area_locked`).
- **따라하기 가이드 주소**(`howto_href`) — 화면마다 사내판(`static/guides/local`, git 무시 —
  사내가 복사) → 합성 예시판(`static/guides/howto`) 차례로 처음 있는 파일(지금
  `page_guide.find_howto_guide`). 요청마다 파일을 보므로 사내판을 복사한 뒤 서버를 다시
  띄우지 않아도 다음 목록부터 그것을 연다. 차례 · 창 이름 · 폭은 생성물 `howto` 칸(지금
  `page_guide` 상수).

메뉴 덩이(`shell/menu`)는 지금 사이드바 링크 차례 그대로 [이름표, 주소] 쌍이다 — HOME(주소 빈 글) →
그룹(하위가 있으면 머리 줄 이름표 「현황 요약」) → Support(Admin Area · VOC).
"""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path
from typing import Any, Final

from capa_simulation import settings
from capa_simulation.auth import request_context

MANIFEST_FILE: Final = Path(__file__).resolve().parent / "gen" / "shell_manifest.json"
# 따라하기 가이드가 사는 곳 — 새 서버가 `/app/static/…` 으로 내주는 저장소 `static/`
# (`host.STATIC_DIR`).
STATIC_DIR: Final = settings.PROJECT_ROOT / "static"
# 가이드 이름은 파일 이름이 된다 — 경로 글자를 받지 않는다(지금 `page_guide._HOWTO_NAME` 과 같음).
_HOWTO_NAME: Final = re.compile(r"[a-z][a-z0-9_]*")


@cache
def declarations() -> dict[str, Any]:
    """생성 JSON 한 벌(프로세스에 한 번 읽음)."""
    loaded: dict[str, Any] = json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))
    return loaded


def howto_href(name: str | None, *, static_dir: Path | None = None) -> str | None:
    """따라하기 가이드 `name` 의 사내판 → 예시판 차례로 처음 있는 파일 주소(없으면 None — md
    대화상자). 지금 `page_guide.find_howto_guide` 와 같은 차례 · 같은 상대 자리다. 폴더는 부를 때
    읽는다(요청마다 파일 둘을 볼 뿐이라 캐시하지 않음)."""
    if not name or not _HOWTO_NAME.fullmatch(name):
        return None
    root = STATIC_DIR if static_dir is None else static_dir
    rules = declarations()["howto"]
    for folder in rules["folders"]:
        relative = f"{folder}/{name}.html"
        if (root / relative).is_file():
            return str(rules["prefix"]) + relative
    return None


def screens_by_id() -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in declarations()["screens"]}


def manifest() -> dict[str, Any]:
    """이 요청의 등급으로 고른 껍데기 목록 — 사이드바 그룹 · Support · 화면 선언 · 탭 상한."""
    base = declarations()
    by_id = screens_by_id()
    hide_unfinished = not request_context.screen_allowed("screen.unfinished")
    admin_locked = not request_context.screen_allowed("admin.area")
    groups: list[dict[str, Any]] = []
    for group in base["groups"]:
        main = by_id[group["main"]]
        if hide_unfinished and main["unfinished"]:
            continue
        subpages = [
            name
            for name in group["subpages"]
            if not (hide_unfinished and by_id[name]["unfinished"])
        ]
        groups.append({"slug": group["slug"], "main": group["main"], "subpages": subpages})
    support = base["support"]
    support_pages = ([] if admin_locked else [support["admin_area"]]) + list(support["pages"])
    # 따라하기 가이드는 요청마다 파일을 본다(사내판을 복사한 뒤 다시 띄우지 않아도).
    screens = [{**item, "howto_href": howto_href(item.get("howto"))} for item in base["screens"]]
    if admin_locked:
        # 잠긴 Admin Area 는 Guide 도 없다(지금 화면은 잠금 안내 뒤 멈춘다 — 창구도 403).
        screens = [
            {**item, "has_guide": False, "howto_href": None}
            if item["id"] == support["admin_area"]
            else item
            for item in screens
        ]
    return {
        "home": base["home"],
        "groups": groups,
        "group_main_label": base["group_main_label"],
        "support": {"label": support["label"], "icon": support["icon"], "pages": support_pages},
        "conditions_section": base["conditions_section"],
        "max_tabs": base["max_tabs"],
        "howto": {"window": base["howto"]["window"], "width": base["howto"]["width"]},
        # 알림창 규칙(단계 시간 · 칸 수 · 같은 알림 반복 창 · 시선 끌기 값) — 화면이 이 값으로 칸을
        # 세우고 걷는다.
        "popups": base["popups"],
        "texts": base["texts"],
        "screens": screens,
        "hide_unfinished": hide_unfinished,
        "admin_locked": admin_locked,
    }


def menu_items(listed: dict[str, Any]) -> list[list[str]]:
    """사이드바 링크 [이름표, 주소] — 지금 앱 `st.page_link` 차례와 같다(HOME 주소는 빈 글)."""
    by_id = screens_by_id()

    def href(name: str) -> str:
        item = by_id[name]
        return "" if item["default"] else str(item["href"])

    items = [[by_id[listed["home"]]["title"], href(listed["home"])]]
    for group in listed["groups"]:
        if group["subpages"]:
            items.append([listed["group_main_label"], href(group["main"])])
            items.extend([by_id[name]["title"], href(name)] for name in group["subpages"])
        else:
            items.append([by_id[group["main"]]["title"], href(group["main"])])
    items.extend([by_id[name]["title"], href(name)] for name in listed["support"]["pages"])
    return items
