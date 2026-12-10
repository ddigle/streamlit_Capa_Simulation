# Purpose: 두 지문 목록(json)을 맞대 어긋난 덩이 · 열 · 행을 사람이 읽는 줄과 JSON 보고로 낸다.

"""지문 대조 견주기.

    python scripts/fp_compare.py <왼쪽.json> <오른쪽.json> [--json <보고.json>] [--show-values]
        [--only-api] [--only <덩이 id 머리>…] [--ignore-header] [--require-filled <덩이 id>…]

- 왼쪽은 보통 기준(지금 앱 — `fp_screens.py` · `fp_service.py`), 오른쪽은 새 판(`fp_api.py` 또는
  같은 길을
  다시 뜬 것)이다. 머리의 입력(DB 원본 바이트) · 「오늘」 · 모듈 판(모듈 켬 회차 — 뿌리 파일 · 끄는
  스위치)이 다르면 견주지 않고 그 줄만 낸다.
- `--only-api` — 등록표에서 새 서버 자리(`api`)가 찬 덩이만(옮긴 화면만 견줄 때). `--only` — 덩이 id
  가 그
  머리로 시작하는 것만.
- `--show-values` — 두 목록 모두 값을 실었을 때(합성 표본 판 `--keep-values`)만 다른 값을 보인다.
- `--ignore-header` — 오늘 · 입력 · 모듈 판이 다른 두 판을 일부러 견줄 때(무엇이 그 값에 기대나
  보기).
- `--require-filled` — 그 덩이들이 두 쪽 모두 있고 비지 않았어야(n ≥ 1) 한다. 견주기는 두 쪽 모두
  없는 덩이를 건너뛰므로, 표본이 그 덩이를 세웠는지(변형 표본의 알림 덩이 등)는 이 깃발로 본다.
- 지문 머리에 회차(`round` — 등록표 `rounds`, 빈 설비 DB 등)가 실렸으면 그 회차의 `require`(두 쪽
  모두 서고 비지 않아야)와 `absent`(「서지 않음」 표기 — 어느 쪽에든 서면 실패)를 함께 본다. 머리 줄
  끝에 그 수를 적는다.
- `--strict` — 경고 줄도 실패로 센다. 사람 검수 없이 자동 확인으로 넘기는 웨이브 관문은 이 깃발로
  돈다(그림 꼴 · 지표 색 · 머리 아이콘 · 보이는 글 못 견줌 같은 경고가 조용히 지나가지 않게).
- `--declared <파일>` — 새 판이 일부러 바꾼 덩이 · 바뀜 꼴 선언
  (`docs/react/fp_declared.json`). 덩이가 선언에 있고 그 줄의 꼴(견줌 줄 `code`)이 선언 꼴에
  들 때만 그 줄을 「선언 n」 으로 따로 세고 실패 · 경고 셈과 종료 코드에서 뺀다. 덩이 id 만으로
  통째 빼지 않는다 — 선언 덩이라도 다른 꼴 줄, 선언 밖 덩이는 그대로다. 값 줄(`<꼴>-values` —
  `--show-values`)은 제 꼴을 따른다. 덩이가 서지 않음 · 갈래 다름 · 회차 세움 · 서지 않음 표기 ·
  갈래 모를 다름(`UNDECLARABLE`)은 선언할 수 없다.

종료 코드: 0 실패 줄 없음(정보 · 경고 줄만 — `--strict` 면 정보 줄만, 선언 줄은 세지 않음) · 1 실패
줄 있음 · 2 파일(지문 목록 · 선언)을 못 읽음.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fp_core  # noqa: E402
import fp_registry  # noqa: E402


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="두 지문 목록을 견준다")
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    parser.add_argument("--json", type=Path, help="보고 JSON(덩이 · 단계 · 줄)을 쓸 곳")
    parser.add_argument("--show-values", action="store_true")
    parser.add_argument("--only-api", action="store_true", help="새 서버 자리가 찬 덩이만")
    parser.add_argument("--only", nargs="*", default=(), help="덩이 id 머리")
    parser.add_argument("--ignore-header", action="store_true")
    parser.add_argument("--strict", action="store_true", help="경고 줄도 실패로 센다(웨이브 관문)")
    parser.add_argument("--registry", type=Path, help="등록표 경로(회차 — 비우면 scripts/…)")
    parser.add_argument(
        "--declared",
        type=Path,
        help="일부러 바꾼 덩이 · 꼴 선언(docs/react/fp_declared.json) — 그 꼴 줄은 따로 센다",
    )
    parser.add_argument(
        "--require-filled",
        nargs="*",
        default=(),
        help="두 쪽 모두 있고 비지 않아야 하는 덩이 id(변형 표본이 세운 덩이)",
    )
    return parser.parse_args(argv)


DECLARED_SCHEMA = "fp-declared/1"
DECLARED_FIELDS = frozenset({"block", "shape", "ledger", "why"})
# 일부러 바꾼 꼴일 수 없는 줄 — 덩이가 한쪽에 없음 · 갈래 다름 · 회차 세움 덩이가 빔 · 서지 않음
# 표기 덩이가 섬 · 갈래 모를 다름. 이 꼴을 적은 선언 파일은 읽지 않는다(종료 2).
UNDECLARABLE = frozenset({"missing", "kind", "unfilled", "stood", "other"})


def load_declared(text: str) -> dict[str, frozenset[str]]:
    """선언 파일 → 덩이 id → 선언 꼴(견줌 줄 `code`) 모음. 꼴이 틀리면 ValueError."""
    data = json.loads(text)
    if not isinstance(data, dict) or data.get("schema") != DECLARED_SCHEMA:
        raise ValueError(f"선언 파일 꼴이 아니다(schema {DECLARED_SCHEMA} 아님)")
    entries = data.get("blocks")
    if not isinstance(entries, list) or not entries:
        raise ValueError("선언 파일에 blocks 목록이 없다")
    declared: dict[str, frozenset[str]] = {}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != DECLARED_FIELDS:
            raise ValueError(f"선언 줄 칸은 {sorted(DECLARED_FIELDS)} 넷이다 — {entry}")
        block, shape = entry["block"], entry["shape"]
        if not isinstance(block, str) or not block or block.startswith("(") or block in declared:
            raise ValueError(f"선언 덩이 id 가 비었거나 머리 줄이거나 겹친다 — {block!r}")
        if (
            not isinstance(shape, list)
            or not shape
            or not all(isinstance(code, str) and code for code in shape)
        ):
            raise ValueError(f"{block}: 바뀜 꼴(shape)은 비지 않은 꼴 이름 목록이다")
        refused = sorted(code for code in shape if code in UNDECLARABLE or code.endswith("-values"))
        if refused:
            raise ValueError(f"{block}: 선언할 수 없는 꼴 {refused}")
        ledger, why = entry["ledger"], entry["why"]
        if (
            not isinstance(ledger, list)
            or not ledger
            or not all(isinstance(i, str) and i for i in ledger)
        ):
            raise ValueError(f"{block}: 장부 id(ledger)는 비지 않은 목록이다")
        if not isinstance(why, str) or not why.strip():
            raise ValueError(f"{block}: 한 줄 까닭(why)이 비었다")
        declared[block] = frozenset(shape)
    return declared


def split_declared(
    findings: Sequence[fp_core.Finding], declared: Mapping[str, frozenset[str]]
) -> tuple[list[fp_core.Finding], list[fp_core.Finding]]:
    """(남는 줄, 선언과 꼴이 맞는 줄). 덩이가 선언에 있고 그 줄의 꼴이 선언 꼴에 들 때만 뗀다 —
    값 줄(`<꼴>-values`)은 제 꼴을 따른다."""
    kept: list[fp_core.Finding] = []
    matched: list[fp_core.Finding] = []
    for finding in findings:
        shape = declared.get(finding.block, frozenset())
        (matched if finding.code.removesuffix("-values") in shape else kept).append(finding)
    return kept, matched


def report(
    left: dict[str, object],
    right: dict[str, object],
    findings: Sequence[fp_core.Finding],
    compared: int,
    *,
    strict: bool = False,
    declared: Sequence[fp_core.Finding] | None = None,
) -> dict[str, object]:
    by_block: dict[str, list[dict[str, str]]] = {}
    for finding in findings:
        by_block.setdefault(finding.block, []).append(finding.as_json())
    out: dict[str, object] = {
        "schema": "fp-report/1",
        "left": left.get("header"),
        "right": right.get("header"),
        "compared": compared,
        "severity": dict(Counter(finding.severity for finding in findings)),
        "failed": fp_core.failed(findings, strict=strict),
        "strict": strict,
        "blocks": by_block,
    }
    if declared is not None:
        # 선언과 꼴이 맞아 실패 · 경고 셈에서 뺀 줄 — `--declared` 를 준 판에만 싣는다.
        apart: dict[str, list[dict[str, str]]] = {}
        for finding in declared:
            apart.setdefault(finding.block, []).append(finding.as_json())
        out["declared"] = {"count": len(declared), "blocks": apart}
    return out


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8")
    args = parse_args(argv)
    try:
        left = fp_core.load_manifest(Path(args.left).read_text(encoding="utf-8"))
        right = fp_core.load_manifest(Path(args.right).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"멈춤 — 지문 목록을 읽지 못했다: {exc}", file=sys.stderr)
        return 2
    declared: dict[str, frozenset[str]] | None = None
    if args.declared is not None:
        try:
            declared = load_declared(Path(args.declared).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"멈춤 — 선언 파일을 읽지 못했다: {exc}", file=sys.stderr)
            return 2
    if args.ignore_header:
        right = {**right, "header": {**right["header"], **{
            key: left["header"].get(key)
            for key in (*fp_core.HEADER_MUST_MATCH, *fp_core.HEADER_MATCH_WHEN_BOTH)
            if key in left["header"]
        }}}  # fmt: skip
    ids = set(left["blocks"]) | set(right["blocks"])
    only: set[str] | None = None
    if args.only_api:
        only = set(fp_registry.load().api_block_ids())
    if args.only:
        prefixed = {bid for bid in ids if bid.startswith(tuple(args.only))}
        only = prefixed if only is None else only & prefixed
    findings = fp_core.compare(left, right, show_values=bool(args.show_values), only=only)
    findings += fp_core.unfilled(left, right, args.require_filled)
    round_name = left["header"].get("round")
    round_note = ""
    if round_name and round_name == right["header"].get("round"):
        # 회차를 고른 판(머리가 다르면 위 견주기가 이미 멈췄다) — 그 회차의 뜻을 세우는 덩이 · 서지
        # 않음 표기 덩이를 등록표에서 읽어 본다(`--only` 로 좁혔으면 그 안만).
        registry = fp_registry.load(
            Path(args.registry) if args.registry else fp_registry.REGISTRY_PATH
        )
        spec = registry.rounds.get(str(round_name))
        if spec is None:
            print(f"멈춤 — 등록표에 없는 회차 {round_name}", file=sys.stderr)
            return 2
        # 좁힘은 덩이 id 머리(`--only`) · 새 서버 자리(`--only-api`)로 — 서 있는 덩이로 좁히면 두 쪽
        # 모두 빠진 세움 덩이가 조용히 빠진다.
        heads = tuple(args.only)
        api_ids = set(registry.api_block_ids()) if args.only_api else None

        def kept(bid: str) -> bool:
            return (not heads or bid.startswith(heads)) and (api_ids is None or bid in api_ids)

        wanted = [bid for bid in spec.require if kept(bid)]
        quiet = [bid for bid in spec.absent if kept(bid)]
        findings += fp_core.unfilled(left, right, wanted)
        findings += fp_core.stood(left, right, quiet)
        round_note = f" · 회차 {round_name}(세움 {len(wanted)} · 서지 않음 {len(quiet)})"
    compared = len(ids if only is None else ids & only)
    both = len(set(left["blocks"]) & set(right["blocks"]) & (ids if only is None else only))
    apart: list[fp_core.Finding] = []
    if declared is not None:
        # 회차 줄까지 모은 뒤에 가른다 — 셈 · 종료 코드는 남는 줄로만.
        findings, apart = split_declared(findings, declared)
    count = Counter(finding.severity for finding in findings)
    head = (
        f"견준 덩이 {compared} · 두 쪽 모두 {both} · 왼쪽 {len(left['blocks'])} · "
        f"오른쪽 {len(right['blocks'])} · 실패 {count['fail']} · 경고 {count['warn']} · "
        f"정보 {count['info']}{f' · 선언 {len(apart)}' if declared is not None else ''}"
        f"{' · 엄격(경고도 실패)' if args.strict else ''}{round_note}"
    )
    if args.show_values:
        # 값 설명 줄(`*-values`)도 실패 · 경고 줄로 서 줄 수가 덩이 수보다 많다 — 깃발 없는 판과
        # 맞댈 수 있게 짚힌 덩이 수를 따로 적는다.
        blocks = {
            severity: len({f.block for f in findings if f.severity == severity})
            for severity in ("fail", "warn", "info")
        }
        head += (
            f" · 짚힌 덩이 실패 {blocks['fail']} · 경고 {blocks['warn']} · 정보 {blocks['info']}"
        )
    print(head)
    for finding in findings:
        print("  " + finding.line())
    for finding in apart:
        # 선언 줄 — 실패 덩이 id 를 옮길 때 이 줄은 빼도 되게 표지를 달리한다.
        print(f"  ◇ {finding.block}: {finding.detail} — 선언")
    if args.json is not None:
        Path(args.json).write_text(
            json.dumps(
                report(
                    left,
                    right,
                    findings,
                    compared,
                    strict=bool(args.strict),
                    declared=apart if declared is not None else None,
                ),
                ensure_ascii=False,
                indent=1,
            ),
            encoding="utf-8",
        )
    return 1 if fp_core.failed(findings, strict=bool(args.strict)) else 0


if __name__ == "__main__":
    raise SystemExit(main())
