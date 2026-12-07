// Purpose: 편집 표 키 등록부(grid/core/keys) ↔ EditGrid 칸 키 처리 맞댐 — 등록부 줄마다 onKeyDown 이 처리하고(case 표식), onKeyDown 이 처리하는 줄은 모두 등록부에 있다(로컬 갈래 포함 — Space 맞댐 tests/test_space_editor_shortcuts_js.py 꼴).
import { describe, expect, it } from 'vitest'
import { GRID_KEYS, gridKeyAction, panelRows, type KeyEventLike } from './keys.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/grid/core/'))
const EDIT_GRID = fs.readFileSync(`${src}/grid/view/EditGrid.tsx`, 'utf8')

/** onKeyDown 몸(등록부로 가르는 자리) — `const onKeyDown = useCallback(` 부터 `const onInput` 앞까지. */
function handlerBody(): string {
  const start = EDIT_GRID.indexOf('const onKeyDown = useCallback(')
  const end = EDIT_GRID.indexOf('const onInput = useCallback(')
  expect(start).toBeGreaterThan(0)
  expect(end).toBeGreaterThan(start)
  return EDIT_GRID.slice(start, end)
}

function press(key: string, mods: Partial<KeyEventLike> = {}): KeyEventLike {
  return { key, code: mods.code ?? '', ctrlKey: false, metaKey: false, shiftKey: false, altKey: false, ...mods }
}

describe('편집 표 키 등록부', () => {
  it('등록부 줄(칸 · 편집기 · 끝 줄)마다 onKeyDown 에 case 표식이 있고, onKeyDown 의 case 표식은 모두 등록부 줄이다', () => {
    const body = handlerBody()
    const cases = new Set([...body.matchAll(/case '([A-Za-z]+)':/g)].map((match) => match[1]))
    const handled = new Set(GRID_KEYS.filter((row) => row.mode !== 'find').map((row) => row.id))
    expect([...handled].filter((id) => !cases.has(id))).toEqual([])
    expect([...cases].filter((id) => !handled.has(id as string))).toEqual([])
    // 키 처리는 등록부로만 가른다 — 칸 · 편집기 · 끝 줄 셋 모두 gridKeyAction 을 부른다.
    expect(body.match(/gridKeyAction\(event, '(cell|edit|append)'/g)?.length).toBe(3)
    // 글자 단축키를 손으로 가르지 않는다(등록부의 ctrlLetter 만).
    expect(body).not.toMatch(/shortcutLetter\(/)
  })

  it('한 모드 안에서 같은 id 가 두 번 서지 않고, 모든 줄에 판 조합이 있다', () => {
    for (const mode of ['cell', 'edit', 'append', 'find'] as const) {
      const ids = GRID_KEYS.filter((row) => row.mode === mode).map((row) => row.id)
      expect(new Set(ids).size).toBe(ids.length)
    }
    for (const row of GRID_KEYS) expect(row.keys.length).toBeGreaterThan(0)
  })

  it('다시 실행 두 키(Ctrl+Y · Ctrl+Shift+Z)는 한 줄이고, 로컬 편집 표에는 되돌리기 · 다시 실행 줄이 없다(삼키는 「없음」 줄만)', () => {
    const redo = GRID_KEYS.filter((row) => row.id === 'redo')
    expect(redo).toHaveLength(1)
    expect(redo[0]?.keys).toEqual(['Control+Y', 'Control+Shift+Z'])
    expect(gridKeyAction(press('y', { ctrlKey: true }), 'cell', 'generic')).toBe('redo')
    expect(gridKeyAction(press('Z', { ctrlKey: true, shiftKey: true }), 'cell', 'generic')).toBe('redo')
    expect(gridKeyAction(press('z', { ctrlKey: true }), 'cell', 'generic')).toBe('undo')
    // 한글 자판 — key 가 「ㅋ」 여도 자판 자리(code)로 읽는다.
    expect(gridKeyAction(press('ㅋ', { ctrlKey: true, code: 'KeyZ' }), 'cell', 'generic')).toBe('undo')
    expect(gridKeyAction(press('z', { ctrlKey: true }), 'cell', 'local')).toBe('noHistory')
    expect(gridKeyAction(press('y', { ctrlKey: true }), 'cell', 'local')).toBe('noHistory')
    expect(panelRows('local').some((row) => row.id === 'undo' || row.id === 'redo')).toBe(false)
  })

  it('「?」 · 글자는 등록부에 없다 — 칸 편집기로 들어간다(키로 판을 열지 않음)', () => {
    expect(gridKeyAction(press('?', { shiftKey: true }), 'cell', 'generic')).toBeNull()
    expect(gridKeyAction(press('a'), 'cell', 'generic')).toBeNull()
    expect(gridKeyAction(press('?'), 'edit', 'generic')).toBeNull()
  })

  it('판 줄은 범용 갈래 줄 모두다(끝 줄 · 「없음」 줄은 로컬 갈래 몫)', () => {
    const rows = panelRows('generic')
    expect(rows).toHaveLength(GRID_KEYS.filter((row) => row.flavors.includes('generic')).length)
    expect(rows.some((row) => row.mode === 'append' || row.id === 'noHistory')).toBe(false)
  })
})
