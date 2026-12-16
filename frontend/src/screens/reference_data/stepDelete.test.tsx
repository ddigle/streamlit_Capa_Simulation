// Purpose: 시험 — STEP 삭제는 「STEP 일괄 삭제」 가 공용 확인창을 팝업 위에 세워 한 번 묻는다: 지울 경로 · 결과와 함께 버려지는 적용 안 한 편집을 보이고, 취소 · Esc 면 확인창만 닫히고 팝업과 고른 경로가 남으며, 확인하면 확인을 실어 한 번 보내고, 거절 글은 팝업 안에 선다. STEP 추가는 묻지 않는다.
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { StepDialog } from './StepDialog.tsx'

const TEXTS = {
  title: 'STEP 추가·삭제',
  mode: '작업',
  add: 'STEP 추가',
  delete: 'STEP 삭제',
  route: '대상 STEP',
  newMcp: '신규 MCP_SEQ',
  newStep: '신규 STEP_SEQ',
  submitAdd: 'STEP 일괄 추가',
  submitDelete: 'STEP 일괄 삭제',
  confirm: '선택한 STEP을 조회기간의 모든 연결 수요에서 삭제합니다.',
  variants: '수요 변형 {n}개',
  dropped: '적용 안 한 편집 {n}개 버림 · {tables}',
  dropHelp: '서버에서 바로 처리해 적용 안 한 편집을 버립니다.',
}
const ROUTES = [
  { id: 'r1', text: 'DEMO 경로 1', variants: 2 },
  { id: 'r2', text: 'DEMO 경로 2', variants: 1 },
]

const sent: unknown[] = []
let answers: Response[] = []
const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })

beforeEach(() => {
  sent.length = 0
  answers = []
  vi.stubGlobal('fetch', (_url: string, init?: RequestInit) => {
    sent.push(JSON.parse(String(init?.body)))
    return Promise.resolve(answers.shift() ?? json(200, { data: { notes: [] }, alerts: [], versions: {} }))
  })
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const form = () => document.querySelector('dialog[data-key=capacity_step_dialog]') as HTMLDialogElement
const ask = () => document.querySelector('dialog[data-key=capacity_step_delete]') as HTMLDialogElement
const submit = () => document.querySelector('[data-key=capacity_step_submit]') as HTMLButtonElement

type Dropped = Parameters<typeof StepDialog>[0]['dropped']
function show(dropped: Dropped = []) {
  const onClose = vi.fn<() => void>()
  const onDone = vi.fn<(reply: unknown) => void>()
  render(<StepDialog texts={TEXTS} routes={ROUTES} source={{ revision: null, period: null }} dropped={dropped} onClose={onClose} onDone={onDone} />)
  const modes = [...document.querySelectorAll<HTMLElement>('[data-key=capacity_step_mode] button')]
  return { onClose, onDone, modes }
}

describe('STEP 삭제 확인', () => {
  it('확인창이 지울 경로와 결과를 보이고, 취소 · Esc 면 확인창만 닫혀 초점이 일괄 단추로 돌아가고 팝업 · 고른 경로는 그대로다', () => {
    const { onClose, modes } = show()
    fireEvent.click(modes[1]!)
    fireEvent.change(document.querySelector('[data-key=capacity_step_route]') as HTMLSelectElement, { target: { value: 'r2' } })
    for (const leave of [() => fireEvent.click(ask().querySelector('[data-key=capacity_step_delete_cancel]') as HTMLElement), () => fireEvent(ask(), new Event('cancel', { cancelable: true }))]) {
      submit().focus()
      fireEvent.click(submit())
      expect([ask().open, form().open, ask().className]).toEqual([true, true, 'kit-dialog'])
      expect([...ask().querySelectorAll('.kit-dialog-body p')].map((node) => node.textContent)).toEqual([TEXTS.confirm, 'DEMO 경로 2'])
      expect((ask().querySelector('[data-key=capacity_step_delete_confirm]') as HTMLElement).dataset.kind).toBe('danger')
      leave()
      expect([ask().open, form().open]).toEqual([false, true])
      expect(document.activeElement).toBe(submit())
    }
    expect(onClose).not.toHaveBeenCalled()
    expect(sent).toEqual([])
    expect((document.querySelector('[data-key=capacity_step_route]') as HTMLSelectElement).value).toBe('r2')
  })

  it('적용 안 한 편집이 있으면 함께 버려진다는 줄이 확인창에도 선다 — 좁은 창에서는 확인창이 팝업의 그 줄을 덮는다', () => {
    const { modes } = show([
      { name: 'upeh', label: 'UPEH', cells: 1200 },
      { name: 'yield', label: '수율', cells: 2 },
    ])
    const line = '적용 안 한 편집 1,202개 버림 · UPEH · 수율'
    expect(form().querySelector('p.capa-caption')?.textContent).toBe(line)
    fireEvent.click(modes[1]!)
    fireEvent.click(submit())
    expect([...ask().querySelectorAll('.kit-dialog-body p')].map((node) => node.textContent)).toEqual([TEXTS.confirm, 'DEMO 경로 1', line])
  })

  it('확인하면 확인을 실어 한 번 보내고, 거절되면 확인창은 닫히고 까닭이 팝업 안에 선다', async () => {
    answers = [json(422, { error: { code: 'bad', message: 'DEMO 거절' }, detail: 'DEMO 거절' })]
    const { onDone, modes } = show()
    fireEvent.click(modes[1]!)
    fireEvent.click(submit())
    fireEvent.click(ask().querySelector('[data-key=capacity_step_delete_confirm]') as HTMLElement)
    await waitFor(() => expect(form().querySelector('[role=alert]')).not.toBeNull())
    expect(ask().open).toBe(false)
    fireEvent.click(submit())
    fireEvent.click(ask().querySelector('[data-key=capacity_step_delete_confirm]') as HTMLElement)
    await waitFor(() => expect(onDone).toHaveBeenCalledTimes(1))
    expect(sent).toEqual([
      { action: 'delete', route_id: 'r1', confirmed: true },
      { action: 'delete', route_id: 'r1', confirmed: true },
    ])
  })

  it('STEP 추가는 묻지 않고 곧바로 보낸다', async () => {
    const { onDone } = show()
    fireEvent.click(submit())
    expect(ask().open).toBe(false)
    await waitFor(() => expect(onDone).toHaveBeenCalledTimes(1))
  })
})
