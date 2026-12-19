// Purpose: 시험 — 3D 개선 카드 작은 창(PinWindow): 제목 · 상태(모양 + 글) · 분류(색 열쇠 · 글자 · 이름, 없으면 「분류 없음」) · 그때 이름 · 날짜 · 전/후 대표 사진(받아 놓고 내려가면 놓음) ·
// 「자세히」 · 닫기, 창 안 누름이 칸으로 번지지 않음.
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ImproveCategory, ImprovePin } from '../improve/types.ts'
import { PinWindow } from './PinWindow.tsx'
import { SPACE3D_TEXT } from './texts.ts'

const hold = vi.hoisted(() => ({ asked: [] as string[], release: null as (() => void) | null }))

vi.mock('../improve/api.ts', () => ({
  loadPhoto: (path: string) => {
    hold.asked.push(path)
    return new Promise<string>((resolve) => {
      hold.release = () => resolve(`blob:demo/${path}`)
    })
  },
}))

const CAT: ImproveCategory = { id: 1, name: '안전', letter: '안', order: 1, retired: false, color: 'blue' }
const PIN: ImprovePin = {
  no: 4,
  x: 1,
  y: 1,
  state: 'done',
  cat: 1,
  title: 'DEMO 바닥 표시',
  place: 'DEMO 베이 A',
  before: '2026-11-01',
  after: '2026-11-20',
  cover: { before: '/improve/photos/1/view', after: null },
  mine: false,
}

let revoked: string[] = []

beforeEach(() => {
  hold.asked = []
  hold.release = null
  revoked = []
  vi.stubGlobal('URL', Object.assign(Object.create(URL) as typeof URL, { revokeObjectURL: (url: string) => void revoked.push(url) }))
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('3D 개선 카드 작은 창', () => {
  it('제목 · 상태 · 분류 · 그때 이름 · 날짜를 싣고, 「자세히」 · 닫기를 부르며, 창 안 누름은 바깥으로 번지지 않는다', () => {
    const onDetail = vi.fn<() => void>()
    const onClose = vi.fn<() => void>()
    const outside = vi.fn<() => void>()
    const view = render(
      <div onPointerDown={outside}>
        <PinWindow pin={{ ...PIN, cover: { before: null, after: null } }} category={CAT} via="pick" onDetail={onDetail} onClose={onClose} />
      </div>,
    )
    const win = view.getByTestId('capa-space3d-pin')
    expect([win.dataset['pin'], win.dataset['via'], win.getAttribute('aria-label')]).toEqual(['4', 'pick', SPACE3D_TEXT.pinWindow])
    expect(win.querySelector('.imp-state')?.getAttribute('data-state')).toBe('done')
    expect(win.querySelector('.imp-state')?.textContent).toBe('완료')
    expect(win.querySelector('.imp-cat-dot')?.getAttribute('data-cat-color')).toBe('blue')
    expect(win.querySelector('.imp-cat')?.textContent).toBe('안안전')
    expect(win.textContent).toContain('DEMO 베이 A')
    expect(win.textContent).toContain('2026-11-01 → 2026-11-20')
    expect(win.querySelector('.capa-space3d-pin-photos')).toBeNull()
    fireEvent.pointerDown(win)
    expect(outside).not.toHaveBeenCalled()
    fireEvent.click(view.getByTestId('capa-space3d-pin-detail'))
    fireEvent.click(view.getByRole('button', { name: SPACE3D_TEXT.pinClose }))
    expect([onDetail.mock.calls.length, onClose.mock.calls.length]).toEqual([1, 1])
  })

  it('분류가 없으면 「분류 없음」, 진행 중이면 시작 날만', () => {
    const view = render(<PinWindow pin={{ ...PIN, cat: null, state: 'doing', after: null, place: '', cover: { before: null, after: null } }} category={null} via="aim" onDetail={() => undefined} onClose={() => undefined} />)
    const win = view.getByTestId('capa-space3d-pin')
    expect(win.querySelector('.imp-cat')?.textContent).toBe('분류 없음')
    expect(win.textContent).toContain('2026-11-01 ~')
    expect(win.textContent).not.toContain('DEMO 베이 A')
  })

  it('그때 이름의 붙임표 든 이름은 한 덩이(꺾이지 않음)로 싣고 글은 그대로다', () => {
    const place = 'DEMO 베이 A · DEMO-WII-011 곁'
    const view = render(<PinWindow pin={{ ...PIN, place }} category={CAT} via="aim" onDetail={() => undefined} onClose={() => undefined} />)
    const names = [...view.container.querySelectorAll('.capa-space3d-pin-name')].map((node) => node.textContent)
    expect(names).toEqual(['DEMO-WII-011'])
    expect(view.container.querySelector('.capa-space3d-pin-facts dd')?.textContent).toBe(place)
  })

  it('대표 사진은 있는 쪽만 받아 싣고, 창이 내려가면 받은 주소를 놓는다', async () => {
    const view = render(<PinWindow pin={PIN} category={CAT} via="pick" onDetail={() => undefined} onClose={() => undefined} />)
    expect(hold.asked).toEqual(['/improve/photos/1/view'])
    expect(view.container.querySelectorAll('.capa-space3d-pin-photo')).toHaveLength(1)
    await act(async () => hold.release?.())
    await waitFor(() => expect(view.container.querySelector('img')?.getAttribute('src')).toBe('blob:demo//improve/photos/1/view'))
    expect(view.container.querySelector('img')?.getAttribute('alt')).toBe(`${SPACE3D_TEXT.pinBefore} 사진`)
    view.unmount()
    expect(revoked).toEqual(['blob:demo//improve/photos/1/view'])
  })

  it('받기 전에 내려가면 늦게 온 주소도 놓는다', async () => {
    const view = render(<PinWindow pin={PIN} category={CAT} via="pick" onDetail={() => undefined} onClose={() => undefined} />)
    view.unmount()
    await act(async () => hold.release?.())
    await waitFor(() => expect(revoked).toEqual(['blob:demo//improve/photos/1/view']))
  })
})
