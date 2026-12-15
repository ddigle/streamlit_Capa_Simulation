// Purpose: 공용 팝오버(규격 K12) 시험 — 여닫기 · Esc 뒤 초점 · 바깥 누름 · 하나만 열림 · 접근성 이름과 이음 · 판 붙는 쪽 · 그림만 단추, 불러오기 줄 겉의 첫 칸 초점 · 초점 나가면 닫힘.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { Popover } from './Popover.tsx'

afterEach(cleanup)

describe('공용 팝오버', () => {
  it('누르면 판이 펴지고 끝 세모가 ▴ 로, 다시 누르면 접힌다 — 단추는 열린 동안만 판을 가리킨다', () => {
    const view = render(
      <Popover label="DEMO 판" icon="edit" name="demo">
        <button type="button">DEMO 줄</button>
      </Popover>,
    )
    const toggle = view.getByRole('button', { name: 'DEMO 판' })
    expect([toggle.getAttribute('aria-expanded'), toggle.getAttribute('aria-controls')]).toEqual(['false', null])
    expect(toggle.textContent).toContain('expand_more')
    fireEvent.click(toggle)
    const panel = view.getByRole('region', { name: 'DEMO 판' })
    expect([toggle.getAttribute('aria-expanded'), toggle.getAttribute('aria-controls')]).toEqual(['true', panel.id])
    expect(toggle.textContent).toContain('expand_less')
    expect([panel.className, panel.dataset.align]).toEqual(['kit-pop-panel', 'start'])
    fireEvent.click(toggle)
    expect(view.queryByRole('region')).toBeNull()
  })

  it('판 안에서 누른 Esc 는 판만 닫고 초점을 여는 단추로 돌리며 키를 막는다, 바깥 누름은 닫기만', () => {
    const view = render(
      <Popover label="DEMO 판" align="end">
        {(close) => (
          <button type="button" onClick={close}>
            DEMO 줄
          </button>
        )}
      </Popover>,
    )
    const toggle = view.getByRole('button', { name: 'DEMO 판' })
    fireEvent.click(toggle)
    expect(view.getByRole('region').dataset.align).toBe('end')
    act(() => view.getByRole('button', { name: 'DEMO 줄' }).focus())
    expect(fireEvent.keyDown(document.activeElement as Element, { key: 'Escape' })).toBe(false)
    expect(view.queryByRole('region')).toBeNull()
    expect(document.activeElement).toBe(toggle)
    fireEvent.click(toggle)
    fireEvent.mouseDown(document.body)
    expect(view.queryByRole('region')).toBeNull()
    // 판 안 동작이 받은 닫기.
    fireEvent.click(toggle)
    fireEvent.click(view.getByRole('button', { name: 'DEMO 줄' }))
    expect(view.queryByRole('region')).toBeNull()
  })

  it('판은 늘 하나만 열린다 — 키보드로 둘째를 열어도 첫째가 닫힌다', () => {
    const view = render(
      <>
        <Popover label="첫째">1</Popover>
        <Popover label="둘째">2</Popover>
      </>,
    )
    fireEvent.click(view.getByRole('button', { name: '첫째' }))
    fireEvent.click(view.getByRole('button', { name: '둘째' }))
    expect(view.getAllByRole('region').map((panel) => panel.getAttribute('aria-label'))).toEqual(['둘째'])
  })

  it('그림만 단추는 이름이 접근성 이름이고 ▾ 를 붙이지 않는다, 잠긴 단추는 펴지지 않는다', () => {
    const view = render(
      <>
        <Popover label="더 보기" icon="more_horiz" iconOnly quiet>
          1
        </Popover>
        <Popover label="잠긴 판" disabled>
          2
        </Popover>
      </>,
    )
    const more = view.getByRole('button', { name: '더 보기' })
    expect([more.dataset.kind, more.dataset.iconOnly, more.textContent]).toEqual(['tertiary', 'true', 'more_horiz'])
    fireEvent.click(view.getByRole('button', { name: '잠긴 판' }))
    expect(view.queryByRole('region')).toBeNull()
  })

  it('불러오기 줄 겉(eql)은 열면 판 첫 칸으로 초점이 가고 초점이 밖으로 나가면 닫힌다 — 열림은 부르는 쪽이 쥔다', () => {
    function Row() {
      const [open, setOpen] = useState(false)
      return (
        <>
          <Popover look="eql" label="공정별" panelName="공정으로 불러오기" open={open} onOpenChange={setOpen} testId="demo">
            <input aria-label="공정 찾기" />
          </Popover>
          <button type="button">바깥</button>
        </>
      )
    }
    const view = render(<Row />)
    const toggle = view.getByTestId('demo')
    fireEvent.click(toggle)
    expect(document.activeElement).toBe(view.getByRole('textbox', { name: '공정 찾기' }))
    fireEvent.keyDown(document.activeElement as Element, { key: 'Escape' })
    expect([view.queryByRole('region'), document.activeElement]).toEqual([null, toggle])
    fireEvent.click(toggle)
    act(() => view.getByRole('button', { name: '바깥' }).focus())
    expect(view.queryByRole('region')).toBeNull()
  })
})
