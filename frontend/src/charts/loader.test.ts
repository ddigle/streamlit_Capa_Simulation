// Purpose: 시험 — 그림 엔진 받기.
import { describe, expect, it, vi } from 'vitest'
import { createEngineLoader, EngineVersionError, type EngineImport } from './loader.ts'
import type { PlotlyEngine } from './types.ts'
import { PLOTLY_JS_VERSION } from './version.ts'

function engineOf(version: string): PlotlyEngine {
  return { version } as unknown as PlotlyEngine
}

describe('그림 엔진 받기', () => {
  it('한 번 받아 모든 그림이 같이 쓴다', async () => {
    const importEngine = vi.fn<EngineImport>(async () => ({ default: engineOf(PLOTLY_JS_VERSION) }))
    const load = createEngineLoader(importEngine)
    const [first, second] = await Promise.all([load(), load()])
    expect(first).toBe(second)
    await load()
    expect(importEngine).toHaveBeenCalledTimes(1)
  })

  it('못박은 판과 다르면 멈추고, 다음 부름이 다시 받는다', async () => {
    const importEngine = vi
      .fn<EngineImport>()
      .mockResolvedValueOnce({ default: engineOf('4.3.1') })
      .mockResolvedValueOnce({ default: engineOf(PLOTLY_JS_VERSION) })
    const load = createEngineLoader(importEngine)
    await expect(load()).rejects.toBeInstanceOf(EngineVersionError)
    await expect(load()).resolves.toMatchObject({ version: PLOTLY_JS_VERSION })
    expect(importEngine).toHaveBeenCalledTimes(2)
  })

  it('받기에 실패하면(조각을 못 받음) 다음 부름이 다시 받는다', async () => {
    const importEngine = vi
      .fn<EngineImport>()
      .mockRejectedValueOnce(new TypeError('Failed to fetch dynamically imported module'))
      .mockResolvedValueOnce({ default: engineOf(PLOTLY_JS_VERSION) })
    const load = createEngineLoader(importEngine)
    await expect(load()).rejects.toThrow('Failed to fetch')
    await expect(load()).resolves.toMatchObject({ version: PLOTLY_JS_VERSION })
  })
})
