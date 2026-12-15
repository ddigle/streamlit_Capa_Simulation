// Purpose: 팝업을 쓰는 화면의 키 — 칸 하나짜리 팝업 둘(「목표 확보율」 · Admin 「토큰 넣기」)의 Enter 는 공용 팝업 부품이 받아 주 동작을 부르고(한글 조합 · 덧쇠 Enter 는 아님), 공용 공정 판은 찾기 글이 있는 Esc 를 keydown 에서 막아 글만 지운다(닫기 요청 cancel 이 서지 않음).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { StartCheckBody, type StartCheck } from '../../screens/admin_area/StartCheck.tsx'
import { ProcessPicker } from '../../screens/calculation_result/ProcessPicker.tsx'
import { LevelDialog } from '../../screens/required_shortening/dialogs.tsx'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function answering(body: unknown) {
  const fetched = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>(() =>
    Promise.resolve(new Response(JSON.stringify(body), { status: 200, headers: { 'content-type': 'application/json', 'X-Capa-Api': '1' } })),
  )
  vi.stubGlobal('fetch', fetched)
  return fetched
}

describe('칸 하나짜리 팝업의 Enter', () => {
  it('「목표 확보율」 — Enter 는 확정, 한글 조합 중 · Shift Enter 는 아니다', async () => {
    const fetched = answering({ data: { level: 118, refusal: null } })
    const onPick = vi.fn<(level: number) => void>()
    const field = { label: '목표 확보율', value: 110, text: '110%', options: [{ value: 110, text: '110%' }], preset: 110, entryLabel: '%', entry: 110 }
    render(<LevelDialog open field={field} onPick={onPick} onClose={() => undefined} />)
    const input = screen.getByLabelText('목표 확보율 직접 입력')
    fireEvent.change(input, { target: { value: '118' } })
    fireEvent.keyDown(input, { key: 'Enter', isComposing: true })
    fireEvent.keyDown(input, { key: 'Enter', shiftKey: true })
    expect(fetched).not.toHaveBeenCalled()
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(fetched).toHaveBeenCalledTimes(1)
    expect(fetched.mock.calls[0]?.[0]).toContain('value=118')
  })

  it('Admin 「토큰 넣기」 — Enter 로 한 번 넣는다', () => {
    const fetched = answering({ data: {} })
    const button = { label: '토큰 넣기', title: '토큰 넣기', input: '로그인 토큰', apply: '넣기', help: null, disabled: false }
    const section = { visible: true, copy: '', token: { line: [], button } } as unknown as Extract<StartCheck, { visible: true }>
    render(
      <QueryClientProvider client={new QueryClient()}>
        <StartCheckBody section={section} />
      </QueryClientProvider>,
    )
    const open = document.querySelector('[data-key="admin_area_bdq_token_open"]')
    if (!open) throw new Error('토큰 단추 없음')
    fireEvent.click(open)
    const input = screen.getByLabelText('로그인 토큰')
    fireEvent.change(input, { target: { value: 'demo-token' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(fetched.mock.calls.filter(([url]) => url.includes('/admin/bdq-login/token')).length).toBe(1)
  })
})

describe('공용 공정 판의 Esc', () => {
  it('찾기 글이 있으면 첫 Esc 는 글만 지우고(키를 막음) 다음 Esc 가 닫기 요청으로 간다', () => {
    const onClose = vi.fn<() => void>()
    const texts = { title: '공정', icon: 'filter_alt', search: '찾기', search_label: '공정 찾기', all: '전체', apply: '적용', none: '없음', count: '선택 {n} / {total}' }
    render(<ProcessPicker texts={texts} options={['DEMO_P01', 'DEMO_P02']} labels={['DEMO_P01', 'DEMO_P02']} selected={[]} onApply={() => undefined} onClose={onClose} />)
    const search = screen.getByLabelText('공정 찾기') as HTMLInputElement
    search.focus()
    fireEvent.change(search, { target: { value: 'P02' } })
    // 막힌 keydown 은 거짓을 돌려준다 — 브라우저는 막힌 Esc 에 닫기 요청(cancel)을 세우지 않는다.
    expect(fireEvent.keyDown(search, { key: 'Escape' })).toBe(false)
    expect([search.value, onClose.mock.calls.length]).toEqual(['', 0])
    expect(fireEvent.keyDown(search, { key: 'Escape' })).toBe(true)
  })
})
