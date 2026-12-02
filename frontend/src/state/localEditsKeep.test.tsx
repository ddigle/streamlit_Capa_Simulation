// Purpose: 적용 전 편집 표지는 화면이 숨어도(<Activity hidden>) 남고, 화면을 정말 내려놓을 때만 걷힌다 — 화면 탭 점 · 칩 · × 확인이 숨은 탭에서도 선다(R8).
import { render } from '@testing-library/react'
import { Activity, useEffect, useRef } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { appStore } from './app.ts'
import { localEditsStore, useDropLocalEditsOnUnmount } from './localEdits.ts'

const EDIT = { page: '화면', names: ['비가동 일정'], top: '적용 전' }

function Editor() {
  const root = useRef<HTMLDivElement>(null)
  useEffect(() => {
    localEditsStore.getState().set('s', EDIT)
  }, [])
  useDropLocalEditsOnUnmount('s', root)
  return <div ref={root}>편집표</div>
}

function Host(props: { shown: boolean; open: boolean }) {
  return props.open ? (
    <Activity mode={props.shown ? 'visible' : 'hidden'}>
      <Editor />
    </Activity>
  ) : null
}

afterEach(() => localEditsStore.getState().set('s', null))

describe('useDropLocalEditsOnUnmount', () => {
  it('숨으면 남고 다시 보여도 그대로다', () => {
    const view = render(<Host shown open />)
    expect(localEditsStore.getState().edits.s).toEqual(EDIT)
    view.rerender(<Host shown={false} open />)
    expect(localEditsStore.getState().edits.s).toEqual(EDIT)
    view.rerender(<Host shown open />)
    expect(localEditsStore.getState().edits.s).toEqual(EDIT)
  })

  it('보이는 채 내려놓이면(탭 닫힘 · 다시 지음) 걷힌다', () => {
    const view = render(<Host shown open />)
    view.rerender(<Host shown open={false} />)
    expect(localEditsStore.getState().edits.s).toBeUndefined()
  })

  it('숨은 채 다시 지어지면(설비 쌍 · 편집본 세대) 열쇠가 바뀐 때 걷힌다 — 숨은 화면은 정리 effect 가 돌지 않는다', () => {
    const view = render(<Host shown open />)
    view.rerender(<Host shown={false} open />)
    expect(localEditsStore.getState().edits.s).toEqual(EDIT)
    appStore.getState().bumpEdits()
    expect(localEditsStore.getState().edits.s).toBeUndefined()
    // 다른 값(리비전 · 조회기간)은 걷지 않는다.
    localEditsStore.getState().set('s', EDIT)
    appStore.getState().setPeriod([202601, 202612])
    expect(localEditsStore.getState().edits.s).toEqual(EDIT)
  })
})
