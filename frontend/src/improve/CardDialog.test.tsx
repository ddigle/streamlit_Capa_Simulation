// Purpose: 시험 — 보기 전용 카드 창(CardDialog): 공용 팝업(viewer) 머리 제목 · 카드 창 머리 줄 없음 · 쓰기 단추 없음 · 「개선 지도에서 열기」 가 받은 층 · 카드 · 범위 주소로 데려가고 닫음 · 닫기.
import { cleanup, fireEvent, render, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { CardDialog } from './CardDialog.tsx'
import { mapHref, readMapLink } from './link.ts'
import type { ImproveCard } from './types.ts'

const CATS = [{ id: 1, name: '분류 1', letter: '1', order: 1, retired: false, color: 'blue' }]
const PAGE = { title: 'Space 현황', href: 'space_status' }

const CARD: ImproveCard = {
  no: 12,
  rev: 1,
  floor: 'C1-1F',
  floor_label: 'C1 1F',
  x: 10,
  y: 5,
  canvas: { w: 60, h: 40 },
  around: { zones: [], bays: [], units: ['DEMO-EQP-01'], columns: [] },
  around_day: '2026-12-10',
  place: 'DEMO-EQP-01 곁',
  title: '합성 카드 12',
  text: '합성 글',
  cat: 1,
  before: '2026-12-01',
  after: null,
  state: 'doing',
  photos: { before: [], after: [] },
  removed: [],
  author: 'DEMO 사용자 A',
  mine: false,
  at: '2026-12-01T00:00:00Z',
  hidden: null,
  can: { edit: true, hide: true, restore: false, purge: false, photo: true, restore_photo: false },
}

beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL) => {
      const path = String(input).replace(/^\/api\/v1/, '').split('?')[0] ?? ''
      const body = path === '/improve/cards/12' ? { data: { card: CARD, ver: 3 }, alerts: [], versions: {} } : { error: 'gone', message: '없는 카드입니다' }
      return Promise.resolve(new Response(JSON.stringify(body), { status: path === '/improve/cards/12' ? 200 : 404, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } }))
    }),
  )
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const LINK = { floor: 'C1-1F', card: 12, range: { start: '2026-11-10', end: '2026-12-10' }, cats: [] }

function mount() {
  const onClose = vi.fn<() => void>()
  const open = vi.fn<(href: string) => void>()
  const view = render(<CardDialog no={12} onClose={onClose} mapLink={LINK} title="합성 카드 12" categories={CATS} today="2026-12-18" page={PAGE} open={open} />)
  return { view, onClose, open }
}

describe('보기 전용 카드 창', () => {
  it('공용 팝업 머리에 제목이 서고 카드 창 머리 줄 · 쓰기 단추는 없다', async () => {
    const { view } = mount()
    const dialog = view.getByTestId('improve-card-dialog')
    expect(dialog.tagName).toBe('DIALOG')
    expect(within(dialog).getByRole('heading', { name: '합성 카드 12' })).toBeTruthy()
    await within(dialog).findByRole('button', { name: '개선 지도에서 열기' })
    expect(view.queryByTestId('improve-card-head')).toBeNull()
    for (const name of ['고치기', '숨기기', '＋ 전 사진']) expect(within(dialog).queryByRole('button', { name })).toBeNull()
  })

  it('「개선 지도에서 열기」 는 받은 층 · 카드 · 범위 주소로 데려가고 창을 닫는다', async () => {
    const { view, open, onClose } = mount()
    fireEvent.click(await view.findByRole('button', { name: '개선 지도에서 열기' }))
    expect(open).toHaveBeenCalledWith(mapHref(LINK))
    expect(onClose).toHaveBeenCalledTimes(1)
    const href = open.mock.calls[0]?.[0] ?? ''
    expect(readMapLink(href.slice(href.indexOf('?')))).toEqual(LINK)
  })

  it('팝업 닫기는 onClose', async () => {
    const { view, onClose } = mount()
    await waitFor(() => expect(view.getByTestId('improve-card-dialog')).toBeTruthy())
    fireEvent.click(within(view.getByTestId('improve-card-dialog')).getByRole('button', { name: '닫기' }))
    expect(onClose).toHaveBeenCalledTimes(1)
  })
})
