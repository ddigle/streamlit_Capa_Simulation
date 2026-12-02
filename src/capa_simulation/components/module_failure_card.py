# Purpose: 모듈 오류 카드(머리 한 줄 · 담당 · 접힌 담당자용 진단과 복사)를 그린다.

"""모듈 오류 카드.

화면 본문 감싸기(`module_runtime.render_failure`)·콜백 표지(`module_runtime` 이 다음 회차 맨 위에)·
프래그먼트 감싸기(`module_api` 의 `ctx.guard`)가 함께 쓴다. 그 화면(또는 그 자리)만 멈추고 사이드바·
머리 띠·탭 줄·다른 화면은 그대로다.

- **누구나 읽는 머리 한 줄 + 담당**(2026-11-14 「앱 대신 뜨는 화면」 보드 카드 p2-rare) — 오류
  상자는 「「<모듈>」 화면에 오류가 났습니다 — 다른 화면은 그대로 쓸 수 있습니다」(가드 자리 · 앞
  동작이면 그 범위의 말) 한 줄이고, 그 아래 값 줄 「담당 <이름>」 만 자리에 둔다. 개발자용 정보(오류
  종류 · 첫 줄 · import 안내 · 끄는 법 · 오류 위치)는 접힌 「담당자용 진단」 안에 복사 단추와 함께
  둔다 — 담당자가 메신저로 옮긴다.
- Streamlit 기본 traceback 전문(서버 경로가 나간다)을 그리지 않는다. 프레임은 **모듈 폴더 안**의
  것만 `<id>/<상대 경로>:<줄> in <함수>` 꼴로 싣는다.
- 예외 글은 첫 줄 200자만 싣는다(진단 칸은 코드 칸이라 마크다운으로 해석되지 않는다). 그래서 앱이
  짓는 안내 줄(끄는 법 · import 안내)도 코드 표지(백틱) 없이 짓는다 — 평문 칸에서는 글자로 보인다.
- 진단 칸은 줄을 꺾는다(`wrap_lines`) — 사내 보고 창(1283)에서 끄는 법 줄이 칸 밖으로 넘치지
  않는다. 앱 안 멈춤 판의 접힌 진단(`stop_panel`)과 같은 꼴이다(설계 규칙 UI-CON-04).
- 복사 단추 key 는 카드마다 새로 짓는다 — 한 화면에 카드가 여럿 서도 겹치지 않는다.
"""

from __future__ import annotations

import os
import traceback
import uuid
from dataclasses import dataclass
from pathlib import Path

import streamlit as st

from capa_simulation.components.diagnostic_copy import (
    COMPONENT_KEY_PREFIX,
    diagnostic_text,
    render_diagnostic_copy,
)
from capa_simulation.components.literal_markdown import literal_markdown, quoted
from capa_simulation.module_registry import API_MAJOR, API_MINOR, DISABLED_ENV_VAR

MESSAGE_LIMIT = 200
FRAME_LIMIT = 12
CARD_ICON = ":material/extension_off:"
GUIDE_DOCUMENT = "docs/module_guide.md"
API_MODULE = "capa_simulation.module_api"
# 접힌 진단 칸의 이름 — 개발자용 정보(오류 종류 · 끄는 법 · 오류 위치)는 이 안에만 있다.
DIAGNOSTIC_LABEL = "담당자용 진단"
# 진단 복사 단추의 key 머리. 카드마다 새 key 라 모듈 회차 앞뒤 세션 키 견주기(`module_runtime`)가 이
# 머리의 세션 키를 코어 키로 빼야 접두 없는 키 알림(`MO-02`)이 거짓으로 서지 않는다.
COPY_KEY_HEAD = "module_failure_"
COPY_SESSION_KEY_HEAD = f"{COMPONENT_KEY_PREFIX}{COPY_KEY_HEAD}"


@dataclass(frozen=True)
class FailureParts:
    """카드에 싣는 것 — 콜백 표지(세션 칸)에도 이 꼴로 남긴다."""

    kind: str
    message: str
    frames: tuple[str, ...]
    hint: str


def first_line(exc: BaseException) -> str:
    """예외 글의 첫 줄(200자까지). 비면 빈 글자."""
    text = str(exc).strip()
    return text.splitlines()[0][:MESSAGE_LIMIT] if text else ""


def _local_names(folder: Path) -> frozenset[str]:
    """모듈 폴더 안 `.py`(확장자 뗀 것)·폴더 이름 — 같은 폴더 맨이름 import 를 가른다."""
    try:
        entries = os.listdir(folder)
    except OSError:
        return frozenset()
    names = {Path(entry).stem for entry in entries if entry.endswith(".py")}
    names.update(entry for entry in entries if (folder / entry).is_dir())
    return frozenset(names)


def import_hint(exc: BaseException, *, module_id: str, folder: Path) -> str:
    """import 실패면 셋 가운데 하나(첫 해당)의 안내 한 줄(평문 — 코드 표지 없음), 아니면 빈
    글자."""
    if not isinstance(exc, ImportError):
        return ""
    name = exc.name or ""
    if name == API_MODULE or name.startswith(f"{API_MODULE}."):
        return (
            f"이 모듈이 쓰는 코어 창구 이름이 이 코어(API {API_MAJOR}.{API_MINOR})에 없습니다 — "
            f"module.json 의 api·api_minor 와 {GUIDE_DOCUMENT} 부록 C 를 봅니다."
        )
    if not isinstance(exc, ModuleNotFoundError) or not name:
        return ""
    head = name.split(".", 1)[0]
    if head == "modules" or head in _local_names(folder):
        helper = head if head != "modules" else "<이름>"
        return (
            f"같은 모듈의 파일은 이렇게 부릅니다({GUIDE_DOCUMENT} 3장) — "
            f"from modules.{module_id} import {helper}"
        )
    return (
        f"이 서버에 없는 패키지입니다: {head} — 담당자가 앱 관리자(개발자)에게 알리면 "
        "앱 관리자(개발자)가 정본 개발 에이전트에게 요청해(리뷰 「사외 요청」 칸) "
        "코어 의존성에 넣습니다"
        f"({GUIDE_DOCUMENT} 6장)."
    )


def module_frames(exc: BaseException, *, module_id: str, folder: Path) -> tuple[str, ...]:
    """모듈 폴더 안 프레임만 `<id>/<상대 경로>:<줄> in <함수>` 꼴로(절대 경로·코어 프레임 없음)."""
    base = Path(os.path.realpath(folder))
    frames: list[str] = []

    def inside(filename: str) -> str | None:
        try:
            return Path(os.path.realpath(filename)).relative_to(base).as_posix()
        except ValueError:
            return None

    for frame in traceback.extract_tb(exc.__traceback__):
        relative = inside(frame.filename)
        if relative is not None:
            frames.append(f"{module_id}/{relative}:{frame.lineno} in {frame.name}")
    if isinstance(exc, SyntaxError) and exc.filename:
        relative = inside(exc.filename)
        if relative is not None:
            frames.append(f"{module_id}/{relative}:{exc.lineno} (문법 오류)")
    return tuple(frames[-FRAME_LIMIT:])


def failure_parts(exc: BaseException, *, module_id: str, folder: Path) -> FailureParts:
    return FailureParts(
        kind=type(exc).__name__,
        message=first_line(exc),
        frames=module_frames(exc, module_id=module_id, folder=folder),
        hint=import_hint(exc, module_id=module_id, folder=folder),
    )


def _headline(module_name: str, page_title: str | None, where: str) -> str:
    """오류 상자 머리 한 줄 — 무엇이 멈췄고 무엇은 그대로인가(누구나 읽는 꼴)."""
    if page_title is None:
        return (
            f"{quoted(module_name)} 화면의 이 자리에 오류가 났습니다 — 화면의 나머지는 그대로 "
            "쓸 수 있습니다"
        )
    if where == "callback":
        return (
            f"방금 한 동작에서 오류가 났습니다 — {quoted(module_name)} 화면 · 다른 화면은 "
            "그대로 쓸 수 있습니다"
        )
    return f"{quoted(module_name)} 화면에 오류가 났습니다 — 다른 화면은 그대로 쓸 수 있습니다"


def switch_off_help(module_id: str, *, page_title: str | None) -> str:
    """진단 칸의 끄는 법 — 그대로 쓰는 범위와 모듈을 끄는 법(`docs/module_guide.md` 9-2). 평문
    칸에 싣는 줄이라 코드 표지 없이 짓는다."""
    kept = "화면의 나머지와 다른 화면은" if page_title is None else "다른 화면은"
    return (
        f"{kept} 그대로 씁니다. 끄려면 module.json 의 enabled 를 false 로 하거나 실행 "
        f"환경변수({DISABLED_ENV_VAR}={module_id})를 넣고 앱을 다시 띄웁니다."
    )


def diagnostic_lines(
    *, module_id: str, module_name: str, page_title: str | None, parts: FailureParts, where: str
) -> list[str]:
    """「담당자용 진단」 평문 줄 — 모듈 · 화면 · 오류(종류: 첫 줄) · import 안내 · 끄는 법 ·
    위치."""
    scope = {"page": "화면 본문", "callback": "앞 동작(위젯 콜백)", "guard": "화면의 한 자리"}
    lines = [
        f"모듈 · {module_name} ({module_id})",
        f"화면 · {page_title or '-'} · {scope.get(where, where)}",
        f"오류 · {parts.kind}" + (f": {parts.message}" if parts.message else ""),
    ]
    if parts.hint:
        lines.append(f"안내 · {parts.hint}")
    lines.append(f"끄는 법 · {switch_off_help(module_id, page_title=page_title)}")
    if parts.frames:
        lines.append("오류 위치")
        lines.extend(f"  {frame}" for frame in parts.frames)
    return lines


def render_failure_parts(
    *,
    module_id: str,
    module_name: str,
    owner: str,
    page_title: str | None,
    parts: FailureParts,
    where: str,
) -> None:
    """카드를 지금 자리에 그린다. `page_title` 이 None 이면(guard) 그 자리만 멈춘 꼴로 쓴다."""
    st.error(_headline(module_name, page_title, where), icon=CARD_ICON)
    # 자리에는 담당(값)만 두고, 오류마다 다른 진단 · 끄는 법은 접힌 「담당자용 진단」 이다(설계 규칙
    # UI-TXT-01 · UI-TXT-04 · UI-NTF-10 — 진단 글에도 복사 단추).
    if owner:
        st.caption(f"담당 {literal_markdown(owner)}")
    lines = diagnostic_lines(
        module_id=module_id,
        module_name=module_name,
        page_title=page_title,
        parts=parts,
        where=where,
    )
    with st.expander("담당자용 진단"):
        render_diagnostic_copy(
            diagnostic_text(_headline(module_name, page_title, where), lines),
            key=f"{COPY_KEY_HEAD}{module_id}_{where}_{uuid.uuid4().hex[:8]}",
        )
        st.code("\n".join(lines), language=None, wrap_lines=True)


def render_module_failure_card(
    *,
    module_id: str,
    module_name: str,
    owner: str,
    folder: Path,
    page_title: str | None,
    exc: BaseException,
    where: str,
) -> None:
    """예외 하나의 카드를 지금 자리에 그린다(예외에서 뽑은 것을 `render_failure_parts` 로)."""
    render_failure_parts(
        module_id=module_id,
        module_name=module_name,
        owner=owner,
        page_title=page_title,
        parts=failure_parts(exc, module_id=module_id, folder=folder),
        where=where,
    )
