# Purpose: 화면마다 읽기 · 쓰기 · 기억 목록을 모아 창구 후보와 잇는 React 판 생성 문서를 짓는다.

"""React 판 화면별 읽기 · 쓰기 · 기억 목록 생성기(준비 작업 2).

새 서버 창구 계약(창구 한 줄 명세의 「읽기 · 쓰기」 칸)의 바탕이다. 화면마다(그리고 껍데기 ·
공용 바탕 · 그 밖 바탕 모듈마다) 다시 지을 파일을 정하고(`react_screen_map` 의 조각 주인 표),
그 파일들에서 아래를 모은다.

- **읽기** — 부르는 서비스 · 저장소 · 입출력 · 인증 함수와 화면 쪽 바탕 모듈 함수(떼기 후보).
- **쓰기** — 저장 자리: 저장소 벽 · 감사 표지(`audited` · `gated`)가 붙은 메서드, 표지 없이
  이름이 저장 동사인 저장소 · 인증 · 입출력 함수(이름으로 짐작).
- **비우기** — `clear_` 로 시작하는 캐시 비우기.
- **기억** — `.session_state` 자리와 `SessionSlot` 선언의 키를 넷으로 가름(서버 편집본 S ·
  브라우저 화면 값 B(주소 U · 메모리 T · 폼 초안 F · 계산 입력 Q · localStorage L) · id 로
  다시 지음 R · 없어질 것 X).

기억 가름의 손 보정 표는 `docs/react/source/memory_rules.json`(2026-12-01 React 상태 검토의
분류기 표를 옮김), 창구 후보는 `docs/react/source/api_catalog.json`(같은 검토의 창구 후보 목록
사본 — `--import-catalog <md>` 로 다시 뜸)이다. 손 보정 표 · 창구 사본이 지금 코드에 없는
이름을 가리키면 멈춘다.

쓰는 법: `python scripts/build_react_screen_io.py` (쓰기) · `--check` (낡았으면 1).
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from react_screen_map import (  # noqa: E402
    COMMON_ID,
    COMPONENTS_DIR,
    PACKAGE_DIR,
    ROOT,
    SHELL_ID,
    Ownership,
    Screen,
    md_quote,
    ownership,
    read_text,
    screens,
    write_or_check,
)

OUT_JSON = "docs/react/screen_io.json"
OUT_MD = "docs/react/screen_io.md"
CATALOG = "docs/react/source/api_catalog.json"
RULES = "docs/react/source/memory_rules.json"
GENERATOR = "scripts/build_react_screen_io.py"
BASE_ID = "_base"
SCHEMA = 1
REPOSITORIES = (
    f"{PACKAGE_DIR}/persistence/repository.py",
    f"{PACKAGE_DIR}/persistence/equipment_repository.py",
)
# 부르는 쪽 층(모듈 첫 마디 → 이름). 화면 조각(components) · 테마(design) · Guide 글은 층이 아니다.
LAYERS = {
    "services": "서비스",
    "persistence": "저장소",
    "io": "입출력",
    "domain": "도메인",
    "auth": "인증",
    "audit": "감사",
}
TOP_LAYER = "바탕"
WRITE_LAYERS = frozenset({"persistence", "auth", "audit", "io"})
WRITE_VERB = re.compile(
    r"^(save|replace|delete|remove|insert|upsert|update|set|put|write|store|register|publish"
    r"|archive|restore|append|add|create|record|mark|import|change|install|revoke|grant|drop"
    r"|reset)(_|$)"
)
WRITE_DECORATORS = ("audited", "audited_each", "gated")
# 저장소를 여는 손잡이 — 읽기에는 싣되 「창구 줄 없는 저장소 읽기」 에서는 뺀다(데이터가 아님).
ACCESSOR = re.compile(r"^get_\w*repository$")
BUCKETS = {"S": "서버 편집본", "B": "브라우저 화면 값", "R": "id 로 다시 지음", "X": "없어질 것"}
STORES = {
    "U": "주소",
    "T": "메모리 + sessionStorage",
    "F": "폼 초안",
    "Q": "계산 입력(요청마다 실음)",
    "L": "localStorage",
}
MEMORY_ORDER = ["S", "BU", "BT", "BF", "BQ", "BL", "R", "X", "?"]
# 창구 사본의 「쓰는 화면」 머리 낱말 → 화면 id(앞이 같으면 그 화면). 괄호 안 낱말은 머리를 따른다.
CATALOG_ALIASES: tuple[tuple[str, str], ...] = (
    ("HOME", "home"),
    ("Static Capa", "static_capa"),
    ("생산 계획", "load_conversion"),
    ("기준 정보", "reference_data"),
    ("표준 목표", "standard_target_capa"),
    ("산출 결과", "calculation_result"),
    ("실행 관리", "execution_management"),
    ("공정 Capa 상세", "process_capa_detail"),
    ("필요 단축", "required_shortening"),
    ("제약", "constraint_simulation"),
    ("가용설비", "available_equipment_status"),
    ("설비 마스터", "available_equipment_status"),
    ("Space", "space_status"),
    ("효율", "actual_efficiency"),
    ("UPEH", "actual_upeh"),
    ("수율 실적", "yield_actual"),
    ("Dynamic Capa", "reference_integrity"),
    ("표준 대비 재공 현황", "wip_status"),
    ("모듈 색인", "internal_modules"),
    ("Admin", "admin_area"),
    ("작업 기록", "admin_area"),
    ("VOC", "voc"),
    ("Capa Chatbot", "capa_chatbot"),
    ("시나리오 관리", "scenario_management"),
    ("설비 시나리오", "scenario_management"),
    ("DB 등록", "scenario_management"),
    ("자동 갱신", "scenario_management"),
    ("연도 Shift", "scenario_management"),
    ("부대공정 얹기", "scenario_management"),
    ("전부", SHELL_ID),
    ("사이드바", SHELL_ID),
    ("입장 화면", SHELL_ID),
    ("Summary", SHELL_ID),
    ("조회기간 팝업", SHELL_ID),
    ("Guide 단추", SHELL_ID),
    ("「이 등급으로 보기」", SHELL_ID),
    ("(플랫폼 상태 검사)", SHELL_ID),
    ("일감을 쓰는 화면", SHELL_ID),
)


# --------------------------------------------------------------------------- 파일 훑기
def screen_files(root: Path) -> list[str]:
    """세션 칸을 셀 화면 코드 — `tests/test_session_state_sites.py` 와 같은 범위."""
    files = ["app.py"]
    files += sorted(p.relative_to(root).as_posix() for p in (root / "app_pages").rglob("*.py"))
    files += sorted(p.relative_to(root).as_posix() for p in (root / PACKAGE_DIR).rglob("*.py"))
    return [f for f in files if "__pycache__" not in f]


def _str_of(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        parts = []
        for value in node.values:
            if isinstance(value, ast.Constant):
                parts.append(str(value.value))
            elif isinstance(value, ast.FormattedValue):
                parts.append("{" + ast.unparse(value.value) + "}")
        return "".join(parts)
    return None


@dataclass
class Site:
    file: str
    func: str
    form: str
    key_expr: str
    key: str
    slot: bool = False
    bucket: str = ""
    store: str = ""
    label: str = ""


@dataclass
class Call:
    module: str
    name: str
    layer: str
    write: str = ""
    clear: bool = False


@dataclass
class Scan:
    trees: dict[str, ast.Module]
    consts: dict[str, dict[str, str]]
    global_names: dict[str, set[str]]
    sites: list[Site] = field(default_factory=list)


def scan(root: Path) -> Scan:
    trees: dict[str, ast.Module] = {}
    consts: dict[str, dict[str, str]] = defaultdict(dict)
    global_names: dict[str, set[str]] = defaultdict(set)
    for file in screen_files(root):
        tree = ast.parse(read_text(root / file))
        trees[file] = tree
        for node in tree.body:
            targets: list[ast.expr] = []
            value: ast.AST | None = None
            if isinstance(node, ast.Assign):
                targets, value = [t for t in node.targets if isinstance(t, ast.Name)], node.value
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                targets, value = [node.target], node.value
            text = _str_of(value) if value is not None else None
            for target in targets:
                if text is not None and isinstance(target, ast.Name):
                    consts[file][target.id] = text
                    global_names[target.id].add(text)
    found = Scan(trees, consts, global_names)
    for file, tree in trees.items():
        found.sites += _sites(found, file, tree)
    return found


def _resolve(found: Scan, file: str, node: ast.AST | None) -> str:
    """키 식 → 키 글(검토 추출기와 같은 규칙 — 못 풀면 `?식`)."""
    if node is None:
        return ""
    text = _str_of(node)
    if text is not None:
        return text
    if isinstance(node, ast.Name):
        if node.id in found.consts[file]:
            return found.consts[file][node.id]
        values = found.global_names.get(node.id)
        if values:
            return next(iter(values)) if len(values) == 1 else "|".join(sorted(values))
        return "?" + node.id
    if isinstance(node, ast.Attribute):
        values = found.global_names.get(node.attr)
        if values and len(values) == 1:
            return next(iter(values))
    return "?" + ast.unparse(node)


def _sites(found: Scan, file: str, tree: ast.Module) -> list[Site]:
    parents: dict[int, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[id(child)] = node
    owner: dict[int, str] = {}
    for top in tree.body:
        name = (
            top.name
            if isinstance(top, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            else ""
        )
        for node in ast.walk(top):
            owner[id(node)] = name
    out: list[Site] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            name = (
                func.id
                if isinstance(func, ast.Name)
                else func.attr
                if isinstance(func, ast.Attribute)
                else ""
            )
            if name == "SessionSlot" and node.args:
                expr = ast.unparse(node.args[0])
                key = found.consts[file].get(expr) or _global_one(found, expr) or expr.strip("'\"")
                out.append(Site(file, owner.get(id(node), ""), "slot", expr, key, slot=True))
            continue
        if not (isinstance(node, ast.Attribute) and node.attr == "session_state"):
            continue
        parent = parents.get(id(node))
        form = "other"
        key_node: ast.AST | None = None
        if isinstance(parent, ast.Subscript) and parent.value is node:
            form = {"Load": "read[]", "Store": "write[]", "Del": "del[]"}.get(
                type(parent.ctx).__name__, "sub"
            )
            key_node = parent.slice
        elif isinstance(parent, ast.Attribute) and parent.value is node:
            grand = parents.get(id(parent))
            form = "." + parent.attr
            if isinstance(grand, ast.Call) and grand.func is parent and grand.args:
                key_node = grand.args[0]
        elif isinstance(parent, ast.Compare) and node in parent.comparators:
            form = "in"
            key_node = parent.left
        elif isinstance(parent, ast.Call) and node in parent.args:
            form = "passed"
        expr = ast.unparse(key_node) if key_node is not None else ""
        out.append(Site(file, owner.get(id(node), ""), form, expr, _resolve(found, file, key_node)))
    return out


def _global_one(found: Scan, expr: str) -> str | None:
    values = found.global_names.get(expr)
    return next(iter(values)) if values and len(values) == 1 else None


# --------------------------------------------------------------------------- 기억 가르기
@dataclass
class MemoryRules:
    rules: list[tuple[re.Pattern[str], str, str, str]]
    func_rules: dict[tuple[str, str], tuple[str, str, str]]
    key_overrides: dict[str, tuple[str, str, str]]
    slot_overrides: dict[str, tuple[str, str, str]]

    @classmethod
    def load(cls, path: Path) -> MemoryRules:
        data = json.loads(read_text(path))
        return cls(
            rules=[(re.compile(p), b, s, label) for p, b, s, label in data["rules"]],
            func_rules={(f, fn): (b, s, label) for f, fn, b, s, label in data["func_rules"]},
            key_overrides={k: (v[0], v[1], v[2]) for k, v in data["key_overrides"].items()},
            slot_overrides={k: (v[0], v[1], v[2]) for k, v in data["slot_overrides"].items()},
        )

    def classify(self, site: Site) -> tuple[str, str, str]:
        if site.slot:
            hit = self.slot_overrides.get(site.key) or self.slot_overrides.get(site.key_expr)
            if hit:
                return hit
        for candidate in (site.key, site.key_expr):
            if candidate in self.key_overrides:
                return self.key_overrides[candidate]
        name = site.key if site.key and not site.key.startswith("?") else site.key_expr
        if site.form == "passed":
            for k in ((site.file, "*passed"), (site.file, site.func)):
                if k in self.func_rules:
                    return self.func_rules[k]
        unresolved = not site.key or site.key.startswith("?")
        if unresolved:
            for k in ((site.file, site.func), (site.file, "*")):
                if k in self.func_rules:
                    return self.func_rules[k]
        for pattern, bucket, store, label in self.rules:
            if name and pattern.search(name):
                return bucket, store, label
        for k in ((site.file, site.func), (site.file, "*")):
            if k in self.func_rules:
                return self.func_rules[k]
        return "?", "", "미분류"

    def stale_entries(self, root: Path, found: Scan) -> list[str]:
        """지금 코드에 없는 이름을 가리키는 손 보정 줄."""
        stale: list[str] = []
        for file, func in sorted(self.func_rules):
            if file not in found.trees:
                stale.append(f"func_rules: 파일 없음 — {file}")
            elif func not in ("*", "*passed") and not any(
                isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                and n.name == func
                for n in ast.walk(found.trees[file])
            ):
                stale.append(f"func_rules: 함수 없음 — {file} · {func}")
        keys = {s.key for s in found.sites if not s.slot} | {
            s.key_expr for s in found.sites if not s.slot
        }
        slot_keys = {s.key for s in found.sites if s.slot} | {
            s.key_expr for s in found.sites if s.slot
        }
        stale += [
            f"key_overrides: {k}" for k in sorted(self.key_overrides) if k not in keys | slot_keys
        ]
        stale += [f"slot_overrides: {k}" for k in sorted(self.slot_overrides) if k not in slot_keys]
        return stale


# --------------------------------------------------------------------------- 읽기 · 쓰기
@dataclass
class Callee:
    module: str
    layer: str
    write: str


class CallIndex:
    """서버 쪽 모듈의 함수 · 저장소 메서드 표와, 파일마다 부르는 것."""

    def __init__(self, root: Path, found: Scan) -> None:
        self.root = root
        self.found = found
        self.functions: dict[tuple[str, str], Callee] = {}
        self.methods: dict[str, Callee] = {}
        self.modules: set[str] = set()
        for file, tree in found.trees.items():
            if not file.startswith(f"{PACKAGE_DIR}/"):
                continue
            dotted = file[len(f"{PACKAGE_DIR}/") :].removesuffix(".py").replace("/", ".")
            dotted = dotted.removesuffix(".__init__")
            head = dotted.split(".")[0]
            if head in ("components", "design", "guides") or any(
                p.startswith("_") for p in dotted.split(".")
            ):
                continue
            layer = LAYERS.get(head, TOP_LAYER if "." not in dotted else "")
            if not layer:
                continue
            self.modules.add(dotted)
            for node in tree.body:
                if isinstance(
                    node, (ast.FunctionDef, ast.AsyncFunctionDef)
                ) and not node.name.startswith("_"):
                    self.functions[(dotted, node.name)] = Callee(
                        dotted, layer, self._write_of(node, head)
                    )
            if file in REPOSITORIES:
                repositories = (
                    n
                    for n in tree.body
                    if isinstance(n, ast.ClassDef) and n.name.endswith("Repository")
                )
                for cls in repositories:
                    for node in cls.body:
                        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            continue
                        if not node.name.startswith("_"):
                            self._merge_method(
                                node.name,
                                Callee(
                                    f"{dotted}.{cls.name}", "저장소", self._write_of(node, head)
                                ),
                            )

    def _merge_method(self, name: str, callee: Callee) -> None:
        """저장소 메서드는 받는 쪽을 풀지 않고 이름으로 잇는다 — 두 저장소에 같은 이름이 있으면
        모듈 · 표지를 `A|B` 로 함께 적는다(어느 DB 인지 모름을 숨기지 않게)."""
        known = self.methods.get(name)
        if known is None:
            self.methods[name] = callee
            return
        guards = [g for g in (known.write, callee.write) if g]
        self.methods[name] = Callee(
            f"{known.module}|{callee.module}", known.layer, "|".join(dict.fromkeys(guards))
        )

    @staticmethod
    def _write_of(node: ast.FunctionDef | ast.AsyncFunctionDef, head: str) -> str:
        for decorator in node.decorator_list:
            target = decorator.func if isinstance(decorator, ast.Call) else decorator
            name = target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", "")
            if name in WRITE_DECORATORS:
                arg = ""
                if isinstance(decorator, ast.Call) and decorator.args:
                    first = decorator.args[0]
                    arg = (
                        first.value
                        if isinstance(first, ast.Constant) and isinstance(first.value, str)
                        else ""
                    )
                return f"{name}({arg})" if arg else name
        if head in WRITE_LAYERS and WRITE_VERB.match(node.name):
            return "이름으로 짐작"
        return ""

    def calls(self, file: str) -> list[Call]:
        tree = self.found.trees[file]
        module_alias: dict[str, str] = {}
        function_alias: dict[str, tuple[str, str]] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                if not node.module.startswith("capa_simulation"):
                    continue
                base = node.module[len("capa_simulation") :].lstrip(".")
                for alias in node.names:
                    name = alias.asname or alias.name
                    candidate = f"{base}.{alias.name}".strip(".")
                    if candidate in self.modules:
                        module_alias[name] = candidate
                    elif (base, alias.name) in self.functions:
                        function_alias[name] = (base, alias.name)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith("capa_simulation."):
                        dotted = alias.name[len("capa_simulation.") :]
                        if dotted in self.modules:
                            module_alias[alias.asname or alias.name] = dotted
        out: list[Call] = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            callee: Callee | None = None
            name = ""
            if isinstance(func, ast.Name) and func.id in function_alias:
                module, name = function_alias[func.id]
                callee = self.functions[(module, name)]
            elif isinstance(func, ast.Attribute):
                name = func.attr
                if isinstance(func.value, ast.Name) and func.value.id in module_alias:
                    callee = self.functions.get((module_alias[func.value.id], name))
                elif name in self.methods:
                    callee = self.methods[name]
            if callee is not None:
                out.append(
                    Call(
                        callee.module,
                        name,
                        callee.layer,
                        callee.write,
                        clear=name.startswith("clear_"),
                    )
                )
        return out


# --------------------------------------------------------------------------- 창구 사본
def import_catalog(markdown: Path) -> dict[str, object]:
    """저장소 밖 창구 후보 목록(md 표)을 사본 JSON 으로 — 명세 · 메모 칸은 싣지 않는다."""
    rows: list[dict[str, object]] = []
    section = ""
    previous = ""
    for line in read_text(markdown).splitlines():
        heading = re.match(r"^### ([A-Z])\. (.+)$", line)
        if heading:
            section = f"{heading.group(1)}. {heading.group(2).strip()}"
            continue
        if not re.match(r"^\| [A-Z]\d\d \|", line):
            continue
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        row_id, route, kind, long, used_by, server = cells[:6]
        if used_by.startswith("같음"):
            used_by = previous
        previous = used_by
        functions: list[str] = []
        modules: list[str] = []
        for token in re.findall(r"`([^`]+)`", server):
            if "/" in token:
                dotted = re.sub(r":.*$", "", token).removesuffix(".py")
                for short, full in (
                    ("scs/", ""),
                    ("comp/", "components/"),
                    ("svc/", "services/"),
                    ("per/", "persistence/"),
                ):
                    if dotted.startswith(short):
                        dotted = full + dotted[len(short) :]
                        break
                dotted = dotted.replace("/", ".")
                if dotted and dotted not in modules:
                    modules.append(dotted)
                continue
            name = token.split("(")[0].split(".")[-1]
            if (
                re.match(r"^[A-Za-z_]\w*$", name)
                and not token.startswith(":")
                and name not in functions
            ):
                functions.append(name)
        rows.append(
            {
                "id": row_id,
                "section": section,
                "route": route.replace("`", ""),
                "kind": kind,
                "long": long,
                "used_by": used_by,
                "functions": functions,
                "modules": modules,
            }
        )
    return {
        "note": "창구 후보 목록(2026-12-01 React 검토 api-catalog.md) 사본 — 명세 · 메모 칸 뺌.",
        "rows": rows,
    }


def catalog_screens(used_by: str) -> tuple[list[str], list[str]]:
    """「쓰는 화면」 칸 → (화면 id, 못 가린 머리 낱말). 괄호 안 낱말은 머리를 따른다."""
    parts = [p.strip() for p in re.split(r" · |, ", used_by) if p.strip()]
    found: list[str] = []
    unknown: list[str] = []
    depth = 0
    for part in parts:
        head = depth == 0
        depth += part.count("(") - part.count(")")
        if not head:
            continue
        match = next((sid for prefix, sid in CATALOG_ALIASES if part.startswith(prefix)), None)
        if match is None:
            unknown.append(part)
        elif match not in found:
            found.append(match)
    return found, unknown


# --------------------------------------------------------------------------- 묶음마다 모으기
@dataclass
class Group:
    id: str
    title: str
    files: list[str]
    note: dict[str, object]


def groups(root: Path, screen_list: list[Screen], own: Ownership, found: Scan) -> list[Group]:
    out = [
        Group(
            s.id,
            s.title,
            own.files(s.id, s.path),
            {
                "href": s.href,
                "implementing": s.implementing,
                "own_components": list(own.own[s.id]),
                "shared_components": list(own.shared[s.id]),
                "common_reached": list(own.common_reached[s.id]),
                "base_modules": list(own.tops[s.id]),
            },
        )
        for s in screen_list
    ]
    out.append(
        Group(
            SHELL_ID,
            "껍데기(app.py · 사이드바 · 머리 띠 · 탭 줄 · 알림 칸)",
            own.files(SHELL_ID),
            {},
        )
    )
    out.append(Group(COMMON_ID, "공용 바탕(여덟 화면 이상이 닿는 조각)", own.files(COMMON_ID), {}))
    taken = {f for g in out for f in g.files}
    rest = [
        f
        for f in found.trees
        if f not in taken
        and (f.startswith(f"{COMPONENTS_DIR}/") or "/" not in f[len(PACKAGE_DIR) + 1 :])
    ]
    rest = [f for f in rest if f.startswith(PACKAGE_DIR) and not f.endswith("__init__.py")]
    out.append(Group(BASE_ID, "바탕 모듈 · 어느 화면 사슬에도 들지 않은 조각", sorted(rest), {}))
    return out


def _memory_key(site: Site) -> str:
    return site.bucket + (site.store if site.bucket == "B" else "")


def render(root: Path = ROOT) -> dict[str, str]:
    screen_list = screens(root)
    own = ownership(root, screen_list)
    found = scan(root)
    rules = MemoryRules.load(root / RULES)
    stale = rules.stale_entries(root, found)
    if stale:
        raise SystemExit(
            "memory_rules.json 의 손 보정 줄이 지금 코드에 없는 이름을 가리킨다"
            "(줄을 고치거나 지운다):\n" + "\n".join(stale)
        )
    for site in found.sites:
        site.bucket, site.store, site.label = rules.classify(site)
    catalog = json.loads(read_text(root / CATALOG))
    rows = catalog["rows"]
    unknown = sorted({u for row in rows for u in catalog_screens(row["used_by"])[1]})
    if unknown:
        raise SystemExit(
            "api_catalog.json 「쓰는 화면」 머리 낱말을 화면에 잇지 못했다(CATALOG_ALIASES): "
            + ", ".join(unknown)
        )
    index = CallIndex(root, found)
    calls_by_file = {f: index.calls(f) for f in found.trees}
    sites_by_file: dict[str, list[Site]] = defaultdict(list)
    for site in found.sites:
        sites_by_file[site.file].append(site)
    function_rows: dict[str, list[str]] = defaultdict(list)
    module_rows: dict[str, list[str]] = defaultdict(list)
    screen_rows: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        for name in row["functions"]:
            function_rows[name].append(row["id"])
        if not row["functions"]:
            # 함수 이름 없이 파일만 적은 줄만 모듈로 잇는다(함수를 적은 줄까지 모듈로 이으면 넓다).
            for module in row["modules"]:
                module_rows[module].append(row["id"])
        for sid in catalog_screens(row["used_by"])[0]:
            screen_rows[sid].append(row["id"])
    out_groups: list[dict[str, object]] = []
    linked_rows: set[str] = set()
    for group in groups(root, screen_list, own, found):
        calls = [c for f in group.files for c in calls_by_file.get(f, [])]
        sites = [s for f in group.files for s in sites_by_file.get(f, [])]
        reads = Counter((c.layer, c.module, c.name) for c in calls if not c.write and not c.clear)
        writes = Counter((c.module, c.name, c.write) for c in calls if c.write)
        clears = Counter((c.module, c.name) for c in calls if c.clear and not c.write)
        memory = Counter((_memory_key(s), s.key or s.key_expr, s.label, s.slot) for s in sites)
        names = {c.name for c in calls}
        modules = {c.module for c in calls} | {
            f[len(PACKAGE_DIR) + 1 :].removesuffix(".py").replace("/", ".") for f in group.files
        }
        links: dict[str, list[str]] = defaultdict(list)
        for rid in screen_rows.get(group.id, []):
            links[rid].append("화면")
        for name in sorted(names):
            for rid in function_rows.get(name, []):
                links[rid].append(name)
        for module in sorted(modules):
            for rid in module_rows.get(module, []):
                links[rid].append(module)
        linked_rows |= set(links)
        uncovered = sorted(
            {
                f"{c.module}.{c.name}"
                for c in calls
                if (c.write or (c.layer == LAYERS["persistence"] and not c.clear))
                and c.name not in function_rows
                and not ACCESSOR.match(c.name)
            }
        )
        row_by_id = {r["id"]: r for r in rows}
        out_groups.append(
            {
                "id": group.id,
                "title": group.title,
                **group.note,
                "files": group.files,
                "reads": [
                    {"layer": layer, "module": module, "function": name, "sites": n}
                    for (layer, module, name), n in sorted(
                        reads.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])
                    )
                ],
                "writes": [
                    {"module": module, "function": name, "guard": guard, "sites": n}
                    for (module, name, guard), n in sorted(writes.items())
                ],
                "clears": [
                    {"module": m, "function": n, "sites": k} for (m, n), k in sorted(clears.items())
                ],
                "memory": [
                    {"group": key, "key": name, "label": label, "slot": slot, "sites": n}
                    for (key, name, label, slot), n in sorted(
                        memory.items(),
                        key=lambda kv: (
                            MEMORY_ORDER.index(kv[0][0]) if kv[0][0] in MEMORY_ORDER else 99,
                            kv[0][1],
                            kv[0][2],
                            kv[0][3],
                        ),
                    )
                ],
                "memory_counts": {
                    k: sum(n for (g, *_), n in memory.items() if g == k)
                    for k in MEMORY_ORDER
                    if any(g == k for (g, *_), _ in memory.items())
                },
                "catalog": [
                    {
                        "id": rid,
                        "route": row_by_id[rid]["route"],
                        "kind": row_by_id[rid]["kind"],
                        "by": by,
                    }
                    for rid, by in sorted(links.items())
                ],
                "uncatalogued": uncovered,
            }
        )
    total_sites = [s for s in found.sites if not s.slot]
    total_slots = [s for s in found.sites if s.slot]
    totals = {
        "groups": len(out_groups),
        "screens": len(screen_list),
        "session_sites": len(total_sites),
        "session_slots": len(total_slots),
        "unclassified": sum(1 for s in found.sites if s.bucket == "?"),
        "by_bucket": {k: sum(1 for s in total_sites if s.bucket == k) for k in (*BUCKETS, "?")},
        "slots_by_bucket": {
            k: sum(1 for s in total_slots if s.bucket == k) for k in (*BUCKETS, "?")
        },
        "catalog_rows": len(rows),
        "catalog_rows_linked": len(linked_rows),
    }
    unlinked = [
        {"id": r["id"], "route": r["route"], "used_by": r["used_by"]}
        for r in rows
        if r["id"] not in linked_rows
    ]
    data = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "buckets": BUCKETS,
        "stores": STORES,
        "totals": totals,
        "groups": out_groups,
        "catalog_unlinked": unlinked,
    }
    return {OUT_JSON: _json_groups(data), OUT_MD: md_quote(render_md(data))}


def _json_groups(data: dict[str, object]) -> str:
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def _codes(items: list[str]) -> str:
    return " · ".join(f"`{i}`" for i in items) if items else "없음"


INTRO = (
    "- **무엇.** 새 서버 창구 계약의 「읽기 · 쓰기」 칸 바탕. 화면(과 껍데기 · 공용 바탕 · 바탕"
    " 모듈)마다 다시 지을 파일에서 부르는 서버 쪽 함수(읽기) · 저장 자리(쓰기) · 캐시 비우기 ·"
    " 세션 칸(기억)을 모으고 창구 후보 줄과 잇는다.",
    "- **읽기.** 서비스 · 저장소 · 입출력 · 도메인 · 인증 · 감사 층 함수와 저장소 메서드, 그리고"
    " 화면 쪽 바탕 모듈(`src/capa_simulation/*.py`) 함수 — 바탕 함수는 서버가 부르려면 Streamlit"
    " 없는 곳으로 떼야 할 후보다.",
    "- **쓰기.** 저장소 벽 · 감사 표지(`audited(사건)` · `gated(동작)`)가 붙은 메서드, 표지 없이"
    " 이름이 저장 동사인 저장소 · 인증 · 감사 · 입출력 함수(「이름으로 짐작」). 저장소 메서드는"
    " 받는 객체를 풀지 않고 메서드 이름으로 잇는다 — 두 저장소(시나리오 · 설비)에 같은 이름이"
    " 있으면"
    " `A|B` 로 둘 다 적는다.",
    "- **기억.** `.session_state` 자리와 `SessionSlot` 선언의 키를 넷으로 가름 — S 서버 편집본 ·"
    " B 브라우저 화면 값(BU 주소 · BT 메모리 + sessionStorage · BF 폼 초안 · BQ 계산 입력 ·"
    " BL localStorage) · R id 로 다시 지음 · X 없어질 것. 가름 표는"
    " [`source/memory_rules.json`](source/memory_rules.json).",
    "- **창구 잇기.** 창구 후보 사본([`source/api_catalog.json`](source/api_catalog.json))의"
    " 「쓰는 화면」 이 이 화면이면 「화면」, 「서버 함수」 이름이 이 화면이 부르는 것과 같으면 그"
    " 이름으로(함수 없이 파일만 적은 줄은 모듈로) 잇는다. 「창구 줄 없는 저장소 읽기 · 쓰기」 는"
    " 저장소 층 읽기와 쓰기 가운데 어느 창구 줄의 서버 함수 칸에도 없는 것이다(창구 계약을 지을"
    " 때 줄을 더하거나 다른 창구 안 몫으로 가른다).",
)
SUMMARY_HEAD = (
    "| 묶음 | 이름 | 파일 | 읽기 | 쓰기 | 비우기 | 기억(S · B · R · X) | 창구 줄 |"
    " 창구 없는 저장소 읽기 · 쓰기 |"
)


def _times(n: int) -> str:
    return f" ×{n}" if n > 1 else ""


def _summary_row(g: dict[str, Any]) -> str:
    counts = g["memory_counts"]
    browser = sum(v for k, v in counts.items() if k.startswith("B"))
    memory = f"{counts.get('S', 0)} · {browser} · {counts.get('R', 0)} · {counts.get('X', 0)}"
    return (
        f"| `{g['id']}` | {g['title']} | {len(g['files'])} | {len(g['reads'])} |"
        f" {len(g['writes'])} | {len(g['clears'])} | {memory} | {len(g['catalog'])} |"
        f" {len(g['uncatalogued'])} |"
    )


def _group_lines(g: dict[str, Any]) -> list[str]:
    lines = [f"## {g['title']} (`{g['id']}`)", ""]
    if "own_components" in g:
        lines.append(
            f"- 파일 {len(g['files'])} — 화면 전용 조각 {_codes(g['own_components'])} ·"
            f" 함께 쓰는 조각 {_codes(g['shared_components'])}"
        )
        lines.append(
            f"- 닿는 공용 바탕 {_codes(g['common_reached'])} ·"
            f" 바탕 모듈 {_codes(g['base_modules'])}"
        )
    else:
        lines.append(f"- 파일 {len(g['files'])}: {_codes([Path(f).stem for f in g['files']])}")
    by_layer: dict[str, list[str]] = defaultdict(list)
    for r in g["reads"]:
        by_layer[r["layer"]].append(f"`{r['module']}.{r['function']}`{_times(r['sites'])}")
    lines.append("- **읽기**" + ("" if by_layer else " 없음"))
    lines += [f"  - {layer}: {' · '.join(by_layer[layer])}" for layer in sorted(by_layer)]
    lines.append("- **쓰기**" + ("" if g["writes"] else " 없음"))
    lines += [
        f"  - `{w['module']}.{w['function']}` — {w['guard']}{_times(w['sites'])}"
        for w in g["writes"]
    ]
    if g["clears"]:
        lines.append(
            "- **비우기** " + " · ".join(f"`{c['module']}.{c['function']}`" for c in g["clears"])
        )
    lines.append("- **기억**" + ("" if g["memory"] else " 없음"))
    by_group: dict[str, list[str]] = defaultdict(list)
    for m in g["memory"]:
        slot = " · 창구 선언" if m["slot"] else ""
        by_group[m["group"]].append(f"`{m['key']}`({m['label']}{slot}){_times(m['sites'])}")
    lines += [
        f"  - {_memory_name(k)}: {' · '.join(by_group[k])}" for k in MEMORY_ORDER if k in by_group
    ]
    links = [f"{c['id']} `{c['route']}`({', '.join(c['by'])})" for c in g["catalog"]]
    lines.append("- **창구 줄** " + (" · ".join(links) if links else "없음"))
    lines.append(f"- **창구 줄 없는 저장소 읽기 · 쓰기** {_codes(g['uncatalogued'])}")
    lines.append("")
    return lines


def render_md(data: dict[str, Any]) -> str:
    totals = data["totals"]
    by_bucket = totals["by_bucket"]
    lines = [
        "# React 판 화면별 읽기 · 쓰기 · 기억 목록",
        "",
        "> 생성물 — 손대지 않는다. `scripts/build_react_screen_io.py` 로 다시 짓고,"
        " `tests/test_react_screen_io.py` 가 낡음을 막는다."
        " 기계용은 [`screen_io.json`](screen_io.json).",
        "",
        *INTRO,
        f"- **수.** 세션 칸 자리 {totals['session_sites']}곳(S {by_bucket['S']} ·"
        f" B {by_bucket['B']} · R {by_bucket['R']} · X {by_bucket['X']} ·"
        f" 미분류 {by_bucket['?']})"
        f" · `SessionSlot` 선언 {totals['session_slots']}곳. 창구 후보"
        f" {totals['catalog_rows']}줄 가운데 화면과 이은 줄 {totals['catalog_rows_linked']}.",
        "",
        "## 한눈에",
        "",
        SUMMARY_HEAD,
        "|---|---|---:|---:|---:|---:|---|---:|---:|",
    ]
    lines += [_summary_row(g) for g in data["groups"]]
    lines.append("")
    for g in data["groups"]:
        lines += _group_lines(g)
    lines += ["## 화면과 이어지지 않은 창구 줄", ""]
    lines += [f"- {u['id']} `{u['route']}` — {u['used_by']}" for u in data["catalog_unlinked"]] or [
        "- 없음"
    ]
    return "\n".join(lines) + "\n"


def _memory_name(key: str) -> str:
    if key.startswith("B") and len(key) == 2:
        return f"{key} {BUCKETS['B']} · {STORES[key[1]]}"
    return f"{key} {BUCKETS.get(key, '미분류')}"


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check", action="store_true", help="생성물이 낡았으면 1 로 끝낸다(쓰지 않음)"
    )
    parser.add_argument(
        "--import-catalog", type=Path, help="창구 후보 목록 md 에서 사본 JSON 을 다시 뜬다"
    )
    args = parser.parse_args(argv)
    if args.import_catalog is not None:
        target = root / CATALOG
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(import_catalog(args.import_catalog), ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8",
        )
    return write_or_check(root, None, render(root), args.check, "build_react_screen_io")


if __name__ == "__main__":
    raise SystemExit(main())
