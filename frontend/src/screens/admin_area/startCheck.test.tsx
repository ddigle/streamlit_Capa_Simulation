// Purpose: 시험 — Admin 「서버 시작 점검」 펼침 조각이 지금 펼침 차례(복사 · 시작 기록 · 단계 표 · 사실 줄 · 지금 토큰 · pip 끝)로 서고, 보이지 않는 서버는
// 아무것도 그리지 않으며, 「그 화면으로」 대상(start_check)이 오면 펼침이 열리는지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { GOTO_TARGET } from '../../state/goto.ts'
import { screenValues, writeScreenValue } from '../../state/screenValues.ts'
import { SCREEN } from './api.ts'
import { START_CHECK_BLOCK, START_CHECK_NAME, StartCheckBody, StartCheckPanel, stepTable, type StartCheck } from './StartCheck.tsx'

const SECTION: Extract<StartCheck, { visible: true }> = {
  visible: true,
  icon: 'rocket_launch',
  title: '서버 시작 점검 · 실패 있음',
  copy: '서버 시작 점검 · 실패 있음\n\n시작 기록 · 2026-12-09 09:00:00',
  caption: [
    { kind: 'strong', text: '시작 기록' },
    { kind: 'text', text: ' · 2026-12-09 09:00:00 · ' },
    { kind: 'code', text: 'scripts/container_start.py' },
  ],
  steps: {
    columns: [
      { name: '단계', label: '단계', px: 150 },
      { name: '결과', label: '결과', px: 70 },
      { name: '까닭', label: '까닭', px: 690 },
    ],
    rows: [['bigdataquery 설치', '실패', '설치 시도 실패 — pip 종료 코드 1']],
  },
  facts: [
    [
      { kind: 'strong', text: '메모리 지금' },
      { kind: 'text', text: ' · RSS 1.0 MiB · 탭 2' },
    ],
    [
      { kind: 'strong', text: '화면 응답' },
      { kind: 'text', text: ' · 최근 1시간 4회' },
    ],
  ],
  token: { line: [{ kind: 'strong', text: '지금 토큰' }, { kind: 'text', text: ' · 파일 없음' }], button: null },
  missing: [{ kind: 'strong', text: '시작 때 비어 있던 CD 환경변수' }, { kind: 'text', text: ' · ' }, { kind: 'code', text: 'CAPA_DEMO_EMPTY' }],
  pip: { label: 'pip 출력 끝(자격증명은 가렸습니다)', lines: ['ERROR: demo line one', 'ERROR: demo line two'] },
}

function mount(node: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={client}>{node}</QueryClientProvider>)
}

function answer(section: StartCheck): Response {
  const headers = new Headers({ 'Content-Type': 'application/json', 'X-Capa-Api': '1' })
  return new Response(JSON.stringify({ data: { blocks: { [START_CHECK_BLOCK]: section } }, alerts: [], versions: {} }), { status: 200, headers })
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  screenValues.setState({ values: {} })
})

describe('서버 시작 점검 펼침', () => {
  it('몸 차례 — 복사 → 시작 기록 → 단계 표 → 사실 줄 → 지금 토큰 → 비었던 CD 환경변수 → pip 끝', () => {
    const view = mount(<StartCheckBody section={SECTION} />)
    const text = view.container.textContent ?? ''
    const order = ['복사', '시작 기록 · 2026-12-09', 'bigdataquery 설치', '메모리 지금 · RSS', '화면 응답 · 최근 1시간 4회', '지금 토큰 · 파일 없음', 'CAPA_DEMO_EMPTY', 'ERROR: demo line one']
    const at = order.map((part) => text.indexOf(part))
    expect(at.every((value) => value >= 0)).toBe(true)
    expect([...at].sort((a, b) => a - b)).toEqual(at)
    // 라벨은 굵게, 값 안 코드는 줄 안 코드 — 별표 · 백틱이 글자로 보이지 않는다.
    expect(text).not.toContain('**')
    expect(text).not.toContain('`')
    expect([...view.container.querySelectorAll('strong')].map((node) => node.textContent)).toContain('시작 기록')
    expect([...view.container.querySelectorAll('code')].map((node) => node.textContent)).toEqual(['scripts/container_start.py', 'CAPA_DEMO_EMPTY'])
    expect(view.container.querySelector('pre.st-code')?.textContent).toBe('ERROR: demo line one\nERROR: demo line two')
    // 토큰 단추는 실제 개발자 몫 — 서버가 재료를 싣지 않으면 값 줄만.
    expect(view.container.querySelector('[data-key="admin_area_bdq_token_open"]')).toBeNull()
  })

  it('단계 표 칸 폭은 서버 px 그대로(까닭 칸이 넓다)', () => {
    const table = stepTable(SECTION.steps!)
    expect(table.columns.map((column) => column.px)).toEqual([150, 70, 690])
    expect(table.rows[0]?.map((cell) => cell.text)).toEqual(['bigdataquery 설치', '실패', '설치 시도 실패 — pip 종료 코드 1'])
  })

  it('결과 파일을 못 읽은 서버 — 복사 · 까닭 한 단락만', () => {
    const view = mount(
      <StartCheckBody
        section={{ visible: true, icon: 'rocket_launch', title: '서버 시작 점검 · 결과 없음', copy: '서버 시작 점검 · 결과 없음', notice: [{ kind: 'text', text: '결과 파일이 없습니다' }] }}
      />,
    )
    expect(view.container.textContent).toContain('결과 파일이 없습니다')
    expect(view.container.querySelector('pre')).toBeNull()
  })

  it('개발자에게는 「토큰 넣기」 — 넣으면 PUT /admin/bdq-login/token, 거절이면 창 안 거절 글', async () => {
    const calls: { url: string; init: RequestInit | undefined }[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, init?: RequestInit) => {
        calls.push({ url, init })
        const headers = new Headers({ 'Content-Type': 'application/json', 'X-Capa-Api': '1' })
        return new Response(JSON.stringify({ data: null, error: 'invalid', message: '넣지 않았습니다 — 토큰 꼴이 아닙니다' }), { status: 422, headers })
      }),
    )
    const button = { label: '토큰 넣기', help: '풍선', disabled: false, title: 'BigDataQuery 토큰 넣기', input: '로그인 토큰', apply: '넣기' }
    const view = mount(<StartCheckBody section={{ ...SECTION, token: { line: SECTION.token!.line, button } }} />)
    fireEvent.click(view.getByRole('button', { name: '토큰 넣기' }))
    const input = view.getByLabelText('로그인 토큰') as HTMLInputElement
    fireEvent.change(input, { target: { value: 'demo-token' } })
    fireEvent.click(view.getByRole('button', { name: '넣기' }))
    await waitFor(() => expect(view.container.ownerDocument.body.textContent).toContain('넣지 않았습니다 — 토큰 꼴이 아닙니다'))
    expect(calls[0]?.url).toBe('/api/v1/admin/bdq-login/token')
    expect(calls[0]?.init?.method).toBe('PUT')
    expect(JSON.parse(String(calls[0]?.init?.body))).toEqual({ token: 'demo-token' })
    expect(input.value).toBe('')
  })

  it('펼칠 때 다시 읽고, 토큰을 넣으면 펼침 값을 다시 받는다(지금 토큰 줄 · 복사 글이 새 값)', async () => {
    const button = { label: '토큰 넣기', help: '풍선', disabled: false, title: 'BigDataQuery 토큰 넣기', input: '로그인 토큰', apply: '넣기' }
    const section = { ...SECTION, token: { line: SECTION.token!.line, button } }
    const reads: string[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, init?: RequestInit) => {
        const headers = new Headers({ 'Content-Type': 'application/json', 'X-Capa-Api': '1' })
        if (init?.method === 'PUT') {
          return new Response(JSON.stringify({ data: { message: 'BigDataQuery 토큰을 넣었습니다 · 만료 모름' }, alerts: [], versions: {} }), { status: 200, headers })
        }
        reads.push(url)
        return answer(section)
      }),
    )
    const view = mount(<StartCheckPanel />)
    const head = await waitFor(() => {
      const found = view.container.querySelector(`[data-key="${START_CHECK_NAME}"] .adm-expander-head`)
      expect(found).not.toBeNull()
      return found as HTMLElement
    })
    expect(reads).toEqual(['/api/v1/admin/start-check'])
    fireEvent.click(head)
    await waitFor(() => expect(reads.length).toBe(2))
    fireEvent.click(view.getByRole('button', { name: '토큰 넣기' }))
    fireEvent.change(view.getByLabelText('로그인 토큰'), { target: { value: 'demo-token' } })
    fireEvent.click(view.getByRole('button', { name: '넣기' }))
    await waitFor(() => expect(reads.length).toBe(3))
    expect(view.queryByLabelText('로그인 토큰')).toBeNull()
  })

  it('보이지 않는 서버(개발 PC)는 아무것도 그리지 않는다', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => answer({ visible: false })))
    const view = mount(<StartCheckPanel />)
    await waitFor(() => expect(vi.mocked(fetch)).toHaveBeenCalled())
    expect(view.container.querySelector(`[data-key="${START_CHECK_NAME}"]`)).toBeNull()
  })

  it('닫힌 채 서고, 알림의 「그 화면으로」 대상(start_check)이 오면 열린다', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => answer(SECTION)))
    const view = mount(<StartCheckPanel />)
    const box = await waitFor(() => {
      const found = view.container.querySelector(`[data-key="${START_CHECK_NAME}"]`)
      expect(found).not.toBeNull()
      return found as HTMLElement
    })
    expect(box.textContent).toContain('서버 시작 점검 · 실패 있음')
    expect(box.getAttribute('data-open')).toBeNull()
    writeScreenValue(SCREEN, GOTO_TARGET, { kind: 'start_check', scenario: '-', revision: '-', at: 1 })
    await waitFor(() => expect(box.getAttribute('data-open')).toBe('true'))
    expect(box.textContent).toContain('bigdataquery 설치')
  })
})
