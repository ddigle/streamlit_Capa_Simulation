// Purpose: 시험 — 우리 풍선(role=tooltip)과 브라우저 title 풍선이 한 표지에 함께 뜨지 않는다(개편 shell-23 · R04 흡수 — 걸리면 그 title 을 걷음).
// 두 그물: (1) 화면 그림 — 공용 풍선 부품 · 표 부품 잠긴 단추 · 편집 표(값 칸 머리 풍선 · 도구 막대) · 읽기 표(칸 머리 풍선 · 막대)를 그려 요소마다 마우스를 올려 보고,
// 우리 풍선이 선 자리에서 브라우저가 띄울 title(자신 · 조상 가운데 가장 안쪽)이 있으면 걸린다(마크다운 풍선은 연 뒤에만 서므로 연 채로
// 본다). title 을 가진 요소가 우리 풍선을 가리켜도(aria-describedby) 걸린다. (2) 앱 소스 — <Tipped> · <GridTip> 안 title, 공용 풍선
// handlers 를 편 표지의 title. 「최신 rN」 처럼 우리 풍선이 없는 자리의 title 은 겹침이 아니다. 걸린 자리가 남의 갈래 파일이면 그
// 갈래가 걷는다 — 그동안은 아래 이름 붙인 목록(KNOWN)에 둔다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { createRef } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { LocalTransport } from '../grid/demo/localTransport.ts'
import { OpSender } from '../grid/history/sender.ts'
import { GridStore, type GridShell } from '../grid/model/store.ts'
import { EditGrid } from '../grid/view/EditGrid.tsx'
import { GridToolbar } from '../grid/view/GridToolbar.tsx'
import { GridTip } from '../screens/available_equipment_status/GridTip.tsx'
import type { TableBlock } from '../api/types.ts'
import { Button as ControlsButton, Help as ControlsHelp } from './controls.tsx'
import { DataTable } from './DataTable.tsx'
import { Help as StlHelp, Popover, StButton } from './stlike/stlike.tsx'
import { Help as TipHelp, Tipped } from './Tip.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as {
  readFileSync(path: string, encoding: 'utf8'): string
  readdirSync(path: string, options: { recursive: true }): string[]
}
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const SRC = here.slice(0, here.lastIndexOf('/ui/'))

let systemTime = Date.now()
beforeEach(() => {
  vi.useFakeTimers()
  systemTime += 3_600_000
  vi.setSystemTime(systemTime)
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
  window.localStorage.clear()
})

/** 그물에 걸렸으나 걷는 손이 남의 갈래 파일인 자리(지금 트리 통과 — 갈래 결과 open_points 로 넘김). */
// 편집 표 값 칸 머리 풍선 칸 안 경계 손잡이 title(grid/view/EditGrid.tsx cg-edge)은 걷었다(L17 X2 — aria-label 로 이름만 남김) — 지금 걸리는 자리 없음.
const KNOWN: readonly string[] = []

const label = (node: HTMLElement) => `${node.tagName.toLowerCase()}${[...node.classList].map((name) => `.${name}`).join('')} · ${node.title}`
const shownTips = () => [...document.querySelectorAll<HTMLElement>('[role="tooltip"]')].filter((node) => !node.hidden)

/** 겹친 표지 — 그린 칸의 요소마다 마우스를 올려(1.1초) 우리 풍선이 서면 그 자리 브라우저 title 을, 그리고 우리 풍선을 가리키는
 *  title 요소를 「태그.칸 · title」 로 모은다. */
function overlaps(root: HTMLElement = document.body): string[] {
  const found = new Set<string>()
  for (const node of root.querySelectorAll<HTMLElement>('[title][aria-describedby]')) {
    const ids = (node.getAttribute('aria-describedby') ?? '').split(/\s+/).filter(Boolean)
    if (node.title && ids.some((id) => document.getElementById(id)?.getAttribute('role') === 'tooltip')) found.add(label(node))
  }
  for (const node of [...root.querySelectorAll<HTMLElement>('*')]) {
    if (!node.isConnected || node.closest('[role="tooltip"]')) continue
    fireEvent.pointerEnter(node, { pointerType: 'mouse' })
    act(() => {
      vi.advanceTimersByTime(1100)
    })
    const titled = node.closest<HTMLElement>('[title]')
    if (shownTips().length && titled?.title) found.add(label(titled))
    fireEvent.pointerLeave(node, { pointerType: 'mouse' })
    act(() => {
      vi.advanceTimersByTime(1100)
    })
  }
  return [...found].filter((item) => !KNOWN.includes(item))
}

const TEXTS = { fit: '칸 폭 맞춤', fitHint: '모든 칸 폭을 글에 맞춥니다', sortHint: '눌러서 정렬', resizeHint: '끌어 칸 폭 바꾸기 · 두 번 눌러 맞춤' }

function shell(): GridShell {
  const valueCols = ['202701', '202702']
  return {
    table: 'RQ_DEMO',
    title: '데모',
    keyCols: [{ name: '공정' }],
    valueCols,
    fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
    rows: 2,
    keys: ['DEMO_P0', 'DEMO_P1'],
    keyText: [['DEMO_P0', 'DEMO_P1']],
    values: [
      [1, 2],
      [3, 4],
    ],
    texts: TEXTS,
  }
}

function toolbar() {
  const noop = () => undefined
  return (
    <GridToolbar
      texts={TEXTS}
      title="데모"
      query=""
      findCount=""
      undoOn={false}
      redoOn={false}
      cells={0}
      drawerOpen={false}
      full={false}
      findInput={createRef<HTMLInputElement>()}
      onQuery={noop}
      onFindKey={noop}
      onFindStep={noop}
      onHistory={noop}
      onFit={noop}
      onChanges={noop}
      onFull={noop}
    />
  )
}

describe('우리 풍선과 title 이 한 표지에 함께 뜨지 않는다 — 화면 그림', () => {
  it('공용 풍선 부품(ⓘ 마크다운 · 맨 글 · 잠긴 단추 까닭 · 팝오버 · 감싼 칸) · 표 부품 잠긴 단추 · 도구 막대는 겹치지 않는다', () => {
    render(
      <div>
        <ControlsHelp text="**굵게** 설명" label="첫째 도움말" />
        <StlHelp text="둘째" label="둘째 도움말" />
        <TipHelp text="맨 글" markdown={false} label="셋째 도움말" className="demo-help" />
        <StButton disabled help="아직 저장할 수 없습니다">
          저장
        </StButton>
        <ControlsButton label="내보내기" help="**잠김** — 까닭" />
        <Popover label="데이터" help="불러오기 · 내보내기">
          <p>안</p>
        </Popover>
        <Tipped text="DEMO 까닭" focusable>
          <button type="button" disabled>
            그룹
          </button>
        </Tipped>
        <GridTip reason="설비명을 치면 누를 수 있습니다">
          <button type="button" disabled>
            불러오기
          </button>
        </GridTip>
        {toolbar()}
      </div>,
    )
    // 도구 막대의 title(칸 폭 맞춤 등)은 우리 풍선이 없는 자리 — 지금 범용 그리드처럼 브라우저 title 이다.
    expect(document.querySelector('[aria-label="칸 폭 맞춤"]')?.getAttribute('title')).toBe('칸 폭 맞춤 — 모든 칸 폭을 글에 맞춥니다')
    expect(overlaps()).toEqual([])
  })

  it('편집 표 — 값 칸 머리 풍선이 선 칸은 title 을 걷고(풍선이 말함) 그 밖 머리 · 도구 막대만 title 이다', () => {
    const store = new GridStore(shell())
    const sender = new OpSender(store, new LocalTransport(store.shell), { rev: 0, gen: 'g1', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
    render(<EditGrid store={store} sender={sender} label="데모 표" height={200} toolbar valueHelp="값 칸 — DEMO 값입니다" widthHost="demo_overlap_grid" />)
    expect(document.querySelectorAll('[role="columnheader"][title]').length).toBeGreaterThan(0)
    expect(document.querySelectorAll('[role="columnheader"][aria-describedby]').length).toBeGreaterThan(0)
    expect(overlaps()).toEqual([])
  })

  it('읽기 표 — 칸 머리 풍선(help) · 막대 단추 풍선이 선 자리에 title 이 없다', () => {
    const table: TableBlock = {
      columns: [
        { name: '공정', label: '공정', kind: 'text', align: 'left', help: '**공정** — DEMO 뜻' },
        { name: '수', label: '수', kind: 'number', align: 'right' },
      ],
      rows: [
        [
          { value: 'DEMO_A', text: 'DEMO_A' },
          { value: 1, text: '1' },
        ],
      ],
      height: 'content',
    }
    render(<DataTable screen="demo" name="overlap" table={table} />)
    const head = document.querySelector<HTMLElement>('thead th[data-help]') as HTMLElement
    fireEvent.pointerEnter(head, { pointerType: 'mouse' })
    act(() => {
      vi.advanceTimersByTime(1100)
    })
    expect(shownTips()).toHaveLength(1)
    fireEvent.pointerLeave(head, { pointerType: 'mouse' })
    expect(overlaps()).toEqual([])
  })

  it('그물이 잡는다 — 도구 막대 「칸 폭 맞춤」 에 우리 풍선을 더하면(감싼 칸 · aria-describedby) 그 title 이 걸린다', () => {
    const fit = 'button.cg-tb-btn.cg-tb-glyph · 칸 폭 맞춤 — 모든 칸 폭을 글에 맞춥니다'
    render(<Tipped text="DEMO 막대 풍선">{toolbar()}</Tipped>)
    expect(overlaps()).toContain(fit)
    cleanup()
    render(
      <div>
        {toolbar()}
        <span role="tooltip" id="demo-fit-tip" hidden>
          모든 칸 폭을 글에 맞춥니다
        </span>
      </div>,
    )
    document.querySelector('[aria-label="칸 폭 맞춤"]')?.setAttribute('aria-describedby', 'demo-fit-tip')
    expect(overlaps()).toEqual([fit])
  })

  it('이름 붙인 목록은 비었다 — 머리 풍선이 있는 값 칸의 경계 손잡이는 title 없이 aria-label 만(L17 X2), 머리 풍선 없는 칸 손잡이는 title 그대로', () => {
    const store = new GridStore(shell())
    const sender = new OpSender(store, new LocalTransport(store.shell), { rev: 0, gen: 'g1', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
    render(<EditGrid store={store} sender={sender} label="데모 표" height={200} toolbar valueHelp="값 칸 — DEMO 값입니다" widthHost="demo_overlap_grid_known" />)
    const edge = document.querySelector<HTMLElement>('[role="columnheader"][aria-describedby] .cg-edge')
    expect(edge?.hasAttribute('title')).toBe(false)
    expect(edge?.getAttribute('aria-label')).toBe(TEXTS.resizeHint)
    fireEvent.pointerEnter(edge as HTMLElement, { pointerType: 'mouse' })
    act(() => {
      vi.advanceTimersByTime(1100)
    })
    expect(shownTips()).toHaveLength(1)
    fireEvent.pointerLeave(edge as HTMLElement, { pointerType: 'mouse' })
    act(() => {
      vi.advanceTimersByTime(1100)
    })
    expect(overlaps()).toEqual([])
    expect(KNOWN).toEqual([])
    // 분류 칸(머리 풍선 없음 — 「이름 · 눌러서 정렬」 title)의 손잡이는 title 그대로.
    const keyEdge = document.querySelector<HTMLElement>('[role="columnheader"]:not([aria-describedby]) .cg-edge')
    expect(keyEdge?.title).toBe(TEXTS.resizeHint)
    expect(label(keyEdge as HTMLElement)).toBe('span.cg-edge · 끌어 칸 폭 바꾸기 · 두 번 눌러 맞춤')
  })
})

// ---------------------------------------------------------------- 앱 소스 그물(모든 화면 — 그리지 못하는 화면까지)

/** 소스 한 파일에서 겹침 자리(줄 번호) — <Tipped>/<GridTip> 안의 title, 공용 풍선 handlers(….handlers)를 편 여는 태그의 title. */
function sourceOverlaps(text: string): number[] {
  const lines: number[] = []
  const lineOf = (at: number) => text.slice(0, at).split('\n').length
  for (const tag of ['Tipped', 'GridTip']) {
    for (const match of text.matchAll(new RegExp(`<${tag}\\b`, 'g'))) {
      const end = text.indexOf(`</${tag}>`, match.index)
      if (end < 0) continue
      const inner = text.slice(match.index, end)
      const at = inner.search(/\stitle=/)
      if (at >= 0) lines.push(lineOf(match.index + at))
    }
  }
  for (const match of text.matchAll(/<[A-Za-z][\w.]*\s[^<>]*?>/gs)) {
    const head = match[0]
    if (/\{\.\.\.[^}]*\b\w+\.handlers\b/.test(head) && /\stitle=/.test(head)) lines.push(lineOf(match.index))
  }
  return lines
}

describe('우리 풍선과 title 이 한 표지에 함께 뜨지 않는다 — 앱 소스', () => {
  it('frontend/src 의 화면 · 부품 소스에 겹친 자리가 없다', () => {
    const files = fs.readdirSync(SRC, { recursive: true }).filter((name) => name.endsWith('.tsx') && !name.endsWith('.test.tsx'))
    expect(files.length).toBeGreaterThan(100)
    const found = files.flatMap((name) => sourceOverlaps(fs.readFileSync(`${SRC}/${name}`, 'utf8')).map((line) => `${name.replace(/\\/g, '/')}:${line}`))
    expect(found).toEqual([])
  })

  it('그물이 잡는다 — GridToolbar.tsx 「칸 폭 맞춤」 단추에 공용 풍선 handlers 를 펴거나 <Tipped> 로 감싸면 그 자리가 걸린다', () => {
    const real = fs.readFileSync(`${SRC}/grid/view/GridToolbar.tsx`, 'utf8')
    expect(sourceOverlaps(real)).toEqual([])
    const fit = "aria-label={t('fit', '칸 폭 맞춤')}"
    expect(real).toContain(fit)
    expect(sourceOverlaps(real.replace(fit, `${fit}\n        {...fitTip.handlers}`))).toHaveLength(1)
    const start = real.lastIndexOf('<button', real.indexOf(fit))
    const end = real.indexOf('</button>', start) + '</button>'.length
    const wrapped = `${real.slice(0, start)}<Tipped text="DEMO">${real.slice(start, end)}</Tipped>${real.slice(end)}`
    expect(sourceOverlaps(wrapped)).toHaveLength(1)
  })
})
