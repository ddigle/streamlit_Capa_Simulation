// Purpose: Space 섬 켬 깃발(개편 1차 views-35 · 36 · 38 · 저장 줄) — 기본 모듈 부르기가 창구 깃발을 섬 data 의 reactFlags 로 얹어 editor.js 기본 내보내기에 닿고, 깃발이 비거나 다른 부르기면 data 가 그대로이며, 저장 줄 깃발은 저장 줄 길을 준 주인에게만 닿는다(그 주인은 창구 깃발을 못 받아도 닿는다).
import { cleanup, render, waitFor } from '@testing-library/react'
import { createRef } from 'react'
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
  type IslandCommand,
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

  it('저장 줄 깃발은 저장 줄이 있는 주인(saveRow)에게만 닿는다 — 주지 않은 주인(확인판)의 섬은 saveRow 만 걷는다', async () => {
    const all = { ...ON, saveRow: true }
    const bare = recorder()
    render(<SpaceIsland islandKey="k3" assets={ASSETS} data={{ epoch: 'e3' }} onEvent={() => undefined} loadModule={withIslandFlags(bare.load, () => Promise.resolve(all))} />)
    await waitFor(() => expect(bare.calls.length).toBeGreaterThan(0))
    expect(bare.calls.at(-1)).toEqual({ epoch: 'e3', reactFlags: ON })
    cleanup()
    const owner = recorder()
    const commandRef = createRef<((act: IslandCommand) => void) | null>() as { current: ((act: IslandCommand) => void) | null }
    render(
      <SpaceIsland
        islandKey="k4"
        assets={ASSETS}
        data={{ epoch: 'e4' }}
        onEvent={() => undefined}
        loadModule={withIslandFlags(owner.load, () => Promise.resolve(all))}
        commandRef={commandRef}
        saveRow
      />,
    )
    await waitFor(() => expect(owner.calls.length).toBeGreaterThan(0))
    expect(owner.calls.at(-1)).toEqual({ epoch: 'e4', reactFlags: all })
    expect(typeof commandRef.current).toBe('function')
  })

  it('저장 줄이 있는 주인은 깃발을 못 받아도(빈 묶음) 저장 줄 깃발만은 닿는다 — 「배치 편집」 켜기 칸(lead)이 서고 다른 깃발은 꺼진 채(보드 D7-NEXT 결함)', async () => {
    for (const [key, got] of [['k5', {}], ['k6', ON]] as const) {
      const owner = recorder()
      render(
        <SpaceIsland
          islandKey={key}
          assets={ASSETS}
          data={{ epoch: key }}
          onEvent={() => undefined}
          loadModule={withIslandFlags(owner.load, () => Promise.resolve(got))}
          saveRow
        />,
      )
      await waitFor(() => expect(owner.calls.length).toBeGreaterThan(0))
      expect(owner.calls.at(-1)).toEqual({ epoch: key, reactFlags: { ...got, saveRow: true } })
      cleanup()
    }
  })
})
