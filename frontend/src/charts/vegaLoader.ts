// Purpose: Altair 그림 엔진을 늦게 받는다 — 그림이 처음 그려질 때 import() 한 번(첫 화면 묶음에 싣지 않는다).
// 판이 못박은 판과 다르면 멈춘다.
import type { VegaEngine } from './vegaTypes.ts'

// 지금 앱(Streamlit 1.63.0 프런트 묶음)이 싣는 판 — 같은 판이어야 같은 명세가 같은 그림이 된다(package.json 정확한 판과 같다).
export const VEGA_VERSIONS = { vega: '6.4.0', vegaLite: '6.4.3', vegaEmbed: '7.1.0' } as const

export class VegaVersionError extends Error {
  constructor(found: VegaEngine['versions']) {
    super(`Altair 그림 엔진 판 ${JSON.stringify(found)} — ${JSON.stringify(VEGA_VERSIONS)} 이어야 한다`)
  }
}

export type VegaImport = () => Promise<{ default: VegaEngine }>

/** 엔진 받기 하나 — 모든 그림이 같이 쓴다. 받기에 실패하면(판이 다른 것 포함) 다음 부름이 다시 받는다. */
export function createVegaLoader(importEngine: VegaImport): () => Promise<VegaEngine> {
  let pending: Promise<VegaEngine> | null = null
  return () => {
    pending ??= importEngine()
      .then((module) => {
        const engine = module.default
        const found = engine.versions
        if (found.vega !== VEGA_VERSIONS.vega || found.vegaLite !== VEGA_VERSIONS.vegaLite || found.vegaEmbed !== VEGA_VERSIONS.vegaEmbed) {
          throw new VegaVersionError(found)
        }
        return engine
      })
      .catch((error: unknown) => {
        pending = null
        throw error
      })
    return pending
  }
}

export const loadVega = createVegaLoader(() => import('./vega.ts'))
