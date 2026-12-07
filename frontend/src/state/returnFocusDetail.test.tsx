// Purpose: 시험 — 공정 Capa 상세 출처 띠 「← Static Capa」 · 「← 산출 결과」 단추를 누르면 그 화면에 돌아가기 청(state/returnFocus)이 서는 배선을 붙든다(개편 views-23 · 장부 F38 — W6). 화면 칸 효과 쪽은 returnFocus.test.tsx.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ProcessCapaDetail from '../screens/process_capa_detail/index.tsx'
import { appStore } from './app.ts'
import { askReturn, noteLeft, takeReturn } from './returnFocus.ts'

const BACK: Record<string, { label: string; from: string }> = {
  static_capa: { label: 'Static Capa', from: 'static' },
  calculation_result: { label: '산출 결과', from: 'calc' },
}

/** 합성 상세 답 — 출처 띠 덩이만(목록 줄 · 칸에서 들어온 길의 「← 그 화면」). */
function detailReply(screen: string): Response {
  const back = BACK[screen] ?? { label: screen, from: screen }
  const body = {
    blocks: {
      'process_capa_detail/bands': {
        origin: null,
        card: null,
        route: { icon: 'call_received', text: `${back.label} 에서 · DEMO-공정 A · 26.12`, back: { label: back.label, screen, help: '돌아가기' } },
      },
    },
    view: {},
    meta: { today: '2026-11-02', period: [202611, 202701], revision: 'r1', source: null },
  }
  return new Response(JSON.stringify({ data: body, alerts: [], versions: {} }), {
    status: 200,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

let replying = 'static_capa'

beforeEach(() => {
  appStore.setState({ revision: 'r1', period: [202611, 202701], resolved: true })
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => detailReply(replying)),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  // 남은 기록 · 청을 걷는다(모듈 밖 저장소).
  for (const screen of Object.keys(BACK)) {
    askReturn(screen)
    takeReturn(screen)
  }
})

function renderDetail(screen: string) {
  replying = screen
  window.history.replaceState(null, '', `/process_capa_detail?process=DEMO-%EA%B3%B5%EC%A0%95+A&month=202612&from=${BACK[screen]?.from ?? ''}`)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <ProcessCapaDetail />
    </QueryClientProvider>,
  )
}

async function backButton(container: HTMLElement): Promise<HTMLButtonElement> {
  return waitFor(() => {
    const found = container.querySelector<HTMLButtonElement>('[data-key=process_detail_back_to_route] button, button[data-key=process_detail_back_to_route]')
    expect(found).not.toBeNull()
    return found as HTMLButtonElement
  })
}

describe('공정 Capa 상세 「← 그 화면」 단추 — 돌아가기 청 배선', () => {
  it('「← Static Capa」 를 누르면 Static Capa 로 옮기고 그 화면에 떠난 줄 열쇠를 돌려 달라는 청이 선다', async () => {
    noteLeft('static_capa', 'warning_shortfalls:1')
    const view = renderDetail('static_capa')
    fireEvent.click(await backButton(view.container))
    expect(window.location.pathname).toBe('/static_capa')
    expect(takeReturn('static_capa')).toBe('warning_shortfalls:1')
  })

  it('「← 산출 결과」 를 누르면 산출 결과로 옮기고 그 화면에만 청이 선다', async () => {
    noteLeft('calculation_result', '확보율_monthly_table:1')
    noteLeft('static_capa', 'warning_shortfalls:0')
    const view = renderDetail('calculation_result')
    fireEvent.click(await backButton(view.container))
    expect(window.location.pathname).toBe('/calculation_result')
    expect(takeReturn('calculation_result')).toBe('확보율_monthly_table:1')
    expect(takeReturn('static_capa')).toBeNull()
  })
})
