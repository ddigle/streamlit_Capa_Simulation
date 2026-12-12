# Purpose: 배포 확인 스크립트들을 사본 DB 로 차례로 돌려 종료 · 초 · 요지를 요약 하나에 모은다.

"""배포 확인 묶음 — 사내 에이전트가 저장소 뿌리에서 한 줄로 친다(2026-12-12 사용자 결정).

    uv run --no-sync python scripts/run_deploy_checks.py --database <사본 시뮬레이션 DB> \\
        --equipment-database <사본 설비 DB> --playwright-dir $HOME/pw \\
        --output $HOME/deploy-checks.md
    uv run --no-sync python scripts/run_deploy_checks.py --list   # 차례만 — DB 를 열지 않는다

**경계.** 사내 에이전트가 직접 돌려도 되는 것은 둘이다 — (가) 출력이 개수 · 비율 · ok/ng(있음/없음 ·
같음/다름 · 종료 코드 · 걸린 초 · 꼴 낱말)뿐인 스크립트(사본 DB 를 `read_only` 로 여는 것 포함),
(나) 앱이 산출한 결과 보기(사본 앱 화면 · 앱과 같은 길의 계산 결과). DB 날 값(원본 값 · 이름 ·
키별 값 · 합계 물량)을 찍는 칸은 묶음에 넣지 않는다. 8장 8-2(기존 결과 대조 — `legacy`)는 원천
값과 앱 계산의 차를 비율 · 백분위 · 개수로만 찍어 (가)로 돈다(2026-12-12 보드 답). 그래도
묶음이 돌리지 않을 칸이 생기면 「사용자 몫」(`USER_SHARES`)으로 요약에 남긴다 — 지금은 없다.
권한 템플릿은 이 묶음을 열고, 단계 스크립트 가운데 인자를 빠뜨리면 저장소 `data/` 를 여는
넷(7-8 · 8장 · WF 구분 · 저장소 꼴 화면 확인)의 직접 줄은 막는다 — 그 넷은 묶음이 사본 경로로
인자를 정한다. 운영 자리를 스스로 거절하는 6-3 a · b 스크립트는 따로 쳐도 되게 열려 있다.

**하는 일.** 단계(`STEPS`)를 정한 차례로 하나씩 따로 프로세스로 돌린다 — 사본을 읽기만 하는
단계(7-8 · 8장 · 8-2 · WF 구분 · 6-3 a · b 가정)가 앞이고, 사본에 마이그레이션을 걸 수 있는 앱
단계(화면 확인 · HOME)가 뒤다(7-8 · 8장의 번호가 받은 사본 그대로다). 단계는 차례로 돌아 사본
DuckDB 를 한 번에 하나만 쥔다. WF 구분 개수(`wf`)는 정례 확인이 아니라 선택 단계다 — WF 구분을
건드리는 마이그레이션이 있는 배포에만 런북이 `--steps` 에 넣는다(2026-12-12 사용자 결정 · 보드
답). HOME 시간(`home`)도 선택 단계다. 한 단계가 실패해도 다음 단계를 잇는다. 단계마다 제
`--output` 을 요약 파일과 같은 폴더의 `<요약 이름>.<키>.<확장자>` 로 받고, 단계가 끝날 때마다
요약 Markdown(`--output`)을 통째로 다시 쓴다 — 중간에 끊겨도 그때까지 남는다. 요약 머리
`- 상태 …` 한 줄이 진행 중 · 끝 · 끊김 · 멈춤을 말한다(에이전트가 그 줄로 끝을 기다린다).

화면 확인(`screens`)은 사본 앱이다 — 두 사본이 `git archive` 사본 트리(런북 6-3 1))의
`data/` 에 정한 이름으로 있고 그 트리의 코드가 저장소와 같을 때만 그 트리의
`check_deploy_screens.py` 를 부른다(앱은 자기 트리의 `data/` 를 연다). 사용자 앱이 떠 있으면
그 스크립트가 미루고(종료 3) 요약은 그대로 적는다. `--ignore-other-apps` 를 주면 그 스크립트에
그대로 넘긴다(사본 트리 스크립트는 사본 DB 만 열고 잠금도 사본으로 본다 — 런북 6-3 c 의 꼴).
런북의 묶음 줄은 이 옵션 없이 친다 — 미룬 뒤 `--steps screens` 로 다시 칠 때도 앱을 끈 뒤면 붙이지
않고, 앱을 띄워 둔 채(8501 앞뒤 값) · 프로세스를 살피지 못했을 때(1-1 확인 뒤)만 붙인다(런북 6-2).

**거절 — 단계를 하나도 돌리지 않는다(종료 2).** 두 DB 가운데 하나라도 운영 자리(운영 DB 와
같은 파일 · 저장소 `data/` 와 그 아래 · git 저장소 안 — 단계 스크립트들의 거절과 같은
`settings.is_operational_database_place`)이거나 `--output` 이 저장소 안이면 멈춘다.

**값을 찍지 않는다.** 요약에는 단계 키 · 종료 코드 · 초 · 결과 파일 이름 · 요지(개수 · ok/ng)만
두고 경로는 적지 않는다. 단계의 표준 출력은 버리고 표준 오류는 처리 안 된 예외의 종류 이름만
읽는다 — 문구에는 이 앱의 식별값이 실린다. 단계 결과 블록은 그 스크립트가 쓴 파일을 고치지
않고 요약 끝에 붙인다(Markdown 은 그대로, 글 · JSON 은 펜스로).

**종료 코드.** 0 모든 단계가 종료 0 · 1 끝까지 돌았으나 0 이 아니거나 안 한 단계가 있음(요약에
까닭) · 2 돌기 전에 멈춤(인자 · 거절 · 파일 없음 · 모르는 키).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Final

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

DATABASE_NAME: Final = "capa_simulation.duckdb"
EQUIPMENT_NAME: Final = "equipment_availability.duckdb"
DEFAULT_PORT: Final = 8552
EXIT_OK: Final = 0
EXIT_STEP_PROBLEM: Final = 1
EXIT_NOT_READY: Final = 2
# 8장에서 `real` 단계가 도는 블록 — `legacy`(8-2)는 제 단계(30분 한도 나눠 치기의 제 조각),
# `bdq` 는 런북이 부르지 않는다.
REAL_DATA_BLOCKS: Final = "env,reqb,equipment,census,grid,blank"
LEGACY_BLOCK: Final = "legacy"
# 사본 트리의 코드가 저장소와 같은지 견줄 자리(앱이 도는 파이썬과 화면 확인 스크립트).
CODE_PLACES: Final = ("app.py", "app_pages", "src", "scripts/check_deploy_screens.py")
BOUNDARY_COUNTS: Final = "(가)"
BOUNDARY_APP: Final = "(나)"
BOUNDARY_USER: Final = "사용자 몫"
TITLE: Final = "### 배포 확인 묶음 (`run_deploy_checks.py`)"
COMMENT: Final = (
    "<!-- run_deploy_checks.py — 단계 블록은 리뷰 전문의 그 절에 고치지 않고 붙인다(런북) -->"
)
STATE_PREFIX: Final = "- 상태 "


@dataclass(frozen=True)
class Step:
    """묶음의 한 단계 — 저장소(또는 사본 트리) `scripts/` 의 스크립트 하나를 정한 인자로 부른다."""

    key: str
    title: str
    script: str
    suffix: str
    minutes: str
    boundary: str
    optional: bool = False
    copy_tree: bool = False


@dataclass(frozen=True)
class UserShare:
    """묶음이 돌리지 않는 칸 — 사용자가 별도 창에서 친다. 줄의 꺾쇠는 그 자리의 사본 경로다."""

    key: str
    title: str
    reason: str
    minutes: str
    line: str


STEPS: Final[tuple[Step, ...]] = (
    Step("counts", "7-8 개수 세기", "inspect_db_counts.py", ".txt", "5분", BOUNDARY_COUNTS),
    Step(
        "real",
        "8장 실데이터 확인 — 8-2 뺀 여섯 블록",
        "inspect_real_data_checks.py",
        ".md",
        "10~30분",
        BOUNDARY_COUNTS,
    ),
    Step(
        "legacy",
        "8장 8-2 기존 결과 대조",
        "inspect_real_data_checks.py",
        ".md",
        "10~30분",
        BOUNDARY_COUNTS,
    ),
    Step(
        "wf",
        "WF 구분 개수(선택)",
        "inspect_wf_division.py",
        ".txt",
        "1분",
        BOUNDARY_COUNTS,
        optional=True,
    ),
    Step(
        "revisions",
        "6-3 a 전 리비전 계산",
        "inspect_revision_calculations.py",
        ".md",
        "10~20분",
        BOUNDARY_APP,
    ),
    Step(
        "upeh",
        "6-3 b 가정 계획 1회 시간",
        "benchmark_upeh_assumption.py",
        ".json",
        "5분",
        BOUNDARY_APP,
    ),
    Step(
        "screens",
        "A 화면 확인 — 사본 앱",
        "check_deploy_screens.py",
        ".md",
        "10~30분",
        BOUNDARY_APP,
        copy_tree=True,
    ),
    Step(
        "home",
        "6-3 b HOME 시간(선택)",
        "benchmark_home.py",
        ".json",
        "20~40분",
        BOUNDARY_APP,
        optional=True,
    ),
)

# 묶음이 돌리지 않는 칸 — 8-2 가 단계로 들어와(2026-12-12 보드 답) 지금은 없다.
USER_SHARES: Final[tuple[UserShare, ...]] = ()


# ---------------------------------------------------------------------------------- 인자


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="사내 배포 확인 묶음 — 사본 DB 로 단계를 차례로 돌려 요약 하나에 모은다."
    )
    parser.add_argument("--database", type=Path, default=None, help="시뮬레이션 DB 사본")
    parser.add_argument("--equipment-database", type=Path, default=None, help="설비 DB 사본")
    parser.add_argument(
        "--playwright-dir",
        type=Path,
        default=None,
        help="화면 확인용 Playwright 폴더(저장소 밖). 없으면 화면 확인은 안 한다",
    )
    parser.add_argument(
        "--output", type=Path, default=None, help="요약 Markdown(저장소 밖) — 단계 파일도 그 폴더"
    )
    parser.add_argument(
        "--steps",
        default=None,
        help="돌릴 단계 키를 쉼표로(--list 로 본다). 비우면 선택 단계를 뺀 전부",
    )
    parser.add_argument("--list", action="store_true", help="단계 차례만 찍고 끝낸다")
    parser.add_argument(
        "--port", type=int, default=DEFAULT_PORT, help="화면 확인 사본 앱 포트(기본 8552)"
    )
    parser.add_argument(
        "--ignore-other-apps",
        action="store_true",
        help="화면 확인에 그대로 넘긴다 — 사용자 앱이 떠 있어도 사본 앱으로 돈다(런북 6-3 c)",
    )
    return parser.parse_args(argv)


def select_steps(spec: str | None) -> tuple[list[Step] | None, str | None]:
    """(고른 단계 — 늘 `STEPS` 차례, 까닭). 모르는 키 · 사용자 몫 키면 단계 없이 까닭 한 줄."""
    if spec is None:
        return [step for step in STEPS if not step.optional], None
    keys = [key.strip() for key in spec.split(",") if key.strip()]
    shares = [key for key in keys if key in {share.key for share in USER_SHARES}]
    if shares:
        return None, f"사용자 몫이라 묶음이 돌리지 않는다: {', '.join(shares)}"
    known = {step.key for step in STEPS}
    unknown = [key for key in keys if key not in known]
    if unknown or not keys:
        return None, (
            f"모르는 단계: {', '.join(unknown) or '(없음)'} — 고를 수 있는 키: "
            f"{', '.join(step.key for step in STEPS)}"
        )
    return [step for step in STEPS if step.key in keys], None


def render_list() -> str:
    lines = [
        "| 차례 | 키 | 단계 | 대략 | 경계 | 기본 |",
        "|---|---|---|---|---|---|",
    ]
    for number, step in enumerate(STEPS, start=1):
        default = "선택(--steps 로)" if step.optional else "돎"
        lines.append(
            f"| {number} | `{step.key}` | {step.title} | {step.minutes} | {step.boundary} | "
            f"{default} |"
        )
    for share in USER_SHARES:
        lines.append(
            f"| - | `{share.key}` | {share.title} | {share.minutes} | {BOUNDARY_USER} | "
            "안 돎(사용자 별도 창) |"
        )
    return "\n".join(lines)


# ---------------------------------------------------------------------------------- 거절


def inside_repository(path: Path, root: Path = PROJECT_ROOT) -> bool:
    """저장소 안 · git 작업 트리 안이거나 장치 · UNC 꼴인가(경로는 찍지 않는다)."""
    raw = str(path)
    if raw.startswith(("\\\\", "//")):
        return True
    resolved = Path(os.path.abspath(path.expanduser())).resolve()
    base = root.resolve()
    if resolved == base or base in resolved.parents:
        return True
    return any(os.path.lexists(place / ".git") for place in (resolved, *resolved.parents))


def operational_database(path: Path, root: Path = PROJECT_ROOT) -> bool:
    """운영 DB 자리인가 — 단계 스크립트들의 거절과 같은 판정(`is_operational_database_place`)."""
    from capa_simulation.settings import is_operational_database_place

    data = root / "data"
    return is_operational_database_place(
        path, (data / DATABASE_NAME, data / EQUIPMENT_NAME), data_dir=data
    )


def copy_data_dir(database: Path, equipment: Path) -> Path | None:
    """두 사본이 한 폴더에 정한 이름으로 있으면 그 폴더(`--data-dir` 를 받는 단계), 아니면 None."""
    folder = database.resolve().parent
    if database.name != DATABASE_NAME or equipment.name != EQUIPMENT_NAME:
        return None
    return folder if equipment.resolve().parent == folder else None


def _code_digests(root: Path) -> dict[str, str]:
    digests: dict[str, str] = {}
    for place in CODE_PLACES:
        target = root / place
        files = [target] if target.is_file() else sorted(target.rglob("*.py"))
        for file in files:
            if "__pycache__" in file.parts or not file.is_file():
                continue
            relative = file.relative_to(root).as_posix()
            digests[relative] = hashlib.sha256(file.read_bytes()).hexdigest()
    return digests


def copy_tree(
    database: Path, equipment: Path, root: Path = PROJECT_ROOT
) -> tuple[Path | None, str]:
    """(사본 트리, 까닭). 두 사본이 트리의 `data/` 에 있고 그 트리 코드가 저장소와 같을 때만."""
    data_dir = copy_data_dir(database, equipment)
    if data_dir is None or data_dir.name != "data":
        return None, "사본 트리 없음 — 두 사본이 사본 트리의 data 에 정한 이름으로 있지 않다"
    tree = data_dir.parent
    if (
        not (tree / "app.py").is_file()
        or not (tree / "scripts" / "check_deploy_screens.py").is_file()
    ):
        return None, "사본 트리 없음 — 사본 폴더 위에 app.py · scripts 가 없다"
    ours, theirs = _code_digests(root), _code_digests(tree)
    differing = sum(1 for name in ours.keys() | theirs.keys() if ours.get(name) != theirs.get(name))
    if differing:
        return None, f"사본 트리 코드가 저장소와 다름 {differing}파일 — 사본 트리를 다시 뜬다"
    return tree, "사본 트리 있음 · 코드 같음"


# ---------------------------------------------------------------------------------- 단계 기록


@dataclass
class Record:
    step: Step
    state: str = "남음"
    code: int | None = None
    seconds: float | None = None
    file: Path | None = None
    gist: str = "-"
    started_at: str = ""


@dataclass
class Run:
    records: list[Record]
    output: Path
    began: float
    started_at: str
    stamp: str
    tree_note: str
    state: str = "진행 중"
    finished: bool = False


def step_file(output: Path, step: Step) -> Path:
    return output.with_name(f"{output.stem}.{step.key}{step.suffix}")


def applied_stamp(root: Path = PROJECT_ROOT) -> str:
    """적용 기록의 배포 번호(12자리 숫자만). 그 밖의 글자는 옮기지 않는다."""
    try:
        stamp = json.loads((root / ".deploy" / "applied.json").read_text(encoding="utf-8"))["stamp"]
    except (OSError, ValueError, KeyError, TypeError):
        return "적용 기록 없음"
    return f"적용 배포 `{stamp}`" if re.fullmatch(r"\d{12}", str(stamp)) else "적용 기록 꼴 다름"


def _cell(text: str) -> str:
    return text.replace("|", "/").replace("\n", " ").strip() or "-"


def _block(record: Record) -> list[str]:
    """단계 결과 파일을 고치지 않고 — Markdown 은 그대로, 글 · JSON 은 펜스로."""
    if record.file is None or not record.file.is_file():
        return []
    body = record.file.read_bytes().decode("utf-8", errors="replace").rstrip("\n")
    if not body:
        return []
    code = record.state if record.code is None else f"종료 {record.code}"
    head = f"<!-- 단계 {record.step.key} — 결과 파일 {record.file.name} · {code} -->"
    if record.step.suffix == ".md":
        content = [body]
    else:
        fence = "json" if record.step.suffix == ".json" else "text"
        content = [f"```{fence}", body, "```"]
    return ["", head, "", *content, "", f"<!-- 단계 {record.step.key} 끝 -->"]


def render_summary(run: Run) -> str:
    done = [record for record in run.records if record.state in {"끝", "안 함", "끊김"}]
    zero = sum(record.code == 0 for record in run.records)
    skipped = sum(record.state == "안 함" for record in run.records)
    other = len(done) - zero - skipped
    total = len(run.records)
    if run.finished:
        state = f"{STATE_PREFIX}{run.state}"
    else:
        current = next((record for record in run.records if record.state == "도는 중"), None)
        now = f" · 지금 `{current.step.key}`({current.started_at} 시작)" if current else ""
        state = f"{STATE_PREFIX}진행 중 — {len(done)}/{total}{now}"
    lines = [
        COMMENT,
        "",
        TITLE,
        "",
        state,
        f"- 시작 {run.started_at} · {run.stamp} · 사본 `{DATABASE_NAME}` · `{EQUIPMENT_NAME}`"
        f"(경로는 적지 않는다) · {run.tree_note} · 걸린 시간 "
        f"{time.monotonic() - run.began:.1f}초",
        f"- 단계 {total} = 종료0 {zero} + 그밖 {other} + 안함 {skipped} + 남음 {total - len(done)}",
        "",
        "| 차례 | 키 | 단계 | 경계 | 종료 | 초 | 결과 파일 | 요지 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for number, record in enumerate(run.records, start=1):
        code = record.state if record.code is None else str(record.code)
        seconds = "-" if record.seconds is None else f"{record.seconds:.1f}"
        file = "-" if record.file is None else f"`{record.file.name}`"
        lines.append(
            f"| {number} | `{record.step.key}` | {record.step.title} | {record.step.boundary} | "
            f"{_cell(code)} | {seconds} | {file} | {_cell(record.gist)} |"
        )
    if USER_SHARES:
        lines += [
            "",
            f"- {BOUNDARY_USER} — 묶음이 돌리지 않는다(사용자가 별도 창에서 친다)",
            "",
            "| 키 | 무엇 | 까닭 | 사용자 창 한 줄 |",
            "|---|---|---|---|",
            *[
                f"| `{share.key}` | {share.title} | {share.reason} | `{share.line}` |"
                for share in USER_SHARES
            ],
        ]
    for record in run.records:
        lines += _block(record)
    return "\n".join(lines) + "\n"


def write_summary(run: Run) -> None:
    try:
        run.output.write_bytes(render_summary(run).encode("utf-8"))
    except OSError as exc:
        print(f"요약 파일에 쓰지 못했습니다 — {type(exc).__name__}", file=sys.stderr, flush=True)


def write_stop(output: Path, line: str) -> None:
    """돌기 전에 멈춘 실행의 요약 — 머리와 상태 한 줄."""
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        text = "\n".join([COMMENT, "", TITLE, "", f"{STATE_PREFIX}멈춤 — {line}"]) + "\n"
        output.write_bytes(text.encode("utf-8"))
    except OSError:
        pass


# ---------------------------------------------------------------------------------- 요지


def _text(path: Path | None) -> str:
    if path is None or not path.is_file():
        return ""
    return path.read_bytes().decode("utf-8", errors="replace")


def _last_line(text: str) -> str:
    lines = [line.strip().lstrip("-").strip() for line in text.splitlines() if line.strip()]
    lines = [line for line in lines if not line.startswith("<!--")]
    return lines[-1][:160] if lines else "결과 파일 비었음"


def _gist_counts(text: str) -> str:
    lines = [line for line in text.splitlines() if line.strip()]
    failed = sum(bool(re.match(r"^\w+ 실패 \w+$", line)) for line in lines)
    found = re.search(r"^migration (\S+) equipment_migration (\S+)", text, re.MULTILINE)
    numbers = f" · 번호 {found.group(1)}/{found.group(2)}" if found else ""
    before = " · 사본 0039 전" if "사본 0039 전" in text else ""
    return f"줄 {len(lines)} · 실패 {failed}{numbers}{before}"


def _gist_real(text: str) -> str:
    blocks = len(re.findall(r"^### 8-\d+", text, re.MULTILINE))
    stopped = text.count("블록이 멈췄다")
    summary = text.split("### 전송용 요약", 1)
    lines = len(re.findall(r"^- 8-", summary[1], re.MULTILINE)) if len(summary) == 2 else 0
    cut = " · 중단" if "(중단 — 여기까지)" in text else ""
    return f"블록 {blocks} · 멈춤 {stopped} · 요약 줄 {lines}{cut}"


def _gist_wf(text: str) -> str:
    tables = len(re.findall(r"^\s+(?:ref_data|rev_data)\.\w+", text, re.MULTILINE))
    return f"표 {tables} · 읽지 못함 {text.count('읽지 못함')}"


def _gist_revisions(text: str) -> str:
    row = re.search(r"^\| \*\*합계\*\* \|(.+)\|\s*$", text, re.MULTILINE)
    if row is None:
        return _last_line(text)
    cells = [cell.strip() for cell in row.group(1).split("|")]
    if len(cells) < 10:
        return _last_line(text)
    revisions, done, stopped, secure, blocked, unread = cells[1:7]
    if "- 공식버전 — 이력 없음" in text:
        density = "최신공식 없음"
    else:
        density = "최신공식Density " + ("ok" if re.search(r"· Density 됨 ·", text) else "ng")
    return (
        f"리비전 {revisions} = 됨 {done} + 멈춤 {stopped} + 확보율멈춤 {secure} + 막힘 {blocked} "
        f"+ 읽지못함 {unread}; 겹친키 {cells[9]}; {density}"
    )


def _json(text: str) -> dict[str, object] | None:
    try:
        loaded = json.loads(text)
    except ValueError:
        return None
    return loaded if isinstance(loaded, dict) else None


def _gist_upeh(text: str) -> str:
    loaded = _json(text)
    seconds = None if loaded is None else loaded.get("assumed_seconds")
    if not isinstance(seconds, int | float):
        return _last_line(text)
    return f"가정 {seconds:g}초 {'ok' if seconds <= 1.0 else 'ng'}"


def _gist_screens(text: str) -> str:
    found = re.search(
        r"항목 (\d+) — 기록 (\d+) · 미기록 (\d+) · 안 함 (\d+) · [^·]+ · (.+)$", text, re.MULTILINE
    )
    if found is None:
        return _last_line(text)
    total, recorded, missing, skipped, state = found.groups()
    return f"A {total} = 기록 {recorded} + 미기록 {missing} + 안함 {skipped} · {state.strip('* ')}"


def _gist_home(text: str) -> str:
    loaded = _json(text)
    phases = None if loaded is None else loaded.get("phases")
    if not isinstance(phases, list):
        return _last_line(text)
    seconds = {
        str(phase.get("phase")): phase.get("seconds") for phase in phases if isinstance(phase, dict)
    }
    skipped = sum(1 for phase in phases if isinstance(phase, dict) and phase.get("skipped"))
    parts = [f"단계 {len(phases)} · 건너뜀 {skipped}"]
    for name, label in (("cold_summary", "cold"), ("warm_summary", "warm")):
        value = seconds.get(name)
        if isinstance(value, int | float):
            parts.append(f"{label} {value:g}초")
    return " · ".join(parts)


GISTS: Final[dict[str, Callable[[str], str]]] = {
    "counts": _gist_counts,
    "real": _gist_real,
    "legacy": _gist_real,
    "wf": _gist_wf,
    "revisions": _gist_revisions,
    "upeh": _gist_upeh,
    "screens": _gist_screens,
    "home": _gist_home,
}


def gist(step: Step, code: int, text: str, crash: str | None) -> str:
    """요지 한 줄 — 개수 · ok/ng. 종료 0 이 아니면 결과 파일의 끝 줄(고정 글 · 종류뿐이다)."""
    if crash is not None:
        return f"{crash} · {_last_line(text)}" if text.strip() else crash
    if code != 0:
        return _last_line(text)
    try:
        return GISTS[step.key](text)
    except Exception as exc:  # noqa: BLE001 — 요지를 못 지어도 단계 기록은 남긴다
        return f"요지 못 지음({type(exc).__name__})"


def crash_kind(stderr: bytes) -> str | None:
    """처리 안 된 예외면 그 종류 이름만 — 문구에는 식별값이 실린다."""
    text = stderr.decode("utf-8", errors="replace")
    if "Traceback (most recent call last):" not in text:
        return None
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    found = re.match(r"^([A-Za-z_][\w.]*)(?::|$)", lines[-1]) if lines else None
    return f"처리 안 된 예외 {found.group(1).rsplit('.', 1)[-1] if found else '알 수 없음'}"


# ---------------------------------------------------------------------------------- 실행


@dataclass(frozen=True)
class Plan:
    root: Path
    database: Path
    equipment: Path
    output: Path
    playwright_dir: Path | None
    port: int
    ignore_other_apps: bool
    data_dir: Path | None
    tree: Path | None
    tree_note: str


def command_for(step: Step, plan: Plan) -> tuple[list[str] | None, str]:
    """(argv, 까닭). 돌릴 수 없으면 argv 없이 「안 함」 까닭."""
    output = str(step_file(plan.output, step))
    database = ["--database", str(plan.database)]
    equipment = ["--equipment-database", str(plan.equipment)]
    script = str(plan.root / "scripts" / step.script)
    if step.key == "counts":
        args = [*database, *equipment]
    elif step.key == "real":
        args = ["--only", REAL_DATA_BLOCKS, *database, *equipment]
    elif step.key == "legacy":
        args = ["--only", LEGACY_BLOCK, *database, *equipment]
    elif step.key in {"wf", "revisions"}:
        args = database
    elif step.key in {"upeh", "home"}:
        if plan.data_dir is None:
            return None, "두 사본이 한 폴더에 정한 이름으로 있지 않다(--data-dir 를 못 지음)"
        args = ["--data-dir", str(plan.data_dir)]
    elif step.key == "screens":
        if plan.playwright_dir is None:
            return None, "--playwright-dir 없음"
        if plan.tree is None:
            return None, plan.tree_note
        script = str(plan.tree / "scripts" / step.script)
        args = ["--port", str(plan.port), "--playwright-dir", str(plan.playwright_dir)]
        if plan.ignore_other_apps:
            args.append("--ignore-other-apps")
    else:
        return None, "모르는 단계"
    return [sys.executable, script, *args, "--output", output], ""


def child_env(source: Path) -> dict[str, str]:
    """단계 프로세스의 환경 — 그 트리의 `src` 를 앞에, 자동 갱신 실행 허락은 뺀다."""
    env = os.environ.copy()
    env.pop("CAPA_AUTO_OFFICIAL_UPDATE", None)
    env["PYTHONIOENCODING"] = "utf-8"
    current = env.get("PYTHONPATH")
    env["PYTHONPATH"] = os.pathsep.join([str(source / "src"), *([current] if current else [])])
    return env


def _die_with_parent() -> None:
    """Linux: 묶음이 끝나면 단계 프로세스도 SIGTERM 을 받는다(자식에서 돈다)."""
    import ctypes
    import signal

    libc = ctypes.CDLL("libc.so.6", use_errno=True)
    libc.prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG


Runner = Callable[[list[str], Path, dict[str, str]], tuple[int, bytes]]


def run_process(command: list[str], cwd: Path, env: dict[str, str]) -> tuple[int, bytes]:
    """단계 하나 — 표준 출력은 버리고(같은 글이 `--output` 에 있다) 표준 오류는 메모리로만."""
    process = subprocess.Popen(  # noqa: S603 — 정한 스크립트와 인자만
        command,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        preexec_fn=_die_with_parent if sys.platform.startswith("linux") else None,
    )
    try:
        _, stderr = process.communicate()
    except KeyboardInterrupt:
        # 같은 콘솔의 Ctrl+C 는 단계도 받는다 — 제 정리(띄운 앱 끄기)를 할 틈을 준다.
        try:
            process.wait(timeout=30)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        raise
    return process.returncode, stderr or b""


def execute(run: Run, plan: Plan, runner: Runner) -> None:
    for record in run.records:
        command, reason = command_for(record.step, plan)
        if command is None:
            record.state, record.gist = "안 함", f"안 함 — {reason}"
            write_summary(run)
            continue
        record.state = "도는 중"
        record.started_at = datetime.now().strftime("%H:%M")
        record.file = step_file(plan.output, record.step)
        write_summary(run)
        print(f"· {record.step.key} — {record.step.title} …", file=sys.stderr, flush=True)
        began = time.monotonic()
        source = plan.tree if record.step.copy_tree and plan.tree is not None else plan.root
        try:
            code, stderr = runner(command, source, child_env(source))
        except KeyboardInterrupt:
            record.state, record.seconds = "끊김", time.monotonic() - began
            record.gist = "중단(KeyboardInterrupt)"
            raise
        except OSError as exc:
            code, stderr = EXIT_NOT_READY, b""
            record.gist = f"시작 못함 {type(exc).__name__}"
        record.seconds = time.monotonic() - began
        record.code, record.state = code, "끝"
        if record.gist == "-":
            # 종료 0 은 끝까지 돈 단계다 — 표준 오류의 스레드 Traceback 이 요지를 덮지 않게.
            crash = crash_kind(stderr) if code != 0 else None
            record.gist = gist(record.step, code, _text(record.file), crash)
        print(f"  종료 {code} · {record.seconds:.1f}초", file=sys.stderr, flush=True)
        write_summary(run)


def prepare(args: argparse.Namespace, root: Path) -> tuple[Plan | None, str]:
    """(실행 계획, 멈춤 까닭). 경로는 까닭에 넣지 않는다 — 이름만."""
    missing = [
        flag
        for flag, value in (
            ("--database", args.database),
            ("--equipment-database", args.equipment_database),
            ("--output", args.output),
        )
        if value is None
    ]
    if missing:
        return None, f"인자가 없다: {', '.join(missing)}"
    database, equipment = Path(args.database), Path(args.equipment_database)
    output = Path(os.path.abspath(Path(args.output).expanduser()))
    if inside_repository(output, root):
        return None, "--output 이 저장소 안이거나 장치 · UNC 경로다 — 저장소 밖 파일을 준다"
    if operational_database(database, root) or operational_database(equipment, root):
        return None, (
            "운영 DB 자리(운영 DB 와 같은 파일 · 저장소 data 와 그 아래 · git 저장소 안)는 받지 "
            "않는다 — 저장소 밖 사본을 준다. 단계를 하나도 돌리지 않았다"
        )
    absent = [path.name for path in (database, equipment) if not path.is_file()]
    if absent:
        return None, f"사본 파일이 없다: {', '.join(absent)}"
    if database.resolve() == equipment.resolve():
        return None, "두 사본이 같은 파일이다"
    tree, note = copy_tree(database, equipment, root)
    plan = Plan(
        root=root,
        database=database.resolve(),
        equipment=equipment.resolve(),
        output=output,
        # 화면 확인은 사본 트리에서 돈다 — 상대 경로는 친 자리 기준으로 굳힌다.
        playwright_dir=(
            None
            if args.playwright_dir is None
            else Path(os.path.abspath(Path(args.playwright_dir).expanduser()))
        ),
        port=int(args.port),
        ignore_other_apps=bool(args.ignore_other_apps),
        data_dir=copy_data_dir(database, equipment),
        tree=tree,
        tree_note=note,
    )
    return plan, ""


def _use_utf8_output() -> None:
    # 사내 Windows 콘솔 기본 코드페이지(cp949)는 이 출력의 기호를 못 쓴다.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass


def main(
    argv: Sequence[str] | None = None,
    *,
    root: Path = PROJECT_ROOT,
    runner: Runner = run_process,
) -> int:
    _use_utf8_output()
    args = parse_args(argv)
    if args.list:
        print(render_list())
        return EXIT_OK
    steps, reason = select_steps(args.steps)
    if steps is None:
        print(reason)
        return EXIT_NOT_READY
    plan, reason = prepare(args, root)
    if plan is None:
        print(reason)
        if args.output is not None and not inside_repository(Path(args.output), root):
            write_stop(Path(args.output), reason)
        return EXIT_NOT_READY
    try:
        plan.output.parent.mkdir(parents=True, exist_ok=True)
        # 지난 실행의 단계 파일 — 이번에 안 한 단계가 옛 파일로 읽히지 않게.
        for step in steps:
            step_file(plan.output, step).unlink(missing_ok=True)
    except OSError as exc:
        print(f"출력 폴더를 준비하지 못했습니다 — {type(exc).__name__}")
        return EXIT_NOT_READY
    run = Run(
        records=[Record(step) for step in steps],
        output=plan.output,
        began=time.monotonic(),
        started_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
        stamp=applied_stamp(root),
        tree_note=plan.tree_note,
    )
    try:
        execute(run, plan, runner)
    except KeyboardInterrupt:
        run.finished = True
        done = sum(record.state in {"끝", "안 함", "끊김"} for record in run.records)
        run.state = f"끊김 — 중단(KeyboardInterrupt) · {done}/{len(run.records)}"
        write_summary(run)
        raise
    run.finished = True
    problems = [record for record in run.records if record.code != 0]
    run.state = f"끝 — 종료 {EXIT_STEP_PROBLEM if problems else EXIT_OK}"
    write_summary(run)
    print(f"{run.state} · 요약 {plan.output.name}", flush=True)
    return EXIT_STEP_PROBLEM if problems else EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
