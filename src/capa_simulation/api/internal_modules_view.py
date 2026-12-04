# Purpose: 새 서버 모듈 창구 — 색인 화면 · 사이드바 모듈 상자 · Admin 모듈 상태를 찾기 결과로 낸다.

"""모듈(모델 2) 창구 셋.

- `GET /views/internal-modules` — 모듈 색인(지금 `app_pages/internal_modules.py`): 켜진 모듈마다
  이름 · 성숙도 · 담당 · 설명 · 화면 링크, 꺼짐 · 실패 수와 그 풍선. DB 를 열지 않는다.
- `GET /shell/modules` — 사이드바 「모듈」 상자(지금 `navigation.build_navigation_pages` 의 모듈
  그룹): 켜진 모듈이 있을 때만 상자 하나(머리 「현황 요약」 = 색인 + 모듈 화면들). 구현 중 화면 숨김
  판정 밖이다(지금과 같다 — 모듈 화면은 운영에서 쓰며 키우는 화면).
- `GET /admin/modules`(J21) — Admin Area 「모듈 상태」 팝오버(지금 `components/module_status.py`)의
  단추 글 · 표 · 환경변수 줄 · 복사 글 · MO-01. Admin Area 와 같은 벽(`admin.area`)이다.

지문 덩이(`scripts/fp_registry.json`)는 응답 `blocks` 에 싣는다 — 색인 본문 · 사이드바 상자
링크(`internal_modules/menu.box`) · Admin 팝오버 표 · 캡션(`admin_area/modules.*`). 머리 `meta`
에는 공통 머리(업무 오늘 · 연 DB)에 이 서버가 읽은 모듈 판의 정체(`modules` — `root_identity`)를
더한다 — 지문 도구가 두 판(지금 앱 · 새 서버)이 같은 모듈 판을 봤나 머리에서 견준다(모듈 켬
회차).

모듈 화면 자체는 새 앱 안 창(R1)이 그린다 — 새 서버가 `/m` 아래 붙인 Streamlit
손님(`capa_simulation.module_window`)을 새 화면이 창으로 띄운다. 이 창구들은 목록과 창 뿌리만
낸다. 찾기 결과는 지금 앱과 같은 함수(`navigation.module_scan` · `module_page_specs`)이고 같은
프로세스 캐시를 쓴다(손님도 같은 프로세스라 같은 캐시를 읽는다).
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

VIEW: Final = "internal_modules"
TITLE: Final = "모듈"
EMPTY_TEXT: Final = "켜진 모듈이 없습니다."
# 지금 화면 파일 상수 그대로(시험이 원문과 맞댄다).
OFF_FAILED_HELP: Final = (
    "꺼지거나 실패한 모듈의 까닭은 개발자가 Admin Area 「모듈 상태」 에서 봅니다."
)


# (찾기 결과 객체, 정체) — 찾기 결과는 프로세스 캐시라(`module_registry.discovered`) 같은 객체면
# 같은 판이다. 결과 객체가 바뀔 때(환경변수 · 캐시 비움)만 다시 읽는다 — 「module.json ·
# 환경변수를 바꾼 것은 앱을 다시 띄운 뒤 보입니다」 와 같은 주기.
_IDENTITY: list[tuple[Any, str | None]] = []


def root_identity() -> str | None:
    """이 프로세스가 읽는 모듈 판의 정체 — 모듈 뿌리 아래 파일(상대 경로 · 바이트, `__pycache__`
    뺌)과 끄는 환경변수 글의 요약값(「파일 수:sha256 앞 16자」). 뿌리가 없으면(`off` · 자리 없음)
    None. 값 · 모듈 id 는 싣지 않는다 — 지문 머리(`modules`)가 두 판이 같은 판을 봤나만 견준다.
    지금 앱 쪽 지문 뜨기(`tests/test_fp_screen_capture.py`)도 이 함수를 부른다."""
    from capa_simulation import module_registry
    from capa_simulation.navigation import module_scan

    scan = module_scan()
    if _IDENTITY and _IDENTITY[0][0] is scan:
        return _IDENTITY[0][1]
    identity = _identity_of(
        module_registry.modules_root(), os.environ.get(module_registry.DISABLED_ENV_VAR, "")
    )
    _IDENTITY[:] = [(scan, identity)]
    return identity


def _identity_of(root: Path | None, disabled: str) -> str | None:
    if root is None or not root.exists():
        return None
    digest = hashlib.sha256()
    count = 0
    try:
        count = _digest_root(root, digest)
    except OSError as error:
        # 읽지 못한 뿌리(뿌리 오류 판) — 그 까닭 종류로만 가른다.
        digest.update(f"<unreadable {type(error).__name__}>".encode())
    digest.update(b"\0disabled\0" + disabled.strip().encode("utf-8"))
    return f"{count}:{digest.hexdigest()[:16]}"


def _digest_root(root: Path, digest: Any) -> int:
    count = 0
    if root.is_dir():
        files = sorted(
            path
            for path in root.rglob("*")
            if path.is_file() and "__pycache__" not in path.relative_to(root).parts
        )
        for path in files:
            digest.update(path.relative_to(root).as_posix().encode("utf-8") + b"\0")
            digest.update(path.read_bytes() + b"\0")
            count += 1
    else:
        # 뿌리가 파일이다(뿌리 오류 MO-01 판) — 그 바이트로.
        digest.update(b"<file>\0" + root.read_bytes())
    return count


def module_meta() -> dict[str, Any]:
    """모듈 창구 셋의 머리 — 공통 머리(업무 오늘 · 연 DB) + 모듈 판 정체(`modules`)."""
    from capa_simulation.api.app import served_meta

    return {**served_meta(), "modules": root_identity()}


def _icon(raw: str | None) -> str | None:
    if not raw:
        return None
    text = raw.strip()
    if text.startswith(":material/") and text.endswith(":"):
        return text[len(":material/") : -1]
    return text


def module_pages() -> list[dict[str, Any]]:
    """켜진 모듈 화면 — (모듈 id, 주소, 이름, 탭 이름, 아이콘, 탭 「구현중」 표지 풍선). 지금
    `module_page_specs` · `page_tabs_state.tab_label` · `page_tabs.wip_title` 그대로."""
    from capa_simulation.components.page_tabs import wip_title
    from capa_simulation.navigation import module_page_specs
    from capa_simulation.page_tabs_state import tab_label

    return [
        {
            "module": spec.module or "",
            "href": spec.href,
            "title": spec.title,
            # 탭 이름 — 사이드바 이름에서 「 (구현중)」 만 뗀 글(구현 중은 탭 곁 표지가 말한다).
            "tab_label": tab_label(spec),
            "icon": _icon(spec.icon),
            "implementing": spec.implementing,
            "wip_title": wip_title(spec),
        }
        for spec in module_page_specs()
    ]


def payload() -> dict[str, Any]:
    """모듈 색인 화면 값 — 모듈 상자 · 꺼짐 · 실패 수 · 지문 덩이."""
    from capa_simulation.module_registry import MATURITY_LABELS
    from capa_simulation.navigation import module_scan

    scan = module_scan()
    pages = module_pages()
    modules = []
    texts: list[str] = []
    for record in scan.active:
        manifest = record.manifest
        if manifest is None:
            continue
        # 지금 화면은 「**이름** · 성숙도 · 담당 사람」 한 줄이다 — 이름만 굵게 그리게 꼬리를 따로
        # 싣는다.
        tail = f" · {MATURITY_LABELS[manifest.maturity]} · 담당 {manifest.owner}"
        line = f"{manifest.name}{tail}"
        own = [page for page in pages if page["module"] == manifest.id]
        modules.append(
            {
                "id": manifest.id,
                "line": line,
                "tail": tail,
                "name": manifest.name,
                "maturity": MATURITY_LABELS[manifest.maturity],
                "owner": manifest.owner,
                "description": manifest.description or None,
                "pages": own,
            }
        )
        texts.append(line)
        if manifest.description:
            texts.append(manifest.description)
        texts.extend(page["title"] for page in own)
    off = sum(1 for record in scan.records if record.state == "off")
    failed = sum(1 for record in scan.records if record.state == "failed")
    counts = None
    if off or failed:
        counts = {"text": f"꺼짐 {off} · 실패 {failed}", "help": OFF_FAILED_HELP}
    if not scan.active:
        texts.insert(0, EMPTY_TEXT)
    if counts is not None:
        texts += [counts["text"], counts["help"]]
    return {
        "title": TITLE,
        "modules": modules,
        "empty": EMPTY_TEXT if not scan.active else None,
        "counts": counts,
        "blocks": {f"{VIEW}/title": {"items": [TITLE]}, f"{VIEW}/body": {"items": texts}},
    }


def off_texts() -> dict[str, dict[str, str]]:
    """꺼지거나 실패한 모듈 id → 그 모듈 화면 주소로 들어왔을 때의 사건 알림 글(FL-02). 지금
    `missing_page.missing_text` 를 그대로 부르고, 전문의 연 주소 자리만 `{path}` 로 비워 둔다(새
    화면이 연 주소로 채운다 — 바깥 틀 `texts.missing` 과 같은 꼴)."""
    from capa_simulation.components.missing_page import missing_text
    from capa_simulation.navigation import module_scan

    texts: dict[str, dict[str, str]] = {}
    for record in module_scan().records:
        manifest = record.manifest
        if manifest is None or record.state == "on":
            continue
        address = f"mod-{manifest.id}-{_PATH_HOLE}"
        short, full = missing_text(address)
        texts[manifest.id] = {"short": short, "full": full.replace(address, "{path}")}
    return texts


# 꺼진 모듈 알림 전문의 주소 자리 — 모듈 주소 낱말 꼴 밖의 글자라 진짜 주소와 섞이지 않는다.
_PATH_HOLE: Final = "__path__"


def shell_box() -> dict[str, Any]:
    """사이드바 「모듈」 상자(켜진 모듈이 없으면 None — 상자 없음, 색인은 주소로만) · 모듈 창 뿌리 ·
    꺼진 모듈 주소 알림 글."""
    from capa_simulation.api import shell_manifest
    from capa_simulation.module_window import PREFIX
    from capa_simulation.navigation import MODULE_GROUP_SLUG

    pages = module_pages()
    window = {"base": PREFIX}
    if not pages:
        return {"box": None, "window": window, "off": off_texts(), "blocks": {}}
    index = shell_manifest.screens_by_id()[VIEW]
    label = shell_manifest.declarations()["group_main_label"]
    return {
        # 모듈 화면 창(R1 — 새 앱 안 창): 새 화면이 `<base>/<주소>?embed=true` 를 모듈마다 창
        # 하나로 띄운다.
        "window": window,
        "off": off_texts(),
        "box": {
            "slug": MODULE_GROUP_SLUG,
            "main": VIEW,
            "title": index["title"],
            "icon": index["icon"],
            "label": label,
            "pages": pages,
        },
        # 지문 덩이 — 상자 안 링크 [이름표, 주소](`ModuleBox` 가 그리는 차례: 머리 「현황
        # 요약」 → 켜진 모듈 화면). 지금 앱 사이드바 `internal_modules_box` 상자의 `st.page_link`
        # 와 견준다.
        "blocks": {
            f"{VIEW}/menu.box": {
                "items": [[label, VIEW], *([page["title"], page["href"]] for page in pages)]
            }
        },
    }


def admin_status() -> dict[str, Any]:
    """Admin 「모듈 상태」 — 지금 팝오버와 같은 함수로 짓는다(뿌리 오류는 MO-01 상태 알림)."""
    from capa_simulation import alerts
    from capa_simulation.components.module_status import (
        RESTART_NOTICE,
        build_status_table,
        environment_caption,
        status_text,
        status_title,
    )
    from capa_simulation.navigation import module_scan

    scan = module_scan()
    note = alerts.state_note(
        "MO-01",
        scope=None,
        content=scan.root_error or None,
        active=bool(scan.root_error),
        text="모듈 전체 폴더를 읽지 못해 모듈 화면이 서지 않습니다 — Admin 「모듈 상태」 확인",
        full=scan.root_error or None,
        pageless=True,
    )
    shown = bool(scan.records or scan.root_error)
    title = status_title(scan)
    table = build_status_table(scan) if scan.records else None
    rows: list[list[Any]] = []
    if table is not None:
        for row in table.itertuples(index=False, name=None):
            rows.append([None if _missing(value) else _plain(value) for value in row])
    environment = environment_caption(scan)
    parts = inline_parts(environment)
    notice_parts = inline_parts(RESTART_NOTICE)
    blocks: dict[str, Any] = {}
    if shown:
        # 지문 덩이 — 팝오버 표(보일 글 포함)와 팝오버 캡션(뿌리 오류 · 환경변수 줄 · 그 풍선)을
        # 화면이 그리는 보이는 글로. 닫힌 단추 글은 `/admin/diag` 의 modules.title 이다.
        if table is not None:
            blocks["admin_area/modules.table"] = status_table(table)
        captions = [scan.root_error] if scan.root_error else []
        captions += ["".join(part["text"] for part in parts)]
        captions += ["".join(part["text"] for part in notice_parts)]
        blocks["admin_area/modules.captions"] = {"items": captions}
    return {
        "blocks": blocks,
        "shown": shown,
        "title": title if shown else None,
        "root_error": scan.root_error or None,
        "columns": [] if table is None else [str(column) for column in table.columns],
        "rows": rows,
        "table": None if table is None else status_table(table),
        "environment": environment,
        "environment_parts": parts,
        "restart_notice": RESTART_NOTICE,
        "restart_notice_parts": notice_parts,
        "copy": status_text(title, scan, table) if shown else None,
        "alerts": [dict(note)] if isinstance(note, dict) else [],
    }


# 지금 팝오버 표 칸 꼴(`module_status.status_column_config`) — 까닭 넓게 · 마지막 오류 중간 ·
# 회차 시간은 숫자 칸(오른쪽 맞춤 · 값 차례 정렬 · 천 단위 쉼표 `localized`). 나머지 칸은 기본 폭.
_COLUMN_WIDTHS: Final = {"까닭": "large", "마지막 오류": "medium"}


def status_table(table: Any) -> dict[str, Any]:
    """팝오버 표 — 칸마다 {원래 값, 보일 글}(결정 4 — 글은 서버가 짓는다) · 칸 폭 · 숫자 칸 맞춤."""
    from capa_simulation.components.module_status import RUN_TIME_COLUMN

    names = [str(column) for column in table.columns]
    numeric = {RUN_TIME_COLUMN, "화면", "빠진 화면", "접두 없는 키"}
    columns: list[dict[str, Any]] = []
    for name in names:
        column: dict[str, Any] = {
            "name": name,
            "label": name,
            "kind": "number" if name in numeric else "text",
            "align": "right" if name in numeric else "left",
        }
        if name in _COLUMN_WIDTHS:
            column["width"] = _COLUMN_WIDTHS[name]
        columns.append(column)
    rows: list[list[dict[str, Any]]] = []
    for record in table.itertuples(index=False, name=None):
        cells = []
        for name, value in zip(names, record, strict=True):
            plain = None if _missing(value) else _plain(value)
            if plain is None:
                text = ""
            elif name == RUN_TIME_COLUMN and isinstance(plain, int):
                text = f"{plain:,}"
            else:
                text = str(plain)
            cells.append({"value": plain, "text": text})
        rows.append(cells)
    return {"columns": columns, "rows": rows, "height": "content"}


def inline_parts(markdown: str) -> list[dict[str, str]]:
    """캡션 · 풍선 마크다운(코드 `…` 와 `literal_markdown` 의 역슬래시 막음뿐)을 {글 · 코드}
    조각으로 — 화면은 글자로만 넣는다(사용자 글을 HTML 로 넣지 않는다)."""
    import re

    parts: list[dict[str, str]] = []
    for piece in re.split(r"(`[^`]+`)", markdown):
        if not piece:
            continue
        if len(piece) > 2 and piece.startswith("`") and piece.endswith("`"):
            parts.append({"kind": "code", "text": piece[1:-1]})
        else:
            parts.append({"kind": "text", "text": re.sub(r"\\(.)", r"\1", piece)})
    return parts


def _missing(value: Any) -> bool:
    import pandas as pd

    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def _plain(value: Any) -> Any:
    if isinstance(value, bool | str | int | float):
        return value
    try:
        return int(value)
    except (TypeError, ValueError):
        return str(value)


def view_route(request: Request) -> JSONResponse:
    from capa_simulation.api.app import envelope

    return envelope({**payload(), "meta": module_meta()})


def shell_modules_route(request: Request) -> JSONResponse:
    from capa_simulation.api.app import envelope

    return envelope({**shell_box(), "meta": module_meta()})


def admin_modules_route(request: Request) -> JSONResponse:
    """J21 — Admin Area 벽(`admin.area`)을 지나야 낸다(막히면 감사 한 줄 — `read_gate`)."""
    from capa_simulation.api import read_gate
    from capa_simulation.api.app import envelope, refusal
    from capa_simulation.auth import grades

    if read_gate.refused("admin.area"):
        return refusal(403, "admin_locked", grades.stop_text("admin.area", place="page"))
    return envelope({**admin_status(), "meta": module_meta()})


ROUTES: Final = [
    Route("/views/internal-modules", view_route, methods=["GET"]),
    Route("/shell/modules", shell_modules_route, methods=["GET"]),
    Route("/admin/modules", admin_modules_route, methods=["GET"]),
]
