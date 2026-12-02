// Purpose: 그림 엔진 — plotly.js-dist-min 3.7.0(파이썬 plotly 6.9.0 이 싣는 판, 모든 trace 가 든 공식 묶음 한 꾸러미).
// 이 파일은 loader.ts 의 import() 로만 들인다 — 정적으로 들이면 엔진(원값 약 4.6MB · gzip 1.38MB)이 첫 화면 묶음에 실린다.
// 지금 앱(Streamlit 1.63)도 같은 크기의 plotly 묶음을 그림 화면에서 받는다. 쓰는 trace 만 고른 묶음(plotly.js 원본에서
// core + bar · heatmap · pie · waterfall · table — 약 1.1MB)은 원본 꾸러미의 설치 나무가 라이선스 허용 목록에 걸려 뒤로 미뤘다.
import Plotly from 'plotly.js-dist-min'
import type { PlotlyEngine } from './types.ts'

const engine = Plotly as unknown as PlotlyEngine
export default engine
