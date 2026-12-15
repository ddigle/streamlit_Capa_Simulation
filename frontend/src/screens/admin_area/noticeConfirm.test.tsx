// Purpose: 시험 — Admin 「공지」 「보내기」 는 공용 확인창으로 한 번 묻는다: 값 줄 하나 · 「보내기」 → 「취소」, 취소 · Esc 면 보내지 않고 친 글을 두고 초점이 누른 단추로, 확인하면 본 값 그대로 한 번 보낸다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Blocks } from '../../api/types.ts'
import { screenValues } from '../../state/screenValues.ts'
import { NoticeTab } from './tabs.tsx'

const BLOCKS: Blocks = {
  'admin_area/notice': {
    standing: null,
    default_until: '11:00',
    default_seed: '2026-11-17T11:00:00+09:00',
    now: '2026-11-17T10:00:00+09:00',
    limit: 200,
    step_minutes: 10,
    text_label: '공지 글',
    until_label: '끝 시각',
    send: '보내기',
    withdraw: '거두기',
    confirm_title: '공지 보내기',
    cancel: '취소',
  },
}
const PENDING = { text: 'DEMO 공지', until: '2026-11-17T18:20:00+09:00', expected: null, confirm: '끝 18:20' }

const sent: [string, unknown][] = []
function reply(data: unknown): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), { status: 200, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
}

beforeEach(() => {
  sent.length = 0
  screenValues.setState({ values: {} })
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => {
    sent.push([String(url), typeof init?.body === 'string' ? JSON.parse(init.body) : null])
    return Promise.resolve(reply(String(url).endsWith('/check') ? PENDING : { saved: true, message: '공지를 보냈습니다' }))
  })
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const box = () => document.querySelector<HTMLDialogElement>('dialog[data-key=notice_admin]') as HTMLDialogElement
const posts = () => sent.filter(([url]) => url.endsWith('/admin/notice'))

describe('Admin 「공지」 보내기 확인', () => {
  it('값 줄 하나와 「보내기」 → 「취소」 로 묻고, 취소 · Esc 면 보내지 않으며 확인하면 본 값 그대로 한 번 보낸다', async () => {
    const view = render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <NoticeTab blocks={BLOCKS} />
      </QueryClientProvider>,
    )
    fireEvent.change(view.getByLabelText('공지 글'), { target: { value: 'DEMO 공지' } })
    const send = document.querySelector('[data-key=notice_admin_send]') as HTMLButtonElement
    const open = async () => {
      send.focus()
      fireEvent.click(send)
      await waitFor(() => expect(box().open).toBe(true))
    }
    await open()
    expect([box().className, box().dataset.kind, box().querySelector('h2')?.textContent]).toEqual(['kit-dialog', 'confirm', '공지 보내기'])
    expect(box().querySelector('.kit-dialog-body')?.textContent).toBe('끝 18:20')
    expect([...box().querySelectorAll<HTMLElement>('.kit-dialog-foot button')].map((node) => [node.dataset.key, node.dataset.kind])).toEqual([
      ['notice_admin_confirm', 'primary'],
      ['notice_admin_cancel', 'secondary'],
    ])
    fireEvent.click(box().querySelector('[data-key=notice_admin_cancel]') as HTMLElement)
    expect(box().open).toBe(false)
    expect(document.activeElement).toBe(send)
    await open()
    fireEvent(box(), new Event('cancel', { cancelable: true }))
    expect(box().open).toBe(false)
    expect(posts()).toEqual([])
    expect((view.getByLabelText('공지 글') as HTMLTextAreaElement).value).toBe('DEMO 공지')
    await open()
    const confirm = box().querySelector('[data-key=notice_admin_confirm]') as HTMLElement
    fireEvent.click(confirm)
    fireEvent.click(confirm)
    await waitFor(() => expect(box().open).toBe(false))
    expect(posts()).toEqual([['/api/v1/admin/notice', PENDING]])
  })
})
