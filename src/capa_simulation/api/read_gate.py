# Purpose: 새 서버 읽기 창구의 등급 거절을 쓰기 거절과 같은 감사 한 줄로 남기는 판정 한 곳을 둔다.

"""막힌 읽기 감사(2026-12-02 끝 검토 R6 (가) — 나중 물음 L34 · 설계 api A5 권장 「남긴다」).

지금 앱은 등급 밖 화면 · 탭 · 창을 그리지 않아(「안 그리면 안 감」 —
`grade_ui.stop_unless`) 막힌 읽기가 값을 내보내지 않았다. 새 서버의 GET 은 주소만 알면
불리므로 등급으로 막은 읽기(창 열기 · 양식 CSV · Admin 읽기 · 탭 값 GET · 숨긴 구현 중 화면 ·
잠긴 Admin Guide)도 쓰기 거절과 같은 꼴로 감사 한 줄을 남긴다 — 등급 모자람은
`authz_fail_grade`(동작 · 필요한 등급 · 지금 등급), 로그인 끝남은 `authz_fail_signin`(동작 ·
까닭). 줄은 `grades.require` 가 남기므로 저장소 벽 · 쓰기 창구 앞 거절
(`write_gate.grade_refusal`)과 사건 이름 · 칸이 같다. 거절 한 번 = 감사 한 줄.

- 이 모듈은 판정과 기록만 한다. 응답(상태 · 코드 · 글)은 창구가 앞 판 그대로 낸다 — 읽기 거절의 글은
  「저장하지 않았습니다」 꼴(`write_gate.refusal_parts`)이 아니라 그 창구의 멈춤 · 거절 글이다.
- 막을지는 화면 판정(`request_context.screen_allowed` — 「이 등급으로 보기」(R4) 동안은 보는
  등급)이고, 줄은
  실제 등급으로만 남긴다(`grades.require` — 미리 보기를 보지 않는다. 설계 api 5-3 「읽기 벽은
  실제 등급으로 본다」). 그래서 미리 보기로만 막힌 읽기는 거절하되 줄이 없다(막힌 사람이 없다 —
  쓰기 쪽 `write_gate.screen_refusal` 과 같은 갈래).
- 화면 꼴을 고르는 판정(읽기 전용 · 단추 숨김 · 탭 · 메뉴 거름)은 거절이 아니라서 기록 없는
  `request_context.screen_allowed` 그대로다. 화면은 등급 밖 탭 · 메뉴를 세우지 않으므로 평소
  쓰임에서는 이 줄이 생기지 않고, 주소 · 기억된 값으로 등급 밖 자리를 부른 때에만 선다.
"""

from __future__ import annotations


def refused(action: str) -> bool:
    """그 동작을 할 수 없으면 감사 한 줄을 남기고 참, 할 수 있으면 거짓(줄 없음).

    막을지는 앞 판과 같은 판정(`request_context.screen_allowed`)이 정하고, 막을 때만 같은 사람을
    `grades.require` 로 다시 보아 그 줄(등급 · 로그인 끝남)을 남긴다 — 줄의 꼴이 쓰기 거절과 한
    곳에서 나온다."""
    from capa_simulation.auth import grades, request_context

    if request_context.screen_allowed(action):
        return False
    try:
        grades.require(action)
    except grades.REFUSALS:
        pass
    return True
