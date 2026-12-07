// Purpose: 편집 표 · 설비 마스터 칸 꼴을 지금 그리드 CSS(eg_core.css · grid_shared cells.css)와 맞댄다 — 바뀐 칸(칠 + 왼쪽 위 세모)과 분류 칸 · 잠긴 칸 바탕(잠긴 칸 한 토큰)이 같은 선언이다(결정 9).
// 지금 그리드의 --eg-* · --emg-* 칠 이름은 서버 팔레트(edit_grid.palette · grid_shared)가 같은 파이썬 토큰으로 채우므로 --capa-grid-* 로 옮겨 견준다.
import { describe, expect, it } from 'vitest'
import { TOKENS } from '../../tokens/gen/tokens.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repoRoot = here.slice(0, here.lastIndexOf('/frontend/src/grid/view/'))
const NEW_CSS = fs.readFileSync(`${repoRoot}/frontend/src/grid/view/grid.css`, 'utf8')
const CUR_CSS = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/edit_grid_assets/eg_core.css`, 'utf8')
const CUR_CORE_JS = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/edit_grid_assets/eg_core.js`, 'utf8')
const CUR_GRID_PY = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/edit_grid.py`, 'utf8')
const EDIT_GRID_TSX = fs.readFileSync(`${repoRoot}/frontend/src/grid/view/EditGrid.tsx`, 'utf8')
const PREFERENCE_TSX = fs.readFileSync(`${repoRoot}/frontend/src/screens/available_equipment_status/Preference.tsx`, 'utf8')
const MONTHLY_TSX = fs.readFileSync(`${repoRoot}/frontend/src/screens/home_settings/MonthlyTabs.tsx`, 'utf8')
const CUR_MANUAL_PY = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/manual_downtime_tab.py`, 'utf8')
const CUR_HOME_PREF_PY = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/home_preference.py`, 'utf8')
const CUR_TOOLBAR_CSS = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/edit_grid_assets/eg_toolbar.css`, 'utf8')
const CUR_SELECT_CSS = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/edit_grid_assets/eg_select.css`, 'utf8')
const EQ = `${repoRoot}/frontend/src/screens/available_equipment_status`
const MASTER_CSS = fs.readFileSync(`${EQ}/master.css`, 'utf8')
const EQUIPMENT_CSS = fs.readFileSync(`${EQ}/equipment.css`, 'utf8')
const CUR_CELLS_CSS = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/grid_shared_assets/cells.css`, 'utf8')

// 지금 그리드 팔레트 이름 → 토큰 생성물 이름(edit_grid.palette 의 changed-fill · changed-mark · lock-fill).
const PALETTE: Readonly<Record<string, string>> = {
  '--eg-changed-fill': '--capa-grid-changed-fill',
  '--eg-changed-mark': '--capa-grid-changed-mark',
  '--eg-lock-fill': '--capa-grid-lock-fill',
  '--emg-lock-fill': '--capa-grid-lock-fill',
  '--eg-muted': '--capa-text-muted',
  '--eg-border': '--capa-border',
  '--eg-border-strong': '--capa-border-strong',
  // edit_grid.palette: header = HEADER_BACKGROUND, surface = SURFACE_PAGE(그리드 둘레 · 칸 · 입력 칸 · 서랍 · 전체 화면 판).
  '--eg-header': '--capa-header-background',
  '--eg-surface': '--capa-surface-page',
}

/** 선택자 하나가 든 규칙들의 선언(뒤 규칙이 앞을 덮음). 주석은 걷는다. */
function rule(css: string, selector: string): Record<string, string> {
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

function asNew(decls: Record<string, string>): Record<string, string> {
  return Object.fromEntries(
    Object.entries(decls).map(([name, value]) => [name, value.replace(/--em?g-[\w-]+/g, (token) => PALETTE[token] ?? token)]),
  )
}

describe('편집 표 칸 꼴 — 지금 그리드와 같음', () => {
  it('바뀐 칸은 칠 + 왼쪽 위 6px 세모(지금 .eg-c.is-changed · ::before)이고 왼쪽 막대(그림자)는 없다', () => {
    const fill = rule(NEW_CSS, '.cg-cell.is-dirty')
    expect(fill).toEqual(asNew(rule(CUR_CSS, '.eg-c.is-changed')))
    expect(fill['box-shadow']).toBeUndefined()
    const mark = rule(NEW_CSS, '.cg-cell.is-dirty::before')
    expect(mark).toEqual(asNew(rule(CUR_CSS, '.eg-c.is-changed::before')))
    expect(mark['border-color']).toBe('var(--capa-grid-changed-mark) transparent transparent transparent')
    // 세모가 칸 모서리에 서도록 고정 칸이 아닌 바뀐 칸은 제 자리를 잡는다(지금 .eg-c 는 늘 relative).
    expect(rule(NEW_CSS, '.cg-cell.is-dirty:not(.cg-frozen)')['position']).toBe('relative')
    expect(rule(CUR_CSS, '.eg-c')['position']).toBe('relative')
  })

  it('머리 줄 · 머리 칸 바탕은 표 머리 토큰이고(지금 .eg-head · .eg-hc — HEADER_BACKGROUND) 분류 칸 머리도 같은 바탕이다', () => {
    expect(rule(NEW_CSS, '.cg-head')['background']).toBe(asNew(rule(CUR_CSS, '.eg-head'))['background'])
    expect(rule(NEW_CSS, '.cg-head-cell')['background']).toBe(asNew(rule(CUR_CSS, '.eg-hc'))['background'])
    expect(rule(NEW_CSS, '.cg-head-cell')['background']).toBe('var(--capa-header-background)')
    // 분류 칸 머리(.cg-head-cell.cg-key)를 덮는 바탕이 없다 — .cg-key 는 맞춤만.
    expect(rule(NEW_CSS, '.cg-key')['background']).toBeUndefined()
  })

  it('머리 줄 — 범용 편집 그리드(막대)는 본문 줄 높이 30 을 따르고(views-02 머리 = 줄 — 지금 eg_core.js headH 32 와 일부러 다름), glide 꼴 표는 32 · 머리 칸 줄 높이도 같으며, 머리 아래 선은 진한 선 하나다', () => {
    expect(CUR_CORE_JS).toMatch(/headH: 32,/)
    expect(CUR_CORE_JS).toMatch(/S\.headH = Number\(data\.headHeight\) \|\| 32/)
    expect(CUR_GRID_PY).not.toMatch(/head_?[hH]eight/)
    // views-02 가 바꿈 — 머리 높이를 둘로 가른다: 막대가 선 범용 그리드 = 줄 높이(ROW_H 30), glide 꼴 표 = EDITOR_HEAD_H 32.
    expect(EDIT_GRID_TSX).toMatch(/export const EDITOR_HEAD_H = 32\n/)
    expect(EDIT_GRID_TSX).toMatch(/const headH = !glideLook && props\.toolbar \? rowH : EDITOR_HEAD_H/)
    // 이음매 S3 — 줄 높이는 views-01 단계 이름(보통)을 읽는다(값은 지금 MONTH_GRID_ROW_HEIGHT_PX 30 과 같음 — rowSteps.test).
    expect(EDIT_GRID_TSX).toMatch(/const ROW_H = TOKENS\.rowSteps\.regular/)
    expect(TOKENS.rowSteps.regular).toBe(30)
    expect(rule(NEW_CSS, '.cg-cell')['line-height']).toBe('var(--capa-row-step-regular)')
    expect(rule(CUR_CSS, '.eg-head')['height']).toBe('var(--eg-head-h, 32px)')
    expect(rule(NEW_CSS, '.cg-head-cell')['line-height']).toBe('var(--cg-head-h, 32px)')
    expect(rule(CUR_CSS, '.eg-hc')['line-height']).toBe('var(--eg-head-h, 32px)')
    expect(rule(NEW_CSS, '.cg-head-cell')['border-bottom']).toBe('var(--capa-grid-line-width) solid var(--capa-border-strong)')
    expect(asNew(rule(CUR_CSS, '.eg-hc'))['border-bottom']).toBe('1px solid var(--capa-border-strong)')
    expect(rule(NEW_CSS, '.cg-head')['border-bottom']).toBeUndefined()
    expect(rule(CUR_CSS, '.eg-head')['border-bottom']).toBeUndefined()
  })

  it('값 칸 머리 글은 가운데이고(지금 .eg-hc[data-kind="value"]) 본문 값 칸은 오른쪽이다', () => {
    expect(rule(NEW_CSS, '.cg-head-cell.cg-num')['text-align']).toBe(rule(CUR_CSS, '.eg-hc[data-kind="value"]')['text-align'])
    expect(rule(NEW_CSS, '.cg-head-cell.cg-num')['text-align']).toBe('center')
    expect(rule(NEW_CSS, '.cg-num')['text-align']).toBe(rule(CUR_CSS, '.eg-c.is-num')['text-align'])
  })

  it('표 둘레 · 칸 · 입력 칸 · 적용 전 서랍 · 전체 화면 판 바탕은 페이지 바탕(지금 --eg-surface = SURFACE_PAGE)이다', () => {
    expect(CUR_GRID_PY).toMatch(/"surface": tokens\.SURFACE_PAGE,/)
    const pairs: [string, string, string][] = [
      ['.cg-scroll', CUR_CSS, '.eg-scroll'],
      ['.cg-cell', CUR_CSS, '.eg-c'],
      ['.cg-input', CUR_CSS, '.eg-ed'],
      ['.cg-drawer', CUR_TOOLBAR_CSS, '.eg-drawer'],
      ['.cg-dialog[open]', CUR_TOOLBAR_CSS, '.eg-dialog'],
    ]
    for (const [mine, css, theirs] of pairs) {
      expect([mine, rule(NEW_CSS, mine)['background']]).toEqual([mine, asNew(rule(css, theirs))['background']])
      expect([mine, rule(NEW_CSS, mine)['background']]).toEqual([mine, 'var(--capa-surface-page)'])
    }
  })

  it('스크롤 칸 모서리는 지금 .eg-scroll 처럼 6px 둥글다', () => {
    expect(rule(NEW_CSS, '.cg-scroll')['border-radius']).toBe(rule(CUR_CSS, '.eg-scroll')['border-radius'])
  })

  it('st.data_editor 짝 표(Preference · HOME 설정 월별 표)는 glide 칸처럼 분류 칸 기본 바탕이 페이지 바탕이다(칸만 잠긴 갈래 60% 흐림은 grid-30 이 걷음 — 칠은 lockLook.test)', () => {
    // Preference 는 분류 칸만 disabled(표 전체가 잠기면 disabled=True) — glide 는 칸만 잠긴 갈래에서 그 칸을 「faded」(글 60%)로,
    // 표 전체가 잠긴 갈래는 흐리지 않고 그리며, 칸 바탕은 늘 페이지 바탕이다. HOME 설정 월별 표 「구분」 칸은 같은 disabled 목록인데도
    // 지금 화면에서 흐리지 않는다(10차 잰 값 24,24,33 — w10-grid-local small_pair) — 잰 값대로 흐리지 않는 꼴(whole)로 그린다.
    expect(CUR_MANUAL_PY).toMatch(/disabled=True if locked else \[MANUAL_PROCESS_COLUMN\]/)
    expect(CUR_HOME_PREF_PY.match(/disabled=True if read_only else \[DIMENSION_COLUMN\]/g)?.length).toBe(2)
    expect(PREFERENCE_TSX).toMatch(/<EditGrid [^>]*editorLook=\{locked \? 'whole' : 'partial'\}/)
    expect(MONTHLY_TSX.match(/<EditGrid [^>]*editorLook="whole"/g)?.length).toBe(2)
    expect(rule(NEW_CSS, '.cg-root.is-editor-look .cg-cell.cg-key')['background-color']).toBe('var(--capa-surface-page)')
    // 줄임꼴(background)을 쓰지 않는다 — 특이성이 높아 고른 칸 칠(.cg-cell.is-sel background-image)을 지운다.
    expect(rule(NEW_CSS, '.cg-root.is-editor-look .cg-cell.cg-key')['background']).toBeUndefined()
    expect(rule(NEW_CSS, '.cg-cell.is-sel')['background-image']).toMatch(/^linear-gradient/)
    // grid-30 lock-cell-look (가)가 뒤집음 — 칸만 잠긴 갈래 분류 칸의 60% 흐림을 걷고 보통 글(칠은 잠긴 칸 토큰 — lockLook.test).
    expect(rule(NEW_CSS, '.cg-root.is-editor-partial .cg-cell.cg-key')['color']).toBeUndefined()
    expect(rule(NEW_CSS, '.cg-root.is-editor-look .cg-cell.cg-key')['color']).toBeUndefined()
  })

  it('범용 편집 표 고른 칸 머리는 칠 없이 아래 2px 밑줄이고(지금 .eg-hc.is-sel-col), 범위 둘레 선 · 변 표지도 지금 .eg-c.in-rng::after · .sel-* 와 같다', () => {
    const accent = (value: string | undefined) => (value ?? '').replace('var(--eg-accent)', 'var(--capa-accent)')
    expect(rule(NEW_CSS, '.cg-root:not(.is-editor-look) .cg-head-cell.is-sel')['box-shadow']).toBe(accent(rule(CUR_SELECT_CSS, '.eg-hc.is-sel-col')['box-shadow']))
    expect(rule(NEW_CSS, '.cg-root:not(.is-editor-look) .cg-head-cell.is-sel')['background-image']).toBeUndefined()
    const after = rule(NEW_CSS, '.cg-cell.in-rng::after')
    const curAfter = rule(CUR_SELECT_CSS, '.eg-c.in-rng::after')
    expect(accent(after.border)).toBe(accent(curAfter.border))
    expect(after.inset).toBe(curAfter.inset)
    for (const side of ['t', 'b', 'l', 'r']) {
      const name = { t: 'top', b: 'bottom', l: 'left', r: 'right' }[side] ?? ''
      expect(rule(NEW_CSS, `.cg-cell.sel-${side}::after`)[`border-${name}-width`]).toBe(rule(CUR_SELECT_CSS, `.eg-c.sel-${side}::after`)[`border-${name}-width`])
    }
    // 고른 칸 칠은 st.data_editor 짝 표 머리에만(지금 glide) — 범용 표 머리 칠 규칙은 없다.
    expect(rule(NEW_CSS, '.cg-head-cell.is-sel')['background-image']).toBeUndefined()
    expect(rule(NEW_CSS, '.cg-root.is-editor-look .cg-head-cell.is-sel')['background-image']).toMatch(/^linear-gradient/)
  })

  it('분류 칸(본문) 바탕은 앱 전체 잠긴 칸 한 토큰이다(지금 .eg-c.is-key — GRID_LOCK_FILL)', () => {
    const key = rule(NEW_CSS, '.cg-cell.cg-key')
    expect(key).toEqual(asNew(rule(CUR_CSS, '.eg-c.is-key')))
    expect(key['background']).toBe('var(--capa-grid-lock-fill)')
  })

  it('설비 마스터 잠긴 칸 바탕은 같은 한 토큰이고(지금 .emg-c.is-locked), 기존 보유대수 작은 편집표 잠근 칸은 칠이 없다(지금 st.data_editor)', () => {
    expect(rule(MASTER_CSS, '.eqm-grid-table td[data-locked]')['background']).toBe(asNew(rule(CUR_CELLS_CSS, '.emg-c.is-locked'))['background'])
    expect(rule(MASTER_CSS, '.eqm-grid-table td[data-locked]')['background']).toBe('var(--capa-grid-lock-fill)')
    expect(rule(EQUIPMENT_CSS, '.eq-grid-table td[data-locked]')['background']).toBeUndefined()
    expect(rule(EQUIPMENT_CSS, '.eq-grid-table td[data-locked]')['color']).toBe('var(--capa-text-muted)')
  })

  it('빈 표 상자는 지금 .eg-empty 선언을 모두 같은 값으로 갖고(점선 · 흐린 글자 · 가운데), 글 크기는 지금 그리드 바탕(13px · 1.45)이다', () => {
    const empty = rule(NEW_CSS, '.cg-empty')
    const cur = asNew(rule(CUR_CSS, '.eg-empty'))
    expect(Object.keys(cur).length).toBeGreaterThan(3)
    for (const [name, value] of Object.entries(cur)) expect([name, empty[name]]).toEqual([name, value])
    expect([empty['font-size'], empty['line-height']]).toEqual([rule(CUR_CSS, '.eg')['font-size'], rule(CUR_CSS, '.eg')['line-height']])
    // 적용 전 서랍이 열리면 표처럼 서랍 폭만큼 비킨다(지금 eg_toolbar.css .eg-frame.has-drawer .eg-empty).
    expect(rule(NEW_CSS, '.cg-frame.has-drawer .cg-empty')['margin-right']).toBe(rule(CUR_TOOLBAR_CSS, '.eg-frame.has-drawer .eg-empty')['margin-right'])
  })
})
