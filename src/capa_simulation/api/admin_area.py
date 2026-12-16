# Purpose: Admin Area 업무 편집 탭(표시명 · 표시순서 · 원천 품질 · 부대공정 · 라인 그룹 · 부하
# 예외 · 공지)의 화면 값 묶음과 쓰기 · 내려받기 창구다.

"""Admin Area 창구(`GET /api/v1/views/admin-area` · `/admin/…` 쓰기 · 내려받기).

화면 값 묶음은 지문 등록표(`scripts/fp_registry.json`)의 `admin_area…` 덩이 id 그대로 싣는다 — 새
화면은 덩이를 그리기만 하고(결정 4), 지문 대조가 같은 덩이를 지금 앱 화면과 견준다. 탭 안 덩이는
`admin_area@<탭>/…` 꼴이다(그 탭이 열린 회차에만 지금 앱이 그리는 값).

- **잠금**: 화면 등급으로 `admin.area`(개발자 몫)를 할 수 없으면 모든 창구가 403 `admin_locked`
  다 — 지금 화면의 잠금(`sso_identity.admin_area_locked`)과 같은 판정이고, 숨김만으로는 GET 이
  막히지 않으므로 읽기에도 건다(설계 `api.md` 5-3). 막힌 읽기도 쓰기처럼 감사 한 줄을 남긴다
  (`read_gate` — 끝 검토 R6, 줄은 실제 등급으로만 본다). 「이 등급으로 보기」 동안도 잠긴다(화면
  판정이 보는 등급을 따른다 — 끄는 자리는 앱 정보 카드의 「끝내기」).
- **쓰기**는 지금 화면이 부르는 같은 저장소 함수다(결정 1 — 지금 화면에 다시 잇지 않음). 저장소
  표지(`@audited` · `grades.gated`)가 두 번째 벽이다. 편집을 시작한 판(`expected_version`)은 꼭 받고
  지금 판으로 메우지 않는다(`write_guard` 와 같은 뜻 — 없으면 422). 바뀐 것 없는 저장은 새 판을
  만들지 않고 200 + 「바뀐 것이 없습니다」 다. 붙여넣기는 「전체 교체 확인」 을 받고 판 대조 없이
  쓴다(지금 팝업과 같다).
- **고칠 수 있는 저장 거절**(표시명 · 표시순서 · 라인 그룹의 저장 · 붙여넣기 — 겹친 이름 ·
  검사 실패 · 빈 붙여넣기 · 확인 안 함, `FIXABLE_REFUSALS`)은 200 + `refused` 다 — 쓰지
  않았고(`saved` 거짓) 화면은 지금 거절 자리(저장 줄 위 상자 · 붙여넣기는 알림창)에 글을 세운다.
  콘솔에 요청 실패 줄이 남지 않는다(가정 A10 — 업무 거절은 200 + 거절 글). 낡은 판(409) ·
  요청 꼴(판 모름 · 표 줄 꼴 · 범위) · 등급(403) · 저장소가 쓰지 못한 회차는 4xx 그대로다.
- **부대공정 · 부하 예외**의 쓰기는 C-DEP 운영 자리의 실제 개발자에게만 열린다(지금
  `production_write_lock_reason`) — 이 판정을 서버가 다시 보고, 잠겼으면 저장소를 부르지 않는다.
- **공지**는 프로세스 메모리(`notice_board`)다 — 벽 · 감사 줄은 `admin_walls` 가 진다. 글
  거부(빈 글 · 너무 긴 글 · 지난 끝 시각)도 고칠 수 있는 거절이라 200 + `refused` 다(`_outcome`).
- 화면 글은 지금 화면 조각의 상수를 처리기 안에서 들여 쓴다(조각 파일은 Streamlit 을 끌고 오므로
  모듈 머리에서 들이지 않는다 — `calc_entry` 머리말). 지금 화면이 회차 안에서 지어 상수가 아닌
  글(알림
  `AD-02` · `AD-03` · `MO-01` · `AD-05` · `AD-06` · `EP-*`)은 같은 몸을 `alerts.state_note` 로 다시
  짓고 `tests/test_web_admin_area.py` 가 묶는다.
- 입장 화면 Summary 확인 비우기(`forget_intro_summary_check`)와 세션 표시순서 갈아 끼우기는 세션
  칸이라 새 서버에는 없다 — 저장 뒤 새 화면이 계산 · 껍데기 질의를 다시 묻는다.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, Final

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from capa_simulation.api import admin_walls, calc_entry, cell_text, read_gate
from capa_simulation.api.write_gate import grade_refusal, refusal_parts

if TYPE_CHECKING:
    import pandas as pd

VIEW: Final = "admin_area"
TITLE: Final = "Admin Area"
BODY_LIMIT: Final = 2_000_000
# 안쪽 탭 라벨의 아이콘 머리(지금 `navigation.ADMIN_AREA_TABS` 는
# 「:material/label: Proc Rename」 꼴).
_ICON_HEAD: Final = re.compile(r"^:material/(?P<icon>[a-z0-9_]+):\s*")
NO_SCENARIO_CAPTION: Final = "활성 시나리오가 없습니다."
SOURCE_QUALITY_EMPTY: Final = "이 시나리오에는 원천 컬럼 프로필이 없습니다."
SOURCE_QUALITY_ALL_GOOD: Final = "{n}개 컬럼 모두 값이 차 있고 상수 컬럼이 없습니다."
SOURCE_QUALITY_ROWS: Final = "기준 행 수 · 원천 {n}행"
CONFIRM_REQUIRED: Final = "전체 교체 확인을 선택하세요."
PASTE_EMPTY_RENAME: Final = "적용할 공정 표시명 표를 Excel에서 복사해 붙여넣으세요."
PASTE_EMPTY_ORDER: Final = "적용할 표시순서 표를 Excel에서 복사해 붙여넣으세요."
EXPECTED_MISSING: Final = "편집을 시작한 판을 모릅니다 — 화면을 다시 불러온 뒤 다시 저장하세요."
# 사용자가 고칠 수 있는 저장 거절 — 200 + `refused` 로 낸다(`_refusable`). 그 밖(판 모름 ·
# 표 줄 꼴 · 범위 · 낡은 판 · 등급)은 4xx 그대로.
FIXABLE_REFUSALS: Final = frozenset({"invalid", "empty", "unconfirmed"})


class AdminError(Exception):
    """창구 거절(상태 코드 · 코드 · 글). `data` 는 거절 봉투에 함께 싣는 값(공지 끝 시각 칸 새
    기본값 — 글 거부 회차에도 칸이 움직인다)."""

    def __init__(
        self, status: int, code: str, message: str, data: dict[str, Any] | None = None
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.data = data


# --------------------------------------------------------------------------- 공용 거들기
def _paste_common() -> dict[str, Any]:
    """붙여넣기 창 공용 글 — 지금 `paste_form.render_paste_form` 꼴: 창 제목 줄 「CSV 양식
    다운로드」 · 글 칸이 비거나 확인 체크가 꺼진 동안 잠긴 「적용」 의 까닭 풍선 · 창을 연 회차
    알림(`PA-01` — 창 안에 글을 두지 않고 알림창 · Alarm 으로)."""
    from capa_simulation import alerts
    from capa_simulation.api.react_words import CSV_TEMPLATE_LABEL
    from capa_simulation.components.paste_form import (
        PASTE_CONFIRM_WHY,
        PASTE_EMPTY_WHY,
        PASTE_OPENING_ALERT,
    )

    return {
        "template": CSV_TEMPLATE_LABEL,
        "empty_why": PASTE_EMPTY_WHY,
        "confirm_why": PASTE_CONFIRM_WHY,
        "opening_code": PASTE_OPENING_ALERT,
        "opening_level": alerts.spec(PASTE_OPENING_ALERT).level,
    }


_ESCAPED_PUNCTUATION: Final = re.compile(r"\\([!-/:-@\[-`{-~])")


def caption_text(markdown: str) -> str:
    """지금 제목 줄 캡션(`profile_version_caption` — 출처를 `literal_markdown` 으로 막은
    마크다운)을 새 화면 평문으로 — 막은 ASCII 구두점의 역슬래시만 걷는다(`literal_markdown` 의
    거꿀). 지금 화면이 그리는 글자 그대로다(출처 「검사 전 저장본(합성 장면)」 이 「\\(」 로
    보이지 않게)."""
    return _ESCAPED_PUNCTUATION.sub(r"\1", markdown)


SHORT_STAMP_FORMAT: Final = "%m-%d %H:%M"


def short_version_caption(profile: Any) -> str | None:
    """좁은 작업 면의 짧은 판 글(보드 답 MB-ADMIN ③) — `공용 버전 v<판> · MM-DD HH:MM`. 출처(사람이
    적은 변경 메모일 수 있는 글)와 해를 뺀다. 넓은 작업 면 · 지금 화면은 `profile_version_caption`
    그대로다. 저장한 적 없는 판(v0)은 줄일 출처가 없어 None — 화면은 넓은 꼴 글을 그대로 쓴다."""
    from capa_simulation.components.profile_caption import (
        CAPTION_SEPARATOR,
        VERSION_CAPTION_PREFIX,
    )

    if int(profile.version) <= 0:
        return None
    parts = [f"v{int(profile.version)}"]
    if profile.updated_at is not None:
        parts.append(format(profile.updated_at, SHORT_STAMP_FORMAT))
    return VERSION_CAPTION_PREFIX + CAPTION_SEPARATOR.join(parts)


def _database() -> str:
    from capa_simulation.api.app import database

    return database()


def _locked() -> bool:
    """화면 등급으로 Admin Area 를 열 수 없나 — 지금 `admin_area_locked` 와 같다(미리 보기 동안
    잠김)."""
    from capa_simulation.auth import request_context

    return not request_context.screen_allowed("admin.area")


def _admin_only_text() -> str:
    from capa_simulation.auth import grades

    return grades.stop_text("admin.area", place="page")


def _require_open() -> None:
    """읽기 창구 앞 잠금 — 막히면 감사 한 줄(`read_gate` — 쓰기 거절과 같은 줄)과 403."""
    if read_gate.refused("admin.area"):
        raise AdminError(403, "admin_locked", _admin_only_text())


def _require_open_write() -> None:
    """쓰기 창구 앞 잠금 — 읽기와 같은 거절이되 감사 한 줄(`grade_refusal`)을 남긴다(거절 한 번 =
    감사 한 줄 — 새 판은 창구를 바로 부를 수 있다)."""
    if not _locked():
        return
    refused = grade_refusal("admin.area")
    if refused is None:
        return
    code, message = refused
    if code == "signed_out":
        raise AdminError(403, code, message)
    raise AdminError(403, "admin_locked", _admin_only_text())


def _note(note: Any, *, tab: str = "") -> dict[str, Any]:
    """`alerts.state_note` 표지에 화면 · 주소를 단다(이 화면의 알림)."""
    out = dict(note)
    out["page"], out["href"] = TITLE, VIEW
    if tab:
        out["tab"] = tab
    return out


def _table(
    columns: Sequence[tuple[str, str]],
    rows: Sequence[Sequence[Any]],
    *,
    extra: Mapping[str, Mapping[str, Any]] | None = None,
    frame: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """표 자료 — `extra` 는 열 이름 → 더 싣는 칸(머리 풍선 `help` · 고름 선택지 `options` — 지금
    표 칸 설정과 같은 글). `frame` 은 지금 화면이 그 읽기 표 `st.dataframe` 에 넘기는 프레임 — 주면
    표 도구 막대 CSV 를 그것으로 짓는다(`table_csv.offer`)."""
    more = extra or {}
    block = {
        "columns": [
            {"name": name, "label": label, **more.get(name, {})} for name, label in columns
        ],
        "rows": [list(row) for row in rows],
    }
    if frame is None:
        return block
    from capa_simulation.api.table_csv import offer

    return offer(block, frame)


def _plain(value: Any) -> Any:
    """판다스 낱값을 JSON 낱값으로 — 결측은 None."""
    import math

    import pandas as pd

    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def _frame_rows(frame: pd.DataFrame, columns: Sequence[str]) -> list[list[Any]]:
    return [
        [_plain(value) for value in row] for row in frame[list(columns)].itertuples(index=False)
    ]


def _open_source() -> calc_entry.CalcSource | None:
    """활성 리비전(최신 공식버전) — 없으면 None(공정 목록이 빈 장면, 지금 화면은 멈추지 않는다)."""
    try:
        return calc_entry.open_source(_database(), calc_entry.parse_source(None))
    except calc_entry.NoRevision:
        return None


# --------------------------------------------------------------------------- 공통 알림
def shared_alerts() -> list[dict[str, Any]]:
    """잠금 앞 · 탭 위 알림 셋 — `AD-02`(운영인데 꺼짐) · `AD-03`(서명 인증서 만료 임박) ·
    `MO-01`(모듈 뿌리 못 읽음). 지금 `render_off_in_production_alert` · `render_sso_status` ·
    `render_module_status` 의 몸 그대로(시험이 묶는다)."""
    from capa_simulation import alerts
    from capa_simulation.auth import runtime
    from capa_simulation.auth.config import SsoMode
    from capa_simulation.components import sso_status
    from capa_simulation.navigation import module_scan

    cfg = runtime.config()
    off_in_production = cfg.mode is SsoMode.OFF and cfg.prod
    step, help_text = sso_status._off_steps(cfg)
    ad02 = alerts.state_note(
        "AD-02",
        scope=None,
        content=off_in_production or None,
        active=off_in_production,
        text=f"운영 서버인데 통합인증이 꺼져 있습니다 — {step}" if off_in_production else None,
        full=(
            alerts.plain_text(f"{sso_status.OFF_IN_PRODUCTION_CONCLUSION} {help_text}")
            if off_in_production
            else None
        ),
        pageless=True,
    )
    expiring = sso_status._expiring_certs(cfg, dt.datetime.now(dt.timezone.utc))
    ad03 = alerts.state_note(
        "AD-03",
        scope=None,
        content=sorted(expiring) or None,
        active=bool(expiring),
        text=(
            f"통합인증 서명 인증서 만료가 {sso_status.CERT_WARNING_DAYS}일 안입니다 — 새 인증서를 "
            "더하세요"
        ),
        full=alerts.plain_text(sso_status._cert_warning()),
        pageless=True,
    )
    scan = module_scan()
    mo01 = alerts.state_note(
        "MO-01",
        scope=None,
        content=scan.root_error or None,
        active=bool(scan.root_error),
        text="모듈 전체 폴더를 읽지 못해 모듈 화면이 서지 않습니다 — Admin 「모듈 상태」 확인",
        full=scan.root_error or None,
        pageless=True,
    )
    return [_note(ad02), _note(ad03), _note(mo01)]


# --------------------------------------------------------------------------- Proc Rename
def process_rename_blocks(database: str, available: Sequence[str]) -> dict[str, Any]:
    """Proc Rename 덩이 — 보유 공정 표 · 직접 편집 표 · 제목 줄 · `AD-06`."""
    import pandas as pd

    from capa_simulation import alerts
    from capa_simulation.components import process_rename_management as screen
    from capa_simulation.components.process_labels import process_labels_from_rules
    from capa_simulation.components.profile_caption import profile_version_caption
    from capa_simulation.persistence.cache import load_global_process_rename
    from capa_simulation.services.process_rename import (
        empty_process_rename_rules,
        prepare_process_rename_rules,
    )

    profile = load_global_process_rename(database)
    labels = process_labels_from_rules(profile.rules, profile.version)
    unmatched = labels.unmatched(list(available))
    collisions = labels.owned_name_collisions(list(available))
    editable = (
        empty_process_rename_rules()
        if profile.rules.empty
        else prepare_process_rename_rules(profile.rules)
    )
    ad06 = alerts.state_note(
        "AD-06",
        scope=None,
        content=sorted(collisions) or None,
        active=bool(collisions),
        text=(
            f"보유 공정의 원본명과 같은 표시명 {len(collisions):,}건 — 두 공정이 같은 글자로 "
            "보임 · Proc Rename 에서 고치기"
        ),
        full=(
            f"보유 공정의 원본명과 같은 표시명 {len(collisions):,}건이 있습니다: "
            f"{', '.join(collisions[:10])}{' …' if len(collisions) > 10 else ''}. "
            "서로 다른 두 공정이 같은 글자로 보입니다 — 공정을 고르는 상자에서는 "
            "「표시명 (원본)」 으로 갈라 보이지만 표·그림·버튼에서는 같은 글자로 보입니다. "
            "값은 원본이라 계산·조인은 그대로이며 저장은 막지 않습니다. 설비 마스터에만 있는 "
            "공정은 여기서 검사하지 않습니다."
        ),
        tab="Proc Rename",
        pageless=True,
    )
    return {
        f"{VIEW}/process_rename.available": _table(
            [("공정", "공정")],
            [[name] for name in available],
            frame=pd.DataFrame({"공정": list(available)}),
        ),
        f"{VIEW}/process_rename.table": _table(
            [("공정", "공정 (원본)"), ("표시명", "표시명 (화면 표기)")],
            _frame_rows(editable, ["공정", "표시명"]),
        ),
        f"{VIEW}/process_rename.heading": {
            "title": "직접 편집",
            "caption": caption_text(
                profile_version_caption(profile, empty="아직 지정한 표시명이 없습니다")
            ),
            # 좁은 작업 면(1280 창)에서 판 글 자리에 서는 짧은 글 — 넓은 꼴 글은 위 caption 그대로.
            "short": short_version_caption(profile),
            "version": int(profile.version),
            "mark": (
                {
                    "text": f"보유 공정 밖 표시명 {len(unmatched):,}건",
                    "help": screen.unmatched_help(unmatched),
                }
                if unmatched
                else None
            ),
            "available": f"보유 공정 {len(available):,}개" if available else None,
            "csv": f"PROC_RENAME_v{profile.version}.csv",
            "save": "공용 공정 표시명 저장",
            "placeholder": screen.NOTE_PLACEHOLDER,
            "paste": {
                "title": "Excel 붙여넣기 · 공정 표시명",
                "text_label": "공정 표시명 표 붙여넣기",
                "apply": "붙여넣기 표시명 적용",
                "opening": "적용하면 현재 공용 표시명 전체가 교체됩니다.",
                "confirm": "현재 공용 공정 표시명 전체 교체를 확인했습니다.",
                **_paste_common(),
            },
        },
        "_ad06": _note(ad06, tab="Proc Rename"),
    }


def process_rename_csv(database: str) -> tuple[str, bytes]:
    from capa_simulation.persistence.cache import load_global_process_rename
    from capa_simulation.services.process_rename import process_rename_to_csv

    profile = load_global_process_rename(database)
    return f"PROC_RENAME_v{profile.version}.csv", process_rename_to_csv(profile.rules)


def _rename_rows(rows: Any) -> pd.DataFrame:
    import pandas as pd

    from capa_simulation.services.process_rename import (
        PROCESS_RENAME_COLUMNS,
        drop_blank_process_rename_rows,
    )

    if not isinstance(rows, list):
        raise AdminError(422, "bad_rows", "표 줄이 목록이 아닙니다.")
    cells = [
        [None if cell is None else str(cell) for cell in (list(row) + [None, None])[:2]]
        for row in rows
        if isinstance(row, list)
    ]
    return drop_blank_process_rename_rows(pd.DataFrame(cells, columns=list(PROCESS_RENAME_COLUMNS)))


def _save_error(exc: BaseException) -> str:
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.services.process_rename import (
        ProcessRenameDuplicateError,
        process_rename_duplicate_message,
    )

    if isinstance(exc, ProcessRenameDuplicateError):
        return process_rename_duplicate_message(exc.label, list(exc.names))
    return bootstrap_error_message(exc)


def _expected(body: Mapping[str, Any]) -> int:
    value = body.get("expected_version")
    if not isinstance(value, int) or isinstance(value, bool):
        raise AdminError(422, "expected_missing", EXPECTED_MISSING)
    return value


def save_process_rename(database: str, body: Mapping[str, Any]) -> dict[str, Any]:
    """직접 편집 저장 — 판 대조 · 바뀐 것 없음 · 1:1 검사(`process_rename_management`)."""
    from capa_simulation.components import process_rename_management as screen
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence._sql_helpers import ProfileVersionConflict
    from capa_simulation.persistence.cache import (
        clear_global_process_rename_cache,
        get_scenario_repository,
        load_global_process_rename,
    )
    from capa_simulation.services.process_rename import prepare_process_rename_rules

    expected = _expected(body)
    revised = _rename_rows(body.get("rows"))
    note = str(body.get("note") or "").strip()
    profile = load_global_process_rename(database)
    try:
        if (
            profile.version > 0
            and expected == profile.version
            and prepare_process_rename_rules(revised).equals(
                prepare_process_rename_rules(profile.rules)
            )
        ):
            return {"saved": False, "message": screen.PROCESS_RENAME_UNCHANGED_MESSAGE}
        saved = get_scenario_repository(database).replace_global_process_rename(
            prepare_process_rename_rules(revised),
            source=note or "웹 직접 편집",
            expected_version=expected,
        )
    except ProfileVersionConflict as exc:
        clear_global_process_rename_cache()
        raise AdminError(409, "version_conflict", bootstrap_error_message(exc)) from exc
    except BOOTSTRAP_ERRORS as exc:
        raise AdminError(422, "invalid", _save_error(exc)) from exc
    clear_global_process_rename_cache()
    return {
        "saved": True,
        "version": int(saved.version),
        "message": screen.PROCESS_RENAME_SAVED_MESSAGE,
    }


def paste_process_rename(database: str, body: Mapping[str, Any]) -> dict[str, Any]:
    """Excel 붙여넣기 — 전체 교체(판 대조 없음 · 확인 필수). 벽은 지금처럼 쓰는 순간 다시 본다."""
    from capa_simulation.components import process_rename_management as screen
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.cache import (
        clear_global_process_rename_cache,
        get_scenario_repository,
        load_global_process_rename,
    )
    from capa_simulation.services.process_rename import (
        prepare_process_rename_rules,
        process_rename_from_clipboard,
    )

    if admin_walls.notice_wall_locked():
        raise AdminError(403, "not_admin", screen.PROCESS_RENAME_NOT_ADMIN_MESSAGE)
    text = str(body.get("text") or "")
    if not text.strip():
        raise AdminError(422, "empty", PASTE_EMPTY_RENAME)
    if body.get("confirmed") is not True:
        raise AdminError(422, "unconfirmed", CONFIRM_REQUIRED)
    profile = load_global_process_rename(database)
    try:
        imported = process_rename_from_clipboard(text)
        if imported.equals(prepare_process_rename_rules(profile.rules)):
            return {"saved": False, "message": screen.PROCESS_RENAME_PASTE_UNCHANGED_MESSAGE}
        saved = get_scenario_repository(database).replace_global_process_rename(
            prepare_process_rename_rules(imported), source="Excel 붙여넣기"
        )
    except BOOTSTRAP_ERRORS as exc:
        raise AdminError(422, "invalid", _save_error(exc)) from exc
    clear_global_process_rename_cache()
    return {
        "saved": True,
        "version": int(saved.version),
        "message": "붙여넣은 공정 표시명을 공용 설정으로 적용했습니다.",
    }


# --------------------------------------------------------------------------- 표시순서 관리
def _validated_order(database: str) -> tuple[Any, pd.DataFrame, list[Any]]:
    from capa_simulation.persistence.cache import load_global_display_order
    from capa_simulation.services.display_order_editor import (
        custom_value_clashes,
        validate_display_order,
    )

    profile = load_global_display_order(database)
    validated = validate_display_order(profile.rules, allow_value_clashes=True)
    return profile, validated, custom_value_clashes(validated)


def display_order_blocks(database: str) -> dict[str, Any]:
    """표시순서 관리 덩이 — 첫 범위 표(등록표) · 전체 규칙 · 범위 목록 · 제목 줄 · `AD-05`."""
    from capa_simulation import alerts
    from capa_simulation.components import display_order_management as screen
    from capa_simulation.components.profile_caption import profile_version_caption
    from capa_simulation.services.display_order_editor import (
        DISPLAY_ORDER_RULE_COLUMNS,
        describe_value_clashes,
    )

    profile, validated, clashes = _validated_order(database)
    pages = validated["페이지 구분"].drop_duplicates().tolist()
    scopes = [
        {
            "page": str(page),
            "tabs": [
                str(tab)
                for tab in validated.loc[validated["페이지 구분"].eq(page), "탭 구분"]
                .drop_duplicates()
                .tolist()
            ],
        }
        for page in pages
    ]
    rule_columns = list(DISPLAY_ORDER_RULE_COLUMNS)
    clash_scopes = list(dict.fromkeys(f"{clash.page} › {clash.tab}" for clash in clashes))
    ad05 = alerts.state_note(
        "AD-05",
        scope=None,
        content=sorted(str(clash.identity) for clash in clashes) or None,
        active=bool(clashes),
        text=(
            f"표시순서 분류값 {len(clashes)}건이 대소문자 · 공백만 달라 겹칩니다 — 표시순서 "
            "관리에서 하나만 남기세요"
        ),
        full=alerts.plain_text(
            "대소문자·앞뒤 공백만 다른 활성 사용자지정 분류값이 있습니다. 그 범위를 쓰는 화면은 "
            "둘을 같은 값으로 보아 표시순서 중복 오류를 띄우고 그 부분을 그리지 못합니다. "
            f"고칠 범위: {', '.join(clash_scopes)}. 범위마다 따로 고칠 수 있습니다 — Admin "
            "「표시순서 관리」 직접 편집에서 그 페이지·탭을 골라 하나만 남기거나 활성여부를 N 으로 "
            "바꿔 저장하세요(다른 범위의 겹침은 그 저장을 막지 않습니다). 한 번에 고치려면 CSV 를 "
            "내려받아 고친 뒤 Excel 붙여넣기로 전체를 바꾸세요. 겹친 값: "
            + describe_value_clashes(clashes)
        ),
        tab="표시순서 관리",
        pageless=True,
    )
    all_columns = ["페이지 구분", "탭 구분", *rule_columns]
    return {
        f"{VIEW}/display_order.rules": {
            **_table([(name, name) for name in all_columns], _frame_rows(validated, all_columns)),
            "scopes": scopes,
            "choices": {"정렬방식": ["사용자지정", "오름차순", "내림차순"], "활성여부": ["Y", "N"]},
            "numbers": ["정렬우선순위", "값표시순서"],
        },
        f"{VIEW}/display_order.heading": {
            "title": "직접 편집",
            "caption": caption_text(
                profile_version_caption(profile, empty="아직 저장한 표시순서가 없습니다")
            ),
            "help": screen.SCOPE_HELP,
            "version": int(profile.version),
            "csv": f"RQ_DISPLAY_ORDER_v{profile.version}.csv",
            "save": "공용 표시순서 저장",
            "placeholder": screen.NOTE_PLACEHOLDER,
            "paste": {
                "title": "Excel 붙여넣기 · 표시순서",
                "text_label": "표시순서 표 붙여넣기",
                "apply": "붙여넣기 표시순서 적용",
                "opening": screen_paste_opening(),
                "confirm": "현재 공용 표시순서 전체 교체를 확인했습니다.",
                **_paste_common(),
            },
        },
        "_ad05": _note(ad05, tab="표시순서 관리"),
    }


def screen_paste_opening() -> str:
    """표시순서 붙여넣기 창의 첫 알림 — 지금 `_clipboard_dialog` 의 `opening`."""
    return "적용하면 현재 공용 표시순서 전체가 교체됩니다(시나리오 리비전은 만들지 않음)."


def display_order_csv(database: str) -> tuple[str, bytes]:
    from capa_simulation.services.display_order_csv import display_order_to_csv

    profile, validated, _clashes = _validated_order(database)
    return (
        f"RQ_DISPLAY_ORDER_v{profile.version}.csv",
        display_order_to_csv(validated, allow_value_clashes=True),
    )


def _order_rows(rows: Any) -> pd.DataFrame:
    import pandas as pd

    from capa_simulation.services.display_order_editor import DISPLAY_ORDER_RULE_COLUMNS

    columns = list(DISPLAY_ORDER_RULE_COLUMNS)
    if not isinstance(rows, list):
        raise AdminError(422, "bad_rows", "표 줄이 목록이 아닙니다.")
    cells = [
        (list(row) + [None] * len(columns))[: len(columns)] for row in rows if isinstance(row, list)
    ]
    frame = pd.DataFrame(cells, columns=columns)
    for name in ("정렬우선순위", "값표시순서"):
        frame[name] = pd.to_numeric(frame[name], errors="coerce").astype("Int64")
    return frame


def save_display_order(database: str, body: Mapping[str, Any]) -> dict[str, Any]:
    """범위 하나 직접 편집 저장 — 지금 `_render_direct_editor` 의 저장 갈래와 같은 순서."""
    from capa_simulation.components import display_order_management as screen
    from capa_simulation.components.monthly_table_base import COLUMN_LABELS
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence._sql_helpers import ProfileVersionConflict
    from capa_simulation.persistence.cache import (
        clear_global_display_order_cache,
        get_scenario_repository,
    )
    from capa_simulation.services.display_order_editor import (
        clashes_outside_scope,
        display_label_mistakes,
        replace_display_order_scope,
        validate_display_order,
    )

    expected = _expected(body)
    page, tab = str(body.get("page") or ""), str(body.get("tab") or "")
    edited = _order_rows(body.get("rows"))
    note = str(body.get("note") or "").strip()
    profile, validated, _clashes = _validated_order(database)
    if not validated["페이지 구분"].eq(page).any():
        raise AdminError(422, "bad_scope", "없는 페이지 구분입니다.")
    warnings = [
        screen._label_warning_text(typed, column)
        for typed, column in display_label_mistakes(edited, COLUMN_LABELS).items()
    ]
    try:
        revised = replace_display_order_scope(validated, page, tab, edited)
        if profile.version > 0 and expected == profile.version and revised.equals(validated):
            return {
                "saved": False,
                "message": screen.DISPLAY_ORDER_UNCHANGED_MESSAGE,
                "warnings": warnings,
            }
        tolerated = clashes_outside_scope(validated, page, tab)
        checked = validate_display_order(revised, tolerated_clashes=tolerated)
        saved = get_scenario_repository(database).replace_global_display_order(
            checked,
            source=note or f"웹 직접 편집 · {page}/{tab}",
            tolerated_clashes=tolerated,
            expected_version=expected,
        )
    except ProfileVersionConflict as exc:
        clear_global_display_order_cache()
        raise AdminError(409, "version_conflict", bootstrap_error_message(exc)) from exc
    except BOOTSTRAP_ERRORS as exc:
        raise AdminError(422, "invalid", bootstrap_error_message(exc)) from exc
    clear_global_display_order_cache()
    return {
        "saved": True,
        "version": int(saved.version),
        "message": screen.DISPLAY_ORDER_SAVED_MESSAGE,
        "warnings": warnings,
    }


def paste_display_order(database: str, body: Mapping[str, Any]) -> dict[str, Any]:
    """표시순서 Excel 붙여넣기 — 전체 교체(판 대조 없음 · 확인 필수)."""
    from capa_simulation.components import display_order_management as screen
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.cache import (
        clear_global_display_order_cache,
        get_scenario_repository,
    )
    from capa_simulation.services.display_order_csv import display_order_from_clipboard
    from capa_simulation.services.display_order_editor import validate_display_order

    if admin_walls.notice_wall_locked():
        raise AdminError(403, "not_admin", screen.DISPLAY_ORDER_NOT_ADMIN_MESSAGE)
    text = str(body.get("text") or "")
    if not text.strip():
        raise AdminError(422, "empty", PASTE_EMPTY_ORDER)
    if body.get("confirmed") is not True:
        raise AdminError(422, "unconfirmed", CONFIRM_REQUIRED)
    _profile, validated, _clashes = _validated_order(database)
    try:
        imported = display_order_from_clipboard(text)
        if imported.equals(validated):
            return {"saved": False, "message": screen.DISPLAY_ORDER_PASTE_UNCHANGED_MESSAGE}
        checked = validate_display_order(imported)
        saved = get_scenario_repository(database).replace_global_display_order(
            checked, source="Excel 붙여넣기"
        )
    except BOOTSTRAP_ERRORS as exc:
        raise AdminError(422, "invalid", bootstrap_error_message(exc)) from exc
    clear_global_display_order_cache()
    return {
        "saved": True,
        "version": int(saved.version),
        "message": "붙여넣은 표시순서를 모든 시나리오의 공용 설정으로 적용했습니다.",
    }


# --------------------------------------------------------------------------- 원천 품질
def source_quality_blocks(database: str, source: calc_entry.CalcSource | None) -> dict[str, Any]:
    """원천 품질 덩이 — 표 · 결론 줄 · 기준 행 수(지금 `render_source_quality`)."""
    from capa_simulation.components import source_quality as screen
    from capa_simulation.persistence.cache import get_scenario_repository

    key = f"{VIEW}@원천 품질/source_quality"
    if source is None:
        return {f"{key}.caption": {"items": [NO_SCENARIO_CAPTION]}}
    repository = get_scenario_repository(database)
    profile = repository.load_source_profile(source.scenario_id)
    rows = repository.load_source_row_count(source.scenario_id)
    table = screen.build_source_quality_table(profile, rows)
    if table.empty:
        return {f"{key}.caption": {"items": [SOURCE_QUALITY_EMPTY]}}
    warning = screen.source_quality_warning(table)
    lead = warning or SOURCE_QUALITY_ALL_GOOD.format(n=f"{len(table):,}")
    out_rows = []
    for item in table.itertuples(index=False):
        column, dtype, rate, distinct, grade = (_plain(value) for value in item)
        out_rows.append(
            [
                column,
                dtype,
                {"value": rate, "text": "" if rate is None else cell_text.percent(rate)},
                {"value": distinct, "text": f"{int(distinct):,}"},
                grade,
            ]
        )
    return {
        f"{key}.table": _table(
            [
                ("컬럼", "컬럼"),
                ("원천 타입", "원천 타입"),
                (screen.MISSING_RATE_COLUMN, screen.MISSING_RATE_COLUMN),
                (screen.DISTINCT_COLUMN, screen.DISTINCT_COLUMN),
                (screen.GRADE_COLUMN, screen.GRADE_COLUMN),
            ],
            out_rows,
            extra={screen.GRADE_COLUMN: {"help": screen.grade_help()}},
            frame=table,
        ),
        f"{key}.caption": {
            "items": [lead, SOURCE_QUALITY_ROWS.format(n=f"{rows:,}")],
            "grade_help": screen.grade_help(),
            "full_rows": screen.TABLE_FULL_ROWS,
        },
    }


# --------------------------------------------------------------------------- 라인 그룹
def group_processes(source: calc_entry.CalcSource | None, available: Sequence[str]) -> list[str]:
    """「라인 그룹」 줄 · 설비 시나리오 견주기의 공정 차례 — 공용 표시순서(산출 결과 › 확보율 범위),
    규칙 밖은 받은 차례(이름 차례)로 뒤, 규칙이 깨졌으면 받은 차례 그대로."""
    if source is None or not available:
        return list(available)
    import pandas as pd

    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_SECUREMENT
    from capa_simulation.services.simulation_cache import (
        display_order_digest,
        get_display_ordered_values,
        get_prepared_display_order,
    )

    try:
        display_order = source.reference_tables["RQ_DISPLAY_ORDER"]
        return list(
            get_display_ordered_values(
                pd.DataFrame({"공정": list(available)}),
                display_order_digest(display_order),
                PAGE_CALCULATION,
                TAB_SECUREMENT,
                _display_order=get_prepared_display_order(display_order),
            )
        )
    except BOOTSTRAP_ERRORS:
        return list(available)


def process_group_blocks(database: str, processes: Sequence[str]) -> dict[str, Any]:
    """라인 그룹 덩이 — 표 · 제목 줄 · 고르기 · 목록 밖 표지(지금 `render_process_group_editor` 의
    Admin 자리)."""
    from capa_simulation.api.static_capa_view import process_labels
    from capa_simulation.auth import request_context
    from capa_simulation.components import process_group_editor as screen
    from capa_simulation.components.profile_caption import profile_version_caption
    from capa_simulation.components.saved_note import note_placeholder
    from capa_simulation.persistence.cache import load_global_process_group
    from capa_simulation.services.process_group import (
        PROCESS_GROUP_COLUMNS,
        PROCESS_GROUP_LABEL,
        PROCESS_GROUPS,
        process_group_editor_frame,
    )

    profile = load_global_process_group(database)
    heading: dict[str, Any] = {
        "title": "직접 편집",
        "caption": caption_text(profile_version_caption(profile, empty=screen.PROCESS_GROUP_EMPTY)),
        "version": int(profile.version),
        "save": screen.PROCESS_GROUP_SAVE_LABEL,
        "save_help": screen.ADMIN_SAVE_HELP,
        "placeholder": note_placeholder("DEMO_MOLD 를 PKG 로"),
        "read_only": not request_context.screen_allowed("home.settings"),
        "options": list(PROCESS_GROUPS),
        "absent_help": screen.ADMIN_ABSENT_PROCESS_GROUP_HELP,
        "empty": screen.ADMIN_NO_PROCESS_CAPTION if not processes else None,
    }
    if not processes:
        return {f"{VIEW}/process_group.heading": heading}
    table, outside = process_group_editor_frame(profile.assignments, list(processes))
    names = [str(name) for name in table[PROCESS_GROUP_COLUMNS[0]]]
    base_format = process_labels(database).unique_format_func(names)
    absent = set(outside)
    heading["texts"] = [
        f"{base_format(name)}{screen.ADMIN_ABSENT_MARK if name in absent else ''}" for name in names
    ]
    return {
        f"{VIEW}/process_group.table": _table(
            [(PROCESS_GROUP_COLUMNS[0], "공정"), (PROCESS_GROUP_COLUMNS[1], PROCESS_GROUP_LABEL)],
            _frame_rows(table, list(PROCESS_GROUP_COLUMNS)),
            extra={PROCESS_GROUP_COLUMNS[1]: {"options": list(PROCESS_GROUPS)}},
        ),
        f"{VIEW}/process_group.heading": heading,
    }


def save_process_group(database: str, body: Mapping[str, Any]) -> dict[str, Any]:
    """라인 그룹 저장 — 벽은 HOME 설정과 같은 `home.settings`(저장소 표지)."""
    import pandas as pd

    from capa_simulation.components import process_group_editor as screen
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence._sql_helpers import ProfileVersionConflict
    from capa_simulation.persistence.cache import (
        clear_global_process_group_cache,
        get_scenario_repository,
        load_global_process_group,
    )
    from capa_simulation.services.process_group import (
        PROCESS_GROUP_COLUMNS,
        ProcessGroupDuplicateError,
        assignments_from_editor,
        process_group_duplicate_message,
        same_process_groups,
    )

    expected = _expected(body)
    rows = body.get("rows")
    if not isinstance(rows, list):
        raise AdminError(422, "bad_rows", "표 줄이 목록이 아닙니다.")
    edited = pd.DataFrame(
        [(list(row) + [None, None])[:2] for row in rows if isinstance(row, list)],
        columns=list(PROCESS_GROUP_COLUMNS),
    )
    note = str(body.get("note") or "").strip()
    profile = load_global_process_group(database)
    try:
        assignments = assignments_from_editor(edited)
        if (
            profile.version > 0
            and expected == profile.version
            and same_process_groups(assignments, profile.assignments)
        ):
            return {"saved": False, "message": screen.PROCESS_GROUP_UNCHANGED_MESSAGE}
        saved = get_scenario_repository(database).replace_global_process_group(
            assignments, source=note or screen.DEFAULT_SOURCE, expected_version=expected
        )
    except ProfileVersionConflict as exc:
        clear_global_process_group_cache()
        raise AdminError(409, "version_conflict", bootstrap_error_message(exc)) from exc
    except ProcessGroupDuplicateError as exc:
        raise AdminError(422, "invalid", process_group_duplicate_message(list(exc.names))) from exc
    except BOOTSTRAP_ERRORS as exc:
        raise AdminError(422, "invalid", bootstrap_error_message(exc)) from exc
    clear_global_process_group_cache()
    return {
        "saved": True,
        "version": int(saved.version),
        "message": screen.PROCESS_GROUP_SAVED_MESSAGE,
    }


# --------------------------------------------------------------------------- 부하 예외
def production_lock_reason() -> str | None:
    """C-DEP 운영 자리의 실제 개발자에게만 여는 쓰기의 잠금 까닭 — 지금
    `sso_identity.production_write_lock_reason` 와 같은 판정(신원은 요청 칸)."""
    from capa_simulation.auth import grades
    from capa_simulation.components.sso_identity import NOT_PRODUCTION_REASON
    from capa_simulation.extra_process_intake import production_place

    if not production_place():
        return NOT_PRODUCTION_REASON
    if not admin_walls.real_developer():
        return grades.refusal_text("admin.area")
    return None


def route_exception_blocks(
    database: str, source: calc_entry.CalcSource | None, labels: Any
) -> dict[str, Any]:
    """부하 예외 덩이 — 상태 줄 · 산식마다 고르기 · 저장 잠금 · 판 이력 표."""
    from capa_simulation.components import route_load_exception_admin as screen
    from capa_simulation.persistence.cache import (
        get_scenario_repository,
        load_global_route_load_exceptions,
    )
    from capa_simulation.services.frame_contracts import scalar_match_key
    from capa_simulation.services.route_load_exceptions import ROUTE_LOAD_FORMULAS

    profile = load_global_route_load_exceptions(database)
    processes: list[str] = []
    if source is not None:
        frame = source.reference_tables.get("RQ_REQB")
        if frame is not None:
            processes = sorted(frame["공정"].dropna().astype(str).unique().tolist())
    present = {scalar_match_key(name): name for name in reversed(processes)}
    lock = production_lock_reason()
    formulas = []
    for formula, formula_label in ROUTE_LOAD_FORMULAS.items():
        declared = [process for process, kind in profile.entries if kind == formula]
        picked = [present.get(scalar_match_key(name), name) for name in declared]
        names, present_keys = screen.option_names(processes, picked)
        texts = screen.option_texts(names, labels=labels, present_keys=present_keys)
        formulas.append(
            {
                "id": formula,
                "label": formula_label,
                "options": [{"value": name, "text": texts[name]} for name in names],
                "picked": picked,
            }
        )
    history = screen.history_frame(
        get_scenario_repository(database).load_route_load_exceptions(), labels
    )
    return {
        f"{VIEW}/route_exceptions": {
            "status": screen.status_line(profile),
            "seq": int(profile.seq),
            "lock": lock,
            "pick_help": screen.PICK_HELP,
            "save": screen.SAVE_LABEL,
            "save_help": screen.SAVE_HELP,
            "formulas": formulas,
        },
        **(
            {
                f"{VIEW}/route_exceptions.history": _table(
                    [(name, name) for name in screen.HISTORY_COLUMNS],
                    _frame_rows(history, list(screen.HISTORY_COLUMNS)),
                    frame=history,
                )
            }
            if not history.empty
            else {}
        ),
    }


def save_route_exceptions(database: str, body: Mapping[str, Any]) -> dict[str, Any]:
    """부하 예외 저장 — 잠금 다시 판정 · 두 산식 겹침 거절 · 판 대조(`expected_seq`)."""
    from capa_simulation.components import route_load_exception_admin as screen
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.cache import (
        clear_global_route_load_exceptions_cache,
        get_scenario_repository,
    )
    from capa_simulation.persistence.route_load_exception_store import (
        RouteLoadExceptionMoved,
        RouteLoadExceptionUnchanged,
    )

    lock = production_lock_reason()
    if lock is not None:
        raise AdminError(403, "locked", lock)
    seq = body.get("expected_seq")
    if not isinstance(seq, int) or isinstance(seq, bool):
        raise AdminError(422, "expected_missing", EXPECTED_MISSING)
    picks = body.get("picks")
    if not isinstance(picks, dict):
        raise AdminError(422, "bad_picks", "고른 공정이 없습니다.")
    try:
        entries = screen._entries(
            {str(key): [str(v) for v in value] for key, value in picks.items()}
        )
    except ValueError as exc:
        raise AdminError(422, "two_formulas", bootstrap_error_message(exc)) from exc
    try:
        saved = get_scenario_repository(database).append_route_load_exceptions(
            expected_seq=seq,
            entries=entries,
            applied_by=admin_walls._loginid(),
            source_place=screen.SOURCE_PLACE,
        )
    except RouteLoadExceptionUnchanged:
        return {"saved": False, "message": screen.UNCHANGED_MESSAGE}
    except RouteLoadExceptionMoved as exc:
        clear_global_route_load_exceptions_cache()
        raise AdminError(409, "moved", screen.MOVED_MESSAGE.format(seq=exc.current)) from exc
    except (ValueError, *BOOTSTRAP_ERRORS) as exc:
        raise AdminError(422, "invalid", bootstrap_error_message(exc)) from exc
    clear_global_route_load_exceptions_cache()
    return {
        "saved": True,
        "seq": int(saved.seq),
        "message": screen.SAVED_MESSAGE.format(seq=saved.seq),
    }


# --------------------------------------------------------------------------- 부대공정
def extra_process_blocks(database: str) -> dict[str, Any]:
    """부대공정 덩이 — 상태 줄 · 단추 잠금 · 판 이력 표 · 양식 파일 이름 · `EP-*` 알림.

    앱 작성 편집기 · 받은 판 · S3 Drive 가져오기는 다음 웨이브 몫이다(진입 단추만 잠긴 채 선다)."""
    from capa_simulation.components import extra_process_admin as screen
    from capa_simulation.persistence.cache import get_scenario_repository

    repository = get_scenario_repository(database)
    state = repository.load_extra_process_state()
    lock = production_lock_reason()
    resume = state.off and state.latest_content is not None
    nothing = state.active is None and not resume
    history = screen.history_frame(state, screen._base_labels(repository, state))
    latest = state.latest_content
    template_name = (
        screen.BLANK_TEMPLATE_FILE
        if latest is None or latest.sha256 is None
        else screen.TEMPLATE_FILE.format(version=latest.version_no)
    )
    blocks: dict[str, Any] = {
        f"{VIEW}/extra_process": {
            "status": screen.status_line(state, None),
            "lock": lock,
            "seq": int(state.last_seq),
            "toggle": {
                "action": "resume" if resume else "off",
                "label": screen.RESUME_LABEL if resume else screen.OFF_LABEL,
                "icon": "play_arrow" if resume else "power_settings_new",
                "disabled": lock is not None or nothing,
                "help": lock
                or (
                    screen.NOTHING_TO_TOGGLE
                    if nothing
                    else screen.RESUME_HELP
                    if resume
                    else screen.OFF_HELP
                ),
            },
            "download": {
                "label": screen.DOWNLOAD_LABEL,
                "help": screen.DOWNLOAD_HELP,
                "file": template_name,
            },
            "entry": extra_entry_text(lock),
        },
        "_ep": extra_process_alerts(repository, state if lock is None else None),
    }
    if not history.empty:
        blocks[f"{VIEW}/extra_process.history"] = _table(
            [(name, name) for name in screen.HISTORY_COLUMNS],
            _frame_rows(history, list(screen.HISTORY_COLUMNS)),
            frame=history,
        )
    return blocks


def extra_entry_text(lock: str | None) -> dict[str, Any]:
    """앱 작성 편집기 진입 단추 글 — 지금 `extra_process_editor.render_entry` 의 단추."""
    from capa_simulation.components import extra_process_editor as editor

    return {
        "label": editor.OPEN_LABEL,
        "icon": "edit_note",
        "disabled": True,
        "help": lock or editor.OPEN_HELP,
    }


def extra_process_alerts(repository: Any, state: Any) -> list[dict[str, Any]]:
    """`EP-03` · `EP-04`(공식버전에서 뺀 · 건너뛴) · `EP-05` · `EP-06` · `EP-02`(S3 Drive) — 지금
    `_report_official_outcomes` · `_report_remote_state` 의 몸(잠긴 회차는 `state` 가 None)."""
    from capa_simulation import alerts
    from capa_simulation.components import extra_process_admin as screen
    from capa_simulation.extra_process_intake import installed_sink, installed_source, pending_write
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.services.extra_process_merge import OUTCOME_DROPPED, OUTCOME_GRADUATED
    from capa_simulation.services.korean_particle import (
        with_direction_particle,
        with_object_particle,
        with_subject_particle,
    )

    tab = "부대공정"
    out: list[dict[str, Any]] = []
    release_no: int | None = None
    records: tuple[Any, ...] = ()
    try:
        release = repository.latest_official_release()
        if release is not None:
            release_no = release.release_no
            records = repository.load_scenario_extra_process(release.scenario_id)
    except BOOTSTRAP_ERRORS:
        records = ()
    scope = {"official": release_no}
    for code, outcome, head, tail in (
        (
            "EP-03",
            OUTCOME_DROPPED,
            "뺀 부대공정",
            "판을 고쳐 다시 놓거나 부대공정 얹기로 다시 맞추세요",
        ),
        (
            "EP-04",
            OUTCOME_GRADUATED,
            "BDQ 에 같은 이름이 생겨 건너뛴 부대공정",
            "판에서 그 공정을 지워 다시 놓으세요",
        ),
    ):
        picked = [item for item in records if item.outcome == outcome]
        names = sorted({item.process_name for item in picked})
        note = alerts.state_note(
            code,
            scope=scope,
            content=names or None,
            active=bool(names),
            text=f"공식 v{release_no} 에서 {head} {len(names)}개",
            full=(
                f"최신 공식버전(v{release_no})에서 {head} {len(names)}개 — "
                + "; ".join(
                    f"{item.process_name} {item.rule or ''} {item.reason or ''}".strip()
                    for item in picked
                )
                + f". {tail}."
            ),
            tab=tab,
            pageless=True,
        )
        out.append(_note(note, tab=tab))
    sink = installed_sink()
    active = None if state is None else state.active
    unwritten = False if state is None else pending_write(state)
    found = False if sink is None else unwritten
    pending = found is not False
    last = None if isinstance(found, bool) else found
    version = None if active is None else active.version_no
    name = f"판 {version}"
    why = (
        "아직 쓰지 않음"
        if last is None
        else f"{last.result_label}"
        + (f" — {last.stage} {last.reason or ''}".rstrip() if last.stage else "")
    )
    out.append(
        _note(
            alerts.state_note(
                "EP-05",
                scope={"version": version},
                content=None if not pending or last is None else [last.seq, last.result],
                active=pending,
                text=f"부대공정 {with_object_particle(name)} S3 Drive 에 쓰지 못함 · {why}",
                full=(
                    f"「이 리비전 값을 새 판으로」 로 만든 {with_subject_particle(name)} "
                    f"S3 Drive 의 current.zip 에 아직 없습니다({why}). 적용하지 않은 파일이 "
                    "놓여 있으면 치운 뒤 "
                    "「S3 에 다시 쓰기」 를 누르세요. 다음 등록 · 자동 갱신은 DB 의 "
                    f"{with_direction_particle(name)} 돕니다."
                ),
                tab=tab,
                pageless=True,
            ),
            tab=tab,
        )
    )
    source = installed_source()
    drift = sink is None and source is not None and unwritten is not False
    on_drive = screen._drive_version(state) if drift and state is not None else None
    out.append(
        _note(
            alerts.state_note(
                "EP-06",
                scope={"version": version},
                content=None if not drift else [on_drive],
                active=drift,
                text=(
                    f"S3 Drive 파일은 판 {on_drive} 그대로 — 양식 내려받기로 새 판을 받아 놓으세요"
                    if on_drive is not None
                    else "S3 Drive 에 적용한 파일이 없음 — 양식 내려받기로 새 판을 받아 놓으세요"
                ),
                full=(
                    f"「이 리비전 값을 새 판으로」 로 만든 {with_subject_particle(name)} "
                    "S3 Drive 에 없습니다(앱은 S3 Drive 파일을 덮지 않습니다). 「양식 내려받기」 "
                    "로 받은 CSV 여섯 장을 열어 다시 저장하지 않고 그대로 S3 Drive "
                    "extra_process 에 놓고 「S3 Drive 에서 가져오기」 를 누르면 풀립니다 — 다시 "
                    "저장했으면 00_info.csv 의 판을 1 올려 놓고 "
                    "적용합니다. 다음 등록 · 자동 갱신은 DB 의 "
                    f"{with_direction_particle(name)} 돕니다."
                ),
                tab=tab,
                pageless=True,
            ),
            tab=tab,
        )
    )
    # EP-02(가져오지 않은 새 파일)는 원천 머리 보기(S3 HEAD — 세션 5분 띄움)라 새 서버에서는 아직
    # 보지 않는다 — 원천이 없으면 지금 화면도 조건 없음이다.
    out.append(
        _note(
            alerts.state_note(
                "EP-02",
                scope=None,
                content=None,
                active=False,
                text="S3 Drive 에 가져오지 않은 부대공정 파일이 있음",
                full=(
                    "S3 Drive extra_process 의 CSV 여섯 장이 적용한 판 · 앱이 쓴 파일과 다릅니다 — "
                    "가져와 검사한 뒤 적용하세요."
                ),
                tab=tab,
                pageless=True,
            ),
            tab=tab,
        )
    )
    return out


def extra_template(database: str) -> tuple[str, bytes]:
    """양식 ZIP — 마지막 내용 판(없으면 빈 양식). 지금 `_template_bytes` 와 같은 규칙(세션 메모
    없음)."""
    from capa_simulation.components import extra_process_admin as screen
    from capa_simulation.persistence.cache import get_scenario_repository
    from capa_simulation.services.extra_process_pack import pack_to_zip, read_pack_zip, template_zip

    repository = get_scenario_repository(database)
    latest = repository.load_extra_process_state().latest_content
    if latest is None or latest.sha256 is None:
        return screen.BLANK_TEMPLATE_FILE, template_zip()
    reading = read_pack_zip(repository.load_extra_process_content(latest.sha256))
    if reading.pack is None:
        return screen.BLANK_TEMPLATE_FILE, template_zip()
    return screen.TEMPLATE_FILE.format(version=latest.version_no), pack_to_zip(reading.pack)


def toggle_extra_process(database: str, action: str, body: Mapping[str, Any]) -> dict[str, Any]:
    """끄기 · 다시 켜기 — 잠금 다시 판정 · 판 대조(`expected_seq`)."""
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.persistence.cache import get_scenario_repository
    from capa_simulation.persistence.extra_process_store import ExtraProcessMoved

    lock = production_lock_reason()
    if lock is not None:
        raise AdminError(403, "locked", lock)
    seq = body.get("expected_seq")
    if not isinstance(seq, int) or isinstance(seq, bool):
        raise AdminError(422, "expected_missing", EXPECTED_MISSING)
    repository = get_scenario_repository(database)
    who = admin_walls._loginid()
    try:
        if action == "resume":
            after = repository.resume_extra_process(expected_seq=seq, applied_by=who)
            active = after.active
            message = f"부대공정 판 {None if active is None else active.version_no} 다시 켬"
        else:
            repository.turn_off_extra_process(expected_seq=seq, applied_by=who)
            message = "부대공정 판 끔 — 다음 등록부터 빠집니다"
    except (ExtraProcessMoved, ValueError) as exc:
        raise AdminError(409, "moved", bootstrap_error_message(exc)) from exc
    return {"saved": True, "message": message}


# --------------------------------------------------------------------------- 공지
def notice_block() -> dict[str, Any]:
    """공지 덩이 — 서 있는 공지 카드 · 끝 시각 기본값 · 글 상한."""
    from capa_simulation import notice_board

    moment = notice_board.now_kst()
    standing = notice_board.current(moment)
    seed = admin_walls.seed_value(notice_board.default_until(moment))
    return {
        f"{VIEW}/notice": {
            "standing": (
                None
                if standing is None
                else {
                    "id": standing.id,
                    "text": standing.text,
                    "stamp": notice_board.stamp_line(standing),
                }
            ),
            "default_until": seed["until"],
            # 끝 시각 칸 심기 — 심은 끝(날짜까지)과 이 묶음의 지금. 칸이 손대지 않은
            # 기본값 그대로이고 그 기본값이 지났으면 화면이 새 기본값으로 다시 심는다(지금
            # `render_notice_admin` 앞머리).
            "default_seed": seed["seed"],
            "now": moment.isoformat(),
            "limit": notice_board.TEXT_LIMIT,
            "step_minutes": notice_board.ROUND_MINUTES,
            "text_label": "공지 글",
            "until_label": "끝 시각",
            "send": "보내기",
            "withdraw": "거두기",
            "confirm_title": "공지 보내기",
            "cancel": "취소",
        }
    }


# --------------------------------------------------------------------------- 화면 값 묶음
def tab_labels() -> list[str]:
    """안쪽 탭 이름 — 지금 화면의 차례(기록 탭은 감사 기록이 켜진 서버의 실제 개발자만)."""
    from capa_simulation.audit import recorder as audit_recorder
    from capa_simulation.navigation import (
        ADMIN_AREA_LOG_TAB,
        ADMIN_AREA_NOTICE_TAB,
        ADMIN_AREA_ROUTE_EXCEPTION_TAB,
        ADMIN_AREA_TABS,
    )

    shows_log = audit_recorder.enabled() and admin_walls.real_developer()
    return [
        *ADMIN_AREA_TABS,
        *([ADMIN_AREA_LOG_TAB] if shows_log else []),
        ADMIN_AREA_ROUTE_EXCEPTION_TAB,
        ADMIN_AREA_NOTICE_TAB,
    ]


def _tab_item(raw: str) -> dict[str, str]:
    """탭 라벨 하나를 이름 · 아이콘으로(새 화면은 아이콘 글꼴로 그린다)."""
    found = _ICON_HEAD.match(raw)
    if found is None:
        return {"label": raw, "icon": ""}
    return {"label": raw[found.end() :], "icon": found.group("icon")}


# 탭마다 읽지 못한 때의 「데이터 Error」 마크 알림 짧은 글(지금 탭 몸이 render_data_error 에 넘기는
# text) ·
# 「그 화면으로」 가 그 탭을 여는가(지금 Proc Rename · 표시순서 관리는 tab 을 넘기지 않는다).
TAB_FAILURES: Final = {
    "Proc Rename": ("공정 표시명을 읽지 못했습니다", False),
    "표시순서 관리": ("표시순서를 읽지 못했습니다", False),
    "원천 품질": ("원천 품질을 읽지 못했습니다", True),
    "부대공정": ("부대공정 판을 읽지 못했습니다", True),
    "라인 그룹": ("라인 그룹을 읽지 못했습니다", True),
    "부하 예외": ("부하 예외 선언을 읽지 못했습니다", True),
}
# DB 를 못 열어 멈추는 회차(지금 화면 `get_scenario_repository` 실패) — DB 를 쓰는 탭 모두 같은 글.
DATABASE_FAILURE_TEXT: Final = "Admin Area 를 준비하지 못했습니다(시뮬레이션 DB)"


def tab_failure(label: str, message: str, *, text: str, with_tab: bool) -> dict[str, Any]:
    """그 탭을 읽지 못한 표지 — 탭 안 「데이터 Error」 마크(`MARK_LABEL`)와 Admin 코드 `AD-07` 사건
    알림(지금
    `render_data_error(code="AD-07")`). 화면은 열린 탭의 것만 마크를 세우고 알린다(닫힌 탭은 그
    회차에 알리지
    않는다 — UI-NTF-08)."""
    from capa_simulation.api.react_words import data_error_note
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT
    from capa_simulation.components.state_alerts import tab_name

    name = tab_name(label) if with_tab else ""
    note = _note(data_error_note(message, code="AD-07", tab=name, text=text), tab=name)
    return {
        "code": "AD-07",
        "mark": MARK_LABEL,
        "next": MARK_NEXT,
        "message": message,
        "note": note,
    }


def blocks(database: str) -> dict[str, Any]:
    """화면 값 묶음 전부(탭 안 덩이 포함) — 한 요청에 싣는다(원천 품질 · 부대공정은 가볍다). 탭을
    읽지 못하면
    그 탭 덩이 대신 `tab_errors` 에 그 탭 표지(AD-07)를 싣는다 — 다른 탭 · 공지는 그대로 선다."""
    from capa_simulation.api.static_capa_view import process_labels
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.cache import get_scenario_repository

    head = _head_blocks()
    try:
        get_scenario_repository(database)
    except BOOTSTRAP_ERRORS as exc:
        message = bootstrap_error_message(exc)
        return {
            **head,
            **notice_block(),
            f"{VIEW}/tab_errors": {
                label: tab_failure(label, message, text=DATABASE_FAILURE_TEXT, with_tab=True)
                for label in TAB_FAILURES
            },
            f"{VIEW}/alerts": {"items": []},
        }
    failures: dict[str, Any] = {}

    def guarded(label: str, build: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        try:
            return build()
        except BOOTSTRAP_ERRORS as exc:
            text, with_tab = TAB_FAILURES[label]
            failures[label] = tab_failure(
                label, bootstrap_error_message(exc), text=text, with_tab=with_tab
            )
            return {}

    try:
        source = _open_source()
    except BOOTSTRAP_ERRORS:
        # 공정 목록은 안내 · 편집 보조일 뿐이라 활성 리비전을 못 읽어도 탭을 멈추지 않는다(지금
        # 화면과 같다).
        source = None
    available: list[str] = []
    if source is not None:
        try:
            available = sorted(
                source.reference_tables["RQ_MODULE"]["공정"]
                .astype("string")
                .str.strip()
                .dropna()
                .unique()
                .tolist()
            )
        except (KeyError, *BOOTSTRAP_ERRORS):
            available = []
    labels = process_labels(database)
    shared = shared_alerts()

    out: dict[str, Any] = dict(head)
    rename = guarded("Proc Rename", lambda: process_rename_blocks(database, available))
    order = guarded("표시순서 관리", lambda: display_order_blocks(database))
    extra = guarded("부대공정", lambda: extra_process_blocks(database))
    ad06, ad05, ep = rename.pop("_ad06", None), order.pop("_ad05", None), extra.pop("_ep", [])
    out.update(rename)
    out.update(order)
    out.update(guarded("원천 품질", lambda: source_quality_blocks(database, source)))
    out.update(extra)
    out.update(
        guarded(
            "라인 그룹",
            lambda: process_group_blocks(database, group_processes(source, available)),
        )
    )
    out.update(guarded("부하 예외", lambda: route_exception_blocks(database, source, labels)))
    out.update(notice_block())
    if failures:
        out[f"{VIEW}/tab_errors"] = failures
    # 알림 덩이 — 지금 화면은 열린 탭의 알림만 그 회차에 낸다(닫힌 탭은 `open_tab_name` 이 None).
    out[f"{VIEW}/alerts"] = {"items": [*shared, *([ad06] if ad06 is not None else [])]}
    out[f"{VIEW}@표시순서 관리/alerts"] = {
        "items": [*shared, *([ad05] if ad05 is not None else [])]
    }
    out[f"{VIEW}@부대공정/alerts"] = {"items": [*shared, *ep]}
    return out


def _head_blocks() -> dict[str, Any]:
    """제목 · 동작 결과 알림 코드 · 탭 줄 — DB 를 못 열어도 선다."""
    from capa_simulation import alerts

    return {
        f"{VIEW}/title": {"items": [TITLE]},
        # 동작 결과 알림(flash) 코드 — 성공 · 안내 · 경고 · 실패가 알림창 · Alarm 으로 간다(지금
        # `flash.queue_flash` 와 같은 등록부 코드).
        f"{VIEW}/flash": {
            kind: {"code": code, "level": alerts.spec(code).level}
            for kind, code in alerts.FLASH_CODES.items()
        },
        f"{VIEW}/tabs": {"items": [_tab_item(label) for label in tab_labels()]},
    }


# --------------------------------------------------------------------------- 창구
def _refuse(error: AdminError) -> JSONResponse:
    from capa_simulation.api.app import refusal

    if error.data is None:
        return refusal(error.status, error.code, error.message)
    return JSONResponse(
        {
            "data": error.data,
            "alerts": [],
            "versions": {},
            "error": error.code,
            "message": error.message,
        },
        status_code=error.status,
    )


def _reply(data: Any, *, status: int = 200) -> JSONResponse:
    from capa_simulation.api.app import envelope

    return envelope(data, status=status)


def view_route(request: Request) -> JSONResponse:
    """GET /views/admin-area — 화면 값 묶음(잠겼으면 403)."""
    from capa_simulation.api.app import served_meta

    try:
        _require_open()
        database = _database()
        data = {"blocks": blocks(database), "meta": {**served_meta(), "period": None}}
    except AdminError as error:
        return _refuse(error)
    except calc_entry.SourceError as error:
        return _refuse(AdminError(error.status, error.code, error.message))
    return _reply(data)


async def _body(request: Request) -> dict[str, Any]:
    raw = await request.body()
    if len(raw) > BODY_LIMIT:
        raise AdminError(413, "too_large", "보낸 내용이 너무 큽니다.")
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except ValueError as error:
        raise AdminError(422, "bad_json", "본문이 JSON 이 아닙니다.") from error
    if not isinstance(value, dict):
        raise AdminError(422, "bad_json", "본문이 JSON 객체가 아닙니다.")
    return value


def _write_route(work: Callable[[str, Mapping[str, Any]], dict[str, Any]]) -> Callable[..., Any]:
    """쓰기 창구 한 벌 — 본문을 읽고 잠금을 본 뒤 저장소 일을 스레드 풀 일꾼 하나에서 돌린다."""

    async def route(request: Request) -> JSONResponse:
        from capa_simulation.auth import grades

        try:
            body = await _body(request)
            _require_open_write()
            database = _database()
            data = await run_in_threadpool(work, database, body)
        except AdminError as error:
            return _refuse(error)
        except calc_entry.SourceError as error:
            return _refuse(AdminError(error.status, error.code, error.message))
        except grades.REFUSALS as error:
            _code, message = refusal_parts(error)
            code = "signed_out" if isinstance(error, grades.SignInEnded) else "grade_denied"
            return _refuse(AdminError(403, code, message))
        return _reply(data)

    return route


def _fixable(error: AdminError) -> bool:
    """사용자가 고칠 수 있는 거절인가 — 거절 코드가 `FIXABLE_REFUSALS` 이고, 검사 실패
    (`invalid`)는 입력 검사가 낸 것(ValueError · KeyError · TypeError)일 때만. 저장소가 쓰지 못한
    회차(DB 잠김 · 읽기 실패 — OSError · duckdb.Error · RuntimeError)는 고칠 입력이 없어 4xx
    그대로다(지금 화면은 둘 다 같은 거절 상자)."""
    if error.code not in FIXABLE_REFUSALS:
        return False
    cause = error.__cause__
    return cause is None or isinstance(cause, (ValueError, KeyError, TypeError))


def _refusable(
    work: Callable[[str, Mapping[str, Any]], dict[str, Any]],
) -> Callable[[str, Mapping[str, Any]], dict[str, Any]]:
    """저장 · 붙여넣기의 고칠 수 있는 거절(`_fixable`)을 200 + `refused` 로 바꾼다 — 쓰지
    않았다(`saved` 거짓). 글은 거절 글 그대로(`message` · `refused.message`), 본디 상태 코드는
    `refused.status`."""

    def run(database: str, body: Mapping[str, Any]) -> dict[str, Any]:
        try:
            return work(database, body)
        except AdminError as error:
            if not _fixable(error):
                raise
            return {
                "saved": False,
                "message": error.message,
                "refused": {"code": error.code, "message": error.message, "status": error.status},
            }

    run.__name__ = getattr(work, "__name__", "refusable")
    return run


def _file_route(work: Callable[[str], tuple[str, bytes]], media: str) -> Callable[..., Any]:
    def route(request: Request) -> Response:
        try:
            _require_open()
            name, body = work(_database())
        except AdminError as error:
            return _refuse(error)
        except calc_entry.SourceError as error:
            return _refuse(AdminError(error.status, error.code, error.message))
        return Response(
            body,
            media_type=media,
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )

    return route


def _outcome(outcome: admin_walls.Outcome) -> dict[str, Any]:
    if not outcome.ok and outcome.fixable:
        # 공지 글 거부(빈 글 · 너무 긴 글 · 지난 끝 시각 — `notice_board.NoticeInvalid`)는
        # 사용자가 고칠 수 있는 거절이라 다른 저장 거절과 같은 200 + `refused` 다(`_refusable`) —
        # 지금 화면은 글 상자 아래 거절 상자만 세우고, 새 화면 콘솔에 요청 실패 줄이 남지 않는다.
        # 지난 기본값을 새로 심은 값(`renewed`)은 봉투에 그대로 싣는다.
        return {
            "saved": False,
            "message": outcome.message,
            "level": outcome.level,
            "refused": {"code": "invalid", "message": outcome.message, "status": outcome.status},
            **(outcome.data or {}),
        }
    if not outcome.ok and outcome.status != 200:
        raise AdminError(outcome.status, outcome.level, outcome.message, outcome.data)
    return {
        "saved": outcome.ok,
        "message": outcome.message,
        "level": outcome.level,
        **(outcome.data or {}),
    }


def _walled(work: Callable[[], admin_walls.Outcome]) -> dict[str, Any]:
    try:
        return _outcome(work())
    except admin_walls.WallRefused as refused:
        raise AdminError(403, "not_admin", refused.message) from refused


def _notice_check(_database: str, body: Mapping[str, Any]) -> dict[str, Any]:
    raw = str(body.get("text") or "")
    try:
        clock = dt.time.fromisoformat(str(body.get("until") or ""))
    except ValueError as error:
        raise AdminError(422, "bad_until", "끝 시각을 읽지 못했습니다") from error
    seeded = str(body.get("seed") or "")
    return _walled(lambda: admin_walls.check_notice(raw, clock, seeded))


def _notice_send(_database: str, body: Mapping[str, Any]) -> dict[str, Any]:
    return _walled(
        lambda: admin_walls.send_notice(
            str(body.get("text") or ""),
            str(body.get("until") or ""),
            str(body.get("expected") or ""),
        )
    )


def _notice_withdraw(_database: str, body: Mapping[str, Any]) -> dict[str, Any]:
    return _walled(lambda: admin_walls.withdraw_notice(str(body.get("id") or "")))


def routes() -> list[Route]:
    """`api/app.py` 가 꽂는 Admin Area 창구들."""
    return [
        Route("/views/admin-area", view_route, methods=["GET"]),
        Route(
            "/admin/process-rename", _write_route(_refusable(save_process_rename)), methods=["PUT"]
        ),
        Route(
            "/admin/process-rename/paste",
            _write_route(_refusable(paste_process_rename)),
            methods=["POST"],
        ),
        Route(
            "/admin/process-rename.csv",
            _file_route(process_rename_csv, "text/csv; charset=utf-8"),
            methods=["GET"],
        ),
        Route(
            "/admin/display-order", _write_route(_refusable(save_display_order)), methods=["PUT"]
        ),
        Route(
            "/admin/display-order/paste",
            _write_route(_refusable(paste_display_order)),
            methods=["POST"],
        ),
        Route(
            "/admin/display-order.csv",
            _file_route(display_order_csv, "text/csv; charset=utf-8"),
            methods=["GET"],
        ),
        Route(
            "/admin/process-group", _write_route(_refusable(save_process_group)), methods=["PUT"]
        ),
        Route("/admin/route-exceptions", _write_route(save_route_exceptions), methods=["POST"]),
        Route(
            "/admin/extra-process/template.zip",
            _file_route(extra_template, "application/zip"),
            methods=["GET"],
        ),
        Route(
            "/admin/extra-process/off",
            _write_route(lambda db, body: toggle_extra_process(db, "off", body)),
            methods=["POST"],
        ),
        Route(
            "/admin/extra-process/resume",
            _write_route(lambda db, body: toggle_extra_process(db, "resume", body)),
            methods=["POST"],
        ),
        Route("/admin/notice/check", _write_route(_notice_check), methods=["POST"]),
        Route("/admin/notice", _write_route(_notice_send), methods=["POST"]),
        Route("/admin/notice/withdraw", _write_route(_notice_withdraw), methods=["POST"]),
    ]
