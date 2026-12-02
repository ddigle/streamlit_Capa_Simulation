// Purpose: plotly.js-dist-min 3.7.0 은 타입을 싣지 않는다 — 감싸개 쪽 꼴은 types.ts 의 PlotlyEngine 으로 본다(plotly.ts 가 바꿔 낸다).
declare module 'plotly.js-dist-min' {
  const Plotly: unknown
  export default Plotly
}
