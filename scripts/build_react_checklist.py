# Purpose: 화면 시험의 판정 문장 · 찾을 글 · 기대를 모아 React 판 화면별 점검표를 짓거나 본다.

"""React 판 화면별 점검표 생성기(준비 작업 3).

지금 앱의 화면 시험은 React 로 옮기면 버려진다. 그 시험이 지키던 「무엇이 보이면 정상」 을
화면마다 남겨, 새 화면의 끝 조건(머리 없는 브라우저 확인 · 사람 검수)으로 쓴다. 판정 문장이
몸통이고 설계 규칙 id 는 묶음 머리다.

- 대상: `tests/` 의 `test_` 함수 가운데 AppTest 에 닿는 것 전부(함수 · 같은 파일 도우미 · 시험
  도우미 모듈 · conftest 픽스처를 고정점으로 따라감). 규칙 id 가 달린 것만이 아니다.
- 문장: docstring 첫 단락, 없으면 시험 이름.
- 찾을 것: 그 함수의 `assert` 를 읽어 낸다 — 글자와 `in` · `not in` · `==` 은 보임 · 안 보임 ·
  같음, `app.<요소>(key=…)` 은 요소 · 위젯 key. 못 읽으면 지어내지 않고 `manual`(사람 ·
  에이전트가 문장으로 봄).
- 화면 가름: 시험 글이 가리키는 화면 파일 · 화면 선언 상수 · 화면 전용 조각 import 로 가른다
  (확신 상 · 중 · 하). 화면에 못 붙는 것은 `_shared`(공용 부품 · 껍데기) 묶음에 둔다.
- 줄 번호 · 매개값 펼친 수 · 날짜는 싣지 않는다 — 시험 위쪽만 고쳐도 낡음이 나지 않게.

쓰는 법: `python scripts/build_react_checklist.py` (쓰기) · `--check` (낡았으면 1).
"""

from __future__ import annotations

import argparse
import ast
import io
import json
import re
import sys
import tokenize
from collections import Counter, defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from react_screen_map import (  # noqa: E402
    PACKAGE_DIR,
    ROOT,
    Screen,
    md_quote,
    ownership,
    read_text,
    screens,
    write_or_check,
)

OUT_DIR = "docs/react/checklist"
GENERATOR = "scripts/build_react_checklist.py"
SHARED_ID = "_shared"
SCHEMA = 1
RULE_ID = re.compile(r"\bUI-[A-Z]{3}-\d{2}\b")
HELPER_DEPTH = 3
MANY_SCREENS = 3

# AppTest 가 내주는 요소 이름(`app.<이름>`) — 「찾을 요소」 의 갈래.
ELEMENTS = frozenset(
    """
    button button_group caption chat_input chat_message checkbox code color_picker columns
    dataframe date_input divider error exception expander feedback header info json latex markdown
    metric multiselect number_input pills radio segmented_control select_slider selectbox slider
    status subheader success table tabs text text_area text_input time_input title toast toggle
    warning
    """.split()
)
# 「어디에서 찾나」 실마리로 남기는 이름(요소 이름 + 자리 · 속성).
WHERE_WORDS = ELEMENTS | {
    "sidebar",
    "main",
    "label",
    "value",
    "help",
    "placeholder",
    "options",
    "body",
    "session_state",
}
SUBSCRIPT_WORD = re.compile(r"^[a-z][a-z_]{0,23}$")
# 화면에 보이는 자리를 가리키는 실마리 — 이것 없이 영어 이름 하나만 찾으면 열쇠 · 소스 이름.
SCREEN_WORDS = (ELEMENTS - {"exception"}) | {
    "sidebar",
    "main",
    "label",
    "value",
    "help",
    "placeholder",
    "options",
}
IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
HANGUL = re.compile(r"[가-힣]")
CODE_MARK = re.compile(r"[(){};=<>@#\[\]]|^\s*\.|\w:\s")


def _codeish(text: str) -> bool:
    """화면 글이 아니라 소스 · 스타일 조각으로 보이는 글(한글 없이 부호가 섞임 · 여러 줄)."""
    return "\n" in text or (not HANGUL.search(text) and bool(CODE_MARK.search(text)))


EXPECT_KO = {
    "present": "보임",
    "absent": "안 보임",
    "equals": "같음",
    "not_equals": "다름",
    "startswith": "앞이 같음",
    "endswith": "끝이 같음",
    "count": "수",
    "manual": "손으로 봄",
}


# --------------------------------------------------------------------------- 설계 규칙
@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    level: str
    scope: str
    judgement: str


def design_rules(root: Path) -> tuple[dict[str, Rule], dict[str, set[str]]]:
    """(UI 규칙 id → 규칙, 규칙집 「그물」 줄의 시험 경로 → 규칙 id). 과정 규칙(PRC)은 뺀다."""
    rules: dict[str, Rule] = {}
    nets: dict[str, set[str]] = defaultdict(set)
    current: dict[str, str] | None = None

    def close() -> None:
        if current is not None:
            rules[current["id"]] = Rule(
                current["id"],
                current["title"],
                current.get("수준", ""),
                current.get("범위", ""),
                current.get("판단", ""),
            )

    for line in read_text(root / "docs/design_rules.md").splitlines():
        heading = re.match(r"^#### (UI-[A-Z]{3}-\d{2}) · (.+)$", line)
        if heading:
            close()
            current = {"id": heading.group(1), "title": heading.group(2).strip()}
            continue
        if line.startswith(("## ", "### ", "#### ")):
            close()
            current = None
            continue
        if current is None:
            continue
        field_line = re.match(r"^- (수준|범위|판단): (.+)$", line)
        if field_line:
            current[field_line.group(1)] = field_line.group(2).strip()
        if line.startswith("- 그물:"):
            for ref in re.findall(r"`(tests/[\w./]+\.py(?:::\w+)?)", line):
                nets[ref].add(current["id"])
    close()
    return rules, nets


# --------------------------------------------------------------------------- 시험 파일 읽기
@dataclass
class Func:
    module: str
    name: str
    qual: str
    node: ast.FunctionDef | ast.AsyncFunctionDef
    doc: str
    is_test: bool
    args: list[str]
    refs: set[str] = field(default_factory=set)
    strings: list[str] = field(default_factory=list)
    replace_targets: list[str] = field(default_factory=list)
    replace_sources: list[str] = field(default_factory=list)
    comments: list[str] = field(default_factory=list)


@dataclass
class Module:
    name: str
    doc: str
    imports: dict[str, tuple[str, str]]
    capa_imports: dict[str, tuple[str, str]]
    funcs: dict[str, Func]
    strings: list[str]
    comments: list[str]
    comp_imports: set[str]
    consts: dict[str, object]


def _comments(source: str) -> dict[int, str]:
    out: dict[int, str] = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            if tok.type == tokenize.COMMENT:
                out[tok.start[0]] = tok.string
    except (tokenize.TokenError, IndentationError):
        pass
    return out


def _literal(node: ast.AST) -> object:
    """글자 · 글자 묶음(튜플 · 목록 · 집합)만 값으로."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        values = [_literal(e) for e in node.elts]
        if values and all(isinstance(v, str) for v in values):
            return tuple(values)
    return None


def read_module(path: Path, helper_names: set[str]) -> Module:
    source = read_text(path)
    tree = ast.parse(source)
    comments = _comments(source)
    imports: dict[str, tuple[str, str]] = {}
    capa_imports: dict[str, tuple[str, str]] = {}
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                if node.module.split(".")[0] in helper_names:
                    imports[alias.asname or alias.name] = (node.module, alias.name)
                elif node.module.startswith("capa_simulation"):
                    capa_imports[alias.asname or alias.name] = (node.module, alias.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("capa_simulation.") and alias.asname:
                    capa_imports[alias.asname] = (alias.name, "")
    consts: dict[str, object] = {}
    for node in tree.body:
        targets: list[ast.expr] = []
        value: ast.AST | None = None
        if isinstance(node, ast.Assign):
            targets, value = list(node.targets), node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        literal = _literal(value) if value is not None else None
        if literal is None and isinstance(value, ast.Name):
            literal = consts.get(value.id)  # 별칭(`ALIAS = BASE`)은 한 단계 따라간다
        for target in targets:
            if isinstance(target, ast.Name) and literal is not None:
                consts[target.id] = literal
    funcs: dict[str, Func] = {}

    def add(node: ast.FunctionDef | ast.AsyncFunctionDef, prefix: str) -> None:
        f = Func(
            module=path.stem,
            name=node.name,
            qual=prefix + node.name,
            node=node,
            doc=ast.get_docstring(node) or "",
            is_test=node.name.startswith("test_"),
            args=[a.arg for a in node.args.args],
        )
        end = node.end_lineno or node.lineno
        for sub in ast.walk(node):
            if isinstance(sub, ast.Name):
                f.refs.add(sub.id)
            elif isinstance(sub, ast.Attribute):
                f.refs.add(sub.attr)
            elif isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                f.strings.append(sub.value)
            if (
                isinstance(sub, ast.Call)
                and isinstance(sub.func, ast.Attribute)
                and sub.func.attr == "replace"
                and len(sub.args) == 2
            ):
                old, new = sub.args
                if isinstance(old, ast.Constant) and isinstance(new, ast.Constant):
                    if isinstance(old.value, str) and isinstance(new.value, str):
                        f.replace_sources.append(old.value)
                        f.replace_targets.append(new.value)
            if isinstance(sub, ast.JoinedStr):
                f.strings.append(ast.unparse(sub))
        f.comments = [c for line, c in sorted(comments.items()) if node.lineno <= line <= end]
        funcs[f.qual] = f

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            add(node, "")
        elif isinstance(node, ast.ClassDef):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    add(sub, node.name + "::")
    strings = [
        n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
    ]
    first_def = min((f.node.lineno for f in funcs.values()), default=10**9)
    comps: set[str] = set()
    for found in ast.walk(tree):
        if isinstance(found, ast.ImportFrom) and found.module:
            if found.module.startswith("capa_simulation.components."):
                comps.add(found.module.split(".")[2])
            elif found.module == "capa_simulation.components":
                comps.update(a.name for a in found.names)
    return Module(
        name=path.stem,
        doc=ast.get_docstring(tree) or "",
        imports=imports,
        capa_imports=capa_imports,
        funcs=funcs,
        strings=strings,
        comments=[c for line, c in sorted(comments.items()) if line < first_def],
        comp_imports=comps,
        consts=consts,
    )


# --------------------------------------------------------------------------- 찾을 글 · 요소
class Resolver:
    """시험 안 이름 → 글자. 시험 파일 맨 위 상수, 코어 모듈에서 들인 상수까지 푼다."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self._module_consts: dict[str, dict[str, object]] = {}

    def module_consts(self, dotted: str) -> dict[str, object]:
        if dotted not in self._module_consts:
            rel = Path("src", *dotted.split("."))
            candidates = [self.root / rel.with_suffix(".py"), self.root / rel / "__init__.py"]
            consts: dict[str, object] = {}
            for path in candidates:
                if path.is_file():
                    tree = ast.parse(read_text(path))
                    for node in tree.body:
                        targets: list[ast.expr] = []
                        value: ast.AST | None = None
                        if isinstance(node, ast.Assign):
                            targets, value = list(node.targets), node.value
                        elif isinstance(node, ast.AnnAssign) and node.value is not None:
                            targets, value = [node.target], node.value
                        literal = _literal(value) if value is not None else None
                        if literal is None and isinstance(value, ast.Name):
                            literal = consts.get(value.id)  # 별칭은 한 단계 따라간다
                        for target in targets:
                            if isinstance(target, ast.Name) and literal is not None:
                                consts[target.id] = literal
                    break
            self._module_consts[dotted] = consts
        return self._module_consts[dotted]

    def name(self, module: Module, ident: str, env: dict[str, tuple[str, ...]]) -> object:
        if ident in env:
            return env[ident]
        if ident in module.consts:
            return module.consts[ident]
        if ident in module.capa_imports:
            dotted, original = module.capa_imports[ident]
            if original:
                return self.module_consts(dotted).get(original)
        return None

    def text(
        self, module: Module, node: ast.AST, env: dict[str, tuple[str, ...]]
    ) -> list[tuple[str, bool]]:
        """식 하나가 뜻하는 글자들 — (글, 틀인가). 틀은 f-string 의 못 푼 칸을 `…` 로 둔 것."""
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return [(node.value, False)]
        value: object = None
        if isinstance(node, ast.Name):
            value = self.name(module, node.id, env)
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            alias = module.capa_imports.get(node.value.id)
            if alias is not None:
                dotted = alias[0] if not alias[1] else f"{alias[0]}.{alias[1]}"
                value = self.module_consts(dotted).get(node.attr)
        elif isinstance(node, ast.JoinedStr):
            parts: list[str] = []
            pattern = False
            for part in node.values:
                if isinstance(part, ast.Constant):
                    parts.append(str(part.value))
                    continue
                inner = (
                    self.text(module, part.value, env)
                    if isinstance(part, ast.FormattedValue)
                    else []
                )
                if len(inner) == 1 and not inner[0][1]:
                    parts.append(inner[0][0])
                else:
                    parts.append("…")
                    pattern = True
            joined = "".join(parts)
            return [(joined, pattern)] if joined.strip("… ") else []
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            left = self.text(module, node.left, env)
            right = self.text(module, node.right, env)
            if len(left) == 1 and len(right) == 1:
                return [(left[0][0] + right[0][0], left[0][1] or right[0][1])]
            return []
        if isinstance(value, str):
            return [(value, False)]
        if isinstance(value, tuple):
            return [(v, False) for v in value]
        return []


def _where(node: ast.AST, hints: dict[str, list[str]]) -> list[str]:
    """식 하나에서 「어디에서 찾나」 실마리 — 요소 · 자리 이름, 짧은 영어 열쇠, 알림 도우미."""
    words: list[str] = []

    def add(word: str) -> None:
        if word not in words:
            words.append(word)

    for sub in ast.walk(node):
        if isinstance(sub, ast.Attribute) and sub.attr in WHERE_WORDS:
            add(sub.attr)
        elif isinstance(sub, ast.Name) and sub.id in hints:
            for word in hints[sub.id]:
                add(word)
        elif isinstance(sub, ast.Subscript):
            key = sub.slice
            if (
                isinstance(key, ast.Constant)
                and isinstance(key.value, str)
                and SUBSCRIPT_WORD.match(key.value)
            ):
                add(key.value)
        elif isinstance(sub, ast.Call):
            name = sub.func.id if isinstance(sub.func, ast.Name) else ""
            if "alert" in name or "note" in name:
                add("alert")
            if isinstance(sub.func, ast.Attribute) and sub.func.attr == "get" and sub.args:
                arg = sub.args[0]
                if (
                    isinstance(arg, ast.Constant)
                    and isinstance(arg.value, str)
                    and SUBSCRIPT_WORD.match(arg.value)
                ):
                    add(arg.value)
    return words


def _element_call(node: ast.AST) -> ast.Call | None:
    """`app.button(key=…)` · `app.selectbox("key")` 꼴 요소 부름(식 안 어디든 첫 하나)."""
    for sub in ast.walk(node):
        if (
            isinstance(sub, ast.Call)
            and isinstance(sub.func, ast.Attribute)
            and sub.func.attr in ELEMENTS
        ):
            if any(kw.arg == "key" for kw in sub.keywords) or sub.args:
                return sub
    return None


class CheckReader:
    """시험 함수 하나의 `assert` 에서 찾을 것 · 기대를 읽는다."""

    def __init__(self, resolver: Resolver, module: Module) -> None:
        self.resolver = resolver
        self.module = module
        self.checks: list[dict[str, object]] = []
        self.hints: dict[str, list[str]] = {}
        # `if` · `else` · `except` 안이면 0 보다 크다 — 그 자리의 찾을 것은 늘 서는 조건이 아니다.
        self.conditional = 0

    def add(self, check: dict[str, object]) -> None:
        if self.conditional:
            check["conditional"] = True
        if check not in self.checks:
            self.checks.append(check)

    def element_find(self, call: ast.Call, env: dict[str, tuple[str, ...]]) -> dict[str, object]:
        assert isinstance(call.func, ast.Attribute)
        find: dict[str, object] = {"element": call.func.attr}
        key_node = next(
            (kw.value for kw in call.keywords if kw.arg == "key"),
            call.args[0] if call.args else None,
        )
        if key_node is not None:
            texts = self.resolver.text(self.module, key_node, env)
            find["key"] = (
                texts[0][0] if len(texts) == 1 and not texts[0][1] else ast.unparse(key_node)
            )
        return find

    def text_checks(
        self,
        texts: list[tuple[str, bool]],
        other: ast.AST,
        expect: str,
        env: dict[str, tuple[str, ...]],
    ) -> None:
        where = _where(other, self.hints)
        element = _element_call(other)
        on_screen = any(w in SCREEN_WORDS for w in where)
        for text, pattern in texts:
            find: dict[str, object] = {"text": text}
            if pattern:
                find["pattern"] = True
            if _codeish(text) or (
                expect in ("present", "absent") and IDENTIFIER.match(text) and not on_screen
            ):
                find["code"] = True
            if element is not None:
                find.update(
                    {k: v for k, v in self.element_find(element, env).items() if k != "text"}
                )
            check: dict[str, object] = {"find": find, "expect": expect}
            if where:
                check["where"] = where
            self.add(check)

    def core_name(self, node: ast.AST) -> bool:
        """코어(`capa_simulation`)에서 들인 이름(또는 그 속성)인가 — 글자로 풀려 했던 기대."""
        if isinstance(node, ast.Name):
            return node.id in self.module.capa_imports
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            return node.value.id in self.module.capa_imports
        return False

    def unresolved(self, node: ast.AST) -> None:
        """풀지 못한 기대 — 조용히 빼지 않고 「손으로 볼 것」 줄로 남겨 부분 포착임을 드러낸다."""
        self.add(
            {"find": None, "expect": "manual", "note": "못 푼 기대", "source": ast.unparse(node)}
        )

    def compare(self, node: ast.Compare, negated: bool, env: dict[str, tuple[str, ...]]) -> None:
        if len(node.ops) != 1:
            return
        left, op, right = node.left, node.ops[0], node.comparators[0]
        flip = {
            "present": "absent",
            "absent": "present",
            "equals": "not_equals",
            "not_equals": "equals",
        }
        if isinstance(op, (ast.In, ast.NotIn)):
            texts = self.resolver.text(self.module, left, env)
            if texts and isinstance(right, ast.Attribute) and right.attr == "session_state":
                self.state(left, None, op, negated, env)
            elif texts:
                expect = "present" if isinstance(op, ast.In) else "absent"
                self.text_checks(texts, right, flip[expect] if negated else expect, env)
            elif isinstance(left, ast.Subscript) or "session_state" in ast.unparse(right):
                self.state(
                    left if "session_state" not in ast.unparse(left) else right,
                    None,
                    op,
                    negated,
                    env,
                )
            elif self.core_name(left):
                self.unresolved(left)
            return
        if not isinstance(op, (ast.Eq, ast.NotEq, ast.Is, ast.IsNot)):
            return
        expect = "equals" if isinstance(op, (ast.Eq, ast.Is)) else "not_equals"
        expect = flip[expect] if negated else expect
        for value, other in ((right, left), (left, right)):
            if "session_state" in ast.unparse(other) and isinstance(other, ast.Subscript):
                self.state(other, value, op, negated, env)
                return
            if isinstance(value, (ast.List, ast.Tuple)) and value.elts:
                texts = [t for e in value.elts for t in self.resolver.text(self.module, e, env)]
                if len(texts) == len(value.elts) and all(not p for _, p in texts):
                    check: dict[str, object] = {
                        "find": {"texts": [t for t, _ in texts]},
                        "expect": expect,
                    }
                    where = _where(other, self.hints)
                    if where:
                        check["where"] = where
                    self.add(check)
                    return
            if (
                isinstance(value, ast.Constant)
                and isinstance(value.value, int)
                and not isinstance(value.value, bool)
            ):
                if (
                    isinstance(other, ast.Call)
                    and isinstance(other.func, ast.Name)
                    and other.func.id == "len"
                ):
                    elements = [w for w in _where(other, self.hints) if w in ELEMENTS]
                    if elements:
                        self.add(
                            {
                                "find": {"element": elements[-1]},
                                "expect": "count",
                                "value": value.value,
                                "where": _where(other, self.hints),
                            }
                        )
                        return
            texts = self.resolver.text(self.module, value, env)
            if len(texts) == 1 and isinstance(
                value, (ast.Constant, ast.JoinedStr, ast.Name, ast.Attribute, ast.BinOp)
            ):
                if not isinstance(other, ast.Constant):
                    self.text_checks(texts, other, expect, env)
                    return
        for value in (right, left):
            if self.core_name(value) and not self.resolver.text(self.module, value, env):
                self.unresolved(value)
                return

    def state(
        self,
        target: ast.AST,
        value: ast.AST | None,
        op: ast.cmpop,
        negated: bool,
        env: dict[str, tuple[str, ...]],
    ) -> None:
        if isinstance(target, ast.Subscript):
            key = self.resolver.text(self.module, target.slice, env)
        else:
            key = self.resolver.text(self.module, target, env)
        if len(key) != 1:
            return
        check: dict[str, object] = {"find": {"state": key[0][0]}}
        if value is None:
            present = isinstance(op, ast.In) != negated
            check["expect"] = "present" if present else "absent"
        else:
            equals = isinstance(op, (ast.Eq, ast.Is)) != negated
            check["expect"] = "equals" if equals else "not_equals"
            literal = self.resolver.text(self.module, value, env)
            check["value"] = literal[0][0] if len(literal) == 1 else ast.unparse(value)
        self.add(check)

    def expression(self, node: ast.AST, negated: bool, env: dict[str, tuple[str, ...]]) -> None:
        if isinstance(node, ast.BoolOp):
            # 「A 또는 B」 · 「A 와 B 가 둘 다는 아님」 은 어느 한쪽만 서도 맞다 — 둘 다를 찾을
            # 것으로 두지 않는다.
            if isinstance(node.op, ast.Or) != negated:
                return
            for value in node.values:
                self.expression(value, negated, env)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            self.expression(node.operand, not negated, env)
        elif isinstance(node, ast.Compare):
            self.compare(node, negated, env)
        elif isinstance(node, ast.Call):
            self.call(node, negated, env)
        elif isinstance(node, ast.Attribute) and node.attr in ELEMENTS and node.attr != "exception":
            self.add(
                {
                    "find": {"element": node.attr},
                    "expect": "absent" if negated else "present",
                    "where": _where(node, self.hints),
                }
            )

    def call(self, node: ast.Call, negated: bool, env: dict[str, tuple[str, ...]]) -> None:
        func = node.func
        if (
            isinstance(func, ast.Attribute)
            and func.attr in ("startswith", "endswith")
            and node.args
        ):
            texts = self.resolver.text(self.module, node.args[0], env)
            if texts and not negated:
                self.text_checks(texts, func.value, func.attr, env)
            return
        if isinstance(func, ast.Name) and func.id in ("any", "all") and node.args:
            arg = node.args[0]
            if isinstance(arg, (ast.GeneratorExp, ast.ListComp)):
                for gen in arg.generators:
                    if isinstance(gen.target, ast.Name):
                        self.hints[gen.target.id] = _where(gen.iter, self.hints)
                self.expression(arg.elt, negated, env)
            return
        if isinstance(func, ast.Name) and func.id == "list" and node.args:
            self.expression(node.args[0], negated, env)
            return
        if isinstance(func, ast.Attribute) and func.attr in ELEMENTS and func.attr != "exception":
            if any(kw.arg == "key" for kw in node.keywords) or node.args:
                check: dict[str, object] = {
                    "find": self.element_find(node, env),
                    "expect": "absent" if negated else "present",
                }
                where = [w for w in _where(func.value, self.hints) if w != func.attr]
                if where:
                    check["where"] = where
                self.add(check)

    def body(self, statements: Iterable[ast.stmt], env: dict[str, tuple[str, ...]]) -> None:
        for statement in statements:
            if isinstance(statement, ast.Assert):
                self.expression(statement.test, False, env)
            elif isinstance(statement, (ast.Assign, ast.AnnAssign)):
                targets = (
                    statement.targets if isinstance(statement, ast.Assign) else [statement.target]
                )
                value = statement.value
                if value is not None:
                    words = _where(value, self.hints)
                    for target in targets:
                        if isinstance(target, ast.Name):
                            self.hints[target.id] = words
                        elif isinstance(target, ast.Tuple):
                            for elt in target.elts:
                                if isinstance(elt, ast.Name):
                                    self.hints[elt.id] = words
            elif isinstance(statement, (ast.For, ast.AsyncFor)):
                loop_env = dict(env)
                if isinstance(statement.target, ast.Name):
                    values = self.resolver.text(self.module, statement.iter, env)
                    if (
                        values
                        and all(not p for _, p in values)
                        and not isinstance(statement.iter, ast.Constant)
                    ):
                        loop_env[statement.target.id] = tuple(v for v, _ in values)
                    else:
                        self.hints[statement.target.id] = _where(statement.iter, self.hints)
                self.body(statement.body, loop_env)
                self.body(statement.orelse, env)
            elif isinstance(statement, (ast.With, ast.AsyncWith)):
                self.body(statement.body, env)
            elif isinstance(statement, ast.If):
                self.conditional += 1
                self.body(statement.body, env)
                self.body(statement.orelse, env)
                self.conditional -= 1
            elif isinstance(statement, ast.Try):
                self.body(statement.body, env)
                self.conditional += 1
                for handler in statement.handlers:
                    self.body(handler.body, env)
                self.conditional -= 1
                self.body(statement.orelse, env)
                self.body(statement.finalbody, env)


def read_checks(resolver: Resolver, module: Module, func: Func) -> list[dict[str, object]]:
    reader = CheckReader(resolver, module)
    reader.body(func.node.body, {})
    return reader.checks or [{"find": None, "expect": "manual"}]


# ------------------------------------------------------------ AppTest 에 닿는 함수 · 화면 가름
@dataclass
class Item:
    id: str
    file: str
    qual: str
    sentence: str
    pages: dict[str, str]
    group: str
    rules: list[str]
    file_rules: list[str]
    checks: list[dict[str, object]]


class Extractor:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.screens = screens(root)
        self.own = ownership(root, self.screens)
        self.stems = {s.id for s in self.screens}
        self.titles = {s.id: s.title for s in self.screens}
        self.rules, self.nets = design_rules(root)
        tests = root / "tests"
        helper_names = {p.stem for p in tests.glob("*.py")}
        self.modules = {p.stem: read_module(p, helper_names) for p in sorted(tests.glob("*.py"))}
        self.page_literal = re.compile(
            r"(?:app_pages/)?\b(" + "|".join(sorted(self.stems, key=len, reverse=True)) + r")\.py\b"
        )
        self.const_to_page = self._page_constants()
        self.resolver = Resolver(root)
        self.reach = self._reach()

    def _page_constants(self) -> dict[str, str]:
        tree = ast.parse(read_text(self.root / PACKAGE_DIR / "navigation.py"))
        out: dict[str, str] = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                call = node.value
                if (
                    getattr(call.func, "id", "") == "PageSpec"
                    and call.args
                    and isinstance(call.args[0], ast.Constant)
                ):
                    stem = Path(str(call.args[0].value)).stem
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            out[target.id] = stem
        return out

    def resolve(self, module: Module, name: str) -> list[tuple[str, str]]:
        out = []
        if name in module.funcs:
            out.append((module.name, name))
        if name in module.imports:
            mod, original = module.imports[name]
            mod = mod.split(".")[0]
            if mod in self.modules and original in self.modules[mod].funcs:
                out.append((mod, original))
        return out

    def _reach(self) -> set[tuple[str, str]]:
        reach = {
            (m.name, q)
            for m in self.modules.values()
            for q, f in m.funcs.items()
            if "AppTest" in f.refs
        }
        conftest = self.modules.get("conftest")
        changed = True
        while changed:
            changed = False
            for m in self.modules.values():
                for q, f in m.funcs.items():
                    key = (m.name, q)
                    if key in reach:
                        continue
                    linked = [c for r in sorted(f.refs) for c in self.resolve(m, r)]
                    linked += [c for a in f.args for c in self.resolve(m, a)]
                    if conftest is not None:
                        linked += [("conftest", a) for a in f.args if a in conftest.funcs]
                    if any(c in reach for c in linked):
                        reach.add(key)
                        changed = True
        return reach

    def pages_in(self, texts: Iterable[str]) -> set[str]:
        return {m.group(1) for t in texts for m in self.page_literal.finditer(t)}

    def closure(self, f: Func) -> list[Func]:
        """같은 파일 · 도우미 모듈 함수로 `HELPER_DEPTH` 깊이까지(넓이 먼저 · 이름 차례)."""
        seen = {(f.module, f.qual)}
        out: list[Func] = []
        queue: deque[tuple[Func, int]] = deque([(f, 0)])
        while queue:
            g, depth = queue.popleft()
            if depth:
                out.append(g)
            if depth == HELPER_DEPTH:
                continue
            mod = self.modules[g.module]
            for ref in sorted(g.refs | set(g.args)):
                for mod_name, qual in self.resolve(mod, ref):
                    if (mod_name, qual) not in seen:
                        seen.add((mod_name, qual))
                        queue.append((self.modules[mod_name].funcs[qual], depth + 1))
        return out

    def own_pages(self, g: Func) -> set[str]:
        sources = self.pages_in(g.replace_sources)
        targets = self.pages_in(g.replace_targets)
        named = self.pages_in(g.strings) | {
            self.const_to_page[r] for r in g.refs if r in self.const_to_page
        }
        return {p for p in named if p not in sources or p in targets} | targets

    def attribute(self, m: Module, f: Func) -> tuple[dict[str, str], str]:
        """(화면 → 확신 상 · 중 · 하, 화면에 못 붙을 때 공용 묶음 이름)."""
        labels: dict[str, str] = {}
        targets = self.pages_in(f.replace_targets)
        for page in sorted(targets | self.own_pages(f)):
            labels[page] = "상"
        helpers = self.closure(f)
        for g in helpers:
            for page in sorted(self.own_pages(g)):
                labels.setdefault(page, "중")
        if not labels:
            file_pages = self.pages_in(m.strings)
            if len(file_pages) == 1:
                labels[next(iter(file_pages))] = "중"
            elif 1 < len(file_pages) <= MANY_SCREENS:
                for page in sorted(file_pages):
                    labels[page] = "하"
        stem = m.name.removeprefix("test_")
        owner = max((p for p in self.stems if stem.startswith(p)), key=len, default=None)
        if owner is not None:
            for page in list(labels):
                if page != owner and labels[page] == "상" and page not in targets:
                    labels[page] = "하"
            if labels.get(owner, "하") == "하":
                labels[owner] = "중"
        if not labels:
            # 화면 이름이 어디에도 없으면 그 파일이 들이는 화면 전용 조각으로만
            # (함께 쓰는 조각은 가리지 않음).
            for comp in sorted(m.comp_imports):
                comp_owner = self.own.owner.get(comp)
                if comp_owner is not None:
                    labels[comp_owner] = "하"
        if len([p for p, c in labels.items() if c in ("상", "중")]) > MANY_SCREENS:
            return {}, "여러 화면(이동 · 사이드바 · 탭 줄)"
        if labels:
            return labels, ""
        whole_app = any(
            "app.py" in s and "app_pages" not in s for g in (f, *helpers) for s in g.strings
        )
        if whole_app:
            return {}, "앱 전체(app.py) — 화면 이름 없음"
        for comp in sorted(m.comp_imports):
            if comp in self.own.shell:
                return {}, f"껍데기 · {comp}"
        for comp in sorted(m.comp_imports):
            if comp in self.own.common:
                return {}, f"공용 바탕 · {comp}"
        return {}, f"가르지 못함 · tests/{m.name}.py"

    def items(self) -> list[Item]:
        out: list[Item] = []
        for m in self.modules.values():
            if not m.name.startswith("test_"):
                continue
            module_rules = set(RULE_ID.findall(m.doc)) | {
                r for c in m.comments for r in RULE_ID.findall(c)
            }
            file_net = self.nets.get(f"tests/{m.name}.py", set())
            for qual, f in m.funcs.items():
                if not f.is_test or (m.name, qual) not in self.reach:
                    continue
                pages, group = self.attribute(m, f)
                strong = (
                    set(RULE_ID.findall(f.doc))
                    | {r for c in f.comments for r in RULE_ID.findall(c)}
                    | self.nets.get(f"tests/{m.name}.py::{f.name}", set())
                )
                weak = (module_rules | file_net) - strong
                out.append(
                    Item(
                        id=f"tests/{m.name}.py::{qual}",
                        file=f"tests/{m.name}.py",
                        qual=qual,
                        sentence=_first_paragraph(f.doc)
                        or f"({f.name.removeprefix('test_').replace('_', ' ')})",
                        pages=pages,
                        group=group,
                        rules=sorted(r for r in strong if r in self.rules),
                        file_rules=sorted(r for r in weak if r in self.rules),
                        checks=read_checks(self.resolver, m, f),
                    )
                )
        return sorted(out, key=lambda i: i.id)


def _first_paragraph(doc: str) -> str:
    return re.sub(r"\s+", " ", doc.strip().split("\n\n")[0]).strip()


# --------------------------------------------------------------------------- 내기
def _json(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def _json_items(data: dict[str, object]) -> str:
    """머리 칸은 한 칸 한 줄, `items` 는 항목 하나 한 줄 — 바뀐 항목만 diff 에 남게."""
    head = {k: v for k, v in data.items() if k != "items"}
    lines = ["{"]
    lines += [
        f" {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)},"
        for k, v in head.items()
    ]
    items = data["items"]
    assert isinstance(items, list)
    rows = [f"  {json.dumps(item, ensure_ascii=False)}" for item in items]
    lines.append(' "items": [' + ("" if rows else "]"))
    if rows:
        lines.append(",\n".join(rows))
        lines.append(" ]")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def _item_json(item: Item, screen: str) -> dict[str, object]:
    out: dict[str, object] = {"id": item.id, "sentence": item.sentence}
    if screen != SHARED_ID:
        out["confidence"] = item.pages[screen]
    else:
        out["group"] = item.group
    out["rules"] = item.rules
    out["file_rules"] = item.file_rules
    out["checks"] = item.checks
    return out


def _check_md(check: dict[str, object]) -> str:
    find = check["find"]
    expect = EXPECT_KO[str(check["expect"])]
    if find is None:
        if check.get("note"):
            return f"{expect} — {check['note']} `{check.get('source', '')}`(코어 글을 풀지 못함)"
        return f"{expect}(위 문장으로)"
    assert isinstance(find, dict)
    parts: list[str] = []
    if "text" in find:
        mark = " (틀)" if find.get("pattern") else ""
        mark += " (소스 조각)" if find.get("code") else ""
        parts.append(f"「{find['text']}」{mark}")
    texts = find.get("texts")
    if isinstance(texts, list):
        parts.append("「" + " · ".join(str(t) for t in texts) + "」 차례")
    if "element" in find:
        parts.append(f"{find['element']}" + (f" `{find['key']}`" if "key" in find else ""))
    if "state" in find:
        parts.append(f"화면 값 `{find['state']}`")
    tail = f" = `{check['value']}`" if "value" in check else ""
    tail += " (조건부)" if check.get("conditional") else ""
    where = check.get("where")
    place = f" — {' · '.join(str(w) for w in where)}" if isinstance(where, list) and where else ""
    return f"{expect} {' '.join(parts)}{tail}{place}"


def _item_md(item: Item, screen: str) -> list[str]:
    tag = f" · 확신 {item.pages[screen]}" if screen != SHARED_ID else ""
    rules = f" · 규칙 {', '.join(item.rules)}" if item.rules else ""
    file_rules = (
        f" · 파일 단위 규칙 {', '.join(item.file_rules)}"
        if item.file_rules and not item.rules
        else ""
    )
    lines = [f"- [ ] {item.sentence} — `{item.id}`{tag}{rules}{file_rules}"]
    lines += [f"  - {_check_md(c)}" for c in item.checks]
    return lines


def _on_screen(check: dict[str, object]) -> bool:
    """화면에서 찾을 수 있는 것인가 — 글 · 요소(소스 조각 · 화면 값 · 손으로 봄은 아님)."""
    find = check["find"]
    return (
        isinstance(find, dict)
        and "state" not in find
        and not find.get("code")
        and not check.get("conditional")
    )


def _counts(items: list[Item], screen: str) -> dict[str, int]:
    conf = Counter(i.pages.get(screen, "") for i in items)
    auto = sum(1 for i in items if any(c["expect"] != "manual" for c in i.checks))
    return {
        "items": len(items),
        "high": conf["상"],
        "middle": conf["중"],
        "low": conf["하"],
        "with_checks": auto,
        "with_screen_checks": sum(1 for i in items if any(_on_screen(c) for c in i.checks)),
        "manual": len(items) - auto,
        "checks": sum(len([c for c in i.checks if c["expect"] != "manual"]) for i in items),
        "screen_checks": sum(len([c for c in i.checks if _on_screen(c)]) for i in items),
    }


HEAD = (
    "> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓는다"
    "(꼴 · 범위는 [색인](index.md))."
)


def render_screen(
    screen: Screen | None, screen_id: str, items: list[Item], rules: dict[str, Rule]
) -> tuple[str, str]:
    counts = _counts(items, screen_id)
    title = screen.title if screen is not None else "공용 부품 · 껍데기(화면에 못 붙인 시험)"
    data: dict[str, object] = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "screen": screen_id,
        "title": title,
    }
    if screen is not None:
        data.update(
            {"href": screen.href, "source": screen.path, "implementing": screen.implementing}
        )
    data["counts"] = counts
    data["items"] = [_item_json(i, screen_id) for i in items]
    lines = [f"# 화면별 점검표 — {title} (`{screen_id}`)", "", HEAD, ""]
    if screen is not None:
        lines.append(
            f"- 화면 파일 `{screen.path}` · 주소 `{screen.href}`"
            + (" · 구현중" if screen.implementing else "")
        )
    lines += [
        f"- 항목 {counts['items']}"
        + (
            f"(확신 상 {counts['high']} · 중 {counts['middle']} · 하 {counts['low']})"
            if screen is not None
            else ""
        )
        + f" · 화면에서 찾을 것이 있는 항목 {counts['with_screen_checks']}"
        + f" · 손으로 볼 항목 {counts['manual']}"
        + f" · 찾을 것 {counts['checks']}(화면 글 · 요소 {counts['screen_checks']})",
        f"- 기계용: [`{screen_id}.json`]({screen_id}.json)",
        "",
    ]
    if screen is None:
        groups: dict[str, list[Item]] = defaultdict(list)
        for item in items:
            groups[item.group].append(item)
        for group in sorted(groups):
            lines += [f"## {group}", ""]
            for item in groups[group]:
                lines += _item_md(item, screen_id)
            lines.append("")
        return _json_items(data), md_quote("\n".join(lines).rstrip("\n") + "\n")
    sure = [i for i in items if i.pages[screen_id] != "하"]
    weak = [i for i in items if i.pages[screen_id] == "하"]
    by_rule: dict[str, list[Item]] = defaultdict(list)
    loose: dict[str, list[Item]] = defaultdict(list)
    for item in sure:
        if item.rules:
            for rule_id in item.rules:
                by_rule[rule_id].append(item)
        else:
            loose[item.file].append(item)
    for rule_id in sorted(by_rule):
        rule = rules[rule_id]
        lines += [f"## {rule_id} · {rule.title}", ""]
        if rule.judgement:
            lines += [f"> 판단: {rule.judgement}", ""]
        for item in by_rule[rule_id]:
            lines += _item_md(item, screen_id)
        lines.append("")
    if loose:
        lines += ["## 규칙 id 없음 — 시험 파일별", ""]
        for file in sorted(loose):
            lines += [f"### {file}", ""]
            for item in loose[file]:
                lines += _item_md(item, screen_id)
            lines.append("")
    if weak:
        lines += ["## 확신 하 — 파일 단위 언급 · 조각 import 로만 이은 시험(손 보정 거리)", ""]
        for item in weak:
            lines += _item_md(item, screen_id)
        lines.append("")
    return _json_items(data), md_quote("\n".join(lines).rstrip("\n") + "\n")


def render(root: Path = ROOT) -> dict[str, str]:
    ex = Extractor(root)
    items = ex.items()
    by_screen: dict[str, list[Item]] = {s.id: [] for s in ex.screens}
    shared: list[Item] = []
    for item in items:
        if item.pages:
            for page in item.pages:
                by_screen.setdefault(page, []).append(item)
        else:
            shared.append(item)
    files: dict[str, str] = {}
    screen_rows: list[dict[str, object]] = []
    for screen in ex.screens:
        data, md = render_screen(screen, screen.id, by_screen[screen.id], ex.rules)
        files[f"{OUT_DIR}/{screen.id}.json"] = data
        files[f"{OUT_DIR}/{screen.id}.md"] = md
        screen_rows.append(
            {
                "screen": screen.id,
                "title": screen.title,
                "href": screen.href,
                "implementing": screen.implementing,
                **_counts(by_screen[screen.id], screen.id),
            }
        )
    data, md = render_screen(None, SHARED_ID, shared, ex.rules)
    files[f"{OUT_DIR}/{SHARED_ID}.json"] = data
    files[f"{OUT_DIR}/{SHARED_ID}.md"] = md
    screen_rows.append(
        {
            "screen": SHARED_ID,
            "title": "공용 부품 · 껍데기",
            "href": "",
            "implementing": False,
            **_counts(shared, SHARED_ID),
        }
    )
    files[f"{OUT_DIR}/index.json"], files[f"{OUT_DIR}/index.md"] = render_index(
        ex, items, screen_rows
    )
    return files


def render_index(
    ex: Extractor, items: list[Item], rows: list[dict[str, object]]
) -> tuple[str, str]:
    rule_screens: dict[str, set[str]] = defaultdict(set)
    rule_items: Counter[str] = Counter()
    for item in items:
        for rule in item.rules:
            rule_items[rule] += 1
            rule_screens[rule].update(item.pages or {SHARED_ID: ""})
    order = [s.id for s in ex.screens] + [SHARED_ID]
    rules: list[dict[str, object]] = [
        {
            "id": r.id,
            "title": r.title,
            "level": r.level,
            "scope": r.scope,
            "judgement": r.judgement,
            "items": rule_items[r.id],
            "screens": [s for s in order if s in rule_screens[r.id]],
        }
        for r in ex.rules.values()
    ]
    counted = _counts(items, "")
    totals = {
        "screens": len(ex.screens),
        "items": len(items),
        "attributed": sum(1 for i in items if i.pages),
        "attributed_sure": sum(1 for i in items if set(i.pages.values()) & {"상", "중"}),
        "attributed_low_only": sum(1 for i in items if i.pages and set(i.pages.values()) == {"하"}),
        "shared": sum(1 for i in items if not i.pages),
        "with_checks": counted["with_checks"],
        "with_screen_checks": counted["with_screen_checks"],
        "manual": counted["manual"],
        "checks": counted["checks"],
        "screen_checks": counted["screen_checks"],
        "with_rule_id": sum(1 for i in items if i.rules),
        "rules": len(rules),
        "rules_without_item": sum(1 for r in rules if not r["items"]),
    }
    data = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "scope": "AppTest 에 닿는 test_ 함수 전부(규칙 id 유무와 무관)",
        "totals": totals,
        "fields": {
            "items[].id": "시험 id(파일::함수) — 점검 항목 열쇠",
            "items[].sentence": "판정 문장(docstring 첫 단락 · 없으면 시험 이름)",
            "items[].confidence": "화면 가름 확신 상 · 중 · 하",
            "items[].rules": "판정 문장이 직접 단 설계 규칙 id(묶음 머리)",
            "items[].file_rules": "시험 파일 머리 · 규칙집 그물 줄이 파일째 단 규칙 id",
            "items[].checks[].find": (
                "찾을 것 — text · texts(차례) · element(+key) · state(지금 앱 세션 칸 —"
                " 새 화면에서는 화면 값) · pattern(…는 못 푼 칸) · code(화면 글이 아닌 소스 ·"
                " 스타일 조각이나 열쇠 이름); null 이면 문장으로 봄"
            ),
            "items[].checks[].expect": (
                "present · absent · equals · not_equals · startswith · endswith · count · manual"
            ),
            "items[].checks[].where": "지금 앱에서 찾던 자리 실마리(AppTest 요소 · 자리 · 이름)",
            "items[].checks[].value": "equals · count 의 기대 값",
            "items[].checks[].conditional": (
                "true 면 시험의 if · except 안 — 늘 서는 조건이 아니라 화면에서 찾을 것에 세지 않음"
            ),
        },
        "screens": rows,
        "rules": rules,
    }
    lines = [
        "# React 판 화면별 점검표 — 색인",
        "",
        "> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓고, "
        "`tests/test_react_checklist.py` 가 낡음을 막는다.",
        "",
        "- **무엇.** 지금 앱의 화면 시험(AppTest)이 지키던 「무엇이 보이면 정상」 을 화면마다"
        " 모았다. React 로 옮긴 화면의 끝 조건(머리 없는 브라우저 확인 · 검수)으로 쓴다."
        " 판정 문장이 몸통, 설계 규칙 id 는 묶음 머리다.",
        f"- **범위.** AppTest 에 닿는 `test_` 함수 전부 {totals['items']}개 — 규칙 id 가 달린 것"
        f"({totals['with_rule_id']}개)만이 아니다. 화면에 붙인 것 {totals['attributed']}개"
        f"(확신 상 · 중이 하나라도 있는 것 {totals['attributed_sure']} · 하뿐인 것"
        f" {totals['attributed_low_only']} — 하는 손 보정 거리) · 공용 부품 · 껍데기 묶음"
        f" {totals['shared']}개. 여러 화면에 붙은 항목은 화면마다 한 번씩 실린다.",
        f"- **찾을 것.** `assert` 에서 읽은 찾을 글 · 요소 · 기대 {totals['checks']}개 — 그 가운데"
        f" 화면에서 찾을 글 · 요소 {totals['screen_checks']}개(나머지는 지금 앱 세션 칸 · 소스"
        f" 조각 · 시험의 if · except 안 조건부). 화면에서 찾을 것이 있는 항목"
        f" {totals['with_screen_checks']}개 · 손으로(문장으로) 볼 항목 {totals['manual']}개."
        " 읽지 못한 것은 지어내지 않고 `manual` 로 둔다.",
        "- **꼴.** 화면마다 `<화면 id>.json`(기계용 — 머리 없는 브라우저 확인이 읽음) ·"
        " `<화면 id>.md`(사람용). 칸 뜻은 `index.json` 의 `fields`. 줄 번호 · 펼친 수 · 날짜는"
        " 싣지 않는다.",
        "",
        "## 화면",
        "",
        "| 화면 id | 이름 | 항목 | 상 | 중 | 하 | 화면에서 찾을 것 있음 | 손으로 | 파일 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        sid = row["screen"]
        lines.append(
            f"| `{sid}` | {_cell(str(row['title']))} | {row['items']} | {row['high']} |"
            f" {row['middle']} | {row['low']} | {row['with_screen_checks']} | {row['manual']} |"
            f" [{sid}.md]({sid}.md) · [{sid}.json]({sid}.json) |"
        )
    lines += [
        "",
        "## 설계 규칙 줄",
        "",
        "규칙마다 판단 질문(`docs/design_rules.md`)과, 그 규칙 id 를 판정 문장에 단 항목 수 ·"
        " 화면. 시험 줄이 0 인 규칙은 시험으로 잡히지 않으므로 화면마다 판단 질문으로 본다.",
        "",
        "| 규칙 id | 제목 | 수준 | 항목 | 화면 | 판단 |",
        "|---|---|---|---:|---|---|",
    ]
    for row_rule in rules:
        listed = row_rule["screens"]
        screens_text = " · ".join(f"`{s}`" for s in listed) if isinstance(listed, list) else ""
        lines.append(
            f"| {row_rule['id']} | {_cell(str(row_rule['title']))} |"
            f" {_cell(str(row_rule['level']))} | {row_rule['items']} | {screens_text} |"
            f" {_cell(str(row_rule['judgement']))} |"
        )
    return _json(data), md_quote("\n".join(lines) + "\n")


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check", action="store_true", help="생성물이 낡았으면 1 로 끝낸다(쓰지 않음)"
    )
    args = parser.parse_args(argv)
    return write_or_check(root, OUT_DIR, render(root), args.check, "build_react_checklist")


if __name__ == "__main__":
    raise SystemExit(main())
