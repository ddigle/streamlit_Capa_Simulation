// Purpose: 시험 — Space 편집기 섬(SpaceIsland).
import { act, cleanup, render } from '@testing-library/react'
import { Activity, StrictMode } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import type { ComponentArgs, EditorAssets, EditorModule } from './bridge.ts'
import { SpaceIsland } from './SpaceIsland.tsx'

const ASSETS: EditorAssets = {
  html: '<div class="sle"></div>',
  css: '.sle{display:block}',
  digest: 'd1',
  module: '/space/editor/module/d1.js',
}

function fakeEditor() {
  const calls: ComponentArgs[] = []
  const cleanups: unknown[] = []
  const module: EditorModule = {
    default: (component) => {
      calls.push(component)
      // 지금 편집기는 상태를 칸 DOM 에 매단다(host.__sle) — 같은 칸이 이어지는지를 칸의 실행 수로 본다.
      const host = component.parentElement.querySelector('.sle') as HTMLElement | null
      if (host) host.dataset['runs'] = String(Number(host.dataset['runs'] ?? '0') + 1)
      return () => cleanups.push(component.data['epoch'])
    },
  }
  return { calls, cleanups, module, load: () => Promise.resolve(module) }
}

async function flush() {
  await act(async () => {
    await Promise.resolve()
    await Promise.resolve()
  })
}

afterEach(() => cleanup())

describe('SpaceIsland', () => {
  it('StrictMode 다시 세움 · data 바뀜 · 내림에서 Streamlit 과 같은 차례로 부른다', async () => {
    const editor = fakeEditor()
    const view = render(
      <StrictMode>
        <SpaceIsland islandKey="k1" assets={ASSETS} data={{ epoch: 'e1' }} onEvent={() => undefined} loadModule={editor.load} />
      </StrictMode>,
    )
    await flush()
    const host = view.container.querySelector('.capa-space-island-host') as HTMLElement
    expect(host.shadowRoot?.querySelectorAll('.sle')).toHaveLength(1)
    const before = editor.calls.length
    expect(before).toBeGreaterThanOrEqual(1)
    expect(editor.calls.every((call) => call.parentElement === host.shadowRoot)).toBe(true)
    const cleanupsBefore = editor.cleanups.length
    view.rerender(
      <StrictMode>
        <SpaceIsland
          islandKey="k1"
          assets={ASSETS}
          data={{ epoch: 'e1', asOf: '2026-12-10' }}
          onEvent={() => undefined}
          loadModule={editor.load}
        />
      </StrictMode>,
    )
    await flush()
    expect(editor.calls.at(-1)?.data).toEqual({ epoch: 'e1', asOf: '2026-12-10' })
    expect(editor.cleanups.length).toBe(cleanupsBefore)
    view.unmount()
    expect(editor.cleanups.length).toBe(cleanupsBefore + 1)
  })

  it('숨기면 정리하고 다시 보이면 같은 칸에 다시 부른다 — 칸에 매단 상태는 그대로다', async () => {
    const editor = fakeEditor()
    const tree = (mode: 'visible' | 'hidden') => (
      <Activity mode={mode}>
        <SpaceIsland islandKey="k1" assets={ASSETS} data={{ epoch: 'e1' }} onEvent={() => undefined} loadModule={editor.load} />
      </Activity>
    )
    const view = render(tree('visible'))
    await flush()
    const host = view.container.querySelector('.capa-space-island-host') as HTMLElement
    const sle = host.shadowRoot?.querySelector('.sle') as HTMLElement
    expect(sle.dataset['runs']).toBe('1')
    view.rerender(tree('hidden'))
    await flush()
    expect(editor.cleanups).toEqual(['e1'])
    view.rerender(tree('visible'))
    await flush()
    expect(host.shadowRoot?.querySelector('.sle')).toBe(sle)
    expect(sle.dataset['runs']).toBe('2')
  })
})
