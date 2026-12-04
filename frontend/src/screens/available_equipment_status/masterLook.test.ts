// Purpose: 설비 마스터 표 꼴(칸 폭 · 줄 · 머리 높이 · 바뀐 칸 세모 · 커서)을 지금 그리드 CSS · JS(equipment_master_grid_assets · grid_shared cells.css)와 맞댄다(결정 9).
import { describe, expect, it } from 'vitest'
import { CHECK_W, HEAD_PX, NARROW_MEDIA, NARROW_NAME_W, REMOVE_W, ROW_PX, WIDTHS } from './MasterGrid.tsx'
import { MT } from './masterTypes.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repoRoot = here.slice(0, here.lastIndexOf('/frontend/src/screens/available_equipment_status/'))
const CUR = `${repoRoot}/src/capa_simulation/components`
const CUR_GRID_CSS = fs.readFileSync(`${CUR}/equipment_master_grid_assets/grid.css`, 'utf8')
const SERVICE_PY = fs.readFileSync(`${repoRoot}/src/capa_simulation/services/equipment_grid.py`, 'utf8')
const CUR_GRID_JS = fs.readFileSync(`${CUR}/equipment_master_grid_assets/grid.js`, 'utf8')
const CUR_CELLS_CSS = fs.readFileSync(`${CUR}/grid_shared_assets/cells.css`, 'utf8')
const EQUIPMENT_CSS = fs.readFileSync(`${repoRoot}/frontend/src/screens/available_equipment_status/equipment.css`, 'utf8')
const TABLES_CSS = fs.readFileSync(`${repoRoot}/frontend/src/screens/available_equipment_status/tables.css`, 'utf8')
const CUR_WORKSPACE_PY = fs.readFileSync(`${CUR}/equipment_data_workspace.py`, 'utf8')
const MASTER_CSS = fs.readFileSync(`${repoRoot}/frontend/src/screens/available_equipment_status/master.css`, 'utf8')
const CUR_SIDE_PY = fs.readFileSync(`${CUR}/side_panel.py`, 'utf8')

/** 선택자 하나가 든 규칙들의 선언(뒤 규칙이 앞을 덮음). 주석은 걷는다. */
export function rule(css: string, selector: string): Record<string, string> {
  const text = css.replace(/\/\*[\s\S]*?\*\//g, '')
  const out: Record<string, string> = {}
  for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const heads = (match[1] ?? '').split(',').map((part) => part.trim())
    if (!heads.includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at < 0) continue
      out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

const px = (value: string | undefined): number => Number.parseFloat(value ?? 'NaN')
const MEDIA = /@media([^{]*)\{((?:[^{}]*\{[^{}]*\})*[^{}]*)\}/g
/** @media 덩이를 걷은 바탕 규칙. */
const base = (css: string): string => css.replace(/\/\*[\s\S]*?\*\//g, '').replace(MEDIA, '')
/** 조건이 `query` 인 @media 덩이 안 규칙. */
const media = (css: string, query: string): string =>
  [...css.replace(/\/\*[\s\S]*?\*\//g, '').matchAll(MEDIA)].filter((match) => (match[1] ?? '').trim() === query).map((match) => match[2] ?? '').join('\n')

describe('설비 마스터 표 꼴 — 지금 그리드와 같음', () => {
  it('칸 폭은 서버 칸 꼴 낱말마다 지금 .emg-w-<꼴> 폭이고, 고르기 · 목록에서 빼기 칸도 같은 폭이다', () => {
    const literal = /ColumnWidth = Literal\[([^\]]+)\]/.exec(SERVICE_PY)?.[1] ?? ''
    const kinds = [...literal.matchAll(/"(\w+)"/g)].map((match) => match[1] ?? '')
    expect(kinds.length).toBeGreaterThan(5)
    for (const kind of kinds) expect([kind, WIDTHS[kind]]).toEqual([kind, px(rule(base(CUR_GRID_CSS), `.emg-w-${kind}`)['width'])])
    expect(Object.keys(WIDTHS).sort()).toEqual([...kinds].sort())
    expect(CHECK_W).toBe(px(rule(base(CUR_GRID_CSS), '.emg-w-chk')['width']))
    expect(REMOVE_W).toBe(px(rule(base(CUR_GRID_CSS), '.emg-w-rm')['width']))
  })

  it('좁은 창(640px 이하)에서는 설비명 칸만 지금 @media 값으로 좁아진다', () => {
    const narrow = media(CUR_GRID_CSS, '(max-width: 640px)')
    expect(NARROW_MEDIA).toBe('(max-width: 640px)')
    expect(NARROW_NAME_W).toBe(px(rule(narrow, '.emg-w-name')['width']))
    // 다른 칸 폭은 좁은 창에서도 그대로다.
    for (const kind of Object.keys(WIDTHS).filter((name) => name !== 'name')) expect(rule(narrow, `.emg-w-${kind}`)['width']).toBeUndefined()
  })

  it('줄 높이 34 · 머리 42(지금 grid.js ROW_H · ensureVisible headH · cells.css .emg-row · .emg-head)이고 표 상자 높이 끝은 지금 .emg-box 다', () => {
    expect(CUR_GRID_JS).toMatch(new RegExp(`const ROW_H = ${ROW_PX}\\n`))
    expect(CUR_GRID_JS).toMatch(new RegExp(`const headH = ${HEAD_PX}\\n`))
    expect(px(rule(CUR_CELLS_CSS, '.emg-row')['height'])).toBe(ROW_PX)
    expect(px(rule(CUR_CELLS_CSS, '.emg-head')['height'])).toBe(HEAD_PX)
    expect(px(rule(MASTER_CSS, '.eq-grid-table.eqm-grid-table td')['height'])).toBe(ROW_PX)
    // 공용 작은 편집표 칸 높이(.eq-grid-table td — 30px)보다 앞서는 선택자다(빌드 차례와 상관없이).
    expect(rule(EQUIPMENT_CSS, '.eq-grid-table td')['height']).toBe('30px')
    expect(px(rule(MASTER_CSS, '.eqm-grid-table thead th')['height'])).toBe(HEAD_PX)
    expect(rule(MASTER_CSS, '.eqm-grid-scroll')['max-height']).toBe(rule(CUR_GRID_CSS, '.emg-box')['max-height'])
  })

  it('바뀐 칸은 바뀐 칸 칠 + 오른쪽 위 8px 세모다(지금 cells.css .emg-c.is-changed · ::after)', () => {
    const asNew = (decls: Record<string, string>) =>
      Object.fromEntries(Object.entries(decls).map(([name, value]) => [name, value.replace('--emg-changed-fill', '--capa-grid-changed-fill').replace('--emg-changed-mark', '--capa-grid-changed-mark')]))
    expect(rule(MASTER_CSS, '.eq-grid-table.eqm-grid-table td[data-changed]')).toEqual(asNew(rule(CUR_CELLS_CSS, '.emg-c.is-changed')))
    expect(rule(EQUIPMENT_CSS, '.eq-grid-table td[data-changed]')['background']).toBe('var(--st-yellow-background-color)')
    expect(rule(MASTER_CSS, '.eqm-grid-table td[data-changed]::after')).toEqual(asNew(rule(CUR_CELLS_CSS, '.emg-c.is-changed::after')))
    expect(rule(MASTER_CSS, '.eqm-grid-table td[data-changed]::after')['border-width']).toBe('0 8px 8px 0')
    expect(rule(MASTER_CSS, '.eqm-grid-table td[data-changed]:not([data-sticky])')['position']).toBe('relative')
    expect(rule(CUR_CELLS_CSS, '.emg-c')['position']).toBe('relative')
  })

  it('고칠 수 있는 값 칸은 글 커서, 잠긴 칸은 not-allowed 다(지금 .emg-cb · .emg-c.is-locked .emg-cb)', () => {
    expect(rule(MASTER_CSS, '.eqm-grid-table tbody td:not([data-sticky]):not(.eqm-rm-cell)')['cursor']).toBe(rule(CUR_CELLS_CSS, '.emg-cb')['cursor'])
    // 잠긴 칸 규칙은 값 칸 글 커서 규칙과 같은 거름(:not 둘)에 data-locked 를 더해 그보다 앞선다.
    expect(rule(MASTER_CSS, '.eqm-grid-table tbody td[data-locked]:not([data-sticky]):not(.eqm-rm-cell)')['cursor']).toBe(rule(CUR_CELLS_CSS, '.emg-c.is-locked .emg-cb')['cursor'])
    expect(rule(CUR_CELLS_CSS, '.emg-c.is-locked .emg-cb')['cursor']).toBe('not-allowed')
  })

  it('st.data_editor 짝 작은 편집표(기존 보유대수 · 비가동 일정)는 glide 칸처럼 페이지 바탕이고, 잠긴 칸(표 전체 잠김)은 흐리지 않는다', () => {
    // 지금 두 표는 st.data_editor(_selectable_editor · 고칠 수 없는 등급은 locked_editor disabled=True — glide 는 표 전체가 잠기면
    // 칸을 흐리지 않는다: 열람 장면 기존 보유대수 칸 글 24,24,27).
    expect(CUR_WORKSPACE_PY).toMatch(/def _selectable_editor\(/)
    expect(CUR_WORKSPACE_PY).toMatch(/def locked_editor\([\s\S]*?disabled=True,/)
    expect(rule(MASTER_CSS, '.eqm-small-table .eq-grid-table td')['background']).toBe('var(--capa-surface-page)')
    expect(rule(MASTER_CSS, '.eqm-small-table .eq-grid-table td[data-locked]')['color']).toBe('var(--capa-text)')
    expect(rule(TABLES_CSS, '.eq-dt-scroll')['background']).toBe('var(--st-background-color, var(--capa-surface-page))')
    expect(rule(TABLES_CSS, '.eq-dt-table td[data-locked]')['color']).toBe('var(--capa-text)')
    // 바뀐 줄 칠은 페이지 바탕 규칙보다 앞선다(tr 이 하나 더).
    expect(rule(MASTER_CSS, '.eqm-small-table tr[data-changed] td')['background']).toBe('var(--st-yellow-background-color)')
  })

  it('설비명 고정 칸은 고르기 칸 폭 뒤에 서고(지금 .emg-c-name left) 표는 고정 칸 폭이다', () => {
    expect(px(rule(MASTER_CSS, ".eq-grid-table [data-sticky='name']")['left'])).toBe(px(rule(CUR_GRID_CSS, '.emg-c-name')['left']))
    expect(rule(MASTER_CSS, '.eqm-grid-table')['table-layout']).toBe('fixed')
  })
})

describe('설비 마스터 탭 틀 · 오른쪽 칸 — 지금 side_panel · grid.js drawDetail', () => {
  it('영역(st.container(border=True))은 테두리만이고 바탕은 페이지 바탕이다', () => {
    expect(CUR_SIDE_PY).toMatch(/st\.container\(key=spec\.frame_key, border=True\)/)
    expect(rule(base(MASTER_CSS), '.eqm-frame')['background']).toBe('transparent')
  })

  it('오른쪽 칸 높이 아래 끝은 지금 칸 높이 셈(max(360px, 100vh − 97 − 200) + 42 + 영역 안 여백 26)이고 고르기 줄 ↔ 본문 틈은 1rem', () => {
    expect(CUR_SIDE_PY).toMatch(/SIDE_BODY_MIN_PX: Final = 360\n/)
    expect(CUR_SIDE_PY).toMatch(/SIDE_BODY_RESERVE_PX: Final = 200\n/)
    expect(CUR_SIDE_PY).toMatch(/SIDE_TOP_FALLBACK_PX: Final = 97\n/)
    expect(CUR_SIDE_PY).toMatch(/SIDE_HEAD_PX: Final = 42\n/)
    expect(CUR_SIDE_PY).toMatch(/SIDE_FRAME_PAD_PX: Final = 13\n/)
    const right = rule(base(MASTER_CSS), '.eqm-right')
    expect(right['min-height']).toBe('calc(max(360px, calc(100vh - 297px)) + 42px + 26px)')
    expect(right['gap']).toBe('14px')
    expect(rule(base(MASTER_CSS), '.eqm-frame[data-folded] .eqm-right')['min-height']).toBe('0')
  })

  it('「고른 호기가 없습니다」 는 지금 .emg-side 카드(테두리 · 둥글기 8px · surface 바탕) 안에 선다', () => {
    const card = rule(CUR_GRID_CSS, '.emg-side')
    const mine = rule(base(MASTER_CSS), '.eqm-side-card')
    expect(px(mine['border-radius'])).toBe(px(card['border-radius']))
    expect(card['background']).toBe('var(--emg-surface)')
    expect(mine['background']).toBe('var(--capa-surface)')
    expect(mine['border']).toMatch(/solid var\(--capa-border\)/)
  })
})

describe('설비 마스터 줄 · 칸 칠 — 지금 cells.css · grid.css', () => {
  const NOT_OWN = ':not([data-changed]):not([data-error]):not([data-locked])'
  const token = (value: string | undefined) =>
    (value ?? '')
      .replace('--emg-subtle', '--capa-surface-subtle')
      .replace('--emg-selected-fill', '--capa-grid-selected-fill')
      .replace('--emg-new-fill', '--capa-grid-new-fill')
      .replace('--emg-lock-fill', '--capa-grid-lock-fill')
      .replace('--emg-error-fill', '--capa-grid-error-fill')
      .replace('--emg-error-line', '--capa-grid-error-line')
      .replace('--emg-warn-line', '--capa-grid-warn-line')
      .replace('--emg-muted', '--capa-text-muted')

  it('마우스 올림 · 고른 줄 · 새 호기 줄 · 지운 줄 바탕은 지금 줄 바탕이고, 제 칠이 있는 칸(바뀜 · 오류 · 잠김)은 덮지 않는다', () => {
    expect(rule(MASTER_CSS, `.eq-grid-table.eqm-grid-table tbody tr:hover td${NOT_OWN}`)['background']).toBe(token(rule(CUR_CELLS_CSS, '.emg-row:hover')['background']))
    expect(rule(MASTER_CSS, `.eq-grid-table.eqm-grid-table tbody tr[data-selected] td${NOT_OWN}`)['background']).toBe(token(rule(CUR_GRID_CSS, '.emg-row.is-selected')['background']))
    expect(rule(MASTER_CSS, `.eq-grid-table.eqm-grid-table tbody tr[data-tag='new'] td${NOT_OWN}`)['background']).toBe(token(rule(CUR_GRID_CSS, '.emg-row.is-new')['background']))
    expect(rule(MASTER_CSS, `.eq-grid-table.eqm-grid-table tbody tr[data-tag='deleted'] td${NOT_OWN}`)['background']).toBe(token(rule(CUR_GRID_CSS, '.emg-row.is-deleted')['background']))
    expect(rule(MASTER_CSS, ".eq-grid-table.eqm-grid-table tr[data-tag='deleted'] td")['color']).toBe(token(rule(CUR_GRID_CSS, '.emg-row.is-deleted')['color']))
    expect(rule(MASTER_CSS, ".eq-grid-table.eqm-grid-table tr[data-tag='deleted'] .eqm-name-text")['text-decoration']).toBe(rule(CUR_GRID_CSS, '.emg-row.is-deleted .emg-name-text')['text-decoration'])
    // 지금 grid.css 차례(고른 줄 → 새 호기 → 지운 줄 — 같은 무게라 뒤가 앞섬)와 같은 차례.
    const order = ['tr:hover', 'tr[data-selected]', "tr[data-tag='new']", "tr[data-tag='deleted']"].map((head) => MASTER_CSS.indexOf(`.eq-grid-table.eqm-grid-table tbody ${head} td${NOT_OWN}`))
    expect(order.every((at, index) => at > 0 && (index === 0 || at > (order[index - 1] ?? 0)))).toBe(true)
    expect(CUR_GRID_CSS.indexOf('.emg-row.is-selected')).toBeLessThan(CUR_GRID_CSS.indexOf('.emg-row.is-new'))
  })

  it('오류 칸은 오류 칠 + 안쪽 1.5px 오류 선, 확인 칸은 글 물결 밑줄(3px 띄움)이다', () => {
    const error = rule(CUR_CELLS_CSS, '.emg-c.is-error')
    expect(rule(MASTER_CSS, '.eq-grid-table.eqm-grid-table td[data-error]')).toEqual({ background: token(error['background']), 'box-shadow': token(error['box-shadow']) })
    const warn = rule(CUR_CELLS_CSS, '.emg-c.is-warn .emg-cb')
    const mine = rule(MASTER_CSS, '.eq-grid-table.eqm-grid-table td[data-warn]')
    expect(mine['text-decoration']).toBe(token(warn['text-decoration']))
    expect(mine['text-underline-offset']).toBe(warn['text-underline-offset'])
    expect(mine['box-shadow']).toBe('none')
  })

  it('칸 커서 테두리는 키보드 초점일 때만(지금 .emg :focus-visible)', () => {
    expect(rule(CUR_CELLS_CSS, '.emg :focus-visible')['outline']).toBe('2px solid var(--emg-accent)')
    expect(rule(MASTER_CSS, ".eq-grid-table.eqm-grid-table td[aria-selected='true']")['outline']).toBe('none')
    expect(rule(MASTER_CSS, ".eq-grid:focus-visible .eqm-grid-table td[aria-selected='true']")['outline']).toBe('2px solid var(--capa-accent)')
  })
})

describe('설비 마스터 표 상자 — 지금 grid.js .emg-grid · .emg-bar · .emg-foot', () => {
  it('표 위 줄 · 표 · 표 아래 줄이 테두리 상자 하나 안에 서고(표 자체 테두리 없음) 안 여백 · 선 · 글꼴이 지금 값이다', () => {
    const box = rule(base(MASTER_CSS), '.eqm-gridbox')
    expect(px(box['border-radius'])).toBe(px(rule(CUR_GRID_CSS, '.emg-grid')['border-radius']))
    expect(box['background']).toBe('var(--capa-surface)')
    expect(rule(base(MASTER_CSS), '.eqm-gridbox > .eq-grid')['border']).toBe('0')
    expect(rule(base(MASTER_CSS), '.eqm-bar')['padding']).toBe(rule(CUR_GRID_CSS, '.emg-bar')['padding'])
    expect(rule(base(MASTER_CSS), '.eqm-bar')['gap']).toBe(rule(CUR_GRID_CSS, '.emg-bar')['gap'])
    expect(rule(base(MASTER_CSS), '.eqm-bar')['justify-content']).toBeUndefined()
    const foot = rule(CUR_CELLS_CSS, '.emg-foot')
    const mine = rule(base(MASTER_CSS), '.eqm-foot')
    for (const name of ['padding', 'gap', 'justify-content', 'font-size']) expect([name, mine[name]]).toEqual([name, foot[name]])
    expect(box['font-size']).toBe(rule(CUR_CELLS_CSS, '.emg')['font-size'])
    expect(box['line-height']).toBe(rule(CUR_CELLS_CSS, '.emg')['line-height'])
  })

  it('표 아래 줄 — 「⌨ 키보드 조작」 풍선 글은 지금 KEYS_HELP, 범례는 고친 칸 · 오류 · 잠긴 칸 견본(12px)', () => {
    expect(CUR_GRID_JS).toContain(`const KEYS_HELP = '${MT.keysHelp}'`)
    expect(CUR_GRID_JS).toContain(`el('span', 'emg-muted emg-keys', '${MT.keys}')`)
    const swatch = rule(CUR_CELLS_CSS, '.emg-swatch')
    const mine = rule(base(MASTER_CSS), '.eqm-swatch')
    for (const name of ['width', 'height', 'border-radius', 'margin-right', 'vertical-align']) expect([name, mine[name]]).toEqual([name, swatch[name]])
  })

  it('왼쪽 칸 안 여백은 영역 안 여백(13px), 불러오기 줄 ↔ 표 상자 틈은 1rem(14px)', () => {
    expect(CUR_SIDE_PY).toMatch(/SIDE_FRAME_PAD_PX: Final = 13\n/)
    expect(rule(base(MASTER_CSS), '.eqm-left')['padding']).toBe('13px')
    expect(rule(base(MASTER_CSS), '.eqm-left')['gap']).toBe('14px')
    expect(rule(base(MASTER_CSS), '.eqm-band')['top']).toBe('13px')
  })
})

describe('고른 줄 띠 — 지금 grid.css .emg-sel', () => {
  it('바탕 · 선 · 둥글기 · 안 여백 · 최소 높이 · 틈과 수 글 · 단추 꼴이 지금 값이다', () => {
    const cur = rule(CUR_GRID_CSS, '.emg-sel')
    const mine = rule(base(MASTER_CSS), '.eqm-band')
    expect(cur['background']).toBe('var(--emg-selected-fill)')
    expect(mine['background']).toBe('var(--capa-grid-selected-fill)')
    expect(cur['border']).toBe('2px solid var(--emg-accent)')
    expect(mine['border']).toBe('2px solid var(--capa-accent)')
    for (const name of ['border-radius', 'padding', 'min-height', 'gap']) expect([name, mine[name]]).toEqual([name, cur[name]])
    const count = rule(CUR_GRID_CSS, '.emg-sel-count')
    expect(rule(base(MASTER_CSS), '.eqm-band-count')['font-weight']).toBe(count['font-weight'])
    const button = rule(CUR_GRID_CSS, '.emg-sel > .emg-btn')
    const mineButton = rule(base(MASTER_CSS), '.eqm-band .capa-button')
    for (const name of ['height', 'padding', 'font-size']) expect([name, mineButton[name]]).toEqual([name, button[name]])
    expect(rule(CUR_GRID_CSS, '.emg-btn.is-danger')['border-color']).toBe('var(--emg-error-line)')
    expect(rule(base(MASTER_CSS), '.eqm-band .capa-button[data-danger]')['border-color']).toBe('var(--capa-grid-error-line)')
  })
})
