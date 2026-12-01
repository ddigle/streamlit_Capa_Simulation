# Purpose: 공용 사례 파일의 편집 표 순수 사례를 지금 손 JS 구획이 같은 답으로 내는지 node 로 본다.

"""편집 표 순수 계산의 계약 — 지금 JS · 새 TS 가 같은 사례 파일을 읽는다(React 판 준비 7).

`tests/fixtures/edit_grid_cases.json` 의 `pure` 는 사례마다 돌릴 구획(`// <이름>` 표지)과 단계(함수
· 인자 ·
기대)를 든다. 이 시험은 지금 손 JS 자산에서 그 구획을 떼어 node 로 돌리고, 새 React 편집 표는
`frontend/src/grid/core/cases.test.ts` 가 같은 사례를 TS 모듈로 돌린다. 인자 표지 · 결과 고르기
규칙은 두 러너가
같다(`frontend/src/grid/core/caseRunner.ts` 머리말). 규칙을 바꾸면 사례부터 고친다.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path
from typing import Any

import pytest
from edit_grid_node import run_node, section

ROOT = Path(__file__).resolve().parents[1]
COMPONENTS = ROOT / "src" / "capa_simulation" / "components"
CASES: list[dict[str, Any]] = json.loads(
    (Path(__file__).parent / "fixtures" / "edit_grid_cases.json").read_text(encoding="utf-8")
)["pure"]

# 구획 이름 → 그 구획이 든 자산 파일.
_FILES: dict[str, tuple[str, ...]] = {
    "edit_grid_assets/eg_pure.js": (
        "eg-codes",
        "eg-format",
        "eg-outbox",
        "eg-nav",
        "eg-view",
        "eg-layout",
        "eg-changes",
    ),
    "edit_grid_assets/eg_select.js": ("eg-rect", "eg-clip"),
    "edit_grid_assets/eg_fill.js": ("eg-paste", "eg-fill"),
    "edit_grid_assets/eg_toolbar.js": ("eg-search", "eg-summary", "eg-width"),
    "edit_grid_assets/eg_rows.js": ("eg-kinds",),
    "grid_shared_assets/nav.js": ("grid-nav",),
    "grid_shared_assets/outbox.js": ("grid-outbox",),
    "equipment_master_grid_assets/grid.js": (
        "grid-paste",
        "grid-match",
        "grid-plan",
        "grid-sort",
        "grid-view",
        "grid-codes",
        "grid-new",
        "grid-choice",
        "grid-place",
        "grid-feed",
    ),
    "scenario_list_grid_assets/list.js": (
        "list-move",
        "list-ime",
        "list-head",
        "list-gate",
        "list-batch",
    ),
}
SECTION_FILE = {name: path for path, names in _FILES.items() for name in names}

# `frontend/src/grid/core/caseRunner.ts` 와 같은 풀이(인자 표지 · 콜백 · 결과 고르기 · 단계).
RUNNER = r"""
const __input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
const __isRecord = (v) => typeof v === 'object' && v !== null && !Array.isArray(v)
const __idOf = (v) => (__isRecord(v) && 'id' in v ? v.id : v)
const __FNS = {
  has: (spec) => {
    const keys = new Set(spec.keys.map(String))
    return (...args) => keys.has(args.map((a) => String(__idOf(a))).join(','))
  },
  not: (spec, decode) => {
    const inner = decode(spec.of)
    return (...args) => !inner(...args)
  },
  const: (spec) => () => spec.value,
  at: (spec) => {
    const list = spec.list
    const nan = Boolean(spec.nan)
    return (i) => {
      const value = list[Number(i)]
      return nan && (value === null || value === undefined) ? NaN : value
    }
  },
  measure: (spec) => (text, head) => String(text).length * Number(spec.perChar) + (head ?
  Number(spec.head || 0) : 0),
  storage: (spec) => {
    const items = Object.assign({}, spec.items || {})
    const broken = Boolean(spec.broken)
    return {
      items,
      getItem(key) {
        if (broken) throw new Error('막힘')
        return Object.prototype.hasOwnProperty.call(items, key) ? items[key] : null
      },
      setItem(key, value) {
        if (broken) throw new Error('막힘')
        items[key] = String(value)
      },
    }
  },
}
function __decodeArg(value, vars) {
  if (Array.isArray(value)) return value.map((item) => __decodeArg(item, vars))
  if (!__isRecord(value)) return value
  if ('$nan' in value) return NaN
  if ('$f64' in value) return Float64Array.from(value.$f64, (x) => (x === null ? NaN : x))
  if ('$i32' in value) return Int32Array.from(value.$i32)
  if ('$map' in value) return new Map(value.$map.map(([k, v]) => [__decodeArg(k, vars),
  __decodeArg(v, vars)]))
  if ('$set' in value) return new Set(value.$set.map((item) => __decodeArg(item, vars)))
  if ('$var' in value) return vars.get(String(value.$var))
  if ('$fn' in value) {
    const make = __FNS[String(value.$fn)]
    if (!make) throw new Error('모르는 콜백 이름: ' + value.$fn)
    return make(value, (inner) => __decodeArg(inner, vars))
  }
  const __out = {}
  for (const [key, item] of Object.entries(value)) __out[key] = __decodeArg(item, vars)
  return __out
}
function __normalize(value) {
  const text = JSON.stringify(value, (key, item) => {
    if (item === undefined) return { $undefined: true }
    if (item instanceof Map) return Array.from(item.entries())
    if (item instanceof Set) return Array.from(item)
    if (ArrayBuffer.isView(item) && !(item instanceof DataView)) return Array.from(item, (x) =>
    (Number.isNaN(x) ? null : x))
    return item
  })
  return text === undefined ? null : JSON.parse(text)
}
const __pure = { __proto__: null }
for (const name of __input.names) {
  try {
    __pure[name] = eval(name)
  } catch (error) {}
}
const __out = __input.cases.map((item) => {
  const steps = item.steps || [Object.assign({ fn: item.fn, args: item.args || [] }, 'want' in item
  ? { want: item.want } : {})]
  const vars = new Map()
  return steps.map((step) => {
    const args = (step.args || []).map((arg) => __decodeArg(arg, vars))
    let raw
    if (step.fn === '$get') raw = args[0]
    else {
      if (typeof __pure[step.fn] !== 'function') throw new Error(item.name + ': 모르는 함수 ' +
      step.fn)
      raw = __pure[step.fn](...args)
    }
    if (step.as) vars.set(step.as, raw)
    return __normalize(raw)
  })
})
process.stdout.write(JSON.stringify(__out))
"""


def _steps(case: dict[str, Any]) -> list[dict[str, Any]]:
    if "steps" in case:
        return list(case["steps"])
    step = {"fn": case["fn"], "args": case.get("args", [])}
    if "want" in case:
        step["want"] = case["want"]
    return [step]


def _source(sections: tuple[str, ...]) -> str:
    parts = []
    for name in sections:
        path = COMPONENTS / SECTION_FILE[name]
        parts.append(section(path.read_text(encoding="utf-8"), name))
    return "\n".join(parts)


@functools.cache
def _results() -> dict[str, list[Any]]:
    """구획 묶음마다 node 를 한 번 — 사례 이름 → 단계마다 고른 결과."""
    groups: dict[tuple[str, ...], list[dict[str, Any]]] = {}
    for case in CASES:
        groups.setdefault(tuple(case["sections"]), []).append(case)
    found: dict[str, list[Any]] = {}
    for sections, cases in groups.items():
        names = sorted({step["fn"] for case in cases for step in _steps(case)} - {"$get"})
        got = run_node(_source(sections), RUNNER, {"names": names, "cases": cases})
        for case, steps in zip(cases, got, strict=True):
            found[case["name"]] = steps
    return found


def test_case_names_are_unique_and_sections_are_known() -> None:
    names = [case["name"] for case in CASES]
    assert len(names) == len(set(names))
    for case in CASES:
        assert case["sections"], case["name"]
        for name in case["sections"]:
            assert name in SECTION_FILE, (case["name"], name)


def test_every_ported_section_has_cases() -> None:
    """TS 로 옮긴 구획은 모두 사례가 있다(옮기지 않는 구획 — 64자 코드 · Streamlit 출납 · 회차 장치
    — 는 뺀다)."""
    covered = {name for case in CASES for name in case["sections"]}
    ported = {
        "eg-format",
        "eg-outbox",
        "eg-nav",
        "eg-view",
        "eg-layout",
        "eg-changes",
        "eg-rect",
        "eg-clip",
        "eg-paste",
        "eg-fill",
        "eg-search",
        "eg-summary",
        "eg-width",
        "eg-kinds",
        "grid-nav",
        "grid-paste",
        "grid-match",
        "grid-plan",
        "grid-sort",
        "grid-choice",
        "grid-place",
        "list-move",
        "list-ime",
        "list-gate",
    }
    assert ported <= covered, sorted(ported - covered)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["name"])
def test_the_current_js_answers_each_pure_case(case: dict[str, Any]) -> None:
    got = _results()[case["name"]]
    steps = _steps(case)
    assert len(got) == len(steps)
    for index, (step, value) in enumerate(zip(steps, got, strict=True)):
        if "want" in step:
            assert value == step["want"], (case["name"], index, step["fn"])
