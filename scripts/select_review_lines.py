# Purpose: 리뷰 확인 줄 등록부와 앞 배포 뒤 git 변경을 견주어 이번 배포 7장에 실을
# 확인 줄을 골라 Markdown 으로 찍는다.

"""리뷰 확인 줄 고르기 — 정본 개발 에이전트가 사외에서 배포 패키지를 지을 때 친다
(사내는 치지 않는다).

    python scripts/select_review_lines.py               # 가장 최근 deploy/* 태그와 견줌
    python scripts/select_review_lines.py --since <태그|커밋>
    python scripts/select_review_lines.py --table       # 등록부 전체 표

등록부는 `docs/reference/review_lines.json` 하나다(런북 5장 「리뷰 확인 줄은 꼭 필요한
것만」). 항목마다 갈래가 있다 — `open`(열린 물음 — `waits` 글이 `docs/TODO.md` 열린 항목에
있는 동안 실음) · `guard`(안전 — 늘 실음, `self` 면 값이 설 때만 저절로 섬) ·
`conditional`(이번 변경 — `when` 이 설 때만 실음).

`when` 의 칸:

- `paths` — 바뀐 경로 glob(fnmatch 꼴 — `*` 는 `/` 도 넘는다). `@이름` 은 등록부
  `path_groups` 의 묶음.
- `migrations` — `{"simulation": true | [낮은, 높은], "equipment": …}` — 그 DB 에 새
  마이그레이션 파일이 있으면.
- `tables` — 새 마이그레이션 SQL 이 건드린 표 이름(스키마를 뺀 이름).
- `with` — 함께 실리는 항목 id(그 가운데 하나가 실리면).
- `value` — 스크립트가 찍은 값이 그 꼴일 때만 서는 줄 — 「값이 서야 싣는 줄」 로 따로.
- `manual` — 기계로 못 가르는 조건 — 「사람이 판정할 줄」 로 따로(기본은 뺌, 서면 싣는다).
  걷음 판정 항목은 「걷은 줄」 로 id 만 낸다(다시 실을 조건은 `--table`).

감사 판정(`audit`)이 「권장 · 보드 대기」 인 항목은 답이 오기 전이라 지금대로 싣는다(`now` 가
「없음」 인 새 줄은 싣지 않는다 — 머리 괄호 끝 「보드 대기 d」 는 그런 항목이 있을 때만).
「합침」 은 `into` 항목이 같은 값을 싣는다. 항목의 `fold` 는 압축본에서 접는 법이다 — `value`
(판정 · 열린 물음 줄 — 늘 값) · `same`(앞 압축본에 값으로 있던 것과 같으면 `=<stamp>`, 보드
fold-rule). 등록부 `repeat_answer.enabled` 가 켜져 있으면(보드 repeat-answer (나)) 실린 물음
줄 가운데 받은 답 표지(`answers` — `scripts/record_review_answers.py` 가 적음)가 끝에서
`same_in_a_row` 번 이어 「앞과 같음」 인 것을 「닫을 후보」 로 띄운다 — 안전 줄은 정상이면 늘 같은
답이라 띄우지 않는다(표지는 적어 둔다). 정본 개발 에이전트가 기록을
보고 닫거나(항목을 걷거나 고침) 남긴다(`record_review_answers.py --keep` — 그 뒤 답만 다시 센다).
가를 수 없을 때만 보드로 묻는다.

출력 머리는 7-0 머리 꼴 「이번 확인 줄 n(물음 a · 안전 b · 이번 변경 c) — 사용자 손 n ·
대략 m분」(닫을 후보가 있으면 끝에 「 · 닫을 후보 k」)이고, 확인 묶음
(`scripts/run_deploy_checks.py`)에 줄 `--steps` 값을 함께 낸다. 읽기만 한다(git 과 파일).
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

PROJECT_ROOT: Final = Path(__file__).resolve().parents[1]
REGISTRY: Final = Path("docs/reference/review_lines.json")
TODO: Final = Path("docs/TODO.md")
MIGRATION_DIRS: Final[Mapping[str, str]] = {
    "simulation": "src/capa_simulation/persistence/migrations",
    "equipment": "src/capa_simulation/persistence/equipment_migrations",
}
KINDS: Final = ("open", "guard", "conditional")
NAMESPACES: Final = (
    "summary",
    "count",
    "line",
    "screen",
    "step",
    "share",
    "admin",
    "review",
    "runbook",
    "new",
)
CONDITIONS: Final = ("paths", "migrations", "tables", "with", "value", "manual")
STATES: Final = ("확정", "권장 · 보드 대기", "권장 · 보드 밖")
PENDING: Final = "권장 · 보드 대기"
# 압축본에서 접는 법(항목 `fold` — 검산기 `inspect_real_data_checks.py --check-summary` 도 읽는다).
FOLD_VALUE: Final = "value"
FOLD_SAME: Final = "same"
FOLDS: Final = (FOLD_VALUE, FOLD_SAME)
# 받은 답 표지를 적는 갈래(실린 물음 · 안전 줄) — 「닫을 후보」 는 그 가운데 물음 줄만.
REPEAT_KINDS: Final = ("open", "guard")
VERDICTS: Final = (
    "걷음",
    "조건부",
    "합침",
    "남김-열린 물음",
    "남김-안전",
    "이미 조건부",
    "새 항목",
    "에이전트 몫",
    "접기 규칙",
)
# 확인 묶음 단계 차례(`run_deploy_checks.STEPS` — 시험이 맞댄다). 8장 요약 키 가운데 `8-2*` 는
# `legacy` 단계(8-2 기존 결과 대조 — 보드 legacy-agent (가)), `8-5*` 는 묶음 밖, 나머지는 `real`.
STEP_ORDER: Final = ("counts", "real", "legacy", "wf", "revisions", "upeh", "screens", "home")
LEGACY_STEP: Final = "legacy"
_MIGRATION_FILE: Final = re.compile(r"^(\d{4})_[\w-]+\.sql$")
_SQL_TABLE: Final = re.compile(
    r"\b(?:CREATE\s+(?:OR\s+REPLACE\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?"
    r"|ALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?"
    r"|INSERT\s+(?:OR\s+\w+\s+)?INTO\s+"
    r"|UPDATE\s+"
    r"|DELETE\s+FROM\s+"
    r"|DROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?"
    r"|CREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?\w+\s+ON\s+)"
    r"([A-Za-z_][\w.]*)",
    re.IGNORECASE,
)

Item = dict[str, Any]


# ---------------------------------------------------------------------------------- 등록부 · TODO


def load_registry(path: Path) -> dict[str, Any]:
    """등록부 JSON 을 읽는다 — 꼴 검사는 시험(`tests/test_review_lines.py`)이 맡는다."""
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def _flat(lines: Iterable[str]) -> str:
    text = " ".join(line.strip() for line in lines)
    text = re.sub(r"~~.*?~~", "", text)
    return re.sub(r"\s+", " ", text).strip()


def open_todo_blocks(text: str) -> list[str]:
    """`docs/TODO.md` 의 열린 항목 글 — 맨 앞 `- [ ]` · `- [~]` 항목과 4장(답 대기 정본)의
    지우지 않은 맨 앞 항목. 아래 들여 쓴 줄까지 한 줄로 펴고 `~~지운 글~~` 을 뺀다."""
    blocks: list[list[str]] = []
    current: list[str] | None = None
    chapter_four = False
    for line in text.splitlines():
        if line.startswith("## "):
            chapter_four = line.startswith("## 4.")
        if line.startswith("#") or line.startswith("- "):
            if current is not None:
                blocks.append(current)
                current = None
            opened = line.startswith(("- [ ] ", "- [~] "))
            pending = chapter_four and line.startswith("- ") and not line.startswith("- ~~")
            if opened or pending:
                current = [line]
            continue
        if current is not None:
            current.append(line)
    if current is not None:
        blocks.append(current)
    return [_flat(block) for block in blocks]


def waits_open(waits: str, blocks: Sequence[str]) -> bool:
    """`waits` 글(공백은 하나로 본다)이 열린 TODO 항목 글 안에 그대로 있나."""
    needle = re.sub(r"\s+", " ", waits).strip()
    return bool(needle) and any(needle in block for block in blocks)


# ---------------------------------------------------------------------------------- git


@dataclass(frozen=True)
class Changes:
    """앞 배포 뒤 바뀐 것 — 경로 · 새 마이그레이션 번호 · 새 마이그레이션이 건드린 표."""

    since: str
    head: str
    paths: tuple[str, ...]
    migrations: Mapping[str, tuple[int, ...]]
    tables: frozenset[str]


def git_text(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return done.stdout


def latest_deploy_tag(repo: Path) -> str | None:
    """HEAD 에 든 `deploy/*` 태그 가운데 가장 늦은 것(이름이 곧 시각 — `deploy/YYYYMMDDHHMM`)."""
    tags = [t for t in git_text(repo, "tag", "-l", "deploy/*", "--merged", "HEAD").split() if t]
    return max(tags) if tags else None


def sql_tables(sql: str) -> set[str]:
    """SQL 이 만들거나 고치거나 쓰는 표 이름(스키마를 뺀 소문자) — 줄 주석은 뺀다."""
    body = re.sub(r"--[^\n]*", "", sql)
    return {name.rsplit(".", 1)[-1].lower() for name in _SQL_TABLE.findall(body)}


def collect_changes(repo: Path, since: str) -> Changes:
    head = git_text(repo, "rev-parse", "--short=12", "HEAD").strip()
    git_text(repo, "rev-parse", "--verify", f"{since}^{{commit}}")
    listing = git_text(repo, "diff", "--name-status", "--no-renames", since, "HEAD")
    paths: list[str] = []
    added: list[str] = []
    for row in listing.splitlines():
        status, _, path = row.partition("\t")
        if not path:
            continue
        paths.append(path)
        if status.startswith("A"):
            added.append(path)
    migrations: dict[str, list[int]] = {db: [] for db in MIGRATION_DIRS}
    tables: set[str] = set()
    for path in added:
        folder, _, name = path.rpartition("/")
        for db, place in MIGRATION_DIRS.items():
            match = _MIGRATION_FILE.match(name)
            if folder == place and match:
                migrations[db].append(int(match.group(1)))
                tables |= sql_tables(git_text(repo, "show", f"HEAD:{path}"))
    return Changes(
        since=since,
        head=head,
        paths=tuple(sorted(paths)),
        migrations={db: tuple(sorted(numbers)) for db, numbers in migrations.items()},
        tables=frozenset(tables),
    )


# ---------------------------------------------------------------------------------- 고르기


def expand_patterns(patterns: Iterable[str], groups: Mapping[str, Sequence[str]]) -> list[str]:
    """`@이름` 을 등록부 `path_groups` 의 glob 들로 편다."""
    out: list[str] = []
    for pattern in patterns:
        if pattern.startswith("@"):
            out.extend(groups[pattern[1:]])
        else:
            out.append(pattern)
    return out


def fired(
    when: Mapping[str, Any],
    changes: Changes,
    groups: Mapping[str, Sequence[str]],
    loaded: Iterable[str] = (),
) -> list[str]:
    """기계로 판정하는 조건(`paths` · `migrations` · `tables` · `with`) 가운데 선 것의 까닭."""
    reasons: list[str] = []
    patterns = expand_patterns(when.get("paths", ()), groups)
    hits = [p for p in changes.paths if any(fnmatch.fnmatch(p, g) for g in patterns)]
    if hits:
        more = f" 외 {len(hits) - 1}" if len(hits) > 1 else ""
        reasons.append(f"경로 {hits[0]}{more}")
    for db, span in when.get("migrations", {}).items():
        numbers = changes.migrations.get(db, ())
        if span is not True:
            numbers = tuple(n for n in numbers if span[0] <= n <= span[1])
        if numbers:
            reasons.append(f"{db} 마이그레이션 " + " · ".join(f"{n:04d}" for n in numbers))
    tables = sorted(set(when.get("tables", ())) & changes.tables)
    if tables:
        reasons.append("표 " + " · ".join(tables))
    together = sorted(set(when.get("with", ())) & set(loaded))
    if together:
        reasons.append("함께 " + " · ".join(together))
    return reasons


@dataclass
class Selection:
    """고른 결과 — 실을 줄 넷 갈래와 따로 낼 목록."""

    changes: Changes
    ask: list[Item] = field(default_factory=list)
    safety: list[Item] = field(default_factory=list)
    change: list[tuple[Item, list[str]]] = field(default_factory=list)
    pending: list[Item] = field(default_factory=list)
    on_value: list[Item] = field(default_factory=list)
    to_judge: list[Item] = field(default_factory=list)
    dropped: list[Item] = field(default_factory=list)
    closed: list[Item] = field(default_factory=list)
    folded: list[Item] = field(default_factory=list)
    left_out: list[Item] = field(default_factory=list)
    close_candidates: list[Item] = field(default_factory=list)

    def loaded(self) -> list[Item]:
        return [*self.ask, *self.safety, *(item for item, _ in self.change), *self.pending]


def select(registry: Mapping[str, Any], changes: Changes, todo_text: str) -> Selection:
    """등록부 항목마다 이번 배포에 실을지 가른다(`with` 조건은 나머지를 가른 뒤 한 번 더 본다)."""
    groups: Mapping[str, Sequence[str]] = registry.get("path_groups", {})
    blocks = open_todo_blocks(todo_text)
    chosen = Selection(changes)
    later: list[Item] = []
    for item in registry["items"]:
        audit = item["audit"]
        if audit["state"] == PENDING:
            (chosen.left_out if item.get("now") == "없음" else chosen.pending).append(item)
            continue
        if audit["verdict"] == "합침":
            chosen.folded.append(item)
        elif item["kind"] == "guard":
            (chosen.on_value if item.get("self") else chosen.safety).append(item)
        elif item["kind"] == "open":
            (chosen.ask if waits_open(item["waits"], blocks) else chosen.closed).append(item)
        elif item["when"].get("with"):
            later.append(item)
        else:
            _place_conditional(chosen, item, fired(item["when"], changes, groups))
    loaded_ids = [item["id"] for item in chosen.loaded()]
    for item in later:
        _place_conditional(chosen, item, fired(item["when"], changes, groups, loaded_ids))
    chosen.close_candidates = _close_candidates(registry, chosen)
    return chosen


def _place_conditional(chosen: Selection, item: Item, reasons: list[str]) -> None:
    when = item["when"]
    if reasons:
        chosen.change.append((item, reasons))
    elif "value" in when:
        chosen.on_value.append(item)
    elif item["audit"]["verdict"] == "걷음":
        chosen.dropped.append(item)
    elif "manual" in when:
        chosen.to_judge.append(item)
    else:
        chosen.left_out.append(item)


def repeated(item: Item, times: int) -> bool:
    """받은 답 표지가 끝에서 `times` 번 이어 「앞과 같음」 인가 — `repeat_kept`(남기기로 한 때의
    stamp)까지의 표지는 세지 않는다."""
    kept = str(item.get("repeat_kept", ""))
    tail = [answer for answer in item.get("answers", []) if str(answer["stamp"]) > kept][-times:]
    return len(tail) == times and all(answer.get("same") is True for answer in tail)


def _close_candidates(registry: Mapping[str, Any], chosen: Selection) -> list[Item]:
    rule = registry.get("repeat_answer", {})
    if not rule.get("enabled"):
        return []
    times = int(rule.get("same_in_a_row", 3))
    return [item for item in chosen.ask if repeated(item, times)]


def bundle_steps(items: Iterable[Item]) -> tuple[list[str], list[str]]:
    """실을 줄이 부르는 확인 묶음 단계와 사용자 몫 — 키 이름공간으로 가른다."""
    steps: set[str] = set()
    shares: set[str] = set()
    for item in items:
        for key in item["keys"]:
            space, _, name = key.partition(":")
            base = name.split("#", 1)[0]
            if space == "step":
                steps.add(base)
            elif space == "share":
                shares.add(base)
            elif space == "summary" and base.startswith("8-2"):
                steps.add(LEGACY_STEP)
            elif space == "summary" and not base.startswith("8-5"):
                steps.add("real")
            elif space in ("count", "line"):
                steps.add("counts")
            elif space == "screen":
                steps.add("screens")
            elif space == "review" and base == "6-3a":
                steps.add("revisions")
    ordered = [step for step in STEP_ORDER if step in steps]
    return ordered, sorted(shares)


# ---------------------------------------------------------------------------------- 찍기


def _short(text: str, width: int = 60) -> str:
    return text if len(text) <= width else text[: width - 1] + "…"


def headline(chosen: Selection) -> str:
    """7-0 머리 꼴 한 줄."""
    loaded = chosen.loaded()
    hands = [int(item.get("hand", 0)) for item in loaded]
    parts = [
        f"물음 {len(chosen.ask)}",
        f"안전 {len(chosen.safety)}",
        f"이번 변경 {len(chosen.change)}",
    ]
    if chosen.pending:
        parts.append(f"보드 대기 {len(chosen.pending)}")
    close = f" · 닫을 후보 {len(chosen.close_candidates)}" if chosen.close_candidates else ""
    return (
        f"이번 확인 줄 {len(loaded)}({' · '.join(parts)}) — "
        f"사용자 손 {sum(1 for h in hands if h > 0)} · 대략 {sum(hands)}분{close}"
    )


def _line(item: Item, tail: str = "") -> str:
    hand = int(item.get("hand", 0))
    mark = f" · 손 {hand}분" if hand else ""
    if item.get("fold") == FOLD_VALUE and item["kind"] != "open":
        mark += " · 늘 값"
    return f"- `{item['id']}` {_short(item['plain'])}{mark}{tail}"


def render(chosen: Selection) -> str:
    changes = chosen.changes
    steps, shares = bundle_steps(chosen.loaded())
    new = [
        f"{db} " + " · ".join(f"{n:04d}" for n in numbers)
        for db, numbers in changes.migrations.items()
        if numbers
    ]
    out = [
        headline(chosen),
        "",
        f"- 견준 범위: `{changes.since}` → `{changes.head}` — 바뀐 경로 {len(changes.paths)}"
        f" · 새 마이그레이션 {' / '.join(new) if new else '없음'}",
        f"- 확인 묶음: `--steps {','.join(steps) if steps else '-'}`"
        + (f" · 사용자 몫 {', '.join(shares)}" if shares else ""),
        f"- 빠지는 줄 {len(chosen.left_out) + len(chosen.folded) + len(chosen.dropped)}"
        f"(조건 안 섬 {len(chosen.left_out)} · 합침 {len(chosen.folded)}"
        f" · 걷음 {len(chosen.dropped)}) · 사람이 판정할 줄 {len(chosen.to_judge)}"
        f" · 값이 서야 싣는 줄 {len(chosen.on_value)}",
    ]

    def section(title: str, lines: list[str]) -> None:
        if lines:
            out.extend(["", f"## {title}", *lines])

    section(
        f"물음 {len(chosen.ask)}",
        [_line(item, f" — TODO 「{_short(item['waits'], 40)}」") for item in chosen.ask],
    )
    section(f"안전 {len(chosen.safety)}", [_line(item) for item in chosen.safety])
    section(
        f"이번 변경 {len(chosen.change)}",
        [_line(item, " — " + " · ".join(reasons)) for item, reasons in chosen.change],
    )
    section(
        f"보드 대기 {len(chosen.pending)} — 답이 오기 전이라 지금대로 싣는다",
        [
            _line(item, f" — 권장 {item['audit']['verdict']} ({item['audit'].get('board', '-')})")
            for item in chosen.pending
        ],
    )
    section(
        f"닫을 후보 {len(chosen.close_candidates)} — 같은 답이 거듭 왔다 · 닫거나 남긴다",
        [
            _line(item, f" — 끝 답 {item['answers'][-1]['stamp']}")
            for item in chosen.close_candidates
        ],
    )
    section(
        f"물음이 닫힌 줄 {len(chosen.closed)} — 등록부 항목을 고친다",
        [_line(item, f" — TODO 「{_short(item['waits'], 40)}」 없음") for item in chosen.closed],
    )
    section(
        f"사람이 판정할 줄 {len(chosen.to_judge)} — 기본은 뺀다, 조건이 섰으면 싣는다",
        [_line(item, f" — {_short(item['when']['manual'], 50)}") for item in chosen.to_judge],
    )
    section(
        f"값이 서야 싣는 줄 {len(chosen.on_value)}",
        [
            _line(item, f" — {_short(item.get('when', {}).get('value', '그 꼴일 때만'), 40)}")
            for item in chosen.on_value
        ],
    )
    if chosen.dropped:
        out.extend(
            [
                "",
                f"## 걷은 줄 {len(chosen.dropped)} — 다시 실을 조건은 `--table`",
                " · ".join(f"`{item['id']}`" for item in chosen.dropped),
            ]
        )
    return "\n".join(out) + "\n"


def render_table(registry: Mapping[str, Any]) -> str:
    """등록부 전체 표 — 항목마다 갈래 · 감사 · 키 · 조건 · 손."""
    out = ["| id | 갈래 | 감사 | 키 | 기다림 · 잡는 것 · 조건 | 손 |", "|---|---|---|---|---|---|"]
    for item in registry["items"]:
        audit = item["audit"]
        if item["kind"] == "open":
            what = f"TODO 「{item['waits']}」"
        elif item["kind"] == "guard":
            what = ("(값이 설 때) " if item.get("self") else "") + item.get("catches", "")
        else:
            what = " · ".join(f"{k} {item['when'][k]}" for k in CONDITIONS if k in item["when"])
        verdict = audit["verdict"] + (f" → {audit['into']}" if audit.get("into") else "")
        cells = [
            f"`{item['id']}`",
            item["kind"],
            f"{verdict} ({audit['state']})",
            " ".join(f"`{key}`" for key in item["keys"]),
            _short(what, 80).replace("|", "/"),
            str(item.get("hand", 0)),
        ]
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------------- 진입


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="리뷰 확인 줄 등록부와 앞 배포 뒤 변경으로 이번 7장에 실을 줄을 고른다."
    )
    parser.add_argument("--since", default=None, help="앞 배포 태그나 커밋(기본: 최근 deploy/*)")
    parser.add_argument("--repo", type=Path, default=PROJECT_ROOT, help="git 저장소 뿌리")
    parser.add_argument("--registry", type=Path, default=None, help="등록부(기본: 저장소 안 것)")
    parser.add_argument("--table", action="store_true", help="등록부 전체 표만 찍는다")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    repo: Path = args.repo
    registry = load_registry(args.registry or repo / REGISTRY)
    if args.table:
        sys.stdout.write(render_table(registry))
        return 0
    since = args.since or latest_deploy_tag(repo)
    if since is None:
        print("deploy/* 태그가 없다 — --since 로 앞 배포 커밋을 준다", file=sys.stderr)
        return 2
    try:
        changes = collect_changes(repo, since)
    except subprocess.CalledProcessError as error:
        print(f"git 이 멈췄다: {' '.join(error.cmd[3:])}", file=sys.stderr)
        return 2
    todo_text = (repo / TODO).read_text(encoding="utf-8")
    chosen = select(registry, changes, todo_text)
    sys.stdout.write(render(chosen))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
