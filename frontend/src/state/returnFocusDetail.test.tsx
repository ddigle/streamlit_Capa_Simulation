// Purpose: 시험 — 공정 Capa 상세 출처 띠 「← Static Capa」 · 「← 산출 결과」 단추를 누르면 그 화면에 돌아가기 청(state/returnFocus)이 서는 배선 · 탭 상한에 막혀 옮기지 못하면 청이 서지 않음을 붙든다(개편 views-23 · 장부 F38 — W6). 화면 칸 효과 쪽은 returnFocus.test.tsx.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import ProcessCapaDetail from '../screens/process_capa_detail/index.tsx'
import { setTabGate } from '../shell/navigate.ts'
import { ScreenHost } from '../shell/ScreenHost.tsx'
import { DataTable } from '../ui/DataTable.tsx'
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

// 합성 Static Capa 경고 표 — 줄마다 갈 곳(원본 공정 · 년월).
const TABLE: TableBlock = {
  columns: [
    { name: '년월', label: '년월', kind: 'text', align: 'left' },
    { name: '공정', label: '공정', kind: 'process', align: 'left' },
  ],
  rows: [
    [
      { value: '28.02', text: '28.02' },
      { value: 'DEMO-공정 C', text: 'DEMO-공정 C' },
    ],
    [
      { value: '26.12', text: '26.12' },
      { value: 'DEMO-공정 A', text: 'DEMO-공정 A' },
    ],
  ],
  links: [
    { process: 'DEMO-공정 C', month: 202802 },
    { process: 'DEMO-공정 A', month: 202612 },
  ],
  height: 'content',
}

let replying = 'static_capa'
let undoGate: (() => void) | null = null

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
  undoGate?.()
  undoGate = null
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

describe('탭 상한에 막힌 「←」 — 옮기지 못하면 청을 남기지 않는다', () => {
  it('막혀 옮기지 못한 뒤 사이드바 등 다른 길로 Static Capa 를 새로 열면(처음부터 보임 · 표 자료 있음) 초점을 옮기지 않는다', async () => {
    noteLeft('static_capa', 'warning_shortfalls:1')
    undoGate = setTabGate(() => false)
    const view = renderDetail('static_capa')
    fireEvent.click(await backButton(view.container))
    // 옮기지 않았다(TAB-01 — 상한).
    expect(window.location.pathname).toBe('/process_capa_detail')
    cleanup()
    undoGate()
    undoGate = null
    // 사용자가 탭 하나를 닫고 사이드바로 Static Capa 를 연다 — 「←」 를 누른 것이 아니다.
    const tab = document.createElement('button')
    document.body.append(tab)
    tab.focus()
    const client = new QueryClient()
    render(
      <QueryClientProvider client={client}>
        <ScreenHost tabKey="static_capa" label="static_capa" active>
          <DataTable screen="static_capa" name="warning_shortfalls" table={TABLE} rowLink={() => () => undefined} rowLinkLabel={(row) => TABLE.rows[row]?.[1]?.text ?? ''} />
        </ScreenHost>
      </QueryClientProvider>,
    )
    expect(document.activeElement).toBe(tab)
    tab.remove()
  })

  it('막힌 뒤 자리가 나 다시 누르면 옮기고 청이 선다 — 떠난 기록은 막힌 누름으로 걷히지 않는다', async () => {
    noteLeft('static_capa', 'warning_shortfalls:1')
    undoGate = setTabGate(() => false)
    const view = renderDetail('static_capa')
    const back = await backButton(view.container)
    fireEvent.click(back)
    expect(window.location.pathname).toBe('/process_capa_detail')
    expect(takeReturn('static_capa')).toBeNull()
    undoGate()
    undoGate = null
    fireEvent.click(back)
    expect(window.location.pathname).toBe('/static_capa')
    expect(takeReturn('static_capa')).toBe('warning_shortfalls:1')
  })
})
