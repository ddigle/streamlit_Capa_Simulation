# Purpose: 새 화면(React) 단추 이름 — 지금 앱과 같은 글이던 이름 가운데 새 화면에서 낱말 표대로
# 바꾼 것과, 지금 앱과 함께 쓰는 글에 그 이름을 갈아 끼우는 길.

"""새 화면 단추 이름(2026-12-13 보드 D0-WHEN W-WORDS 나 — 앞 보드 낱말 표의 있는 단추 이름 바꿈).

낱말 표(`docs/design_principles.md` 4장 · P-14)에서 맞음 받은 있는 단추 이름 바꿈을 새 화면에만
입힌다 — 지금 앱(Streamlit) 화면 · 상수는 그대로다. 낱말마다 아래 한 덩이 · 한 커밋이라(P-14
「따로 되돌릴 수 있게」) 「하나 더」 확인에서 한 낱말을 빼면 그 커밋만 되돌린다. 덩이가 빈 낱말은
지금 이름 그대로다.

N-2(「처음 상태로」 → 「편집 취소」)는 Space 저장 줄에 이미 입혔다. 2026-12-14 보드는 두 카드를
더했다 — MA-WORDS ④(산출 결과 「내려받기 ▾」 메뉴 안 CSV 항목은 「CSV」)와 MB-RESET(새 화면의
「…초기화」 넷은 N-5 「지우기」 — 얹은 것을 걷는다는 낱말, 모두 나). 이것도 줄마다 아래 한 덩이 ·
한 커밋이다.

- `RENAMED` — 지금 앱과 함께 쓰는 글(새 화면 판 Guide · 붙여넣기 거부 글 · 알림 · 등급 거절 글)의
  옛 이름 → 새 이름.
- `react_words` — 그 글에 남은 옛 이름을 새 이름으로 갈아 끼운다(UI-CON-02 — 이름을 바꾸면 그
  이름을 가리키던 글도 함께).
- `react_note` · `data_error_note` — 지금 앱이 짓는 알림 표지가 새 화면 창구를 나갈 때 그 글을 갈아
  끼우는 한 곳(판정은 원문으로 끝낸 뒤).
- 낱말 덩이가 새 서버 창구에 싣는 이름 상수(지금 앱 공용 부품의 같은 이름 상수 대신).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from capa_simulation.alerts import AlertNote
    from capa_simulation.components.data_error_mark import ErrorGoto

# 옛 이름 → 새 이름. 아래 낱말 덩이가 채운다.
RENAMED: Final[dict[str, str]] = {}


def react_words(text: str) -> str:
    """지금 앱과 함께 쓰는 글의 옛 단추 이름을 새 화면 이름으로 — 긴 이름부터 갈아 끼운다
    (「CSV 양식 다운로드」 가 「양식 다운로드」 보다 먼저)."""
    for old in sorted(RENAMED, key=len, reverse=True):
        text = text.replace(old, RENAMED[old])
    return text


# 글이 새 화면 단추를 가리키는 지금 앱 알림 — 공식버전 없음(보관본만 남은 갈래는 보관함 단추를
# 가리킨다). 어느 화면이 내도 같은 줄이라 새 화면 창구는 모두 이 한 곳을 지난다.
SHARED_NOTE_CODES: Final = frozenset({"SC-01"})


def react_note(note: AlertNote) -> AlertNote:
    """지금 앱이 지은 알림 표지의 짧은 글 · 전문을 새 화면 이름으로(`SHARED_NOTE_CODES` 만).

    빈 상태 · `SC-01` 판정은 원문 대조(`page_bootstrap.empty_state`)라 글을 먼저 바꾸면 빗나간다 —
    판정이 끝난 표지에만 건다. 지문 · id 는 원문에서 나와 그대로다."""
    if note.get("code") not in SHARED_NOTE_CODES:
        return note
    out = note.copy()
    if "short" in out:
        out["short"] = react_words(out["short"])
    if "full" in out:
        out["full"] = react_words(out["full"])
    return out


def data_error_note(
    message: str,
    *,
    code: str,
    tab: str = "",
    text: str | None = None,
    goto: ErrorGoto | None = None,
) -> AlertNote:
    """새 화면 창구의 「데이터 Error」 · 빈 상태 알림 — 지금 앱 `data_error_mark.data_error_note` 가
    원문으로 갈래를 고른 뒤 `react_note` 를 건다. 새 서버 창구는 이것만 부른다."""
    from capa_simulation.components.data_error_mark import data_error_note as shared

    return react_note(shared(message, code=code, tab=tab, text=text, goto=goto))


# ---------------------------------------------------------------- N-1 한 걸음 거꾸로는 「되돌리기」
# 「실행 취소」 를 걷는다 — Space 섬 낱말 깃발 `words`(도구 줄 · 단축키 판 · 보내기 칩 풍선, 창구
# `api/space_editor` ISLAND_FLAGS)와 저장 줄 「편집 취소」 풍선(`api/space_draft` CANCEL_HELP).
RENAMED["실행 취소"] = "되돌리기"

# ---------------------------------------------------------------- N-7 파일은 「내려받기 · 올리기」
# 「다운로드 · 업로드」 를 걷는다 — CSV 단추 두 이름은 지금 앱 `components.table_toolbar` 의
# 같은 이름 상수 대신 새 서버 창구가 싣는 글이다. 붙여넣기 거부 글이 가리키는 「CSV 양식
# 다운로드」 · 「다운로드 양식」 도 함께(「내려받은 양식」 — 이름이 아닌 꼴).
CSV_DOWNLOAD_LABEL: Final = "CSV 내려받기"
CSV_TEMPLATE_LABEL: Final = "CSV 양식 내려받기"
RENAMED.update(
    {
        "CSV 양식 다운로드": CSV_TEMPLATE_LABEL,
        "CSV 다운로드": CSV_DOWNLOAD_LABEL,
        "양식 다운로드": "양식 내려받기",
        "다운로드 양식": "내려받은 양식",
        "CSV 파일 업로드": "CSV 파일 올리기",
    }
)

# ---------------------------------------------------------------- N-9 고른 것을 풂은 「선택 해제」
# 「선택 풀기」 를 걷는다 — 고른 줄 띠 단추(설비 마스터 · 공용 띠 LocalBar)는 화면 글이다.
RENAMED["선택 풀기"] = "선택 해제"

# -------------------------------- MA-WORDS ④ 메뉴 안 CSV 항목은 「CSV」
# 산출 결과 표 제목 줄 「내려받기 ▾」 메뉴 안 CSV 항목 — 메뉴 이름이 이미 「내려받기」 라
# 항목은 형식 이름만이다(Static 대비 일정 「내려받기 ▾」 메뉴의 「CSV」 와 같은 이름). 메뉴 밖
# 홑 단추(시트 엑셀이 없는 탭) · 제외 목록 단추는 `CSV_DOWNLOAD_LABEL` 그대로다. Guide 는
# 산출 결과 짝 목록이 갈아 끼운다.
CSV_MENU_ITEM_LABEL: Final = "CSV"

# -------------------------------- MB-RESET ① 표 조건 카드는 「필터 지우기」
# 산출 결과 소요대수 · 기준 정보 「표 조건」 카드의 거름을 걷는 단추(N-5). Guide 는 두 화면 짝
# 목록이 갈아 끼운다 — 「필터 초기화」 는 「호기 필터 초기화」(② — 따로 되돌림)의 한 토막이고 Admin
# 접속 · 작업 기록 카드(새 화면에 없는 카드)도 같은 이름이라 `RENAMED` 에 두지 않는다.
FILTER_CLEAR_LABEL: Final = "필터 지우기"

# -------------------------------- MB-RESET ② 가용설비 GAP 은 「호기 필터 지우기」
# Static 대비 일정 「설비 조회 조건」 카드의 호기 필터 컬럼 · 값을 모두 걷는 단추(N-5).
UNIT_FILTER_CLEAR_LABEL: Final = "호기 필터 지우기"
RENAMED["호기 필터 초기화"] = UNIT_FILTER_CLEAR_LABEL

# -------------------------------- MB-RESET ③ 월별 확보율 기준은 「입력 지우기」
# 저장된 주차별 가용설비 입력을 모두 걷는 단추 · 그 확인 창 제목 · 창 안 확정 단추(N-5).
INPUT_CLEAR_LABEL: Final = "입력 지우기"
RENAMED["입력 초기화"] = INPUT_CLEAR_LABEL

# -------------------------------- MB-RESET ④ 시나리오 등록은 「선택 해제 · 입력 지우기」
# 시나리오 관리 등록(DB 조회) 목록 고름을 풀고 등록 칸에 친 값을 걷는 단추(「선택 해제」 N-9 ·
# 「지우기」 N-5).
REGISTER_RESET_LABEL: Final = "선택 해제 · 입력 지우기"
RENAMED["선택 해제 · 폼 초기화"] = REGISTER_RESET_LABEL

# -------------------------------- 공정 고르기 판은 화면마다 같은 이름 · 같은 단추
# HOME 공정 필터 팝업의 「선택 공정 적용」 은 새 화면에서 다른 화면 판과 같은 「적용」 이다.
# Guide 는 여러 화면에서 그 단추를 가리키므로 어느 판의 「적용」 인지 자리까지 적는다(Guide 의
# 「칸 → 단추」 꼴. HOME 짝 목록이 판 안을 풀어 적는다).
RENAMED["선택 공정 적용"] = "공정 필터 → 적용"

# -------------------------------- Capa 시나리오 보관함에서 꺼내는 것은 「되살리기」
# 설비 시나리오 보관함과 같은 말이다 — 같은 화면의 「이 리비전으로 되돌리기」 는 앞 리비전으로
# 돌아가는 일이라 그대로다. 「되돌리기」 는 다른 자리(N-1)에서도 쓰는 말이라 보관함을 가리키는
# 꼴만 갈아 끼우고, 줄이 갈린 Guide 자리는 시나리오 관리 짝 목록이 맡는다. 공식버전 없음 알림은
# `react_note`, 등급 거절 글은 시나리오 관리 창구의 거절 길이 이 표를 지난다.
ARCHIVE_RESTORE_LABEL: Final = "되살리기"
RENAMED.update(
    {
        "「보관함」 › 「되돌리기」": f"「보관함」 › 「{ARCHIVE_RESTORE_LABEL}」",
        "「보관함」 에서 「되돌리기」": f"「보관함」 에서 「{ARCHIVE_RESTORE_LABEL}」",
        "보관함 **되돌리기**": f"보관함 **{ARCHIVE_RESTORE_LABEL}**",
        "보관본만 있음 · 되돌리기는": f"보관본만 있음 · {ARCHIVE_RESTORE_LABEL}는",
        "보관본 되돌리기는": f"보관본 {ARCHIVE_RESTORE_LABEL}는",
        "보관 · 되돌리기 · 리비전 이름": f"보관 · {ARCHIVE_RESTORE_LABEL} · 리비전 이름",
        "목록으로 되돌렸거나": "되살렸거나",
        "시나리오를 보관하거나 되돌릴": "시나리오를 보관하거나 되살릴",
    }
)
