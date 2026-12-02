// Purpose: 시험 — 편집기 섬 이음매(mountShell).
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  IslandBridge,
  mountShell,
  sameOriginLoader,
  type ComponentArgs,
  type EditorAssets,
  type IslandEvent,
} from './bridge.ts'

const ASSETS: EditorAssets = {
  html: '<div class="sle"><span class="sle-title"></span></div>',
  css: '.sle{display:block}',
  digest: 'abc123',
  module: '/space/editor/module/abc123.js',
}

afterEach(() => vi.unstubAllGlobals())

describe('mountShell', () => {
  it('세운 그림자 뿌리 안에 html 조각을 한 번만 넣고 css 는 만든 서식표로 단다(<style> 없음 — CSP style-src)', () => {
    const host = document.createElement('div')
    const root = mountShell(host, ASSETS)
    expect(host.shadowRoot).toBe(root)
    expect(root.querySelector('.sle')).not.toBeNull()
    expect(root.querySelector('style')).toBeNull()
    expect(root.adoptedStyleSheets).toHaveLength(1)
    const again = mountShell(host, ASSETS)
    expect(again).toBe(root)
    expect(root.querySelectorAll('.sle')).toHaveLength(1)
    expect(root.adoptedStyleSheets).toHaveLength(1)
  })

  it('만든 서식표를 못 쓰는 브라우저는 <style> 하나로 단다', () => {
    vi.stubGlobal('CSSStyleSheet', undefined)
    const host = document.createElement('div')
    const root = mountShell(host, ASSETS)
    expect(root.querySelector('style')?.textContent).toBe(ASSETS.css)
    mountShell(host, ASSETS)
    expect(root.querySelectorAll('style')).toHaveLength(1)
  })
})

describe('sameOriginLoader', () => {
  it('등록 js 는 같은 출처 주소(지문)로 부르고 Blob 주소를 짓지 않는다 — 지문마다 한 번', async () => {
    const blob = vi.spyOn(URL, 'createObjectURL')
    const fake = { default: () => undefined }
    const importer = vi.fn<(url: string) => Promise<unknown>>(() => Promise.resolve(fake))
    const load = sameOriginLoader(importer)
    expect(await load(ASSETS)).toBe(fake)
    expect(await load(ASSETS)).toBe(fake)
    expect(importer.mock.calls).toEqual([['/api/v1/space/editor/module/abc123.js']])
    expect(blob).not.toHaveBeenCalled()
    blob.mockRestore()
  })

  it('기본 내보내기가 함수가 아니면 거절하고 다음 부름에 다시 받는다', async () => {
    const importer = vi
      .fn<(url: string) => Promise<unknown>>(() => Promise.resolve({ default: () => undefined }))
      .mockResolvedValueOnce({})
    const load = sameOriginLoader(importer)
    await expect(load(ASSETS)).rejects.toThrow('default export')
    await expect(load(ASSETS)).resolves.toHaveProperty('default')
    expect(importer).toHaveBeenCalledTimes(2)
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

  it('상태 값 둘은 한 묶음에 합쳐진다(앞 값을 지우지 않는다)', async () => {
    const { calls, module } = recorder()
    const seen: IslandEvent[] = []
    const bridge = new IslandBridge('k', (event) => seen.push(event))
    await bridge.run(module, mountShell(document.createElement('div'), ASSETS), { epoch: 'e1' })
    calls[0]?.setStateValue('asOf', '2026-12-10')
    calls[0]?.setStateValue('zoom', 1.5)
    expect(bridge.stateValue).toEqual({ asOf: '2026-12-10', zoom: 1.5 })
    expect(seen.at(-1)).toEqual({ kind: 'state', name: 'zoom', value: 1.5, state: { asOf: '2026-12-10', zoom: 1.5 } })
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
