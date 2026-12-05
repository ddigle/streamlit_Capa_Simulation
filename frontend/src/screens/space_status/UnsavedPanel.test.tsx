// Purpose: 시험 — Space 저장 안 한 배치 상자 「변경 내용」 팝오버의 두 펼침(바뀐 호기 · 이름 바꿈) 열림이 팝오버를 닫았다 열 때 지금 화면과 같은지.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { DraftSummary } from './api.ts'
import { UnsavedPanel } from './UnsavedPanel.tsx'

const SUMMARY: DraftSummary = {
  pending: true,
  idle: { mark: '저장할 배치 변경 없음', detailsHelp: '', saveHelp: '', discardHelp: '' },
  notePlaceholder: '메모',
  noteLabel: '메모',
  savedByLabel: '저장자',
  savedByPlaceholder: '저장자',
  draftId: 'd-1',
  generation: 1,
  rebuilt: null,
  parts: ['호기 배치 1건', '이름 바꿈 1건'],
  title: '저장 안 한 배치 변경',
  detailsHelp: '바뀐 호기',
  saveHelp: '저장',
  saveDisabled: false,
  changes: { columns: [{ name: '설비명', kind: 'text', help: null }, { name: 'X좌표', kind: 'figure', help: null }], rows: [['U-1', 12.5]], csv: null },
  changesLabel: '바뀐 호기 1건',
  names: { columns: [{ name: '바꾸기 전', kind: 'text', help: null }, { name: '바꾼 뒤', kind: 'text', help: null }], rows: [['U-1', 'U-1R']], csv: null },
  namesNote: { icon: 'badge', text: '같은 호기 · 저장하면 새 이름', help: '이름 바꾸기는 같은 호기입니다' },
  namesLabel: '이름 바꿈 1건',
}

afterEach(() => cleanup())

function show() {
  const client = new QueryClient()
  return render(
    <QueryClientProvider client={client}>
      <UnsavedPanel summary={SUMMARY} reserve saving={false} onSave={() => undefined} onDiscard={() => undefined} />
    </QueryClientProvider>,
  )
}

const heads = () => [...document.querySelectorAll('.st-popover-body .capa-exp-head')] as HTMLButtonElement[]
const opened = () => heads().map((head) => [head.textContent?.replace(/^(expand_more|expand_less|keyboard_arrow_down|keyboard_arrow_right)/, '').trim(), head.getAttribute('aria-expanded')])

describe('저장 안 한 배치 상자 「변경 내용」 팝오버', () => {
  it('팝오버 안 두 표는 읽기 표 막대(칸 보이기 · 숨기기 · 찾기 — 전체 화면 없음) · 선택 칸 없음, 수 칸은 오른쪽 맞춤 글 · 이름 바꿈 아래 한 마디', () => {
    const view = show()
    fireEvent.click(view.getByTestId('capa-space-details'))
    for (const head of heads()) fireEvent.click(head)
    const tools = [...document.querySelectorAll('.st-popover-body .capa-table-tools')].map((box) => [...box.querySelectorAll('button')].map((button) => button.getAttribute('aria-label')))
    expect(tools).toEqual([
      ['칸 보이기 · 숨기기', '찾기'],
      ['칸 보이기 · 숨기기', '찾기'],
    ])
    const changes = view.getByTestId('capa-space-changes-table')
    expect(changes.querySelector('.st-df-select')).toBeNull()
    const cells = [...changes.querySelectorAll('tbody td')]
    expect(cells.map((cell) => [cell.textContent, cell.getAttribute('data-kind')])).toEqual([
      ['U-1', 'text'],
      ['12.5', 'figure'],
    ])
    expect(changes.querySelector('tbody tr')?.hasAttribute('tabindex')).toBe(false)
    expect(document.querySelector('.st-popover-body')?.textContent).toContain('같은 호기 · 저장하면 새 이름')
  })

  it('두 펼침을 연 채 팝오버를 닫았다 열면 「바뀐 호기」(키 단 펼침)는 연 채, 「이름 바꿈」(키 없는 펼침)은 접힌 채 선다 — 단추 · Esc 모두', () => {
    const view = show()
    const toggle = view.getByTestId('capa-space-details')
    fireEvent.click(toggle)
    for (const head of heads()) fireEvent.click(head)
    expect(opened()).toEqual([
      ['바뀐 호기 1건', 'true'],
      ['이름 바꿈 1건', 'true'],
    ])
    fireEvent.click(toggle)
    fireEvent.click(toggle)
    expect(opened()).toEqual([
      ['바뀐 호기 1건', 'true'],
      ['이름 바꿈 1건', 'false'],
    ])
    fireEvent.click(heads()[1] as HTMLButtonElement)
    fireEvent.keyDown(document, { key: 'Escape' })
    fireEvent.click(toggle)
    expect(opened()).toEqual([
      ['바뀐 호기 1건', 'true'],
      ['이름 바꿈 1건', 'false'],
    ])
  })
})
