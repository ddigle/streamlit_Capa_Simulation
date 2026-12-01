// 그림 엔진 묶음 — plotly.js 3.7.0 의 core(scatter 포함)에 지금 앱이 쓰는 trace 다섯만 등록한다(frontend 설계 8-4).
// 이 파일은 loader.ts 의 import() 로만 들인다 — 정적으로 들이면 엔진(원값 약 1.1MB)이 첫 화면 묶음에 실린다.
import './plotly-global.ts'
import Plotly from 'plotly.js/lib/core'
import bar from 'plotly.js/lib/bar'
import heatmap from 'plotly.js/lib/heatmap'
import pie from 'plotly.js/lib/pie'
import table from 'plotly.js/lib/table'
import waterfall from 'plotly.js/lib/waterfall'
import type { PlotlyEngine } from './types.ts'

Plotly.register([bar, heatmap, pie, waterfall, table])

const engine = Plotly as unknown as PlotlyEngine
export default engine
