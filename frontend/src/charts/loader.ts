// Purpose: 그림 엔진을 늦게 받는다 — 그림이 처음 그려질 때 import() 한 번(첫 화면 묶음에 싣지 않는다).
// 판이 못박은 판과 다르면 멈춘다.
import type { PlotlyEngine } from './types.ts'
import { PLOTLY_JS_VERSION } from './version.ts'

export class EngineVersionError extends Error {
  constructor(found: string) {
    super(`그림 엔진 판 ${found} — ${PLOTLY_JS_VERSION} 이어야 한다`)
  }
}

export type EngineImport = () => Promise<{ default: PlotlyEngine }>

/** 엔진 받기 하나 — 모든 그림이 같이 쓴다. 받기에 실패하면(판이 다른 것 포함) 다음 부름이 다시 받는다. */
export function createEngineLoader(importEngine: EngineImport): () => Promise<PlotlyEngine> {
  let pending: Promise<PlotlyEngine> | null = null
  return () => {
    pending ??= importEngine()
      .then((module) => {
        const engine = module.default
        if (engine.version !== PLOTLY_JS_VERSION) throw new EngineVersionError(engine.version)
        return engine
      })
      .catch((error: unknown) => {
        pending = null
        throw error
      })
    return pending
  }
}

export const loadPlotly = createEngineLoader(() => import('./plotly.ts'))
