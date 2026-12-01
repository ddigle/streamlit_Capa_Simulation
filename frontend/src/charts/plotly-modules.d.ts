// plotly.js 3.7.0 은 타입을 싣지 않는다 — 묶음 파일(plotly.ts)이 쓰는 몫만 선언한다. 감싸개 쪽 꼴은 types.ts 의 PlotlyEngine.
declare module 'plotly.js/lib/core' {
  const Plotly: { register: (modules: unknown[]) => void }
  export default Plotly
}
declare module 'plotly.js/lib/bar' {
  const module: unknown
  export default module
}
declare module 'plotly.js/lib/heatmap' {
  const module: unknown
  export default module
}
declare module 'plotly.js/lib/pie' {
  const module: unknown
  export default module
}
declare module 'plotly.js/lib/waterfall' {
  const module: unknown
  export default module
}
declare module 'plotly.js/lib/table' {
  const module: unknown
  export default module
}
