// Purpose: 시험 — Admin 「배포 확인」 펼침이 창구 /admin/deploy-check 의 한 줄을 읽기 전용 칸으로 보이고, 「한 줄 복사」 가 그 줄을
// 클립보드에 넣으며(막히면 칸을 고르고 Ctrl+C 를 청함), 펼칠 때 다시 읽되 편 채 마운트는 한 번만 읽고, 보이지 않는 서버는 아무것도 그리지 않는지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { screenValueKey, screenValues } from '../../state/screenValues.ts'
import { SCREEN } from './api.ts'
import { DEPLOY_CHECK_BLOCK, DEPLOY_CHECK_KEY, DEPLOY_CHECK_NAME, DeployCheckPanel, type DeployCheck } from './DeployCheck.tsx'

const LINE =
  '배포확인 판 202612120000; 입구 새화면, 칸 react; 마이그레이션 시뮬 42, 설비 38; 서버점검 모두정상; 받기 12.3초, 앱응답 45초; ' +
  '한도 DuckDB 2GB, 메모리 8.0GiB; 동기화 올릴것없음, 세대 7 시작펜스; 감사미전송 0; 부대공정 판 3, 공정 12; 자동로그인 정상; 탐침 창구없음; 공지 없음'
const SECTION: DeployCheck = { visible: true, icon: 'checklist', title: '배포 확인', line: LINE }

function mount(node: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={client}>{node}</QueryClientProvider>)
}

function answer(section: DeployCheck): Response {
  const headers = new Headers({ 'Content-Type': 'application/json', 'X-Capa-Api': '1' })
  return new Response(JSON.stringify({ data: { blocks: { [DEPLOY_CHECK_BLOCK]: section } }, alerts: [], versions: {} }), { status: 200, headers })
}

function serve(section: DeployCheck): string[] {
  const reads: string[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string) => {
      reads.push(url)
      return answer(section)
    }),
  )
  return reads
}

async function openPanel(view: ReturnType<typeof mount>): Promise<void> {
  const head = await waitFor(() => {
    const found = view.container.querySelector(`[data-key="${DEPLOY_CHECK_NAME}"] .adm-expander-head`)
    expect(found).not.toBeNull()
    return found as HTMLElement
  })
  fireEvent.click(head)
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  screenValues.setState({ values: {} })
  Object.defineProperty(window.navigator, 'clipboard', { value: undefined, configurable: true })
})

describe('배포 확인 펼침', () => {
  it('보이지 않는 서버는 아무것도 그리지 않는다', async () => {
    const reads = serve({ visible: false })
    const view = mount(<DeployCheckPanel />)
    await waitFor(() => expect(reads).toEqual(['/api/v1/admin/deploy-check']))
    expect(view.container.innerHTML).toBe('')
  })

  it('잠김이 정해지기 전(enabled=false)에는 묻지 않는다', async () => {
    const reads = serve(SECTION)
    const view = mount(<DeployCheckPanel enabled={false} />)
    await act(async () => {
      await Promise.resolve()
    })
    expect(reads).toEqual([])
    expect(view.container.innerHTML).toBe('')
  })

  it('제목 「배포 확인」 펼침 — 펴면 다시 읽고, 한 줄은 읽기 전용 칸, 옆에 「한 줄 복사」', async () => {
    const reads = serve(SECTION)
    const view = mount(<DeployCheckPanel />)
    await waitFor(() => expect(view.container.textContent).toContain('배포 확인'))
    expect(reads).toEqual(['/api/v1/admin/deploy-check'])
    expect(view.container.querySelector('textarea')).toBeNull()
    await openPanel(view)
    await waitFor(() => expect(reads.length).toBe(2))
    const field = view.getByLabelText('알려 줄 한 줄') as HTMLTextAreaElement
    expect([field.readOnly, field.value]).toEqual([true, LINE])
    const button = view.getByRole('button', { name: '한 줄 복사' })
    expect(button.getAttribute('title')).toBe('리뷰 압축본에 옮길 한 줄을 복사합니다.')
    expect(view.container.querySelector(`[data-key="capa_line_copy_deploy_check"]`)).not.toBeNull()
  })

  it('편 채로 기억된 펼침이 낡은 답을 든 채 다시 마운트돼도 한 번만 읽는다(마운트 읽기와 펼침 읽기를 겹치지 않음)', async () => {
    const reads = serve(SECTION)
    screenValues.setState({ values: { [screenValueKey(SCREEN, `expander.${DEPLOY_CHECK_NAME}`)]: true } })
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    client.setQueryData(DEPLOY_CHECK_KEY, { blocks: { [DEPLOY_CHECK_BLOCK]: SECTION } }, { updatedAt: Date.now() - 60_000 })
    const view = render(
      <QueryClientProvider client={client}>
        <DeployCheckPanel />
      </QueryClientProvider>,
    )
    await waitFor(() => expect(reads.length).toBeGreaterThan(0))
    await waitFor(() => expect(client.isFetching()).toBe(0))
    expect(reads).toEqual(['/api/v1/admin/deploy-check'])
    expect((view.getByLabelText('알려 줄 한 줄') as HTMLTextAreaElement).value).toBe(LINE)
  })

  it('「한 줄 복사」 — 클립보드에 그 줄을 넣고 「복사했습니다」, 막히면 칸을 고르고 「Ctrl+C 로 복사하세요」', async () => {
    serve(SECTION)
    const written: string[] = []
    const clip = { writeText: (text: string) => (written.push(text), Promise.resolve()) }
    Object.defineProperty(window.navigator, 'clipboard', { value: clip, configurable: true })
    Object.defineProperty(window, 'isSecureContext', { value: true, configurable: true })
    const view = mount(<DeployCheckPanel />)
    await openPanel(view)
    const button = await waitFor(() => view.getByRole('button', { name: '한 줄 복사' }))
    fireEvent.click(button)
    await waitFor(() => expect(view.container.querySelector('output')?.textContent).toBe('복사했습니다'))
    expect(written).toEqual([LINE])
    Object.defineProperty(window.navigator, 'clipboard', { value: undefined, configurable: true })
    fireEvent.click(button)
    expect(view.container.querySelector('output')?.textContent).toBe('Ctrl+C 로 복사하세요')
    const field = view.getByLabelText('알려 줄 한 줄') as HTMLTextAreaElement
    expect(document.activeElement).toBe(field)
    expect([field.selectionStart, field.selectionEnd]).toEqual([0, LINE.length])
  })
})
