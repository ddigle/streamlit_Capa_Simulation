# Purpose: 사내에 가는 문서가 일하는 쪽과 그쪽과의 일을 「사외」 꼴로 다시 쓰지 않는지 지킨다.

"""사내에 가는 문서에서 일하는 쪽은 「정본 개발 에이전트」 로 쓴다.

규칙의 정본은 AGENTS 10-1 사내 규칙 절(정본 개발 에이전트가 사내행 문서를 쓸 때)과 런북 0장
끝(사내 에이전트가 말하고 쓸 때)이고 결정은 `docs/records/decisions.md` 「운영·배포」 의
2026-11-17 · 2026-12-01 · 2026-12-02(S3) 줄이다. 막는 꼴은 둘이다.

- 일하는 쪽 꼴(`WORKER_FORMS`) — 개발하고 배포를 만들고 리뷰를 받아 고치는 쪽을 「사외」 로
  부르는 꼴(「사외가」 · 「사외 세션」 …). 바꿀 말은 「정본 개발 에이전트」.
- 소통 꼴(`COMMUNICATION_FORMS`) — 그쪽과의 일(리뷰를 옮겨 전함 · 요청 · 물음)에서 「사외」 를
  받는 쪽으로 삼는 꼴. 머리(「사외로 · 사외에 · 사외 쪽에 · 사외 측에」 …) 하나와 줄기 표
  하나를 곱한다. 바꿀 말은 「정본 개발 에이전트에게 전한다 · 요청한다」.

「사외」 낱말을 통째로 막지 않는다. 장소 · 환경 뜻(사외 저장소 · 사외(`origin/main`) · 사외
합성 표본), 도구가 찍는 장소 뜻 글을 옮긴 것(「사외에서 지워진 파일」), 리뷰 칸 이름(「사외
요청」 · `사외요청`)은 그대로다. 도구 · 화면의 소통 글은 이미 「정본 개발 에이전트」 꼴이라
옮겨도 걸리지 않는다. 보안 · 장소 뜻의 「…로 나가지 않는다」 는 「사내 밖으로」 로 쓴다.

글과 꼴을 모두 자모로 풀어(NFD) 앞부분으로 맞댄다. 그래서 줄기 「보내」 하나가 보냅니다 ·
보낸다 · 보냈다 · 보낼 · 보냄을, 「전하」 가 전합니다 · 전할까요를 덮는다 — 활용형을 낱자로 따로
두지 않는다. 받침 없는 짧은 줄기(「가」)는 같다 · 강 · 갖 까지 덮으므로 두지 않고 활용한 꼴
(「가는 · 간다」)로 둔다. 한 꼴의 자모가 다른 꼴 안에 들어 있으면 한 자리에서 두 줄이 나므로
그런 짝을 두지 않는다(`test_no_form_is_contained_in_another`). 문서는 줄을 접으므로 꼴 안의
띄어쓰기는 줄바꿈 · 들여쓰기도 받는다.

대상은 사내에 가는 문서(`INTERNAL_DOCUMENTS` — 런북 · 두 환경 절차 · 모듈 지침서 · 동료
안내서 · `CLAUDE.md` 와 그 절이 있는 장 파일, 담당자가 첫 지시를 복사해 가는 안내서 HTML 판)다.
검사는 글을 받아 어긋남 목록을 내는 함수(`violations`) 하나다 — 지금 문서가 모두 빈 목록이고, 옛
꼴을 끼워 넣으면 잡힌다.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
# 사내에 가는 문서 — 사내 배포 에이전트 · 모듈 담당자 에이전트 · 담당자가 읽는다. 안내서 HTML 판은
# 담당자가 첫 지시를 복사해 가는 자리다.
INTERNAL_DOCUMENTS = (
    "docs/internal_update_runbook.md",
    "docs/dual_env_workflow.md",
    "docs/module_guide.md",
    "docs/module_colleague_guide.md",
    "CLAUDE.md",
    # CLAUDE.md 의 명령 · 아키텍처 · 상태·캐시 · SQL · 발표 자료 절이 있는 장 파일 —
    # 사내 세션도 그 절을 읽는다.
    "docs/rules/00-purpose-header.md",
    "docs/rules/02-runtime-and-verification.md",
    "docs/rules/05-state-cache-invariants.md",
    "docs/rules/10-local-files-security.md",
    "docs/rules/16-layers-and-boundaries.md",
    "site/module-guide/index.html",
)
NEW_TERM = "정본 개발 에이전트"
COMMUNICATION_TERM = f"{NEW_TERM}에게 전한다 · 요청한다"
# 일하는 쪽을 가리키는 꼴. 장소 뜻이 걸리면 「사외 저장소」 처럼 장소를 밝혀 쓴다. 「사외로 내」 는
# 자모로 맞대어 낸다 · 냅니다 · 내는도 덮는다.
WORKER_FORMS = (
    "사외 에이전트",
    "사외 세션",
    "사외가",
    "사외는",
    "사외에게",
    "사외도",
    "사외만",
    "사외로는",
    "사외로 내",
    "사외로 옮긴",
    "사외 몫",
    "사외 메모",
    "사외 대화",
    "사외 리뷰",
    "사외 판단",
)
# 그쪽과의 일을 「사외」 로 보내는 꼴 — 머리 × 줄기. 줄기는 자모 앞부분으로 맞대므로 받침 없는
# 줄기 하나가 ㄴ · ㄹ · ㅁ · ㅂ · ㅆ 받침 활용(보낸 · 보낼 · 보냄 · 보냅 · 보냈)을 덮는다. 「알리」
# 가 옛 일하는 쪽 꼴 「사외에 알린」 도 덮는다.
_COMMUNICATION_HEADS = (
    "사외로",
    "사외에",
    *(
        f"사외{gap}{side}{particle}"
        for side in ("쪽", "측")
        for gap in (" ", "")
        for particle in ("에", "으로")
    ),
)
_COMMUNICATION_STEMS = (
    "보내 전달 전하 전해 전송 공유 올리 올려 알리 알려 나가 넘기 넘겨"
    " 요청 문의 묻 물어 물으 닿 청하 청해 가는 간다 갑니 갈 갔"
).split()
COMMUNICATION_FORMS = (
    *(f"{head} {stem}" for head in _COMMUNICATION_HEADS for stem in _COMMUNICATION_STEMS),
    "사외 전달",
    "사외전달",
)
# 사용자가 짚은 꼴과 그 합니다체 — 사내 에이전트가 사용자에게 하는 말은 합니다체다. 하나라도
# 빠지면 규칙이 겨눈 말이 새어 나간다.
USER_NAMED_PHRASES = (
    "사외로 보낸다",
    "사외에 전달한다",
    "사외에 요청한다",
    "사외에 묻는다",
    "사외로 보냅니다",
    "사외에 전달합니다",
    "사외에 요청합니다",
    "사외에 묻습니다",
)
# 줄기 하나가 덮어야 하는 활용 · 머리 — 합니다체 · 과거 · 물음 · 쪽 · 측.
CONJUGATED_PHRASES = (
    "사외로 보내겠습니다",
    "사외에 전합니다",
    "사외에 전할까요?",
    "사외에 전했다",
    "사외에 알립니다",
    "사외에 알렸다",
    "사외에 알린 뒤",
    "사외로 올립니다",
    "사외에 올린다",
    "사외에 올려 둔다",
    "사외로 넘깁니다",
    "사외로 넘겼다",
    "사외로 나갑니다",
    "사외로 나갔다",
    "사외에 요청할까요?",
    "사외에 물었다",
    "사외에 물을 것",
    "사외에 닿는다",
    "사외로 가는 것",
    "사외로 갑니다",
    "사외에 청합니다",
    "사외에 공유합니다",
    "사외로 전송한다",
    "사외 쪽에 요청한다",
    "사외 쪽으로 보낸다",
    "사외쪽에 묻는다",
    "사외 측에 전달",
    "사외측에 전달합니다",
    "사외측으로 넘긴다",
)


def _decomposed(text: str) -> str:
    return unicodedata.normalize("NFD", text)


def _pattern(form: str) -> re.Pattern[str]:
    return re.compile(r"\s+".join(re.escape(_decomposed(word)) for word in form.split(" ")))


_PATTERNS = tuple((form, _pattern(form), NEW_TERM) for form in WORKER_FORMS) + tuple(
    (form, _pattern(form), COMMUNICATION_TERM) for form in COMMUNICATION_FORMS
)


def violations(name: str, text: str) -> list[str]:
    """`text` 에서 막는 꼴이 걸린 자리를 `<파일>:<줄>: …` 한 줄씩 낸다(줄 차례)."""
    decomposed = _decomposed(text)
    found: list[tuple[int, str, str]] = []
    for form, pattern, replacement in _PATTERNS:
        for match in pattern.finditer(decomposed):
            line = decomposed.count("\n", 0, match.start()) + 1
            found.append((line, form, replacement))
    return [
        f"{name}:{line}: 「{form}」 → 「{replacement}」 로 쓴다"
        for line, form, replacement in sorted(found)
    ]


@pytest.mark.parametrize("document", INTERNAL_DOCUMENTS)
def test_internal_documents_name_the_working_side_as_the_new_term(document: str) -> None:
    text = (PROJECT_ROOT / document).read_text(encoding="utf-8")

    found = violations(document, text)

    assert not found, (
        f"사내에 가는 문서가 일하는 쪽을 「사외」 로 부르거나 그쪽과의 일을 「사외」 로 보냅니다."
        f" 「{NEW_TERM}」 · 「{COMMUNICATION_TERM}」 로 씁니다"
        " — 장소 뜻이면 「사외 저장소」 처럼 장소를 밝히고, 보안 뜻(실데이터가 나가지 않는다)이면"
        " 「사내 밖으로」 로 쓰고, 리뷰 칸 「사외 요청」 · 도구가 찍는 장소 뜻 글은 그대로"
        " 둡니다:\n" + "\n".join(found)
    )


def test_no_form_is_contained_in_another() -> None:
    forms = WORKER_FORMS + COMMUNICATION_FORMS
    assert len(set(forms)) == len(forms)
    decomposed = {form: _decomposed(form) for form in forms}

    contained = [
        (inner, outer)
        for inner in forms
        for outer in forms
        if inner != outer and decomposed[inner] in decomposed[outer]
    ]

    assert contained == []


@pytest.mark.parametrize("form", WORKER_FORMS)
def test_each_worker_form_is_caught_with_its_line(form: str) -> None:
    text = f"머리\n\n앞 {form} 뒤\n"

    assert violations("doc.md", text) == [f"doc.md:3: 「{form}」 → 「{NEW_TERM}」 로 쓴다"]


@pytest.mark.parametrize("form", COMMUNICATION_FORMS)
def test_each_communication_form_is_caught_with_its_line(form: str) -> None:
    text = f"머리\n\n앞 {form} 뒤\n"

    assert violations("doc.md", text) == [
        f"doc.md:3: 「{form}」 → 「{COMMUNICATION_TERM}」 로 쓴다"
    ]


@pytest.mark.parametrize("phrase", USER_NAMED_PHRASES + CONJUGATED_PHRASES)
def test_the_phrases_the_user_named_and_their_conjugations_are_caught_once(phrase: str) -> None:
    assert len(violations("doc.md", f"리뷰를 {phrase}.\n")) == 1


@pytest.mark.parametrize(
    "form", [form for form in WORKER_FORMS + COMMUNICATION_FORMS if " " in form]
)
def test_a_form_folded_across_lines_is_caught_on_its_first_line(form: str) -> None:
    folded = form.replace(" ", "\n  ", 1)
    text = f"머리\n앞 {folded} 뒤\n"

    found = violations("doc.md", text)

    assert len(found) == 1 and found[0].startswith(f"doc.md:2: 「{form}」 → ")


def test_place_tool_and_review_field_forms_are_not_caught() -> None:
    text = "\n".join(
        (
            "이 저장소는 사외(개발 PC)와 사내(WebIDE) 두 곳에서 열린다.",
            "코어의 정본은 사외(`origin/main`)이고 사외 저장소에는 `modules/` 가 없다.",
            "고쳐야 할 것은 리뷰 「사외 요청」 으로 낸다 — 압축본 키는 `사외요청` 이다.",
            "적용기는 「사외에서 지워진 파일」 을 지운다.",
            "ZIP 은 사외에서 사외 `git ls-files` 로 만든다.",
            "사외 합성 표본으로 잰 수이고, 사외에는 합성 표본밖에 없다.",
            "사내 DB 를 밖으로 가져가는 길은 없다 — 모듈 없이 보면 사외와 같은 화면이다.",
            "실데이터 산출물은 사내 밖으로 나가지 않는다.",
            f"{NEW_TERM}가 고치고, {NEW_TERM}에게 알린다.",
            f"{NEW_TERM}에게 보내는 요청(리뷰 「사외 요청」 칸)으로 전한다.",
        )
    )

    assert violations("doc.md", text) == []
