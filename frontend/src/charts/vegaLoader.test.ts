// Purpose: 시험 — Altair 그림 엔진 받기.
import { describe, expect, it, vi } from 'vitest'
import { createVegaLoader, VEGA_VERSIONS, VegaVersionError, type VegaImport } from './vegaLoader.ts'
import type { VegaEngine } from './vegaTypes.ts'

function engineOf(versions: VegaEngine['versions']): VegaEngine {
  return { versions, embed: vi.fn<VegaEngine['embed']>() }
}

describe('Altair 그림 엔진 받기', () => {
  it('한 번 받아 모든 그림이 같이 쓴다', async () => {
    const importEngine = vi.fn<VegaImport>(async () => ({ default: engineOf({ ...VEGA_VERSIONS }) }))
    const load = createVegaLoader(importEngine)
    const [first, second] = await Promise.all([load(), load()])
    expect(first).toBe(second)
    await load()
    expect(importEngine).toHaveBeenCalledTimes(1)
  })

  it('지금 앱(Streamlit 1.63)이 싣는 판과 다르면 멈추고, 다음 부름이 다시 받는다', async () => {
    const importEngine = vi
      .fn<VegaImport>()
      .mockResolvedValueOnce({ default: engineOf({ ...VEGA_VERSIONS, vegaLite: '6.5.0' }) })
      .mockResolvedValueOnce({ default: engineOf({ ...VEGA_VERSIONS }) })
    const load = createVegaLoader(importEngine)
    await expect(load()).rejects.toBeInstanceOf(VegaVersionError)
    await expect(load()).resolves.toMatchObject({ versions: VEGA_VERSIONS })
    expect(importEngine).toHaveBeenCalledTimes(2)
  })

  it('못박은 판은 package.json 의 정확한 판과 같다', async () => {
    const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
    const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
    const root = here.slice(0, here.lastIndexOf('/src/'))
    const pkg = JSON.parse(fs.readFileSync(`${root}/package.json`, 'utf8')) as { dependencies: Record<string, string> }
    expect(pkg.dependencies.vega).toBe(VEGA_VERSIONS.vega)
    expect(pkg.dependencies['vega-lite']).toBe(VEGA_VERSIONS.vegaLite)
    expect(pkg.dependencies['vega-embed']).toBe(VEGA_VERSIONS.vegaEmbed)
  })
})
