// plotly.js 3.7.0 의 의존 몇(has-hover 등 — browserify 시절 꾸러미)이 Node 의 `global` 을 찾는다. 공식 dist 는 browserify 가
// 채우지만 Vite 묶음에는 없어 「global is not defined」 로 멈춘다 — 엔진 묶음 안에서만, 엔진보다 먼저 globalThis 로 잇는다.
const scope = globalThis as typeof globalThis & { global?: typeof globalThis }
scope.global ??= globalThis

export {}
