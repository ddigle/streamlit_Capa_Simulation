// Purpose: 생산 계획 PKG PLAN · 수율 — 조회기간을 바꿔 편집 표를 다시 여는 동안 앞 표를 흐림 표지로 남기고(지금 앱 낡음), 다 받으면 걷는다. 처음 열기는 흐리지 않는다.
import { act, fireEvent, render } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { GridReply, ScreenTexts, WsSummary } from './api.ts'

const opened = vi.hoisted(() => ({ calls: [] as { period: unknown; resolve: (reply: GridReply) => void }[] }))

vi.mock('./api.ts', async (load) => ({
  ...(await load<typeof import('./api.ts')>()),
  openGrid: (_ws: string, _table: string, period: unknown) =>
    new Promise<GridReply>((resolve) => {
      opened.calls.push({ period, resolve })
    }),
}))
vi.mock('../../grid/view/EditGrid.tsx', () => ({ EditGrid: () => <div data-testid="edit-grid" /> }))

const { GridTab } = await import('./GridTab.tsx')

const WS: WsSummary = {
  ws: 'w1',
  epoch: 1,
  content_token: 't',
  revision_id: 'r1',
  revision_no: 3,
  scenario_id: 's1',
  scenario_name: '데모',
  unsaved: false,
  staged: false,
  virtual_products: 0,
  pending: [],
  pending_cells: {},
}

const TEXTS = {
  title: '생산 계획',
  tabs: [
    ['', '환산'],
    ['', 'PKG PLAN'],
    ['', '수율'],
  ],
  apply: { label: '적용' },
  applyHelp: { RQ_PKG_PLAN: '', RQ_YLD: '' },
  paste: { label: '붙여넣기' },
  more: { help: '', icon: 'more_horiz' },
  virtual: { label: '가상 제품' },
  discard: { label: '취소' },
  discardHelp: { RQ_PKG_PLAN: '', RQ_YLD: '' },
  errors: '{n}',
  counting: '세는 중',
} as unknown as ScreenTexts

function reply(draft: string): GridReply {
  return {
    ws: WS,
    grid: {
      table: 'RQ_PKG_PLAN',
      draft_id: draft,
      rev: 0,
      gen: 'g1',
      applied: 0,
      draft: { cells: [], bad: [] },
      counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 },
      period: [202611, 202710],
      revision_id: 'r1',
      shell: {
        table: 'RQ_PKG_PLAN',
        title: 'PKG PLAN',
        keyCols: [{ name: '제품' }],
        valueCols: ['202611'],
        fmt: { kind: 'sig', digits: 6 },
        rows: 1,
        keys: ['A'],
        keyText: [['A']],
        values: [[1]],
      },
    },
  } as unknown as GridReply
}

describe('생산 계획 편집 표 다시 열기', () => {
  it('처음 열기는 흐리지 않고, 조회기간을 바꿔 다시 여는 동안만 앞 표에 흐림 표지가 선다', async () => {
    opened.calls.length = 0
    const props = { table: 'RQ_PKG_PLAN' as const, ws: WS, texts: TEXTS, visible: true, onWs: () => {}, onCells: () => {} }
    const view = render(<GridTab {...props} period={[202611, 202710]} />)
    const root = () => view.container.querySelector('[data-key=pkg_plan_scope]')
    expect(root()?.getAttribute('data-stale')).toBeNull()
    await act(async () => opened.calls[0]?.resolve(reply('d1')))
    expect(view.queryByTestId('edit-grid')).not.toBeNull()
    expect(root()?.getAttribute('data-stale')).toBeNull()

    view.rerender(<GridTab {...props} period={[202612, 202711]} />)
    expect(opened.calls).toHaveLength(2)
    // 다시 여는 동안: 앞 표는 그대로 서고(높이 지킴) 흐림 표지가 선다.
    expect(view.queryByTestId('edit-grid')).not.toBeNull()
    expect(root()?.getAttribute('data-stale')).toBe('true')
    await act(async () => opened.calls[1]?.resolve(reply('d2')))
    expect(root()?.getAttribute('data-stale')).toBeNull()
  })

  it('다시 여는 중에 탭을 옮겼다 돌아오면 다시 열어 흐림을 걷는다(버린 답 때문에 흐린 채 남지 않음)', async () => {
    opened.calls.length = 0
    const props = { table: 'RQ_PKG_PLAN' as const, ws: WS, texts: TEXTS, onWs: () => {}, onCells: () => {} }
    const view = render(<GridTab {...props} visible period={[202611, 202710]} />)
    const root = () => view.container.querySelector('[data-key=pkg_plan_scope]')
    await act(async () => opened.calls[0]?.resolve(reply('d1')))
    view.rerender(<GridTab {...props} visible period={[202612, 202711]} />)
    expect(root()?.getAttribute('data-stale')).toBe('true')
    // 답이 오기 전에 탭이 숨었다 — 그 답은 버린다.
    view.rerender(<GridTab {...props} visible={false} period={[202612, 202711]} />)
    await act(async () => opened.calls[1]?.resolve(reply('d2')))
    view.rerender(<GridTab {...props} visible period={[202612, 202711]} />)
    expect(opened.calls).toHaveLength(3)
    await act(async () => opened.calls[2]?.resolve(reply('d2')))
    expect(root()?.getAttribute('data-stale')).toBeNull()
  })
  it('PKG PLAN 「···」 은 지금 st.popover 꼴 — 아이콘 뒤 펼침 세모(열면 expand_less)가 붙고, 풍선은 title 이 아닌 공용 풍선', async () => {
    opened.calls.length = 0
    const texts = { ...TEXTS, more: { help: 'PKG PLAN 보조 작업', icon: 'more_horiz' } }
    const view = render(<GridTab table="RQ_PKG_PLAN" ws={WS} texts={texts} visible onWs={() => {}} onCells={() => {}} period={[202611, 202710]} />)
    await act(async () => opened.calls[0]?.resolve(reply('d1')))
    const more = view.container.querySelector('[data-key=pkg_plan_more]') as HTMLButtonElement
    expect(more.getAttribute('title')).toBeNull()
    expect(more.className).toContain('capa-popover-toggle')
    const icons = () => [...more.querySelectorAll('.capa-icon')].map((icon) => icon.textContent)
    expect(icons()).toEqual(['more_horiz', 'expand_more'])
    fireEvent.click(more)
    expect(icons()).toEqual(['more_horiz', 'expand_less'])
  })
})
