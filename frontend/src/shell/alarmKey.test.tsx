// Purpose: F8(개편 shell-15 · f8 (가)) — 어느 화면에서든 Alarm 판이 열려 가장 새 줄에 초점, Enter 면 그 줄 「그 화면으로」, F8 로 연 판의 Esc 는 F8 앞 자리 · × 는 Alarm 단추로, 조합 중 · 모달 동안 · 덧키는 무시.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AlertNote } from '../api/types.ts'
import { alertsStore, type AlarmRow } from '../state/alerts.ts'
import { AlarmPanel } from './AlertCenter.tsx'
import { isAlarmKey, modalOpen, useAlarmKey } from './alarmKey.ts'

const LEVELS = { info: '알림', check: '확인 필요', action: '조치 필요', error: '오류' }
const TEXTS = { panel: '알림', summary: '안 읽음 {unread} · 전체 {total}', read_all: '모두 읽음', close: '닫기', all: '전체', all_pages: '모든 화면', go: '그 화면으로' }

const event = (code: string, href: string): AlertNote => ({ code, kind: 'event', level: 'check', short: `${code} 글`, full: `${code} 글`, page: code, href })

/** 바깥 틀(AppShell)과 같은 이음 — 판 열림 · 줄 초점 차례 · 닫힐 때 초점 돌림. */
function Harness(props: { onGo: (href: string, row?: AlarmRow) => void }) {
  const [open, setOpen] = useState(false)
  const [row, setRow] = useState(0)
  const closed = useAlarmKey(
    open,
    () => setOpen(true),
    () => setRow((serial) => serial + 1),
  )
  return (
    <>
      <input aria-label="DEMO 글 칸" />
      <button type="button" data-key="alert_center_alarm" onClick={() => setOpen((before) => !before)}>
        Alarm
      </button>
      <AlarmPanel
        open={open}
        onClose={(refocus, escape) => {
          setOpen(false)
          closed(refocus, escape ?? false)
        }}
        onGo={props.onGo}
        levels={LEVELS}
        texts={TEXTS}
        here=""
        rowFocus={row}
      />
    </>
  )
}

function seed(): void {
  alertsStore.getState().ingest([event('DEMO-01', 'static_capa')], { title: '', href: '' }, 1_000_000)
  alertsStore.getState().ingest([event('DEMO-02', 'production_plan')], { title: '', href: '' }, 1_060_000)
}

const focusedCode = () => (document.activeElement as HTMLElement | null)?.getAttribute('data-code')

beforeEach(() => {
  act(() => alertsStore.setState({ rows: [], toasts: [], live: {}, result: null, placed: null, seen: {}, rev: 0 }))
})

afterEach(() => {
  cleanup()
  for (const node of document.querySelectorAll('dialog[data-probe]')) node.remove()
})

describe('F8 — Alarm 판 가장 새 줄', () => {
  it('어느 자리에서든 F8 이면 판이 열리고 가장 새 줄에 초점, Enter 면 그 줄 「그 화면으로」', () => {
    seed()
    const go = vi.fn<(href: string, row?: AlarmRow) => void>()
    const view = render(<Harness onGo={go} />)
    const input = view.getByLabelText('DEMO 글 칸')
    input.focus()
    act(() => {
      fireEvent.keyDown(input, { key: 'F8', code: 'F8' })
    })
    expect(view.getByTestId('capa-alarm-panel')).toBeTruthy()
    expect(focusedCode()).toBe('DEMO-02')
    // 줄은 Tab 차례에 들지 않는다(F8 이 두는 자리).
    expect((document.activeElement as HTMLElement).tabIndex).toBe(-1)
    act(() => {
      fireEvent.keyDown(document.activeElement as HTMLElement, { key: 'Enter' })
    })
    expect(go).toHaveBeenCalledTimes(1)
    expect(go.mock.calls[0]?.[0]).toBe('production_plan')
  })

  it('F8 로 연 판을 Esc 로 닫으면 F8 앞 초점 자리로, × 는 지금처럼 Alarm 단추로', () => {
    seed()
    const view = render(<Harness onGo={() => {}} />)
    const input = view.getByLabelText('DEMO 글 칸')
    input.focus()
    act(() => {
      fireEvent.keyDown(input, { key: 'F8', code: 'F8' })
    })
    act(() => {
      fireEvent.keyDown(document.activeElement as HTMLElement, { key: 'Escape' })
    })
    expect(view.queryByTestId('capa-alarm-panel')).toBeNull()
    expect(document.activeElement).toBe(input)
    input.focus()
    act(() => {
      fireEvent.keyDown(input, { key: 'F8', code: 'F8' })
    })
    act(() => {
      fireEvent.click(view.getByRole('button', { name: '닫기' }))
    })
    expect(document.activeElement).toBe(view.getByRole('button', { name: 'Alarm' }))
  })

  it('Alarm 단추로 연 판은 F8 이 줄 초점만 옮기고, Esc 는 지금처럼 Alarm 단추로', () => {
    seed()
    const view = render(<Harness onGo={() => {}} />)
    const alarm = view.getByRole('button', { name: 'Alarm' })
    act(() => {
      fireEvent.click(alarm)
    })
    // 지금 꼴 — 열면 판 자체에 초점.
    expect(document.activeElement).toBe(view.getByTestId('capa-alarm-panel'))
    act(() => {
      fireEvent.keyDown(document.activeElement as HTMLElement, { key: 'F8', code: 'F8' })
    })
    expect(focusedCode()).toBe('DEMO-02')
    act(() => {
      fireEvent.keyDown(document.activeElement as HTMLElement, { key: 'Escape' })
    })
    expect(document.activeElement).toBe(alarm)
  })

  it('줄이 없으면 판 자체에 초점(지금 꼴)', () => {
    const view = render(<Harness onGo={() => {}} />)
    act(() => {
      fireEvent.keyDown(document.body, { key: 'F8', code: 'F8' })
    })
    expect(document.activeElement).toBe(view.getByTestId('capa-alarm-panel'))
  })

  it('한글 조합 중 · 덧키 · 모달 팝업이나 전체 화면 표가 열린 동안은 무시한다', () => {
    seed()
    const view = render(<Harness onGo={() => {}} />)
    const input = view.getByLabelText('DEMO 글 칸')
    act(() => {
      fireEvent.keyDown(input, { key: 'F8', code: 'F8', isComposing: true })
      fireEvent.keyDown(input, { key: 'F8', code: 'F8', shiftKey: true })
    })
    expect(view.queryByTestId('capa-alarm-panel')).toBeNull()
    const modal = document.createElement('dialog')
    modal.dataset.probe = ''
    document.body.append(modal)
    modal.showModal()
    act(() => {
      fireEvent.keyDown(input, { key: 'F8', code: 'F8' })
    })
    expect(view.queryByTestId('capa-alarm-panel')).toBeNull()
  })

  it('키 판정 · 모달 판정 — 조합 중(keyCode 229)은 F8 이 아니고, 모달이 아닌 떠 있는 판(Alarm · 머리 칩)은 모달로 치지 않는다', () => {
    const key = { key: 'F8', code: 'F8', isComposing: false, keyCode: 119, ctrlKey: false, altKey: false, metaKey: false, shiftKey: false }
    expect(isAlarmKey(key)).toBe(true)
    expect(isAlarmKey({ ...key, keyCode: 229 })).toBe(false)
    expect(isAlarmKey({ ...key, key: 'F9', code: 'F9' })).toBe(false)
    const root = document.createElement('div')
    root.innerHTML = '<dialog open class="capa-alarm-panel"></dialog><dialog open class="capa-chip-panel x"></dialog><dialog class="capa-table-dialog"></dialog>'
    expect(modalOpen(root)).toBe(false)
    root.insertAdjacentHTML('beforeend', '<dialog open class="capa-table-dialog"></dialog>')
    expect(modalOpen(root)).toBe(true)
  })
})
