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
- `--declared <파일>` — 새 판이 일부러 바꾼 덩이 선언(`docs/react/fp_declared.json` — 덩이 ·
  꼴 · 좁힘 · 회차 · 장부 id · 까닭). 덩이가 선언에 있고 그 줄의 꼴(견줌 줄 `code`)이 선언 꼴이며
  좁힘이 맞을 때만 그 줄을 「선언 n」(`◇` 줄 수)으로 따로 세고 실패 · 경고 셈과 종료 코드에서
  뺀다. 좁힘 — `figure` 는 trace 수가 같고 `same` 자리 trace 가 값 · 점 행(막대 판정 색 —
  같은 덩이의 그림 꼴 줄도)까지 그대로, `moved` 를 적었으면
  한쪽에만 있는 trace 를 그 수까지 빼고 나머지 trace 가 차례까지 같음(가장 긴 공통 차례)과 한쪽에만
  있는 trace 들의 점 행(`fp_core.point_rows` — customdata 행 + 막대 색 + 풍선 꼴, 점 차례 무시)
  모음이 같음, 항목 꼴(`items` · `text` …)은 빠진 · 새 항목 digest 다중집합이 `left_only` ·
  `right_only` 와 같고(digest 목록의 목록이면 DB 상태마다 다른 후보 — 그 가운데 하나와 같음)
  나머지 항목은 차례까지 같음, `rounds` 를 적었으면 그 회차 판에서만. 그림 좁힘은 trace 만
  본다 — 축(눈금 글 · 범주 · 범위 · 제목) · 주석 글은 덩이 값 해시에만 들어 선언 그림 덩이에서는
  보지 않는다(trace 가 없는 그림은 덩이 통째). 덩이 id 만으로 통째 빼지 않는다 — 선언 덩이라도
  다른 꼴 · 좁힘 밖 줄과 선언 밖 덩이는 그대로다. 이 판은 줄마다 꼴 이름을 대괄호에
  싣고(`✗ <id> [figure]: …`), 좁힘을 벗어난 줄은 까닭 낱말을 붙인다(`[figure:same]` — `round`
  · `n` · `same` · `moved` · `only` · `order`). 값 줄(`<꼴>-values`)은 제 꼴을 따른다. 좁힐
  칸이 없는 꼴(덩이가 서지 않음 · 갈래 다름 · 회차 줄 · 값 줄 · 열 · 행 값 따위 — `NARROWING`
  밖)은 선언할 수 없다.

종료 코드: 0 실패 줄 없음(정보 · 경고 줄만 — `--strict` 면 정보 줄만, 선언 줄은 세지 않음) · 1
실패 줄 있음 · 2 못 읽음 · 못 띄움 · 못 씀(지문 목록 · 선언 · 등록표에 없는 회차 · 깃발 오타 · 보고
json — 멈춤 줄은 파일 자리를 싣지 않는다).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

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


DECLARED_SCHEMA = "fp-declared/2"
DECLARED_FIELDS = frozenset({"block", "shape", "ledger", "why"})
DECLARED_OPTIONAL = frozenset({"rounds"})
LISTLIKE = ("text", "metrics", "items", "alerts", "zip")
# 선언할 수 있는 꼴(견줌 줄 `code`) → 반드시 적을 좁힘 칸. 여기 없는 꼴(덩이가 한쪽에 없음 ·
# 갈래 다름 · 회차 세움 · 서지 않음 표기 · 갈래 모를 다름 · 값 줄 · 머리 줄 · 열 · 행 값 따위)은
# 받지 않는다 — 좁힐 칸 없이 받으면 덩이 id 하나로 그 꼴의 바뀜을 통째 숨긴다.
NARROWING: dict[str, frozenset[str]] = {
    "row-order": frozenset(),  # 내용이 같다는 줄 — 보이는 글은 fp_core 가 차례를 빼고 따로 견준다
    "figure": frozenset({"same"}),  # trace 수가 같고 `same` 자리 trace 는 그대로
    "figure-style": frozenset(),  # 꼴 해시 하나라 좁힐 칸이 없다
    **{kind: frozenset({"left_only", "right_only"}) for kind in LISTLIKE},  # 빠진 · 새 항목 digest
}
# 적어도 되는 좁힘 칸 — `figure.moved`: 한쪽에만 있는 trace 를 그 수까지 빼면 나머지 trace 가
# 차례까지 같아야 한다(trace 하나가 빠지고 끝에 하나가 더해져 사이가 밀린 그림 — 밀린 trace 의 값
# 바뀜 · 자리 바뀜을 `same` 밖에서도 잡는다).
NARROWING_OPTIONAL: dict[str, frozenset[str]] = {"figure": frozenset({"moved"})}


@dataclass(frozen=True)
class Declared:
    """선언 한 덩이 — 꼴 이름 → 좁힘 칸, 회차(없으면 모든 판에 건다)."""

    shape: Mapping[str, Mapping[str, Any]]
    rounds: frozenset[str] | None


def _names(value: object, *, what: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(i, str) and i for i in value):
        raise ValueError(f"{what} — 빈 글 없는 글 목록이어야 한다")
    return value


def only_candidates(narrowing: Mapping[str, Any], key: str) -> list[Counter[str]]:
    """빠진 · 새 항목 좁힘 칸(`left_only` · `right_only`) → 후보 다중집합 목록. digest 글 목록은
    후보 하나, digest 목록의 목록은 DB 상태마다 다른 후보 여럿이다(그 가운데 하나와 같아야). 두
    칸은 따로 맞대므로 두 칸 모두 후보를 적으면 서로 다른 상태의 짝도 받는다 — 지금 선언은 한 칸만
    후보다."""
    given = narrowing.get(key) or []
    if given and all(isinstance(item, list) for item in given):
        return [Counter(candidate) for candidate in given]
    return [Counter(given)]


def _only(block: str, code: str, key: str, value: object) -> None:
    what = f"{block}: {code}.{key}"
    if isinstance(value, list) and value and all(isinstance(item, list) for item in value):
        for candidate in value:
            _names(candidate, what=f"{what} 후보")
        shapes = {json.dumps(sorted(candidate)) for candidate in value}
        if len(value) < 2 or len(shapes) != len(value):
            raise ValueError(f"{what} — 후보 목록은 서로 다른 후보 둘 이상이다(하나면 글 목록)")
        return
    _names(value, what=what)


def _narrowing(block: str, code: str, given: object) -> dict[str, Any]:
    if code not in NARROWING:
        raise ValueError(f"{block}: 선언할 수 없는 꼴 {code!r}(좁힐 칸이 없다)")
    optional = NARROWING_OPTIONAL.get(code, frozenset())
    if not isinstance(given, dict) or not (
        NARROWING[code] <= set(given) <= NARROWING[code] | optional
    ):
        extra = f"(+ {sorted(optional)})" if optional else ""
        raise ValueError(f"{block}: {code} 좁힘 칸은 {sorted(NARROWING[code])}{extra} 이다")
    if code == "figure":
        same = given["same"]
        if (
            not isinstance(same, list)
            or not all(type(i) is int and i >= 0 for i in same)
            or len(set(same)) != len(same)
        ):
            raise ValueError(f"{block}: figure.same 은 겹치지 않는 trace 자리(0 이상) 목록이다")
        if "moved" in given and not (type(given["moved"]) is int and given["moved"] >= 1):
            raise ValueError(f"{block}: figure.moved 는 1 이상 정수(한쪽에만 있는 trace 수 상한)다")
    for key in ("left_only", "right_only"):
        if key in given:
            _only(block, code, key, given[key])
    return dict(given)


def load_declared(text: str) -> dict[str, Declared]:
    """선언 파일 → 덩이 id → 선언(꼴 · 좁힘 · 회차). 꼴이 틀리면 ValueError."""
    data = json.loads(text)
    if not isinstance(data, dict) or data.get("schema") != DECLARED_SCHEMA:
        raise ValueError(f"선언 파일 꼴이 아니다(schema {DECLARED_SCHEMA} 아님)")
    entries = data.get("blocks")
    if not isinstance(entries, list) or not entries:
        raise ValueError("선언 파일에 blocks 목록이 없다")
    declared: dict[str, Declared] = {}
    for entry in entries:
        if not isinstance(entry, dict) or not (
            DECLARED_FIELDS <= set(entry) <= DECLARED_FIELDS | DECLARED_OPTIONAL
        ):
            raise ValueError(
                f"선언 줄 칸은 {sorted(DECLARED_FIELDS)}(+ {sorted(DECLARED_OPTIONAL)}) — {entry}"
            )
        block, shape = entry["block"], entry["shape"]
        if not isinstance(block, str) or not block or block.startswith("(") or block in declared:
            raise ValueError(f"선언 덩이 id 가 비었거나 머리 줄이거나 겹친다 — {block!r}")
        if not isinstance(shape, dict) or not shape:
            raise ValueError(f"{block}: 바뀜 꼴(shape)은 꼴 이름 → 좁힘 칸의 비지 않은 모음이다")
        narrowed = {code: _narrowing(block, code, given) for code, given in shape.items()}
        _names(entry["ledger"], what=f"{block}: 장부 id(ledger)")
        if not entry["ledger"]:
            raise ValueError(f"{block}: 장부 id(ledger)는 비지 않은 목록이다")
        why = entry["why"]
        if not isinstance(why, str) or not why.strip():
            raise ValueError(f"{block}: 한 줄 까닭(why)이 비었다")
        rounds = None
        if "rounds" in entry:
            rounds = frozenset(_names(entry["rounds"], what=f"{block}: rounds"))
            if not rounds:
                raise ValueError(f"{block}: rounds 는 비지 않은 회차 이름 목록이다")
        declared[block] = Declared(narrowed, rounds)
    return declared


def _common_run(x: Sequence[str], y: Sequence[str]) -> int:
    """두 차례의 가장 긴 공통 차례(부분열) 길이 — 겹친 digest 가 있어도 어느 것을 뺄지 고르지
    않는다."""
    row = [0] * (len(y) + 1)
    for item in x:
        diagonal = 0
        for j, other in enumerate(y, 1):
            above = row[j]
            row[j] = diagonal + 1 if item == other else max(row[j], row[j - 1])
            diagonal = above
    return row[-1]


def _one_sided_rows(
    digests: Sequence[str], rows: Sequence[Any], only: Counter[str]
) -> Counter[str]:
    """한쪽에만 있는 trace(`only` — trace digest 다중집합 차)의 점 행 모음. 같은 digest 가 겹치면
    앞 것부터 고른다(digest 가 같으면 customdata 도 같고 막대 색만 다를 수 있다)."""
    left, out = Counter(only), Counter[str]()
    for digest, points in zip(digests, rows, strict=True):
        if left[digest] > 0:
            left[digest] -= 1
            out.update(points)
    return out


def _moved_rows_same(x: Mapping[str, Any], y: Mapping[str, Any]) -> bool:
    """한쪽에만 있는 trace 들의 점 행(`fp_core.point_rows` — customdata 행 + 막대 색 + 풍선 꼴)
    다중집합이 두 쪽에서 같나 — 세운 B/N Top 5 가 눕힌 줄로 옮겨 가도 공정 · 확보율 · Capa · 색 ·
    풍선이 보이는 칸은 그대로여야 한다. 점 차례(달 안 순위 자리)는 보지 않는다. 두 쪽 모두 칸이
    없으면(칸을 더하기 전에 뜬 지문) 보지 않고, 한쪽만 없거나 trace 수와 어긋나면 견줄 수 없어
    벗어남이다."""
    tx, ty = list(x.get("trace_digests") or []), list(y.get("trace_digests") or [])
    rx, ry = x.get("trace_rows"), y.get("trace_rows")
    if rx is None and ry is None:
        return True
    if not isinstance(rx, list) or not isinstance(ry, list):
        return False
    if len(rx) != len(tx) or len(ry) != len(ty):
        return False
    count_x: Counter[str] = Counter(tx)
    count_y: Counter[str] = Counter(ty)
    return _one_sided_rows(tx, rx, count_x - count_y) == _one_sided_rows(ty, ry, count_y - count_x)


def _same_rows_kept(same: Sequence[int], x: Mapping[str, Any], y: Mapping[str, Any]) -> bool:
    """`same` 자리 trace 의 점 행(customdata 행 + 막대 색 + 풍선 꼴)도 그대로인가 — 막대 판정 색은
    trace 값 해시가 아니라 꼴 해시 몫이라, 그림 꼴 선언(`figure-style {}`)이 덩이 통째로 받아도
    그대로여야 할 trace 의 색 바뀜은 여기서 잡는다. 두 쪽 모두 칸이 있을 때만 본다(칸을 더하기
    전에 뜬 지문은 trace 만)."""
    rx, ry = x.get("trace_rows"), y.get("trace_rows")
    if not isinstance(rx, list) or not isinstance(ry, list):
        return True
    return all(i < len(rx) and i < len(ry) and rx[i] == ry[i] for i in same)


def _missed(entry: Declared, code: str, round_name: object, x: object, y: object) -> str | None:
    """선언 꼴 줄이 좁힘을 벗어난 까닭 낱말(값 없음) — 맞으면 None.

    `round` 회차 밖 · `n` trace 수 다름 · `same` 그대로여야 할 trace 의 값 · 점 행이 바뀜(그림 꼴
    줄도 같은 덩이에 그림 값 선언이 있으면 이것을 본다) · `moved` 한쪽에만
    있는 trace 를 선언 수까지 빼도 나머지 차례가 다르거나 한쪽에만 있는 trace 들의 점 행(customdata
    · 막대 색 · 풍선 꼴) 모음이 다름 · `only` 빠진 · 새 항목이 선언과 다름 ·
    `order` 빠진 · 새 항목 밖 항목의 차례가 다름 · `absent` 덩이가 한쪽에 없음."""
    if entry.rounds is not None and round_name not in entry.rounds:
        return "round"
    narrowing = entry.shape[code]
    figure = entry.shape.get("figure")
    if code == "figure-style" and figure and isinstance(x, Mapping) and isinstance(y, Mapping):
        if not _same_rows_kept(figure["same"], x, y):
            return "same"
    if not narrowing:
        return None
    if not isinstance(x, Mapping) or not isinstance(y, Mapping):
        return "absent"
    if code == "figure":
        if x.get("n_traces") != y.get("n_traces"):
            return "n"
        tx, ty = list(x.get("trace_digests") or []), list(y.get("trace_digests") or [])
        stays = all(i < len(tx) and i < len(ty) and tx[i] == ty[i] for i in narrowing["same"])
        if not stays or not _same_rows_kept(narrowing["same"], x, y):
            return "same"
        moved = narrowing.get("moved")
        if moved is not None and (
            len(tx) - _common_run(tx, ty) > moved or not _moved_rows_same(x, y)
        ):
            return "moved"
        return None
    items_x, items_y = list(x.get("item_digests") or []), list(y.get("item_digests") or [])
    count_x: Counter[str] = Counter(items_x)
    count_y: Counter[str] = Counter(items_y)
    left_only, right_only = count_x - count_y, count_y - count_x
    if left_only not in only_candidates(narrowing, "left_only") or right_only not in (
        only_candidates(narrowing, "right_only")
    ):
        return "only"
    kept = len(items_x) - sum(left_only.values())
    return None if _common_run(items_x, items_y) == kept else "order"


def split_declared(
    findings: Sequence[fp_core.Finding],
    declared: Mapping[str, Declared],
    left: Mapping[str, Any],
    right: Mapping[str, Any],
) -> tuple[list[fp_core.Finding], list[fp_core.Finding], dict[fp_core.Finding, str]]:
    """(남는 줄, 선언과 꼴 · 좁힘이 맞는 줄, 선언 꼴이나 좁힘을 벗어난 줄 → 까닭 낱말).

    덩이가 선언에 있고 그 줄의 꼴이 선언 꼴이며 좁힘(회차 · trace · 항목)이 맞을 때만 뗀다 — 값
    줄(`<꼴>-values`)은 제 꼴을 따른다. 벗어난 줄은 남는 줄에도 그대로 든다."""
    head_left, head_right = left.get("header") or {}, right.get("header") or {}
    round_name = (
        head_left.get("round") if head_left.get("round") == head_right.get("round") else None
    )
    kept: list[fp_core.Finding] = []
    matched: list[fp_core.Finding] = []
    missed: dict[fp_core.Finding, str] = {}
    for finding in findings:
        entry = declared.get(finding.block)
        code = finding.code.removesuffix("-values")
        if entry is None or code not in entry.shape:
            kept.append(finding)
            continue
        reason = _missed(
            entry,
            code,
            round_name,
            left["blocks"].get(finding.block),
            right["blocks"].get(finding.block),
        )
        if reason is None:
            matched.append(finding)
        else:
            kept.append(finding)
            missed[finding] = reason
    return kept, matched, missed


def report(
    left: dict[str, object],
    right: dict[str, object],
    findings: Sequence[fp_core.Finding],
    compared: int,
    *,
    strict: bool = False,
    declared: Sequence[fp_core.Finding] | None = None,
    missed: Mapping[fp_core.Finding, str] | None = None,
) -> dict[str, object]:
    by_block: dict[str, list[dict[str, str]]] = {}
    for finding in findings:
        row = finding.as_json()
        if missed and finding in missed:
            row["declared_miss"] = missed[finding]  # 선언 꼴이나 좁힘을 벗어난 까닭 낱말
        by_block.setdefault(finding.block, []).append(row)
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


def _reason(exc: Exception) -> str:
    """멈춤 줄의 까닭 — 파일 자리(사용자 계정 이름이 든 절대 경로)는 싣지 않는다."""
    if isinstance(exc, OSError):
        return exc.strerror or type(exc).__name__
    return str(exc)


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8")
    args = parse_args(argv)
    manifests: list[dict[str, Any]] = []
    for side, path in (("왼쪽", args.left), ("오른쪽", args.right)):
        try:
            manifests.append(fp_core.load_manifest(Path(path).read_text(encoding="utf-8")))
        except (OSError, ValueError) as exc:
            print(f"멈춤 — {side} 지문 목록을 읽지 못했다: {_reason(exc)}", file=sys.stderr)
            return 2
    left, right = manifests
    declared: dict[str, Declared] | None = None
    if args.declared is not None:
        try:
            declared = load_declared(Path(args.declared).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"멈춤 — 선언 파일을 읽지 못했다: {_reason(exc)}", file=sys.stderr)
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
    missed: dict[fp_core.Finding, str] = {}
    if declared is not None:
        # 회차 줄까지 모은 뒤에 가른다 — 셈 · 종료 코드는 남는 줄로만.
        findings, apart, missed = split_declared(findings, declared, left, right)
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
        if declared is None:
            print("  " + finding.line())
            continue
        # 선언 판은 꼴 이름(+ 좁힘을 벗어난 까닭 낱말)을 대괄호에 싣는다 — 값이 아니라 덩이 id 와
        # 함께 옮길 수 있다(런북 7-46 ③).
        reason = missed.get(finding)
        print("  " + finding.line(finding.code if reason is None else f"{finding.code}:{reason}"))
    for finding in apart:
        # 선언 줄 — 실패 덩이 id 를 옮길 때 이 줄은 빼도 되게 표지를 달리한다.
        print(f"  ◇ {finding.block} [{finding.code}]: {finding.detail} — 선언")
    if args.json is not None:
        written = json.dumps(
            report(
                left,
                right,
                findings,
                compared,
                strict=bool(args.strict),
                declared=apart if declared is not None else None,
                missed=missed,
            ),
            ensure_ascii=False,
            indent=1,
        )
        try:
            Path(args.json).write_text(written, encoding="utf-8")
        except OSError as exc:
            print(f"멈춤 — 보고 json 을 쓰지 못했다: {_reason(exc)}", file=sys.stderr)
            return 2
    return 1 if fp_core.failed(findings, strict=bool(args.strict)) else 0


if __name__ == "__main__":
    raise SystemExit(main())
