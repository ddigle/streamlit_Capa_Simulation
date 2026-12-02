// Purpose: Altair 그림 엔진 — vega-embed 7.1.0 · vega 6.4.0 · vega-lite 6.4.3(지금 앱 Streamlit 1.63 프런트가 싣는 판과 같다).
// 이 파일은 vegaLoader.ts 의 import() 로만 들인다 — 정적으로 들이면 엔진이 첫 화면 묶음에 실린다.
import embed, { vega, vegaLite, version } from 'vega-embed'
import type { VegaEmbedOptions, VegaEngine, VegaResult, VegaSpec } from './vegaTypes.ts'

const engine: VegaEngine = {
  versions: { vega: vega.version, vegaLite: vegaLite.version, vegaEmbed: version },
  embed: async (root: HTMLElement, spec: VegaSpec, options: VegaEmbedOptions): Promise<VegaResult> => {
    const result = await embed(root, spec as Parameters<typeof embed>[1], options)
    return { view: result.view as unknown as VegaResult['view'], finalize: result.finalize }
  },
}

export default engine
