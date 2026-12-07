// Purpose: Space 섬 켬 깃발(개편 1차 views-35 · 36 · 38) — 창구 data 의 reactFlags 가 섬 덮개를 지나 editor.js 기본 내보내기에 그대로 닿고, 없으면 data 가 그대로다.
import { cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { SpaceIsland } from './SpaceIsland.tsx'
import { islandFlags, type ComponentArgs, type EditorAssets, type EditorData, type EditorModule } from './bridge.ts'

const ASSETS: EditorAssets = { html: '<div class="sle"></div>', css: '', digest: 'flags', module: '/space/editor/module/flags.js' }

function recorder() {
  const calls: EditorData[] = []
  const module: EditorModule = {
    default: (component: ComponentArgs) => {
      calls.push(component.data)
    },
  }
  return { calls, load: () => Promise.resolve(module) }
}

afterEach(() => cleanup())

describe('Space 섬 켬 깃발', () => {
  it('창구 data 의 reactFlags 는 섬 기본 내보내기에 그대로 닿는다', async () => {
    const editor = recorder()
    const data = { epoch: 'e1', reactFlags: { evenGap: true, selectPane: true, distance: true } }
    render(<SpaceIsland islandKey="k1" assets={ASSETS} data={data} onEvent={() => undefined} loadModule={editor.load} />)
    await waitFor(() => expect(editor.calls.length).toBeGreaterThan(0))
    expect(editor.calls.at(-1)).toEqual(data)
    expect(islandFlags(editor.calls.at(-1) ?? {})).toEqual({ evenGap: true, selectPane: true, distance: true })
  })

  it('깃발이 없으면 data 는 그대로이고 깃발 묶음은 비어 모두 꺼짐이다(지금 앱 부품과 같은 꼴)', async () => {
    const editor = recorder()
    render(<SpaceIsland islandKey="k2" assets={ASSETS} data={{ epoch: 'e2' }} onEvent={() => undefined} loadModule={editor.load} />)
    await waitFor(() => expect(editor.calls.length).toBeGreaterThan(0))
    expect(editor.calls.at(-1)).toEqual({ epoch: 'e2' })
    expect(islandFlags({ epoch: 'e2' })).toEqual({})
    expect(islandFlags({ reactFlags: ['evenGap'] })).toEqual({})
  })
})
