# Purpose: React 판 생성기 둘이 함께 쓰는 화면 표와 화면 조각의 주인 표를 AST 로 짓는다.

"""화면 표 · 조각 주인 표(읽기만 — 앱 코드를 import 하지 않는다).

- **화면 표** — `navigation.py` 의 `PageSpec(` 호출을 모두 훑는다(이름 붙인 대입 · 묶음 안
  호출 모두). 제목이 `_implementing("…")` 이면 「(구현중)」 꼬리를 붙인다. `app_pages/` 에
  있는데 선언에 없는 파일도 화면 id 로 싣는다(제목은 파일 이름).
- **조각 주인 표** — 저장소 밖 검토 스크립트(`screen_size.py`, 2026-12-01 React 검토)의
  셈법을 옮겼다. 껍데기 = `app.py` 가 바로 들이는 조각(손 보정 셋 — 아래 상수), 공용 바탕 =
  껍데기를 거치지 않는 사슬로 여덟 화면 이상이 닿는 조각. 그다음 껍데기 · 공용 바탕을 거치지
  않는 사슬로 다시 닿아 한 화면만 닿으면 그 화면 전용, 둘 이상이면 함께 씀.
- 손 보정 표의 이름이 저장소에서 사라지면 멈춘다(조용히 다른 몫으로 가르지 않게).
"""

from __future__ import annotations

import ast
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAVIGATION = "src/capa_simulation/navigation.py"
PAGES_DIR = "app_pages"
PACKAGE_DIR = "src/capa_simulation"
COMPONENTS_DIR = f"{PACKAGE_DIR}/components"

# 화면이 아닌 묶음의 id — 화면 파일 이름과 겹치지 않게 밑줄로 시작한다.
SHELL_ID = "_shell"
COMMON_ID = "_common"

# 손 보정(검토 스크립트와 같음).
# 상수 하나만 빌리려고 app.py 가 들이는 화면 조각 — 껍데기가 아니다.
CONST_ONLY = ("home_rendering", "availability_sheet_keys")
# app.py 가 상태 한 줄을 읽으려고 들일 뿐 그리는 곳은 Admin 인 진단 조각.
ADMIN_DIAG = ("object_sync_status", "container_start_check", "load_diagnostic")
# 조건 팝업의 날짜 판 · 달 고르기 — app.py 가 period_field 를 거쳐 그린다(껍데기 몫).
SHELL_ADD = ("date_panel", "month_range_picker")
# 이만큼 이상의 화면이 닿으면 공용 바탕으로 따로 센다.
COMMON_MIN_SCREENS = 8


# 문서에는 퍼센트 포인트 기호를 쓰지 않는다 — 인용은 기호 자리만 이 말로 적는다
# (`tests/test_percent_unit_text.py` 의 문서 그물 · 사용자 규칙). 생성 md 에만 쓰고, 기계용
# JSON 은 시험 글 그대로 둔다(머리 없는 확인이 그 글을 찾음).
PERCENT_POINT = "%" + "p"
PERCENT_POINT_QUOTE = "[퍼센트 포인트 기호]"


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def md_quote(text: str) -> str:
    """생성 md 에 옮겨 적는 시험 글 — 문서 규칙에 걸리는 기호만 인용 꼴로 바꾼다."""
    return text.replace(PERCENT_POINT, PERCENT_POINT_QUOTE)


@dataclass(frozen=True)
class Screen:
    id: str
    title: str
    href: str
    path: str
    implementing: bool


def _call_name(func: ast.AST) -> str:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def _top_strings(tree: ast.Module) -> dict[str, str]:
    out: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
            value = node.value.value
            for target in node.targets:
                if isinstance(target, ast.Name) and isinstance(value, str):
                    out[target.id] = value
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            out[node.target.id] = node.value.value
    return out


def _value(node: ast.AST | None, env: dict[str, object], suffix: str) -> object:
    """선언 식 하나의 값 — 글자 · 묶음 안 이름 · f-string · `_implementing(…)` 만 푼다.

    못 풀면 None."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return env.get(node.id)
    if isinstance(node, ast.JoinedStr):
        parts: list[str] = []
        for part in node.values:
            if isinstance(part, ast.Constant):
                value: object = part.value
            elif isinstance(part, ast.FormattedValue):
                value = _value(part.value, env, suffix)
            else:
                return None
            if value is None:
                return None
            parts.append(str(value))
        return "".join(parts)
    if isinstance(node, ast.Call) and _call_name(node.func) == "_implementing" and node.args:
        inner = _value(node.args[0], env, suffix)
        return f"{inner} {suffix}" if isinstance(inner, str) else None
    return None


def _bindings(tree: ast.Module) -> dict[int, list[dict[str, object]]]:
    """묶음(제너레이터 · 목록 식) 안 `PageSpec(` 호출 → 글자 묶음을 돌며 이름에 맞춘 값들."""
    out: dict[int, list[dict[str, object]]] = {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.GeneratorExp, ast.ListComp)) or len(node.generators) != 1:
            continue
        gen = node.generators[0]
        if not isinstance(gen.iter, (ast.Tuple, ast.List)):
            continue
        names = (
            [gen.target.id]
            if isinstance(gen.target, ast.Name)
            else [t.id if isinstance(t, ast.Name) else "" for t in gen.target.elts]
            if isinstance(gen.target, ast.Tuple)
            else []
        )
        envs: list[dict[str, object]] = []
        for element in gen.iter.elts:
            values = (
                element.elts if isinstance(element, ast.Tuple) and len(names) > 1 else [element]
            )
            if len(values) != len(names) or not all(isinstance(v, ast.Constant) for v in values):
                envs = []
                break
            envs.append({n: v.value for n, v in zip(names, values, strict=True) if n})  # type: ignore[attr-defined]
        for call in ast.walk(node.elt):
            if isinstance(call, ast.Call) and _call_name(call.func) == "PageSpec" and envs:
                out[id(call)] = envs
    return out


def screens(root: Path = ROOT) -> list[Screen]:
    """화면 표 — 선언 차례(navigation.py 줄 차례), 선언 밖 화면 파일은 이름 차례로 뒤에."""
    tree = ast.parse(read_text(root / NAVIGATION))
    suffix = _top_strings(tree).get("IMPLEMENTING_SUFFIX", "(구현중)")
    bindings = _bindings(tree)
    calls = sorted(
        (
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and _call_name(node.func) == "PageSpec"
        ),
        key=lambda node: (node.lineno, node.col_offset),
    )
    found: dict[str, Screen] = {}
    for call in calls:
        keywords = {kw.arg: kw.value for kw in call.keywords if kw.arg}
        for env in bindings.get(id(call), [{}]):
            path = _value(call.args[0] if call.args else keywords.get("path"), env, suffix)
            if not (isinstance(path, str) and path.startswith(f"{PAGES_DIR}/")):
                continue
            stem = Path(path).stem
            title = _value(
                call.args[1] if len(call.args) > 1 else keywords.get("title"), env, suffix
            )
            title = title if isinstance(title, str) else stem
            url = _value(keywords.get("url_path"), env, suffix)
            href = url if isinstance(url, str) else stem
            pending = (
                "pending_source" in keywords
                and _value(keywords["pending_source"], env, suffix) is not None
            )
            progress = _value(keywords.get("in_progress"), env, suffix) is True
            implementing = title.endswith(f" {suffix}") or pending or progress
            found.setdefault(stem, Screen(stem, title, href, path, implementing))
    for path in sorted((root / PAGES_DIR).glob("*.py")):
        if path.name != "__init__.py" and path.stem not in found:
            found[path.stem] = Screen(
                path.stem, path.stem, path.stem, f"{PAGES_DIR}/{path.name}", False
            )
    return list(found.values())


def module_names(root: Path) -> tuple[set[str], set[str]]:
    """(화면 조각 이름, 꾸러미 맨 위 모듈 이름)."""
    comps = {p.stem for p in (root / COMPONENTS_DIR).glob("*.py") if p.name != "__init__.py"}
    tops = {p.stem for p in (root / PACKAGE_DIR).glob("*.py") if p.name != "__init__.py"}
    return comps, tops


def imported(path: Path, comps: set[str], tops: set[str]) -> tuple[set[str], set[str]]:
    """한 파일이 들이는 (화면 조각, 꾸러미 맨 위 모듈)."""
    tree = ast.parse(read_text(path))
    cs: set[str] = set()
    rs: set[str] = set()
    for node in ast.walk(tree):
        modules: list[str] = []
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            if node.module == "capa_simulation.components":
                cs |= {a.name for a in node.names if a.name in comps}
                continue
            if node.module == "capa_simulation":
                rs |= {a.name for a in node.names if a.name in tops}
                cs |= {a.name for a in node.names if a.name in comps}
                continue
            modules = [node.module]
        elif isinstance(node, ast.Import):
            modules = [a.name for a in node.names]
        for module in modules:
            parts = module.split(".")
            if (
                parts[:2] == ["capa_simulation", "components"]
                and len(parts) > 2
                and parts[2] in comps
            ):
                cs.add(parts[2])
            elif parts[0] == "capa_simulation" and len(parts) == 2 and parts[1] in tops:
                rs.add(parts[1])
    return cs, rs


@dataclass(frozen=True)
class Ownership:
    """조각 주인 표. 모든 값은 이름 차례로 정렬돼 있다."""

    shell: tuple[str, ...]
    common: tuple[str, ...]
    own: dict[str, tuple[str, ...]]
    shared: dict[str, tuple[str, ...]]
    common_reached: dict[str, tuple[str, ...]]
    tops: dict[str, tuple[str, ...]]
    owner: dict[str, str]

    def files(self, screen_id: str, page_path: str = "") -> list[str]:
        """화면(또는 껍데기 · 공용 바탕)이 다시 지을 몫의 파일 — 저장소 상대 경로."""
        if screen_id == SHELL_ID:
            return ["app.py", *(f"{COMPONENTS_DIR}/{c}.py" for c in self.shell)]
        if screen_id == COMMON_ID:
            return [f"{COMPONENTS_DIR}/{c}.py" for c in self.common]
        comps = sorted({*self.own.get(screen_id, ()), *self.shared.get(screen_id, ())})
        return [page_path, *(f"{COMPONENTS_DIR}/{c}.py" for c in comps)]


def ownership(root: Path = ROOT, screen_list: list[Screen] | None = None) -> Ownership:
    screen_list = screens(root) if screen_list is None else screen_list
    comps, tops = module_names(root)
    missing = [name for name in (*CONST_ONLY, *ADMIN_DIAG, *SHELL_ADD) if name not in comps]
    if missing:
        raise SystemExit(
            "react_screen_map 손 보정 표의 조각이 저장소에 없다"
            "(이름이 바뀌었으면 표를 함께 고친다): " + ", ".join(missing)
        )
    comp_imports = {
        c: imported(root / COMPONENTS_DIR / f"{c}.py", comps, tops)[0] for c in sorted(comps)
    }
    app_comps, _ = imported(root / "app.py", comps, tops)
    shell = (app_comps - set(CONST_ONLY) - set(ADMIN_DIAG)) | set(SHELL_ADD)
    page_imports = {s.id: imported(root / s.path, comps, tops) for s in screen_list}

    def closure(start: set[str], stop: set[str]) -> set[str]:
        seen: set[str] = set()
        todo = sorted(c for c in start if c not in stop)
        while todo:
            comp = todo.pop()
            if comp in seen:
                continue
            seen.add(comp)
            todo.extend(sorted(x for x in comp_imports[comp] if x not in seen and x not in stop))
        return seen

    reach = {k: closure(v[0], shell) for k, v in page_imports.items()}
    counts = Counter(c for v in reach.values() for c in v)
    common = {c for c, n in counts.items() if n >= COMMON_MIN_SCREENS}
    reach2 = {k: closure(v[0], shell | common) for k, v in page_imports.items()}
    counts2 = Counter(c for v in reach2.values() for c in v)
    own = {k: tuple(sorted(c for c in v if counts2[c] == 1)) for k, v in reach2.items()}
    shared = {k: tuple(sorted(c for c in v if counts2[c] >= 2)) for k, v in reach2.items()}
    owner = {c: k for k, cs in own.items() for c in cs}
    return Ownership(
        shell=tuple(sorted(shell)),
        common=tuple(sorted(common)),
        own=own,
        shared=shared,
        common_reached={k: tuple(sorted(v & common)) for k, v in reach.items()},
        tops={k: tuple(sorted(v[1])) for k, v in page_imports.items()},
        owner=owner,
    )


def write_or_check(
    root: Path, folder: str | None, expected: dict[str, str], check: bool, label: str
) -> int:
    """생성물을 쓰거나(`check=False`) 견준다. 견줄 때 다르거나(폴더를 주면) 남는 파일이 있으면 1."""
    target = root / folder if folder else None
    present = (
        {p.relative_to(root).as_posix() for p in target.rglob("*") if p.is_file()}
        if target is not None and target.exists()
        else set()
    )
    stale = sorted(
        path
        for path, text in expected.items()
        if not (root / path).exists() or read_text(root / path) != text
    )
    extra = sorted(present - set(expected))
    if check:
        if stale or extra:
            print(
                f"{label} 생성물이 낡았다 — `python scripts/{label}.py` 로 다시 지어 함께 커밋한다."
            )
            for path in stale:
                print(f"  다름: {path}")
            for path in extra:
                print(f"  남음: {path}")
            return 1
        return 0
    for path in stale:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(expected[path], encoding="utf-8", newline="\n")
    for path in extra:
        (root / path).unlink()
    return 0
