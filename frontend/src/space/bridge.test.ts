import { describe, expect, it, vi } from 'vitest'
import { IslandBridge, mountShell, type ComponentArgs, type EditorAssets, type IslandEvent } from './bridge.ts'

const ASSETS: EditorAssets = {
  html: '<div class="sle"><span class="sle-title"></span></div>',
  css: '.sle{display:block}',
  js: 'export default function () {}',
  digest: 'abc123',
}

describe('mountShell', () => {
  it('세운 그림자 뿌리 안에 html 조각과 style 을 한 번만 넣는다', () => {
    const host = document.createElement('div')
    const root = mountShell(host, ASSETS)
    expect(host.shadowRoot).toBe(root)
    expect(root.querySelector('.sle')).not.toBeNull()
    expect(root.querySelector('style')?.textContent).toBe(ASSETS.css)
    const again = mountShell(host, ASSETS)
    expect(again).toBe(root)
    expect(root.querySelectorAll('.sle')).toHaveLength(1)
    expect(root.querySelectorAll('style')).toHaveLength(1)
  })
})

describe('IslandBridge', () => {
  function recorder() {
    const calls: ComponentArgs[] = []
    const cleanups: string[] = []
    const module = {
      default: (component: ComponentArgs) => {
        calls.push(component)
        const label = String(component.data['epoch'])
        return () => cleanups.push(label)
      },
    }
    return { calls, cleanups, module }
  }

  it('data 가 바뀌면 같은 뿌리로 다시 부르고, 앞 정리 함수는 부르지 않는다(내릴 때 마지막 것만)', async () => {
    const { calls, cleanups, module } = recorder()
    const host = document.createElement('div')
    const root = mountShell(host, ASSETS)
    const bridge = new IslandBridge('space_layout_viewer_C1_2F')
    await bridge.run(module, root, { epoch: 'e1' })
    await bridge.run(module, root, { epoch: 'e1', asOf: '2026-12-10' })
    expect(calls).toHaveLength(2)
    expect(calls[1]?.parentElement).toBe(root)
    expect(calls[1]?.key).toBe('space_layout_viewer_C1_2F')
    expect(calls[1]?.name).toBe('capa_space_layout_editor')
    expect(cleanups).toEqual([])
    bridge.teardown()
    expect(cleanups).toEqual(['e1'])
    bridge.teardown()
    expect(cleanups).toEqual(['e1'])
  })

  it('상태 값은 묶음에 합쳐 알리고 트리거는 이름 · 값을 그대로 알린다 — 내린 뒤에는 알리지 않는다', async () => {
    const { calls, module } = recorder()
    const seen: IslandEvent[] = []
    const bridge = new IslandBridge('k', (event) => seen.push(event))
    const root = mountShell(document.createElement('div'), ASSETS)
    await bridge.run(module, root, { epoch: 'e1' })
    const component = calls[0]
    if (!component) throw new Error('not called')
    component.setStateValue('asOf', '2026-12-10')
    component.setTriggerValue('navigate', { epoch: 'e1', target: 'C1 3F', discard: false })
    component.setTriggerValue('printNote', { missing: ['A'] })
    expect(seen).toEqual([
      { kind: 'state', name: 'asOf', value: '2026-12-10', state: { asOf: '2026-12-10' } },
      { kind: 'trigger', name: 'navigate', value: { epoch: 'e1', target: 'C1 3F', discard: false } },
      { kind: 'trigger', name: 'printNote', value: { missing: ['A'] } },
    ])
    expect(bridge.stateValue).toEqual({ asOf: '2026-12-10' })
    bridge.dispose()
    component.setTriggerValue('pick', { epoch: 'e1', id: 'X' })
    expect(seen).toHaveLength(3)
  })

  it('기다리는 사이에 내리면 방금 돌려받은 정리 함수를 곧바로 부른다', async () => {
    const cleanup = vi.fn<() => void>()
    let release: (value: () => void) => void = () => undefined
    const module = { default: () => new Promise<() => void>((resolve) => (release = resolve)) }
    const bridge = new IslandBridge('k')
    const running = bridge.run(module, mountShell(document.createElement('div'), ASSETS), {})
    bridge.dispose()
    release(cleanup)
    await running
    expect(cleanup).toHaveBeenCalledTimes(1)
  })
})
