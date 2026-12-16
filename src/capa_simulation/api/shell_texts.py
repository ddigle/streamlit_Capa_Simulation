# Purpose: React 판 바깥 틀 새 글 표 — 지금 탭 줄 · 알림 칸 글 표에 없는 새 앱 몫 글을 둔다.

"""React 바깥 틀 새 글 — 탭 줄(개편 shell-01 · shell-03 — 장부 F10) · Alarm 판 · 세션 띠.

지금 앱 파일(`components/page_tabs.py` · `components/alert_center.py`)은 고치지 않고 새 앱에만 있는
글은 여기 둔다. `scripts/export_shell_manifest.py` 가 지금 `page_tabs.TEXT` · `alert_center.TEXT`
에서 고른 글에 이 표들을 합쳐 껍데기 목록 `texts.tabs` · `texts.alarm` 으로 싣는다(열쇠가 지금 글과
겹치면 생성기가 멈춘다). 세션 띠 글(`SESSION_TEXT`)은 서버에 닿지 않을 때도 서야 해서 껍데기 목록이
아니라 `scripts/export_session_texts.py` 가 화면 생성물(`frontend/src/text/gen/session.ts`)로
싣는다 — 서버 답을 받지 못한 요청 하나의 글 둘(`lostRead` · `lostWrite`)과 그 가름(`READ_POSTS`),
앱 밖이 401 로 막은 요청의 화면 안 글(`loginEnded`)도 같다. 낱말은 이 한 곳에서 정한다(UI-TXT-06).
"""

from __future__ import annotations

from typing import Final

TAB_TEXT: Final[dict[str, str]] = {
    # 탭 상한(TAB-01)에서 닫을 후보 하나를 짚는 글(tab-limit (가) — 고정 · 지금 탭 · 주황 점 탭을
    # 뺀 가장 오래 안 본 탭). 후보 이름을 앞쪽에 두어 알림창 짧은 글(60자)이 끝을 잘라도 이름이
    # 남는다. 후보가 없으면(모두 점) 지금 글 `limit` 그대로.
    "limit_pick": (
        "탭은 {max}개까지 엽니다 — 오래 안 본 「{pick}」 탭을 닫고 「{label}」 화면을 열어 주세요."
    ),
    # 탭 오른쪽 누름 메뉴(close-many (가) — 고정 탭은 남고 「다른 탭」 은 누른 탭도 남김). 메뉴
    # 이름은 읽기 도구 몫이다.
    "menu": "{label} 탭 메뉴",
    "close_others": "다른 탭 모두 닫기",
    "close_all": "모두 닫기",
    # 적용 전 편집이 사라지는 탭 닫기를 묻는 앱 안 확인창 — 제목은 누른 이름(`close` ·
    # `close_others` · `close_all`)이고, 본문은 사라지는 것만, 단추는 결과를 말한다(× 의 이름
    # 「닫기」 와 갈리게).
    "lost": "적용하지 않은 편집이 사라집니다 — {list}",
    "discard": "버리고 닫기",
}

ALARM_TEXT: Final[dict[str, str]] = {
    # Alarm 판 거르기 줄의 공정 고르기(개편 views-14 — 공정을 고르면 그 공정이 걸린 줄만 남는다).
    # 고르기 이름은 읽기 도구 몫이고, 첫 선택지는 거르지 않음이다.
    "process_filter": "공정 거르기",
    "all_processes": "모든 공정",
}

SESSION_TEXT: Final[dict[str, str]] = {
    # 앞단이 오래 걸린 요청 하나를 끊었고(504 등 — 창구 머리 없는 5xx) 다시 물은 서버는 떠 있을
    # 때의 띠 글(장부 D3 — 새 앱 몫, 지금 앱에는 회차가 앞단에 끊기는 자리가 없다). 지금 재시작 ·
    # 기다림 띠와 같은 자리 · 같은 꼴이고, 단추는 그 화면 값을 다시 받는다(쓰기는 다시 보내지
    # 않는다).
    "cut": "응답이 오래 걸려 요청이 중간에 끊겼습니다 — 서버는 떠 있습니다.",
    "retry": "다시 시도",
    # 무거운 계산 문이 바쁨(503 busy)으로 거절한 화면 읽기를 다시 받기 상한까지 받지 못했을 때의 띠
    # 글(보드 7 (가) — 새 앱 몫). 다시 받는 동안은 서버 거절 글(`heavy_gate.BUSY_TEXT`)을 그대로
    # 싣고, 멈추면 이 글과 같은 「다시 시도」 단추(그 읽기만 다시 받는다).
    "busyStopped": "요청이 몰려 화면 값을 받지 못했습니다 — 서버는 떠 있습니다.",
    # 요청 하나가 서버 답을 받지 못했을 때(망 끊김 · 시간 초과 · 앞단이 대신 답한 5xx · 시작 임시
    # 응답) 그 요청을 보낸 자리의 글 — 브라우저 원문(「Failed to fetch」 등) 대신(화면 fetch 감싸개
    # `api/writeWatch`). 읽기도 「닿지 못함」 이라 단정하지 않는다 — 앞단이 끊은 요청은 서버가 떠
    # 있어 같은 때 띠가 「서버는 떠 있습니다」(`cut`)다. 쓰기는 서버가 받은 뒤 답만 끊겼을 수
    # 있어 저장 안 됨이라고 단정하지 않는다. 저장 · 적용 · 버리기 · 지우기 · 되돌리기를 한 낱말
    # 「반영」 으로 덮는다.
    "lostRead": "서버 답을 받지 못했습니다 — 잠시 뒤 다시 시도하세요.",
    "lostWrite": "서버 답을 받지 못해 반영됐는지 알 수 없습니다 — 다시 불러와 확인하세요.",
    # 앱 밖(인증 앞단 문지기)이 401 로 막은 요청을 보낸 자리의 글(Space 도면 자리 · Admin 거절
    # 상자 · 알림창). 까닭 · 하는 법의 긴 글은 같은 때 선 세션 띠에만 두고, 여기는 그 띠의 단추
    # 이름(`{label}` — 띠 갈래의 `label`)만 가리킨다(UI-TXT-07).
    "loginEnded": "로그인이 끝났습니다 — 위 띠의 「{label}」 단추를 누르세요.",
}

# 저장도 적용도 하지 않는 POST 창구 — 읽기 · 편집본 열기 · 고르기라 다시 보내도 저장본 · 적용이
# 그대로다. 답을 받지 못하면 `lostRead` 다. 여기 없는 쓰기는 모두 `lostWrite` 다(모르면 조심하는
# 쪽).
READ_POSTS: Final[tuple[str, ...]] = (
    "/admin/access-list/reread",
    "/admin/notice/check",
    "/equipment/drafts",
    "/equipment/drafts/{draft_id}/import/preview",
    "/equipment/drafts/{draft_id}/load",
    "/equipment/drafts/{draft_id}/new-unit/check",
    "/equipment/drafts/{draft_id}/new-unit/copy",
    "/equipment/manual-downtime/draft",
    "/grid-drafts",
    "/plan/workspaces",
    "/plan/workspaces/{ws}/grids/{table}",
    "/profiles/past-data/parse",
    "/reference-data/grids",
    "/scenario-mgmt/list",
    "/scenario-mgmt/register/catalog",
    "/scenario-mgmt/register/catalog/pick",
    "/scenario-mgmt/register/catalog/view",
    "/scenario-mgmt/register/csv/inspect",
    "/space/floors/{floor}/print-note",
    "/space/floors/{floor}/sheet-check",
    "/tools/qual-deadline",
)
