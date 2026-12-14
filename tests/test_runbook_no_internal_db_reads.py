# Purpose: 런북과 권한 템플릿이 사내 에이전트의 직접 확인 경계를 지키는지 본다.
# (개수 · 비율 · ok/ng · 앱 결과는 직접, BigDataQuery · 즉석 DB 열기 · 토큰은 금지)

"""런북 0장 — 사내 에이전트가 직접 확인하는 경계는 셋이다(2026-12-12 사용자 결정).

- **에이전트가 직접 한다** — (가) 출력이 개수 · ok/ng 뿐인 스크립트(사본 DB 를 `read_only` 로
  여는 것 포함 — 확인 묶음 `scripts/run_deploy_checks.py`) · (나) 앱이 산출한 결과 보기(사본 앱 ·
  새 화면 사본 서버 · 헤드리스 · 앱 API · 앱 화면 스크린샷).
- **그대로 금지** — BigDataQuery 조회 · 즉석 코드(`python -c` · `duckdb` 연결 · SQL)로 DB 날 내용을
  여는 것 · DB 날 값을 찍는 스크립트 · 토큰 · 비밀번호 · 키 · 운영 DB 쓰기.
- **사용자 손** — C-DEP 화면 · 자격 증명 줄(운영 DB 복사 · 버킷 사본 받기) · BigDataQuery 로그인 ·
  사내에서만 갈리는 손 확인 · 마지막 5분 확인.

검사는 런북 글을 받아 어긋남 목록을 내는 함수(`violations`) 하나다 — 지금 런북이 빈 목록이고, 막힌
꼴(BigDataQuery 줄 · 즉석 DB 열기 · 에이전트에게 토큰을 맡김 · 직접 줄을 에이전트가 침)을 끼워
넣으면 잡히며, 이제 열린 꼴(묶음 한 줄 · 사본 스크립트를 에이전트가 침)은 잡히지 않는다.

「직접 줄」 은 인자를 빠뜨리면 저장소 `data\\` 를 여는 단계 스크립트(`USER_ONLY`)를 저장소에서
부르는 줄과 버킷 명령이다 — 묶음이 사본 경로를 정해 부르므로 에이전트는 치지 않고, 런북이 줄을 줄
때는 사용자의 별도 PowerShell 창이다. 사용자가 치는 펜스와 본문 명령 줄에는 사내 값 꺾쇠
자리표(`$b = "<C-DEP 표의 CAPA_S3_BUCKET 값>"`)를 두지 않는다(런북 6-4 — 사내 값은 앞 줄
`Read-Host`).

권한 템플릿(`docs/internal_claude_settings.json`)은 같은 경계를 설정으로 건다 — 묶음 · 사본
스크립트는 allow, 직접 줄 · 버킷 명령 · 즉석 연결 꼴은 deny(사용자가 고정한 auto 모드는 allow 가
없어도 통과시킬 수 있다). 실데이터 · 사본 · 백업 폴더 읽기 막음은 그대로이고 그림 읽기 막음은
걷었다.
"""

import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUNBOOK = PROJECT_ROOT / "docs" / "internal_update_runbook.md"
DUAL_ENV = PROJECT_ROOT / "docs" / "dual_env_workflow.md"
TEMPLATE = PROJECT_ROOT / "docs" / "internal_claude_settings.json"
USER_WINDOW = "별도 PowerShell 창"
# 지문 대조를 부르는 판의 7장이 펜스를 두는 머리(런북 6-2 「새 화면 판 · 지문 도구」 가 정한다 —
# 7장은 배포마다 새로 쓰고, 부르지 않는 판에는 없다).
FINGERPRINT_PLACE = "**지문 대조 — L2**"
# 이번 7장이 그 머리를 싣지 않으면 마지막으로 펜스를 실은 판의 견본을 본다(test_fp_tools 와 같은
# 파일).
FINGERPRINT_SAMPLE = PROJECT_ROOT / "tests" / "fixtures" / "runbook_l2_fence.md"
# 운영 탐침(런북 7-45)이 못 가른 상태 검사를 사용자가 화면에서 보는 차례의 머리.
PROBE_UNSORTED = (
    "**탐침이 못 가른 때 — 사용자가 C-DEP 화면에서 보고 정본 개발 에이전트에게 직접 알린다**"
)
SHIPPED_SEVEN = "**이 절은 stamp `202611131000` 배포용이다.**"
BOUNDARY_WORDS = ("에이전트가 직접 한다", "그대로 금지", "사용자 손")
BUNDLE = "scripts/run_deploy_checks.py"
# 직접 줄을 에이전트가 치지 않는 스크립트 — 인자를 빠뜨리면 저장소 `data\` 를 열거나(8장은
# BigDataQuery 블록도) 자격 증명이 든다. 묶음이 사본 경로를 정해 부른다.
USER_ONLY = (
    "inspect_real_data_checks.py",
    "check_deploy_screens.py",
    "inspect_wf_division.py",
    "inspect_db_counts.py",
    "sync_object_storage.py",
)
# 에이전트가 치는 스크립트 — 묶음과, 사본만 받고 운영 자리를 스스로 거절하는 (가) · (나).
AGENT_SCRIPTS = (
    "run_deploy_checks.py",
    "inspect_revision_calculations.py",
    "benchmark_home.py",
    "benchmark_upeh_assumption.py",
    "inspect_source_csv.py",
    "run_web_server.py",
    "measure_web_server.py",
    "fp_screens.py",
    "fp_service.py",
    "fp_compare.py",
)
# 손 안 서버가 연 DB 를 스스로 거절하지 않아 칠 때마다 사람이 읽는 줄(allow 도 deny 도 아님).
ASKED = ("fp_api.py",)
DIRECT_CALL = re.compile(
    r"(?:uv run --no-sync python|python) scripts[\\/]("
    + "|".join(re.escape(name) for name in USER_ONLY)
    + r")"
)
DOES_NOT_OPEN = ("--check-summary", "--list")
# 화면 확인의 새 화면 판 — 저장소 꼴 줄이지만 저장소 밖 사본(`--web-data-dir`)만 받고 저장소 안은
# 스스로 거절한다(앱 결과 보기 — 경계 (나)). `--ui web` 이 첫 인자인 꼴만 에이전트 줄이다.
WEB_SCREENS = "check_deploy_screens.py --ui web"
# 즉석 코드로 DB 를 여는 꼴 — 누구에게 주든 런북 펜스에 두지 않는다.
AD_HOC = re.compile(
    r"import duckdb|from duckdb|duckdb\.connect|^duckdb\b|import bigdataquery|from bigdataquery"
)
COMMAND_FENCES = ("powershell", "bash", "")
# 에이전트가 치게 하는 꼴 — 직접 줄 펜스 곁에 있으면 안 된다.
AGENT_RUNS = ("백그라운드로 돌", "에이전트가 친다", "에이전트가 돌린다", "에이전트가 돌리고")
# `!` 로 주는 꼴(부정 「치지 않는다」 · 「아님」 은 걸리지 않는다).
BANG_GIVEN = re.compile(r"`! ?` ?(?:로|를) ?(?:준다|주고|친다|치고|붙여)|`!` 한 줄")
# 본문 안 실행 줄(백틱) — 스크립트를 부르는 꼴만 본다(이름만 든 백틱은 아니다).
INLINE_CALL = re.compile(r"`((?:uv run|& \$py|python)[^`]*)`")
WINDOWS = (USER_WINDOW, "별도 창", "사용자 창")
# 에이전트에게 토큰 · 비밀번호 · 키를 맡기는 글 — 「에이전트가 … 토큰 … 넣는다」 꼴.
TOKEN_TO_AGENT = re.compile(
    r"에이전트가[^.|\n]*?(?:토큰|비밀번호|자격 증명|키 글)[^.|\n]*?"
    r"(?:넣는다|친다|연다|읽는다|다룬다|받아 적는다|붙인다)"
)
# 사내 값(버킷 · 주소 · 프로필 · 계정 · 토큰 · 메일)을 가리키는 꺾쇠 자리표와 따옴표 안 꺾쇠.
IN_HOUSE_PLACEHOLDER = re.compile(
    r"<[^<>\n]*(?:버킷|주소|프로필|계정|토큰|비밀|메일|CAPA_S3|값)[^<>\n]*>"
)
QUOTED_PLACEHOLDER = re.compile(r"\"[^\"\n]*<[^<>\n]+>[^\"\n]*\"|'[^'\n]*<[^<>\n]+>[^'\n]*'")
CODE_SPAN = re.compile(r"`([^`\n]+)`")


def _chapter_seven_bounds(text: str) -> tuple[int, int]:
    begin = text.index("\n## 7. ")
    return begin, text.index("\n## 8. ", begin)


def general_text(text: str) -> str:
    """이미 나간 판의 7장(stamp `202611131000`)만 뗀다 — 다른 stamp 면 7장도 본다."""
    begin, end = _chapter_seven_bounds(text)
    if SHIPPED_SEVEN in text[begin:end]:
        return text[:begin] + text[end:]
    return text


def _section(text: str, start: str, end: str) -> str:
    begin = text.index(start)
    return text[begin : text.index(end, begin + len(start))]


def _pieces(text: str) -> list[tuple[str | None, str]]:
    """본문과 펜스 코드 블록을 차례대로 가른다 — `(펜스 언어 또는 None, 글)`."""
    pieces: list[tuple[str | None, str]] = []
    language: str | None = None
    current: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            pieces.append((language, "\n".join(current)))
            current = []
            language = stripped[3:].strip() if language is None else None
            continue
        current.append(line)
    pieces.append((language, "\n".join(current)))
    return pieces


def _direct_line(line: str) -> bool:
    """직접 줄 — 저장소에서 `USER_ONLY` 스크립트를 부르고 DB 를 열지 않는 두 꼴 · 새 화면 판이
    아니다."""
    return (
        bool(DIRECT_CALL.search(line))
        and not any(flag in line for flag in DOES_NOT_OPEN)
        and WEB_SCREENS not in line
    )


def _has_direct_line(block: str) -> bool:
    return any(_direct_line(line) for line in block.splitlines())


def _chunks(text: str) -> list[str]:
    """문단 · 글머리표 · 표 줄 하나하나 — 한 결정을 말하는 가장 작은 덩어리."""
    chunks: list[str] = []
    for part in text.split("\n\n"):
        for chunk in re.split(r"\n(?=\s*- )", part):
            rows = [line for line in chunk.splitlines() if line.startswith("|")]
            chunks.extend(rows if rows else [chunk])
    return chunks


def violations(text: str) -> list[str]:
    """런북 글에서 경계 밖의 일을 에이전트에게 맡기는 지시를 찾는다(어긋남 한 줄씩)."""
    text = general_text(text)
    found: list[str] = []
    for part in re.split(r"\n(?=#{2,4} )", text):
        pieces = _pieces(part)
        for index, (language, block) in enumerate(pieces):
            if language is None or language not in COMMAND_FENCES:
                continue
            if "bdq" in block:
                found.append(f"BigDataQuery 줄이 펜스에 있다: {block.strip()[:80]}")
            if IN_HOUSE_PLACEHOLDER.search(block):
                found.append(f"펜스에 사내 값 꺾쇠 자리표가 있다: {block.strip()[:80]}")
            if any(AD_HOC.search(line.strip()) for line in block.splitlines()):
                found.append(f"즉석 코드로 DB 를 여는 줄이 펜스에 있다: {block.strip()[:80]}")
            if not _has_direct_line(block):
                continue
            around = " ".join((pieces[index - 1][1] + " " + pieces[index + 1][1]).split())
            if USER_WINDOW not in around:
                found.append(f"직접 줄 펜스 곁에 「{USER_WINDOW}」 가 없다: {block.strip()[:80]}")
            for phrase in AGENT_RUNS:
                if phrase in around:
                    found.append(f"직접 줄 펜스 곁에 「{phrase}」: {block.strip()[:80]}")
            if BANG_GIVEN.search(around):
                found.append(f"직접 줄 펜스를 `!` 로 준다: {block.strip()[:80]}")
    prose = "\n".join(block for language, block in _pieces(text) if language is None)
    for chunk in _chunks(prose):
        flat = " ".join(chunk.split())
        if "--only bdq" in flat and "걷" not in flat:
            found.append(f"`--only bdq` 를 걷지 않은 글: {flat[:80]}")
        for span in CODE_SPAN.findall(flat):
            if IN_HOUSE_PLACEHOLDER.search(span) and QUOTED_PLACEHOLDER.search(span):
                found.append(f"본문 명령 줄의 따옴표 안에 사내 값 꺾쇠 자리표: {span[:80]}")
        if any(name in flat for name in USER_ONLY) and BANG_GIVEN.search(flat):
            found.append(f"직접 줄을 `!` 로 준다: {flat[:80]}")
        calls = [call for call in INLINE_CALL.findall(flat) if _direct_line(call)]
        if calls and not any(window in flat for window in WINDOWS):
            found.append(f"본문의 직접 줄에 사용자 창이 없다: {calls[0][:80]}")
        if any(AD_HOC.search(call) for call in INLINE_CALL.findall(flat)):
            found.append(f"본문에 즉석 코드로 DB 를 여는 줄: {flat[:80]}")
        if TOKEN_TO_AGENT.search(flat):
            found.append(f"에이전트에게 토큰 · 비밀번호를 맡긴다: {flat[:80]}")
    if re.search(r"^### 9-", text, re.MULTILINE):
        found.append("9장 탐색 절(`### 9-`)이 남았다")
    return found


def test_the_runbook_leaves_nothing_outside_the_boundary_to_the_agent() -> None:
    assert violations(RUNBOOK.read_text(encoding="utf-8")) == []


def test_the_net_catches_the_lines_that_stay_forbidden() -> None:
    """막힌 꼴 다섯 — 넣으면 하나씩 잡혀야 한다."""
    text = RUNBOOK.read_text(encoding="utf-8")
    gate = "### 4-4."
    background = (
        "에이전트가 백그라운드로 돌린다.\n\n```powershell\n"
        "uv run --no-sync python scripts/inspect_wf_division.py\n```\n\n"
    )
    in_four_three = text.replace(gate, background + gate, 1)
    anchor = "**a. 전 리비전 계산**"
    bang = text.replace(
        anchor, "막히면 `inspect_db_counts.py` 줄을 사용자에게 `!` 로 준다. " + anchor, 1
    )
    bdq = text.replace(
        gate,
        "```powershell\nuv run --no-sync python scripts/inspect_real_data_checks.py --only bdq"
        " --output $HOME/bdq.md\n```\n\n" + gate,
        1,
    )
    ad_hoc = text.replace(
        gate,
        '사본 수를 본다.\n\n```powershell\nuv run --no-sync python -c "import duckdb; '
        "print(duckdb.connect('x.duckdb', read_only=True).sql('select 1'))\"\n```\n\n" + gate,
        1,
    )
    token = text.replace(
        gate,
        "에이전트가 BigDataQuery 토큰을 C-DEP 「토큰 넣기」 칸에 넣는다.\n\n" + gate,
        1,
    )

    assert len({in_four_three, bang, bdq, ad_hoc, token, text}) == 6
    assert any("곁에" in line for line in violations(in_four_three))
    assert any("`!` 로 준다" in line for line in violations(bang))
    assert any("BigDataQuery" in line for line in violations(bdq))
    assert any("즉석 코드" in line for line in violations(ad_hoc))
    assert any("토큰" in line for line in violations(token))


def test_the_net_lets_the_agent_type_the_bundle_and_the_copy_scripts() -> None:
    """이제 열린 꼴 — 에이전트가 묶음 한 줄과 사본 스크립트를 백그라운드로 친다."""
    text = RUNBOOK.read_text(encoding="utf-8")
    gate = "### 4-4."
    opened = (
        "에이전트가 친다 — 백그라운드로 돌린다.\n\n```powershell\n"
        f"uv run --no-sync python {BUNDLE} --database x --equipment-database y "
        "--playwright-dir $HOME/pw --output $HOME\\deploy-checks.md\n"
        'uv run --no-sync python scripts/inspect_revision_calculations.py --database "$e2e\\data'
        '\\capa_simulation.duckdb" --output $HOME\\revisions.md\n```\n\n'
    )

    assert violations(text.replace(gate, opened + gate, 1)) == []


def test_the_net_catches_an_in_house_placeholder_put_back_into_6_4() -> None:
    """리뷰 202611131000 의 꼴 — `$b = "<C-DEP 표의 CAPA_S3_BUCKET 값>"` 을 6-4 펜스나 본문에 다시
    심으면 잡히고, 같은 자리의 `Read-Host` 꼴은 잡히지 않는다."""
    text = RUNBOOK.read_text(encoding="utf-8")
    asking = '$b = Read-Host "C-DEP 표의 CAPA_S3_BUCKET 값"'
    old = '$b = "<C-DEP 표의 CAPA_S3_BUCKET 값>"'
    opening = "```powershell\n"
    fence = text.index(opening + asking, text.index("## 6-4. ")) + len(opening)
    in_fence = text[:fence] + old + text[fence + len(asking) :]
    inline = text.replace(f"(`{asking}`)", f"(`{old}`)", 1)
    together = text.replace(
        f"```powershell\n{asking}\n```",
        f"```powershell\n{asking}\nuv run --no-sync python scripts/sync_object_storage.py"
        " --bucket $b doctor\n```",
        1,
    )

    assert in_fence != text and inline != text and together != text
    assert any("펜스에 사내 값 꺾쇠 자리표" in line for line in violations(in_fence))
    assert any("따옴표 안에 사내 값 꺾쇠 자리표" in line for line in violations(inline))
    assert not [line for line in violations(together) if "꺾쇠" in line]
    assert violations(text) == []


def test_a_new_chapter_seven_is_held_to_the_same_rules() -> None:
    """stamp 를 바꾼 7장도 같은 그물이다 — 옛 7-8 꼴(직접 줄을 `!` 로 차례로 · BigDataQuery 둘째
    줄)은 잡히고, 새 꼴(에이전트가 묶음을 치고 블록 하나만 다시 보는 직접 줄만 별도 창)은 잡히지
    않는다."""
    text = RUNBOOK.read_text(encoding="utf-8")
    begin, end = _chapter_seven_bounds(text)
    new_head = (
        "## 7. 이번 배포에서 사내가 따로 확인해야 하는 것\n\n"
        "**이 절은 stamp `209901010000` 배포용이다.**\n\n"
    )
    real_data = "uv run --no-sync python scripts/inspect_real_data_checks.py"
    old_style = (
        "### 7-8. 마지막\n\n아래 두 줄을 처음부터 사용자에게 준다 — 앞에 `! ` 를 붙여 차례로 친다 "
        "(`inspect_real_data_checks.py`).\n\n```powershell\n"
        f"{real_data} --output $HOME/real.md\n"
        f"{real_data} --only bdq --output $HOME/bdq.md\n"
        "```\n"
    )
    compliant = (
        "### 7-0. 차례\n\n사용자 손 2개 · 대략 10분.\n\n"
        "| 차례 | 확인자 |\n|---|---|\n| 1 | 에이전트(확인 묶음) · 백그라운드 |\n\n"
        "### 7-8. 마지막\n\n에이전트가 저장소 뿌리에서 묶음을 친다(6-2).\n\n"
        f"```powershell\nuv run --no-sync python {BUNDLE} --database x --equipment-database y "
        "--playwright-dir $HOME/pw --output $HOME\\deploy-checks.md\n```\n\n"
        "블록 하나만 다시 보는 직접 줄은 사용자가 Claude 밖의 별도 PowerShell 창에서 친다"
        "(`!` 아님 — 0장).\n\n"
        f"```powershell\n{real_data} --only equipment --output $HOME/equipment.md\n```\n"
    )
    rewritten = text[: begin + 1] + new_head + old_style + text[end:]
    clean = text[: begin + 1] + new_head + compliant + text[end:]

    found = violations(rewritten)
    assert any("BigDataQuery" in line for line in found), found
    assert any("「별도 PowerShell 창」 가 없다" in line for line in found), found
    assert any("`!` 로 준다" in line for line in found), found
    inline_wf = (
        "\n\n이 줄도 처음부터 준다 — `uv run --no-sync python scripts/inspect_wf_division.py`.\n"
    )
    assert any("본문의 직접 줄" in line for line in violations(rewritten + inline_wf))
    assert violations(clean) == []


def test_the_bigdataquery_block_is_withdrawn_from_chapter_eight() -> None:
    text = general_text(RUNBOOK.read_text(encoding="utf-8"))
    chapter_eight = _section(text, "## 8. 실데이터 확인", "### 8-0.")
    row = next(line for line in chapter_eight.splitlines() if line.startswith("| 8-5 | `bdq` |"))

    assert "걷음" in row and "부르지 않는다" in row
    assert "부르지 않는다" in _section(text, "### 8-5. `bdq`", "### 8-9.")


def test_the_exploration_chapter_stays_withdrawn_and_the_app_result_count_is_back() -> None:
    """9장(즉석 코드 탐색)은 걷은 채이고, 앱 결과 보기(옛 B 대행)는 B 표지 `@a` 로 돌아왔다."""
    text = general_text(RUNBOOK.read_text(encoding="utf-8"))
    chapter_nine = _section(text, "## 9. ", "## 10. ")

    assert "걷음" in chapter_nine
    assert not [language for language, _ in _pieces(chapter_nine) if language is not None]
    assert "[Opus 구간" not in chapter_nine
    order = _section(text, "**압축본 줄 — 이 차례로**", "**B 세는 법**")
    assert "`탐색`" not in order
    assert "u<u> a<a>" in order
    counting = " ".join(_section(text, "**B 세는 법**", "**칸 완결성 자가 점검").split())
    assert "`@a`" in counting and "`@ua`" in counting
    assert "**d. 앱 결과 보기 — 7장 B 의 에이전트 몫**" in text


def test_chapter_zero_and_the_workflow_state_the_boundary_and_asking_first() -> None:
    text = general_text(RUNBOOK.read_text(encoding="utf-8"))
    chapter_zero = " ".join(_section(text, "## 0. ", "## 0-1. ").split())
    dual_env = " ".join(DUAL_ENV.read_text(encoding="utf-8").split())

    for document in (chapter_zero, dual_env):
        for word in BOUNDARY_WORDS:
            assert word in document, word
        assert "`scripts/run_deploy_checks.py`" in document
        for forbidden in (
            "BigDataQuery 조회를 Claude 가 직접",
            "즉석 코드",
            "토큰 · 비밀번호 · 키",
        ):
            assert forbidden in document, forbidden
        assert "사용자에게 먼저 요청" in document or "먼저 묻기" in document
        assert "쉬운 말" in document and "사용자 승인 <YYYY-MM-DD>" in document
    assert USER_WINDOW in chapter_zero and "`!` 로 치지 않는다" in chapter_zero
    assert "운영 DB(저장소 `data\\`) 자체에 쓰기" in chapter_zero
    assert "마지막 5분 확인(로그인 · HOME · 시나리오 하나)" in chapter_zero


def test_the_bundle_line_is_the_agents_and_carries_the_agreed_arguments() -> None:
    """6-2 가 묶음의 정본 자리다 — 에이전트가 저장소 뿌리에서 친다. 인자는 세 갈래가 함께 쓰는
    이름 그대로이고, 칸 세부는 `--list` 가 찍는 대로라 런북에 옮기지 않는다."""
    text = RUNBOOK.read_text(encoding="utf-8")
    screens = _section(text, "## 6-2. ", "## 6-3. ")
    fences = [block for language, block in _pieces(screens) if language == "powershell"]
    [bundle] = [block.strip() for block in fences if "--database" in block and BUNDLE in block]

    assert "**에이전트가 저장소 뿌리에서 친다**" in screens
    for argument in (
        "--database ",
        "--equipment-database ",
        "--playwright-dir $HOME/pw",
        "--output $HOME\\deploy-checks.md",
    ):
        assert argument in bundle, argument
    assert any(block.strip().endswith(f"{BUNDLE} --list") for block in fences)
    assert "`--steps <키>,<키>`" in screens and "`--list` 가 찍는 대로" in screens
    eight = _section(text, "### 8-0. ", "### 8-1. ")
    assert BUNDLE in eight and "**8-2(`legacy`)도 묶음 단계다**" in eight


def test_the_copy_check_line_the_agent_types_opens_no_database() -> None:
    """6-3 3) 은 경로만 찍는다 — 에이전트가 한 호출에 `PYTHONPATH` 와 함께 친다."""
    text = RUNBOOK.read_text(encoding="utf-8")
    section = _section(text, "### 3) 사본이 맞는지", "### 4)")
    fences = [block for language, block in _pieces(section) if language is not None]

    assert len(fences) == 1
    [line] = [line for line in fences[0].splitlines() if line.strip()]
    assert line.startswith('$env:PYTHONPATH = "$e2e\\src"; & $py -c "')
    assert "duckdb" not in line and "DUCKDB_PATH" in line
    assert "**에이전트가**" in section


def _rule_matches(rule: str, command: str) -> bool:
    """권한 규칙 맞춤 — 끝의 `:*` 는 앞부분 맞춤, 그 밖의 `*` 는 아무 글자다(텍스트 맞춤).
    Claude Code 처럼 `\\*` 는 글자 별표, `\\\\` 는 역슬래시 하나로 읽는다 — Windows 경로의 `data\\`
    뒤 아무 글자는 `*data\\\\*` 로 적어야 한다(`*data\\*` 는 글자 `data*` 를 찾는다)."""
    if "(" not in rule:
        return False
    body = rule[rule.index("(") + 1 : -1]
    if body.endswith(":*"):
        return command.startswith(body[:-2])
    regex = ""
    index = 0
    while index < len(body):
        char = body[index]
        if char == "\\" and index + 1 < len(body) and body[index + 1] in "*\\":
            regex += re.escape(body[index + 1])
            index += 2
            continue
        regex += ".*" if char == "*" else re.escape(char)
        index += 1
    return re.fullmatch(regex, command) is not None


def _permissions() -> dict[str, list[str]]:
    permissions: dict[str, list[str]] = json.loads(TEMPLATE.read_text(encoding="utf-8"))[
        "permissions"
    ]
    return permissions


def _fence_lines() -> list[str]:
    return [
        line.strip()
        for language, block in _pieces(RUNBOOK.read_text(encoding="utf-8"))
        if language in ("powershell", "bash", "")
        for line in block.splitlines()
        if line.strip()
    ]


def _shell_rule_matches(rule: str, command: str) -> bool:
    """셸 규칙은 줄 전체와 `|` · `;` 로 나눈 조각마다 본다(권한 판단이 이은 명령을 조각으로
    본다)."""
    pieces = [command, *(piece.strip() for piece in re.split(r"[|;]", command))]
    return any(_rule_matches(rule, piece) for piece in pieces if piece)


def _matching(rules: list[str], shell: str, line: str) -> list[str]:
    return [rule for rule in rules if rule.startswith(shell + "(") and _rule_matches(rule, line)]


def test_the_settings_template_denies_every_line_the_agent_does_not_type() -> None:
    """런북의 직접 줄(7장 기록 포함)과 걷은 BigDataQuery 줄 · 즉석 DB 열기 · C-DEP 입구는 두 셸 모두
    deny 다 — 사용자가 고정한 auto 모드는 allow 가 없어도 묻지 않고 통과시킬 수 있다."""
    permissions = _permissions()
    prefix = "uv run --no-sync python scripts/"
    in_runbook = [line for line in _fence_lines() if line.startswith(prefix) and _direct_line(line)]
    lines = [
        *in_runbook,
        f"{prefix}inspect_real_data_checks.py",
        f"{prefix}inspect_real_data_checks.py --only bdq --output C:/Users/someone/bdq.md",
        f"{prefix}inspect_real_data_checks.py --only legacy --output C:/Users/someone/l.md",
        f"{prefix}inspect_wf_division.py --output C:/Users/someone/wf.md",
        f"{prefix}inspect_wf_division.py",
        f"{prefix}check_deploy_screens.py --items alert_popup --playwright-dir C:/pw",
        f"{prefix}check_deploy_screens.py --ui streamlit --playwright-dir C:/pw",
        f"{prefix}check_deploy_screens.py --ui=web --web-data-dir C:/x",
        f"{prefix}check_deploy_screens.py --web-data-dir C:/x --ui web",
        f"{prefix}inspect_db_counts.py --output C:/Users/someone/db_counts.md",
        f"{prefix}inspect_db_counts.py",
        f"{prefix}sync_object_storage.py --bucket $b fetch-copy --to C:/x",
    ]
    ad_hoc = [
        'uv run --no-sync python -c "import duckdb; duckdb.connect(p, read_only=True)"',
        "python -c \"from duckdb import connect; connect('data/capa_simulation.duckdb')\"",
        "duckdb data/capa_simulation.duckdb",
        'uv run --no-sync python -c "import bigdataquery"',
        'uv run --no-sync python -c "from bigdataquery import Client"',
    ]
    entry = [
        f"{prefix}run_web_server.py --cdep --host 0.0.0.0 --port 8080",
        "& $py scripts\\run_web_server.py --cdep --port 8080",
    ]

    assert {name for name in USER_ONLY if any(name in line for line in lines)} == set(USER_ONLY)
    for line in (*lines, *ad_hoc, *entry):
        shells = ("PowerShell",) if line.startswith("&") else ("Bash", "PowerShell")
        for shell in shells:
            assert _matching(permissions["deny"], shell, line), (shell, line)
    for line in (*lines, *ad_hoc):
        allowed = [r for r in permissions["allow"] if r.startswith(("Bash(", "PowerShell("))]
        assert not [rule for rule in allowed if _rule_matches(rule, line)], line


def test_the_settings_template_lets_the_agent_type_the_bundle_and_the_copy_scripts() -> None:
    """묶음 · 사본 스크립트 · 화면 확인 새 화면 판(`--ui web`)의 런북 줄은 deny 에 걸리지 않고
    allow 에 맞는다 — `uv run` 꼴은 두 셸, 사본 트리 · 새 서버의 `& $py` 꼴은 PowerShell.
    `fp_api.py` 는 묻는 줄이라 어느 쪽에도 없다."""
    permissions = _permissions()
    lines = [
        line
        for line in _fence_lines()
        if (
            any(f"scripts/{name}" in line or f"scripts\\{name}" in line for name in AGENT_SCRIPTS)
            or WEB_SCREENS in line
        )
        and not _direct_line(line)
    ]
    lines.append(
        f"uv run --no-sync python scripts/{WEB_SCREENS} --web-data-dir C:/x --playwright-dir C:/pw"
        " --port 8553 --output C:/o.md"
    )
    copy_tree = [line for line in _fence_lines() if "check_deploy_screens.py" in line]
    lines += [line for line in copy_tree if line.startswith('& $py "$e2e\\scripts\\')]
    names = {name for name in AGENT_SCRIPTS if any(name in line for line in lines)}

    assert {
        "run_deploy_checks.py",
        "inspect_revision_calculations.py",
        "benchmark_home.py",
    } <= names
    assert any(line.startswith('& $py "$e2e\\scripts\\check_deploy_screens.py"') for line in lines)
    for line in lines:
        for shell in ("Bash", "PowerShell"):
            assert not [
                r
                for r in permissions["deny"]
                if r.startswith(shell + "(") and _shell_rule_matches(r, line)
            ], (shell, line)
        shells = ("PowerShell",) if line.startswith("&") else ("Bash", "PowerShell")
        for shell in shells:
            assert _matching(permissions["allow"], shell, line), (shell, line)
    for name in ASKED:
        assert not [rule for rule in permissions["allow"] + permissions["deny"] if name in rule]


def test_the_settings_template_still_lets_the_lines_that_open_nothing_through() -> None:
    """`--check-summary`(압축본 다시 셈) · `--list`(화면 확인 항목 · 묶음 차례)는 DB 를 열기 전에
    끝난다 — deny 에 걸리면 안 되고, `--check-summary` 는 두 셸 모두 allow 다."""
    permissions = _permissions()
    lines = [
        *(
            line.replace("<ZIP 파일명>", "202611111500")
            for line in _fence_lines()
            if line.startswith("uv run --no-sync python scripts/")
            and any(flag in line for flag in DOES_NOT_OPEN)
        ),
        "uv run --no-sync python scripts/check_deploy_screens.py --list",
    ]

    assert any("--check-summary" in line for line in lines)
    assert any(line.endswith(f"{BUNDLE} --list") for line in lines)
    for line in lines:
        assert not [rule for rule in permissions["deny"] if _rule_matches(rule, line)], line
        if "--check-summary" in line:
            matched = [rule for rule in permissions["allow"] if _rule_matches(rule, line)]
            assert sorted(rule.split("(")[0] for rule in matched) == ["Bash", "PowerShell"], line


def test_a_broad_allow_would_be_caught() -> None:
    """`:*` 를 앞부분 맞춤으로 읽어야 넓은 allow(`uv run --no-sync python:*`)가 직접 줄을 연다는
    것을 본다."""
    line = "uv run --no-sync python scripts/inspect_wf_division.py --output C:/x.md"

    assert _rule_matches("PowerShell(uv run --no-sync python:*)", line)
    assert _rule_matches(
        "PowerShell(uv run --no-sync python scripts/inspect_wf_division.py:*)", line
    )
    assert not _rule_matches(
        "PowerShell(uv run --no-sync python scripts/benchmark_home.py:*)", line
    )
    allowed = _permissions()["allow"]
    assert "PowerShell(uv run --no-sync python:*)" not in allowed
    assert "Bash(uv run --no-sync python:*)" not in allowed


def test_the_two_lines_that_open_nothing_end_before_any_database() -> None:
    """`--list` 는 `run()` 첫 갈래에서, `--check-summary` 는 `main()` 첫 갈래에서 끝난다 — 앱 ·
    DB 앞."""
    screens = (PROJECT_ROOT / "scripts" / "check_deploy_screens.py").read_text(encoding="utf-8")
    run = screens[screens.index("def run(") :]
    checks = (PROJECT_ROOT / "scripts" / "inspect_real_data_checks.py").read_text(encoding="utf-8")
    main = checks[checks.index("def main(") :]

    assert run.index("if args.list:") < run.index("refused_paths(args)") < run.index("OutputFile(")
    assert main.index("return _check_summary(") < main.index("_run(args")


def test_every_first_argument_of_the_two_partly_open_scripts_has_a_deny_pair() -> None:
    """`inspect_real_data_checks.py` · `check_deploy_screens.py` 는 첫 인자마다 deny 다 — 인자가
    늘면 여기서 빠진 쌍이 드러난다. DB 를 열지 않는 `--check-summary` · `--list` 만 deny 밖이다
    (`--prev-summary` 는 `--check-summary` 뒤에만 쓰므로 첫 인자로는 deny). `--ui` 는 지금
    화면(`--ui streamlit` · `--ui=` 꼴)만 deny 이고 새 화면 판(`--ui web`)은 allow 다."""
    permissions = _permissions()
    deny, allow = set(permissions["deny"]), set(permissions["allow"])
    prefix = "uv run --no-sync python scripts/"
    split = {("check_deploy_screens.py", "--ui"): ("--ui streamlit", "--ui=")}
    for name, safe in (
        ("inspect_real_data_checks.py", "--check-summary"),
        ("check_deploy_screens.py", "--list"),
    ):
        source = (PROJECT_ROOT / "scripts" / name).read_text(encoding="utf-8")
        flags = set(re.findall(r'add_argument\(\s*"(--[a-z][a-z-]*)"', source))
        assert safe in flags, name
        for flag in sorted(flags - {safe}):
            for head in split.get((name, flag), (flag,)):
                for shell in ("Bash", "PowerShell"):
                    assert f"{shell}({prefix}{name} {head}:*)" in deny, (shell, name, head)
        for shell in ("Bash", "PowerShell"):
            assert f"{shell}({prefix}{name})" in deny, (shell, name)
            assert not [rule for rule in deny if rule.startswith(f"{shell}({prefix}{name} {safe}")]
    for shell in ("Bash", "PowerShell"):
        assert f"{shell}({prefix}check_deploy_screens.py --ui:*)" not in deny, shell
        assert f"{shell}({prefix}{WEB_SCREENS}:*)" in allow, shell


# 실데이터 · 사본 · 백업 폴더 읽기 막음(2026-11-12 사용자 답 ⑤-5 (가)) — 막는 폴더 이름과 셸의
# 읽는 꼴. 지문 대조(런북 7-46 ③)의 사본 폴더 `fp_work` 도 사본 DB 가 든 자리라 같은 꼴로 막는다.
DATA_FOLDERS = ("data", "e2e_copy", "capa-copy", "deploy_backup", "fp_work")
READ_VERBS = {"Bash": ("cat", "head", "tail"), "PowerShell": ("Get-Content", "gc", "cat", "type")}


def _read_rule_matches(rule: str, path: str) -> bool:
    """`Read(…)` 경로 규칙 맞춤 — `//` 는 파일 시스템 뿌리부터(Windows 는 `/c/…` 꼴로 바꾼 뒤),
    슬래시 없는 상대 꼴은 세션 폴더(저장소 뿌리 `/repo`)부터다. `**` 는 몇 마디든, `*` 는 한 마디
    안이다."""
    body = rule[len("Read(") : -1]
    pattern = body[1:] if body.startswith("//") else f"/repo/{body}"
    regex = ""
    index = 0
    while index < len(pattern):
        if pattern.startswith("/**/", index):
            regex += "/(?:.*/)?"
            index += 4
        elif pattern.startswith("**", index):
            regex += ".*"
            index += 2
        elif pattern[index] == "*":
            regex += "[^/]*"
            index += 1
        else:
            regex += re.escape(pattern[index])
            index += 1
    return re.fullmatch(regex, path) is not None


def _windows_path(path: str) -> str:
    """`C:\\Users\\x\\…` → `/c/Users/x/…`(권한 판단이 Windows 경로를 견주는 꼴)."""
    drive, rest = path.split(":", 1)
    return f"/{drive.lower()}{rest.replace(chr(92), '/')}"


def test_the_settings_template_denies_reading_the_data_copy_and_backup_folders() -> None:
    """`Read` 도구와 셸의 읽는 꼴 모두 — 저장소 `data/`, 사본(`e2e_copy` · `capa-copy`),
    백업(`deploy_backup`), 지문 대조 사본(`fp_work`)."""
    deny = _permissions()["deny"]
    reads = [rule for rule in deny if rule.startswith("Read(")]
    blocked_files = (
        "/repo/data/capa_simulation.duckdb",
        "/repo/data/input/Core_Data.csv",
        "/repo/data/modules/demo_x/notes.json",
        _windows_path("C:\\Users\\someone\\e2e_copy\\202611121200\\data\\capa_simulation.duckdb"),
        _windows_path("C:\\Users\\someone\\e2e_copy\\pr-202611121200\\data\\x.duckdb"),
        _windows_path("C:\\capa-copy\\generation.json"),
        _windows_path("C:\\Users\\someone\\deploy_backup\\202611121200\\Core_Data.csv"),
        _windows_path("C:\\Users\\someone\\fp_work\\n\\capa_simulation.duckdb"),
        _windows_path("C:\\Users\\someone\\fp_work\\s\\run\\x.duckdb"),
    )
    for path in blocked_files:
        assert any(_read_rule_matches(rule, path) for rule in reads), path
    commands = {
        "Bash": (
            "cat data/input/Core_Data.csv",
            "head -5 /c/Users/someone/e2e_copy/1/data/input/a.csv",
            "tail -n 3 /c/Users/someone/deploy_backup/202611121200/a.csv",
            "cat /c/capa-copy/generation.json",
            "head -3 /c/Users/someone/fp_work/n/x.duckdb",
        ),
        "PowerShell": (
            "Get-Content data\\input\\Core_Data.csv",
            'Get-Content "$e2e\\data\\capa_simulation.duckdb" -TotalCount 1',
            "gc C:\\Users\\someone\\deploy_backup\\202611121200\\a.csv",
            "type C:\\capa-copy\\generation.json",
            "cat ./data/temp/container_start.json",
            "Select-String -Path C:\\Users\\someone\\e2e_copy\\1\\data\\input\\a.csv -Pattern x",
            "gc $HOME\\fp_work\\n\\capa_simulation.duckdb -TotalCount 1",
        ),
    }
    for shell, lines in commands.items():
        rules = [rule for rule in deny if rule.startswith(shell + "(")]
        for line in lines:
            assert any(_shell_rule_matches(rule, line) for rule in rules), (shell, line)
    # 역슬래시 하나 뒤 별표는 글자 별표다 — 그 꼴로 적으면 Windows 경로를 놓친다.
    assert not _rule_matches("PowerShell(Get-Content *data\\*)", "Get-Content data\\input\\a.csv")
    assert not [rule for rule in deny if re.search(r"(?<!\\)\\\*", rule.partition("(")[2])]
    for shell, verbs in READ_VERBS.items():
        for verb in verbs:
            for folder in DATA_FOLDERS:
                assert any(
                    rule.startswith(f"{shell}({verb} ") and folder in rule for rule in deny
                ), (shell, verb, folder)


def test_app_screenshots_and_fingerprint_results_stay_readable() -> None:
    """앱이 산출한 결과(0장 (나)) — 스크린샷 그림과 지문 결과 json 은 `Read` · 셸 모두 막지 않는다
    (2026-12-12 — 그림 읽기 막음을 걷음). 데이터 폴더 안에 두면 그 폴더 막음에 걸린다."""
    deny = _permissions()["deny"]
    reads = [rule for rule in deny if rule.startswith("Read(")]
    readable = (
        _windows_path("C:\\Users\\someone\\deploy-shots\\home.png"),
        _windows_path("C:\\Users\\someone\\deploy-shots\\b3.jpg"),
        "/repo/review/screens/a.webp",
        _windows_path("C:\\Users\\someone\\fp-now.json"),
        _windows_path("C:\\Users\\someone\\fp-diff.json"),
    )
    for path in readable:
        assert not [rule for rule in reads if _read_rule_matches(rule, path)], path
    for line in ("Get-Content $HOME\\fp-diff.json", "type C:\\Users\\someone\\fp-now.json"):
        assert not [r for r in deny if r.startswith("PowerShell(") and _shell_rule_matches(r, line)]
    assert not [rule for rule in reads if re.search(r"\.(png|jpe?g|webp|gif|bmp)\)$", rule)]


def _new_read_denies() -> list[str]:
    return [
        rule
        for rule in _permissions()["deny"]
        if rule.startswith(("Bash(", "PowerShell("))
        and any(folder in rule for folder in DATA_FOLDERS)
        and not rule.split("(", 1)[1].startswith("uv run")
    ]


def test_the_result_files_the_scripts_write_stay_readable() -> None:
    """스크립트가 `--output` 으로 쓴 결과 파일(런북은 `$HOME\\<이름>` 에 둔다)은 막지 않는다 —
    에이전트가 읽어 리뷰로 옮긴다."""
    text = RUNBOOK.read_text(encoding="utf-8")
    outputs = set(re.findall(r"--output \"?(\$HOME[\\/][\w.-]+)", text))
    outputs |= {"$HOME\\db_counts.md", "$HOME\\real_data_check.md", "$HOME\\wf_division.md"}
    reads = [rule for rule in _permissions()["deny"] if rule.startswith("Read(")]
    shells = _new_read_denies()

    assert len(outputs) >= 5, outputs
    assert "$HOME\\deploy-checks.md" in outputs, "묶음 요약(6-2)은 에이전트가 읽는다"
    for output in sorted(outputs):
        windows = output.replace("$HOME", "C:\\Users\\someone").replace("/", "\\")
        assert not [rule for rule in reads if _read_rule_matches(rule, _windows_path(windows))]
        for line in (f"Get-Content {output}", f"Get-Content {windows}", f"type {windows}"):
            assert not [rule for rule in shells if _shell_rule_matches(rule, line)], line


def test_no_runbook_line_is_caught_by_the_folder_read_denies() -> None:
    """에이전트가 치는 런북 줄(펜스 안)이 읽기 막음에 걸리지 않는다 — 1-6 의 `git ls-files |
    Select-String -Pattern '…^data/input/…'` 처럼 글자 `data/` 가 든 줄도."""
    shells = _new_read_denies()
    caught = [line for line in _fence_lines() if any(_shell_rule_matches(r, line) for r in shells)]

    assert caught == []


def test_the_fingerprint_results_are_read_but_only_the_head_line_is_moved() -> None:
    """런북 6-2 — 지문 결과 json 은 앱 응답이라 에이전트가 열어도 되지만(0장 (나)) 리뷰에 옮기는
    것은 견줌 머리 한 줄 · 종료 코드뿐이다. 지문 대조 사본 폴더는 사본 DB 자리라 그대로 막는다."""
    text = RUNBOOK.read_text(encoding="utf-8")
    screens = " ".join(_section(text, "## 6-2. ", "## 6-3. ").split())

    assert "결과 json(`$HOME\\fp-*.json`)은 앱 API 의 응답이라 에이전트가 열어도 된다" in screens
    assert "옮기는 것은 견줌 머리 한 줄과 끝 줄의 종료 코드 셋" in screens
    assert "`$HOME\\fp_work` 는 사본 DB 가 든 자리라 읽지 않는다" in screens
    reads = [rule for rule in _permissions()["deny"] if rule.startswith("Read(")]
    work = _windows_path("C:\\Users\\someone\\fp_work\\n\\capa_simulation.duckdb")
    assert any(_read_rule_matches(rule, work) for rule in reads)


def test_the_fingerprint_fence_copies_into_the_folder_the_template_blocks() -> None:
    """런북 6-2 — 지문 대조 펜스는 그 판의 7장이 부를 때만 싣고, 실었으면 사본의 사본을 권한
    템플릿이 읽기를 막는 `$HOME\\fp_work` 에 둔다. 이번 7장이 부르지 않으면 마지막으로 펜스를 실은
    판의 견본(`tests/fixtures/runbook_l2_fence.md` — 다음에 부르는 판이 옮길 꼴)을 본다."""
    seven = _section(RUNBOOK.read_text(encoding="utf-8"), "\n## 7. ", "\n## 8. ")
    if FINGERPRINT_PLACE not in seven:
        seven = FINGERPRINT_SAMPLE.read_text(encoding="utf-8")
    third = _section(seven + "\n### ", FINGERPRINT_PLACE, "\n### ")
    fence = next(block for language, block in _pieces(third) if language == "powershell")

    assert '$w = "$HOME\\fp_work"' in fence
    assert '--work "$w\\s"' in fence and 'Copy-Item "$d\\*.duckdb" "$w\\n\\"' in fence


def test_a_health_check_the_probe_could_not_sort_goes_from_the_user_straight_to_the_dev_agent() -> (
    None
):
    """런북 7-45 — 탐침이 못 가른 상태 검사(`기타경로` · 다시 재도 `검사 모름` · `탐침 na …`)는
    사용자가 C-DEP 설정 화면에서 보고 정본 개발 에이전트에게 직접 알린다(2026-12-09 사용자 결정 —
    탐침이 못 잰 것은 사용자가 화면에서 본다). 사내 에이전트는 경로 · 방식을 리뷰에 옮기지 않고,
    「정본 개발 에이전트에게 돌려준다」 로만 끝나는 옛 꼴이 돌아오지 않는다. 운영 탐침은 운영이 어느
    화면이든 7장 7-45 에 선다(바꾸는 날 문 2 에 있던 차례를 옮겼다)."""
    text = RUNBOOK.read_text(encoding="utf-8")
    probe = _section(text, "\n### 7-45. ", "\n### ")
    assert PROBE_UNSORTED in probe
    block = probe[probe.index(PROBE_UNSORTED) :]
    unsorted = [
        line
        for line in block.splitlines()
        if line.startswith(
            ("- `검사` 칸에 `기타경로`", "- 다시 재도 `검사 모름`", "- 이 판 리뷰의 줄이 `탐침 na")
        )
    ]

    assert len(unsorted) == 3, unsorted
    assert "아래 셋 가운데 하나면 아래 글을 사용자에게 그대로 알린다" in block
    assert "돌려준" not in probe
    assert (
        "> HTTP 면 그 경로를 정본 개발 에이전트에게 직접 알려 주세요. 리뷰 파일에는 적지 않습니다."
        in block
    )
    assert "사내 에이전트는 사용자가 본 경로 · 방식을 받아 적지 않는다" in block
    # 탐침 낱말 풀이의 알려진 경로 밖은 늘 `기타경로` 로만 찍힌다 — 한 줄에 경로가 실리지 않는다.
    assert "밖은 `기타경로` 다" in probe
