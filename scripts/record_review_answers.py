# Purpose: 받은 리뷰 압축본을 앞 압축본과 견주어 등록부 항목마다 받은 답 표지(stamp · 앞과
# 같음/다름)를 적고, 정본 개발 에이전트가 남기기로 한 「닫을 후보」 를 표시한다.

"""받은 답 표지 적기 — 정본 개발 에이전트가 사외에서 리뷰 압축본을 받을 때 친다(사내는 치지 않는다).

    python scripts/record_review_answers.py --stamp <이번 배포> --summary <이번 압축본> \\
        --prev-summary <앞 압축본> [--earlier-summary <더 앞 압축본> …]
    python scripts/record_review_answers.py --keep <항목 id> [--keep <항목 id> …]

압축본 파일은 저장소 밖(사외 worklog)에 두고 경로만 준다. 등록부(`docs/reference/review_lines.json`)
의 물음 · 안전 항목(`open` · `guard` — 걷음 · 합침 판정은 뺀다)마다 그 항목의 키가 가리키는 압축본
줄을 이번 판과 앞 판에서 찾아, 항목의 `answers` 에 `{"stamp": <이번 배포>, "same": true|false}` 를
더한다 — **값은 적지 않는다**(보드 repeat-answer (나)). 같은 stamp 를 다시 치면 그 표지를 갈아
쓰고, 표지는 끝의 `repeat_answer.same_in_a_row` 개만 남긴다. `scripts/select_review_lines.py` 가
이 표지로 「닫을 후보」 를 띄운다.

키 → 압축본 줄(줄 맨 앞 낱말이 키다 — 런북 5장 차례): `summary:<k>` · `review:<k>` 는 `<k>` 줄
(`#칸` 은 그 줄 전체로 본다, `review:판정` 은 stamp 로 시작하는 판정 줄), `count:` · `line:` 은
`7-8` 줄, `screen:` 은 `A` 줄, `admin:` 은 `배포확인` 줄. 그 밖(`step:` · `share:` · `runbook:` ·
`new:`)은 줄이 없다. 8-10 센서스 줄 `8-10 C11 …` 은 `8-10C11` 로 읽는다. 이번 판에 줄이 없으면
표지를 더하지 않는다.

그 판이 묻지 않은 항목 — 받는 때의 등록부에는 그 배포가 나간 뒤 세운 항목도 있다. 한 줄에 여러
항목이 실리므로(`7-8` · `C-DEP`) 줄만 보면 묻지 않은 칸까지 답한 것이 된다. 그래서 태그
`deploy/<stamp>` 의 등록부에 그 항목이 없었거나 그때는 다른 줄을 가리켰으면 표지를 더하지 않는다.
태그를 읽지 못하면 지금 등록부의 모든 항목을 견주고 그렇게 했다고 알린다.

답 없음 — 항목이 가리키는 줄 가운데 하나라도 값이 `na …` · `생략` · `안함 …` ·
`모름` · `스킵` 으로 시작하면 그 판은 「답 없음」 이다(12-12 사용자 — 리뷰에서 뺀
줄은 제외 뜻이 아니다). 이번 판이 답 없음이면 표지를 더하지 않고(같은 답 연속 셈을
잇지도 끊지도 않는다), 앞 판에 줄이 없거나 답 없음이면 `--earlier-summary` 에서
답이 있는 가장 늦은 판과 견주며, 그런 판이 없으면 표지를 더하지 않는다(처음 실린
줄은 다음 판부터 센다).

접힌 줄 — `8장 =<stamp> <키> …` 와 `<키> =<stamp>` 는 그 stamp 압축본의 같은 키 줄 값으로 채워
견준다(앞 판과 `--earlier-summary` 에서 찾는다 — 그 판의 stamp 는 판정 줄 맨 앞). stamp 를 뺀
`<키> =` · `8장 = <키> …` 는 바로 앞 판(이번 판이면 앞 압축본, 앞 판이면 `--earlier-summary`
가운데 그보다 앞선 가장 늦은 판)을 가리킨다 — `=` 뒤 띄어쓰기와 함께 검산기
(`inspect_real_data_checks.py --check-summary`)가 읽는 꼴과 같다. 채우지 못하면 「못 가름」 으로
알리고 그 항목은 표지를 더하지 않는다.

`--keep <id>` 는 「닫을 후보」 를 남기기로 한 항목에 `repeat_kept`(그 항목 끝 표지의 stamp)를
적는다 — 고르는 스크립트는 그 뒤 표지만 다시 센다. 닫기로 했으면 항목을 걷거나 고친다(이 스크립트
몫이 아니다).

종료 코드 0 적음 · 2 인자 · 파일 · stamp 가 맞지 않아 적지 않음.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

import select_review_lines as picker

PROJECT_ROOT: Final = Path(__file__).resolve().parents[1]
STAMP: Final = re.compile(r"\d{12}")
# 접힌 줄 — 한 줄 `<키> =<stamp>` 와 모은 줄 `8장 =<stamp> <키> …`. stamp 가 빠지면 바로 앞 판.
_FOLDED: Final = re.compile(r"=\s*(?P<stamp>\d{12})?")
_FOLDED_MANY: Final = re.compile(r"=\s*(?P<stamp>\d{12})?(?:\s+(?P<names>.+))?")
PRIOR: Final = ""
_BULLET: Final = re.compile(r"^\s*(?:[-*]\s+)?")
# 8-10 센서스 줄은 `8-10 C11 …` 로 찍힌다 — 등록부 키(`summary:8-10C11`)처럼 붙여 읽는다.
CENSUS_HEAD: Final = "8-10"
_CENSUS_ROW: Final = re.compile(r"C\d+")
VERDICT_KEY: Final = "판정"
CH8_FOLD_KEY: Final = "8장"
SKIPPED_VERDICTS: Final = ("걷음", "합침")
LINE_OF_SPACE: Final[Mapping[str, str]] = {
    "count": "7-8",
    "line": "7-8",
    "screen": "A",
    "admin": "배포확인",
}

Item = dict[str, Any]


# ---------------------------------------------------------------------------------- 압축본


@dataclass
class Summary:
    """압축본 한 판 — 판정 줄의 stamp, 키마다 줄 값(맨 앞 낱말을 뗀 나머지), 접힌 키 → 가리킨
    stamp(stamp 없이 접혔으면 `PRIOR` — 바로 앞 판)."""

    stamp: str | None = None
    lines: dict[str, list[str]] = field(default_factory=dict)
    folds: dict[str, str] = field(default_factory=dict)


def parse_summary(text: str) -> Summary:
    """압축본 글을 키 · 값 줄로 읽는다 — 빈 줄 · 코드 울타리는 건너뛰고 글머리 `- ` 는 뗀다."""
    out = Summary()
    for raw in text.splitlines():
        line = _BULLET.sub("", raw).strip()
        if not line or line.startswith("```"):
            continue
        key, _, rest = line.partition(" ")
        rest = re.sub(r"\s+", " ", rest).strip()
        row, _, after = rest.partition(" ")
        if key == CENSUS_HEAD and _CENSUS_ROW.fullmatch(row):
            key, rest = key + row, after
        if out.stamp is None and STAMP.fullmatch(key):
            out.stamp = key
            out.lines.setdefault(VERDICT_KEY, []).append(rest)
            continue
        many = _FOLDED_MANY.fullmatch(rest) if key == CH8_FOLD_KEY else None
        if many:
            words = (many["names"] or "").split()
            for at, name in enumerate(words):
                if _CENSUS_ROW.fullmatch(name) and at and words[at - 1] == CENSUS_HEAD:
                    name = CENSUS_HEAD + name
                out.folds[name] = many["stamp"] or PRIOR
            continue
        one = _FOLDED.fullmatch(rest)
        if one:
            out.folds[key] = one["stamp"] or PRIOR
            continue
        out.lines.setdefault(key, []).append(rest)
    return out


def line_key(key: str) -> str | None:
    """등록부 키가 가리키는 압축본 줄의 맨 앞 낱말 — 줄이 없는 이름공간이면 None."""
    space, _, name = key.partition(":")
    base = name.split("#", 1)[0]
    if space in ("summary", "review"):
        return base
    return LINE_OF_SPACE.get(space)


# 줄 앞의 하위 번호(`1)` · `계획)`)는 건너 읽는다 — `부대 1) na 사용자안함` 도 답 없음이다.
NO_ANSWER = re.compile(r"(?:\S+\)\s*)?(?:na|생략|안함|모름|스킵)(?:\s|$)")


def no_answer(value: tuple[tuple[str, tuple[str, ...]], ...]) -> bool:
    """찾은 줄 가운데 하나라도 「답 없음」(`na …` · `생략` · `안함 …` · `모름` · `스킵`)인가 —
    한 줄만 빠져도 그 항목은 이번 판에 다 답하지 않았다(닫을 후보의 근거가 되지 않게)."""
    return any(NO_ANSWER.match(text) for _, rows in value for text in rows)


@dataclass(frozen=True)
class Look:
    """한 항목을 한 판에서 찾은 결과 — `missing`(줄 없음) · `unknown`(접혔는데 채우지 못함) · 값."""

    missing: bool = False
    unknown: bool = False
    value: tuple[tuple[str, tuple[str, ...]], ...] = ()


def _folded_to(summary: Summary, name: str) -> str | None:
    """그 키가 접혀 가리킨 stamp — 센서스 줄(`8-10C11`)은 `8-10` 으로 접혀도 그 줄로 본다."""
    if name in summary.folds:
        return summary.folds[name]
    head, row = name[: len(CENSUS_HEAD)], name[len(CENSUS_HEAD) :]
    if head == CENSUS_HEAD and _CENSUS_ROW.fullmatch(row):
        return summary.folds.get(CENSUS_HEAD)
    return None


def look(
    item: Item,
    summary: Summary,
    book: Mapping[str, Summary],
    prior: Summary | None = None,
) -> Look:
    """항목의 키가 가리키는 줄들을 한 판에서 찾는다 — 접힌 줄은 가리킨 판(stamp 없이 접혔으면
    `prior` — 바로 앞 판)의 값으로 채운다."""
    found: list[tuple[str, tuple[str, ...]]] = []
    unknown = False
    for name in dict.fromkeys(k for k in map(line_key, item["keys"]) if k is not None):
        folded = _folded_to(summary, name)
        if name in summary.lines:
            found.append((name, tuple(summary.lines[name])))
        elif folded is not None:
            source = prior if folded == PRIOR else book.get(folded)
            if source is not None and name in source.lines:
                found.append((name, tuple(source.lines[name])))
            else:
                unknown = True
    if unknown:
        return Look(unknown=True)
    return Look(value=tuple(found)) if found else Look(missing=True)


# ---------------------------------------------------------------------------------- 적기


@dataclass
class Report:
    """적은 결과 — 같음 · 다름 · 줄 없음 · 그 판이 묻지 않음 수와 못 가른 항목 id."""

    same: int = 0
    differ: int = 0
    absent: int = 0
    silent: int = 0
    unasked: int = 0
    unresolved: list[str] = field(default_factory=list)

    def line(self) -> str:
        head = (
            f"답 표지 {self.same + self.differ}(같음 {self.same} · 다름 {self.differ})"
            f" · 줄 없음 {self.absent} · 답 없음 {self.silent} · 못 가름 {len(self.unresolved)}"
        )
        if self.unresolved:
            head += f" — {' · '.join(self.unresolved)}"
        return head + (f" · 그 판이 묻지 않음 {self.unasked}" if self.unasked else "")


def answered(item: Item) -> bool:
    """받은 답 표지를 적는 항목인가 — 물음 · 안전 갈래, 걷음 · 합침 판정은 뺀다."""
    return item["kind"] in picker.REPEAT_KINDS and item["audit"]["verdict"] not in SKIPPED_VERDICTS


def item_lines(item: Item) -> set[str]:
    """항목의 키가 가리키는 압축본 줄의 맨 앞 낱말 모음."""
    return {name for name in map(line_key, item["keys"]) if name is not None}


def asked_lines(stamp: str, repo: Path = PROJECT_ROOT) -> dict[str, set[str]] | None:
    """그 배포의 등록부가 항목마다 물은 줄 — 태그 `deploy/<stamp>` 를 읽지 못하면 None."""
    try:
        text = picker.git_text(repo, "show", f"deploy/{stamp}:{picker.REGISTRY.as_posix()}")
    except (OSError, subprocess.CalledProcessError):
        return None
    return {item["id"]: item_lines(item) for item in json.loads(text)["items"]}


def _put(item: Item, stamp: str, same: bool, keep: int) -> None:
    answers = [a for a in item.get("answers", []) if a["stamp"] != stamp]
    answers.append({"stamp": stamp, "same": same})
    item["answers"] = sorted(answers, key=lambda a: str(a["stamp"]))[-keep:]


def _prior(summary: Summary, earlier: Sequence[Summary]) -> Summary | None:
    """`summary` 바로 앞 판 — `earlier` 가운데 stamp 가 그보다 앞선 가장 늦은 판(모르면 없음)."""
    if summary.stamp is None:
        return None
    older = [s for s in earlier if s.stamp is not None and s.stamp < summary.stamp]
    return max(older, key=lambda s: str(s.stamp), default=None)


def _last_answer(
    item: Item, earlier: Sequence[Summary], book: Mapping[str, Summary], before: str | None
) -> Look | None:
    """`before` stamp 보다 앞선 판 가운데 그 항목에 답이 있는 가장 늦은 판의 값(없으면 None)."""
    older = sorted(
        (s for s in earlier if s.stamp is not None and (before is None or s.stamp < before)),
        key=lambda s: str(s.stamp),
        reverse=True,
    )
    for at, summary in enumerate(older):
        found = look(item, summary, book, older[at + 1] if at + 1 < len(older) else None)
        if found.unknown:
            return found
        if not found.missing and not no_answer(found.value):
            return found
    return None


def record(
    registry: dict[str, Any],
    stamp: str,
    current: Summary,
    previous: Summary,
    earlier: Sequence[Summary] = (),
    asked: Mapping[str, set[str]] | None = None,
) -> Report:
    """이번 판 줄이 있는 항목마다 앞 판과 견준 표지를 `answers` 에 적는다(등록부를 고친다).

    `asked`(그 배포의 등록부가 물은 줄)를 주면 그 판이 묻지 않은 항목은 건너뛴다."""
    keep = int(registry["repeat_answer"]["same_in_a_row"])
    book = {s.stamp: s for s in (*earlier, previous) if s.stamp is not None}
    before_prior = _prior(previous, earlier)
    report = Report()
    for item in registry["items"]:
        if not answered(item):
            continue
        now = look(item, current, book, previous)
        if now.missing:
            report.absent += 1
            continue
        if asked is not None and not item_lines(item) & asked.get(item["id"], set()):
            report.unasked += 1
            continue
        if not now.unknown and no_answer(now.value):
            report.silent += 1
            continue
        before = look(item, previous, book, before_prior)
        if not before.unknown and (before.missing or no_answer(before.value)):
            last = _last_answer(item, earlier, book, previous.stamp)
            if last is None:
                report.silent += 1
                continue
            before = last
        if now.unknown or before.unknown:
            report.unresolved.append(item["id"])
            continue
        same = now.value == before.value
        _put(item, stamp, same, keep)
        if same:
            report.same += 1
        else:
            report.differ += 1
    return report


def keep_items(registry: dict[str, Any], names: Sequence[str]) -> list[str]:
    """남기기로 한 「닫을 후보」 에 `repeat_kept` 를 적는다 — 적지 못한 id(없음 · 표지 없음)를
    돌려준다."""
    items = {item["id"]: item for item in registry["items"]}
    failed: list[str] = []
    for name in names:
        item = items.get(name)
        if item is None or not item.get("answers"):
            failed.append(name)
            continue
        item["repeat_kept"] = item["answers"][-1]["stamp"]
    return failed


def write_registry(path: Path, registry: Mapping[str, Any]) -> None:
    """등록부를 저장소 꼴(들여쓰기 1 · 한글 그대로 · 끝 줄바꿈 · 줄끝 LF)로 다시 쓴다 —
    Windows 글 모드도 CRLF 로 바꾸지 않게 `newline` 을 준다."""
    text = json.dumps(registry, ensure_ascii=False, indent=1) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------------------------- 진입


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="받은 리뷰 압축본을 앞 압축본과 견주어 등록부에 받은 답 표지를 적는다."
    )
    parser.add_argument("--stamp", default=None, help="이번 배포 stamp(12자리)")
    parser.add_argument("--summary", type=Path, default=None, help="이번 압축본(저장소 밖)")
    parser.add_argument("--prev-summary", type=Path, default=None, help="앞 압축본(저장소 밖)")
    parser.add_argument(
        "--earlier-summary",
        type=Path,
        action="append",
        default=[],
        help="접힌 줄을 채울 더 앞 압축본(여럿)",
    )
    parser.add_argument(
        "--keep", action="append", default=[], help="남기기로 한 닫을 후보 항목 id(여럿)"
    )
    parser.add_argument("--registry", type=Path, default=None, help="등록부(기본: 저장소 안 것)")
    return parser.parse_args(argv)


def _read(path: Path) -> Summary | None:
    if not path.is_file():
        print(f"압축본이 없다: {path.name}", file=sys.stderr)
        return None
    return parse_summary(path.read_text(encoding="utf-8"))


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    path: Path = args.registry or PROJECT_ROOT / picker.REGISTRY
    registry: dict[str, Any] = picker.load_registry(path)
    recording = args.summary is not None or args.prev_summary is not None
    if not recording and not args.keep:
        print("--summary · --prev-summary 나 --keep 을 준다", file=sys.stderr)
        return 2
    lines: list[str] = []
    if recording:
        if args.summary is None or args.prev_summary is None or args.stamp is None:
            print("--stamp · --summary · --prev-summary 를 함께 준다", file=sys.stderr)
            return 2
        if not STAMP.fullmatch(args.stamp):
            print("--stamp 는 12자리 수다", file=sys.stderr)
            return 2
        current = _read(args.summary)
        previous = _read(args.prev_summary)
        earlier = [_read(p) for p in args.earlier_summary]
        if current is None or previous is None or any(s is None for s in earlier):
            return 2
        if current.stamp is not None and current.stamp != args.stamp:
            print(
                f"이번 압축본 판정 줄 stamp 가 --stamp 와 다르다: {current.stamp}", file=sys.stderr
            )
            return 2
        asked = asked_lines(args.stamp)
        report = record(registry, args.stamp, current, previous, [s for s in earlier if s], asked)
        lines.append(report.line())
        if asked is None:
            lines.append(
                f"태그 deploy/{args.stamp} 의 등록부를 읽지 못했다 — 지금 등록부의 모든 항목을 견줌"
            )
    failed = keep_items(registry, args.keep)
    if failed:
        print(f"남기기를 적지 못한 id(없음 · 표지 없음): {' · '.join(failed)}", file=sys.stderr)
        return 2
    if args.keep:
        lines.append(f"남김 {len(args.keep)} — {' · '.join(args.keep)}")
    write_registry(path, registry)
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
