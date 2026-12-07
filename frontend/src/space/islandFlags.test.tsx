// Purpose: Space 섬 켬 깃발(개편 1차 views-35 · 36 · 38) — 기본 모듈 부르기가 창구 깃발을 섬 data 의 reactFlags 로 얹어 editor.js 기본 내보내기에 닿고, 깃발이 비거나 다른 부르기면 data 가 그대로다.
import { cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { SpaceIsland } from './SpaceIsland.tsx'
import {
  flaggedModule,
  islandFlags,
  withIslandFlags,
  type ComponentArgs,
  type EditorAssets,
  type EditorData,
  type EditorModule,
  type ModuleLoader,
} from './bridge.ts'

const ASSETS: EditorAssets = { html: '<div class="sle"></div>', css: '', digest: 'flags', module: '/space/editor/module/flags.js' }
const ON = { evenGap: true, selectPane: true, distance: true }

function recorder() {
  const calls: EditorData[] = []
  const module: EditorModule = {
    default: (component: ComponentArgs) => {
      calls.push(component.data)
    },
  }
  const load: ModuleLoader = () => Promise.resolve(module)
  return { calls, module, load }
}

afterEach(() => cleanup())

describe('Space 섬 켬 깃발', () => {
  it('깃발을 이은 모듈 부르기는 섬 data 에 reactFlags 를 얹어 기본 내보내기에 닿는다(창구 data 칸은 그대로)', async () => {
    const editor = recorder()
    const load = withIslandFlags(editor.load, () => Promise.resolve(ON))
    const data = { epoch: 'e1' }
    render(<SpaceIsland islandKey="k1" assets={ASSETS} data={data} onEvent={() => undefined} loadModule={load} />)
    await waitFor(() => expect(editor.calls.length).toBeGreaterThan(0))
    expect(editor.calls.at(-1)).toEqual({ epoch: 'e1', reactFlags: ON })
    expect(data).toEqual({ epoch: 'e1' })
    expect(islandFlags(editor.calls.at(-1) ?? {})).toEqual(ON)
  })

  it('깃발이 비면(못 받음) 모듈 그대로 — data 는 지금 앱 부품과 같은 꼴이다', async () => {
    const editor = recorder()
    expect(flaggedModule(editor.module, {})).toBe(editor.module)
    const load = withIslandFlags(editor.load, () => Promise.resolve({}))
    render(<SpaceIsland islandKey="k2" assets={ASSETS} data={{ epoch: 'e2' }} onEvent={() => undefined} loadModule={load} />)
    await waitFor(() => expect(editor.calls.length).toBeGreaterThan(0))
    expect(editor.calls.at(-1)).toEqual({ epoch: 'e2' })
    expect(islandFlags({ epoch: 'e2' })).toEqual({})
    expect(islandFlags({ reactFlags: ['evenGap'] })).toEqual({})
  })
})
